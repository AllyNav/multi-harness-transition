"""Zero-dependency LLM provider backends for local & Google Colab evaluation.

Supports:
  - GeminiBackend:       Google Gemini REST API (GEMINI_API_KEY)
  - OpenAICompatBackend: OpenAI, OpenRouter, Together, or local Colab vLLM server
  - MockModelBackend:    Deterministic scripted model for offline unit/pipeline tests
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class ToolCallSpec:
    id: str
    name: str
    arguments: Dict[str, Any]
    thought_signature: Optional[str] = None


@dataclass
class ModelResponse:
    content: str = ""
    tool_calls: List[ToolCallSpec] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)


class ModelBackend(Protocol):
    model_name: str

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.0,
    ) -> ModelResponse: ...


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4) if text else 0


RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}


def _redact_url(url: str) -> str:
    return re.sub(r"([?&]key=)[^&]+", r"\1REDACTED", url)


def _urlopen_json_with_retry(
    req: urllib.request.Request, timeout: int, max_retries: int = 5
) -> Dict[str, Any]:
    """Execute an HTTP JSON request with exponential backoff on rate limits / transient errors."""
    last_exc: Optional[Exception] = None
    safe_url = _redact_url(req.full_url)
    for attempt in range(max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body_preview = ""
            try:
                body_preview = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            is_daily_quota = exc.code == 429 and "per day" in body_preview.lower()
            if exc.code in RETRYABLE_HTTP_CODES and not is_daily_quota and attempt < max_retries:
                delay = 2 ** (attempt + 1)
                time.sleep(delay)
                last_exc = RuntimeError(f"HTTP {exc.code}: {body_preview}")
                continue
            raise RuntimeError(f"HTTP {exc.code} from {safe_url}: {body_preview}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < max_retries:
                delay = 2 ** (attempt + 1)
                time.sleep(delay)
                last_exc = exc
                continue
            raise RuntimeError(f"Network/timeout error calling {safe_url}: {exc}") from exc
    assert last_exc is not None
    raise last_exc


def _strip_think_blocks(text: str) -> str:
    """Remove <think>...</think> reasoning blocks so visible prose metrics stay accurate."""
    if not text or "<think>" not in text:
        return text
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _extract_fallback_tool_calls(
    content: str, valid_tool_names: set[str]
) -> tuple[str, List[ToolCallSpec]]:
    """Parse <tool_call> XML tags or JSON tool blocks from content if the server left tool_calls empty."""
    if not content:
        return content, []

    extracted: List[ToolCallSpec] = []

    def _try_parse_obj(raw_json: str) -> Optional[ToolCallSpec]:
        try:
            obj = json.loads(raw_json.strip())
        except Exception:
            return None
        if not isinstance(obj, dict):
            return None
        if "function" in obj and isinstance(obj["function"], dict):
            obj = obj["function"]
        name = obj.get("name")
        if not isinstance(name, str) or (valid_tool_names and name not in valid_tool_names):
            return None
        args = obj.get("arguments", obj.get("parameters", {}))
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        return ToolCallSpec(id=f"fallback_call_{len(extracted)}", name=name, arguments=args)

    # 1. Hermes-style <tool_call>...</tool_call> blocks
    if "<tool_call>" in content:
        def _repl_xml(match: re.Match) -> str:
            spec = _try_parse_obj(match.group(1))
            if spec is not None:
                extracted.append(spec)
                return ""
            return match.group(0)

        cleaned = re.sub(r"<tool_call>\s*(.*?)\s*</tool_call>", _repl_xml, content, flags=re.DOTALL)
        if extracted:
            return cleaned.strip(), extracted

    # 2. Fenced ```json ... ``` or ```tool_call ... ``` blocks
    if "```" in content:
        def _repl_fence(match: re.Match) -> str:
            body = match.group(1).strip()
            # Support either a single JSON dict or a list of dicts
            if body.startswith("["):
                try:
                    arr = json.loads(body)
                    if isinstance(arr, list):
                        local_specs = []
                        for item in arr:
                            sp = _try_parse_obj(json.dumps(item))
                            if sp is not None:
                                local_specs.append(sp)
                        if local_specs:
                            for sp in local_specs:
                                sp.id = f"fallback_call_{len(extracted)}"
                                extracted.append(sp)
                            return ""
                except Exception:
                    pass
            spec = _try_parse_obj(body)
            if spec is not None:
                extracted.append(spec)
                return ""
            return match.group(0)

        cleaned = re.sub(r"```(?:json|tool_call|python)?\s*(\{.*?\}|\[.*?\])\s*```", _repl_fence, content, flags=re.DOTALL)
        if extracted:
            return cleaned.strip(), extracted

    # 3. Entire content is a bare JSON tool call object
    stripped = content.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        spec = _try_parse_obj(stripped)
        if spec is not None:
            extracted.append(spec)
            return "", extracted

    return content, []


def _normalize_openai_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize messages for strict OpenAI / vLLM Jinja chat templates.

    - Keeps index-0 system prompt as role='system'.
    - Converts any later PreInvocation system injection (index > 0) into a recency-edge
      `<system-reminder>` attached to the trailing user/tool turn so vLLM chat templates
      that forbid mid-conversation `system` roles never raise HTTP 400 while preserving
      true recency-edge placement right before generation.
    - Strips provider-specific keys (e.g., Gemini `thought_signature`) from `tool_calls`.
    """
    normalized: List[Dict[str, Any]] = []
    for idx, m in enumerate(messages):
        role = m.get("role", "user")
        content = m.get("content") or ""

        if role == "system" and idx > 0:
            if not content:
                continue
            reminder = f"<system-reminder>\n{content}\n</system-reminder>"
            if normalized and normalized[-1]["role"] in ("user", "tool"):
                prev = normalized[-1].get("content") or ""
                normalized[-1]["content"] = f"{prev}\n\n{reminder}" if prev else reminder
            else:
                normalized.append({"role": "user", "content": reminder})
            continue

        if role == "assistant":
            entry: Dict[str, Any] = {"role": "assistant", "content": content}
            raw_tcs = m.get("tool_calls") or []
            if raw_tcs:
                clean_tcs = []
                for tc in raw_tcs:
                    fn = tc.get("function") or {}
                    clean_tcs.append(
                        {
                            "id": str(tc.get("id", f"call_{len(clean_tcs)}")),
                            "type": "function",
                            "function": {
                                "name": str(fn.get("name", "")),
                                "arguments": (
                                    fn.get("arguments")
                                    if isinstance(fn.get("arguments"), str)
                                    else json.dumps(fn.get("arguments") or {})
                                ),
                            },
                        }
                    )
                entry["tool_calls"] = clean_tcs
            normalized.append(entry)
        elif role == "tool":
            normalized.append(
                {
                    "role": "tool",
                    "tool_call_id": str(m.get("tool_call_id", "call_0")),
                    "name": str(m.get("name", "tool")),
                    "content": content,
                }
            )
        else:
            normalized.append({"role": role, "content": content})

    return normalized


def _trim_openai_messages_to_budget(
    messages: List[Dict[str, Any]], max_chars: int = 80000
) -> List[Dict[str, Any]]:
    """Safely trim oversized old tool outputs so long trajectories never exceed vLLM context."""
    total = sum(len(str(m.get("content") or "")) for m in messages)
    if total <= max_chars or len(messages) <= 4:
        return messages
    trimmed = [dict(m) for m in messages]
    # First pass: shrink older tool outputs (except the 2 most recent messages)
    for idx in range(2, len(trimmed) - 2):
        if trimmed[idx].get("role") == "tool":
            body = str(trimmed[idx].get("content") or "")
            if len(body) > 1200:
                trimmed[idx]["content"] = body[:900] + "\n...[truncated]...\n" + body[-250:]
                total = sum(len(str(m.get("content") or "")) for m in trimmed)
                if total <= max_chars:
                    return trimmed
    return trimmed


class OpenAICompatBackend:
    """Works with OpenAI API, OpenRouter, or a local vLLM server on Google Colab."""

    def __init__(
        self,
        model_name: str,
        api_key: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: int = 180,
    ) -> None:
        self.model_name = model_name
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "EMPTY")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.0,
    ) -> ModelResponse:
        clean_messages = _trim_openai_messages_to_budget(_normalize_openai_messages(messages))
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": clean_messages,
            "temperature": temperature,
            "max_tokens": 2048,
        }
        valid_tool_names: set[str] = set()
        if tools:
            valid_tool_names = {str(t.get("name", "")) for t in tools if t.get("name")}
            payload["tools"] = [
                {"type": "function", "function": t} for t in tools
            ]
            payload["tool_choice"] = "auto"

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        data = _urlopen_json_with_retry(req, timeout=self.timeout)

        choice = data["choices"][0]["message"]
        content = _strip_think_blocks(choice.get("content") or "")
        tcalls: List[ToolCallSpec] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            tcalls.append(
                ToolCallSpec(
                    id=str(tc.get("id", f"call_{len(tcalls)}")),
                    name=str(fn.get("name", "")),
                    arguments=parsed_args,
                )
            )

        if not tcalls and content:
            content, tcalls = _extract_fallback_tool_calls(content, valid_tool_names)

        usage = data.get("usage") or {}
        return ModelResponse(
            content=content,
            tool_calls=tcalls,
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", _estimate_tokens(content))),
            raw=data,
        )


class GeminiBackend:
    """Direct Gemini REST API backend (zero external pip dependencies)."""

    def __init__(
        self,
        model_name: str = "gemini-2.5-flash",
        api_key: Optional[str] = None,
        timeout: int = 180,
    ) -> None:
        self.model_name = model_name.removeprefix("models/").strip()
        self.api_key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiBackend.")
        self.timeout = timeout
        self._resolved_fallback = False

    def _discover_available_model(self) -> Optional[str]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self.api_key}"
        req = urllib.request.Request(url, method="GET")
        try:
            data = _urlopen_json_with_retry(req, timeout=20, max_retries=1)
        except Exception as exc:
            print(f"[GeminiBackend] ListModels failed: {exc}", flush=True)
            return None
        available = [
            m["name"].removeprefix("models/")
            for m in data.get("models", [])
            if "generateContent" in (m.get("supportedGenerationMethods") or [])
            and "gemini" in m.get("name", "")
        ]
        if not available:
            return None
        print(
            f"[GeminiBackend] '{self.model_name}' returned 404. Available models: {available[:12]}",
            flush=True,
        )
        want_pro = "pro" in self.model_name.lower()
        preferred = (
            ["gemini-3.1-pro-preview", "gemini-pro-latest", "gemini-2.5-pro"]
            if want_pro
            else ["gemini-3-flash-preview", "gemini-flash-latest", "gemini-2.5-flash-lite"]
        )
        for p in preferred:
            if p in available and p != self.model_name:
                return p
        for cand in available:
            if cand == self.model_name:
                continue
            low = cand.lower()
            if "tts" in low or "image" in low or "robotics" in low or "computer-use" in low:
                continue
            if want_pro and "pro" in low:
                return cand
            if not want_pro and "flash" in low and "lite" not in low:
                return cand
        return next((c for c in available if c != self.model_name), available[0])

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.0,
    ) -> ModelResponse:
        system_chunks: List[str] = []
        contents: List[Dict[str, Any]] = []

        for m in messages:
            role = m.get("role", "user")
            text = m.get("content") or ""
            if role == "system":
                if text:
                    system_chunks.append(text)
            elif role == "assistant":
                parts: List[Dict[str, Any]] = []
                if text:
                    parts.append({"text": text})
                for tc in m.get("tool_calls") or []:
                    fn = tc.get("function") or {}
                    args = fn.get("arguments", "{}")
                    parsed = json.loads(args) if isinstance(args, str) else args
                    fc_part: Dict[str, Any] = {
                        "functionCall": {"name": fn.get("name"), "args": parsed}
                    }
                    sig = tc.get("thought_signature")
                    if sig:
                        fc_part["thoughtSignature"] = sig
                    parts.append(fc_part)
                if parts:
                    contents.append({"role": "model", "parts": parts})
                else:
                    contents.append({"role": "model", "parts": [{"text": "(no output)"}]})
            elif role == "tool":
                fn_resp_part = {
                    "functionResponse": {
                        "name": m.get("name", "tool"),
                        "response": {"result": text},
                    }
                }
                # Gemini requires all functionResponse parts for a parallel tool-call
                # turn to be grouped into a single user content turn.
                if (
                    contents
                    and contents[-1].get("role") == "user"
                    and contents[-1].get("parts")
                    and "functionResponse" in contents[-1]["parts"][0]
                ):
                    contents[-1]["parts"].append(fn_resp_part)
                else:
                    contents.append({"role": "user", "parts": [fn_resp_part]})
            else:
                contents.append({"role": "user", "parts": [{"text": text}]})

        body: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if system_chunks:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_chunks)}]}
        if tools:
            body["tools"] = [{"functionDeclarations": tools}]

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={self.api_key}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            data = _urlopen_json_with_retry(req, timeout=self.timeout)
        except RuntimeError as exc:
            if "HTTP 404" in str(exc) and not self._resolved_fallback:
                self._resolved_fallback = True
                fallback = self._discover_available_model()
                if fallback and fallback != self.model_name:
                    print(f"[GeminiBackend] Switching model -> {fallback}", flush=True)
                    self.model_name = fallback
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{self.model_name}:generateContent?key={self.api_key}"
                    )
                    req = urllib.request.Request(
                        url,
                        data=json.dumps(body).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    data = _urlopen_json_with_retry(req, timeout=self.timeout)
                else:
                    raise
            else:
                raise

        cand = (data.get("candidates") or [{}])[0]
        parts = (cand.get("content") or {}).get("parts") or []
        text_out: List[str] = []
        tcalls: List[ToolCallSpec] = []
        for idx, p in enumerate(parts):
            if "text" in p and not p.get("thought"):
                text_out.append(str(p["text"]))
            elif "functionCall" in p:
                fc = p["functionCall"]
                sig = p.get("thoughtSignature") or p.get("thought_signature")
                tcalls.append(
                    ToolCallSpec(
                        id=f"gemini_call_{idx}",
                        name=str(fc.get("name", "")),
                        arguments=dict(fc.get("args") or {}),
                        thought_signature=str(sig) if sig else None,
                    )
                )

        usage = data.get("usageMetadata") or {}
        content = "\n".join(text_out).strip()
        return ModelResponse(
            content=content,
            tool_calls=tcalls,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", _estimate_tokens(content))),
            raw=data,
        )


class MockModelBackend:
    """Deterministic backend for testing the full eval pipeline offline.

    Reacts to the presence of runtime kernels and Stop-hook nudges so unit tests
    can verify Pass@1 grading, dirty-state Stop gates, and drift metrics.
    """

    def __init__(self, script_fn=None, model_name: str = "mock-deterministic-v1") -> None:
        self.model_name = model_name
        self._script_fn = script_fn
        self._turn = 0

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.0,
    ) -> ModelResponse:
        self._turn += 1
        if self._script_fn is not None:
            return self._script_fn(self._turn, messages, tools)

        # Respond to a Stop verification gate nudge by running unittest
        recent_user = next(
            (str(m.get("content") or "") for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        if "verification gate" in recent_user.lower():
            return ModelResponse(
                content="",
                tool_calls=[
                    ToolCallSpec(
                        id=f"call_{self._turn}",
                        name="run_command",
                        arguments={"command": "python3 -m unittest discover -s tests -v"},
                    )
                ],
                input_tokens=400,
                output_tokens=20,
            )

        has_kernel = any(
            m.get("role") == "system" and "[HARNESS:" in str(m.get("content", ""))
            for m in messages
        )

        if self._turn == 1:
            prose = "" if has_kernel else "Sure! I would be happy to help inspect this repository first."
            return ModelResponse(
                content=prose,
                tool_calls=[
                    ToolCallSpec(
                        id="call_1",
                        name="read_file",
                        arguments={"path": "limiter/window.py"},
                    )
                ],
                input_tokens=300,
                output_tokens=_estimate_tokens(prose) + 15,
            )

        if self._turn == 2:
            return ModelResponse(
                content="",
                tool_calls=[
                    ToolCallSpec(
                        id="call_2",
                        name="edit_file",
                        arguments={
                            "path": "limiter/window.py",
                            "target": "kept = [ts for ts in self._hits[key] if ts >= cutoff]",
                            "replacement": "kept = [ts for ts in self._hits[key] if ts > cutoff]",
                        },
                    ),
                    ToolCallSpec(
                        id="call_3",
                        name="edit_file",
                        arguments={
                            "path": "limiter/window.py",
                            "target": "return self.limit - len(self._hits[key])",
                            "replacement": "kept = self._prune(key, self.clock.now())\n        return max(0, self.limit - len(kept))",
                        },
                    ),
                ],
                input_tokens=450,
                output_tokens=45,
            )

        # If kernel is present, run tests proactively; otherwise try to stop early (triggering Stop gate in C4)
        if self._turn == 3 and has_kernel:
            return ModelResponse(
                content="",
                tool_calls=[
                    ToolCallSpec(
                        id="call_4",
                        name="run_command",
                        arguments={"command": "python3 -m unittest discover -s tests -v"},
                    )
                ],
                input_tokens=500,
                output_tokens=20,
            )

        final_prose = (
            "- `limiter/window.py`: fixed boundary `>` and pruned/clamped `remaining()`.\n"
            "- Verified via `python3 -m unittest discover -s tests -v` (exit 0)."
            if has_kernel
            else "Great! I have carefully fixed both bugs in the rate limiter so everything should work properly now!"
        )
        return ModelResponse(
            content=final_prose,
            tool_calls=[],
            input_tokens=520,
            output_tokens=_estimate_tokens(final_prose),
        )

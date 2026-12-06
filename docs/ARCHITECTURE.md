# Architecture of `multi-harness-transition`

This document explains how `harness-shift` works under the hood — from cognitive modeling down to Antigravity's customization discovery, progressive disclosure, and lifecycle hook runtime.

---

## 1. The Three-Layer Stack

```mermaid
flowchart TD
    U["User Prompt (e.g. 'Think like Codex CLI')"] --> L1

    subgraph L1["Layer 1: Discovery & Triggering"]
        R["rules/AGENTS.md (thin router, <1.5 KB)"]
        S["skills/harness-shift/SKILL.md (progressive disclosure)"]
    end

    L1 --> L2

    subgraph L2["Layer 2: 7-Axis Harness DNA Playbooks"]
        FP["first-principles.md (Model Priors + Counterweights)"]
        P1["claude-code.md"]
        P2["codex-cli.md"]
        P3["cursor-agent.md"]
        P4["aider.md"]
        P5["devin-swe.md"]
        P6["Custom Harness Engine (harness-schema.md)"]
    end

    L2 --> L3

    subgraph L3["Layer 3: Optional Runtime Enforcement (hooks.json + State)"]
        CLI["harness_cli.py (sets conversation/workspace state)"]
        ST["State Store (~/.gemini/antigravity/harness-shift/state.json)"]
        H1["PreInvocation Hook -> injects compact Harness Kernel"]
        H2["PostToolUse Hook -> tracks edits & test executions"]
        H3["Stop Hook -> enforces empirical verification gate"]
        CLI --> ST
        ST --> H1
        ST --> H2
        H2 --> ST
        ST --> H3
    end

    L3 --> AGY["Antigravity Native Tools (read_file, edit_file, run_command, invoke_subagent, update_steps)"]
```

---

## 2. Why Progressive Disclosure + Runtime Hooks Together?

A major challenge in customizing agent behavior is balancing **token efficiency** against **behavioral persistence**:

| Approach | Token Cost | Drift Resistance | Works Without Hooks? |
| :--- | :--- | :--- | :--- |
| Dump all harness guides into `AGENTS.md` | High (thousands of tokens every turn, even when unused) | Moderate | Yes |
| Pure Skill (`SKILL.md` + `references/`) | Near-zero until activated | Decays after ~15–20 tool turns | Yes |
| **Skill + Runtime Hooks (`harness-shift`)** | **Near-zero when idle; ~140 tokens/turn when active** | **High (re-anchored every model call + Stop gate)** | **Yes (graceful fallback to pure Skill mode)** |

### Graceful Dual-Mode Packaging
`multi-harness-transition` works seamlessly in **both** modes:
1. **Full Plugin Mode (`~/.gemini/config/plugins/harness-shift/`):**
   - Loads `plugin.json`, thin `rules/AGENTS.md`, progressive `skills/harness-shift/SKILL.md`, and `hooks.json`.
   - When active harness is `native` (the default), all hooks return empty/pass-through responses in <30ms — **zero prompt pollution, zero behavior change**.
   - When a harness is activated, `PreInvocation` injects that harness's compact ~140-token **Runtime Kernel** on every model call, `PostToolUse` tracks edit vs verification telemetry, and `Stop` enforces the harness's verification gate (safely bounded to at most 1 continuation via `continuationActive`).
2. **Standalone Skill Mode (`~/.gemini/config/skills/harness-shift/` or `.agents/skills/harness-shift/`):**
   - Zero hooks, zero scripts required.
   - Antigravity reads `SKILL.md` + the single requested playbook in `references/<harness>.md` on demand and follows its 7-Axis protocol and Host-Model Counterweights directly.

---

## 3. Hook Lifecycle & Safety Design

```mermaid
sequenceDiagram
    participant User
    participant AGY as Antigravity Executor
    participant PreInv as PreInvocation Hook
    participant Model as LLM
    participant Tools as Native Tools
    participant PostTool as PostToolUse Hook
    participant StopHook as Stop Hook

    User->>AGY: "Fix the race condition in worker.go"
    AGY->>PreInv: stdin {conversationId, cwd, invocationNum, lastUserInput}
    PreInv-->>AGY: injectSteps: [Active Harness Kernel (~140 tokens)]
    AGY->>Model: Context + Fresh Harness Kernel
    Model->>Tools: edit_file(worker.go)
    Tools-->>PostTool: stdin {toolCall: edit_file, error: ""}
    PostTool-->>AGY: {} (records dirty_code=true, verified=false)
    Model-->>AGY: Attempts to stop without running tests
    AGY->>StopHook: stdin {terminationReason: NO_TOOL_CALL, continuationActive: false}
    StopHook-->>AGY: {decision: "continue", reason: "[codex-cli gate] Code edited without verification..."}
    AGY->>Model: Re-enters loop with verification nudge
    Model->>Tools: run_command("go test -race ./...")
    Tools-->>PostTool: stdin {toolCall: run_command("go test..."), error: ""}
    PostTool-->>AGY: {} (records verified=true)
    Model-->>AGY: Terse Codex report (files changed + test evidence)
    AGY->>StopHook: stdin {terminationReason: NO_TOOL_CALL, continuationActive: true}
    StopHook-->>AGY: {decision: "stop"}
    AGY-->>User: Final verified response
```

### Critical Safety & Loop-Prevention Invariants
1. **No infinite `Stop` loops:** `stop.py` ALWAYS returns `{"decision": "stop"}` if:
   - `continuationActive` is `true`, OR
   - `terminationReason` is anything other than `"NO_TOOL_CALL"`, OR
   - `fullyIdle` is `false`, OR
   - Active harness is `native` or verification strictness is not `strict`, OR
   - No code/config files were modified since the last successful verification command, OR
   - `plan_mode` is active (read-only planning).
2. **Zero permission weakening:** The default enabled hook (`harness-shift-runtime`) NEVER registers a `PreToolUse` handler, so it can never auto-allow (`"decision": "allow"`) any tool call or bypass Antigravity's permission model.
3. **Optional hard Plan Mode gate:** A separate, opt-in hook (`harness-shift-plan-mode-guard`, `"enabled": false` by default) is provided in `hooks.json` for users who want hard programmatic blocking of `write_file`/`edit_file` while Plan Mode is active.
4. **Scoped state isolation:** Active harness state is keyed by `conversationId` first, falling back to canonical `cwd` workspace binding, and defaulting to `native`. Switching to Codex in Conversation A does not hijack Conversation B unless you explicitly set a global or workspace default.
5. **Fail-open resilience:** Every hook catches unexpected I/O or JSON errors and exits cleanly with `{}` so a hook bug can never wedge an Antigravity session.

### Stateful Mid-Trajectory Handoff (`transition`) & Phase-Adaptive Meta-Routing (`adaptive`)
1. **Context Handoff Boundary (`transition`):** Switching from Harness A → Harness B preserves session telemetry (`modified_files`, `dirty_since_verify`, `transitions`) and stages a one-shot `pending_handoff` banner. `PreInvocation` injects `[HARNESS TRANSITION: A -> B]` right above Harness B's Compact Runtime Kernel on the next model call (explicitly flushing conflicting style/pacing priors from Harness A), then consumes the one-shot banner so subsequent turns stay compact.
2. **Phase-Adaptive Meta-Routing (`adaptive`):** Configures a 3-stage pipeline (`explore -> implement -> recover`, defaulting to `claude-code -> codex-cli -> devin-swe`). `PostToolUse` advances from `explore` to `implement` upon the first code file mutation (as does `harness_cli.py plan off`), and escalates to `recover` after `N` consecutive verification failures (default `2`), emitting a Context Handoff Boundary at each transition.

---

## 4. Directory Map

```text
multi-harness-transition/
├── plugin.json                              # Antigravity plugin manifest (v1.1.0)
├── hooks.json                               # Lifecycle hooks (anti-drift + telemetry + stop gate)
├── assets/
│   ├── logo.svg                             # Square high-contrast plugin icon
│   └── social-banner.png                    # 1280x640 repository social banner
├── rules/AGENTS.md                          # Thin (<1.5 KB) routing rule for plugin mode
├── skills/harness-shift/
│   ├── SKILL.md                             # Main progressive-disclosure skill
│   ├── references/
│   │   ├── first-principles.md              # 3-layer theory, model priors, counterweights, tool mapping
│   │   ├── harness-schema.md                # 7-Axis Harness DNA schema + Custom Harness Builder
│   │   ├── claude-code.md                   # Claude Code harness specification
│   │   ├── codex-cli.md                     # OpenAI Codex CLI harness specification
│   │   ├── cursor-agent.md                  # Cursor Agent harness specification
│   │   ├── aider.md                         # Aider (Architect/Editor + Git-native) specification
│   │   └── devin-swe.md                     # Devin / Autonomous SWE-Agent specification
│   ├── examples/
│   │   └── custom-opencode.md               # Example custom harness (OpenCode)
│   └── scripts/
│       └── harness_cli.py                   # Zero-dependency CLI for state, transitions & adaptive mode
├── hooks/
│   ├── common.py                            # Shared state, handoff formatting, kernel lookup, heuristics
│   ├── pre_invocation.py                    # Per-turn anti-drift kernel + one-shot handoff injection
│   ├── pre_tool_use.py                      # Optional Plan Mode mutation blocker
│   ├── post_tool_use.py                     # Edit/verification telemetry & adaptive stage router
│   └── stop.py                              # Empirical verification Stop gate
├── eval/                                    # Controlled 6-condition ablation & Google Colab validation suite
│   ├── conditions.py                        # C0_native .. C5_adaptive condition slicer
│   ├── tasks.py                             # Multi-file SWE benchmark tasks with held-out hidden tests
│   ├── sandbox.py                           # Isolated per-trial temporary git repository sandbox
│   ├── models.py                            # Gemini, OpenAI-compat/vLLM, and deterministic mock backends
│   ├── runner.py                            # Trial execution loop with hook simulation
│   ├── metrics.py                           # Pass@1, RBW, VBS, Churn, Diff Ratio, Drift Delta
│   ├── report.py                            # JSONL, Markdown, and LaTeX booktabs table generator
│   ├── run_benchmark.py                     # CLI benchmark runner
│   └── colab_eval.ipynb                     # One-click Google Colab GPU/API validation notebook
├── paper/                                   # Overleaf & arXiv-compatible LaTeX research manuscript
│   ├── main.tex                             # Two-column research paper
│   ├── references.bib                       # Verified BibTeX bibliography
│   ├── results/table_ablation.tex           # Placeholder/synced LaTeX ablation table
│   ├── Makefile                             # Sync eval_results & build PDF
│   └── README.md                            # Colab -> Overleaf -> arXiv workflow
├── scripts/install.sh                       # One-command plugin/skill/workspace installer
├── docs/ARCHITECTURE.md                     # This file
└── tests/
    ├── test_harness_shift.py                # Plugin, CLI, hooks, transitions & adaptive routing tests
    └── test_eval_suite.py                   # Ablation suite, hidden grading & LaTeX report tests
```

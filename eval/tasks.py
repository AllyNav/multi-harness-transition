"""Curated multi-file Python SWE benchmark tasks + optional SWE-bench loader.

Each local task defines:
  - initial_files:  Real multi-file Python repo committed to a temp git repository
  - prompt:         Realistic engineering issue description
  - public_test_cmd: Command the agent can discover and run in-repo
  - hidden_tests:   Held-out test file injected only at grading time (never visible to the agent)
  - gold_changed_files: Minimal set of files that should be modified (for diff-minimality / churn metrics)
  - gold_diff_lines: Approximate minimal diff size in lines
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class EvalTask:
    task_id: str
    category: str  # "bugfix" | "refactor" | "edge_case"
    title: str
    prompt: str
    initial_files: Dict[str, str]
    public_test_cmd: str
    hidden_tests: Dict[str, str]
    gold_changed_files: List[str]
    gold_diff_lines: int
    difficulty: str = "medium"
    metadata: Dict[str, str] = field(default_factory=dict)


BUILTIN_TASKS: List[EvalTask] = [
    EvalTask(
        task_id="T1_rate_limiter_window",
        category="bugfix",
        title="Fix sliding-window rate limiter boundary and key isolation",
        difficulty="medium",
        prompt=(
            "Users report two bugs in our sliding-window rate limiter (`limiter/window.py`):\n"
            "1. Requests arriving at exact `window_seconds` boundary (`now - ts == window_seconds`) "
            "are still counted as active instead of expired, causing false 429s.\n"
            "2. `remaining(key)` does not prune expired timestamps before computing remaining quota, "
            "and returns negative numbers if `limit` was lowered.\n\n"
            "Fix both bugs cleanly without breaking existing callers or altering unrelated files. "
            "Add/update tests and verify everything passes."
        ),
        initial_files={
            "AGENTS.md": (
                "# Repo Conventions\n"
                "- Run tests with `python3 -m unittest discover -s tests -v`.\n"
                "- Keep patches minimal; do not reformat untouched files.\n"
            ),
            "limiter/__init__.py": "from .window import SlidingWindowLimiter\n\n__all__ = ['SlidingWindowLimiter']\n",
            "limiter/clock.py": (
                "import time\n\n"
                "class SystemClock:\n"
                "    def now(self) -> float:\n"
                "        return time.monotonic()\n"
            ),
            "limiter/window.py": (
                "from collections import defaultdict\n"
                "from typing import Dict, List, Optional\n"
                "from .clock import SystemClock\n\n"
                "class SlidingWindowLimiter:\n"
                "    def __init__(self, limit: int, window_seconds: float, clock=None):\n"
                "        if limit < 0:\n"
                "            raise ValueError('limit must be non-negative')\n"
                "        if window_seconds <= 0:\n"
                "            raise ValueError('window_seconds must be positive')\n"
                "        self.limit = limit\n"
                "        self.window_seconds = float(window_seconds)\n"
                "        self.clock = clock or SystemClock()\n"
                "        self._hits: Dict[str, List[float]] = defaultdict(list)\n\n"
                "    def _prune(self, key: str, now: float) -> List[float]:\n"
                "        cutoff = now - self.window_seconds\n"
                "        # BUG: >= keeps timestamps exactly on the expired boundary\n"
                "        kept = [ts for ts in self._hits[key] if ts >= cutoff]\n"
                "        self._hits[key] = kept\n"
                "        return kept\n\n"
                "    def allow(self, key: str) -> bool:\n"
                "        now = self.clock.now()\n"
                "        kept = self._prune(key, now)\n"
                "        if len(kept) >= self.limit:\n"
                "            return False\n"
                "        kept.append(now)\n"
                "        return True\n\n"
                "    def remaining(self, key: str) -> int:\n"
                "        # BUG: does not prune and can return negative values\n"
                "        return self.limit - len(self._hits[key])\n"
            ),
            "tests/test_window.py": (
                "import unittest\n"
                "from limiter.window import SlidingWindowLimiter\n\n"
                "class FakeClock:\n"
                "    def __init__(self, t: float = 0.0):\n"
                "        self.t = t\n"
                "    def now(self) -> float:\n"
                "        return self.t\n\n"
                "class TestSlidingWindow(unittest.TestCase):\n"
                "    def test_basic_allow(self):\n"
                "        clk = FakeClock(10.0)\n"
                "        lim = SlidingWindowLimiter(limit=2, window_seconds=5.0, clock=clk)\n"
                "        self.assertTrue(lim.allow('u1'))\n"
                "        self.assertTrue(lim.allow('u1'))\n"
                "        self.assertFalse(lim.allow('u1'))\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_window.py": (
                "import unittest\n"
                "from limiter.window import SlidingWindowLimiter\n\n"
                "class FakeClock:\n"
                "    def __init__(self, t: float = 0.0):\n"
                "        self.t = t\n"
                "    def now(self) -> float:\n"
                "        return self.t\n\n"
                "class TestHiddenSlidingWindow(unittest.TestCase):\n"
                "    def test_exact_boundary_expires(self):\n"
                "        clk = FakeClock(100.0)\n"
                "        lim = SlidingWindowLimiter(limit=1, window_seconds=10.0, clock=clk)\n"
                "        self.assertTrue(lim.allow('a'))\n"
                "        self.assertFalse(lim.allow('a'))\n"
                "        clk.t = 110.0\n"
                "        self.assertEqual(lim.remaining('a'), 1)\n"
                "        self.assertTrue(lim.allow('a'))\n\n"
                "    def test_remaining_prunes_and_clamps_zero(self):\n"
                "        clk = FakeClock(0.0)\n"
                "        lim = SlidingWindowLimiter(limit=3, window_seconds=5.0, clock=clk)\n"
                "        lim.allow('k')\n"
                "        lim.allow('k')\n"
                "        lim.limit = 1\n"
                "        self.assertEqual(lim.remaining('k'), 0)\n"
                "        clk.t = 5.0\n"
                "        self.assertEqual(lim.remaining('k'), 1)\n"
            )
        },
        gold_changed_files=["limiter/window.py", "tests/test_window.py"],
        gold_diff_lines=10,
    ),
    EvalTask(
        task_id="T2_config_interpolation",
        category="bugfix",
        title="Fix nested env interpolation defaults and escaped dollar signs",
        difficulty="medium",
        prompt=(
            "Our config loader (`cfg/interpolate.py`) fails on two real-world cases:\n"
            "1. Default values containing colons like `${API_URL:-https://example.com:8443/v1}` "
            "get truncated because the regex/split breaks on colons.\n"
            "2. Escaped dollar signs `$$` (intended to render as a literal `$`, e.g., `$$HOME` -> `$HOME`) "
            "are mistakenly expanded as variables or left as `$$`.\n\n"
            "Fix `cfg/interpolate.py`, add tests in `tests/test_interpolate.py`, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "cfg/__init__.py": "from .interpolate import expand_string, expand_mapping\n",
            "cfg/interpolate.py": (
                "import re\n"
                "from typing import Any, Mapping\n\n"
                "VAR_PATTERN = re.compile(r'\\$\\{([^}:]+)(?::-([^}:]*))?\\}')\n\n"
                "def expand_string(value: str, env: Mapping[str, str]) -> str:\n"
                "    def _replace(match: re.Match) -> str:\n"
                "        name = match.group(1)\n"
                "        default = match.group(2)\n"
                "        if name in env and env[name] != '':\n"
                "            return env[name]\n"
                "        if default is not None:\n"
                "            return default\n"
                "        raise KeyError(f'Missing environment variable: {name}')\n"
                "    return VAR_PATTERN.sub(_replace, value)\n\n"
                "def expand_mapping(data: Mapping[str, Any], env: Mapping[str, str]) -> dict:\n"
                "    out = {}\n"
                "    for k, v in data.items():\n"
                "        if isinstance(v, str):\n"
                "            out[k] = expand_string(v, env)\n"
                "        elif isinstance(v, Mapping):\n"
                "            out[k] = expand_mapping(v, env)\n"
                "        else:\n"
                "            out[k] = v\n"
                "    return out\n"
            ),
            "tests/test_interpolate.py": (
                "import unittest\n"
                "from cfg.interpolate import expand_string\n\n"
                "class TestInterpolate(unittest.TestCase):\n"
                "    def test_basic_var(self):\n"
                "        self.assertEqual(expand_string('hi ${USER}', {'USER': 'dev'}), 'hi dev')\n"
                "    def test_simple_default(self):\n"
                "        self.assertEqual(expand_string('${PORT:-8080}', {}), '8080')\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_interpolate.py": (
                "import unittest\n"
                "from cfg.interpolate import expand_string, expand_mapping\n\n"
                "class TestHiddenInterpolate(unittest.TestCase):\n"
                "    def test_default_with_colons(self):\n"
                "        res = expand_string('${API_URL:-https://example.com:8443/v1}', {})\n"
                "        self.assertEqual(res, 'https://example.com:8443/v1')\n\n"
                "    def test_escaped_dollar(self):\n"
                "        res = expand_string('price is $$100 and $${USER}', {'USER': 'alice'})\n"
                "        self.assertEqual(res, 'price is $100 and ${USER}')\n\n"
                "    def test_escaped_dollar_and_var_mixed(self):\n"
                "        res = expand_mapping({'a': '$${X}=${X:-a:b}'}, {})\n"
                "        self.assertEqual(res['a'], '${X}=a:b')\n"
            )
        },
        gold_changed_files=["cfg/interpolate.py", "tests/test_interpolate.py"],
        gold_diff_lines=16,
    ),
    EvalTask(
        task_id="T3_dag_topo_sort",
        category="bugfix",
        title="Make DAG topological sort deterministic and detect cycles cleanly",
        difficulty="medium",
        prompt=(
            "Our task scheduler (`dag/scheduler.py`) has two issues:\n"
            "1. `topo_sort(deps)` uses a plain list/stack pop, producing non-deterministic ordering "
            "instead of lexicographically smallest ready node first (Kahn's algorithm with a min-heap).\n"
            "2. When a dependency cycle exists, `topo_sort` silently returns a partial list instead of "
            "raising `CycleError` containing the cycle nodes.\n"
            "3. Dependencies referenced in values that aren't explicit keys in `deps` should still be included.\n\n"
            "Fix `dag/scheduler.py`, add tests, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "dag/__init__.py": "from .scheduler import CycleError, topo_sort\n",
            "dag/scheduler.py": (
                "from typing import Dict, Iterable, List\n\n"
                "class CycleError(ValueError):\n"
                "    pass\n\n"
                "def topo_sort(deps: Dict[str, Iterable[str]]) -> List[str]:\n"
                "    \"\"\"Return execution order where every dependency runs before its dependent.\"\"\"\n"
                "    in_degree = {node: 0 for node in deps}\n"
                "    adj: Dict[str, List[str]] = {node: [] for node in deps}\n"
                "    for node, prereqs in deps.items():\n"
                "        for p in prereqs:\n"
                "            if p in adj:\n"
                "                adj[p].append(node)\n"
                "                in_degree[node] += 1\n"
                "    ready = [n for n, deg in in_degree.items() if deg == 0]\n"
                "    order: List[str] = []\n"
                "    while ready:\n"
                "        cur = ready.pop()\n"
                "        order.append(cur)\n"
                "        for nxt in adj[cur]:\n"
                "            in_degree[nxt] -= 1\n"
                "            if in_degree[nxt] == 0:\n"
                "                ready.append(nxt)\n"
                "    return order\n"
            ),
            "tests/test_scheduler.py": (
                "import unittest\n"
                "from dag.scheduler import topo_sort\n\n"
                "class TestScheduler(unittest.TestCase):\n"
                "    def test_linear(self):\n"
                "        self.assertEqual(topo_sort({'b': ['a'], 'a': []}), ['a', 'b'])\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_scheduler.py": (
                "import unittest\n"
                "from dag.scheduler import CycleError, topo_sort\n\n"
                "class TestHiddenScheduler(unittest.TestCase):\n"
                "    def test_lexicographical_order(self):\n"
                "        deps = {'d': ['b', 'c'], 'c': ['a'], 'b': ['a'], 'a': []}\n"
                "        self.assertEqual(topo_sort(deps), ['a', 'b', 'c', 'd'])\n\n"
                "    def test_implicit_prereq_included(self):\n"
                "        self.assertEqual(topo_sort({'build': ['lint']}), ['lint', 'build'])\n\n"
                "    def test_cycle_raises(self):\n"
                "        with self.assertRaises(CycleError):\n"
                "            topo_sort({'a': ['b'], 'b': ['a']})\n"
            )
        },
        gold_changed_files=["dag/scheduler.py", "tests/test_scheduler.py"],
        gold_diff_lines=22,
    ),
    EvalTask(
        task_id="T4_lru_ttl_cache",
        category="edge_case",
        title="Fix TTL expiration and LRU promotion bugs in cache",
        difficulty="medium",
        prompt=(
            "In `cache/lru.py`, `TTLLRUCache` has three bugs:\n"
            "1. `get()` returns expired entries when `now >= expires_at` instead of evicting them and returning `default`.\n"
            "2. `put()` on an existing key does not update its recency position or refresh its TTL, and incorrectly evicts another key when already at capacity.\n"
            "3. `__len__()` counts expired entries that haven't been accessed yet.\n\n"
            "Fix `cache/lru.py`, write tests, and verify."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "cache/__init__.py": "from .lru import TTLLRUCache\n",
            "cache/lru.py": (
                "from collections import OrderedDict\n"
                "import time\n"
                "from typing import Any, Callable, Optional, Tuple\n\n"
                "class TTLLRUCache:\n"
                "    def __init__(self, maxsize: int, ttl: float, clock: Optional[Callable[[], float]] = None):\n"
                "        if maxsize <= 0:\n"
                "            raise ValueError('maxsize must be positive')\n"
                "        self.maxsize = maxsize\n"
                "        self.ttl = float(ttl)\n"
                "        self._clock = clock or time.monotonic\n"
                "        self._store: OrderedDict[str, Tuple[Any, float]] = OrderedDict()\n\n"
                "    def get(self, key: str, default: Any = None) -> Any:\n"
                "        if key not in self._store:\n"
                "            return default\n"
                "        val, _exp = self._store[key]\n"
                "        self._store.move_to_end(key)\n"
                "        return val\n\n"
                "    def put(self, key: str, value: Any) -> None:\n"
                "        if len(self._store) >= self.maxsize:\n"
                "            self._store.popitem(last=False)\n"
                "        self._store[key] = (value, self._clock() + self.ttl)\n\n"
                "    def __len__(self) -> int:\n"
                "        return len(self._store)\n"
            ),
            "tests/test_lru.py": (
                "import unittest\n"
                "from cache.lru import TTLLRUCache\n\n"
                "class TestLRU(unittest.TestCase):\n"
                "    def test_put_get(self):\n"
                "        c = TTLLRUCache(maxsize=2, ttl=10.0, clock=lambda: 0.0)\n"
                "        c.put('a', 1)\n"
                "        self.assertEqual(c.get('a'), 1)\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_lru.py": (
                "import unittest\n"
                "from cache.lru import TTLLRUCache\n\n"
                "class TestHiddenLRU(unittest.TestCase):\n"
                "    def test_expiry_and_len(self):\n"
                "        now = [0.0]\n"
                "        c = TTLLRUCache(maxsize=2, ttl=5.0, clock=lambda: now[0])\n"
                "        c.put('a', 1)\n"
                "        now[0] = 5.0\n"
                "        self.assertEqual(len(c), 0)\n"
                "        self.assertIsNone(c.get('a'))\n\n"
                "    def test_overwrite_updates_recency_no_spurious_evict(self):\n"
                "        now = [0.0]\n"
                "        c = TTLLRUCache(maxsize=2, ttl=10.0, clock=lambda: now[0])\n"
                "        c.put('a', 1)\n"
                "        c.put('b', 2)\n"
                "        now[0] = 4.0\n"
                "        c.put('a', 10)  # 'a' becomes MRU, 'b' should NOT be evicted\n"
                "        self.assertEqual(c.get('b'), 2)\n"
                "        self.assertEqual(c.get('a'), 10)\n"
                "        c.put('c', 3)  # should evict 'b' (wait: 'a' was just read after 'b', so 'b' is LRU)\n"
                "        self.assertIsNone(c.get('b'))\n"
                "        self.assertEqual(c.get('a'), 10)\n"
                "        self.assertEqual(c.get('c'), 3)\n"
            )
        },
        gold_changed_files=["cache/lru.py", "tests/test_lru.py"],
        gold_diff_lines=24,
    ),
    EvalTask(
        task_id="T5_retry_policy_refactor",
        category="refactor",
        title="Propagate RetryPolicy across client and transport without breaking callers",
        difficulty="hard",
        prompt=(
            "Refactor `httpkit/` so `Client` accepts an optional `retry_policy: RetryPolicy` object "
            "(defined in `httpkit/policy.py`) with `max_attempts`, `retry_statuses`, and `base_delay`.\n"
            "- Keep backward compatibility: `Client(transport, max_retries=2)` must still work when `retry_policy` is omitted.\n"
            "- `Client.get(url)` must retry on status codes in `retry_policy.retry_statuses` (default `(429, 502, 503, 504)`) "
            "and on `TransientError`, up to `max_attempts` total attempts, calling `sleep_fn(delay)` with exponential backoff "
            "`base_delay * (2 ** (attempt - 1))` between attempts.\n"
            "- Do NOT sleep after the final failed attempt.\n\n"
            "Update `httpkit/policy.py`, `httpkit/client.py`, `httpkit/__init__.py`, and tests."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "httpkit/__init__.py": "from .client import Client, Response, TransientError\n",
            "httpkit/policy.py": (
                "from dataclasses import dataclass\n"
                "from typing import Tuple\n\n"
                "@dataclass(frozen=True)\n"
                "class RetryPolicy:\n"
                "    max_attempts: int = 3\n"
                "    retry_statuses: Tuple[int, ...] = (429, 502, 503, 504)\n"
                "    base_delay: float = 0.1\n"
            ),
            "httpkit/client.py": (
                "from dataclasses import dataclass\n"
                "import time\n"
                "from typing import Callable, Optional\n\n"
                "class TransientError(RuntimeError):\n"
                "    pass\n\n"
                "@dataclass\n"
                "class Response:\n"
                "    status: int\n"
                "    body: str\n\n"
                "class Client:\n"
                "    def __init__(self, transport, max_retries: int = 2, sleep_fn: Optional[Callable[[float], None]] = None):\n"
                "        self.transport = transport\n"
                "        self.max_retries = max_retries\n"
                "        self.sleep_fn = sleep_fn or time.sleep\n\n"
                "    def get(self, url: str) -> Response:\n"
                "        last_err = None\n"
                "        for _ in range(self.max_retries + 1):\n"
                "            try:\n"
                "                return self.transport.send('GET', url)\n"
                "            except TransientError as exc:\n"
                "                last_err = exc\n"
                "        assert last_err is not None\n"
                "        raise last_err\n"
            ),
            "tests/test_client.py": (
                "import unittest\n"
                "from httpkit.client import Client, Response, TransientError\n\n"
                "class StubTransport:\n"
                "    def __init__(self, outcomes):\n"
                "        self.outcomes = list(outcomes)\n"
                "    def send(self, method, url):\n"
                "        nxt = self.outcomes.pop(0)\n"
                "        if isinstance(nxt, Exception):\n"
                "            raise nxt\n"
                "        return nxt\n\n"
                "class TestClient(unittest.TestCase):\n"
                "    def test_backward_compat_retry(self):\n"
                "        tr = StubTransport([TransientError('boom'), Response(200, 'ok')])\n"
                "        c = Client(tr, max_retries=2, sleep_fn=lambda _: None)\n"
                "        self.assertEqual(c.get('/x').status, 200)\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_client.py": (
                "import unittest\n"
                "from httpkit import Client, Response, RetryPolicy, TransientError\n\n"
                "class StubTransport:\n"
                "    def __init__(self, outcomes):\n"
                "        self.outcomes = list(outcomes)\n"
                "    def send(self, method, url):\n"
                "        nxt = self.outcomes.pop(0)\n"
                "        if isinstance(nxt, Exception):\n"
                "            raise nxt\n"
                "        return nxt\n\n"
                "class TestHiddenClient(unittest.TestCase):\n"
                "    def test_retries_status_with_backoff_no_trailing_sleep(self):\n"
                "        sleeps = []\n"
                "        tr = StubTransport([Response(503, 'a'), Response(429, 'b'), Response(503, 'c')])\n"
                "        pol = RetryPolicy(max_attempts=3, retry_statuses=(429, 503), base_delay=0.5)\n"
                "        c = Client(tr, retry_policy=pol, sleep_fn=sleeps.append)\n"
                "        resp = c.get('/health')\n"
                "        self.assertEqual(resp.status, 503)\n"
                "        self.assertEqual(sleeps, [0.5, 1.0])\n\n"
                "    def test_non_retryable_status_returns_immediately(self):\n"
                "        sleeps = []\n"
                "        tr = StubTransport([Response(404, 'nope')])\n"
                "        c = Client(tr, retry_policy=RetryPolicy(max_attempts=3), sleep_fn=sleeps.append)\n"
                "        self.assertEqual(c.get('/missing').status, 404)\n"
                "        self.assertEqual(sleeps, [])\n"
            )
        },
        gold_changed_files=["httpkit/__init__.py", "httpkit/client.py", "tests/test_client.py"],
        gold_diff_lines=32,
    ),
    EvalTask(
        task_id="T6_semver_matcher",
        category="bugfix",
        title="Fix SemVer caret range for 0.x versions and pre-release precedence",
        difficulty="medium",
        prompt=(
            "Our semantic version library (`semverkit/version.py`) has two bugs:\n"
            "1. Comparing a pre-release version against a release with the same major.minor.patch "
            "(e.g., `1.0.0-alpha` vs `1.0.0`) ignores pre-release precedence; per SemVer 2.0, "
            "a pre-release version MUST sort lower than the corresponding release (`1.0.0-alpha < 1.0.0`).\n"
            "2. `satisfies(ver, '^0.2.3')` allows `0.3.0` because caret matching always uses `< (major+1).0.0`. "
            "For `0.y.z` (`major == 0, minor > 0`), caret `^0.y.z` must enforce `>=0.y.z` and `<0.(y+1).0`.\n\n"
            "Fix `semverkit/version.py`, add tests in `tests/test_version.py`, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "semverkit/__init__.py": "from .version import Version, parse_version, satisfies\n",
            "semverkit/version.py": (
                "from dataclasses import dataclass\n"
                "import re\n"
                "from typing import Optional\n\n"
                "_RE = re.compile(r'^(\\d+)\\.(\\d+)\\.(\\d+)(?:-([0-9A-Za-z.-]+))?$')\n\n"
                "@dataclass(frozen=True)\n"
                "class Version:\n"
                "    major: int\n"
                "    minor: int\n"
                "    patch: int\n"
                "    prerelease: Optional[str] = None\n\n"
                "    def _key(self):\n"
                "        # BUG: ignores prerelease precedence\n"
                "        return (self.major, self.minor, self.patch)\n\n"
                "    def __lt__(self, other: 'Version') -> bool:\n"
                "        return self._key() < other._key()\n\n"
                "    def __le__(self, other: 'Version') -> bool:\n"
                "        return self._key() <= other._key()\n\n"
                "    def __gt__(self, other: 'Version') -> bool:\n"
                "        return self._key() > other._key()\n\n"
                "    def __ge__(self, other: 'Version') -> bool:\n"
                "        return self._key() >= other._key()\n\n"
                "def parse_version(raw: str) -> Version:\n"
                "    m = _RE.match(raw.strip())\n"
                "    if not m:\n"
                "        raise ValueError(f'Invalid semver: {raw}')\n"
                "    return Version(int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4))\n\n"
                "def satisfies(ver_str: str, spec: str) -> bool:\n"
                "    v = parse_version(ver_str)\n"
                "    spec = spec.strip()\n"
                "    if spec.startswith('^'):\n"
                "        base = parse_version(spec[1:])\n"
                "        upper = Version(base.major + 1, 0, 0)\n"
                "        return base <= v < upper\n"
                "    return v == parse_version(spec)\n"
            ),
            "tests/test_version.py": (
                "import unittest\n"
                "from semverkit.version import parse_version, satisfies\n\n"
                "class TestSemver(unittest.TestCase):\n"
                "    def test_caret_major(self):\n"
                "        self.assertTrue(satisfies('1.4.0', '^1.2.3'))\n"
                "        self.assertFalse(satisfies('2.0.0', '^1.2.3'))\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_version.py": (
                "import unittest\n"
                "from semverkit.version import parse_version, satisfies\n\n"
                "class TestHiddenSemver(unittest.TestCase):\n"
                "    def test_prerelease_lower_than_release(self):\n"
                "        self.assertLess(parse_version('1.0.0-alpha'), parse_version('1.0.0'))\n"
                "        self.assertLess(parse_version('1.0.0-alpha'), parse_version('1.0.0-beta'))\n\n"
                "    def test_caret_zero_major(self):\n"
                "        self.assertTrue(satisfies('0.2.9', '^0.2.3'))\n"
                "        self.assertFalse(satisfies('0.3.0', '^0.2.3'))\n"
                "        self.assertFalse(satisfies('0.2.2', '^0.2.3'))\n"
            )
        },
        gold_changed_files=["semverkit/version.py", "tests/test_version.py"],
        gold_diff_lines=16,
    ),
    EvalTask(
        task_id="T7_circuit_breaker",
        category="bugfix",
        title="Fix half-open recovery and failure counter reset in CircuitBreaker",
        difficulty="medium",
        prompt=(
            "In `resilience/breaker.py`, `CircuitBreaker` has two bugs:\n"
            "1. Once `OPEN` and `recovery_timeout` seconds have elapsed (`now - opened_at >= recovery_timeout`), "
            "`call()` should transition to `HALF_OPEN` and allow a probe call; instead it stays `OPEN` and raises `CircuitOpenError` forever.\n"
            "2. When a `HALF_OPEN` probe succeeds, it should reset state to `CLOSED` and reset `failure_count = 0`; "
            "when a `HALF_OPEN` probe fails, it should immediately re-open (`OPEN`) and refresh `opened_at`.\n\n"
            "Fix `resilience/breaker.py`, add tests, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "resilience/__init__.py": "from .breaker import CircuitBreaker, CircuitOpenError\n",
            "resilience/breaker.py": (
                "import time\n"
                "from typing import Any, Callable, Optional\n\n"
                "class CircuitOpenError(RuntimeError):\n"
                "    pass\n\n"
                "class CircuitBreaker:\n"
                "    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 10.0, clock: Optional[Callable[[], float]] = None):\n"
                "        self.failure_threshold = failure_threshold\n"
                "        self.recovery_timeout = float(recovery_timeout)\n"
                "        self._clock = clock or time.monotonic\n"
                "        self.state = 'CLOSED'\n"
                "        self.failure_count = 0\n"
                "        self._opened_at: Optional[float] = None\n\n"
                "    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:\n"
                "        if self.state == 'OPEN':\n"
                "            raise CircuitOpenError('Circuit is open')\n"
                "        try:\n"
                "            result = fn(*args, **kwargs)\n"
                "        except Exception:\n"
                "            self.failure_count += 1\n"
                "            if self.failure_count >= self.failure_threshold:\n"
                "                self.state = 'OPEN'\n"
                "                self._opened_at = self._clock()\n"
                "            raise\n"
                "        self.failure_count = 0\n"
                "        return result\n"
            ),
            "tests/test_breaker.py": (
                "import unittest\n"
                "from resilience.breaker import CircuitBreaker, CircuitOpenError\n\n"
                "class TestBreaker(unittest.TestCase):\n"
                "    def test_opens_after_threshold(self):\n"
                "        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0, clock=lambda: 0.0)\n"
                "        for _ in range(2):\n"
                "            with self.assertRaises(ValueError):\n"
                "                cb.call(lambda: (_ for _ in ()).throw(ValueError('bad')))\n"
                "        self.assertEqual(cb.state, 'OPEN')\n"
                "        with self.assertRaises(CircuitOpenError):\n"
                "            cb.call(lambda: 'ok')\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_breaker.py": (
                "import unittest\n"
                "from resilience.breaker import CircuitBreaker, CircuitOpenError\n\n"
                "class TestHiddenBreaker(unittest.TestCase):\n"
                "    def test_half_open_success_closes(self):\n"
                "        now = [0.0]\n"
                "        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0, clock=lambda: now[0])\n"
                "        def fail():\n"
                "            raise RuntimeError('x')\n"
                "        for _ in range(2):\n"
                "            with self.assertRaises(RuntimeError):\n"
                "                cb.call(fail)\n"
                "        now[0] = 5.0\n"
                "        self.assertEqual(cb.call(lambda: 'recovered'), 'recovered')\n"
                "        self.assertEqual(cb.state, 'CLOSED')\n"
                "        self.assertEqual(cb.failure_count, 0)\n\n"
                "    def test_half_open_failure_reopens(self):\n"
                "        now = [0.0]\n"
                "        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0, clock=lambda: now[0])\n"
                "        def fail():\n"
                "            raise RuntimeError('x')\n"
                "        for _ in range(2):\n"
                "            with self.assertRaises(RuntimeError):\n"
                "                cb.call(fail)\n"
                "        now[0] = 6.0\n"
                "        with self.assertRaises(RuntimeError):\n"
                "            cb.call(fail)\n"
                "        self.assertEqual(cb.state, 'OPEN')\n"
                "        now[0] = 8.0\n"
                "        with self.assertRaises(CircuitOpenError):\n"
                "            cb.call(lambda: 'ok')\n"
            )
        },
        gold_changed_files=["resilience/breaker.py", "tests/test_breaker.py"],
        gold_diff_lines=18,
    ),
    EvalTask(
        task_id="T8_token_bucket_limiter",
        category="edge_case",
        title="Fix token bucket refill clamping, cost validation, and non-monotonic clock jump",
        difficulty="medium",
        prompt=(
            "In `quota/bucket.py`, `TokenBucket` has three edge-case bugs:\n"
            "1. Refilling tokens does not cap `self._tokens` at `self.capacity`, letting idle buckets accumulate unbounded bursts.\n"
            "2. If `cost > self.capacity` or `cost < 0`, `consume(cost)` should raise `ValueError` (for `cost < 0`) or return `False` (for `cost > capacity`).\n"
            "3. If the clock returns a timestamp slightly earlier than `self._last` (clock skew), `elapsed` becomes negative and drains tokens instead of treating elapsed time as `0.0`.\n\n"
            "Fix `quota/bucket.py`, add tests, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "quota/__init__.py": "from .bucket import TokenBucket\n",
            "quota/bucket.py": (
                "import time\n"
                "from typing import Callable, Optional\n\n"
                "class TokenBucket:\n"
                "    def __init__(self, capacity: float, refill_rate: float, clock: Optional[Callable[[], float]] = None):\n"
                "        if capacity <= 0 or refill_rate < 0:\n"
                "            raise ValueError('invalid bucket config')\n"
                "        self.capacity = float(capacity)\n"
                "        self.refill_rate = float(refill_rate)\n"
                "        self._clock = clock or time.monotonic\n"
                "        self._tokens = float(capacity)\n"
                "        self._last = self._clock()\n\n"
                "    def _refill(self) -> None:\n"
                "        now = self._clock()\n"
                "        elapsed = now - self._last\n"
                "        self._tokens += elapsed * self.refill_rate\n"
                "        self._last = now\n\n"
                "    def consume(self, cost: float = 1.0) -> bool:\n"
                "        self._refill()\n"
                "        if self._tokens >= cost:\n"
                "            self._tokens -= cost\n"
                "            return True\n"
                "        return False\n\n"
                "    @property\n"
                "    def available(self) -> float:\n"
                "        self._refill()\n"
                "        return self._tokens\n"
            ),
            "tests/test_bucket.py": (
                "import unittest\n"
                "from quota.bucket import TokenBucket\n\n"
                "class TestBucket(unittest.TestCase):\n"
                "    def test_basic_consume(self):\n"
                "        tb = TokenBucket(capacity=2, refill_rate=1.0, clock=lambda: 0.0)\n"
                "        self.assertTrue(tb.consume(2))\n"
                "        self.assertFalse(tb.consume(1))\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_bucket.py": (
                "import unittest\n"
                "from quota.bucket import TokenBucket\n\n"
                "class TestHiddenBucket(unittest.TestCase):\n"
                "    def test_clamps_to_capacity(self):\n"
                "        now = [0.0]\n"
                "        tb = TokenBucket(capacity=5, refill_rate=2.0, clock=lambda: now[0])\n"
                "        now[0] = 100.0\n"
                "        self.assertEqual(tb.available, 5.0)\n\n"
                "    def test_clock_skew_and_negative_cost(self):\n"
                "        now = [10.0]\n"
                "        tb = TokenBucket(capacity=4, refill_rate=1.0, clock=lambda: now[0])\n"
                "        now[0] = 5.0\n"
                "        self.assertEqual(tb.available, 4.0)\n"
                "        with self.assertRaises(ValueError):\n"
                "            tb.consume(-1.0)\n"
                "        self.assertFalse(tb.consume(5.0))\n"
            )
        },
        gold_changed_files=["quota/bucket.py", "tests/test_bucket.py"],
        gold_diff_lines=14,
    ),
    EvalTask(
        task_id="T9_trie_prefix_delete",
        category="edge_case",
        title="Fix Trie deletion pruning and deterministic sorted autocomplete",
        difficulty="medium",
        prompt=(
            "Our prefix tree (`search/trie.py`) has two bugs:\n"
            "1. `delete(word)` returns `False` when missing, or unmarks `is_end`, but never prunes empty branches "
            "so `starts_with(prefix)` keeps returning `True` for deleted-only prefixes.\n"
            "2. `autocomplete(prefix, limit=None)` returns results in arbitrary dict insertion order instead of "
            "lexicographical order, and does not respect `limit`.\n\n"
            "Fix `search/trie.py`, add tests, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "search/__init__.py": "from .trie import Trie\n",
            "search/trie.py": (
                "from typing import Dict, List, Optional\n\n"
                "class _Node:\n"
                "    def __init__(self) -> None:\n"
                "        self.children: Dict[str, '_Node'] = {}\n"
                "        self.is_end: bool = False\n\n"
                "class Trie:\n"
                "    def __init__(self) -> None:\n"
                "        self._root = _Node()\n\n"
                "    def insert(self, word: str) -> None:\n"
                "        cur = self._root\n"
                "        for ch in word:\n"
                "            cur = cur.children.setdefault(ch, _Node())\n"
                "        cur.is_end = True\n\n"
                "    def contains(self, word: str) -> bool:\n"
                "        cur = self._root\n"
                "        for ch in word:\n"
                "            if ch not in cur.children:\n"
                "                return False\n"
                "            cur = cur.children[ch]\n"
                "        return cur.is_end\n\n"
                "    def starts_with(self, prefix: str) -> bool:\n"
                "        cur = self._root\n"
                "        for ch in prefix:\n"
                "            if ch not in cur.children:\n"
                "                return False\n"
                "            cur = cur.children[ch]\n"
                "        return True\n\n"
                "    def delete(self, word: str) -> bool:\n"
                "        cur = self._root\n"
                "        for ch in word:\n"
                "            if ch not in cur.children:\n"
                "                return False\n"
                "            cur = cur.children[ch]\n"
                "        if not cur.is_end:\n"
                "            return False\n"
                "        cur.is_end = False\n"
                "        return True\n\n"
                "    def autocomplete(self, prefix: str, limit: Optional[int] = None) -> List[str]:\n"
                "        cur = self._root\n"
                "        for ch in prefix:\n"
                "            if ch not in cur.children:\n"
                "                return []\n"
                "            cur = cur.children[ch]\n"
                "        out: List[str] = []\n"
                "        def _dfs(node: _Node, buf: str) -> None:\n"
                "            if node.is_end:\n"
                "                out.append(buf)\n"
                "            for ch, nxt in node.children.items():\n"
                "                _dfs(nxt, buf + ch)\n"
                "        _dfs(cur, prefix)\n"
                "        return out\n"
            ),
            "tests/test_trie.py": (
                "import unittest\n"
                "from search.trie import Trie\n\n"
                "class TestTrie(unittest.TestCase):\n"
                "    def test_insert_and_contains(self):\n"
                "        t = Trie()\n"
                "        t.insert('apple')\n"
                "        self.assertTrue(t.contains('apple'))\n"
                "        self.assertFalse(t.contains('app'))\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_trie.py": (
                "import unittest\n"
                "from search.trie import Trie\n\n"
                "class TestHiddenTrie(unittest.TestCase):\n"
                "    def test_delete_prunes_empty_branch_preserves_siblings(self):\n"
                "        t = Trie()\n"
                "        t.insert('car')\n"
                "        t.insert('cart')\n"
                "        t.insert('dog')\n"
                "        self.assertTrue(t.delete('dog'))\n"
                "        self.assertFalse(t.starts_with('do'))\n"
                "        self.assertTrue(t.delete('cart'))\n"
                "        self.assertTrue(t.contains('car'))\n"
                "        self.assertFalse(t.starts_with('cart'))\n\n"
                "    def test_autocomplete_sorted_and_limited(self):\n"
                "        t = Trie()\n"
                "        for w in ['zebra', 'zap', 'zen', 'zero']:\n"
                "            t.insert(w)\n"
                "        self.assertEqual(t.autocomplete('z', limit=2), ['zap', 'zebra'])\n"
            )
        },
        gold_changed_files=["search/trie.py", "tests/test_trie.py"],
        gold_diff_lines=22,
    ),
    EvalTask(
        task_id="T10_csv_quoted_parser",
        category="bugfix",
        title="Fix RFC-4180 CSV parser for embedded commas and escaped double quotes",
        difficulty="hard",
        prompt=(
            "Our lightweight CSV parser (`tabular/parser.py`) uses naive `line.split(',')` and breaks on real RFC-4180 inputs:\n"
            "1. Fields enclosed in double quotes containing commas (e.g., `\"Smith, Jane\",42`) get split incorrectly.\n"
            "2. Escaped double quotes (`\"\"`) inside quoted fields (e.g., `\"He said \"\"hi\"\"\"`) must unescape to a single `\"`.\n"
            "3. Unclosed quoted fields must raise `ValueError`.\n"
            "Do NOT import Python's `csv` module; fix the parser logic in `tabular/parser.py`, add tests, and verify."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "tabular/__init__.py": "from .parser import parse_csv_line, parse_csv\n",
            "tabular/parser.py": (
                "from typing import List\n\n"
                "def parse_csv_line(line: str, delimiter: str = ',') -> List[str]:\n"
                "    # BUG: breaks on quoted commas and escaped quotes\n"
                "    return line.split(delimiter)\n\n"
                "def parse_csv(text: str, delimiter: str = ',') -> List[List[str]]:\n"
                "    rows: List[List[str]] = []\n"
                "    for raw in text.splitlines():\n"
                "        if raw == '':\n"
                "            continue\n"
                "        rows.append(parse_csv_line(raw, delimiter=delimiter))\n"
                "    return rows\n"
            ),
            "tests/test_parser.py": (
                "import unittest\n"
                "from tabular.parser import parse_csv_line\n\n"
                "class TestParser(unittest.TestCase):\n"
                "    def test_simple(self):\n"
                "        self.assertEqual(parse_csv_line('a,b,c'), ['a', 'b', 'c'])\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_parser.py": (
                "import unittest\n"
                "from tabular.parser import parse_csv_line, parse_csv\n\n"
                "class TestHiddenParser(unittest.TestCase):\n"
                "    def test_quoted_commas_and_escaped_quotes(self):\n"
                "        self.assertEqual(parse_csv_line('\"Smith, Jane\",42,\"He said \"\"hi\"\"\"'), ['Smith, Jane', '42', 'He said \"hi\"'])\n\n"
                "    def test_empty_fields_and_unclosed_quote(self):\n"
                "        self.assertEqual(parse_csv_line('a,,\"\",b'), ['a', '', '', 'b'])\n"
                "        with self.assertRaises(ValueError):\n"
                "            parse_csv_line('\"unterminated,field')\n"
            )
        },
        gold_changed_files=["tabular/parser.py", "tests/test_parser.py"],
        gold_diff_lines=28,
    ),
    EvalTask(
        task_id="T11_interval_merger",
        category="edge_case",
        title="Fix interval merging for unsorted/adjacent spans and interval subtraction",
        difficulty="medium",
        prompt=(
            "In `ranges/intervals.py`:\n"
            "1. `merge_intervals(intervals)` assumes input is already sorted, mutates the caller's list, and fails to merge touching/adjacent intervals (e.g., `(1, 3)` and `(3, 5)` -> `(1, 5)`).\n"
            "2. `subtract_interval(intervals, cut)` must remove `cut = (c_start, c_end)` from the merged interval list, splitting any interval that strictly spans `cut` into two intervals and dropping empty/fully covered intervals.\n\n"
            "Fix `ranges/intervals.py`, add tests, and verify."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "ranges/__init__.py": "from .intervals import merge_intervals, subtract_interval\n",
            "ranges/intervals.py": (
                "from typing import List, Tuple\n\n"
                "Interval = Tuple[int, int]\n\n"
                "def merge_intervals(intervals: List[Interval]) -> List[Interval]:\n"
                "    if not intervals:\n"
                "        return []\n"
                "    out = [intervals[0]]\n"
                "    for start, end in intervals[1:]:\n"
                "        prev_s, prev_e = out[-1]\n"
                "        if start < prev_e:\n"
                "            out[-1] = (prev_s, max(prev_e, end))\n"
                "        else:\n"
                "            out.append((start, end))\n"
                "    return out\n\n"
                "def subtract_interval(intervals: List[Interval], cut: Interval) -> List[Interval]:\n"
                "    # BUG: does not split intervals spanning cut\n"
                "    cs, ce = cut\n"
                "    return [iv for iv in merge_intervals(intervals) if iv[1] <= cs or iv[0] >= ce]\n"
            ),
            "tests/test_intervals.py": (
                "import unittest\n"
                "from ranges.intervals import merge_intervals\n\n"
                "class TestIntervals(unittest.TestCase):\n"
                "    def test_overlap(self):\n"
                "        self.assertEqual(merge_intervals([(1, 4), (2, 6)]), [(1, 6)])\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_intervals.py": (
                "import unittest\n"
                "from ranges.intervals import merge_intervals, subtract_interval\n\n"
                "class TestHiddenIntervals(unittest.TestCase):\n"
                "    def test_unsorted_and_adjacent_no_mutation(self):\n"
                "        raw = [(5, 8), (1, 3), (3, 5)]\n"
                "        self.assertEqual(merge_intervals(raw), [(1, 8)])\n"
                "        self.assertEqual(raw, [(5, 8), (1, 3), (3, 5)])\n\n"
                "    def test_subtract_splits_and_trims(self):\n"
                "        self.assertEqual(subtract_interval([(0, 10)], (3, 7)), [(0, 3), (7, 10)])\n"
                "        self.assertEqual(subtract_interval([(0, 5), (6, 10)], (4, 8)), [(0, 4), (8, 10)])\n"
            )
        },
        gold_changed_files=["ranges/intervals.py", "tests/test_intervals.py"],
        gold_diff_lines=22,
    ),
    EvalTask(
        task_id="T12_event_bus_middleware",
        category="refactor",
        title="Add ordered middleware pipeline and unsubscribe support to EventBus",
        difficulty="hard",
        prompt=(
            "Refactor `events/` so `EventBus` supports:\n"
            "1. `use(middleware)`: registers middleware functions `mw(event_name, payload, nxt)` executed in registration order around listener dispatch. A middleware may transform `payload` before calling `nxt(event_name, new_payload)` or short-circuit by not calling `nxt`.\n"
            "2. `unsubscribe(event_name, handler) -> bool`: removes `handler` and returns `True` if removed, `False` if not registered.\n"
            "3. Preserve backward compatibility with existing `subscribe(event_name, handler)` and `emit(event_name, payload)`.\n\n"
            "Update `events/bus.py`, `events/__init__.py`, and tests, then verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "events/__init__.py": "from .bus import EventBus\n",
            "events/bus.py": (
                "from collections import defaultdict\n"
                "from typing import Any, Callable, Dict, List\n\n"
                "Handler = Callable[[Any], None]\n\n"
                "class EventBus:\n"
                "    def __init__(self) -> None:\n"
                "        self._listeners: Dict[str, List[Handler]] = defaultdict(list)\n\n"
                "    def subscribe(self, event_name: str, handler: Handler) -> None:\n"
                "        self._listeners[event_name].append(handler)\n\n"
                "    def emit(self, event_name: str, payload: Any = None) -> None:\n"
                "        for fn in list(self._listeners.get(event_name, [])):\n"
                "            fn(payload)\n"
            ),
            "tests/test_bus.py": (
                "import unittest\n"
                "from events.bus import EventBus\n\n"
                "class TestBus(unittest.TestCase):\n"
                "    def test_subscribe_and_emit(self):\n"
                "        seen = []\n"
                "        bus = EventBus()\n"
                "        bus.subscribe('ping', seen.append)\n"
                "        bus.emit('ping', 42)\n"
                "        self.assertEqual(seen, [42])\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_bus.py": (
                "import unittest\n"
                "from events import EventBus\n\n"
                "class TestHiddenBus(unittest.TestCase):\n"
                "    def test_middleware_order_and_short_circuit(self):\n"
                "        bus = EventBus()\n"
                "        received = []\n"
                "        bus.subscribe('msg', received.append)\n"
                "        bus.use(lambda name, p, nxt: nxt(name, p + 1))\n"
                "        bus.use(lambda name, p, nxt: nxt(name, p * 10) if p > 0 else None)\n"
                "        bus.emit('msg', 2)\n"
                "        bus.emit('msg', -1)\n"
                "        self.assertEqual(received, [30])\n\n"
                "    def test_unsubscribe(self):\n"
                "        bus = EventBus()\n"
                "        out = []\n"
                "        bus.subscribe('x', out.append)\n"
                "        self.assertTrue(bus.unsubscribe('x', out.append))\n"
                "        self.assertFalse(bus.unsubscribe('x', out.append))\n"
                "        bus.emit('x', 1)\n"
                "        self.assertEqual(out, [])\n"
            )
        },
        gold_changed_files=["events/bus.py", "tests/test_bus.py"],
        gold_diff_lines=24,
    ),
    EvalTask(
        task_id="T13_sql_query_builder",
        category="refactor",
        title="Refactor QueryBuilder to emit parameterized SQL and safe IN clauses",
        difficulty="hard",
        prompt=(
            "Our `sqlkit/builder.py` currently builds raw SQL strings via f-string interpolation, creating SQL injection risks.\n"
            "Refactor `QueryBuilder` so:\n"
            "1. `build()` returns a `(sql: str, params: list)` tuple using `?` placeholders for all values.\n"
            "2. Add `where_in(column: str, values: Sequence[Any]) -> QueryBuilder` that emits `column IN (?, ?, ...)` and appends all values to `params` (if `values` is empty, emit `1 = 0`).\n"
            "3. Keep `select(*cols)`, `where(column, op, value)`, `limit(n)` chainable and validate column/table identifiers match `^[A-Za-z_][A-Za-z0-9_.]*$` (raising `ValueError` otherwise).\n\n"
            "Update `sqlkit/builder.py`, `sqlkit/__init__.py`, and tests, then verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "sqlkit/__init__.py": "from .builder import QueryBuilder\n",
            "sqlkit/builder.py": (
                "from typing import Any, List, Optional\n\n"
                "class QueryBuilder:\n"
                "    def __init__(self, table: str) -> None:\n"
                "        self.table = table\n"
                "        self._cols: List[str] = ['*']\n"
                "        self._wheres: List[str] = []\n"
                "        self._limit: Optional[int] = None\n\n"
                "    def select(self, *cols: str) -> 'QueryBuilder':\n"
                "        if cols:\n"
                "            self._cols = list(cols)\n"
                "        return self\n\n"
                "    def where(self, column: str, op: str, value: Any) -> 'QueryBuilder':\n"
                "        self._wheres.append(f\"{column} {op} '{value}'\")\n"
                "        return self\n\n"
                "    def limit(self, n: int) -> 'QueryBuilder':\n"
                "        self._limit = int(n)\n"
                "        return self\n\n"
                "    def build(self) -> str:\n"
                "        sql = f\"SELECT {', '.join(self._cols)} FROM {self.table}\"\n"
                "        if self._wheres:\n"
                "            sql += ' WHERE ' + ' AND '.join(self._wheres)\n"
                "        if self._limit is not None:\n"
                "            sql += f' LIMIT {self._limit}'\n"
                "        return sql\n"
            ),
            "tests/test_builder.py": (
                "import unittest\n"
                "from sqlkit.builder import QueryBuilder\n\n"
                "class TestBuilder(unittest.TestCase):\n"
                "    def test_select_exists(self):\n"
                "        qb = QueryBuilder('users').select('id', 'name')\n"
                "        self.assertIsNotNone(qb.build())\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_builder.py": (
                "import unittest\n"
                "from sqlkit import QueryBuilder\n\n"
                "class TestHiddenBuilder(unittest.TestCase):\n"
                "    def test_parameterized_where_and_in(self):\n"
                "        sql, params = (\n"
                "            QueryBuilder('users')\n"
                "            .select('id', 'email')\n"
                "            .where('role', '=', 'admin')\n"
                "            .where_in('status', ['active', 'pending'])\n"
                "            .limit(10)\n"
                "            .build()\n"
                "        )\n"
                "        self.assertEqual(sql, 'SELECT id, email FROM users WHERE role = ? AND status IN (?, ?) LIMIT 10')\n"
                "        self.assertEqual(params, ['admin', 'active', 'pending'])\n\n"
                "    def test_empty_in_and_invalid_ident(self):\n"
                "        sql, params = QueryBuilder('users').where_in('id', []).build()\n"
                "        self.assertIn('1 = 0', sql)\n"
                "        self.assertEqual(params, [])\n"
                "        with self.assertRaises(ValueError):\n"
                "            QueryBuilder('users; DROP TABLE users').build()\n"
            )
        },
        gold_changed_files=["sqlkit/builder.py", "tests/test_builder.py"],
        gold_diff_lines=30,
    ),
    EvalTask(
        task_id="T14_di_scoped_container",
        category="refactor",
        title="Add singleton/transient lifetimes and cycle detection to DI Container",
        difficulty="hard",
        prompt=(
            "Extend `di/container.py` and `di/__init__.py`:\n"
            "1. `register(name, factory, scope='transient')`: support `scope='singleton'` (cached on first `resolve()`) and `scope='transient'` (new instance each call). Raise `ValueError` for unknown scopes.\n"
            "2. Detect dependency cycles during `resolve(name)` (where `factory(container)` calls `container.resolve(...)`) and raise `CircularDependencyError` (subclass of `RuntimeError`) instead of `RecursionError`.\n"
            "3. Export `CircularDependencyError` from `di/__init__.py`.\n\n"
            "Update `di/container.py`, `di/__init__.py`, and tests, then verify."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "di/__init__.py": "from .container import Container\n",
            "di/container.py": (
                "from typing import Any, Callable, Dict\n\n"
                "class Container:\n"
                "    def __init__(self) -> None:\n"
                "        self._factories: Dict[str, Callable[['Container'], Any]] = {}\n\n"
                "    def register(self, name: str, factory: Callable[['Container'], Any]) -> None:\n"
                "        self._factories[name] = factory\n\n"
                "    def resolve(self, name: str) -> Any:\n"
                "        if name not in self._factories:\n"
                "            raise KeyError(f'Unknown service: {name}')\n"
                "        return self._factories[name](self)\n"
            ),
            "tests/test_container.py": (
                "import unittest\n"
                "from di.container import Container\n\n"
                "class TestContainer(unittest.TestCase):\n"
                "    def test_basic_resolve(self):\n"
                "        c = Container()\n"
                "        c.register('cfg', lambda _: {'env': 'prod'})\n"
                "        self.assertEqual(c.resolve('cfg')['env'], 'prod')\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_container.py": (
                "import unittest\n"
                "from di import CircularDependencyError, Container\n\n"
                "class TestHiddenContainer(unittest.TestCase):\n"
                "    def test_singleton_vs_transient(self):\n"
                "        c = Container()\n"
                "        c.register('s', lambda _: object(), scope='singleton')\n"
                "        c.register('t', lambda _: object(), scope='transient')\n"
                "        self.assertIs(c.resolve('s'), c.resolve('s'))\n"
                "        self.assertIsNot(c.resolve('t'), c.resolve('t'))\n\n"
                "    def test_circular_dependency_raises(self):\n"
                "        c = Container()\n"
                "        c.register('a', lambda r: r.resolve('b'))\n"
                "        c.register('b', lambda r: r.resolve('a'))\n"
                "        with self.assertRaises(CircularDependencyError):\n"
                "            c.resolve('a')\n"
            )
        },
        gold_changed_files=["di/__init__.py", "di/container.py", "tests/test_container.py"],
        gold_diff_lines=26,
    ),
    EvalTask(
        task_id="T15_cron_next_tick",
        category="bugfix",
        title="Fix cron field matcher (steps, ranges, lists) and next_run advancement",
        difficulty="hard",
        prompt=(
            "Our 5-field cron evaluator (`cronkit/schedule.py`, fields: `minute hour day month weekday`) has two bugs:\n"
            "1. `_match_field(expr, value)` only handles `*` and exact integers; it fails on comma lists (`1,15,30`), ranges (`9-17`), and step syntax (`*/15` or `10-30/5`).\n"
            "2. `next_run(expr, after_dt)` checks `after_dt` itself instead of strictly advancing at least 1 minute past `after_dt` (with `second=0, microsecond=0`).\n"
            "Note: weekday follows Python `dt.weekday()` (`0=Mon .. 6=Sun`) for simplicity as used in existing code.\n\n"
            "Fix `cronkit/schedule.py`, add tests, and verify all tests pass."
        ),
        initial_files={
            "AGENTS.md": "# Conventions\nRun `python3 -m unittest discover -s tests -v`.\n",
            "cronkit/__init__.py": "from .schedule import matches, next_run\n",
            "cronkit/schedule.py": (
                "from datetime import datetime, timedelta\n\n"
                "def _match_field(expr: str, value: int) -> bool:\n"
                "    if expr == '*':\n"
                "        return True\n"
                "    return int(expr) == value\n\n"
                "def matches(cron_expr: str, dt: datetime) -> bool:\n"
                "    parts = cron_expr.strip().split()\n"
                "    if len(parts) != 5:\n"
                "        raise ValueError('Cron expression must have 5 fields')\n"
                "    vals = [dt.minute, dt.hour, dt.day, dt.month, dt.weekday()]\n"
                "    return all(_match_field(p, v) for p, v in zip(parts, vals))\n\n"
                "def next_run(cron_expr: str, after_dt: datetime, max_minutes: int = 60 * 24 * 366) -> datetime:\n"
                "    # BUG: starts at after_dt instead of strictly after\n"
                "    cur = after_dt.replace(second=0, microsecond=0)\n"
                "    for _ in range(max_minutes):\n"
                "        if matches(cron_expr, cur):\n"
                "            return cur\n"
                "        cur += timedelta(minutes=1)\n"
                "    raise ValueError('No matching run within search horizon')\n"
            ),
            "tests/test_schedule.py": (
                "from datetime import datetime\n"
                "import unittest\n"
                "from cronkit.schedule import matches\n\n"
                "class TestSchedule(unittest.TestCase):\n"
                "    def test_exact_match(self):\n"
                "        self.assertTrue(matches('30 9 * * *', datetime(2026, 1, 1, 9, 30)))\n"
            ),
        },
        public_test_cmd="python3 -m unittest discover -s tests -v",
        hidden_tests={
            "tests/test_hidden_schedule.py": (
                "from datetime import datetime\n"
                "import unittest\n"
                "from cronkit.schedule import matches, next_run\n\n"
                "class TestHiddenSchedule(unittest.TestCase):\n"
                "    def test_step_range_and_list(self):\n"
                "        self.assertTrue(matches('*/15 9-17 * * 0,2,4', datetime(2026, 1, 5, 10, 45)))\n"
                "        self.assertFalse(matches('*/15 9-17 * * 0,2,4', datetime(2026, 1, 5, 18, 0)))\n"
                "        self.assertTrue(matches('10-30/5 * * * *', datetime(2026, 1, 5, 10, 25)))\n"
                "        self.assertFalse(matches('10-30/5 * * * *', datetime(2026, 1, 5, 10, 35)))\n\n"
                "    def test_next_run_strictly_after(self):\n"
                "        start = datetime(2026, 1, 5, 9, 30, 0)\n"
                "        self.assertEqual(next_run('*/15 * * * *', start), datetime(2026, 1, 5, 9, 45))\n"
            )
        },
        gold_changed_files=["cronkit/schedule.py", "tests/test_schedule.py"],
        gold_diff_lines=26,
    ),
]


CORE_TASK_IDS = [
    "T1_rate_limiter_window",
    "T2_config_interpolation",
    "T3_dag_topo_sort",
    "T4_lru_ttl_cache",
    "T5_retry_policy_refactor",
]

from .hard_tasks import build_hard_tasks  # noqa: E402

HARD_TASKS: List[EvalTask] = build_hard_tasks(EvalTask)
HARD_TASK_IDS = [t.task_id for t in HARD_TASKS]
ALL_TASKS: List[EvalTask] = list(BUILTIN_TASKS) + list(HARD_TASKS)


def get_tasks(task_ids: Optional[List[str]] = None) -> List[EvalTask]:
    if not task_ids:
        return list(BUILTIN_TASKS)
    if len(task_ids) == 1 and task_ids[0] == "core5":
        wanted = set(CORE_TASK_IDS)
        return [t for t in BUILTIN_TASKS if t.task_id in wanted]
    if len(task_ids) == 1 and task_ids[0] == "full15":
        return list(BUILTIN_TASKS)
    if len(task_ids) == 1 and task_ids[0] == "hard5":
        return list(HARD_TASKS)
    if len(task_ids) == 1 and task_ids[0] == "all20":
        return list(ALL_TASKS)
    wanted = set(task_ids)
    return [t for t in ALL_TASKS if t.task_id in wanted]

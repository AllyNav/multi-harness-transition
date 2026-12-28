![Multi-Harness Transition Banner](./assets/social-banner.png)

# Multi-Harness Transition (`Harness Shift`)

[![Paper DOI](https://img.shields.io/badge/Paper%20DOI-10.5281%2Fzenodo.24918702-blue.svg)](https://doi.org/10.5281/zenodo.24918702)
[![Software DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24910382.svg)](https://doi.org/10.5281/zenodo.24910382)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/AllyNav/multi-harness-transition/blob/main/eval/colab_eval.ipynb)

**Make any autonomous coding agent think, plan, edit, verify, and communicate like Claude Code, OpenAI Codex CLI, Cursor Agent, Aider, Devin/SWE-Agent, or any custom coding harness on demand, with stateful mid-task phase switching.**

Works across hook-enabled coding agent hosts (such as Antigravity, Claude Code, and standalone Gemini / OpenAI / `vLLM` agent loops). Switch cognitive and execution harnesses anytime in plain English or programmatically:

> *"Think like Claude Code for this refactor."*
> *"Switch to Codex CLI mode and fix the failing tests."*
> *"Use Aider architect/editor mode on this feature."*
> *"Act like Devin: reproduce the bug first, then fix it."*
> *"Emulate OpenCode / Cline / Windsurf Cascade."*
> *"Switch to bounded adaptive mode (explore -> implement -> recover)."*

---

## Why This Exists (First-Principles Design)

Most "act like X" prompts fail after 5 tool calls because they only imitate **surface tone**. An AI coding agent is not just a model — it is a **three-layer system**:

1. **Base Model Priors** — every model family has default habits (verbosity, artifact creation, edit granularity, eagerness to declare victory).
2. **The Agent Harness (7 Orthogonal Axes)** — what actually makes Claude Code feel like Claude Code and Codex feel like Codex:
   - **Axis 1:** Epistemic Loop (how ground truth is gathered before acting)
   - **Axis 2:** Context & Memory Topology (`CLAUDE.md` vs `AGENTS.md` vs `.cursor/rules/*.mdc`, subagent context isolation)
   - **Axis 3:** Planning & State Machine (Plan Mode, `TodoWrite`/`update_plan` invariants, Architect→Editor split, Repro-First)
   - **Axis 4:** Edit & Patch Mechanics (surgical minimal diffs, symbol-graph consistency, atomic git cadence)
   - **Axis 5:** Tool Primitive Translation (exact 1:1 mapping from target harness tools to Antigravity native tools)
   - **Axis 6:** Verification & Error Recovery (closed-loop test/lint/diff gates, anti-thrash root-cause resets)
   - **Axis 7:** Autonomy, Safety & Communication Protocol (when to ask vs act, prose density, evidence format)
3. **Host-Model Counterweights & Runtime Reinforcement** — explicitly suppressing native defaults that clash with the target harness, backed by optional Antigravity lifecycle hooks (`PreInvocation`, `PostToolUse`, `Stop`) so the active harness **never drifts** over 30+ turn trajectories.

Read the deep dive in [skills/harness-shift/references/first-principles.md](./skills/harness-shift/references/first-principles.md) and [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md).

---

## When to Use Which Harness (Quick Triggers)

| Situation | Prompt to Antigravity | What Changes Under the Hood |
| :--- | :--- | :--- |
| **Risky architecture / refactor** | *"Think like Claude Code in Plan Mode"* | Reads `CLAUDE.md`/`AGENTS.md`, delegates broad scans to `research` subagent, stays strictly read-only until you approve the plan |
| **Fast bugfix / test-green sprint** | *"Switch to Codex CLI mode"* | Fast `rg` + `git status` sweep, silent edit → test → fix loop until exit code 0, ultra-terse diff + verification report |
| **Hard or flaky bug** | *"Act like Devin"* | Checks CI workflows, writes a **failing automated repro test before touching production code**, delivers a PR-ready root-cause handoff |
| **Multi-file IDE refactor** | *"Use Cursor Agent mode"* | Honors `.cursor/rules/*.mdc`, greps every call site first, runs static diagnostics (`tsc`/`ruff`/`pyright`/`eslint`) after every edit wave |
| **Clean atomic git history** | *"Use Aider mode"* | Builds a compact Repo Map, enforces **Architect → Editor** separation, lints + tests, proposes a repo-styled atomic commit message |
| **Anything else** | *"Think like OpenCode / Cline / Windsurf"* | Synthesizes a 7-Axis Harness DNA profile + compact anti-drift kernel on the fly |

---

## Built-In Harnesses

| Harness | Aliases | Archetype | Project Memory | Verification Gate | Playbook |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Claude Code** | `claude`, `claude-code` | Senior terminal peer engineer; read-first, `research` subagent isolation, surgical diffs, Plan Mode | `CLAUDE.md`, `AGENTS.md` | `strict` | [claude-code.md](./skills/harness-shift/references/claude-code.md) |
| **OpenAI Codex CLI** | `codex`, `codex-cli` | High-agency autonomous patch engine; fast `rg`/`git` sweep, silent test-fix loops, ultra-terse report | `AGENTS.md` | `strict` | [codex-cli.md](./skills/harness-shift/references/codex-cli.md) |
| **Cursor Agent** | `cursor`, `cursor-agent` | High-velocity IDE surgeon; full symbol-graph sweep, glob-scoped rules, instant lint/typecheck loop | `.cursor/rules/*.mdc`, `.cursorrules` | `standard` | [cursor-agent.md](./skills/harness-shift/references/cursor-agent.md) |
| **Aider** | `aider` | Repo-map-first, strict **Architect → Editor** split, lint/test auto-fix, atomic git commit hygiene | `.aider.conf.yml`, `CONVENTIONS.md` | `strict` | [aider.md](./skills/harness-shift/references/aider.md) |
| **Devin / SWE-Agent** | `devin`, `devin-swe` | **Repro-First** autonomous engineer; failing repro test before editing production code, PR-ready handoff | CI workflows, `AGENTS.md` | `strict` | [devin-swe.md](./skills/harness-shift/references/devin-swe.md) |
| **Any Other Harness** | *custom* | Synthesize OpenCode, Cline, Roo Code, Windsurf, Goose, or your own team harness via the 7-Axis Schema | Configurable | Configurable | [harness-schema.md](./skills/harness-shift/references/harness-schema.md) |

---

## Quick Start

### Option A: Just Ask Antigravity to Learn This Repo
Paste this prompt into any Antigravity conversation:

```text
Learn the Multi-Harness Transition (Harness Shift) skill from https://github.com/AllyNav/multi-harness-transition by cloning it and running ./scripts/install.sh --plugin.
```

*(Prefer zero hooks / pure markdown skill? Tell Antigravity to run `./scripts/install.sh --skill` instead.)*

### Option B: Manual One-Command Install

```bash
git clone https://github.com/AllyNav/multi-harness-transition.git /tmp/multi-harness-transition
cd /tmp/multi-harness-transition

# Full Antigravity Plugin (Skill + thin routing rule + anti-drift & verification hooks)
./scripts/install.sh --plugin

# OR Standalone Skill only (pure progressive-disclosure markdown, zero hooks)
./scripts/install.sh --skill

# OR Workspace-only Skill (checked into your project's .agents/skills/)
./scripts/install.sh --workspace /path/to/your/project
```

To uninstall:
```bash
./scripts/install.sh --uninstall
```

---

## Usage Examples

Once installed, Antigravity stays **100% native by default** (zero prompt overhead when idle). Switch anytime:

- **Switch harness:**
  - *"Think like Claude Code and investigate why auth refresh is flaking."*
  - *"Switch to Codex CLI mode and implement pagination on `/api/orders`."*
  - *"Use Aider mode (architect first, then editor) to refactor the billing service."*
  - *"Act like Devin — write a failing repro test for issue #42 before touching app code."*
- **Switch mid-task between harnesses (stateful handoff):**
  - *"Now transition from Claude Code to Codex CLI mode to apply the patch and iterate on tests."*
- **Phase-Adaptive Meta-Routing (autonomous pipeline):**
  - *"Use adaptive harness mode (`claude-code` explore -> `codex-cli` implement -> `devin-swe` repro-first recovery)."*
- **Toggle read-only Plan Mode:**
  - *"Enter Plan Mode — don't edit any files yet, just design the migration."*
  - *"Exit Plan Mode and execute the plan."*
- **Blend two harnesses:**
  - *"Use Claude Code's exploration and subagent discipline with Codex CLI's ultra-terse output."*
- **Emulate any unlisted or custom harness:**
  - *"Think like OpenCode with Plan/Build mode separation."*
  - *"Create a custom harness called `go-strict`: strict TDD, `go test -race`, zero mocks, terse diffs."*
- **Return to default:**
  - *"Switch back to native Antigravity mode."*

### Optional CLI Control
You can also inspect or toggle state directly from any terminal:

```bash
python3 skills/harness-shift/scripts/harness_cli.py list
python3 skills/harness-shift/scripts/harness_cli.py set claude-code --workspace .
python3 skills/harness-shift/scripts/harness_cli.py transition codex-cli --reason "Switch to fast patch loop" --workspace .
python3 skills/harness-shift/scripts/harness_cli.py adaptive on --pipeline claude-code,codex-cli,devin-swe --workspace .
python3 skills/harness-shift/scripts/harness_cli.py plan on --workspace .
python3 skills/harness-shift/scripts/harness_cli.py status --workspace .
python3 skills/harness-shift/scripts/harness_cli.py reset --workspace .

# Register a custom harness profile (see worked OpenCode example)
python3 skills/harness-shift/scripts/harness_cli.py register opencode \
  --file skills/harness-shift/examples/custom-opencode.md \
  --strictness strict
```

---

## How the Anti-Drift Runtime Hooks Work

When installed as a plugin (`--plugin`), `hooks.json` activates three lightweight, zero-dependency Python hooks:

1. **`PreInvocation` (`hooks/pre_invocation.py`)**:
   - Returns `{}` (total no-op) when active harness is `native`.
   - When a harness is active, injects its compact (~140-token) **Runtime Kernel** on every model call so behavior never decays over long conversations.
2. **`PostToolUse` (`hooks/post_tool_use.py`)**:
   - Tracks whether code files were modified since the last successful test/lint/typecheck command.
3. **`Stop` (`hooks/stop.py`)**:
   - For `strict` harnesses (`claude-code`, `codex-cli`, `aider`, `devin-swe`), if code was modified without a subsequent verification command, prompts one continuation nudge to run verification before finishing.
   - **Loop-safe by design:** checks `continuationActive`, `terminationReason`, and `fullyIdle` so it can never trigger an infinite loop.
4. **Optional Hard Plan Mode Guard (`hooks/pre_tool_use.py`)**:
   - Shipped **disabled by default** (`"enabled": false` in `hooks.json`) so it never interferes with Antigravity's native tool permission prompts. Enable it only if you want programmatic blocking of `write_file`/`edit_file`/mutating shell calls while Plan Mode is ON.

---

## Research Paper & Empirical Validation (84 Isolated Trials)

Harness Shift ships with a controlled 6-condition ablation framework (`C0_native` through `C5_adaptive`), a 15-task multi-file Python SWE benchmark suite (`eval/tasks.py`), and a publication-ready two-column LaTeX research manuscript ([`paper/main.tex`](./paper/main.tex)):

### Headline Empirical Results (Holding Base LLM Strictly Constant)

| Study | Model / Setup | Key Empirical Finding |
| :--- | :--- | :--- |
| **Exp. 1: 6-Condition Ablation (30 trials)** | `gemini-2.5-flash` (`T_max=16`) | Naive persona (`C1_persona`) drifted **worse than native** (`+146.0` vs `+124.5`), while `C4_full` preserved **100.0% Pass@1** with **-98.8% verbosity** (`232.9 -> 2.8`) and **-95.7% drift** (`+5.3`). |
| **Exp. 2: Bounded Exploration Fix (10 trials)** | `gemini-2.5-flash` (`T_max=24`, `k_exp=5`) | Lifted `C4_full` VBS from **60.0% to 100.0%**, doubled `C5_adaptive` Pass@1 & VBS (**40.0% to 80.0%**), and preserved **28.2% tighter diffs** (`2.42x` vs `3.37x`) and **5.1x lower verbosity** than static `C4_full`. |
| **Exp. 3: Cross-Harness Signatures (15 trials)** | `gemini-2.5-flash` (`C4_full`, 3 harnesses) | Induced distinct profiles on identical weights: `codex-cli` fastest (`16.6` turns, 100% Pass@1), `claude-code` 16.1% tighter diffs (`2.97x`, `7.7` prose tok, 100% Pass@1), `devin-swe` repro-first standalone tests (`24.0` turns, 80% Pass@1). |
| **Exp. 4: Open-Weights Study (29 trials)** | `Qwen/Qwen2.5-7B-Instruct` (NVIDIA L4 `vLLM`) | Replicated verbosity/drift suppression (`-83.7%` / `-81.4%` in `C2`), fired **7 live `Stop` verification nudges** and **8 live harness transitions**, and characterized the 7B exact-edit capability floor. |

- **Google Colab Notebook:** [`eval/colab_eval.ipynb`](./eval/colab_eval.ipynb) ([Open in Google Colab](https://colab.research.google.com/github/AllyNav/multi-harness-transition/blob/main/eval/colab_eval.ipynb), supports Gemini API and local `vLLM` on Colab Pro L4/A100 GPUs).
- **Benchmark Runner:** [`eval/run_benchmark.py`](./eval/run_benchmark.py) (generates JSONL trajectories, Pass@1, RBW, VBS, RBE, Diff Ratio, Drift $\Delta$, and `table_ablation.tex`).
- **LaTeX Paper:** [`paper/main.tex`](./paper/main.tex) (Overleaf- and arXiv-ready manuscript with native vector TikZ figures and full results in `paper/results/`).
- **Complete Beginner-to-Conference Guide & Q&A:** [`docs/PAPER_COMPLETE_GUIDE.md`](./docs/PAPER_COMPLETE_GUIDE.md) (zero-prerequisites student primer, visual Mermaid diagrams, 147-trial walkthrough, 22 conference defense Q&As, 8-slide presentation blueprint, and A–Z glossary).

### Citation (BibTeX)

```bibtex
@misc{ghosh2026harnessshift_paper,
  title        = {Harness Shift: Decoupling Cognitive Control Loops from Coding Agents via Declarative 7-Axis Specifications and Phase-Adaptive Runtime Switching},
  author       = {Arunav Ghosh},
  year         = {2026},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.24918702},
  url          = {https://doi.org/10.5281/zenodo.24918702}
}

@software{ghosh2026harnessshift_code,
  title        = {Multi-Harness Transition (Harness Shift): Software and 84-Trial Benchmark Suite},
  author       = {Arunav Ghosh},
  year         = {2026},
  publisher    = {Zenodo},
  version      = {v1.0.0},
  doi          = {10.5281/zenodo.24910382},
  url          = {https://doi.org/10.5281/zenodo.24910382}
}
```

---

## Running Tests

Zero external dependencies (Python 3.9+):

```bash
python3 -m unittest discover -s tests -v
```

---

## Contributing

Want to add a new harness playbook (OpenCode, Cline, Roo Code, Windsurf Cascade, Goose, Kiro, or your own team workflow)? See [CONTRIBUTING.md](./CONTRIBUTING.md) or vote/comment on [Issue #1](https://github.com/AllyNav/multi-harness-transition/issues/1).

---

## License

MIT — see [LICENSE](./LICENSE).

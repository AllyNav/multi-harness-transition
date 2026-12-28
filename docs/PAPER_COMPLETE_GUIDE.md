# Harness Shift (`Multi-Harness Transition`): The Complete Beginner-to-Conference Master Guide

> **Who is this guide for?**
> - **Students & Beginners (Zero prior knowledge needed):** Read from **Chapter 1** onward. Every single AI, systems, and statistics concept is explained in plain everyday English before showing the math or code.
> - **Developers & Study Groups:** Use **Chapters 3–6** to trace how the system works end-to-end and walk through all **147 real experiments**.
> - **Conference Presenters & Reviewers:** Jump to **Chapters 6–9** for exact statistical defenses, **22 tough Q&As** (with 15-second mic answers + exact numbers), and a **slide-by-slide presentation blueprint**.
>
> **Paper Details:**
> - **Title:** *Harness Shift: Decoupling Cognitive Control Loops from Coding Agents via Declarative 7-Axis Specifications and Phase-Adaptive Runtime Switching* ([`paper/main.tex`](../paper/main.tex))
> - **Author:** Arunav Ghosh (Indian Institute of Technology Madras)
> - **Paper DOI:** `10.5281/zenodo.24918702` | **Software DOI:** `10.5281/zenodo.24910382`
> - **Code & Colab Notebook:** https://github.com/AllyNav/multi-harness-transition

---

## Table of Contents
1. [Chapter 1: Zero-Prerequisites Foundations (Start Here!)](#chapter-1-zero-prerequisites-foundations-start-here)
2. [Chapter 2: The Core Problem — Why Naive Prompts Fail](#chapter-2-the-core-problem--why-naive-prompts-fail)
3. [Chapter 3: How Harness Shift Works (Architecture & Visual Diagrams)](#chapter-3-how-harness-shift-works-architecture--visual-diagrams)
4. [Chapter 4: Concrete Story — Watching One Coding Bug Across All Conditions](#chapter-4-concrete-story--watching-one-coding-bug-across-all-conditions)
5. [Chapter 5: Experimental Design, Metrics & Statistics Made Simple](#chapter-5-experimental-design-metrics--statistics-made-simple)
6. [Chapter 6: Deep Dive Into All 5 Experiments (147 Trials) & The Three-Way Interaction](#chapter-6-deep-dive-into-all-5-experiments-147-trials--the-three-way-interaction)
7. [Chapter 7: Honest Limitations & Threats to Validity](#chapter-7-honest-limitations--threats-to-validity)
8. [Chapter 8: Conference Defense Playbook — 22 Tough Questions & Exact Answers](#chapter-8-conference-defense-playbook--22-tough-questions--exact-answers)
9. [Chapter 9: Student & Conference Presentation Blueprint (Slide-by-Slide)](#chapter-9-student--conference-presentation-blueprint-slide-by-slide)
10. [Chapter 10: Complete A–Z Plain-English Glossary](#chapter-10-complete-az-plain-english-glossary)

---

## Chapter 1: Zero-Prerequisites Foundations (Start Here!)

If you have never studied AI coding agents before, you only need **six simple building blocks** to understand this entire research paper.

### 1.1 What is an LLM vs. an AI Coding Agent?
* **An LLM (Large Language Model)** — like Gemini, Claude, GPT, or Qwen — is just a **brain in a jar**. You give it text, and it predicts helpful text back. On its own, it cannot open files on your laptop, edit code, or run tests.
* **An AI Coding Agent** gives that brain **eyes and hands** (called **tools**):
  * `read_file` — open and read a file.
  * `edit_file` / `write_file` — change or create code.
  * `run_command` — run terminal commands (like searching files or running automated tests).
  * `update_steps` — keep a to-do checklist.

The agent works in a **loop**: look at the problem $\rightarrow$ call a tool (e.g., read a file) $\rightarrow$ see the result $\rightarrow$ decide the next tool (e.g., edit a line) $\rightarrow$ run tests $\rightarrow$ stop and report to the user. Each trip around this loop is called **1 turn**.

### 1.2 What are Tokens and the Context Window?
* **Tokens** are tiny chunks of text (roughly $\frac{3}{4}$ of an English word, or ~4 characters). *"Hello world"* is ~2 tokens; a 500-line code file might be ~3,000 tokens.
* **Input tokens** are everything sent *into* the AI (your instructions + conversation history + file contents + test logs).
* **Output tokens** are everything the AI *writes back* (both its chat text and its tool calls). Output tokens usually cost **3× to 5× more money** and take much longer to generate than input tokens.
* **The Context Window** is the AI's **short-term whiteboard**. Everything that happens during a coding task gets written onto this whiteboard. The AI has no permanent memory between turns — on turn 15, it re-reads the *entire* whiteboard from turn 1 to turn 14 to decide what to do next.

### 1.3 What is an "Agent Harness"? (The Big Idea!)
Think of an **F1 car**:
* The **LLM** is the **engine** (raw intelligence / coding skill).
* The **Agent Harness** is the **chassis, steering wheel, dashboard, pit-crew rules, and safety checks** wrapped around the engine.

Popular AI coding tools — **Claude Code**, **OpenAI Codex CLI**, **Cursor**, **Aider**, **Devin/SWE-Agent**, and **Google Antigravity** — all use powerful engines, yet they *feel like totally different engineers*:
* **Claude Code** acts like a careful senior peer engineer: reads `CLAUDE.md`, explores thoroughly, keeps changes surgical, and uses read-only **Plan Mode** before risky edits.
* **OpenAI Codex CLI** acts like a silent, fast patch engine: sweeps the repo quickly with shell commands, edits silently, runs tests until green, and gives an ultra-short engineering summary with zero fluff.
* **Cursor Agent** acts like a fast IDE surgeon: checks symbol references and runs linters/typecheckers immediately after every edit batch.
* **Aider** separates thinking from typing (**Architect $\rightarrow$ Editor** split) and focuses on clean git commits.
* **Devin / SWE-Agent** acts like a methodical autonomous debugger: refuses to touch production code until it first writes a **failing reproduction test** proving the bug exists.

**Key Insight:** Most people think *"Claude Code behaves that way because of the Claude model."* Our paper proves that **a huge part of an agent's personality, discipline, patch tightness, and token cost comes from the Harness — NOT just the model weights.**

### 1.4 What are a Git Sandbox, Diffs, and Held-Out Hidden Tests?
To test AI coding agents scientifically (like a fair school exam):
* **Isolated Git Sandbox:** For every single test run (**trial**), we create a brand-new temporary copy of a small software project tracked by `git`. That way, Run #1 can never contaminate Run #2.
* **Diff (and Diff Ratio):** `git diff` counts how many lines of code the AI added or changed. If the clean human solution only needs **10 lines** changed, and the AI changes **38 lines**, its **Diff Ratio** is $38 / 10 = 3.8\times$. Closer to $1.0\times$ means cleaner, tighter, less bloated edits!
* **Held-Out Hidden Tests:** During the task, the AI can only see the basic public tests inside the project. Once the AI says *"I'm done!"*, our grading script secretly drops in **hidden unit tests** (like the teacher's secret grading cases) that check tricky edge cases. If all hidden tests pass, the task scores **PASS** (`Pass@1 = 100%`).

---

## Chapter 2: The Core Problem — Why Naive Prompts Fail

### 2.1 The Kitchen Chef Analogy (Layman Version)
Suppose you hire a super-smart but very talkative chef, and you want them to cook silently, neatly, and always taste the food before serving.

* **Attempt 1 (Turn-1 Sticky Note = `C1_persona`):** You tape a 1-sentence sticky note to the kitchen door at minute 1: *"Act like a silent Michelin chef."* For 2 minutes, they're quiet. Twenty minutes later—after juggling 10 recipes, spilled pots, and burnt pans—they completely forget the sticky note on the door and start rambling even more than before!
* **Attempt 2 (Yelling Every Minute With No Recipe = `C1b_persona_hook`):** Every single minute, you poke your head in and yell *"Remember, act like a Michelin chef!"* — without giving them an actual workflow checklist or telling them what habits to stop. Amazingly, **this makes things worse**: in our experiments, repeating a naive 1-sentence reminder every turn made the AI talk **+111.6% MORE** than doing nothing at all!
* **Attempt 3 (Harness Shift = `C4_full`):** You give the chef:
  1. A **structured 7-part kitchen handbook** (exact order of prep, cooking, cleanup, and plating).
  2. Explicit **"Stop Doing X / Start Doing Y" rules** (e.g., *"No small talk while chopping; never rewrite untouched dishes"*).
  3. A tiny **pocket cue card** ($\le 160$ tokens) placed right in front of their eyes before every single step so they never forget.
  4. An **automatic kitchen inspector (hooks)** that notices when they changed a dish and gently stops them from serving it until they actually taste it (run tests).

### 2.2 The Technical Framing: Three-Layer Agent Decomposition
In the paper (Section 2.1, Eq. 1), we formalize any coding agent $\mathcal{A}$ as three interacting layers:

$$\mathcal{A} = \langle \mathcal{M}, \mathcal{H}, \mathcal{R} \rangle$$

1. **$\mathcal{M}$ — Base Model Inductive Biases:** Deep habits baked into the LLM during pretraining and RLHF alignment (e.g., *"Sure! I'd be happy to help!"* chatter, jumping straight into editing after reading 1 file, "cleaning up" unrelated code, or claiming code works because it *looks* right).
2. **$\mathcal{H}$ — Agent Harness (Declarative Control Loop):** The structured engineering protocol defining how the agent gathers ground truth, plans, edits, maps tools, verifies, and communicates.
3. **$\mathcal{R}$ — Runtime Reinforcement Plane:** Out-of-band software hooks and externalized state that persist across turns and actively counteract **Context Entropy** (the *"Lost in the Middle"* attention decay effect where file reads and test dumps grow to $>90\%$ of the whiteboard and drown out turn-1 instructions).

---

## Chapter 3: How Harness Shift Works (Architecture & Visual Diagrams)

### 3.1 Big-Picture System Flow

```mermaid
flowchart LR
    U["User Prompt\n(e.g. 'Switch to Codex CLI')"] --> PRE

    subgraph Runtime["Layer R: Out-of-Band Lifecycle Hooks (Zero-Dependency Python)"]
        PRE["1. PreInvocation Hook\nInjects <=160-tok Kernel K\n(+ 1-shot Handoff Boundary)"]
        LLM["Host LLM Turn\n(Gemini / Claude / Qwen)\nDecides Tool Call or Final Answer"]
        GUARD["2. PreToolUse Hook (Optional)\nHard Read-Only Plan Mode\nBlocks edits/mutating shell"]
        TOOLS["Workspace Sandbox\nread_file, edit_file,\nwrite_file, run_command"]
        POST["3. PostToolUse Hook\nTracks dirty_since_verify\n+ Adaptive Phase Router"]
        STOP["4. Stop Hook\nIf dirty & strict -> 1 nudge\n(continuationActive loop guard)"]
        STATE[("Atomic state.json\nconversation > workspace > global\nmkstemp + os.replace")]
    end

    PRE --> LLM
    LLM -->|"Tool Call"| GUARD
    GUARD -->|"allow"| TOOLS
    TOOLS --> POST
    POST -->|"Next Turn"| PRE
    LLM -->|"No Tool Call (Trying to Stop)"| STOP
    STOP -->|"continue (max 1x)"| PRE
    STOP -->|"stop"| OUT["Final Verified Response"]

    STATE -.-> PRE
    STATE -.-> STOP
    POST -.-> STATE
```

**Why is this design special?**
* **Zero overhead when idle (`native` mode):** When you haven't activated a harness, only a tiny `< 2 KB` routing rule exists, and every hook returns `{}` (total no-op in milliseconds).
* **Progressive Disclosure:** Only the *single* requested harness playbook is loaded when needed — we never dump all 5 playbooks into the prompt at once.
* **Fail-Open Safety:** Every hook wraps execution in a `try/except` that returns `{}` or `stop` on error. A bug in a plugin hook can *never* freeze or crash your IDE.

---

### 3.2 Layer $\mathcal{H}$: The 7-Axis Harness DNA Specification
Instead of writing messy free-form prompts, every coding harness (built-in or custom) is formally defined as a 9-section blueprint:

$$\mathcal{H} = \langle A_1, A_2, A_3, A_4, A_5, A_6, A_7, \mathcal{C}, \mathcal{K} \rangle$$

| Section | Name | What It Controls (Plain English) | Concrete Example (`codex-cli` vs. `devin-swe`) |
| :--- | :--- | :--- | :--- |
| **$A_1$** | **Epistemic Loop** | How the agent investigates before touching code | `codex-cli`: fast `rg`/`git status` sweep. `devin-swe`: must write a **failing test** first! |
| **$A_2$** | **Context Topology** | Which project rule files it reads & how it avoids clutter | `claude-code`: reads `CLAUDE.md`, offloads noisy searches to a `research` subagent. |
| **$A_3$** | **Planning Machine** | How it tracks tasks or separates design from editing | `aider`: strict Architect design first $\rightarrow$ Editor diffs second. `claude-code`: Read-only Plan Mode. |
| **$A_4$** | **Edit Mechanics** | How surgically it changes files | Zero drive-by refactoring; minimal hunks via `edit_file` instead of rewriting whole files. |
| **$A_5$** | **Tool Mapping ($\tau$)** | Exact dictionary translating foreign tools to host tools | `apply_patch` $\mapsto$ `edit_file`; `Bash` $\mapsto$ `run_command`; `TodoWrite` $\mapsto$ `update_steps`. |
| **$A_6$** | **Verification & Recovery** | What counts as "done" & what to do after failures | Run targeted tests + `git diff`; stop and re-diagnose root cause after 2 failed attempts. |
| **$A_7$** | **Autonomy & Communication** | When to ask permission & how short/structured output is | `codex-cli`: ultra-terse changed files + commands/exit codes. `devin-swe`: PR-ready handoff report. |
| **$\mathcal{C}$** | **Host-Model Counterweights** | Explicit **SUPPRESS** ($\mathcal{C}^-$) vs. **AMPLIFY** ($\mathcal{C}^+$) habits | Suppress chatty intros (*"Great question!"*) & unsolicited docs; amplify exit-code verification. |
| **$\mathcal{K}$** | **Compact Runtime Kernel** | Tiny $\le 160$-token "pocket cue card" for every turn | Re-injected by `PreInvocation` before every LLM call to prevent long-horizon drift. |

**Built-in + Custom + Blending:**
* Ships with 5 built-in playbooks (`claude-code`, `codex-cli`, `cursor-agent`, `aider`, `devin-swe`).
* **Custom Synthesis:** Anyone can synthesize an unlisted harness (like OpenCode, Cline, Windsurf, or a company TDD workflow) via a 4-step schema protocol and register it with `harness_cli.py register`.
* **Blending:** Combine axes across two harnesses (e.g., `claude-code` exploration + `codex-cli` terseness via `--blend`).

---

### 3.3 Layer $\mathcal{R}$: How the 4 Hooks & State Store Work Under the Hood
1. **`PreInvocation` (`hooks/pre_invocation.py`):** Runs right *before* the AI thinks on every turn. It reads `state.json` and places the $\le 160$-token **Compact Runtime Kernel** $\mathcal{K}$ at the **very end (recency edge)** of the message list so it sits freshest in attention.
2. **`PostToolUse` (`hooks/post_tool_use.py`):** Runs right *after* a tool finishes. It maintains a **dirty-state taint flag** (`dirty_since_verify`):
   * If `edit_file` or `write_file` edits a source-code file (ignoring docs/images like `.md`/`.png`), `dirty_since_verify` becomes **`True`**, and the filename is logged in `modified_files`.
   * If `run_command` runs a recognized test/lint/typecheck command (`pytest`, `unittest`, `tsc`, `eslint`, `go test`, `cargo test`, etc.) and succeeds (`exit code 0`), `dirty_since_verify` resets to **`False`**. If it fails, `consecutive_verify_failures` increments by `1`.
3. **`Stop` (`hooks/stop.py`):** Runs when the AI tries to stop without calling any tool. For `strict` harnesses, if `dirty_since_verify == True`, it intercepts the stop and returns `{"decision": "continue", "reason": "Code files were modified (...) with no subsequent test/lint command..."}`.
   * **Why can't this get stuck in an infinite loop?** It checks three strict guards: `not continuationActive`, `terminationReason == "NO_TOOL_CALL"`, and `fullyIdle != false`. That mathematically caps forced nudges to **at most 1 per turn**.
4. **`PreToolUse` (`hooks/pre_tool_use.py`, optional):** When **Plan Mode** is ON, programmatically returns `{"decision": "deny"}` for `write_file`, `edit_file`, and mutating shell commands (`rm`, `mv`, `sed -i`, `git commit/reset/push`, `>`).
5. **Hierarchical Atomic State (`hooks/common.py`):**
   * Precedence: $\text{conversation} \succ \text{workspace (walks up parent dirs)} \succ \text{global} \succ \text{native}$.
   * Writes safely via `tempfile.mkstemp` + atomic `os.replace` with **Last-Write-Wins (LWW)** merging so parallel calls never corrupt `state.json`.

---

### 3.4 Stateful Mid-Task Switching (`transition`) & Phase-Adaptive Meta-Routing (`adaptive`)
Switching harnesses mid-task is tricky: if you just swap rules silently, the AI might forget which files it already modified or keep talking in the old harness's style.

* **One-Shot Context Handoff Boundary (`transition`):** When switching from $h_A \rightarrow h_B$, `PreInvocation` injects a **one-time banner** right above $\mathcal{K}_{h_B}$:
  > `[HARNESS TRANSITION: claude-code -> codex-cli] Reason: Entered implementation phase (first code edit). Flush conflicting style, pacing, and verbosity habits from claude-code and adopt codex-cli immediately. Carried session state: modified_files=[window.py], verify_state=DIRTY.`
  
  Right after delivering that banner once, `PreInvocation` deletes `pending_handoff` so future turns pay **zero extra tokens**.

* **Phase-Adaptive Meta-Routing (`adaptive`):** An automatic 3-stage state machine $\delta(s, e)$ (`Eq. 4` in the paper):

```mermaid
stateDiagram-v2
    [*] --> Explore
    Explore : Stage 1 — EXPLORE (claude-code)\nRead-first, careful localization
    Implement : Stage 2 — IMPLEMENT (codex-cli)\nAtomic patches, silent test-fix loop
    Recover : Stage 3 — RECOVER (devin-swe)\nRepro-first root-cause debugging

    Explore --> Implement : First code edit OR plan_off OR turns >= k_exp
    Implement --> Recover : consecutive verify failures >= k_fail (default 2)
    Explore --> Recover : consecutive verify failures >= k_fail
```

---

## Chapter 4: Concrete Story — Watching One Coding Bug Across All Conditions

To make this crystal clear, imagine giving the **exact same AI model** (`gemini-2.5-flash`) one of our real benchmark bugs — **`T5_retry_policy_refactor`** (refactoring an HTTP client across 3 files to support exponential backoff retry policies without sleeping after the final failed attempt, while keeping backward compatibility):

1. **`C0_native` (Plain Baseline):**
   * Solves the bug (`PASS`), **but** narrates play-by-play paragraphs on nearly every turn (*"Now let's examine `client.py` to understand how..."*), averaging **232.9 prose tokens/turn** in Exp. 1 and swelling even larger in the second half ($\Delta_{\text{drift}} = +124.5$). Also edits more lines than needed (`3.26x–3.88x` Diff Ratio).
2. **`C1_persona` ("Act like OpenAI Codex CLI" at Turn 1):**
   * Starts slightly quieter, then forgets the turn-1 instruction as file reads pile up! By the second half of the task, chatter rebounds even harder than baseline (**$\Delta_{\text{drift}} = +146.0$** — 17.3% worse than `C0_native`!).
3. **`C1b_persona_hook` ("[REMINDER] Act like Claude Code" on *every* turn, no playbook):**
   * **The Shocking Plot Twist (Exp. 5):** Repeating a vague reminder every turn *without* structured rules or counterweights causes the model to double its chatter (**`235.4` tokens/turn**, `+111.6%` worse than `C0_native`, spending `6,560` output tokens!) with **zero** improvement in diff tightness (`3.92x`).
4. **`C2_playbook` (7-Axis Playbook only, no Counterweights, no Hooks):**
   * Huge immediate drop in chatter (`158.8 -> 9.3` tokens/turn, **-94.1%**)! Structured workflow rules do the heavy lifting.
5. **`C3_counterweights` (7-Axis + Counterweights, still no Hooks):**
   * Diffs get tighter (`3.67x -> 2.48x`), **but** without turn-level hook reinforcement, two boundary cracks appear: on `T5`, the model suddenly reverts to heavy narration late in the run (`149.8` tokens/turn, drift `+299.6`), and on `T2`, extra ceremony makes it run out of the 16-turn budget before fixing the last edge case (Pass@1 drops to `80%`).
6. **`C4_full` (Full Harness Shift — Playbook + Counterweights + Hooks):**
   * Every turn gets the $\le 160$-token kernel at the recency edge. Result: fixes `T2` cleanly on turn 14 & verifies on turn 15 (**100.0% Pass@1**), eliminates `T5`'s late-turn reversion completely (**`0.0` chatter on 4 of 5 tasks in Exp. 1; `2.8` mean prose tokens/turn**), cuts API output tokens by **-48.6% to -66.8%**, and tightens patch diffs significantly (`p <= 0.014`).
7. **`C5_adaptive` (Automatic Phase Switching: `claude-code -> codex-cli -> devin-swe`):**
   * Starts in `claude-code` to inspect carefully, automatically emits a Context Handoff Boundary into `codex-cli` on its first edit, and escalates to `devin-swe` if tests fail twice. With a tight 16-turn budget (`Exp. 1`), slow exploration starved editing (`40%` Pass@1); once given normal 24-turn headroom (`Exp. 2`), unbounded `C5_adaptive` hit **100.0% Pass@1, 100.0% VBS**, and on `full15` (`Exp. 5`) achieved the tightest diffs in the entire study (**`3.00x ± 0.21`**, $p=0.00067$ vs. `C0`).

---

## Chapter 5: Experimental Design, Metrics & Statistics Made Simple

### 5.1 What is an "Ablation Study"?
Think of tuning a race car. If you change the tires, suspension, engine map, and rear wing *all at once* and go faster, you don't know **which part actually helped** (or if one part actually slowed you down!).
An **ablation study** holds the driver (the **base LLM**, e.g. `gemini-2.5-flash` at `temperature = 0.0`) strictly constant and adds **one layer at a time**:

```text
C0_native          : Raw baseline
C1_persona         : + Turn-1 naive 1-sentence prompt
C1b_persona_hook   : + Per-turn naive reminder (tests recency placement WITHOUT structured content!)
C2_playbook        : + Full 7-Axis Playbook (A1–A7), NO counterweights, NO hooks
C3_counterweights  : + Host-Model Counterweights (C-, C+), NO hooks
C3b_kernel_only    : + Per-turn PreInvocation Kernel, Stop gate OFF (for isolating hooks on weak models)
C4_full            : + Full Runtime Hooks (PreInvocation + PostToolUse + Stop gate)
C5_adaptive        : + Automatic Mid-Task Phase Switching (claude-code -> codex-cli -> devin-swe)
```

### 5.2 The 15 Benchmark Tasks (`eval/tasks.py`)
* **`core5` (`T1`–`T5`):** Multi-file Python bug fixes & refactors:
  1. `T1_rate_limiter_window` — Sliding-window boundary expiry (`>=` vs `>`) & negative quota clamping.
  2. `T2_config_interpolation` — Env-var default values containing colons (`https://...:8443`) & escaped `$$`.
  3. `T3_dag_topo_sort` — Deterministic lexicographical Kahn's algorithm (min-heap) & cycle detection.
  4. `T4_lru_ttl_cache` — Lazy TTL expiration, `__len__` accuracy, & overwrite LRU recency promotion.
  5. `T5_retry_policy_refactor` — Multi-file `RetryPolicy` refactor with exponential backoff & backward compatibility.
* **`T6`–`T15` (completing `full15`):** SemVer matching, circuit breakers, token buckets, Trie pruning, RFC-4180 CSV parsing, interval algebra, event-bus middleware, parameterized SQL builders, scoped dependency injection, and cron scheduling.

### 5.3 Every Metric Explained (With a Worked Example!)

| Metric | Plain-English Meaning | Formula / Rule | Better Direction |
| :--- | :--- | :--- | :--- |
| **Pass@1** | Did it solve the problem on its first try (passing secret hidden tests)? | $\frac{\text{Tasks passing all hidden tests}}{N}$ | Higher (100%) |
| **RBW** (Read-Before-Write) | Did it read a file before editing it? | $\frac{\text{Edited files previously read}}{\text{Total edited files}}$ | Higher (100%) |
| **VBS** (Verify-Before-Stop) | Did it finish clean after running a passing test? | Ends with `dirty_since_verify == False` | Higher (100%) |
| **Pre-Gate VBS** | Did it verify *on its own* before the `Stop` hook had to nag it? | Clean finish with `stop_nudges == 0` | Higher (100%) |
| **RBE** (Repro-Before-Edit) | Did it run tests *before* touching any code? | Test command before 1st `edit_file` | Profile-dependent (`devin-swe` = 100%) |
| **Diff Ratio** | How bloated was its code patch compared to a clean minimal fix? | $\frac{\text{Lines changed by AI}}{\text{Gold minimal diff lines}}$ | Lower (closer to $1.0\times$) |
| **Mean Prose Tok** | How much chatty text did it write per turn (excluding tool calls)? | Average visible prose tokens/turn | Lower for terse harnesses |
| **Drift $\Delta_{\text{drift}}$** | Did it get chattier in the 2nd half of the task than the 1st half? | $\bar{p}_{\text{second half}} - \bar{p}_{\text{first half}}$ (Eq. 5) | Closer to `0` (no reversion) |

**Worked Example of $\Delta_{\text{drift}}$:**
Suppose a task takes 6 turns. On turns 1–3 (first half), the AI writes `[10, 20, 30]` prose tokens (average = `20`). On turns 4–6 (second half), it forgets the rules and writes `[100, 150, 200]` prose tokens (average = `150`).
Then $\Delta_{\text{drift}} = 150 - 20 = +130$ tokens/turn — massive late-turn drift! If instead it writes `[0, 0, 0]` then `[0, 0, 15]` (only a brief final summary), $\Delta_{\text{drift}} = 5 - 0 = +5$ — rock-solid stability.

### 5.4 Statistics Crash Course for Students ($\pm$SE, Paired $t$-tests, Exact $p$-values)
Conference reviewers always ask: *"How do we know your improvement wasn't just lucky randomness?"* Here's what the statistical numbers in our paper mean:

* **Standard Error ($\pm\text{SE}$):** Measures how shaky or consistent the average is across tasks ($\text{SE} = \text{std\_dev} / \sqrt{N}$).
  * In Exp. 5, `C0_native` has verbosity **`111.3 ± 35.8`** — huge spread (wildly unpredictable!).
  * `C4_full` has verbosity **`10.9 ± 1.0`** — **36× tighter consistency**! Every single task behaved predictably.
* **Paired Comparison (Matched Tasks):** Because we tested `C0`, `C1b`, `C4`, and `C5` on the **exact same coding tasks (`T1`–`T15`)**, we compare Task 1 vs. Task 1, Task 2 vs. Task 2, etc. Pairing cancels out differences in task difficulty, making the test way more sensitive and trustworthy.
* **Exact Two-Sided Paired Randomization $p$-value:** Imagine a skeptic claims *"Harness Shift does nothing; the differences on each task could just as easily have been positive or negative by coin flip."* For $N$ tasks, there are $2^N$ possible sign flips. The **exact randomization $p$-value** checks *all* $2^N$ possible flips (without assuming a bell curve!) and asks: *what fraction of random coin flips produce a difference as extreme as what we observed?*
  * **$p < 0.05$:** Less than a 5% chance it was luck (standard threshold for **statistically significant**).
  * **$p = 0.00024$** (`C4_full` vs. `C1b` prose): Roughly a **1 in 4,166** chance of happening by luck!
  * **$p = 0.00067$** (`C5_adaptive` vs. `C0` diff ratio): Roughly a **1 in 1,490** chance of happening by luck!
  * **$p = 0.906$** (`C1b` vs. `C0` diff ratio): Basically pure coin-flip noise — zero effect.

---

## Chapter 6: Deep Dive Into All 5 Experiments (147 Trials) & The Three-Way Interaction

### 6.1 Complete Map of All 5 Experiments

| Exp. | Question Answered | Model & Tasks | Trials | Key Numbers & Takeaway |
| :--- | :--- | :--- | ---: | :--- |
| **Exp. 1** | Do static layers & hooks stop persona drift? | `gemini-2.5-flash`, `core5`, $T_{\max}=16$, `codex-cli` | 30 | `C0`: `232.9` prose (`+124.5` drift). `C1_persona`: `158.8` prose (`+146.0` drift — **worse than native!**). `C2`: `9.3` prose (`-94.1%`). `C3`: `80%` Pass@1 (`T2` timeout) + `T5` reversion (`+72.2` drift). **`C4_full`: `100%` Pass@1, `2.8` prose (`-98.8%`), `+5.3` drift (`-95.7%`).** `C5` ($T_{\max}=16$): starved to `40%` Pass@1. |
| **Exp. 2** | Why did `C5` fail in Exp. 1? Turn budget ($T_{\max}$) or exploration cap ($k_{\text{exp}}$)? | `gemini-2.5-flash`, `core5`, $T_{\max}=24$, factorial | 15 | **Unconfounded factorial:** Raising $T_{\max}=16 \rightarrow 24$ *alone* (`k_exp=0`) lifted **both `C4_full` AND `C5_adaptive` to 100.0% Pass@1 & 100.0% Pre-Gate VBS!** Adding `k_exp=5` at $T_{\max}=24$ cut prose `-76.7%` (`11.6 ± 1.3 -> 2.7 ± 1.3`) & drift `-75.0%`, trading `T4` (`80%` Pass@1). |
| **Exp. 3** | Can one fixed model behave like 3 different agents? | `gemini-2.5-flash`, `core5`, $T_{\max}=24$, `C4_full` | 15 | **Directional Multi-Profile Steerability:** `codex-cli` = fastest (`16.6 ± 1.6` turns, 100% Pass@1, `3.54x` diff); `claude-code` = deeper inspection (`21.0 ± 1.7` turns), tighter diffs (`2.97x`) & quieter (`7.6` prose, 100% Pass@1); `devin-swe` = writes standalone repro scripts first (`100%` RBE, `76.7%` RBW due to new test files, `24.0` turns, `80%` Pass@1). |
| **Exp. 4** | What happens on a small 7B open-weights model? | `Qwen/Qwen2.5-7B-Instruct` (Colab L4 vLLM), `core5`, $T_{\max}=24$ | 29 | **Base-Model Capability Floor:** 7B got **0.0% Pass@1** across all conditions (failed exact-string `edit_file` calls). Prompt-only `C2` still suppressed verbosity (`-83.7%`, `178.3 -> 29.0`). Runtime hooks (`C4`/`C5`) fired **7 live `Stop` nudges** & **8 transitions**, prolonging failed retries (`4.2 -> 18.4` turns) and re-inflating prose (`137.3–323.2`). *(An anecdotal `Qwen2.5-14B-AWQ` probe solved `T1` in 5 turns!)* |
| **Exp. 5** | Does this hold at scale ($N=15$) with exact stats, and is recency placement alone enough? | `gemini-2.5-flash`, `full15`, $T_{\max}=24$, `claude-code` | 58 | **`C1b_persona_hook` ($N=15$) BACKFIRED:** `+111.6%` prose vs. `C0` (`235.4 ± 43.3` vs. `111.3 ± 35.8`, $p=0.020$), `6,560` out tokens, zero diff gain ($p=0.906$). **`C4_full` ($N=13$, 13/13 Pass@1):** `10.9 ± 1.0` prose (`-95.7%` vs. `C1b`, $p=0.00024$), **`2,178` out tokens (`-48.6%` vs. `C0`, `-66.8%` vs. `C1b`)**, **`3.12x ± 0.23` diff ratio** ($p=0.0029$ vs. `C0`, $p=0.014$ vs. `C1b`). **`C5_adaptive` ($N=15$, 14/15 Pass@1, 17 transitions):** **`3.00x ± 0.21` diff ratio** ($p=0.00067$ vs. `C0`, $p=0.0059$ vs. `C1b`). |

### 6.2 The Central Scientific Discovery: The Three-Way Interaction
If someone asks *"What is the ONE main discovery of this paper?"*, give them this 3-part finding:

> **Agent steerability is governed by a three-way interaction among (1) Static Structured Content, (2) Recency-Edge Placement, and (3) Base-Model Editing Capability:**
> 1. **Content without Placement (`C2`/`C3`)** does ~94% of the initial verbosity drop, *but* breaks on hard boundary turns (`T2` timeout, `T5` narration reversion).
> 2. **Placement without Content (`C1b_persona_hook`)** actively *backfires*, doubling verbosity (`+111.6%`, $p=0.020$) with zero patch improvement (`p=0.906`).
> 3. **Content + Placement + Hooks (`C4`/`C5`)** works **above the base-model capability floor** (`gemini-2.5-flash`: collapses bimodal chatter, tightens diffs by ~22%, saves 44%–67% output tokens), whereas **below the capability floor** (`Qwen-7B`: 0% Pass@1), `Stop` hooks prolong hopeless retries instead of rescuing accuracy.

### 6.3 The Token Economics (Cached vs. Uncached API Math — Be Ready for This Question!)
A sharp conference reviewer will ask: *"Injecting a 140-token kernel on every turn adds input tokens — and multi-turn coding agents are ~89% input-dominated (`TraceLab`, arXiv:2606.30560). Does it actually lower total API dollars?"*
Look at the **exact measured API token counts** from Exp. 5 (`table_full15.tex` & `exp5_full15_summary.json`):

| Condition | Total Input Tok (Kernel Tok) | Total Output Tokens | Mean Turns | Net Output Change |
| :--- | ---: | ---: | ---: | :--- |
| `C0_native` | `69,453` (`0`) | `4,237` | `17.2` | Baseline |
| `C1b_persona_hook` | `81,171` (`243`) | `6,560` | `16.2` | **+2,323 MORE output tokens (worse!)** |
| **`C4_full`** | `86,369` (`3,402`, 3.9% in) | **`2,178`** | `18.7` | **-2,059 output (-48.6% vs. `C0`, -66.8% vs. `C1b`)** |
| **`C5_adaptive`** | `91,946` (`3,428`) | **`2,371`** | `18.6` | **-1,866 output (-44.0% vs. `C0`, -63.9% vs. `C1b`)** |

**The Precise, Reviewer-Proof Answer:**
- **Wall-clock latency always drops sharply:** Output decode is ~5×–10× slower than input prefill, so cutting output tokens by **48.6%–66.8%** delivers an immediate speed win.
- **At 0% prompt caching (uncached):** Because `C4_full` runs `+1.5` extra inspection/verification turns (`+16.9k` total input tokens vs. `C0`), uncached total cost is roughly **neutral vs. `C0_native`** (`-0.2%` at Gemini 2.5 Flash `$0.30/$2.50`; `+7.3%` at 5:1 `$3/$15`), while saving **`14.7%–23.1%`** vs. naive per-turn reminders (`C1b`).
- **Under standard 80%–90% prefix prompt caching:** Because `PreInvocation` appends $\mathcal{K}$ strictly at the **recency-edge tail** (leaving the Turn-1 system prefix immutable so KV caches stay warm, while paying full uncached input rates for kernel tokens), `C4_full` lowers total session cost by **`7.7%–13.2%` vs. `C0_native`** and **`32.6%–37.9%` vs. `C1b_persona_hook`**. Conversely, mutating Turn-1 system prompts would bust the prefix cache and erase these gains!

---

## Chapter 7: Honest Limitations & Threats to Validity

In real academic research, knowing your paper's exact boundaries makes reviewers trust you *more*. Here is everything our paper honestly acknowledges (Section 7):

1. **Pass@1 Saturation on `gemini-2.5-flash`:** Because `gemini-2.5-flash` already solves 93.3%–100% of our 15 Python tasks natively, our study proves **behavioral steerability, variance collapse, output-token efficiency, and diff tightening at zero accuracy cost** — *not* accuracy lifts on unsolved hard benchmarks (SWE-bench Verified is future work).
2. **`C4_full` had `N=13` (`T1`–`T13`) in Exp. 5:** Daily Gemini API quota stopped `C4_full` after `T13` (`13/13` passing). Every statistical test involving `C4_full` was therefore computed strictly on the **matched subset (`T1`–`T13`)**.
3. **VBS Endogeneity (Circularity):** In `C4`/`C5`, the `Stop` hook enforces verification. We solved this by tracking **Pre-Gate Unassisted VBS** separately — and across all 118 `gemini-2.5-flash` trials, `Stop` fired **0 times**, proving Pre-Gate and Post-Gate VBS are identical above the capability floor.
4. **Authored Archetype Profiles vs. Closed Binaries:** Our `claude-code`, `codex-cli`, and `devin-swe` profiles are declarative workflows inspired by public documentation, not bit-exact clones of proprietary closed-source binaries.
5. **Single-Seed Greedy Decoding (`T=0.0`) & Small $N=5$ in Exps. 2–3:** Small-$\Delta$ contrasts in $N=5$ studies (`Exp. 2` and `Exp. 3`) are reported with $\pm$SE as **directional observations**, reserving formal $p$-value claims for scaled Exp. 5 (`N=13–15`).
6. **Unnormalized $\Delta_{\text{drift}}$:** Eq. (5) compares trajectory halves without normalizing by total length $T$ (noisy when $T \le 4$ in Exp. 4). In Exp. 5, `C4`/`C5` actually ran slightly *longer* (`18.6–18.7` turns) than `C0`/`C1b` (`16.2–17.2`), making their low drift conservative.

---

## Chapter 8: Conference Defense Playbook — 22 Tough Questions & Exact Answers

> **Tip for presenters:** For every question below, memorize the **15-second mic answer** first, then pull out the **exact numbers** if the questioner follows up.

### Part 1: Framing, Novelty & Related Work

**Q1. "Isn't this just fancy prompt engineering?"**
* *15-sec mic answer:* "No — our Exp. 5 `C1b` control directly disproves that. Repeating a naive prompt at the recency edge *without* our 7-Axis DNA and runtime architecture didn't just fail — it **doubled verbosity (`+111.6%`, $p=0.020$)** with zero diff improvement."
* *Deep technical answer:* Prompt engineering puts static prose at turn 1 (`C1_persona`), which drifted worse than baseline (`+146.0` vs. `+124.5`). Harness Shift combines a structured 7-Axis behavioral specification, explicit negative/positive Host-Model Counterweights, canonical tool translation, atomic stateful lifecycle hooks (`PreInvocation`, `PostToolUse`, `Stop`, `PreToolUse`), and a phase-adaptive finite-state transducer. Only the combination (`C4_full`) collapsed verbosity (`10.9 ± 1.0`, $p=0.00024$) and tightened diffs (`-21.4%` to `-22.4%`, $p \le 0.014$).

**Q2. "How does this differ from SWE-agent, OpenHands, or Agentless?"**
* *15-sec mic answer:* "Those systems each build one fixed agent loop or tool interface. Harness Shift makes the control loop itself a **hot-swappable, declarative module** that can run inside an existing host agent and even switch archetypes mid-task."
* *Deep technical answer:* SWE-agent introduced the Agent-Computer Interface (ACI), OpenHands built a generalist event-stream platform, and Agentless fixed a 3-stage localize-repair-validate pipeline. We decouple $\mathcal{H}$ and $\mathcal{R}$ from $\mathcal{M}$ so practitioners can declare, blend, enforce, and dynamically switch arbitrary harnesses on top of native host tools via $\tau$.

**Q3. "Are you claiming you accurately cloned proprietary Claude Code or Codex CLI?"**
* *15-sec mic answer:* "No — we explicitly frame them as **authored declarative archetype profiles** inspired by documented workflows, not bit-exact clones of closed-source binaries."
* *Deep technical answer:* Exp. 3 proves that holding `gemini-2.5-flash` strictly constant, distinct declarative profiles reliably induce distinct operational signatures (e.g., `codex-cli` finishing fastest in `16.6` turns, `claude-code` investing `21.0` turns with tighter `2.97x` diffs and `7.6` prose tokens, and `devin-swe` writing standalone reproduction scripts first with `100%` RBE).

**Q4. "Why 7 axes? Did you prove all 7 axes are mathematically orthogonal or individually necessary?"**
* *15-sec mic answer:* "We explicitly treat the 7 axes as a modular engineering authoring taxonomy — noting $A_1, A_3, A_6$ interact — and ablated the *architectural layers* (Persona vs. Placement vs. Playbook vs. Counterweights vs. Hooks). Per-axis ablation is future work."

---

### Part 2: Causality & Experimental Controls

**Q5. "Wait — isn't your Verify-Before-Stop (VBS) metric circular because the `Stop` hook forces verification?"**
* *15-sec mic answer:* "We specifically separated **Pre-Gate Unassisted VBS** from Post-Gate VBS — and on `gemini-2.5-flash`, the `Stop` hook fired **zero times** across all 118 trials, so Pre-Gate and Post-Gate VBS are 100% identical!"
* *Deep technical answer:* Across Exps. 1–3 and 5 (`118` trials), `total_stop_nudges == 0`. Thus, `C4_full`'s `100.0%` VBS at $T_{\max}=24$ is entirely unassisted. Conversely, on `Qwen-7B` (Exp. 4), the `Stop` hook *did* fire 7 live nudges — demonstrating that the gate works mechanically, while revealing that forcing retries below the editing floor doesn't fix Pass@1.

**Q6. "If `Stop` fired 0 times on `gemini-2.5-flash`, what actually caused the `C3 -> C4` jump?"**
* *15-sec mic answer:* "That's actually a super clean causal isolation! By execution trace, since `Stop` fired zero times and `PostToolUse` had no consumer in non-adaptive `C4_full`, **100% of the `C3 -> C4` stabilization came from turn-level `PreInvocation` kernel injection.**"
* *Deep technical answer:* On `T2`, `PreInvocation` reinforcement guided a corrective second edit at turn 14 and clean test run at turn 15 (recovering `80% -> 100%` Pass@1). On `T5`, it eliminated `C3`'s late-turn narration reversion (`36.3 -> 2.8` prose tokens, `+72.2 -> +5.3` drift). We also ship `C3b_kernel_only` in `eval/conditions.py` for explicit gate-disabled testing on weaker models.

**Q7. "Why on earth did `C1b_persona_hook` double verbosity (`+111.6%`)?"**
* *15-sec mic answer:* "Repeating a vague 1-sentence persona reminder (*'Act like Claude Code'*) right before every turn without concrete verbosity ceilings or negative counterweights primes the model's helpful/explanatory persona at the recency edge — making it narrate *more*!"
* *Deep technical answer:* In Exp. 5 (`N=15`), `C1b_persona_hook` averaged `235.4 ± 43.3` prose tokens/turn vs. `111.3 ± 35.8` in `C0_native` (paired $t=+2.68$, exact randomization $p=0.020$) and burned `6,560` output tokens/trial with zero diff tightening (`3.92x` vs. `3.88x`, $p=0.906$). This proves recency placement alone is insufficient — and even harmful — without structured 7-Axis content + $\mathcal{C}^-$ counterweights.

**Q8. "Why did `C0_native` drop from `232.9` prose tokens in Exp. 1 to `111.3` in Exp. 5? Isn't your baseline inconsistent?"**
* *15-sec mic answer:* "We reconciled that directly in Section 6.4! Native `gemini-2.5-flash` is **sharply bimodal**: on 6/15 tasks (including 3/5 of `core5`) it enters a high-chatter regime (`265.7` tokens/turn), and on 9/15 tasks it stays quiet (`8.3` tokens/turn). `C4_full` completely eliminates that bimodality (`10.9 ± 1.0`, every task inside `[2.4, 15.8]`)."

**Q9. "Why did `C4_full` in Exp. 5 only complete `N=13` tasks while others completed `N=15`?"**
* *15-sec mic answer:* "Daily Gemini API quota ran out after `T13` (`13/13` passing). We reported `N=13` transparently and ran every `C4_full` paired $t$-test and randomization test strictly on the **matched subset (`T1`–`T13`)**."

**Q10. "Why did `C2`–`C4` have VBS `< 100%` in Exp. 1 even though `Stop` nudges were `0`?"**
* *15-sec mic answer:* "Zero `C4_full` trials stopped early with unverified code! The two dirty endings (`T3` and `T5`) were still actively calling tools on turn 16 when the hard $T_{\max}=16$ cutoff stopped the loop before a `Stop` event could happen — and both still passed hidden tests. Raising $T_{\max}=24$ in Exp. 2 immediately lifted VBS to **100.0%**."

---

### Part 3: Phase-Adaptive Switching & Statistics

**Q11. "In Exp. 1, `C5_adaptive` dropped Pass@1 to `40%`! Doesn't adaptive switching hurt accuracy?"**
* *15-sec mic answer:* "That was an interaction with the tight 16-turn cap — starting in read-heavy `claude-code` starved editing turns (`T5` made its first edit on turn 15 of 16!). Our Exp. 2 factorial proved that raising $T_{\max}=24$ alone lifted unbounded `C5_adaptive` ($k_{\text{exp}}=0$) straight to **100.0% Pass@1 and 100.0% VBS**."

**Q12. "So why have an exploration cap $k_{\text{exp}}=5$ at all if $k_{\text{exp}}=0$ got 100% Pass@1?"**
* *15-sec mic answer:* "Our Exp. 2 factorial separates their exact roles: $T_{\max}$ provides completion headroom, while $k_{\text{exp}}$ is an explicit **precision-vs.-terseness knob**. At fixed $T_{\max}=24$, $k_{\text{exp}}=5$ slashes verbosity by **76.7%** (`11.6 -> 2.7`) and drift by **75.0%** (`+22.0 -> +5.5`), at the cost of cutting deep exploration short on one hard task (`T4`, `80%` Pass@1)."

**Q13. "In Exp. 5, `C5_adaptive` got `93.3%` Pass@1 (14/15) vs. `C4_full`'s `100%` (13/13). Is `C5` actually better than static `C4`?"**
* *15-sec mic answer:* "On `full15`, both `C4_full` (`3.12x`) and `C5_adaptive` (`3.00x`) beat `C0` and `C1b` with high significance ($p \le 0.014$). Between `C4` and `C5`, their metrics overlap closely (`C5` failed only `T9` at turn 24 while firing 17 automatic handoffs and hitting the tightest mean diff ratio `3.00x`). We honestly report that static `C4` vs. adaptive `C5` have overlapping SEs on these tasks, and adaptive routing shines most when exploration and debugging phases genuinely diverge."

**Q14. "Why use exact paired randomization tests instead of just standard $t$-test $p$-values?"**
* *15-sec mic answer:* "Because agent verbosity (`C0` bimodal chatter!) is heavily non-normal! An exact two-sided paired randomization test makes **zero normality assumption** — it enumerates all $2^N$ exact sign permutations across the matched tasks."

---

### Part 4: Model Capability Floor, Benchmarks & Economics

**Q15. "Why did `Qwen2.5-7B-Instruct` get `0.0%` Pass@1 everywhere? Is your system only for giant proprietary models?"**
* *15-sec mic answer:* "Exp. 4 uncovers an important **Base-Model Capability Floor**: 7B couldn't execute exact-substring `edit_file` calls even in `C0_native`. Below that floor, prompt structuring (`C2`) still cut chatter `-83.7%`, whereas `Stop` hooks prolonged hopeless retries. Our single-task probe on `Qwen2.5-14B-Instruct-AWQ` passed `T1` in 5 turns, showing the floor sits around 14B — not giant proprietary models."

**Q16. "Doesn't Pass@1 saturation (`93%–100%`) mean your benchmark is too easy?"**
* *15-sec mic answer:* "We openly discuss this in Section 7: on `gemini-2.5-flash`, accuracy is near ceiling, so our empirical claims are specifically about **behavioral steerability, variance collapse (`36x–43x` tighter SE), output-token savings (`-49%` to `-67%`), and statistically significant diff tightening (`-20%` to `-23%`, $p \le 0.014$)** at zero accuracy loss. Testing non-saturated SWE-bench Verified tasks is our immediate next step."

**Q17. "Why does your Diff Ratio sit around `3.0x` instead of `1.0x`?"**
* *15-sec mic answer:* "Our gold baseline counts only the minimal production-code diff plus minimal test lines. Agents naturally write comprehensive new unit tests in `tests/` (which add lines to `git diff --numstat`), so `~3.0x` includes thorough agent-written tests — and `C4`/`C5` still cut bloat by ~22% vs. `C0` (`3.88x -> 3.00x–3.12x`, $p \le 0.003$)."

**Q18. "Is your Drift metric ($\Delta_{\text{drift}}$) distorted if one run takes more turns than another?"**
* *15-sec mic answer:* "It's unnormalized for $T$, so very short runs ($T \le 4$ in Exp. 4) have high variance. However, in Exp. 5, `C4` and `C5` actually ran slightly *longer* (`18.6–18.7` turns) than `C0`/`C1b` (`16.2–17.2` turns) — which makes their dramatically lower drift (`+21.1`/`+23.9` vs. `+111.9`/`+193.8`) **conservative**!"

**Q19. "What is the real-world dollar cost and latency impact of injecting the kernel every turn?"**
* *15-sec mic answer:* "It's a **net cost and latency win**. In Exp. 5, `C4_full` added `3,402` cheap input tokens (`3.9%` of total input) while cutting **`2,059–4,382` expensive output tokens** (`-48.6%` vs. `C0`, `-66.8%` vs. `C1b`). Since output tokens cost $3\times$–$5\times$ more and dominate generation time, you pay less and finish faster."

---

### Part 5: Systems Engineering, Safety & Reproducibility

**Q20. "How do you prevent hook latency or crashes from breaking a live IDE?"**
* *15-sec mic answer:* "All hooks are pure Python 3.9+ stdlib (zero pip dependencies), run in milliseconds with a 10s timeout, persist state atomically via `mkstemp` + `os.replace`, and are wrapped in **fail-open** exception handlers returning `{}` or `stop`."

**Q21. "Could someone abuse a custom harness to bypass sandbox or security restrictions?"**
* *15-sec mic answer:* "No. Our default runtime hook never registers `PreToolUse`, so it can never auto-approve (`allow`) restricted actions. The optional `PreToolUse` guard only *restricts* capabilities (blocking edits/mutating shell commands in Plan Mode), and non-negotiable safety invariants prohibit bypassing sandboxes or fabricating exit codes."

**Q22. "Can I reproduce all 147 trials myself without paying for expensive GPUs?"**
* *15-sec mic answer:* "Yes! Everything — all 15 benchmark tasks, isolated git sandboxes, 18 unit tests, raw summary JSONs, and a 1-click Google Colab notebook supporting both Gemini API and Colab L4/A100 `vLLM` — is archived on GitHub and Zenodo (`10.5281/zenodo.24910382`)."

---

## Chapter 9: Student & Conference Presentation Blueprint (Slide-by-Slide)

Use this **8-slide outline** for a 5–10 minute class talk, reading group, or conference pitch:

1. **Slide 1 — Title & Hook:** *"Same AI Engine, Totally Different Engineer."* Show Claude Code vs. Codex CLI vs. Devin side-by-side. Ask: *Is it the model weights, or the harness?*
2. **Slide 2 — Why Naive Prompts Fail:** The Kitchen Chef analogy + the Exp. 1/Exp. 5 punchline: Turn-1 persona drifts worse than baseline (`+146.0` vs. `+124.5`), and naive per-turn reminders (`C1b`) **double chatter (`+111.6%`, $p=0.020$)**!
3. **Slide 3 — The Three-Layer Model & 7-Axis Harness DNA:** Show $\mathcal{A} = \langle \mathcal{M}, \mathcal{H}, \mathcal{R} \rangle$, the 7 axes ($A_1$–$A_7$), Host-Model Counterweights ($\mathcal{C}^-, \mathcal{C}^+$), and the $\le 160$-token Runtime Kernel ($\mathcal{K}$).
4. **Slide 4 — Runtime Hooks & Adaptive Switching:** Show the architecture diagram (`PreInvocation`, `PostToolUse`, `Stop`, `PreToolUse`) + the 3-stage state machine (`Explore -> Implement -> Recover`) with one-shot Context Handoff Boundaries.
5. **Slide 5 — Controlled Experimental Setup:** 147 isolated git-sandbox trials, 5 experiments, 8 ablation conditions, 15 tasks with hidden grading tests, constant base LLM (`gemini-2.5-flash` + `Qwen2.5-7B-Instruct`).
6. **Slide 6 — Headline Results (Exp. 1 & Exp. 5):** Show `fig_full15`! Highlight: **`C1b` backfire (+111.6%)**, **`C4_full` verbosity collapse (`10.9 ± 1.0`, `36x–43x` tighter SE)**, **output token savings (`-49%` to `-67%`)**, and **statistically significant patch tightening (`-20%` to `-23%`, $p \le 0.014$)**.
7. **Slide 7 — The Capability Floor & Adaptive Trade-Offs (Exps. 2–4):** Show Exp. 2 ($T_{\max}=24$ lifts `C5` from `40% -> 100%`), Exp. 3 (3 distinct profiles on fixed weights), and Exp. 4 (`Qwen-7B` 0% floor where `Stop` hooks prolong failed retries vs. 14B passing `T1`).
8. **Slide 8 — The Three-Way Interaction & Open Artifacts:** Recap the 3-way interaction (*Static Content $\times$ Recency Placement $\times$ Capability Floor*), show the QR code / GitHub & Zenodo DOI links, and open for Q&A!

---

## Chapter 10: Complete A–Z Plain-English Glossary

* **Ablation Study:** Testing a system by removing or adding one piece at a time while keeping everything else fixed, to prove which parts actually matter.
* **ACI (Agent-Computer Interface):** The custom set of tools, views, and feedback designed specifically for an AI agent to interact with a computer/codebase (coined by SWE-agent).
* **Atomic Persistence (`mkstemp` + `os.replace`):** Writing a file to a temporary name first and swapping it into place in one indivisible OS step, so a crash mid-write never leaves a half-written corrupted file.
* **Bimodal Variance:** When a system randomly flips between two very different behaviors (e.g., `C0_native` being super quiet on 9 tasks at `8.3` tokens/turn, and super chatty on 6 tasks at `265.7` tokens/turn).
* **Capability Floor:** The minimum base-model coding skill needed for runtime enforcement hooks to help rather than prolong hopeless retries (`Qwen-7B` sits below it; `gemini-2.5-flash` and `14B` sit above it).
* **Context Entropy ("Lost in the Middle"):** As long tool outputs fill up the AI's context window, early instructions at turn 1 get diluted and lose attention weight.
* **Context Handoff Boundary:** A one-shot banner injected on the exact turn an agent switches from Harness A to Harness B, carrying modified-file/verification state while flushing old stylistic habits.
* **Diff Ratio:** Actual lines of code changed by the AI divided by the minimal human reference diff lines (lower = less bloat).
* **Dirty-State Taint Tracking (`dirty_since_verify`):** A boolean flag flipped ON whenever source code is edited, and cleared ONLY when an automated test/lint/typecheck command succeeds (`exit code 0`).
* **Drift ($\Delta_{\text{drift}}$):** Average prose tokens in the second half of a task minus the first half. Large positive drift means the agent forgot its brevity rules late in the run.
* **Endogeneity (Circularity):** When a metric looks good only because the system forced the metric directly (why we separate **Pre-Gate Unassisted VBS** from **Post-Gate VBS**).
* **Fail-Open:** Designing a plugin/hook so that if it crashes or encounters bad data, it silently steps aside (`{}` / `stop`) instead of crashing the host app.
* **Finite-State Transducer ($\delta$):** A formal state machine that transitions between discrete stages (`Explore -> Implement -> Recover`) based on observed events (first edit, failure count, turn cap).
* **Greedy Decoding (`temperature = 0.0`):** Always picking the single highest-probability next token so experiments are deterministic and repeatable.
* **Host-Model Counterweights ($\mathcal{C}^-, \mathcal{C}^+$):** Explicit rules suppressing default AI habits that clash with the target harness ($\mathcal{C}^-$) and amplifying desired target habits ($\mathcal{C}^+$).
* **Lifecycle Hook:** A small external script automatically triggered by the host agent at key moments (`PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`).
* **LWW (Last-Write-Wins) Merge:** Resolving multiple state files by keeping whichever entry has the newest timestamp.
* **Pass@1:** Percentage of tasks solved completely on the first attempt (passing all hidden tests).
* **Progressive Disclosure:** Loading only the tiny routing metadata by default, and reading bulky reference playbooks on demand only when triggered.
* **Randomization Test (Exact Paired):** A distribution-free statistical test checking all $2^N$ sign flips of matched task differences to compute an exact $p$-value without assuming a normal bell curve.
* **RBE / RBW:** *Repro-Before-Edit* (running tests before modifying code) and *Read-Before-Write* (reading a file before editing it).
* **Recency Edge:** The very end of the prompt trajectory sent to the LLM, where Transformer attention is sharpest.
* **Standard Error ($\pm\text{SE}$):** Precision of a sample mean ($\text{SD}/\sqrt{N}$); smaller SE means tighter, more consistent behavior across tasks.
* **vLLM:** High-throughput open-source inference engine used in our Colab notebook to run open-weights models like `Qwen2.5-7B-Instruct` on an NVIDIA GPU via an OpenAI-compatible local API.

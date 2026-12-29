# ASE 2027 Research Papers Track — Preparation Roadmap

**Target Venue:** 42nd IEEE/ACM International Conference on Automated Software Engineering (**ASE 2027**, CORE A\*, October 24–28, 2027, El Paso, TX, USA)  
**Key Deadlines:**
- **Mandatory Abstract Submission:** **Thursday, March 4, 2027**
- **Full Paper Submission:** **Wednesday, March 10, 2027**

**Official Compliance Rules Verified:**
- **Template:** ACM Primary Article Template (`\documentclass[sigconf,review,anonymous]{acmart}`) — built and verified in [`paper/ase2027.tex`](../paper/ase2027.tex).
- **Page Limit:** Up to **11 pages** main text (including figures, tables, appendices) + up to **2 extra pages** strictly for **Data Availability** and **References**. *(Current draft: **10 pages main body + 1 page Data Availability & References = 11 pages total**, leaving 1–1.5 full pages for the new empirical tables below!)*
- **Mandatory Data Availability Section:** Placed directly after Section 8 (`Conclusion`), anonymized during review.
- **Double-Anonymous Policy:** Zero author names, affiliations, emails, GitHub URLs, Zenodo DOIs, or `.git/` histories in both `ase2027_review.pdf` and `ase2027_anon_artifact.zip`. Automated checks enforced via `make check-ase2027` and `make anon-artifact`.
- **arXiv Policy:** Uploading a named preprint (`paper/arxiv_submission.tar.gz`) to arXiv (`cs.SE` / `cs.AI`) is permitted, **provided it never mentions submission to ASE 2027** (`paper/main.tex` complies strictly).

---

## High-ROI Experimental Upgrades (Jan – Feb 2027)

Every upgrade below directly closes a predictable ASE 2027 Program Committee objection using the 1-click presets already built into [`eval/colab_eval.ipynb`](../eval/colab_eval.ipynb):

| Priority | Experiment & Preset | Reviewer Objection Closed | Trials / Est. Time | How to Run |
| :--- | :--- | :--- | :--- | :--- |
| **P0** *(Do First)* | **`ase_exp5_finish_t14_t15`** (`gemini_api`, `gemini-2.5-flash`) | Eliminates the `N=13/15` quota gap in Exp. 5 so Table 8 & Fig. 4 are a clean **60/60 (`N=15/15`)** | 2 trials (`< 1 min`) | Open `eval/colab_eval.ipynb`, `MODE="gemini_api"`, `EXPERIMENT="ase_exp5_finish_t14_t15"` |
| **P1** *(Huge Impact)* | **`ase_hard5_nonsaturated`** (`hard5`: `T16`–`T20`, multi-file MVCC, incremental build DAG, closure VM, retry DAG scheduler, 3-way patch/merge engine) | Eliminates **"Pass@1 saturation at 100%"** critique by measuring behavioral control *and* solve-rate impact on harder multi-file bugs off ceiling | 20 trials (`~6–8 min`) | `MODE="gemini_api"` (and/or 2nd model), `EXPERIMENT="ase_hard5_nonsaturated"` |
| **P2** *(Huge Impact)* | **`ase_second_model_core5`** (or **`ase_second_model_full15`**) on a **2nd above-floor model** (`Qwen/Qwen2.5-14B-Instruct` on Colab A100 via `colab_gpu_vllm`, OR Claude / GPT-4.1-mini / DeepSeek via `openai_compat_api`) | Eliminates **"single above-floor model family"** critique — proves 3-way interaction generalizes across model families! | 20–60 trials (`6–18 min`) | `MODE="colab_gpu_vllm"` (A100 GPU) or `MODE="openai_compat_api"`, `EXPERIMENT="ase_second_model_core5"` |
| **P3** *(Gold-Standard Bonus)* | **Real SWE-bench Verified Mini-Slice** (`10–20` pure-Python issues from `princeton-nlp/SWE-bench_Verified` via `--swebench-hf`) | Demonstrates external validity on real open-source GitHub repositories (`pallets/flask`, `pytest-dev/pytest`, etc.) | 20–40 trials (`~25–45 min`) | `python3 -m eval.run_benchmark --swebench-hf princeton-nlp/SWE-bench_Verified --swebench-repos pallets/flask pytest-dev/pytest --swebench-limit 10 --conditions C0_native C4_full ...` |

---

## 9-Week Execution Calendar (Dec 30, 2026 → Mar 10, 2027)

- **Week 1 (Dec 30 – Jan 6): Preprint & P0 Completion**
  - [ ] Upload `paper/arxiv_submission.tar.gz` to arXiv (`cs.SE` primary, `cs.AI` cross-list) once endorsement clears (do **not** mention ASE 2027!).
  - [ ] Run `ase_exp5_finish_t14_t15` (`<1 min`) in Colab and merge `T14`–`T15` into `paper/results/exp5_full15_summary.json` → update Table 8 & Fig. 4 to `60/60`.
- **Weeks 2–3 (Jan 7 – Jan 21): Non-Saturated `hard5` Benchmark (`P1`)**
  - [ ] Run `ase_hard5_nonsaturated` on `gemini-2.5-flash` (`C0_native`, `C1b_persona_hook`, `C4_full`, `C5_adaptive`).
  - [ ] Inspect Pass@1, Diff Ratio, verbosity, and failure traces on `T16`–`T20`; add Table 9 (`Exp. 6: Non-Saturated Multi-File Engineering Suite`).
- **Weeks 4–5 (Jan 22 – Feb 5): 2nd Above-Floor Model Replication (`P2`)**
  - [ ] Run `ase_second_model_core5` (or `full15`) on **Colab A100 `Qwen/Qwen2.5-14B-Instruct`** (open-weights above floor!) and/or a 2nd frontier API model (`openai_compat_api`: `gpt-4.1-mini` / `deepseek-chat` / `claude-sonnet-4`).
  - [ ] Verify whether the 3-way interaction (`C1b` backfire + `C4` verbosity collapse + diff tightening) replicates on the 2nd model; add cross-model table to Section 6.
- **Weeks 6–7 (Feb 6 – Feb 20): Optional SWE-bench Verified Slice (`P3`) + Prose Polish**
  - [ ] If compute/quota allows, run 10–15 real SWE-bench Verified issues (`C0_native` vs. `C4_full`) via `eval/swebench_loader.py` and report real-repo external validity.
  - [ ] Update Abstract, Introduction, Results, Threats to Validity, and Conclusion in `paper/body.tex` (automatically updates both `ase2027.tex` and `main.tex`).
- **Week 8 (Feb 21 – Mar 3): Final Audit & Anonymous Artifact Packaging**
  - [ ] Run `python3 -m unittest discover -s tests -v` (confirm all unit tests pass).
  - [ ] Run `cd paper && make check-ase2027 && make anon-artifact` — confirm **0 leaks**, **≤ 11 pages main body + ≤ 2 pages Data Availability & References**, and **0 Overfull warnings**.
  - [ ] Upload `paper/ase2027_anon_artifact.zip` to an anonymous hosting service (e.g., Anonymous Zenodo / Figshare / HotCRP supplementary upload) and paste the anonymous link into `ase2027.tex`'s `Data Availability` section.
- **Submission Week (Mar 4 – Mar 10, 2027):**
  - [ ] **By Thu, Mar 4, 2027:** Register title, abstract, keywords, and conflict-of-interest list on ASE 2027 HotCRP.
  - [ ] **By Wed, Mar 10, 2027:** Upload final `paper/ase2027_review.pdf` and verify PDF preview + line numbers inside HotCRP before closing.

---

## Pre-Submission Desk-Rejection Checklist

- [ ] `make check-ase2027` outputs `PASS: Zero leaks & <= 13 pages`.
- [ ] `make anon-artifact` outputs `PASS: ... 0 leaks`.
- [ ] Main text ends on or before **Page 11**; **Data Availability** + **References** fit within the final **2 pages**.
- [ ] No self-identifying GitHub URLs, Zenodo DOIs, author names, emails, or institution names anywhere in text, figures, footnotes, or PDF metadata.
- [ ] No mention of "ASE 2027" in the public arXiv preprint (`paper/main.tex`).

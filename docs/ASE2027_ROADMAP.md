# ASE 2027 Research Papers Track — Preparation Roadmap

**Target Venue:** 42nd IEEE/ACM International Conference on Automated Software Engineering (**ASE 2027**, CORE A\*, October 24–28, 2027, El Paso, TX, USA)  
**Key Deadlines:**
- **Mandatory Abstract Submission:** **Thursday, March 4, 2027**
- **Full Paper Submission:** **Wednesday, March 10, 2027**

**Official Compliance Rules Verified:**
- **Template:** ACM Primary Article Template (`\documentclass[sigconf,review,anonymous]{acmart}`) — built and verified in [`paper/ase2027.tex`](../paper/ase2027.tex).
- **Page Limit:** Up to **11 pages** main text (including figures, tables, appendices) + up to **2 extra pages** strictly for **Data Availability** and **References**. *(Current v3.0 draft: **11 pages main body + 1 page Data Availability & References = 12 pages total**, 187 controlled trials across 7 experiments!)*
- **Mandatory Data Availability Section:** Placed directly after Section 8 (`Conclusion`), anonymized during review.
- **Double-Anonymous Policy:** Zero author names, affiliations, emails, GitHub URLs, Zenodo DOIs, or `.git/` histories in both `ase2027_review.pdf` and `ase2027_anon_artifact.zip`. Automated checks enforced via `make check-ase2027` and `make anon-artifact`.
- **arXiv Policy:** Uploading a named preprint (`paper/arxiv_submission.tar.gz`) to arXiv (`cs.SE` / `cs.AI`) is permitted, **provided it never mentions submission to ASE 2027** (`paper/main.tex` complies strictly).

---

## Experimental Upgrade Tracker (Dec 30, 2026 – Mar 10, 2027)

| Priority | Experiment & Preset | Status | Key Outcome Integrated in Manuscript |
| :--- | :--- | :--- | :--- |
| **P0** | **`ase_exp5_finish_t14_t15`** (`gemini-2.5-flash`, `T14`–`T15`) | **DONE (Dec 30, 2026)** | Completed Exp. 5 to **`60/60` (`N=15/15`)**: `C4_full` `93.3%` Pass@1, `10.0 ± 1.1` prose (`-95.8%` vs `C1b`), `3.09×` diff ratio, `2,251` output tokens (`-46.9%` vs `C0`). |
| **P1** | **`ase_hard5_nonsaturated`** (`gemini-2.5-flash`, `T16`–`T20`, 19 trials) | **DONE (Dec 30, 2026)** | Added **Exp. 6 (Table 9)**: off-ceiling `80.0%` Pass@1; `C1b` backfire replicates (`+53.0%` prose, `+40.7%` output tokens); `C4_full` matches `80.0%` Pass@1 with `-9.4%` tighter diffs & `-27.6` negative drift; `C5_adaptive` shows exploration starvation re-emergence (`50.0%`). |
| **P2a** | **`ase_second_model_core5`** (`Qwen/Qwen2.5-14B-Instruct` on A100-40GB, 19 trials) | **DONE (Dec 30, 2026)** | Added **Exp. 7 (Table 7)**: confirms exact-edit capability floor persists at 14B (`0.0%` Pass@1), replicates `C1b` backfire (`+59.4%`), lifts RBW (`62.5% -> 85.0%`) & VBS (`25.0% -> 60.0%`), fires 6 live Stop nudges (`13` total across 7B+14B). |
| **P2b** *(Next Optional)* | **2nd *Above-Floor* Frontier Model Family** (`openai_compat_api`: `gpt-4.1-mini` / `deepseek-chat` / `claude-sonnet-4`, OR `gemini-3-flash-preview` on CPU) | **Remaining** | Proves above-floor `C4_full` stabilization + diff tightening replicates on a second proprietary/frontier family (`20` trials, ~6 min). |
| **P3** *(Optional Bonus)* | **Real SWE-bench Verified Mini-Slice** (`10` issues via `--swebench-hf`) + finish `T20` on `C5_adaptive` in Exp. 6 | **Remaining** | Real open-source GitHub repo external validity (`eval/swebench_loader.py` already wired). |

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

# Harness Shift Research Paper (`paper/`)

This directory holds the LaTeX manuscript sources, BibTeX bibliography, vector TikZ figures, and empirical result tables for **Harness Shift: Decoupling Cognitive Control Loops from Coding Agents via Declarative 7-Axis Specifications and Phase-Adaptive Runtime Switching** (**187 controlled isolated git-sandbox trials across 7 experiments, 20 benchmark tasks, and 3 model scales**).

Both the **ASE 2027 Research Papers Track** submission (`ase2027.tex`) and the **arXiv / Zenodo preprint** (`main.tex`) share a single source of truth for Sections 1–8 (`body.tex`), ensuring zero prose or metric drift while strictly separating venue formatting per ASE 2027's preprint policy.

## Quick Build Commands (`make`)

Requires [`tectonic`](https://tectonic-typesetting.github.io/) (`brew install tectonic`) or a standard `pdflatex` + `bibtex` installation:

```bash
cd paper

# 1. Official ASE 2027 Double-Anonymous Review PDF (ACM sigconf, 11+2 page limit)
#    Verifies zero author/institution/repo/DOI leaks AND page count <= 13:
make check-ase2027          # -> ase2027_review.pdf

# 2. Scrubbed Double-Anonymous Replication Artifact ZIP (0 leaks, no .git/):
make anon-artifact          # -> ase2027_anon_artifact.zip

# 3. ASE 2027 Camera-Ready PDF (post-acceptance, named author + DOIs):
make ase2027-camera         # -> ase2027_camera.pdf

# 4. Named arXiv / Zenodo Preprint + Upload Tarball (never mentions ASE 2027):
make arxiv                  # -> main.pdf + arxiv_submission.tar.gz

# 5. Clean generated artifacts:
make clean
```

## Directory Layout

| Path | Description |
| :--- | :--- |
| `ase2027.tex` | Official ASE 2027 Research Track wrapper (`\documentclass[sigconf,review,anonymous]{acmart}` + CCS Concepts + mandatory `Data Availability` section + `ACM-Reference-Format`) |
| `main.tex` | arXiv / Zenodo 2-column preprint wrapper (strictly separate from ASE 2027) |
| `body.tex` | Single-source manuscript body (Sections 1–8) included by both wrappers |
| `references.bib` | Verified BibTeX bibliography (12 peer-reviewed & 2026 citations incl. `AGENTS.md` and `TraceLab`) |
| `results/*.tex` | Auto-generated LaTeX tables and native vector TikZ figures (Tables 3–8, Figures 2–4) |
| `results/*.json` | Exact raw summary JSONs from Experiments 1–5 (147 isolated git-sandbox trials) |

## Submission Roadmap & Defense Docs

- **ASE 2027 Execution Roadmap (Dec 2026 – Mar 2027):** [`../docs/ASE2027_ROADMAP.md`](../docs/ASE2027_ROADMAP.md)
- **End-to-End Paper & Conference Defense Guide:** [`../docs/PAPER_COMPLETE_GUIDE.md`](../docs/PAPER_COMPLETE_GUIDE.md)

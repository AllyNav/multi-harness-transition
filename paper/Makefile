RUN ?= gemini_codex

# Auto-detect tectonic or pdflatex
TECTONIC := $(shell command -v tectonic 2>/dev/null)
PDFLATEX := $(shell command -v pdflatex 2>/dev/null)

.PHONY: pdf anonymous check-anon arxiv ase2027 ase2027-camera check-ase2027 anon-artifact sync-results clean

# ----------------------------------------------------------------------------
# arXiv / Zenodo Preprint (main.tex — never mentions ASE 2027 per CFP policy)
# ----------------------------------------------------------------------------
pdf: main.tex body.tex references.bib results/table_ablation.tex
	@if [ -n "$(TECTONIC)" ]; then \
		$(TECTONIC) -X compile main.tex --keep-intermediates; \
	elif [ -n "$(PDFLATEX)" ]; then \
		pdflatex -interaction=nonstopmode main.tex; \
		bibtex main; \
		pdflatex -interaction=nonstopmode main.tex; \
		pdflatex -interaction=nonstopmode main.tex; \
	else \
		echo "Error: Neither tectonic nor pdflatex found. Run 'brew install tectonic' or compile on Overleaf."; \
		exit 1; \
	fi

arxiv: pdf
	@tar -czf arxiv_submission.tar.gz main.tex body.tex references.bib $(wildcard main.bbl) results/*.tex
	@echo "Created arXiv upload bundle: arxiv_submission.tar.gz"

# ----------------------------------------------------------------------------
# Official ASE 2027 Research Papers Track (ACM sigconf, 11 pp. + 2 refs/data)
# ----------------------------------------------------------------------------
ase2027: ase2027.tex body.tex references.bib results/table_ablation.tex
	@if [ -n "$(TECTONIC)" ]; then \
		$(TECTONIC) -X compile ase2027.tex -o .; \
		mv ase2027.pdf ase2027_review.pdf; \
	elif [ -n "$(PDFLATEX)" ]; then \
		pdflatex -interaction=nonstopmode -jobname=ase2027_review ase2027.tex; \
		bibtex ase2027_review; \
		pdflatex -interaction=nonstopmode -jobname=ase2027_review ase2027.tex; \
		pdflatex -interaction=nonstopmode -jobname=ase2027_review ase2027.tex; \
	else \
		echo "Error: Neither tectonic nor pdflatex found."; \
		exit 1; \
	fi
	@echo "Built ASE 2027 double-anonymous submission PDF: ase2027_review.pdf"

ase2027-camera: ase2027.tex body.tex references.bib results/table_ablation.tex
	@printf '\\def\\CAMERAREADY{1}\\input{ase2027.tex}\n' > _ase_cam_driver.tex
	@if [ -n "$(TECTONIC)" ]; then \
		$(TECTONIC) -X compile _ase_cam_driver.tex -o .; \
		mv _ase_cam_driver.pdf ase2027_camera.pdf; \
	elif [ -n "$(PDFLATEX)" ]; then \
		pdflatex -interaction=nonstopmode -jobname=ase2027_camera '\def\CAMERAREADY{1}\input{ase2027.tex}'; \
		bibtex ase2027_camera; \
		pdflatex -interaction=nonstopmode -jobname=ase2027_camera '\def\CAMERAREADY{1}\input{ase2027.tex}'; \
		pdflatex -interaction=nonstopmode -jobname=ase2027_camera '\def\CAMERAREADY{1}\input{ase2027.tex}'; \
	else \
		rm -f _ase_cam_driver.tex; \
		echo "Error: Neither tectonic nor pdflatex found."; \
		exit 1; \
	fi
	@rm -f _ase_cam_driver.*
	@echo "Built ASE 2027 camera-ready PDF: ase2027_camera.pdf"

check-ase2027: ase2027
	@python3 -c "import re, zlib; raw = open('ase2027_review.pdf', 'rb').read(); parts = [raw.decode('latin1', 'ignore')] + [zlib.decompress(s).decode('latin1', 'ignore') for s in re.findall(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S) if s.startswith(b'x')]; text = '\n'.join(parts); low = text.lower(); leaks = [w for w in ['arunav','ghosh','allynav','madras','22f3001699','24910382','24918702','multi-harness-transition','antigravity-harness-shift'] if w in low]; assert not leaks, f'ASE 2027 DOUBLE-ANONYMOUS LEAK DETECTED: {leaks}'; counts = [int(m) for m in re.findall(r'/Type\s*/Pages\b[^>]*?/Count\s+(\d+)|/Count\s+(\d+)[^>]*?/Type\s*/Pages\b', text) for m in m if m]; pages = max(counts) if counts else len(re.findall(r'/Type\s*/Page\b', text)); assert 1 <= pages <= 13, f'UNEXPECTED ASE 2027 PAGE COUNT (limit 11+2=13): {pages}'; print(f'PASS: Zero leaks & {pages} pages (<= 11+2 ASE 2027 limit) in ase2027_review.pdf')"

anon-artifact:
	@python3 ../scripts/build_anon_artifact.py --output ase2027_anon_artifact.zip

# ----------------------------------------------------------------------------
# Legacy generic double-blind article target
# ----------------------------------------------------------------------------
anonymous: main.tex body.tex references.bib results/table_ablation.tex
	@printf '\\def\\ISANONYMOUS{1}\\input{main.tex}\n' > _anon_driver.tex
	@if [ -n "$(TECTONIC)" ]; then \
		$(TECTONIC) -X compile _anon_driver.tex -o .; \
		mv _anon_driver.pdf main_anonymous.pdf; \
	elif [ -n "$(PDFLATEX)" ]; then \
		pdflatex -interaction=nonstopmode -jobname=main_anonymous '\def\ISANONYMOUS{1}\input{main.tex}'; \
		bibtex main_anonymous; \
		pdflatex -interaction=nonstopmode -jobname=main_anonymous '\def\ISANONYMOUS{1}\input{main.tex}'; \
		pdflatex -interaction=nonstopmode -jobname=main_anonymous '\def\ISANONYMOUS{1}\input{main.tex}'; \
	else \
		rm -f _anon_driver.tex; \
		echo "Error: Neither tectonic nor pdflatex found."; \
		exit 1; \
	fi
	@rm -f _anon_driver.tex _anon_driver.aux _anon_driver.bbl _anon_driver.blg _anon_driver.log _anon_driver.out
	@echo "Built double-blind conference PDF: main_anonymous.pdf"

check-anon: anonymous
	@python3 -c "import re, zlib; raw = open('main_anonymous.pdf', 'rb').read(); parts = [raw.decode('latin1', 'ignore')] + [zlib.decompress(s).decode('latin1', 'ignore') for s in re.findall(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S) if s.startswith(b'x')]; text = '\n'.join(parts).lower(); leaks = [w for w in ['arunav','ghosh','allynav','madras','22f3001699','24910382','24918702','multi-harness-transition'] if w in text]; assert not leaks, f'DOUBLE-BLIND LEAK DETECTED: {leaks}'; print('PASS: Zero author/repo/DOI leaks detected in main_anonymous.pdf')"

sync-results:
	@if [ ! -f "../eval_results/$(RUN)/table_ablation.tex" ]; then \
		echo "Missing ../eval_results/$(RUN)/table_ablation.tex. Run eval/colab_eval.ipynb or eval.run_benchmark first."; \
		exit 1; \
	fi
	cp "../eval_results/$(RUN)/table_ablation.tex" results/table_ablation.tex
	@if [ -f "../eval_results/$(RUN)/fig_ablation.pdf" ]; then \
		cp "../eval_results/$(RUN)/fig_ablation.pdf" results/fig_ablation.pdf; \
	fi
	@echo "Synced results from ../eval_results/$(RUN) into paper/results/"

clean:
	rm -f main.aux main.bbl main.blg main.log main.out main.pdf main_anonymous.* ase2027.aux ase2027.bbl ase2027.blg ase2027.log ase2027.out ase2027_review.* ase2027_camera.* _anon_driver.* _ase_cam_driver.* arxiv_submission.tar.gz ase2027_anon_artifact.zip

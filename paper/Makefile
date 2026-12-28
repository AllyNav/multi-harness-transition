RUN ?= gemini_codex

# Auto-detect tectonic or pdflatex
TECTONIC := $(shell command -v tectonic 2>/dev/null)
PDFLATEX := $(shell command -v pdflatex 2>/dev/null)

.PHONY: pdf anonymous check-anon arxiv sync-results clean

pdf: main.tex references.bib results/table_ablation.tex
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

anonymous: main.tex references.bib results/table_ablation.tex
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

arxiv: pdf
	@tar -czf arxiv_submission.tar.gz main.tex references.bib $(wildcard main.bbl) results/*.tex
	@echo "Created arXiv upload bundle: arxiv_submission.tar.gz"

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
	rm -f main.aux main.bbl main.blg main.log main.out main.pdf main_anonymous.aux main_anonymous.bbl main_anonymous.blg main_anonymous.log main_anonymous.out main_anonymous.pdf _anon_driver.* arxiv_submission.tar.gz

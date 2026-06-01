#!/usr/bin/env bash
# Reproduce everything: tests -> synthetic experiments+figures -> real experiment+figures -> paper PDF.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> [1/4] test suite (deterministic guarantees = verification V1,V2)"
python3 -m pytest -q

echo "==> [2/4] synthetic experiments + figures (+ V1/V2 bound checks, T3/T4 figures)"
python3 scripts/run_synthetic.py

echo "==> [3/4] real electricity-load experiment + hero figure"
[ -f results/data/ETTh1.csv ] || curl -sSL -o results/data/ETTh1.csv \
  https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTh1.csv
python3 scripts/run_real.py

echo "==> [4/4] compile paper"
cd paper
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
bibtex main >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
echo "==> done. Paper at paper/main.pdf"

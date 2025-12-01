#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Prefer project venv if present.
if [ -d "${ROOT_DIR}/venv" ]; then
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/venv/bin/activate"
fi

export OCR_USE_GPU=0
export PYTHONPATH="${ROOT_DIR}"

echo "Running smoke tests with OCR_USE_GPU=${OCR_USE_GPU}"
python -m unittest tests.test_smoke

echo "Running sample inference on example images..."
python sample_infer.py samples/example.jpg
python sample_infer.py samples/example2.jpg

echo "Done."

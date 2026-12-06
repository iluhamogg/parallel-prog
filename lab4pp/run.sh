#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
nvcc -O2 -std=c++17 main.cu -o matrix_cuda
python3 experiment.py "$@"

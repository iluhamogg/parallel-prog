#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
"${MPICXX:-mpic++}" -O2 -std=c++11 main.cpp -o matrix_mpi
"${PYTHON:-python3}" -c 'import numpy, matplotlib'
"${PYTHON:-python3}" experiment.py "$@"

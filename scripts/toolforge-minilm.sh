#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
. /etc/os-release
test "$ID:$VERSION_CODENAME" = debian:trixie
python3 -c 'import sys, platform; assert sys.version_info[:2] == (3, 13) and platform.machine() == "x86_64"'
directory="$HOME/wikirepere-semantic"
paths=$(python3 minilm_worker.py install "$directory")
libs="$paths/usr/lib/x86_64-linux-gnu"
export LD_LIBRARY_PATH="$libs:$libs/blas:$libs/lapack"
export PYTHONPATH="$paths/usr/lib/python3/dist-packages"
export PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec python3 -S -u minilm_worker.py serve "$directory" 2> >(grep -Ev '^Schema error: Trying to register schema with name .* but it is already registered from file |^[[:space:]]*$' >&2 || true)

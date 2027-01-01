#!/usr/bin/env bash
# Local desktop Lite profile. Production UI and API share one Python process.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
server_dir="$project_root/server2"
python_bin="$server_dir/.venv-lite/bin/python"
[[ -x "$python_bin" ]] || { printf '%s\n' 'First run: bash install.sh --lite' >&2; exit 1; }
[[ -f "$server_dir/frontend/dist/index.html" ]] || { printf '%s\n' 'Missing web build. Run: bash install.sh --lite' >&2; exit 1; }
export BOBIK2_PROFILE=lite
export PYTHONUTF8=1
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=2
# Deliberately fixed local port: matches the server origin/session allowlist.
cd -- "$server_dir"
printf '%s\n' 'BOBIK Lite: http://127.0.0.1:8000/app ; settings: http://127.0.0.1:8000/' 'Ctrl+C stops BOBIK. Voice uses push-to-talk; wakeword is not started.'
exec "$python_bin" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1

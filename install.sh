#!/usr/bin/env bash
# Current Server 2 installer. The legacy/src/ installer is scripts/install.sh.
set -euo pipefail

usage() {
    cat <<'USAGE'
BOBIK Server 2 - Linux/macOS
Usage: bash install.sh [--audio | --full | --lite] [--python /path/to/python3] [--check] [--help]
Requires Python 3.11-3.13, venv/pip, Node 20.19+ (20.x) or >=22.12, and npm.
--check validates prerequisites only; it does not install or initialize data.
--full includes audio, wake word and mobile dependencies; models are separate.
--lite uses a separate environment/data, audio without wakeword/mobile extras,
and downloads only Whisper tiny + two Piper x_low voices (about 120 MB).
Linux/macOS: API credentials and Google Calendar require a future Secret Service
adapter. Current credential storage uses Windows DPAPI. Ollama needs no API key.
USAGE
}
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
audio=false
full=false
check=false
lite=false
python_arg=''
while (($#)); do
    case "$1" in
        --audio) audio=true; shift ;;
        --full) full=true; audio=true; shift ;;
        --lite) lite=true; audio=true; shift ;;
        --check) check=true; shift ;;
        --python)
            (($# >= 2)) || fail '--python requires an executable path.'
            [[ -n "$2" && "$2" != --* ]] || fail '--python requires an executable path.'
            python_arg="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; fail "Unknown option: $1" ;;
    esac
done
if $lite && $full; then fail '--lite and --full are separate profiles.'; fi

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
server_dir="$project_root/server2"
venv_dir="$server_dir/.venv"
if $lite; then venv_dir="$server_dir/.venv-lite"; fi
venv_python="$venv_dir/bin/python"
case "${OSTYPE:-}" in
    msys*|cygwin*|win32*) fail 'For Windows use install.bat; for WSL use Linux Python/Node inside WSL.' ;;
esac
for relative in requirements-lock.txt frontend/package.json frontend/package-lock.json; do
    [[ -f "$server_dir/$relative" ]] || fail "Missing server2/$relative. Obtain the complete project."
done
if $audio; then
    [[ -f "$server_dir/requirements-audio-lock.txt" ]] || fail 'Missing requirements-audio-lock.txt.'
fi
if $full; then
    for relative in requirements-wakeword.txt requirements-mobile.txt; do
        [[ -f "$server_dir/$relative" ]] || fail "Missing server2/$relative."
    done
fi
command -v node >/dev/null 2>&1 || fail 'Install Node.js 20.19+ (20.x) or >=22.12 first.'
node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit((a===20&&b>=19)||(a>=22&&(a>22||b>=12))?0:1)' || fail 'Unsupported Node.js version: use 20.19+ (20.x) or >=22.12.'
command -v npm >/dev/null 2>&1 || fail 'Install npm with Node.js first.'
npm --version || fail 'npm is not working.'

test_python() {
    "$1" -B -c 'import os,sys,venv;sys.exit(0 if os.name=="posix" and (3,11)<=sys.version_info[:2]<(3,14) else 1)' >/dev/null 2>&1
}
chosen=''
if [[ -n "$python_arg" ]]; then
    test_python "$python_arg" || fail 'The requested Python is not a working Linux/macOS Python 3.11-3.13 with venv.'
    chosen="$python_arg"
fi
if [[ -e "$venv_dir" ]]; then
    [[ -x "$venv_python" ]] && test_python "$venv_python" || fail "The environment $venv_dir is not valid Linux/macOS Python 3.11-3.13. Preserve it and prepare a compatible environment manually."
    "$venv_python" -B -m pip --version || fail 'pip is missing in the existing environment. Repair it first.'
    [[ -z "$python_arg" ]] || printf '%s\n' "Reusing $venv_dir; --python is used only when creating a new environment."
elif [[ -z "$chosen" ]]; then
    for candidate in python3 python3.12 python3.11 python3.13; do
        if command -v "$candidate" >/dev/null 2>&1 && test_python "$candidate"; then
            chosen="$candidate"; break
        fi
    done
    [[ -n "$chosen" ]] || fail 'Install Python 3.11-3.13 with venv/pip, or use --python /full/path.'
fi
printf '%s\n' 'Server 2 on Linux/macOS: API credentials and Google Calendar are unavailable (Windows DPAPI required). Ollama needs no API key.'
if $check; then
    printf '%s\n' 'Prerequisites checked. Nothing installed or initialized. Installation still needs Internet, disk space and local write permissions.'
    exit 0
fi

export PYTHONUTF8=1
if $lite; then export BOBIK2_PROFILE=lite; fi
if [[ ! -x "$venv_python" ]]; then
    "$chosen" -m venv "$venv_dir" || fail 'Cannot create server2/.venv. Install the Python venv/ensurepip package for your system.'
fi
"$venv_python" -m pip install --disable-pip-version-check --no-cache-dir -r "$server_dir/requirements-lock.txt"
if $full; then
    "$venv_python" -m pip install --disable-pip-version-check --no-cache-dir -r "$server_dir/requirements-audio-lock.txt" -r "$server_dir/requirements-wakeword.txt" -r "$server_dir/requirements-mobile.txt"
elif $audio; then
    "$venv_python" -m pip install --disable-pip-version-check --no-cache-dir -r "$server_dir/requirements-audio-lock.txt"
fi
(
    cd -- "$server_dir/frontend"
    npm ci --no-audit --no-fund --cache "$server_dir/$(if $lite; then printf data-lite; else printf data; fi)/npm-cache"
    npm run build
)
# Import initializes the current app only during actual installation, never --check.
(
    cd -- "$server_dir"
    "$venv_python" -c 'from backend.main import app; print("SQLite and configuration initialized")'
)
if $lite; then
    "$venv_python" "$server_dir/scripts/download_models.py" --lite
    printf '%s\n' 'BOBIK Lite installed. Start: bash scripts/start-lite.sh' 'Open http://127.0.0.1:8000/app ; settings: http://127.0.0.1:8000/' 'No language model installed and no microphone activated. See docs/LITE.md.'
    exit 0
fi
cat <<'DONE'
Installation complete. No voice models downloaded and no microphone activated.
Start from the project root in two terminals:
  cd server2 && .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
  cd server2/frontend && npm run preview -- --host 127.0.0.1 --port 3000 --strictPort
Open http://127.0.0.1:3000. Ctrl+C stops each terminal's service.
Optional voice models, from server2:
  .venv/bin/python scripts/download_models.py --whisper --piper
Audio may require system libraries such as PortAudio; install those explicitly.
BOBIK activation also requires the custom wake-word model and its two feature
models. Installing dependencies does not prepare these models or pair a phone.
DONE

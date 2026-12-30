#!/usr/bin/env bash
# GGUF Model Launcher - one-shot installer.
#
# Downloads a prebuilt llama-server and the default (non-uncensored) model,
# and installs PySide6 into a local virtualenv. Safe to re-run: steps that
# are already done are skipped, and interrupted downloads resume.
#
# Usage:
#   From inside this repository:   ./install.sh
#   Straight from the web:         curl -fsSL <this-file-url> | bash
#
# Optional env vars:
#   LLAMA_VERSION  llama.cpp release tag to pull binaries from (default b13810)
#   MODEL_REPO     Hugging Face repo to download the model from
#   MODEL_FILE     model filename within that repo
#   MODEL_DIR      local folder to save the model into
set -euo pipefail

# --- tunables -------------------------------------------------------------
LLAMA_VERSION="${LLAMA_VERSION:-b13810}"
MODEL_REPO="${MODEL_REPO:-ggml-org/Qwen3.5-4B-GGUF}"
MODEL_FILE="${MODEL_FILE:-Qwen3.5-4B-Q8_0.gguf}"
MODEL_DIR="${MODEL_DIR:-Qwen3.5-4B}"

info() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "missing required command '$1'"; }

# --- locate the repo (clone if this script was piped from the web) --------
if [ -n "${BASH_SOURCE[0]:-}" ] && [ "${BASH_SOURCE[0]}" != "bash" ]; then
    REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
    REPO_DIR="${1:-$PWD/local-llm-env}"
    if [ ! -f "$REPO_DIR/launcher.py" ]; then
        need git
        info "Cloning repository into $REPO_DIR ..."
        git clone --depth 1 https://github.com/Diogo-Serra/local-llm-env.git "$REPO_DIR"
    fi
fi
cd "$REPO_DIR"

BIN_DIR="$REPO_DIR/llama.cpp/build/bin"

# --- prerequisites ---------------------------------------------------------
need curl
need tar
need python3

# --- Python dependencies (PySide6) ----------------------------------------
if [ -x .venv/bin/python ] && .venv/bin/python -c "import PySide6" 2>/dev/null; then
    info "PySide6 already installed in .venv."
elif python3 -c "import PySide6" 2>/dev/null; then
    info "PySide6 already installed system-wide."
else
    info "Installing PySide6 ..."
    if ! python3 -m venv .venv 2>/dev/null; then
        warn "could not create a virtualenv (missing python3-venv?) - trying user pip"
        python3 -m pip install --user -r requirements.txt
    else
        .venv/bin/python -m pip install --upgrade pip >/dev/null
        .venv/bin/python -m pip install -r requirements.txt
    fi
fi

# --- llama-server ----------------------------------------------------------
pick_asset() {
    case "$(uname -s)" in
        Darwin)
            echo "llama-${LLAMA_VERSION}-bin-macos-arm64.tar.gz"
            ;;
        Linux)
            case "$(uname -m)" in
                x86_64|amd64)
                    if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
                        echo "cudart-llama-${LLAMA_VERSION}-bin-ubuntu-cuda-12.8-x64.tar.gz"
                    else
                        echo "llama-${LLAMA_VERSION}-bin-ubuntu-x64.tar.gz"
                    fi
                    ;;
                aarch64|arm64)
                    echo "llama-${LLAMA_VERSION}-bin-ubuntu-arm64.tar.gz"
                    ;;
                *) die "unsupported architecture: $(uname -m)" ;;
            esac
            ;;
        *) die "unsupported OS: $(uname -s) (installer supports Linux and macOS)" ;;
    esac
}

if [ -x "$BIN_DIR/llama-server" ] || command -v llama-server >/dev/null 2>&1; then
    info "llama-server already available - skipping download."
else
    asset="$(pick_asset)"
    url="https://github.com/ggml-org/llama.cpp/releases/download/${LLAMA_VERSION}/${asset}"
    info "Downloading prebuilt llama-server: $asset"
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    curl -fL --retry 3 -o "$tmp/llama.tar.gz" "$url"
    tar -xzf "$tmp/llama.tar.gz" -C "$tmp"
    server="$(find "$tmp" -maxdepth 2 -type f -name llama-server | head -n1)"
    [ -n "$server" ] || die "llama-server not found in $asset"
    mkdir -p "$BIN_DIR"
    mv "$(dirname "$server")"/* "$BIN_DIR"/
    chmod +x "$BIN_DIR"/llama-server 2>/dev/null || true
    info "Installed llama-server into $BIN_DIR"
fi

# --- default model (the normal Qwen, not the uncensored one) ----------------
MODEL_PATH="$REPO_DIR/$MODEL_DIR/$MODEL_FILE"
if [ -s "$MODEL_PATH" ]; then
    info "Model already present: $MODEL_PATH"
else
    mkdir -p "$(dirname "$MODEL_PATH")"
    model_url="https://huggingface.co/${MODEL_REPO}/resolve/main/${MODEL_FILE}"
    info "Downloading model: $MODEL_FILE (~4.5 GB, resumable)"
    curl -fL -C - --retry 3 -o "$MODEL_PATH" "$model_url"
    info "Saved model to $MODEL_PATH"
fi

# --- done -------------------------------------------------------------------
info "Setup complete."
echo "  llama-server : $BIN_DIR/llama-server"
echo "  model        : $MODEL_PATH"
echo ""
echo "Run the launcher with:"
echo "  ./run.sh"
echo "  (or: source .venv/bin/activate && python3 launcher.py)"
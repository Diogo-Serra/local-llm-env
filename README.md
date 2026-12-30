# GGUF Model Launcher

A desktop application for serving local GGUF-format language models with
[llama.cpp](https://github.com/ggml-org/llama.cpp).

## Quick install

```bash
curl -fsSL https://raw.githubusercontent.com/Diogo-Serra/local-llm-env/main/install.sh | bash
```

This clones the repository, downloads a prebuilt `llama-server` (CUDA if an
NVIDIA GPU is detected, CPU otherwise), installs PySide6 into a local
`.venv`, and pulls the default model — [Qwen 3.5 4B](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF)

Then start it with:

```bash
cd local-llm-env && ./run.sh
```

Already have the code checked out? Install in place:

```bash
./install.sh && ./run.sh
```

`install.sh` is safe to re-run: it skips anything that is already present and
resumes interrupted downloads.

## Overview

GGUF Model Launcher provides a graphical interface for running `llama-server`
locally. It exposes an OpenAI-compatible API, includes a link to the built-in
chat interface, and reports which local ports are currently in use.

## Features

- **Model selection** — load and switch between `.gguf` quantized models
- **OpenAI-compatible API** — works with any OpenAI-compatible client
- **Built-in chat UI** — one-click link to the Llama Chat web interface
- **Port status** — shows which local inference ports are currently in use
- **GPU acceleration** — offload layers to the GPU via llama.cpp's NGL backend
- **Configurable settings** — port, context length, GPU layer count, and flash attention
- **Real-time logging** — view server output and errors directly in the GUI
- **Process control** — start, stop, and manage the server lifecycle

## Requirements

- Python 3.8+ with [PySide6](https://pypi.org/project/PySide6/)
- A `.gguf` model file (see [Hugging Face GGUF models](https://huggingface.co/models?library=gguf))
- A `llama-server` binary, built from llama.cpp or installed system-wide

`install.sh` handles all three for you (`curl`, `tar`, `git`, and `python3`
are the only things you need on the machine beforehand).

### Model size and hardware

| Model family | Q4_K_M size | Min VRAM (all layers offloaded) | Min RAM |
|--------------|-------------|---------------------------------|---------|
| < 4B params  | 0.5 – 1 GB  | 1 – 2 GB                        | 4 GB    |
| 4 – 9B params| 2 – 4 GB    | 2 – 4 GB                        | 8 GB    |
| 10 – 34B params | 15 – 25 GB | 8 – 16 GB                       | 16 GB   |
| > 35B params | 30+ GB      | 16 – 24+ GB                     | 32+ GB  |

Lower quantizations (Q2_K, Q3_K_M) reduce file size at the cost of quality.

## Usage

1. Run `./install.sh` once to fetch the tools and the default model, then
   launch the app:

   ```bash
   ./run.sh
   ```

   (`run.sh` uses the local `.venv` when present, otherwise your system Python.)
2. Select a model from the dropdown, or click **Browse…** to load a `.gguf` file.
3. Configure the server in the *Server settings* panel:
   - **Port** — API endpoint port (default: `8080`)
   - **Context length** — maximum sequence length (default: `32768`)
   - **GPU layers** — number of layers to offload to the GPU (default: `99`, all layers)
   - **Flash attention** — enable optimized attention (default: on)
4. Click **▶ Start server** to launch `llama-server`.
5. Click **■ Stop** to shut the server down.

### Endpoints

| Service | URL |
|---------|-----|
| OpenAI-compatible API | `http://127.0.0.1:{port}/v1` |
| Chat UI | `http://127.0.0.1:{port}/` |

The chat UI link in the application opens the built-in Llama Chat interface in
your default browser.

## Project structure

```
local-llm-env/
├── install.sh          # one-shot setup: downloads llama-server + model, installs PySide6
├── requirements.txt    # Python dependency (PySide6)
├── run.sh              # launches the app, using .venv when present
├── launcher.py         # the GUI app
├── README.md
├── .gitignore          # excludes *.gguf models and llama.cpp/ from git
├── llama.cpp/          # (not tracked) holds the downloaded llama-server binary + libs
└── Qwen3.5-4B/         # (not tracked) the default model
    └── Qwen3.5-4B-Q8_0.gguf
```

## Technical details

- Uses llama.cpp's `llama-server` for GPU-accelerated inference
- Supports configurable GPU layer offloading
- Models are stored as `.gguf` quantized files
- Runs entirely locally; no external API calls are made

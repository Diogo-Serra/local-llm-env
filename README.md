# GGUF Model Launcher

A desktop application for running local GGUF-format language models with llama.cpp.

## Overview

Serve locally-hosted LLMs as an OpenAI-compatible API server with a simple GUI. Launch models, monitor logs, and manage server settings.

## Features

- **Model Selection** – Load and switch between `.gguf` quantized models
- **OpenAI API Compatibility** – Use with any OpenAI-compatible client (LM Studio, FastChat, Ollama, etc.)
- **GPU Acceleration** – Offload layers to GPU using llama.cpp's NGL backend
- **Configurable Settings** – Adjust port, context length, and GPU layer count
- **Real-time Logging** – View server output and errors directly in the GUI
- **Graceful Control** – Start, stop, and manage the server lifecycle

## Requirements

- Python 3.8+ with PySide6
- A `.gguf` model file — browse and download from [Hugging Face GGUF models](https://huggingface.co/models?library=gguf)
- `llama-server` binary (built from llama.cpp with CUDA, or system-installed)

### Model Size & Hardware

| Model family | Q4_K_M size | Min VRAM (NGL all) | Min RAM |
|--------------|-------------|-------------------|---------|
| < 4B params | 0.5 – 1 GB | 1 – 2 GB | 4 GB |
| 4 – 9B params | 2 – 4 GB | 2 – 4 GB | 8 GB |
| 10 – 34B params | 15 – 25 GB | 8 – 16 GB | 16 GB |
| > 35B params | 30+ GB | 16 – 24+ GB | 32+ GB |

For smaller file sizes, use lower quantization (Q2_K, Q3_K_M) — see [ggufmodels.com](https://ggufmodels.com/).

## Usage

1. **Place the application** in your models directory.
2. **Launch the GUI** — the model browser will open automatically.
3. **Select a model** from the dropdown and click **Browse** (optional) to load a custom file.
4. **Configure server settings** in the *Server settings* panel:
   - **Port** – API endpoint port (default: 8080)
   - **Context length** – Maximum sequence length (default: 32768, step 1024)
   - **GPU layers** – Number of layers to offload to GPU (default: 99 = all)
   - **Flash attention** – Enable optimized attention (default: on)
5. Click **▶ Start server** to launch the llama-server process.
6. **Stop** the server with **■ Stop** when finished.

The API is available at `http://127.0.0.1:{port}/v1` — compatible with standard chat completions endpoints.

## Project Structure

```
{your-models-directory}/
├── launcher.py          # Main application
├── llama.cpp/           # llama.cpp source/build directory
├── {your-model-folder}/
└── .gitignore
```

## Technical Details

- Uses llama.cpp's `llama-server` for GPU-accelerated inference
- Supports local GPU offloading with configurable layer counts
- All model files are stored as `.gguf` quantized formats
- Runs completely local — no external API calls required

---

*Built with PySide6 and llama.cpp — 100% local inference, privacy-first.*

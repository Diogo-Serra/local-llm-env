# GGUF Model Launcher

A lightweight desktop application for running local GGUF-format language models powered by llama.cpp.

## Overview

Serve locally-hosted LLMs as an OpenAI-compatible API server with a simple GUI. Launch your models, monitor logs, and manage server settings — all in one window.

## Features

- **Model Selection** – Browse and load `.gguf` quantized models
- **OpenAI API Compatibility** – Use any OpenAI-compatible client (e.g., Ollama, LM Studio, FastChat)
- **GPU Acceleration** – Offload layers to GPU using llama.cpp's NGL backend
- **Configurable Settings** – Adjust port, context length, and GPU layer count
- **Real-time Logging** – View server output and errors directly in the GUI
- **Graceful Control** – Start, stop, and manage server lifecycle from the UI

## Requirements

- Python 3.8+ with PySide6
- A `.gguf` model file (e.g., from [Ollama](https://ollama.ai/library))
- `llama-server` binary (built from llama.cpp with CUDA, or system-installed)

## Usage

1. **Place this application** in the `Code/Models/` root directory.
2. **Start the launcher** — the GUI will appear with your `.gguf` files listed.
3. **Select a model** from the dropdown and click **Browse** (optional) to load a custom file.
4. **Configure server settings** as needed in the *Server settings* panel:
   - **Port** – API endpoint port (default: 8080)
   - **Context length** – Maximum sequence length (default: 32768, step 1024)
   - **GPU layers** – Number of layers to offload to GPU (default: 99 = all)
   - **Flash attention** – Enable optimized attention (default: on)
5. Click **▶ Start server** to launch the llama-server process.
6. **Stop** the server with **■ Stop** when done.

The API is available at `http://127.0.0.1:{port}/v1` — compatible with standard chat completions endpoints.

## Project Structure

```
Code/Models/
├── launcher.py          # Main application
├── llama.cpp/           # llama.cpp source/build directory
├── DeepSeekV4-Pro_4B-UNCENSORED/
├── Qwen3.5-4B/
└── .gitignore
```

## Technical Details

- Uses llama.cpp's `llama-server` for GPU-accelerated inference
- Supports local GPU offloading with configurable layer counts
- All model files are stored as `.gguf` quantized formats
- Runs completely local — no external API calls required

---

*Built with PySide6 and llama.cpp — 100% local inference, privacy-first.*

# GGUF Model Launcher

A desktop application for serving local GGUF-format language models with
[llama.cpp](https://github.com/ggml-org/llama.cpp).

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

### Model size and hardware

| Model family | Q4_K_M size | Min VRAM (all layers offloaded) | Min RAM |
|--------------|-------------|---------------------------------|---------|
| < 4B params  | 0.5 – 1 GB  | 1 – 2 GB                        | 4 GB    |
| 4 – 9B params| 2 – 4 GB    | 2 – 4 GB                        | 8 GB    |
| 10 – 34B params | 15 – 25 GB | 8 – 16 GB                       | 16 GB   |
| > 35B params | 30+ GB      | 16 – 24+ GB                     | 32+ GB  |

Lower quantizations (Q2_K, Q3_K_M) reduce file size at the cost of quality.

## Usage

1. Place `launcher.py` in your models directory.
2. Run the application:

   ```bash
   python launcher.py
   ```

3. Select a model from the dropdown, or click **Browse…** to load a `.gguf` file.
4. Configure the server in the *Server settings* panel:
   - **Port** — API endpoint port (default: `8080`)
   - **Context length** — maximum sequence length (default: `32768`)
   - **GPU layers** — number of layers to offload to the GPU (default: `99`, all layers)
   - **Flash attention** — enable optimized attention (default: on)
5. Click **▶ Start server** to launch `llama-server`.
6. Click **■ Stop** to shut the server down.

### Endpoints

| Service | URL |
|---------|-----|
| OpenAI-compatible API | `http://127.0.0.1:{port}/v1` |
| Chat UI | `http://127.0.0.1:{port}/` |

The chat UI link in the application opens the built-in Llama Chat interface in
your default browser.

## Project structure

```
{your-models-directory}/
├── launcher.py          # Main application
├── llama.cpp/           # llama.cpp source/build directory
├── {your-model-folder}/
└── .gitignore
```

## Technical details

- Uses llama.cpp's `llama-server` for GPU-accelerated inference
- Supports configurable GPU layer offloading
- Models are stored as `.gguf` quantized files
- Runs entirely locally; no external API calls are made

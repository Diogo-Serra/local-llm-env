#!/usr/bin/env python3
"""
GGUF Model Launcher — serve local GGUF models with llama.cpp.

A small GUI to pick a .gguf file, start llama-server (OpenAI-compatible API),
watch its logs, and stop it. The window stays open the whole time.

Place this file in the Code/Models/ root directory.

Uses PySide6 (Qt) instead of Tkinter — Tk 8.6 segfaults on window drag
on some X11 setups (general protection fault in libtk8.6.so).
"""

import os
import sys
import glob
import shutil
import socket
import subprocess
import threading

# ---------------------------------------------------------------------------
# Self-detach: if launched from a terminal, re-exec ourselves detached so the
# terminal is freed immediately. Guarded by an env var to avoid loops.
# ---------------------------------------------------------------------------
def _detach_if_needed():
    if os.environ.get("GGUF_LAUNCHER_DETACHED") == "1":
        return  # already detached (or explicitly told not to)
    # Only detach when stdin is a TTY (i.e. we were run from a terminal).
    if not sys.stdin.isatty():
        return
    env = dict(os.environ)
    env["GGUF_LAUNCHER_DETACHED"] = "1"
    # Re-run ourselves in a new session, detached from the terminal.
    subprocess.Popen(
        [sys.executable, os.path.abspath(__file__)],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )
    sys.exit(0)


_detach_if_needed()

from PySide6.QtCore import Qt, Signal, QObject, QUrl
from PySide6.QtGui import QFont, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QComboBox,
    QPushButton,
    QSpinBox,
    QCheckBox,
    QLabel,
    QPlainTextEdit,
    QFileDialog,
    QMessageBox,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PORT = 8080
HOST = "127.0.0.1"  # always local — this app serves models on this machine
DEFAULT_CTX = 32768
DEFAULT_NGL = 99  # offload all layers to GPU
MAX_CTX = 65536  # practical ceiling for 8 GB VRAM

# Ports we care about reporting (common local LLM / inference ports).
WATCHED_PORTS = [8080, 8000, 5000, 11434, 1234, 3000, 7860, 8888]

LLAMA_SERVER_CANDIDATES = [
    shutil.which("llama-server"),
    os.path.join(BASE_DIR, "llama.cpp", "build", "bin", "llama-server"),
    os.path.join(BASE_DIR, "llama.cpp", "build", "bin", "llama-server.exe"),
    "/usr/local/bin/llama-server",
]


def find_llama_server():
    for p in LLAMA_SERVER_CANDIDATES:
        if p and os.path.isfile(p):
            return p
    return None


def find_gguf_files():
    results = []
    for pattern in ("*.gguf", "**/*.gguf"):
        results.extend(glob.glob(os.path.join(BASE_DIR, pattern), recursive=True))
    seen, out = set(), []
    for f in results:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return sorted(out)


def port_in_use(host, port):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex((host, port)) == 0
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Bridge: worker thread -> Qt main thread
# ---------------------------------------------------------------------------
class LogSignal(QObject):
    line = Signal(str)
    exited = Signal()


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
class ModelLauncher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GGUF Model Launcher")
        self.resize(820, 600)
        self.setMinimumSize(680, 500)

        self.server_proc = None
        self.log_thread = None
        self.running = False
        self._closing = False

        # Map display name -> full path for the model dropdown.
        self._model_paths = {}

        self._signals = LogSignal()
        self._signals.line.connect(self._append_log)
        self._signals.exited.connect(self._on_process_exit)

        self._build_ui()
        self._refresh_models()
        self._update_binary_status()
        self._refresh_chat_link()
        self._refresh_port_status()

    # -- UI ----------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Model selection
        grp_model = QGroupBox("Model")
        lay_model = QHBoxLayout(grp_model)
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(320)
        self.model_combo.currentIndexChanged.connect(self._on_model_selected)
        lay_model.addWidget(self.model_combo, 1)
        btn_browse = QPushButton("Browse…")
        btn_browse.clicked.connect(self._browse)
        lay_model.addWidget(btn_browse)
        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self._refresh_models)
        lay_model.addWidget(btn_refresh)
        root.addWidget(grp_model)

        # Selected model detail (name + size, no long path)
        self.model_detail = QLabel("No model selected")
        self.model_detail.setStyleSheet("color: #666;")
        self.model_detail.setWordWrap(True)
        root.addWidget(self.model_detail)

        # Settings
        grp_opts = QGroupBox("Server settings")
        grid = QGridLayout(grp_opts)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Port:"), 0, 0)
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(DEFAULT_PORT)
        self.port_spin.setFixedWidth(100)
        self.port_spin.valueChanged.connect(self._refresh_port_status)
        self.port_spin.valueChanged.connect(self._refresh_chat_link)
        grid.addWidget(self.port_spin, 0, 1)

        grid.addWidget(QLabel("Context length:"), 0, 2)
        self.ctx_spin = QSpinBox()
        self.ctx_spin.setRange(512, MAX_CTX)
        self.ctx_spin.setSingleStep(1024)
        self.ctx_spin.setValue(DEFAULT_CTX)
        self.ctx_spin.setFixedWidth(110)
        grid.addWidget(self.ctx_spin, 0, 3)

        grid.addWidget(QLabel("GPU layers:"), 0, 4)
        self.ngl_spin = QSpinBox()
        self.ngl_spin.setRange(0, 999)
        self.ngl_spin.setValue(DEFAULT_NGL)
        self.ngl_spin.setFixedWidth(90)
        grid.addWidget(self.ngl_spin, 0, 5)

        self.flash_attn = QCheckBox("Flash attention")
        self.flash_attn.setChecked(True)
        grid.addWidget(self.flash_attn, 1, 0, 1, 3)

        root.addWidget(grp_opts)

        # Run / Stop + status
        lay_run = QHBoxLayout()
        self.run_btn = QPushButton("▶  Start server")
        self.run_btn.setMinimumHeight(34)
        self.run_btn.clicked.connect(self._start)
        lay_run.addWidget(self.run_btn)

        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setMinimumHeight(34)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop)
        lay_run.addWidget(self.stop_btn)

        lay_run.addStretch(1)

        # Status dot + text
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #999; font-size: 16px;")
        lay_run.addWidget(self.status_dot)
        self.status_label = QLabel("Stopped")
        self.status_label.setStyleSheet("color: #999;")
        lay_run.addWidget(self.status_label)
        root.addLayout(lay_run)

        # Endpoint hint (read-only, always local)
        self.endpoint_label = QLabel("")
        self.endpoint_label.setStyleSheet("color: #2a7;")
        root.addWidget(self.endpoint_label)

        # Chat UI link (opens the built-in Llama Chat web UI in the browser)
        self.chat_link = QLabel("")
        self.chat_link.setStyleSheet("color: #2a7;")
        self.chat_link.setTextFormat(Qt.RichText)
        self.chat_link.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.chat_link.setOpenExternalLinks(False)
        self.chat_link.linkActivated.connect(self._open_chat_ui)
        root.addWidget(self.chat_link)

        # Port status (which ports are currently in use)
        self.port_status = QLabel("")
        self.port_status.setStyleSheet("color: #666;")
        self.port_status.setWordWrap(True)
        root.addWidget(self.port_status)

        # Log
        grp_log = QGroupBox("Log")
        lay_log = QVBoxLayout(grp_log)
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumBlockCount(5000)
        mono = QFont("Monospace")
        mono.setStyleHint(QFont.Monospace)
        self.log_text.setFont(mono)
        lay_log.addWidget(self.log_text)
        root.addWidget(grp_log, 1)

        # Binary status
        self.bin_label = QLabel("")
        self.bin_label.setStyleSheet("color: #666;")
        root.addWidget(self.bin_label)

    # -- Helpers -----------------------------------------------------------
    def _append_log(self, line):
        self.log_text.appendPlainText(line)

    def _log(self, line):
        self._append_log(line)

    def _update_binary_status(self):
        path = find_llama_server()
        if path:
            self.bin_label.setText(f"llama-server: {path}")
        else:
            self.bin_label.setText(
                "llama-server NOT FOUND — build llama.cpp or install it first."
            )

    def _open_chat_ui(self, url):
        QDesktopServices.openUrl(QUrl(url))

    def _refresh_chat_link(self):
        """Keep the chat UI link pointing at the configured port."""
        port = self.port_spin.value()
        self.chat_link.setText(
            f'Chat UI:  <a href="http://{HOST}:{port}/">http://{HOST}:{port}/</a>'
        )

    def _refresh_port_status(self):
        """Show which watched local ports are currently in use."""
        ours = self.port_spin.value()
        busy = [p for p in WATCHED_PORTS if port_in_use(HOST, p)]
        if busy:
            parts = []
            for p in busy:
                label = f"{p} (this app)" if p == ours else str(p)
                parts.append(label)
            self.port_status.setText("Ports in use: " + ", ".join(parts))
        else:
            self.port_status.setText("Ports in use: none")

    def _set_status(self, running, text):
        if running:
            self.status_dot.setStyleSheet("color: #2a7; font-size: 16px;")
            self.status_label.setStyleSheet("color: #2a7;")
        else:
            self.status_dot.setStyleSheet("color: #999; font-size: 16px;")
            self.status_label.setStyleSheet("color: #999;")
        self.status_label.setText(text)

    def _refresh_models(self):
        files = find_gguf_files()
        self._model_paths = {}
        self.model_combo.clear()
        for f in files:
            name = os.path.basename(f)
            if name.lower().endswith(".gguf"):
                name = name[:-5]
            self._model_paths[name] = f
            self.model_combo.addItem(name)
        if files:
            self.model_combo.setCurrentIndex(0)
            self._on_model_selected()

    def _on_model_selected(self):
        name = self.model_combo.currentText()
        path = self._model_paths.get(name)
        if path and os.path.isfile(path):
            size = os.path.getsize(path) / (1024**3)
            self.model_detail.setText(f"{name}  ·  {size:.2f} GB")
            self._log(f"Selected: {name}  ({size:.2f} GB)")

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select a GGUF model", BASE_DIR, "GGUF model (*.gguf);;All files (*)"
        )
        if path:
            name = os.path.basename(path)
            if name.lower().endswith(".gguf"):
                name = name[:-5]
            self._model_paths[name] = path
            idx = self.model_combo.findText(name)
            if idx < 0:
                self.model_combo.addItem(name)
                idx = self.model_combo.count() - 1
            self.model_combo.setCurrentIndex(idx)
            self._on_model_selected()

    # -- Server control ----------------------------------------------------
    def _start(self):
        if self.running:
            return

        name = self.model_combo.currentText()
        model = self._model_paths.get(name)
        if not model or not os.path.isfile(model):
            QMessageBox.critical(self, "Error", "Please select a valid .gguf model file.")
            return

        server = find_llama_server()
        if not server:
            QMessageBox.critical(
                self,
                "Error",
                "llama-server not found.\n\n"
                "Build llama.cpp with CUDA, or install it, then restart this app.",
            )
            return

        port = self.port_spin.value()
        ctx = self.ctx_spin.value()
        ngl = self.ngl_spin.value()

        if port_in_use(HOST, port):
            QMessageBox.critical(
                self,
                "Port in use",
                f"Port {port} is already in use.\n\n"
                "Another llama-server (or app) is running there.\n"
                "Stop it, or choose a different port.",
            )
            return

        cmd = [
            server,
            "-m", model,
            "--host", HOST,
            "--port", str(port),
            "-c", str(ctx),
            "-ngl", str(ngl),
        ]
        if self.flash_attn.isChecked():
            cmd.append("--flash-attn")
            cmd.append("on")

        self._log("")
        self._log("$ " + " ".join(cmd))
        self._log("Starting server…")

        try:
            self.server_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as e:
            QMessageBox.critical(self, "Error", f"Failed to start server:\n{e}")
            return

        self.running = True
        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self._set_status(True, "Running")
        self.endpoint_label.setText(f"API:  http://{HOST}:{port}/v1")
        self._refresh_port_status()

        self.log_thread = threading.Thread(target=self._pump_log, daemon=True)
        self.log_thread.start()

    def _pump_log(self):
        proc = self.server_proc
        try:
            for line in proc.stdout:
                self._signals.line.emit(line.rstrip("\n"))
        except (ValueError, OSError):
            pass
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        self._signals.exited.emit()

    def _on_process_exit(self):
        if self._closing or not self.running:
            return
        self.running = False
        self.server_proc = None
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._set_status(False, "Stopped")
        self.endpoint_label.setText("")
        self._refresh_port_status()
        self._log("— server process ended —")

    def _stop(self):
        proc = self.server_proc
        if proc and proc.poll() is None:
            self._log("Stopping server…")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.running = False
        self.server_proc = None
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._set_status(False, "Stopped")
        self.endpoint_label.setText("")
        self._refresh_port_status()
        self._log("— stopped —")

    def closeEvent(self, event):
        if self.running:
            ret = QMessageBox.question(
                self,
                "Quit",
                "Server is still running. Stop it and quit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ret != QMessageBox.Yes:
                event.ignore()
                return
            self._stop()
        self._closing = True
        event.accept()


if __name__ == "__main__":
    app = QApplication([])
    win = ModelLauncher()
    win.show()
    app.exec()

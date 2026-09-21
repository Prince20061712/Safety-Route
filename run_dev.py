#!/usr/bin/env python3
"""
SafeRoute AI - Fullstack Development Runner
Launches Flask Backend (port 5000) and Frontend Server (port 3000) simultaneously.
"""

import sys
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
PYTHON_BIN = str(ROOT_DIR / ".venv" / "bin" / "python")
if not Path(PYTHON_BIN).exists():
    PYTHON_BIN = sys.executable

def main():
    print("=" * 60)
    print("🚀 SafeRoute AI — Starting Development Services")
    print("=" * 60)

    # 1. Start Flask API Backend
    backend_cmd = [PYTHON_BIN, str(ROOT_DIR / "backend" / "app.py")]
    print(f"[*] Starting Backend on http://127.0.0.1:5000 ...")
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(ROOT_DIR),
        env={**os.environ, "PYTHONPATH": str(ROOT_DIR)}
    )

    # 2. Start Frontend HTTP Server
    frontend_dir = str(ROOT_DIR / "frontend")
    frontend_cmd = [PYTHON_BIN, "-m", "http.server", "3000", "--directory", frontend_dir]
    print(f"[*] Starting Frontend on http://localhost:3000 ...")
    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=str(ROOT_DIR)
    )

    print("-" * 60)
    print(" SafeRoute AI is live!")
    print(" 🌐 Frontend UI:  http://localhost:3000")
    print(" 🗺️  Route Map:    http://localhost:3000/map.html")
    print(" 🔮 Prediction:   http://localhost:3000/prediction.html")
    print(" ⚡ Backend API:  http://127.0.0.1:5000/health")
    print("-" * 60)
    print("Press Ctrl+C to stop all servers.")

    def shutdown_handler(signum, frame):
        print("\nStopping SafeRoute AI servers...")
        try:
            backend_proc.terminate()
            frontend_proc.terminate()
            backend_proc.wait(timeout=2)
            frontend_proc.wait(timeout=2)
        except Exception:
            backend_proc.kill()
            frontend_proc.kill()
        print("Servers stopped cleanly.")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    while True:
        if backend_proc.poll() is not None or frontend_proc.poll() is not None:
            break
        time.sleep(0.5)

if __name__ == "__main__":
    main()

"""Double-click launcher. Bootstrap with the standard library only."""
import http.client
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements-demo.txt"
HOST, PORT = "127.0.0.1", 5500


def ready():
    conn = http.client.HTTPConnection(HOST, PORT, timeout=1)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        if response.status != 200:
            return False
        data = json.loads(response.read(4096))
        return (isinstance(data, dict) and data.get("status") == "ok"
                and data.get("mode") == "demo" and data.get("region") == "mumbai_mmr")
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def port_available():
    with socket.socket() as probe:
        if os.name == "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((HOST, PORT))
            return True
        except OSError:
            return False


def show_browser():
    url = f"http://{HOST}:{PORT}/"
    print("SafeRoute is ready:", url, flush=True)
    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Open the address above in your browser.")


def requirements_met():
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, version = line.split("==")
        try:
            if importlib.metadata.version(name) != version:
                return False
        except importlib.metadata.PackageNotFoundError:
            return False
    return True


def install():
    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != ENV.resolve():
        raise RuntimeError("Refusing to install outside this project's .venv.")
    python = [sys.executable, "-I", "-m"]
    print("Installing the classroom dependencies locally. Internet is required.", flush=True)
    if importlib.util.find_spec("pip") is None:
        subprocess.run(python + ["ensurepip", "--upgrade"], check=True)
    subprocess.run(python + ["pip", "--isolated", "install", "--disable-pip-version-check",
                             "-r", str(REQUIREMENTS)], check=True)


def wait_and_open(server):
    for _ in range(300):
        if server.should_exit:
            return
        if server.started and ready():
            show_browser()
            return
        time.sleep(.2)
    print("Startup is taking longer than expected. Check this window for errors.")


def main():
    os.chdir(ROOT)
    if ready():
        print("SafeRoute is already running. Stop it in its original window with Ctrl+C.")
        show_browser()
        return 0
    if not port_available():
        raise RuntimeError(f"Port {PORT} is occupied. Close the app using it or wait for SafeRoute to finish starting.")
    if sys.version_info[:2] != (3, 10) or struct.calcsize("P") != 8:
        raise RuntimeError("Use 64-bit Python 3.10. If .venv uses another version, rename it to a backup and retry.")
    if not REQUIREMENTS.is_file() or not (ROOT / "frontend/index.html").is_file():
        raise RuntimeError("Extract the complete project ZIP before starting SafeRoute.")
    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != ENV.resolve():
        if "--local" in sys.argv:
            raise RuntimeError("Invalid .venv. Rename it to a backup and run again.")
        if not PYTHON.is_file():
            if ENV.exists() and any(ENV.iterdir()):
                raise RuntimeError("Incomplete .venv. Rename it to a backup and run again.")
            print("Creating the local Python environment...", flush=True)
            subprocess.run([sys.executable, "-I", "-m", "venv", str(ENV)], check=True)
        print("Starting the project Python. If it fails, rename .venv to a backup and retry.", flush=True)
        child = subprocess.Popen([str(PYTHON), "-I", "-X", "utf8", str(Path(__file__).resolve()), "--local"])
        try:
            return child.wait()
        except KeyboardInterrupt:
            # Both processes share the console. Let Uvicorn handle Ctrl+C.
            return child.wait()
    if not requirements_met():
        install()
    sys.path.insert(0, str(ROOT))
    import uvicorn
    server = uvicorn.Server(uvicorn.Config("api.demo:app", host=HOST, port=PORT, env_file=None))
    print("Keep this window open. Press Ctrl+C to stop SafeRoute.", flush=True)
    threading.Thread(target=wait_and_open, args=(server,), daemon=True).start()
    server.run()
    return 0 if server.started else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
    except (OSError, RuntimeError, ImportError, ValueError, subprocess.CalledProcessError) as exc:
        print("SafeRoute could not start:", exc)
        print("Check internet access for first setup and write access to the project folder.")
        sys.exit(1)

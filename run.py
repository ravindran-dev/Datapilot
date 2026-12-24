"""One command to install and one to run, on Windows and Linux.

    python run.py install    # creates .venv, installs Python and Node packages, builds the UI
    python run.py            # starts DataPilot and opens it in your browser
    python run.py test       # runs the tests
    python run.py eval       # scores the offline rules on the evaluation questions
"""
import argparse
import os
import shutil
import subprocess
import sys
import threading
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def sh(*cmd, cwd=ROOT):
    print("$", " ".join(map(str, cmd)))
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def install():
    if sys.version_info < (3, 11):
        sys.exit("DataPilot needs Python 3.11 or newer.")
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Node.js 20.19 or newer is needed to build the interface: https://nodejs.org")
    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    if subprocess.run([str(PYTHON), "-m", "pip", "--version"], capture_output=True).returncode:
        sh(PYTHON, "-m", "ensurepip", "--upgrade")  # e.g. a venv made by uv has no pip
    sh(PYTHON, "-m", "pip", "install", "-q", "-r", "backend/requirements.txt")
    sh(npm, "ci", "--no-fund", "--no-audit", cwd=ROOT / "frontend")
    sh(npm, "run", "build", cwd=ROOT / "frontend")
    if not (ROOT / ".env").exists():
        shutil.copy(ROOT / ".env.example", ROOT / ".env")
        print("\nCreated .env. Add your GEMINI_API_KEY there, or set LLM_PROVIDER=mock to work offline.")
    print("\nInstalled. Start with:  python run.py")


def check_installed():
    if not PYTHON.exists() or not (ROOT / "frontend" / "dist" / "index.html").exists():
        sys.exit("DataPilot is not installed yet. Run:  python run.py install")


def run(port: int, open_browser: bool):
    check_installed()
    url = f"http://127.0.0.1:{port}"
    print(f"DataPilot is running at {url}  (Ctrl+C to stop)")
    if open_browser:
        timer = threading.Timer(1.5, webbrowser.open, [url])
        timer.daemon = True
        timer.start()
    try:
        sh(PYTHON, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", port)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DataPilot")
    parser.add_argument("command", nargs="?", default="run", choices=["run", "install", "test", "eval"])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.command == "install":
        install()
    elif args.command == "test":
        check_installed()
        sh(PYTHON, "-m", "pytest", "-q", "backend/tests")
    elif args.command == "eval":  # offline score; see eval/run_eval.py for the model runs
        check_installed()
        sh(PYTHON, "eval/run_eval.py", "offline")
    else:
        run(args.port, not args.no_browser)

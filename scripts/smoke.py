"""Starts DataPilot the way a user does, then uploads, analyses, asks and exports. Used by CI."""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8799"


def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


server = subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--port", "8799", "--no-browser"])
try:
    for _ in range(120):
        try:
            call("/api/status")
            break
        except OSError:
            time.sleep(0.5)
    assert b"<title>DataPilot" in call("/")
    for key in ("sales", "student_marks", "weather"):
        sid = json.loads(call(f"/api/sessions/sample/{key}", {}))["id"]
        assert b'"type": "final"' in call(f"/api/sessions/{sid}/analyse", {})
        assert b'"type": "final"' in call(f"/api/sessions/{sid}/chat", {"question": "How many missing values are there?"})
        assert call(f"/api/sessions/{sid}/report", {}).startswith(b"%PDF")
    print("smoke test passed")
finally:
    # run.py starts the web server as a child process, so stop the whole tree on Windows
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
    else:
        server.send_signal(2)
    server.wait(timeout=30)

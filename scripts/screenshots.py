"""Starts the app, clicks through it and saves screenshots. Used by .github/workflows/screenshots.yml.

Needs Playwright and Google Chrome: python -m pip install playwright
"""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "screens")
BASE = "http://127.0.0.1:8798"

OUT.mkdir(parents=True, exist_ok=True)
server = subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--port", "8798", "--no-browser"])
errors = []
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/api/status", timeout=5)
            break
        except OSError:
            time.sleep(0.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda error: errors.append(str(error)))

        def shot(name):
            page.wait_for_timeout(1200)  # let animations finish
            page.screenshot(path=str(OUT / f"{name}.png"))

        page.goto(BASE)
        shot("1-landing")
        page.get_by_text("Retail sales").click()
        page.get_by_role("heading", name="Insights").wait_for()
        shot("2-dashboard")
        box = page.get_by_label("Your question")
        box.fill("Which region grew fastest?")
        box.press("Enter")
        page.locator("summary").first.wait_for()
        shot("3-chat")
        page.get_by_role("button", name="Agent trace").click()
        shot("4-trace")
        page.keyboard.press("Escape")
        page.get_by_role("button", name="Report").click()
        shot("5-report")
        browser.close()
finally:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
    else:
        server.send_signal(2)
    server.wait(timeout=30)
assert not errors, errors
print("screenshots saved to", OUT)

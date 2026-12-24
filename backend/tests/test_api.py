"""The API from upload to PDF, in offline mode."""
import base64
import io
import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def events(response):
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.split("\n") if line.startswith("data: ")]


def test_full_journey():
    assert client.get("/api/status").json()["mode"] == "offline"
    assert {s["key"] for s in client.get("/api/samples").json()} == {"sales", "student_marks", "weather"}
    sid = client.post("/api/sessions/sample/sales").json()["id"]

    stream = events(client.post(f"/api/sessions/{sid}/analyse", json={}))
    assert stream[-1]["type"] == "done" and any(e["type"] == "profile" for e in stream)

    for question in ("Which region grew fastest?", "What about East?", "How many missing values are there?"):
        stream = events(client.post(f"/api/sessions/{sid}/chat", json={"question": question}))
        assert stream[-1]["type"] == "done"

    s = client.get(f"/api/sessions/{sid}").json()
    assert s["overview"]["insights"] and len(s["messages"]) == 6 and s["preview"]["rows"]
    assert s["messages"][3]["content"].startswith("East")  # the follow-up used memory
    profiler = next(e for e in s["messages"][1]["trace"] if e.get("agent") == "Profiler" and e["status"] == "done")
    assert "memory" in profiler["detail"]

    png = base64.b64encode(base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")).decode()
    res = client.post(f"/api/sessions/{sid}/report",
                      json={"images": {s["overview"]["charts"][0]["id"]: "data:image/png;base64," + png, "x": "junk"}})
    assert res.status_code == 200 and res.content.startswith(b"%PDF")


def test_bad_uploads_are_friendly():
    for name, body in (("a.pdf", b"x"), ("a.csv", b""), ("a.csv", b"\x00\x01binary")):
        res = client.post("/api/sessions", files={"file": (name, io.BytesIO(body))})
        assert res.status_code == 400 and len(res.json()["detail"]) > 20


def test_upload_keeps_a_safe_name():
    res = client.post("/api/sessions", files={"file": ("../../<b>x</b>.csv", io.BytesIO(b"a,b\n1,2\n3,4\n"))})
    assert res.status_code == 200 and "/" not in res.json()["name"] and "<" not in res.json()["name"]


def test_markup_in_the_data_does_not_break_the_report():
    res = client.post("/api/sessions", files={"file": ("x.csv", io.BytesIO(b"<i>team,score\n<b>A & B,2\n<u>C,4\n"))})
    sid = res.json()["id"]
    events(client.post(f"/api/sessions/{sid}/analyse", json={}))
    assert client.post(f"/api/sessions/{sid}/report", json={}).content.startswith(b"%PDF")


def test_errors():
    assert client.get("/api/sessions/nope").status_code == 404
    sid = client.post("/api/sessions/sample/weather").json()["id"]
    assert client.post(f"/api/sessions/{sid}/report", json={}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/chat", json={"question": "   "}).status_code == 400
    assert client.get("/api/status", headers={"host": "evil.example"}).status_code == 400

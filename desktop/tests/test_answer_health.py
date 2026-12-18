"""Tests for the answer health check (core/answer_health.py).

Based on real failures in my testing: answers cut off at the 2048-token
limit with no warning (A4, B1), and an answer stuck repeating "0" (A3, 2B run 1).
"""
import pytest
from fastapi.testclient import TestClient

from core import answer_health


# ---- loop detection ----------------------------------------------------------

def test_detects_the_real_zero_loop():
    # what the A3 2B run 1 answer turned into
    text = "Framework Reference:\n- CIS Controls: This configuration directly violates **CIS Controls 1" + "0" * 2000
    assert answer_health.find_loop(text)


def test_detects_repeated_phrase():
    assert answer_health.find_loop("Findings: " + "policy is wrong. " * 40)


def test_normal_answer_is_not_a_loop():
    text = (
        "1. Critical: FullAdminAccess grants Action * on Resource *.\n"
        "2. High: AllowCloudTrailWrite lets anyone stop logging.\n"
        "3. Medium: DenyMFASetup blocks MFA.\n"
    ) * 3
    assert not answer_health.find_loop(text)


def test_markdown_lines_are_not_loops():
    text = "| ID | Title |\n|" + "-" * 60 + "|" + "-" * 60 + "|\n" + "=" * 80 + "\n"
    assert not answer_health.find_loop(text)


# ---- warning notes -----------------------------------------------------------

def test_warning_when_cut_off():
    assert answer_health.warning("length", False) == answer_health.TRUNCATED_NOTE


def test_warning_when_loop_stopped():
    assert answer_health.warning("stopped", True) == answer_health.LOOP_NOTE


def test_no_warning_for_normal_finish():
    assert answer_health.warning("stop", False) == ""
    assert answer_health.warning(None, False) == ""


# ---- through the /chat/stream endpoint ----------------------------------------

@pytest.fixture
def client():
    from server.app import app as server_app

    with TestClient(server_app) as c:
        yield c


def _engagement(client, name):
    resp = client.post("/engagements", json={"client_name": "Health Co", "engagement_name": name})
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


def _history_text(client, eng_id):
    turns = client.get(f"/chat/history/{eng_id}").json()["turns"]
    return " ".join(t.get("content", "") for t in turns)


def test_stream_adds_note_when_answer_is_cut_off(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        for word in "1. Critical: hard-coded password in".split(" "):
            yield word + " "
        yield {"finish_reason": "length"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    eng = _engagement(client, "Cut off")
    resp = client.post("/chat/stream", json={"engagement_id": eng, "message": "What vulnerabilities are in this app?"})

    assert resp.status_code == 200
    assert resp.text.endswith(answer_health.TRUNCATED_NOTE)
    assert "was cut off" in _history_text(client, eng)


def test_stream_stops_a_loop_early_and_adds_note(client, monkeypatch):
    sent = {"tokens": 0, "closed": False}

    async def fake_stream(messages, temperature=0.2):
        try:
            yield "CIS Controls 1"
            for _ in range(5000):
                sent["tokens"] += 1
                yield "0"
        finally:
            sent["closed"] = True

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    eng = _engagement(client, "Loop")
    resp = client.post("/chat/stream", json={"engagement_id": eng, "message": "What are the issues?"})

    assert resp.status_code == 200
    assert resp.text.endswith(answer_health.LOOP_NOTE)
    assert sent["tokens"] < 100      # stopped early, not after 5,000 tokens
    assert sent["closed"]            # the engine stream was closed


def test_stream_without_problems_has_no_note(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield "All good. "
        yield {"finish_reason": "stop"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    eng = _engagement(client, "Fine")
    resp = client.post("/chat/stream", json={"engagement_id": eng, "message": "Is this fine?"})

    assert resp.text == "All good. "
"""Tests for the self-check workflow (core/self_check.py).

Based on real problems from my tests: A4 was cut off on every run, and answers
cited "(A03:2025 Injection)" for SQL injection when Injection is A05:2025.
"""
import pytest
from fastapi.testclient import TestClient

from core import answer_health, config, reference_checker, self_check

SQLI_ANSWER = (
    "1. SQL Injection in register_user()\n"
    "- Framework Reference: OWASP Top 10:2025 (A03:2025 Injection): user input is put "
    "straight into the SQL query, so an attacker can change the query.\n"
)


@pytest.fixture
def client():
    from server.app import app as server_app

    with TestClient(server_app) as c:
        yield c


@pytest.fixture(autouse=True)
def _self_check_on(monkeypatch):
    monkeypatch.setattr(config.settings, "self_check", True)
    monkeypatch.setattr(config.settings, "reference_check", True)


def _engagement(client):
    resp = client.post("/engagements", json={"client_name": "Self Co", "engagement_name": "Check"})
    return resp.json()["id"]


def _ask(client, message="What vulnerabilities are in this application?"):
    return client.post("/chat/stream", json={"engagement_id": _engagement(client), "message": message})


# ---- 1. auto-continue ---------------------------------------------------------------

def test_cut_off_answer_is_continued_automatically(client, monkeypatch):
    calls = []

    async def fake_stream(messages, temperature=0.2):
        calls.append(messages)
        if len(calls) == 1:
            yield "13. Unsafe yaml.load in load_config()\n14. Debug mode"
            yield {"finish_reason": "length"}
        else:
            yield " on, listening on all interfaces (app.run)."
            yield {"finish_reason": "stop"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    resp = _ask(client)

    assert "14. Debug mode on, listening on all interfaces" in resp.text
    assert self_check.CONTINUED_NOTE in resp.text
    assert answer_health.TRUNCATED_NOTE not in resp.text
    # the continuation was given the partial answer and asked to carry on
    assert calls[1][-2] == {"role": "assistant", "content": "13. Unsafe yaml.load in load_config()\n14. Debug mode"}
    assert calls[1][-1]["content"] == self_check.CONTINUE_PROMPT


def test_continues_at_most_once_then_warns(client, monkeypatch):
    calls = []

    async def fake_stream(messages, temperature=0.2):
        calls.append(messages)
        yield f"part {len(calls)} "
        yield {"finish_reason": "length"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    resp = _ask(client)

    assert len(calls) == 1 + self_check.MAX_CONTINUATIONS
    assert answer_health.TRUNCATED_NOTE in resp.text
    assert self_check.CONTINUED_NOTE in resp.text   # both notes: continued, but cut off again


def test_continuation_drops_old_history_to_save_context():
    messages = [
        {"role": "system", "content": "persona"},
        {"role": "user", "content": "old question"},
        {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "context + new question"},
    ]
    cont = self_check.continuation_messages(messages, "partial")
    assert [m["content"] for m in cont] == ["persona", "context + new question", "partial", self_check.CONTINUE_PROMPT]


def test_no_continuation_when_switched_off(client, monkeypatch):
    calls = []

    async def fake_stream(messages, temperature=0.2):
        calls.append(messages)
        yield "cut "
        yield {"finish_reason": "length"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr(config.settings, "self_check", False)
    resp = _ask(client)

    assert len(calls) == 1
    assert answer_health.TRUNCATED_NOTE in resp.text


# ---- 2. reference repair -----------------------------------------------------------

def test_wrong_owasp_reference_gets_verified_correction(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield SQLI_ANSWER
        yield {"finish_reason": "stop"}

    prompts = []

    async def fake_chat(messages, temperature=0.2, json_mode=False, max_tokens=None):
        prompts.append(messages[0]["content"])
        return "1: A05:2025"

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr("core.routers.chat.chat", fake_chat)
    resp = _ask(client)

    assert "Suggested corrections" in resp.text
    assert "Instead of A03:2025, use **A05:2025: Injection**" in resp.text
    # the model was shown the sentence and real options from Fortis's data
    assert "user input is put straight into the SQL query" in prompts[0]
    assert "A05:2025: Injection" in prompts[0]


def test_made_up_pick_is_not_shown(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield SQLI_ANSWER
        yield {"finish_reason": "stop"}

    async def fake_chat(messages, temperature=0.2, json_mode=False, max_tokens=None):
        return "1: A99:2025"   # not one of the offered options

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr("core.routers.chat.chat", fake_chat)
    resp = _ask(client)

    assert "Suggested corrections" not in resp.text
    assert "A99" not in resp.text


def test_no_repair_call_when_references_are_fine(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield "SQL injection is OWASP Top 10:2025 A05:2025: Injection."
        yield {"finish_reason": "stop"}

    called = []

    async def fake_chat(*args, **kwargs):
        called.append(True)
        return ""

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr("core.routers.chat.chat", fake_chat)
    _ask(client)

    assert called == []


def test_old_owasp_edition_fixed_without_the_model(client, monkeypatch):
    # 24 Dec harness run: the model picked the wrong 2025 ID for 2 of 2 OWASP 2021
    # references, so these now come from the official mapping instead
    async def fake_stream(messages, temperature=0.2):
        yield "Weak hashing falls under OWASP A02:2021 Cryptographic Failures."
        yield {"finish_reason": "stop"}

    called = []

    async def fake_chat(*args, **kwargs):
        called.append(True)
        return ""

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr("core.routers.chat.chat", fake_chat)
    resp = _ask(client)

    assert called == []      # no model call needed
    assert "Instead of A02:2021, use **A04:2025: Cryptographic Failures**" in resp.text


def test_right_id_with_wrong_title_can_be_kept(client, monkeypatch):
    # C2 (26 Dec): "T1189 (Exploit Public-Facing Application)" - the ID is right, only
    # the title is wrong. The cited ID must be an option, so it isn't "corrected" to T1190.
    async def fake_stream(messages, temperature=0.2):
        yield "The victim browsed to a compromised site: MITRE ATT&CK T1189 (Exploit Public-Facing Application)."
        yield {"finish_reason": "stop"}

    prompts = []

    async def fake_chat(messages, temperature=0.2, json_mode=False, max_tokens=None):
        prompts.append(messages[0]["content"])
        return "1: T1189"

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr("core.routers.chat.chat", fake_chat)
    resp = _ask(client)

    assert "- T1189: Drive-by Compromise" in prompts[0]      # offered as an option
    assert "Keep T1189, but its title is **Drive-by Compromise**" in resp.text


def test_parse_choices_only_accepts_offered_ids():
    problems = [{"candidates": ["A05:2025", "A01:2025"]}, {"candidates": ["CWE-20"]}]
    reply = "1: a05:2025\n2: NONE\n3: A01:2025"
    assert self_check.parse_choices(reply, problems) == {1: "A05:2025"}
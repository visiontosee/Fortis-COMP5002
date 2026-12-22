"""Tests for the reference checker (core/reference_checker.py).

Every example below is a real reference from my test answers (A1, A3, A4, B1),
checked by hand first (see docs/evaluation/).
"""
import pytest
from fastapi.testclient import TestClient

from core import config, reference_checker as rc


def _status(text, ref_id):
    for r in rc.check_answer(text):
        if r["id"] == ref_id:
            return r
    raise AssertionError(f"{ref_id} not found in {rc.check_answer(text)}")


# ---- correct references pass ----------------------------------------------------

def test_correct_cwe_is_verified():
    r = _status("CWE: CWE-89 (Improper Neutralization of Special Elements used in SQL Construction)", "CWE-89")
    assert r["status"] == "verified"
    assert r["url"] == "https://cwe.mitre.org/data/definitions/89.html"


def test_correct_owasp_2025_is_verified():
    r = _status("1. Immediate Priority: Software Supply Chain Failures (A03:2025)", "A03:2025")
    assert r["status"] == "verified"
    assert r["official_title"] == "Software Supply Chain Failures"


def test_description_copied_from_data_counts_as_correct():
    # A3 (4B): the answer quoted Fortis's own A.8.1 text instead of the title
    r = _status("ISO 27001 A.8.1 (Information stored on and processed by user endpoint devices is protected)", "A.8.1")
    assert r["status"] == "verified"


def test_framework_name_in_brackets_is_not_a_title():
    r = _status("Framework Reference: CIS-9 (CIS Controls v8.1)", "CIS-9")
    assert r["status"] == "verified"


# ---- wrong titles are caught ------------------------------------------------------

def test_mixed_up_mitre_title_points_to_real_owner():
    # A4 (4B, lab)
    r = _status("MITRE ATT&CK T1053.001 (Exploitation for Client Execution): Attackers exploit", "T1053.001")
    assert r["status"] == "wrong_title"
    assert "T1203" in r["note"]


def test_wrong_title_on_id_not_in_data_still_flagged():
    # A4 after the health check: T1083 isn't in Fortis's data, but the title is T1203's
    r = _status("MITRE ATT&CK T1083 (Exploitation for Client Execution): Exploiting files", "T1083")
    assert r["status"] == "wrong_title"
    assert "T1203" in r["note"]


def test_cwe_22_with_cwe_20_title():
    r = _status("CWE: CWE-22 (Improper Input Validation)", "CWE-22")
    assert r["status"] == "wrong_title"
    assert "CWE-20" in r["note"]


def test_nist_ac3_called_least_privilege():
    # B1 (4B, before): Least Privilege is AC-6
    r = _status("NIST 800-53 AC-3: Least Privilege.", "AC-3")
    assert r["status"] == "wrong_title"
    assert "AC-6" in r["note"]


def test_cis_5_called_secure_configuration():
    r = _status("CIS Control 5: Secure Configuration of Enterprise Assets", "CIS-5")
    assert r["status"] == "wrong_title"
    assert "CIS-4" in r["note"]


# ---- other problems ----------------------------------------------------------------

def test_owasp_2021_is_older_edition():
    r = _status("1. A01:2021 - Broken Access Control", "A01:2021")
    assert r["status"] == "wrong_edition"


def test_made_up_cis_ids_are_invalid():
    # A1 (laptop): "CIS-AC-2" and "CIS-N-1"
    results = rc.check_answer("See CIS-AC-2 and CIS-N-1.")
    assert {r["status"] for r in results} == {"invalid"}
    assert len(results) == 2


def test_cis_number_above_18_is_invalid():
    assert _status("CIS Control 25: something", "CIS-25")["status"] == "invalid"


def test_unknown_id_is_not_called_made_up():
    r = _status("CWE-903 (Use of a Deserialization Library with Unsafe Deserialization)", "CWE-903")
    assert r["status"] == "not_in_data"
    assert "can't be checked" in r["note"]


# ---- no false alarms ----------------------------------------------------------------

def test_summary_lines_with_several_ids_are_not_flagged():
    text = "OWASP\n4. Harden the Build (A03/A02): Scan dependencies\n2. Access Control & Misconfiguration (A01, A02)"
    assert all(r["status"] == "verified" for r in rc.check_answer(text))


def test_cis_version_number_is_not_a_control():
    ids = [r["id"] for r in rc.check_answer("Aligned with CIS Controls v8.1 overall.")]
    assert "CIS-8" not in ids


def test_bare_a07_only_counts_in_owasp_answers():
    assert rc.check_answer("Room A07 is on floor 2.") == []


def test_answer_without_references_gets_no_section():
    assert rc.format_section(rc.check_answer("Use parameterised queries.")) == ""


# ---- metric -------------------------------------------------------------------------

def test_summary_accuracy_ignores_uncheckable_refs():
    results = rc.check_answer(
        "CWE-89: SQL injection. CWE-22 (Improper Input Validation). "
        "CWE-903 (Use of a Deserialization Library with Unsafe Deserialization)"
    )
    s = rc.summary(results)
    assert s["verified"] == 1 and s["wrong_title"] == 1 and s["not_in_data"] == 1
    assert s["accuracy"] == 0.5     # 1 of the 2 checkable references


# ---- through the chat ---------------------------------------------------------------

@pytest.fixture
def client():
    from server.app import app as server_app

    with TestClient(server_app) as c:
        yield c


def _engagement(client):
    resp = client.post("/engagements", json={"client_name": "Ref Co", "engagement_name": "Refs"})
    return resp.json()["id"]


def test_stream_answer_gets_reference_check(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield "Command injection maps to MITRE ATT&CK T1053 (Task Scheduling). "
        yield "CWE-22 (Improper Input Validation)."

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr(config.settings, "reference_check", True)
    resp = client.post("/chat/stream", json={"engagement_id": _engagement(client), "message": "Issues?"})

    assert "**Reference check**" in resp.text
    assert "CWE-20" in resp.text


def test_reference_check_can_be_switched_off(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield "CWE-22 (Improper Input Validation)."

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    monkeypatch.setattr(config.settings, "reference_check", False)
    resp = client.post("/chat/stream", json={"engagement_id": _engagement(client), "message": "Issues?"})

    assert "Reference check" not in resp.text


# ---- titles inside the same brackets (missed in the live A4 test) -------------------

LIVE_A4 = """- OWASP Top 10:2025 (A03:2025 Injection): Explicitly covers SQL Injection as a primary risk.
- OWASP Top 10:2025 (A04:2025 Cryptographic Failures / A03:2025 Misconfiguration): Explicitly warns against pickle
- OWASP Top 10:2025 (A04:2025 Cryptographic Failures): Recommends against using weak algorithms like MD5"""


def test_title_inside_same_brackets_is_checked():
    r = _status(LIVE_A4, "A03:2025")
    assert r["status"] == "wrong_title"
    assert r["official_title"] == "Software Supply Chain Failures"
    assert "A05:2025" in r["note"]      # "Injection" is A05


def test_correct_title_inside_same_brackets_still_passes():
    assert _status(LIVE_A4, "A04:2025")["status"] == "verified"


def test_sentence_after_id_is_not_read_as_a_title():
    assert _status("CWE-89 is the most common web weakness: fix it first.", "CWE-89")["status"] == "verified"
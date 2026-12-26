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


# ---- fixes after the harness run of 24 Dec (examples from those answers) -----------

def test_description_after_colon_is_not_a_title():
    # A4 on, run 2: a sentence about A.8.8, not a wrong title
    text = ("**ISO 27001 A.8.8:** The presence of these vulnerabilities indicates a failure "
            "to identify and remediate technical vulnerabilities in a timely manner.")
    assert _status(text, "A.8.8")["status"] == "verified"


def test_description_in_brackets_is_not_a_title():
    # A4 on, run 1
    text = "**ISO 27001 A.8.8** (Requires robust technical controls for data protection)."
    assert _status(text, "A.8.8")["status"] == "verified"


def test_short_wrong_titles_are_still_flagged():
    # the description rule must not hide real wrong titles (A3 on, run 1 / A4 on, run 3)
    assert _status("**NIST CSF PR.DS (Detect):** Implement monitoring", "PR.DS")["status"] == "wrong_title"
    assert _status("CWE-77 (Improper Validation of External Input)", "CWE-77")["status"] == "wrong_title"


def test_is_description():
    assert rc.is_description("Requires management to ensure security is applied")
    assert rc.is_description("implied by your provided CWE-79 context")
    assert not rc.is_description("Exploitation for Client Execution")
    assert not rc.is_description("Improper Neutralization of Special Elements used in an SQL Command ('SQL Injection')")


def test_hipaa_subparagraph_is_one_reference():
    # A3 on, run 1: "(ii)(A)" used to be read as the title "ii"
    r = _status("**HIPAA 164.308(a)(2)(ii)(A) (Audit Controls):** Requires the implementation", "164.308(a)(2)")
    assert r["claim"] == "Audit Controls"
    assert r["status"] == "wrong_title"
    assert "164.312(b)" in r["note"]


def test_owasp_2021_gets_fixed_replacement_by_title():
    # A4 on, run 2: the self-check model suggested A02:2025 for both of these
    text = "The issues align with A01:2021 Broken Access Control, A02:2021 Cryptographic Failures, and more."
    assert _status(text, "A01:2021")["replacement"] == "A01:2025"
    assert _status(text, "A02:2021")["replacement"] == "A04:2025"


def test_owasp_2021_title_wins_over_wrong_number():
    # A4 on, run 3: "A02:2021 – Broken Access Control" (A02:2021 was Cryptographic Failures)
    r = _status("OWASP Top 10:2021 (A02:2021 – Broken Access Control) | ISO", "A02:2021")
    assert r["replacement"] == "A01:2025"


def test_owasp_2021_without_title_uses_official_mapping():
    r = _status("This is covered by OWASP A02:2021.", "A02:2021")
    assert r["replacement"] == "A04:2025"


def test_owasp_2021_title_matching_neither_edition_gets_no_replacement():
    # A4 on, run 2: A06:2021 was Vulnerable and Outdated Components
    r = _status("They align with A06:2021 Broken Authentication.", "A06:2021")
    assert r["status"] == "wrong_edition"
    assert r["replacement"] is None
    assert "doesn't match" in r["note"]


def test_bare_owasp_ids_follow_the_answers_edition():
    # B1 off, run 3 used the 2021 list but wrote bare "A02"
    old = "Based on the OWASP Top 10 (2021):\n### 2. Cryptographic Failures (A02)"
    r = _status(old, "A02:2021")
    assert r["status"] == "wrong_edition" and r["replacement"] == "A04:2025"
    new = "Based on the OWASP Top 10:2025:\n### 2. Security Misconfiguration (A02)"
    assert _status(new, "A02:2025")["status"] == "verified"


# ---- fixes after the harness run of 26 Dec ---------------------------------------------

def test_description_with_include_is_not_a_title():
    # A4 on (26 Dec): "A.8.8: Technical vulnerabilities include exposed credentials"
    text = "**ISO/IEC 27001 A.8.8:** Technical vulnerabilities include exposed credentials."
    assert _status(text, "A.8.8")["status"] == "verified"


def test_bold_owasp_title_is_read():
    # A4 on (26 Dec): the bold title was missed, so the number mapping gave A03:2025
    text = "*   **OWASP Top 10 2021:** **A06:2021 Broken Access Control** (often coupled with RCE)"
    r = _status(text, "A06:2021")
    assert r["claim"] == "Broken Access Control"
    assert r["replacement"] == "A01:2025"


# ---- ATT&CK data gap found with the original dataset (26 Dec) ------------------------

def test_drive_by_compromise_is_in_the_data():
    # C1/C2: T1189 wasn't in Fortis's data, so it could only be "corrected" to T1190
    r = _status("Initial access: T1189 (Drive-by Compromise) via a compromised site.", "T1189")
    assert r["status"] == "verified"
    r = _status("T1189 (Exploit Public-Facing Application)", "T1189")
    assert r["status"] == "wrong_title"
    assert r["official_title"] == "Drive-by Compromise"
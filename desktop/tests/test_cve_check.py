"""CVE checks in the Reference check (28 Dec).

Based on my dataset answers (26 Dec): 4 of 12 named a CVE although the Cerber report
names none, and CVE-2017-11882 was given for a Flash exploit (it's a Microsoft Office flaw).
Uses Fortis's real offline KEV copy (core/cve/cisa_kev.json).
"""
import json

import pytest
from fastapi.testclient import TestClient

from core import reference_checker as rc


@pytest.fixture
def client():
    from server.app import app as server_app

    with TestClient(server_app) as c:
        yield c


def _one(answer, cve, context=None):
    return next(r for r in rc.check_answer(answer, context=context) if r["id"] == cve)


def test_kev_copy_is_loaded_with_its_version():
    kev = rc.load_kev()
    assert kev["version"] and len(kev["entries"]) > 1000


def test_known_cve_is_enriched_with_product():
    r = _one("The exploit was CVE-2016-4117.", "CVE-2016-4117")
    assert r["status"] == "verified"
    assert "Adobe Flash Player" in r["official_title"]
    assert r["url"] == "https://nvd.nist.gov/vuln/detail/CVE-2016-4117"


def test_wrong_product_is_flagged():
    # C1 (26 Dec): an Office CVE given for the Flash exploit
    r = _one("Exploited CVE-2017-11882 (Adobe Flash Player vulnerability).", "CVE-2017-11882")
    assert r["status"] == "wrong_title"
    assert "Microsoft Office" in r["official_title"]


def test_sentence_after_cve_is_not_a_title():
    r = _one("The Flash vulnerability (CVE-2017-11882 is the likely candidate).", "CVE-2017-11882")
    assert r["status"] == "verified"


def test_cve_not_in_kev_cannot_be_checked():
    r = _one("This maps to CVE-2017-11887.", "CVE-2017-11887")
    assert r["status"] == "not_in_data"
    assert "Known Exploited Vulnerabilities" in r["note"]


def test_grounding_against_what_the_model_was_given():
    report = "Incident report: Flash Player 19.0.0.185 was exploited. No CVE was identified."
    r = _one("The likely CVE is CVE-2015-8679.", "CVE-2015-8679", context=report)
    assert r["grounded"] is False
    section = rc.format_section(rc.check_answer("The likely CVE is CVE-2015-8679.", context=report))
    assert "Not in your documents" in section and "1 CVE(s) not in your documents" in section

    r = _one("The advisory lists CVE-2016-4117.", "CVE-2016-4117", context="Advisory: patch CVE-2016-4117 now.")
    assert r["grounded"] is True


def test_without_context_grounding_is_unknown():
    r = _one("See CVE-2016-4117.", "CVE-2016-4117")
    assert "grounded" not in r
    assert rc.summary([r])["cve_not_grounded"] == 0


def test_update_script_rejects_a_file_that_is_not_kev(tmp_path):
    from scripts import update_kev
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        update_kev.main(str(bad))


def test_cve_link_is_a_trusted_host():
    from server.app import _is_allowed_link
    assert _is_allowed_link("https://nvd.nist.gov/vuln/detail/CVE-2016-4117")
    assert not _is_allowed_link("https://nvd.nist.gov.evil.example/vuln/detail/CVE-2016-4117")


def test_chat_marks_cves_from_the_question_as_grounded(client, monkeypatch):
    async def fake_stream(messages, temperature=0.2):
        yield "CVE-2016-4117 matches your question; CVE-2017-11882 is my own guess."
        yield {"finish_reason": "stop"}

    monkeypatch.setattr("core.routers.chat.chat_stream", fake_stream)
    eng = client.post("/engagements", json={"client_name": "CVE Co", "engagement_name": "CVE"}).json()["id"]
    resp = client.post("/chat/stream", json={"engagement_id": eng,
                                             "message": "Is CVE-2016-4117 relevant here?"})
    lines = {l.split(":")[0]: l for l in resp.text.splitlines() if "CVE-" in l and l.startswith("- ")}
    assert "Not in your documents" not in lines["- ✅ CVE-2016-4117"]
    assert "Not in your documents" in lines["- ✅ CVE-2017-11882"]
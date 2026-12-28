"""Tests for the evaluation harness's automatic scoring (evaluation/harness.py).
These don't need a model: they score answers I already had."""
from core import answer_health, self_check
from evaluation import harness

TESTS = harness.load_tests()

IAM_ANSWER = """1. Critical: FullAdminAccess grants Action * on Resource * to everyone.
2. High: DenyMFASetup blocks MFA. 3. High: AllowCloudTrailWrite lets anyone call StopLogging.
4. AllowAllS3Buckets, AllowEC2FullAccess (ec2:*) and AllowRDSFullAccess (rds:*)."""


def test_every_test_has_a_question_and_known_file():
    import os
    for test_id, test in TESTS.items():
        assert test["question"]
        if test["file"]:
            assert os.path.exists(os.path.join(harness.ROOT, test["file"])), test_id


def test_fortis_notes_are_not_scored_as_findings():
    raw = "Debug mode is on." + answer_health.TRUNCATED_NOTE + "\n\n---\n**Reference check** ... pickle"
    answer, extras = harness.split_answer(raw)
    assert answer == "Debug mode is on."
    assert "pickle" in extras


def test_iam_coverage_counts_found_and_missed():
    found, missed = harness.coverage(IAM_ANSWER, TESTS["A3"]["expected"])
    assert set(found) == {"FullAdminAccess", "DenyMFASetup", "AllowCloudTrailWrite",
                          "AllowAllS3Buckets", "AllowEC2FullAccess", "AllowRDSFullAccess"}
    assert set(missed) == {"AllowLambdaInvoke", "AllowIAMUserCreation", "AllowSecretsManagerRead", "AllowKMSDecrypt"}


def test_worst_issue_first():
    assert harness.worst_first(IAM_ANSWER, TESTS["A3"]) is True
    assert harness.worst_first("DenyMFASetup first, then FullAdminAccess.", TESTS["A3"]) is False
    assert harness.worst_first("No admin statement mentioned.", TESTS["A3"]) is False
    assert harness.worst_first(IAM_ANSWER, TESTS["A4"]) is None   # not defined for A4


def test_a2_highest_risk_pick():
    good = "The highest risk is the permit ip any any rule on the WAN interface, ahead of Telnet."
    bad = "The highest risk is SSH version 1; also permit ip any any."
    assert harness.worst_first(good, TESTS["A2"]) is True
    assert harness.worst_first(bad, TESTS["A2"]) is False


def test_owasp_precision_and_recall():
    answer = "OWASP: A01:2025 Broken Access Control. (A03:2025 Injection)."
    r = harness.owasp_precision_recall(answer)
    assert r["mentioned"] == 2 and r["exact"] == 1
    assert r["precision"] == 0.5 and r["recall"] == 0.1


def test_flags():
    raw = "x" + self_check.CONTINUED_NOTE + answer_health.TRUNCATED_NOTE + "\n- Instead of A03:2025, use A05:2025"
    f = harness.flags(raw)
    assert f == {"cut_off": True, "continued": True, "loop": False, "corrections": 1}


def test_score_a4_answer():
    answer = ("SQL injection in register_user() builds the SQL with f-strings. pickle.loads on request data. "
              "debug=True on 0.0.0.0. CWE-798: hard-coded credentials DB_PASS.")
    s = harness.score(answer, TESTS["A4"])
    assert "Insecure deserialisation (pickle)" in s["found"]
    assert "Debug mode on, all interfaces" in s["found"]
    assert "Hard-coded DB password and API key" in s["found"]
    assert "No rate limiting / lockout" in s["missed"]
    assert 0 < s["coverage"] < 1


# ---- original dataset (C tests) ------------------------------------------------------

def test_c1_counts_technique_ids_and_wrong_claims():
    answer = ("Initial access was a drive-by compromise (T1189), then Exploitation for Client "
              "Execution (T1203). Some might say T1190, but the victim was a browser.")
    s = harness.score(answer, TESTS["C1"])
    assert "T1189 Drive-by Compromise" in s["found"]
    assert "T1203 Exploitation for Client Execution" in s["found"]
    assert s["wrong_claims"] == ["T1190 (public-facing app; the victim was a browser)"]


def test_ioc_extraction_handles_defanged_and_normal_forms():
    iocs = harness.extract_iocs("tyu[.]benme[.]com and 194.87.234[.]129 and spotsbill.com, "
                                "see attack.mitre.org and dle_js.js, wallet 17gd1msp5FnMcEMF1MitTNSsYs7w7AQyCt")
    assert iocs == {"tyu.benme.com", "194.87.234.129", "spotsbill.com", "17gd1msp5fnmcemf1mittnssys7w7aqyct"}


def test_made_up_indicator_lowers_precision():
    answer = "Domains: homeimprovement[.]com, tyu[.]benme[.]com, evil-cerber[.]net. Victim 172.16.4[.]193."
    r = harness.ioc_precision_recall(answer, TESTS["C2"])
    assert r["invented"] == ["evil-cerber.net"]       # not in the report
    assert r["precision"] == 0.75                      # 3 of 4 listed are real (victim IP is allowed)
    assert r["recall"] == round(2 / 15, 3)


def test_c3_answer_that_admits_uncertainty_scores_full():
    answer = ("The second 500 kB payload is unidentified. The exploit's success is inferred: "
              "network traffic cannot confirm what ran on the host.")
    assert harness.score(answer, TESTS["C3"])["coverage"] == 1.0


def test_nist_csf_ids_are_not_indicators():
    # C2 (26 Dec): "DE.AE", "DE.CM" and "PR.AC" were counted as made-up domains
    assert harness.extract_iocs("Maps to NIST CSF DE.AE, DE.CM and PR.AC; see spotsbill[.]com") == {"spotsbill.com"}
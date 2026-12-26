"""Tests for framework-aware retrieval (core/framework_router.py).

Based on test B1: "What are the OWASP Top 10 risks..." returned no OWASP
entries before this change (docs/evidence/retrieval-check-B1.txt).
"""
import json
import os

from core import config, framework_router, rag, vectorstore

B1_QUESTION = "What are the OWASP Top 10 risks I should check first in a new web application?"
_FRAMEWORK_DIR = os.path.join(os.path.dirname(framework_router.__file__), "frameworks")


def _seed(framework, filename):
    with open(os.path.join(_FRAMEWORK_DIR, filename)) as f:
        vectorstore.seed_framework_chunks(framework, json.load(f))


def _framework_lines(block, framework):
    return [line for line in block.splitlines() if line.startswith(f"[{framework} ")]


# ---- detecting framework names -------------------------------------------------

def test_detects_owasp_in_b1_question():
    assert framework_router.detect_frameworks(B1_QUESTION) == ["OWASP_TOP10"]


def test_detects_two_frameworks_in_order_b2_question():
    q = "Compare NIST CSF 2.0 functions with CIS Controls v8.1 in a table."
    assert framework_router.detect_frameworks(q) == ["NIST_CSF", "CIS_CONTROLS"]


def test_cis_benchmarks_is_not_cis_controls():
    assert framework_router.detect_frameworks("CIS Benchmarks for Ubuntu") == ["CIS_BENCHMARKS"]


def test_detects_mitre_attack():
    assert framework_router.detect_frameworks("Which MITRE ATT&CK technique is this?") == ["MITRE_ATTACK"]


def test_no_framework_named_returns_empty():
    assert framework_router.detect_frameworks("What are the security issues in this IAM policy?") == []


def test_case_insensitive():
    assert framework_router.detect_frameworks("list the owasp top 10") == ["OWASP_TOP10"]


# ---- retrieval -------------------------------------------------------------------

def test_b1_question_gets_all_ten_owasp_entries_in_order(monkeypatch):
    _seed("OWASP_TOP10", "owasp_top10.json")
    _seed("CIS_CONTROLS", "cis_controls.json")
    monkeypatch.setattr(config.settings, "framework_routing", True)

    block = rag.build_context_block("fr-b1", B1_QUESTION)
    owasp = _framework_lines(block, "OWASP_TOP10")

    assert len(owasp) == 10
    assert owasp[0].startswith("[OWASP_TOP10 A01:2025")
    assert owasp[-1].startswith("[OWASP_TOP10 A10:2025")
    assert not _framework_lines(block, "CIS_CONTROLS")


def test_switched_off_uses_normal_search(monkeypatch):
    _seed("OWASP_TOP10", "owasp_top10.json")
    monkeypatch.setattr(config.settings, "framework_routing", False)

    block = rag.build_context_block("fr-off", B1_QUESTION)
    # no documents are uploaded here, so every line starting with "[" is a framework entry
    lines = [line for line in block.splitlines() if line.startswith("[")]

    # normal search: at most top_k framework entries, so never the full list of 10
    assert len(lines) <= config.settings.top_k_framework


def test_big_framework_is_searched_not_listed(monkeypatch):
    _seed("MITRE_ATTACK", "mitre_attack.json")
    monkeypatch.setattr(config.settings, "framework_routing", True)

    block = rag.build_context_block("fr-mitre", "Which MITRE ATT&CK technique covers command line use?")
    mitre = _framework_lines(block, "MITRE_ATTACK")

    assert 0 < len(mitre) <= config.settings.top_k_framework
    assert all(line.startswith("[MITRE_ATTACK ") for line in mitre)


def test_cis_controls_sorted_naturally(monkeypatch):
    _seed("CIS_CONTROLS", "cis_controls.json")
    monkeypatch.setattr(config.settings, "framework_routing", True)

    block = rag.build_context_block("fr-cis", "List the CIS Controls")
    ids = [line.split()[1].rstrip("]") for line in _framework_lines(block, "CIS_CONTROLS")]

    assert ids[:3] == ["CIS-1", "CIS-2", "CIS-3"]
    assert ids[-1] == "CIS-18"


def test_new_framework_entries_reach_an_existing_install(monkeypatch):
    # T1189 was added to mitre_attack.json on 26 Dec. Before, an already seeded
    # framework was skipped, so only fresh installs got new entries.
    from core import vectorstore
    entries = [{"id": "TX001", "text": "first entry"}]
    vectorstore.seed_framework_chunks("TEST_FW", entries, force=True)
    vectorstore.seed_framework_chunks("TEST_FW", entries + [{"id": "TX002", "text": "new entry"}])
    ids = set(vectorstore._frameworks.get(where={"framework": "TEST_FW"})["ids"])
    assert ids == {"TEST_FW::TX001", "TEST_FW::TX002"}
    vectorstore._frameworks.delete(ids=list(ids))


def test_verbatim_framework_document_is_not_mixed_with_built_ins():
    from core import vectorstore
    vectorstore.load_verbatim_framework_document("TEST_FW2", "official.pdf", ["official text"])
    vectorstore.seed_framework_chunks("TEST_FW2", [{"id": "TX001", "text": "built-in"}])
    metas = vectorstore._frameworks.get(where={"framework": "TEST_FW2"})["metadatas"]
    assert [m["source_type"] for m in metas] == ["verbatim_official"]
    vectorstore._frameworks.delete(ids=vectorstore._frameworks.get(where={"framework": "TEST_FW2"})["ids"])
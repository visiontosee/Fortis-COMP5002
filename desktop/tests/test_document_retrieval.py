"""Tests for choosing framework entries from the uploaded document (core/document_retrieval.py).

Based on test C1 (26 Dec): the question-only search gave the model 4 ATT&CK tactics
and no techniques (docs/evaluation/retrieval-check-c1.py).
"""
from core import config, document_retrieval, rag, vectorstore


def _hit(framework, control_id, text="entry text"):
    return {"text": text, "metadata": {"framework": framework, "control_id": control_id}}


def _doc(text, i=0):
    return {"text": f"[From cerber-incident-report.md]\n{text}",
            "metadata": {"filename": "cerber-incident-report.md", "chunk_index": i}}


DRIVE_BY = "The user opened a compromised website from a Bing search and an injected script wrote a hidden iframe."
PAYLOAD = "Three executable downloads came from the exploit kit; none start with the normal MZ header, they were encoded."


def _fake_search(answers):
    """Fake framework search: picks the answer list whose keyword is in the search text."""
    calls = []

    def search(text, top_k, multiplier=None, framework=None):
        calls.append((text, framework))
        for keyword, hits in answers.items():
            if keyword in text:
                return hits[:top_k]
        return []
    return search, calls


def test_paragraphs_skip_header_and_short_lines():
    hits = [_doc(f"## 4. Analysis\n\n{DRIVE_BY}\n\n{PAYLOAD}")]
    assert document_retrieval.paragraphs(hits) == [DRIVE_BY, PAYLOAD]


def test_one_entry_per_paragraph_and_tactics_dropped(monkeypatch):
    search, calls = _fake_search({
        "iframe": [_hit("MITRE_ATTACK", "TA0001"), _hit("MITRE_ATTACK", "T1189")],
        "MZ header": [_hit("MITRE_ATTACK", "TA0005"), _hit("MITRE_ATTACK", "T1105")],
    })
    monkeypatch.setattr(vectorstore, "query_frameworks_hybrid", search)

    out = document_retrieval.framework_hits([_doc(f"{DRIVE_BY}\n\n{PAYLOAD}")], ["MITRE_ATTACK"])

    assert [h["metadata"]["control_id"] for h in out] == ["T1189", "T1105"]
    assert all(fw == "MITRE_ATTACK" for _, fw in calls)   # searched within ATT&CK only


def test_same_entry_is_not_repeated(monkeypatch):
    search, _ = _fake_search({"iframe": [_hit("MITRE_ATTACK", "T1189")],
                              "MZ header": [_hit("MITRE_ATTACK", "T1189")]})
    monkeypatch.setattr(vectorstore, "query_frameworks_hybrid", search)
    out = document_retrieval.framework_hits([_doc(f"{DRIVE_BY}\n\n{PAYLOAD}")])
    assert [h["metadata"]["control_id"] for h in out] == ["T1189"]


def test_context_uses_document_paragraphs_for_attack_question(monkeypatch):
    search, _ = _fake_search({"iframe": [_hit("MITRE_ATTACK", "T1189")],
                              "Which MITRE": [_hit("MITRE_ATTACK", "TA0009")]})
    monkeypatch.setattr(vectorstore, "query_frameworks_hybrid", search)
    monkeypatch.setattr(vectorstore, "query_user_documents_hybrid", lambda *a, **k: [_doc(DRIVE_BY)])
    monkeypatch.setattr(vectorstore, "get_framework_entries", lambda fw: [None] * 40)  # ATT&CK is big
    monkeypatch.setattr(config.settings, "document_framework_retrieval", True)

    block = rag.build_context_block("doc-c1", "Which MITRE ATT&CK techniques does this incident show?")

    assert "[MITRE_ATTACK T1189]" in block
    assert "TA0009" not in block          # the question-only tactic is replaced


def test_switched_off_keeps_question_only_search(monkeypatch):
    search, _ = _fake_search({"iframe": [_hit("MITRE_ATTACK", "T1189")],
                              "Which MITRE": [_hit("MITRE_ATTACK", "TA0009")]})
    monkeypatch.setattr(vectorstore, "query_frameworks_hybrid", search)
    monkeypatch.setattr(vectorstore, "query_user_documents_hybrid", lambda *a, **k: [_doc(DRIVE_BY)])
    monkeypatch.setattr(vectorstore, "get_framework_entries", lambda fw: [None] * 40)
    monkeypatch.setattr(config.settings, "document_framework_retrieval", False)

    block = rag.build_context_block("doc-off", "Which MITRE ATT&CK techniques does this incident show?")

    assert "TA0009" in block and "T1189" not in block


def test_small_named_framework_keeps_full_list(monkeypatch):
    # B1-style: OWASP is listed in full; document paragraphs must not replace it
    owasp = [_hit("OWASP_TOP10", f"A{n:02d}:2025") for n in range(1, 11)]
    monkeypatch.setattr(vectorstore, "get_framework_entries", lambda fw: list(owasp))
    monkeypatch.setattr(vectorstore, "query_user_documents_hybrid", lambda *a, **k: [_doc(DRIVE_BY)])
    monkeypatch.setattr(config.settings, "document_framework_retrieval", True)

    block = rag.build_context_block("doc-owasp", "Which OWASP Top 10 risks apply here?")

    assert sum(line.startswith("[OWASP_TOP10 ") for line in block.splitlines()) == 10


def test_no_usable_paragraphs_falls_back(monkeypatch):
    search, _ = _fake_search({"security issues": [_hit("CWE_TOP25", "CWE-89")]})
    monkeypatch.setattr(vectorstore, "query_frameworks_hybrid", search)
    monkeypatch.setattr(vectorstore, "query_user_documents_hybrid", lambda *a, **k: [_doc("short line")])
    monkeypatch.setattr(config.settings, "document_framework_retrieval", True)

    block = rag.build_context_block("doc-short", "What are the security issues in this file?")

    assert "[CWE_TOP25 CWE-89]" in block
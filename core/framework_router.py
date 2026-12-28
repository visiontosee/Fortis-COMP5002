"""Framework-aware retrieval (Stage 3 enhancement).

Why: in test B1 (docs/evaluation/PC-lab-B1-owasp.md) I asked "What are the
OWASP Top 10 risks...?" and Fortis's search returned CWE-79, CIS-9, SI-10 and
AU-2, with no OWASP entries at all (docs/evidence/retrieval-check-B1.txt).
The search ignored the framework name and matched the other words in the
question, so the model answered from memory (an old or made-up list).

What this does:
1. detect_frameworks() looks for framework names in the question
   ("OWASP", "CIS Controls", "MITRE ATT&CK", ...).
2. named_framework_hits() then gets entries from ONLY those frameworks:
   - small frameworks (up to FULL_LIST_MAX entries, e.g. OWASP Top 10,
     CIS Controls) are returned in full, in ID order, so "list" questions
     get the complete list;
   - bigger frameworks (e.g. NIST 800-53, MITRE ATT&CK) use the normal
     search, filtered to that framework.

It is a separate module so it can be switched off (FRAMEWORK_ROUTING=0 in
core/config.py) for before/after testing, or swapped for a different
approach later.
"""
import re
from typing import Dict, List

from .config import settings
from . import vectorstore

# Frameworks with this many entries or fewer are returned in full.
# 20 covers OWASP Top 10 (10), CIS Controls (18), HIPAA (20), PCI DSS (16),
# SOC 2 (13) and GDPR (11) without filling up the model's context window.
FULL_LIST_MAX = 20

# At most this many named frameworks per question (keeps the context small).
MAX_FRAMEWORKS = 2

# (pattern, framework key from core/frameworks/__init__.py). Order matters:
# "CIS Benchmarks" must be checked before plain "CIS".
_PATTERNS = [
    (r"\bowasp\b", "OWASP_TOP10"),
    (r"\bcwe\b", "CWE_TOP25"),
    (r"\bcis\s+benchmarks?\b", "CIS_BENCHMARKS"),
    (r"\bcis\b(?!\s+benchmarks?)", "CIS_CONTROLS"),
    (r"\bmitre\b|\batt&ck\b", "MITRE_ATTACK"),
    (r"\b800-53\b", "NIST_800-53"),
    (r"\bnist\s+csf\b|\bcsf\b|\bcybersecurity\s+framework\b", "NIST_CSF"),
    (r"\biso\s*(/\s*iec\s*)?27001\b", "ISO_27001"),
    (r"\bpci(\s*-?\s*dss)?\b", "PCI_DSS"),
    (r"\bsoc\s*2\b", "SOC_2"),
    (r"\bgdpr\b", "GDPR"),
    (r"\bhipaa\b", "HIPAA"),
]


def detect_frameworks(query: str) -> List[str]:
    """Framework keys named in the question, in the order they appear."""
    text = (query or "").lower()
    found = []
    for pattern, framework in _PATTERNS:
        match = re.search(pattern, text)
        if match and framework not in [f for f, _ in found]:
            found.append((framework, match.start()))
    found.sort(key=lambda pair: pair[1])
    return [framework for framework, _ in found][:MAX_FRAMEWORKS]


def _natural_key(control_id: str):
    """Sort 'CIS-2' before 'CIS-10' (plain text sorting would not)."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", control_id or "")]


def named_framework_hits(query: str, frameworks: List[str]) -> List[Dict]:
    """Framework entries for the frameworks named in the question."""
    hits = []
    for framework in frameworks:
        entries = vectorstore.get_framework_entries(framework)
        if 0 < len(entries) <= FULL_LIST_MAX:
            entries.sort(key=lambda h: _natural_key(h["metadata"].get("control_id")))
            hits.extend(entries)
        elif settings.rag_level == "basic":
            hits.extend(vectorstore.query_frameworks(query, settings.top_k_framework, framework=framework))
        else:
            hits.extend(vectorstore.query_frameworks_hybrid(
                query, settings.top_k_framework, settings.rerank_candidate_multiplier, framework=framework
            ))
    return hits


def is_full_list(framework: str) -> bool:
    """True for small frameworks that are given to the model in full (e.g. OWASP Top 10)."""
    return 0 < len(vectorstore.get_framework_entries(framework)) <= FULL_LIST_MAX
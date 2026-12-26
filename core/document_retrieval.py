"""Stage 3: choose framework entries from the uploaded document, not only the question.

Why (26 Dec, docs/evaluation/retrieval-check-c1.py): framework entries were found
by searching with the question alone. For "Which MITRE ATT&CK techniques does this
incident show?" that returned 4 ATT&CK *tactics* and no techniques, so the model
never saw T1189, T1203 or any technique and answered from memory (often T1190 or
T1566, both wrong). For the vulnerable-app review it returned T1203, A.8.8, T1053
and TA0002, which is exactly what every A4 answer cited, even for SQL injection.

How: the document excerpts already retrieved for the question are split into
paragraphs, and each paragraph gets its own small framework search. A paragraph
about the drive-by finds T1189, one about the payloads finds T1105, one about the
ransom page finds T1486. ATT&CK tactics (TA0001...) are dropped, because their
text is generic ("The adversary is trying to...") and matches almost anything,
which pushed the specific techniques out.

I compared five ways of doing this before building it (retrieval-check-c1.py):
  question only (old)            C1: 0/6 expected techniques   A4: 0/4 relevant
  question + document text       C1: 0/6                        A4: 3/4
  one search per chunk           C1: 1/6                        A4: 4/5
  per chunk, techniques only     C1: 2/6                        A4: 3/4
  per paragraph, techniques only C1: 5/6                        A4: 6/8   <- this one

Switch: settings.document_framework_retrieval (DOC_FRAMEWORK_RETRIEVAL=0 turns it off).
"""
import re
from typing import Dict, List, Optional

from . import vectorstore
from .config import settings

MIN_PARAGRAPH = 80     # characters; shorter pieces (headings, single lines) match badly
MAX_PARAGRAPHS = 24    # one small search each, so this bounds the extra work
MAX_PIECE = 1000       # characters of a paragraph used as the search text
MAX_ENTRIES = 8        # framework entries given to the model (the question-only search gave 4)

_TACTIC = re.compile(r"^TA\d{4}$")


def _body(chunk_text: str) -> str:
    """Chunk text without Fortis's "[From file]" header line (core/ingestion.py)."""
    return chunk_text.split("\n", 1)[1] if chunk_text.startswith("[From") else chunk_text


def paragraphs(user_hits: List[Dict]) -> List[str]:
    """Paragraphs of the retrieved document excerpts, in order, long enough to search with."""
    pieces = []
    for hit in user_hits:
        for para in re.split(r"\n\s*\n", _body(hit.get("text", ""))):
            para = para.strip()
            if len(para) >= MIN_PARAGRAPH:
                pieces.append(para[:MAX_PIECE])
    return pieces[:MAX_PARAGRAPHS]


def _search(text: str, top_k: int, framework: Optional[str]) -> List[Dict]:
    if settings.rag_level == "basic":
        return vectorstore.query_frameworks(text, top_k, framework=framework)
    return vectorstore.query_frameworks_hybrid(
        text, top_k, settings.rerank_candidate_multiplier, framework=framework)


def framework_hits(user_hits: List[Dict], frameworks: Optional[List[str]] = None) -> List[Dict]:
    """Up to MAX_ENTRIES framework entries, one per paragraph, no ATT&CK tactics, no repeats.
    frameworks: limit the search to these (the big frameworks named in the question),
    or None for all frameworks. Returns [] if the excerpts have no usable paragraphs,
    so the caller can fall back to the question-only search."""
    seen, out = set(), []
    for para in paragraphs(user_hits):
        for framework in (frameworks or [None]):
            # search a bit wider so dropping tactics still leaves a technique, and take
            # the best non-tactic (as tested in retrieval-check-c1.py, strategy E)
            best = next((h for h in _search(para, 4, framework)
                         if not _TACTIC.match(h["metadata"].get("control_id") or "")), None)
            if best is None:
                continue
            key = (best["metadata"].get("framework"), best["metadata"].get("control_id"))
            if key not in seen:
                seen.add(key)
                out.append(best)
            if len(out) >= MAX_ENTRIES:
                return out
    return out
"""Which framework entries does Fortis give the model? Compares search strategies.

Why: after adding T1189 on 26 Dec, the C1 re-run gave exactly the same scores.
The first version of this check showed that, for C1, framework retrieval searches
with the question only and returns 4 ATT&CK *tactics* and no techniques at all,
so the model never sees T1189 (or any technique) and answers from memory.

This version uploads the real test file the way Fortis does (same chunker), then
compares three ways of choosing framework entries:
  A. question only (what Fortis does now)
  B. question + the text of the best-matching document chunks
  C. one small search per matching document chunk, using that chunk's text
  D. like C, but ATT&CK tactics (TA...) are dropped, so only techniques are kept
  E. like D, but searching per paragraph of the matching chunks (smaller pieces)

Run from the repo folder (temporary data folder; my real Fortis data isn't touched):
  .venv\\Scripts\\python.exe docs\\evaluation\\retrieval-check-c1.py          (C1)
  .venv\\Scripts\\python.exe docs\\evaluation\\retrieval-check-c1.py A4       (any test in tests.json)
"""
import json
import os
import sys
import tempfile

os.environ["FORTIS_DATA_DIR"] = tempfile.mkdtemp(prefix="fortis-retrieval-check-")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from core import vectorstore  # noqa: E402
from core.config import settings  # noqa: E402
from core.frameworks import seed_all_frameworks  # noqa: E402
from core.framework_router import detect_frameworks  # noqa: E402
from core.ingestion import chunk_text_enriched  # noqa: E402

# expected entries to look for (C1 answer key, evaluation/dataset/README.md)
EXPECTED = {"C1": {"T1189", "T1203", "T1105", "T1027", "T1071", "T1486"}}

test_id = sys.argv[1] if len(sys.argv) > 1 else "C1"
with open("evaluation/tests.json", encoding="utf-8") as f:
    test = json.load(f)["tests"][test_id]

seed_all_frameworks()  # the same seeding Fortis does at startup

with open(test["file"], encoding="utf-8") as f:
    text = f.read()
chunks = chunk_text_enriched(text, os.path.basename(test["file"]))
vectorstore.add_user_document_chunks("check", os.path.basename(test["file"]), chunks)

question = test["question"]
named = detect_frameworks(question)
framework = named[0] if named else None
k = settings.top_k_framework
user_hits = vectorstore.query_user_documents_hybrid(
    "check", question, settings.top_k_user_doc, settings.rerank_candidate_multiplier)
print(f"Test {test_id}: framework named = {framework}, {len(chunks)} document chunks, "
      f"{len(user_hits)} retrieved\n")


def search(query, top_k):
    return vectorstore.query_frameworks_hybrid(
        query, top_k, settings.rerank_candidate_multiplier, framework=framework)


def show(label, hits):
    ids = [h["metadata"]["control_id"] for h in hits]
    print(f"{label}:")
    for h in hits:
        print(f"  {h['metadata']['control_id']}  {h['metadata'].get('title', '')}")
    if test_id in EXPECTED:
        found = sorted(EXPECTED[test_id] & set(ids))
        print(f"  -> expected techniques included: {len(found)}/{len(EXPECTED[test_id])} {found}")
    print()


show("A. Question only (now)", search(question, k))

doc_text = " ".join(h["text"] for h in user_hits[:3])[:1500]
show("B. Question + best document chunks", search(question + " " + doc_text, k))

seen, per_chunk = set(), []
for h in user_hits:
    for fh in search(h["text"][:1000], 2):
        cid = fh["metadata"]["control_id"]
        if cid not in seen:
            seen.add(cid)
            per_chunk.append(fh)
show("C. One search per document chunk (2 each)", per_chunk[:8])


def search_no_tactics(query, top_k):
    """Search more widely, then drop ATT&CK tactics (TA0001...) and keep top_k."""
    hits = search(query, top_k * 4)
    return [h for h in hits if not h["metadata"]["control_id"].startswith("TA")][:top_k]


def per_piece(pieces, top_k, limit):
    seen, out = set(), []
    for piece in pieces:
        for fh in search_no_tactics(piece[:1000], top_k):
            cid = fh["metadata"]["control_id"]
            if cid not in seen:
                seen.add(cid)
                out.append(fh)
    return out[:limit]


show("D. Per chunk, techniques only (2 each)", per_piece([h["text"] for h in user_hits], 2, 8))

def _body(chunk_text):
    """Chunk text without Fortis's "[From file]" header line."""
    return chunk_text.split("\n", 1)[1] if chunk_text.startswith("[From") else chunk_text


paragraphs = [p.strip() for h in user_hits for p in _body(h["text"]).split("\n\n") if len(p.strip()) > 80]
print(f"({len(paragraphs)} paragraphs)")
show("E. Per paragraph, techniques only (1 each)", per_piece(paragraphs, 1, 8))
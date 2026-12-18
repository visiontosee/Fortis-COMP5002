"""Retrieval check: which framework entries does Fortis give the model?

Runs Fortis's own build_context_block() (core/rag.py), the same function
used for every chat message, and prints the framework part of the context.
"""
import os
import sys

# make "import core" work when run from anywhere
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from core.config import settings
from core.rag import build_context_block

QUESTIONS = [
    "What are the OWASP Top 10 risks I should check first in a new web application?",
    "Please use OWASP Top 10 2025 instead",
]

print("rag_level:", settings.rag_level, "| top_k_framework:", settings.top_k_framework)

for q in QUESTIONS:
    print("\n" + "=" * 70)
    print("QUESTION:", q)
    print("=" * 70)
    # no engagement/documents: B1 has no file attached
    context = build_context_block("retrieval-check", q)
    parts = context.split("=== Relevant framework controls ===")
    print(parts[1].strip() if len(parts) > 1 else "(no framework controls retrieved)")
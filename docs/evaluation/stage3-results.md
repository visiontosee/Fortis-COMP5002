# Stage 3 results

Each enhancement: the problem (from my Stage 2 tests), what I changed, and the
before/after evidence. All lab PC runs use Qwen3.5 4B on the GPU unless stated.

## 1. Framework-aware retrieval + titles in the context (RAG improvement)

**Problem:** B1 ("What are the OWASP Top 10 risks…") retrieved no OWASP entries,
so both models answered from memory (2021 list, a made-up "2023" list, or a
made-up 2025 list).

**Change:** `core/framework_router.py` (new): if a question names a framework,
retrieve only that framework, and return small frameworks in full. Then
`build_context_block()` in `core/rag.py` was changed to include each control's
official title. Can be switched off with `FRAMEWORK_ROUTING=0`. 10 new tests.

| Measure | Before | After routing | After routing + titles |
|---|---|---|---|
| OWASP entries retrieved for B1 (retrieval check) | 0 of 10 | 10 of 10 | 10 of 10, with titles |
| B1 precision (mentioned entries with right ID and title) | 0% | 30% | 100% |
| B1 recall (of the 10) | 0% | 30% | 60% |

Evidence: `retrieval-check-B1.txt`, `retrieval-check-B1-after.txt`,
`retrieval-check-B1-after-titles.txt`, `PC-lab-B1-owasp.md`.

## 2. Answer health check (reliability, used by later enhancements)

**Problem:** answers were cut off at the 2048-token limit with no warning (A4 laptop,
A4 lab, B1 after change 1), and one answer got stuck repeating "0" until the limit
(A3, 2B run 1).

**Change:** the engine now passes on llama.cpp's `finish_reason` ("length" = cut off).
The chat adds a warning when an answer was cut off, and stops an answer early if it
starts repeating a short pattern (`core/answer_health.py`, new; `engine/llama_engine.py`,
`engine/__init__.py`, `core/routers/chat.py` changed). 10 new tests.

**Design decision:** I kept the 2048-token limit rather than raising it. A higher limit
could run out of the model's 8,192-token context when big files are attached, so a
clear warning seemed safer. Limits: only the streaming chat (used by the app) is
covered, and repeated phrases longer than 20 characters aren't detected.

| Test | Before | After |
|---|---|---|
| A4 (4B, lab) | Cut off at "7. Hardcoded Credentials", **no warning** | Cut off, **warning shown** (`PC-lab-A4-4B-after-health-check.png`) |
| B1 (4B, lab) | Cut off at "…while A0", **no warning** | Completed this time, **no false warning** (`PC-lab-B1-4B-after-health-check.png`) |
| Repetition loop | Ran to 2048 tokens of "0" | Unit test: stopped after < 100 tokens, warning shown (`test_answer_health.py`) |

**Note:** I couldn't reproduce the loop on demand with the real model (it happened in
1 of 2 runs), so the loop part is proven by the unit test rather than a live run.

**Seen in the A4 rerun (for the next enhancement):** references from the model's
memory were still wrong, e.g. "T1083 (Exploitation for Client Execution)" (T1083 is
File and Directory Discovery; that title is T1203) and "CIS Controls v8, Control 6.1".
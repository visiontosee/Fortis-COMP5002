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

## 3. Reference checker (Security: ATT&CK/CWE/OWASP validation and enrichment)

**Problem:** every test answer cited framework IDs with wrong titles, wrong editions
or invalid formats, which look official enough to be trusted.

**Change:** `core/reference_checker.py` (new) finds every framework ID in an answer,
checks it against Fortis's own data (`core/frameworks/`), and adds a "Reference check"
section with the official title and a link for each one. Statuses: verified / wrong
title / older edition / invalid format / not in Fortis's data. If a wrong title
belongs to another entry, it says which ("that title belongs to T1203"). Can be
switched off with `REFERENCE_CHECK=0`. 23 new tests, all based on real references
from my earlier answers.

**Checker vs my manual checks (earlier answers, text copied from my screenshots):**
it flagged the same mistakes I had found by hand, e.g. T1053.001 with T1203's title,
CWE-22 with CWE-20's title, AC-3 called "Least Privilege" (that's AC-6), CIS-5 called
"Secure Configuration" (that's CIS-4), OWASP A01:2021 (older edition), and the
made-up "CIS-AC-2" and "CIS-N-1".

**Live test, A4 (4B, lab)** (`PC-lab-A4-4B-after-reference-check.png`): the checker
reported 11 references: 8 verified, 1 to fix (CIS-12 called "Secure Configuration of
Applications"; it's Network Infrastructure Management), 2 not in Fortis's data. The
cut-off warning also appeared in the same answer.

**Checking the checker:** I checked 3 of its verdicts myself, and all 3 were right:
- **T1203** marked verified: Fortis's data and the official MITRE page
  (opened from the answer's source link) both say "Exploitation for Client Execution".
- **CWE-78** marked verified: Fortis's data and the official CWE page (opened from the
  source link) both say "Improper Neutralization of Special Elements used in an OS
  Command".
- **CIS-12** flagged: the answer called it "Secure Configuration of Applications", but
  Fortis's data says "Network Infrastructure Management", so the flag was correct.

But when I read the whole answer, I found the checker had **missed** a wrong reference:
"(A03:2025 Injection)" twice and "(A03:2025 Misconfiguration)" once. A03:2025 is
Software Supply Chain Failures. It missed them because the title was written inside
the same brackets as the ID, which the checker didn't look for. I fixed this and added
3 tests built from this answer. With the fix, the same answer gives 7 verified, 2 to
fix (A03:2025, CIS-12) and 2 not in Fortis's data, so citation accuracy is
**7 of 9 (78%)**, not 8 of 9. Each distinct ID is counted once, even if it's used
several times.

**Note:** the checker doesn't change the answer, it only flags problems. This answer's
references were better than the earlier A4 run, probably because of the titles change
in enhancement 1 plus normal variation between runs, not because of the checker.

**Design decisions and limits:**
- "Not in Fortis's data" is not treated as "made up". Fortis only holds part of some
  frameworks (e.g. 39 ATT&CK entries), so these are marked "can't be checked here",
  with a link to the official page where possible.
- Titles are compared loosely (word by word), so short or paraphrased titles still
  pass, and headings with several IDs ("A03/A02") are skipped to avoid false alarms.
- A test showed a one-word title could match another entry by chance, so "belongs to"
  needs at least two matching words, unless the one word is a whole title
  (e.g. "Injection" = A05:2025).
- It checks that an ID exists and has the right title, **not whether it's relevant**
  (e.g. RA-3 for passwords passes). That would need the AI itself (next enhancement).
- Source links go to the exact entry only for MITRE ATT&CK and CWE (built from the ID).
  For other frameworks (e.g. CIS, OWASP, ISO) Fortis's data only has one general link
  per framework, so the link opens the framework's main page.
- Some IDs have no link when Fortis's data has no entry for them (e.g. PCI DSS Req8.2).
- Everything is checked locally; nothing is sent anywhere.

## 4. Security fixes found while testing the reference checker

**Problem 1, links did nothing:** clicking a "source" link did nothing.
`desktop/app.py` sent link clicks to `/open-external`, but the server route is
`/api/open-external`. The Git history shows both were added in the same commit
(`c3131f0`, 21 Sep), and the report-download links added four days later (`c1b0c2d`)
use the correct path, so this looks like an oversight rather than a design choice.

**Problem 2, any website could read Fortis's data:** Fortis runs a local server on
`127.0.0.1:8757` (other computers can't reach it). But `core/main.py` allowed CORS from
any origin (`allow_origins=["*"]`), so while Fortis was running, any website open in
the user's browser could in principle read and change its data (engagements, chat
history, uploads). Fortis's own UI is served from the same server, so it doesn't need
CORS at all. I confirmed it with:
`curl -H "Origin: https://example.com" http://127.0.0.1:8757/engagements`, which
returned `access-control-allow-origin: *` (`39-cors-wildcard-before.png`).
How likely an attack is depends on the browser (some newer browsers add their own
protection for local addresses), but the impact is high for a tool that holds
confidential client data.

**Problem 3, text couldn't be selected:** pywebview disables text selection unless
`text_select=True` is passed to `create_window()`, so users couldn't copy findings.

**Changes:**
- Removed the wildcard CORS (`core/main.py`).
- Fixed the link path (`desktop/app.py`). Because links in answers can come from the AI
  or from an uploaded document, I didn't just fix the path: `/api/open-external` now
  only opens https links to the official framework sites listed in Fortis's own data,
  plus its own report downloads (`server/app.py`). Before, it opened any http(s) URL.
  Exact host names are used, so look-alike domains are refused.
- Enabled text selection (`desktop/app.py`), with a fallback for older pywebview.
  This one is a usability choice, not a security fix.
- 14 new tests (`test_security_fixes.py`): untrusted sites, look-alike domains
  (`attack.mitre.org.evil.com`), the `user@host` trick, plain http, unusual ports and
  local non-report pages are all refused; trusted framework links and report downloads
  are allowed; other websites get no CORS permission; Fortis's own UI still works.

| Check | Before | After |
|---|---|---|
| `curl` with `Origin: https://example.com` (also tried google.com and evil.example) | `access-control-allow-origin: *` | No CORS header (`40-cors-wildcard-after.png`) |
| Clicking a source link in a Reference check | Nothing happened | Opened the official MITRE / CWE page in the browser |
| `/api/open-external` with an untrusted site | Opened it | Refused (403), proven by tests |
| Selecting text in an answer | Not possible | Possible |

## 5. Self-check workflow (Innovation: autonomous check -> fix -> re-check loop)

**Problem:** the answer health check and the reference checker only *flag* problems.
A4 was cut off on every run, so findings near the end (hard-coded credentials, debug
mode) were never reached, and answers kept using real IDs with the wrong topic, e.g.
"(A03:2025 Injection)" for SQL injection.

**Change:** `core/self_check.py` (new), wired into the streaming chat. After an answer,
without the user asking:
1. **Auto-continue:** if the answer was cut off, Fortis asks the model to continue from
   where it stopped (once). The continuation keeps the question and its context but drops
   older chat history, so it still fits in the 8,192-token context. If it is still cut off,
   the normal warning is shown.
2. **Reference repair:** for each reference the checker flagged, Fortis takes the sentence
   it was used in, finds candidate entries from its own data that match that sentence, and
   asks the model to pick one (or NONE). A pick is only shown if it was one of the offered
   candidates, so the model can't invent a new ID. Shown as "Suggested corrections".

Can be switched off with `SELF_CHECK=0`. 8 new tests (continuation, the one-continuation
limit, dropping old history, a made-up pick being rejected, no repair call when references
are fine).

**Live test, A4 (4B, lab)** (`PC-lab-A4-after-self-check.txt`, `PC-lab-A4-after-self-check.png`):
about 1 s to first word, 13 s in total (including the continuation and the repair call).

- **Auto-continue worked:** the first answer was cut off mid-sentence in item 3 and was
  continued automatically (the join is visible: "...In the 2021 OWASP Top * Framework
  Reference:"). The continuation was also cut off (at item 9), so the warning was shown,
  as designed.
- **Coverage went up because more of the answer was reached:**

| A4 (4B, lab) | Coverage (14 items) | Newly found |
|---|---|---|
| Before (cut off at item 7) | 7.5 / 14 = 54% | - |
| After self-check | 9.5 / 14 = 68% | Hard-coded credentials, debug mode, session token (partly: cut off at its heading) |

  Still missed: MD5, rate limiting, admin authorisation and returned password hashes
  (the same access-control blind spot as every earlier run).

- **Reference check:** 11 verified, 5 to fix, 3 not in Fortis's data.
- **Suggested corrections** (3):

| Suggestion | My verdict |
|---|---|
| CWE-40 -> CWE-22 (path traversal) | Correct |
| A03:2025 -> A05:2025 Injection (SQL / command injection) | Correct |
| A07:2025 -> A06:2025 Insecure Design (hard-coded credentials) | Questionable: A07 (Authentication Failures) actually fits hard-coded credentials better; only the answer's *title* ("Insecure Design") was wrong. The repair followed the wrong title instead of the topic |

**Still not caught (known limits):**
- A04:2025 Cryptographic Failures used for pickle: correct ID and title, wrong topic
  (relevance isn't checked unless the reference is flagged first).
- NIST SI-7 called "(System and Information Integrity)" and linked to key management:
  that is the family name, not SI-7's title, and key management is SC-12. The loose title
  matching let it pass.
- Fix quality isn't checked: the path-traversal fix never resolves the path, so `../`
  still gets past its `startswith` check, and the SSRF fix now blocks all host names.

**Design decisions and limits:**
- The model chooses, it doesn't invent: this keeps the AI's judgement about which entry
  fits the sentence, while stopping new made-up IDs (tested with a fake "A99:2025" pick).
- Because the "title belongs to" entry is offered as an option, the repair can follow a
  wrong title instead of the topic (the A07 -> A06 case). That's why corrections are shown
  as suggestions next to the answer, not applied automatically.
- One continuation only: each one adds up to 2,048 tokens of context. Joining is not
  always clean (here it restarted the "Framework Reference" heading mid-item).
- Extra cost: a second answer pass plus a short repair call. On the GPU the whole answer
  still took 13 s; on a laptop CPU it would be much slower, hence the `SELF_CHECK` switch.
- Only references the checker flags are repaired.

## Test count so far

239 original tests (after my setup fixes) + 10 framework routing + 10 answer health +
23 reference checker + 14 security + 8 self-check = **304 passed**.
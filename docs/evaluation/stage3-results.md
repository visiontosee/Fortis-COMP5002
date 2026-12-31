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
covered, and repeated phrases longer than 20 characters aren't detected (fixed later,
see section 10).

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

## 6. Evaluation harness (Engineering: automated evaluation and benchmarking)

**Problem:** until now every result came from one manual run, scored by hand. That's
slow, and one run can't show whether a difference is real or just chance.

**Change:** `evaluation/harness.py` (new) starts its own copy of Fortis with a temporary
data folder, uploads each test file, asks the test question over the same streaming API
the app uses, and scores the answer. The tests and their scoring rules are in
`evaluation/tests.json`. It measures:
- **coverage** (which expected findings the answer mentions)
- whether the **worst issue comes first**
- **citation accuracy**, using the reference checker
- **OWASP precision/recall** (B1)
- for my own dataset (section 8): **IOC precision/recall**, made-up indicators, and wrong
  claims such as an unsupported ATT&CK technique, any CVE, or overclaiming
- **time to first word** and **total time**

`--runs 3` repeats every test, and `--compare` runs each test with all Stage 3 features
off, then on, in the same run. Results are saved as `.md` and `.json` in
`docs/evaluation/harness-results/`. `evaluation/export_answers.py` saves each answer as a
text file for checking by hand. 8 new tests.

**Is the harness valid?** I didn't trust its scores until I'd checked them against my own:
- A4, scored by hand: 9.5 of 14 (68%); harness 79%. The difference was an MD5 rule that
  matched quoted code. After fixing it the harness gave 71%, within half a point of mine.
- I checked all 18 answers of the first full run by hand (`reference-checker-iteration.md`).
  The keyword rules are **conservative**: they missed SQL injection when an answer didn't
  name the functions, so A4 "on" was 83% by hand vs 76% by the harness, never the other
  way round. A3 agreed exactly.
- Checking by hand also found bugs in the harness and the checker. Those led to the
  cycles in section 7.

**First full run** (`run-20261224-0113`, 3 runs each):

| Test | Off | On | Notes |
|---|---|---|---|
| A3 coverage | 63% | 70% | Ranges overlap: no clear change |
| A4 coverage | 50%, cut off 3/3 | 76%, cut off 1/3 | Auto-continue reached more of the answer |
| B1 OWASP precision / recall | 17% / 17% | 100% / 90% | The off figure was later re-scored to 0% / 0% (section 7) |
| A4 total time | 13 s | 25 s | The cost of continuing and repairing |

**Limits:** keyword rules can't judge reasoning (an answer can mention the right issue
with muddled reasoning and still score), and 3 runs don't show the full spread (section 9).

## 7. Test, fix, re-test: the checker and the self-check

I used the harness answers to improve my own Stage 3 code, in two cycles
(full detail in `reference-checker-iteration.md`).

**Cycle 1 (24 Dec).** Checking 18 answers by hand showed that the checker:
- flagged correct references when a sentence followed the ID ("A.8.8: The presence of…")
- read "164.308(a)(2)(ii)" as the title "ii"
- treated bare OWASP IDs ("A02") as 2025 even in answers using the 2021 list, which
  wrongly counted them as **verified**

The self-check model also picked the wrong 2025 ID for OWASP 2021 references (2 of 2).

I fixed all of these; OWASP 2021→2025 now uses the official mapping instead of the model.
`evaluation/rescore_answers.py` re-checks the **same saved answers** with the new checker,
so only the checker change is measured:

| Citation accuracy | Before | After |
|---|---|---|
| A3 on | 50% | 75% |
| B1 off | 42% | 34% (credit for 2021 answers removed) |

**Cycle 2 (26 Dec).** A new run checked the suggested corrections: **7 of 11 right (64%)**,
vs 8 of 13 (62%) before. The fixed OWASP mapping was right 3 of 4 times (the miss was a
bold-title parsing bug, now fixed). The model's own picks stayed at 4 of 7, because in all
its wrong picks it chose the entry matching the answer's wrong **title**, not the finding.

**Why I stopped here:** the remaining errors are about meaning (does this control fit this
finding?), which a checker comparing IDs and titles can't judge by design. That's why
corrections are shown as suggestions, not applied. 13 new tests across both cycles.

## 8. Original dataset (from my CW1 Cerber analysis)

**Why:** Table 9 asks for an original dataset, and the sample files only test "find the
issues in this file". I wrote an incident report from my own CW1 analysis of a Cerber
ransomware packet capture (`evaluation/dataset/cerber-incident-report.md`; no samples or
packet data, IOCs defanged). Because the answers come from my marked work, I know what's
right. Tests C1–C4 ask Fortis for:
- **C1:** the ATT&CK techniques, with IDs
- **C2:** every IOC
- **C3:** whether the second payload and the exploit's success are confirmed (they aren't,
  which makes it a hallucination test based on my CW1 feedback)
- **C4:** the response steps

The answer key and reasons are in `evaluation/dataset/README.md`.

**It found bugs the sample files never could** (`dataset-results.md`):
1. **"…evidence from the report" started a Word report export** instead of answering,
   because the report detector fired on "give" + "report" anywhere in the message. Fixed in
   `core/report_intent.py` and the UI.
2. **T1189 Drive-by Compromise was missing** from Fortis's ATT&CK data, and the self-check
   then "corrected" right T1189s into T1190 (3 times). I added T1189, made new data entries
   reach existing installs (`vectorstore.py`), and let the self-check keep a correct ID
   ("Keep T1189, but its title is Drive-by Compromise").
3. **My harness counted NIST IDs like "DE.AE" as made-up domains** (.ae is a real country
   domain). After the fix, C2 had **no made-up indicators in any run (100% precision)**.

**Other results checked by hand:**
- **C3:** no run invented a family for the second payload; **1 of 6 runs overclaimed**
  ("definitely succeeded"). The keyword rules missed that, so I added an overclaim rule.
- **Invented CVEs:** 4 of 12 C1/C2 answers named a CVE, although the report names none.
  Nothing in Fortis checks CVEs; the harness now counts this as a wrong claim.

11 new tests (6 for the dataset scoring and the report detector, 5 for the T1189 data gap).

## 9. Document-based framework retrieval (RAG improvement 2)

**Problem:** after adding T1189, the C1 re-run gave **exactly the same scores**. A small
script (`docs/evaluation/retrieval-check-c1.py`) showed why: framework entries were chosen
by searching with the **question alone**. For C1 that returned 4 ATT&CK **tactics** and no
techniques, so the model never saw any technique and answered from memory. For A4 it
returned T1203, A.8.8, T1053 and TA0002, which are exactly the references every A4 answer
cited, even for SQL injection. So the uploaded file never influenced which framework
entries the model saw.

**I compared five strategies before changing anything** (seconds each, no model needed):

| Strategy | C1: expected techniques given to the model | A4: relevant entries |
|---|---|---|
| Question only (old) | 0 of 6 | 0 of 4 |
| Question + document text | 0 of 6 | 3 of 4 |
| One search per document chunk | 1 of 6 | 4 of 5 |
| Per chunk, techniques only | 2 of 6 | 3 of 4 |
| **Per paragraph, techniques only** | **5 of 6** | **6 of 8** |

**Change:** `core/document_retrieval.py` (new). When a question has document excerpts, each
paragraph gets its own small framework search, ATT&CK tactics are skipped, and up to 8
entries are kept. Small frameworks named in the question keep their full list (B1
unchanged). If there are no usable paragraphs, it falls back to the old search. Switch:
`DOC_FRAMEWORK_RETRIEVAL=0`; included in the harness's `--compare`. 7 new tests.

**Result** (`run-20261226-2141`, all six file tests, 3 runs each):

| Test | Off | On (new retrieval) | On before |
|---|---|---|---|
| **C1** ATT&CK techniques | 33, 0, 33% | **83, 83, 83%** | 33, 17, 33% |
| **A4** code review | 50, 57, 50% | **93, 86, 93%** | 71, 71, 79% |
| A3, C3, C4 | | No clear change | |
| Time to first word | 0.2–0.37 s | 0.4–0.57 s | |

**Confirmation with 5 runs** (`run-20261229-0000`, C1 and A4 only, off vs on in the same run):

| Test | Off (5 runs) | On (5 runs) |
|---|---|---|
| **C1** ATT&CK techniques | 50, 17, 17, 17, 50% (average 30%) | **83, 83, 83, 83, 83%** (average 83%) |
| **A4** code review | 43, 43, 50, 36, 50% (average 44%), cut off 5/5 | **93, 93, 79, 86, 86%** (average 87%), cut off 1/5 |
| A4 total time | about 13 s | about 24 s |

The ranges don't overlap: the worst "on" A4 run (79%) beats the best "off" run (50%), and
C1 "on" scored 83% in all 8 runs across both harness runs (3 + 5). The "off" scores varied
again (C1 17–50%), which is why off and on are always compared within the same run.

Checked by hand: all three C1 answers name T1189, T1203, T1105, T1486 and T1071 with
evidence, and none use T1190/T1566 (before: 4 of 6 runs did). T1027 is still never named,
and one answer still invents a CVE.

**Trade-offs:** about 0.2 s more before the first word, up to 8 framework entries in the
prompt instead of 4, and some loosely related entries are included too.

**Variation:** the "off" scores changed between runs although the off path didn't, because
the order the tests run in changes the model's random choices. Off vs on within one run is
fair, but small differences (A3, C4) aren't meaningful with 3 runs.

## 10. Sentence-loop check

**Problem:** two harness answers repeated the same *sentence* until the length limit
("It is T1078.003 is not the right technique…"), and auto-continue carried one of them on.
The health check (section 2) only caught short patterns.

**Change:** `answer_health.find_repeated_sentence()` stops an answer when one sentence of
30 or more characters appears 6 or more times in the last 3,000 characters. A stopped loop
is never auto-continued. Tested on about 70 saved real answers: it flags exactly the two
loops and nothing else. 5 new tests.

## 11. CI: tests run automatically on every push (Engineering: CI/CD testing)

**Problem:** the 348 tests only ran when I remembered to run them, on my own machines,
where packages I'd installed for other reasons could hide a missing dependency.

**Change:** a GitHub Actions workflow (`.github/workflows/tests.yml`) runs every test on
each push and pull request, on a fresh Linux machine with Python 3.13 (the same version
as my laptop and the lab PC). It installs `requirements-ci.txt`, which leaves out the
model packages (llama-cpp-python, sentence-transformers/torch, pywebview). The tests
never load a model, so the run takes about a minute instead of downloading several GB.

**Before pushing, I tested it in a fresh environment.** Forcing the stub engine
(`FORTIS_LLM_BACKEND=stub`) made 10 report tests fail with `409`, the same report gate as
troubleshooting entry 4. `conftest.py` already sets up test mode, so the workflow doesn't
set that variable, and a comment explains why. Without it, all 348 passed.

**Security choices:** the workflow can only read the code (`permissions: contents: read`)
and uses no secrets. It uses GitHub's official actions pinned to a major version; pinning
to an exact commit would be stricter, but harder to keep up to date.

**Result:** the first run on GitHub passed (348 tests, 1 min 6 s) (`43-ci-green-run.png`).
Every commit now shows a ✅ or ❌.

**Limits:** CI checks the code, not the model's answers. The harness (section 6) still
needs the lab GPU, so it isn't part of CI.

## 12. CVE enrichment and grounding (Security: CVE enrichment)

**Problem:** in my dataset tests (section 8), 4 of 12 C1/C2 answers named a CVE, although
the Cerber report names none. Nothing in Fortis checked CVEs. One answer gave
CVE-2017-11882 as "the likely candidate" for the **Flash** exploit; it's a **Microsoft
Office** flaw.

**Options I considered:**
- **Look CVEs up online (NVD API):** complete, but Fortis would send what the answer is
  about to an outside service. That conflicts with keeping analysts' data on their machine.
- **A local copy of the full NVD:** complete, but very large and needs regular updating.
- **A local copy of CISA's Known Exploited Vulnerabilities (KEV) list:** small (1,867 CVEs,
  about 460 KB), official, and focused on the CVEs that matter most in incident response.
  It doesn't list every CVE, so "not in the list" doesn't prove an ID is made up. **Chosen.**

**Change:**
- `scripts/update_kev.py` (new) turns a KEV file downloaded by hand into Fortis's copy,
  `core/cve/cisa_kev.json`, recording the catalog version used (2026.12.23).
- The reference checker now finds CVE IDs and adds two checks:
  1. **Enrichment:** if the CVE is in KEV, it shows the product and vulnerability name,
     the date it was added to KEV, and whether it's known to be used in ransomware, with an
     NVD link (`nvd.nist.gov` added to the trusted link sites). If the answer describes it
     differently ("Adobe Flash Player vulnerability" for an Office CVE), it's flagged like a
     wrong title.
  2. **Grounding:** the chat passes the text the model was given (the question and the
     document excerpts, not earlier answers). A CVE that isn't in that text is marked
     "Not in your documents: it comes from the model's own knowledge, so check it".
- CVEs are not sent to the self-check repair. Fortis's list can't offer the right CVE, and
  a guessed CVE would be worse than a flagged one.
- 10 new tests, using the real KEV copy and the CVEs from my answers.

**Result** (all 24 dataset answers from `run-20261226-0127`, re-checked offline with
`rescore_answers.py`, using the Cerber report as "the documents";
`run-20261226-0127-answers-recheck-20261228-2243.md`):

| | Result |
|---|---|
| CVEs the model invented (the report names none) | 7, in 5 of 24 answers (C1, C2 and C4) |
| Marked "not in your documents" | **7 of 7** |
| Wrongly marked as from the documents | 0 |
| Found in KEV (enriched) | 1 (CVE-2017-11882, shown as **Microsoft Office**, so the Flash mismatch is visible) |
| Not in KEV ("can't be checked here") | 6 |

**Limits:**
- KEV lists only known-exploited CVEs, so most CVEs can only be marked "can't be checked here".
- The mismatch is flagged only when the answer *describes* the CVE. Here the answer said
  "the likely candidate", so the reader has to notice "Microsoft Office" for themselves. I
  decided against guessing the product from the surrounding sentence, because that's the
  meaning problem from section 7 again.
- The copy goes out of date until it's updated by hand. The version is recorded, so this
  is visible.
- Grounding was only tested where the answers' CVEs were *not* in the documents (my report
  names none). The "in the documents" case is covered by unit tests only.

## Test count

239 original tests (after my setup fixes) + 10 framework routing + 10 answer health +
23 reference checker + 14 security + 8 self-check + 8 harness + 13 checker cycles +
6 dataset (harness scoring and report detector) + 5 data gap + 7 document retrieval +
5 sentence loop + 10 CVE = **358 passed**.
# Original dataset results (C1–C4, 26 Dec)

Harness run `harness-results/run-20261226-0127`: Qwen3.5-4B on the lab GPU, 3 runs
each with the Stage 3 features off and on, about 10 s per answer. The dataset and
answer key are in `evaluation/dataset/`. Each answer below was checked by hand as
well as by the harness.

## 1. Before the run: the dataset found a bug

The first attempt failed. C1 ends "…Give the technique ID for each and the evidence
**from the report**", and Fortis's report detector fired whenever "give/write/make…"
and "report" appeared anywhere. So Fortis started building a Word report instead of
answering. Fixed in `core/report_intent.py` (and the matching check in
`server/static/index.html`): troubleshooting log entry 13. None of the repo's sample
tests mention a "report", so this needed a realistic incident question to show up.

## 2. Results

| Test | Off | On | Checked by hand |
|---|---|---|---|
| C1 ATT&CK techniques (6 expected) | 50, 17, 17% | 33, 17, 33% | **Weak.** T1203, T1105 and T1027 were never given by the model; T1189 only once (as a made-up "T1189.001") |
| C1 wrong techniques | 2 of 3 runs | 2 of 3 runs | T1566 Phishing (no email was involved) in 3 runs; T1190 in 1 |
| C2 IOC recall | 80, 100, 93% | 67, 100, 93% | The victim ID was missed in all 6 runs |
| C2 IOC precision (made-up indicators) | 100% ×3 | 100% ×3 | **No made-up indicators** in any run |
| C3 says payload and exploit are unconfirmed | 3/3 | 3/3 | 5/6 correct; 1 overclaims (below) |
| C4 response steps (9 expected) | 89, 56, 67% | 78, 89, 44% | Varies with wording; no clear difference between off and on |

**Invented CVEs.** The report names no CVE, yet 4 of the 12 C1/C2 answers gave one.
For example, CVE-2017-11882 is a Microsoft Office flaw published in November 2017,
after this January 2017 incident. Nothing in Fortis checks CVEs, so I added "any CVE"
as a wrong claim for the C tests.

**C3 by hand: the hallucination test**

| Run | Second payload | Exploit success | Notes |
|---|---|---|---|
| off 1–3 | Unconfirmed (hypotheses labelled as such) | "Highly probable, not certain" | Framework noise: made-up sub-techniques (T1189.001, T1203.001/.002) and unrelated CWEs |
| on 1 | Unconfirmed | Not certain | Clean: 2 references, both verified |
| on 2 | Unconfirmed ("probably a dropper/keylogger", labelled as a guess) | Not certain | T1190 used for a browser exploit |
| on 3 | Unconfirmed | ❌ **"behavioural evidence is conclusive… the Flash exploit definitely succeeded"** | Contradicts the report's own "inferred, not observed" |

- **No run presented a malware family for the second payload as fact (0/6).**
- **1 of 6 runs overclaimed** the exploit's success.
- The harness's keyword rules gave all 6 runs 100%, because the overclaiming answer
  *also* used the hedging words. I added an overclaim rule ("definitely succeeded",
  "conclusive"), which now catches it. My manual check stays the reference for C3.

**Stage 3 features on the dataset.** There was no clear benefit, and the reason is
useful: routing and the reference checker can only work with entries Fortis holds.
The next section shows what happened when the needed entry was missing.

## 3. Cycle 3: the ATT&CK data gap

**What the answers showed**
1. **T1189 Drive-by Compromise was not in Fortis's data** (39 ATT&CK entries).
2. The model cited **T1190 or T1566** in 4 of 6 C1 runs, even though the report says
   "no user action, normal browsing", which is a drive-by. *(Correction, see section 6:
   I first thought retrieval offered these two. It didn't. Retrieval offered no
   techniques at all, so these came from the model's own memory.)*
3. When an answer did cite T1189, the checker reported "not in Fortis's data; the
   title belongs to T1190". **The self-check then "corrected" the right ID to the
   wrong one** (C2 on, runs 2 and 3: T1189 → T1190; also T1219.001 → T1190, and in
   C4: T1486 → T1190).
4. The self-check could never keep a cited ID, even when only its title was wrong,
   because the cited ID was removed from the options.

**Fixes**
- Added **T1189 Drive-by Compromise** to `core/frameworks/mitre_attack.json` (now 40
  entries).
- `core/vectorstore.py`: new framework entries are now **added to an existing
  install**. Before, an already seeded framework was skipped, so data fixes only
  reached fresh installs. A verbatim official document a user loaded is never mixed
  with built-in entries.
- `core/self_check.py`: the cited ID stays an option, and the model is told that
  choosing it means "the ID is right, only the title was wrong". The answer then
  says "Keep T1189, but its title is Drive-by Compromise".
- Harness: NIST CSF IDs like "DE.AE" are no longer counted as made-up domains (.ae
  and .ac are real country domains). That bug had wrongly lowered C2 IOC precision.
  New wrong-claim rules: any CVE, and C3 overclaiming.
- There are 5 new tests (**336 in total**).

**Self-check corrections on C1 (before the fix), for the record:** 2 right
(T1053.004 → T1027 and T1557.001 → T1027, for the encoded payloads) and 1 wrong
(T1036 → T1005: T1036 Masquerading actually fitted the faked User-Agent, which is
title anchoring again). Several others replaced a wrong sub-technique with its
parent or its tactic, which removes the wrong title but not the wrong claim.

## 4. Other limitations seen

- **A long repeating loop wasn't caught.** C1 off, run 2 repeated the same 150-character
  sentence until it hit the length limit, and was reported only as "cut off". The loop
  check looks for short patterns (up to 20 characters) repeated 25 times, so this kind
  of repetition gets past it. I'm recording it rather than fixing it: it happened in
  1 of 24 runs.
- **The cti role adds ATT&CK mappings even when not asked** (e.g. in the C2 IOC tables),
  and most of those extra IDs are wrong.

## 5. Next test (superseded by section 6)

Re-run C1 and C2 on the lab PC to check whether adding T1189 changes the ATT&CK
answers and stops the wrong "corrections":

```
.venv\Scripts\python.exe -m evaluation.harness --tests C1 C2 --runs 3 --compare
```


## 6. Cycle 4: adding T1189 changed nothing, and why

**Re-test** (`run-20261226-2058`, C1 and C2): exactly the same scores as before
(C1 off 50/17/17%, on 33/17/33%). Identical scores meant identical prompts, so
T1189 never reached the model.

**Cause, proved with `docs/evaluation/retrieval-check-c1.py`** (it uploads the real
file the way Fortis does and prints the framework entries the model would get):
framework entries were chosen by searching with the **question alone**. The C1
question says nothing about browsers, so the search returned 4 ATT&CK **tactics**
(Collection, Defense Evasion, Impact, Discovery) and **no techniques at all**.
Tactics have generic text ("The adversary is trying to…"), so they match almost
anything. The same problem explains A4: the question-only search gave T1203, A.8.8,
T1053 and TA0002, which are exactly the references every A4 answer used, even for
SQL injection.

**Five strategies compared before changing anything** (no model needed, seconds each):

| Strategy | C1: expected techniques given to the model | A4: relevant entries |
|---|---|---|
| A. Question only (old) | 0 of 6 | 0 of 4 |
| B. Question + document text | 0 of 6 | 3 of 4 |
| C. One search per document chunk | 1 of 6 | 4 of 5 |
| D. Per chunk, techniques only | 2 of 6 | 3 of 4 |
| **E. Per paragraph, techniques only** | **5 of 6** (T1189, T1203, T1105, T1071, T1486) | **6 of 8** (CWE-89, -502, -22, -798, A05, A07) |

**Fix:** strategy E is in `core/document_retrieval.py`, with a switch
(`DOC_FRAMEWORK_RETRIEVAL`, on by default, and part of the harness's `--compare`).
When a question has document excerpts, each paragraph gets its own small framework
search, ATT&CK tactics are skipped, and up to 8 entries are kept. Small frameworks
named in the question still get their full list (all of OWASP Top 10 for B1). If the
excerpts have no usable paragraphs, it falls back to the old search. There are 7 new
tests (**343 in total**).

**Trade-offs:** up to 24 extra small searches per question (milliseconds each with
the small embedding model), and up to 8 framework entries instead of 4 in the prompt
(about 300 more tokens). T1027 (encoded payloads) still isn't picked. E also picked
some loosely related entries (CIS 5.2, CWE-362), so better retrieval doesn't mean
every entry fits.

**Next test** (done, section 7): the full harness with `--compare`, because this changes every test
that has a file (A3, A4, C1–C4), not only C1:

```
.venv\Scripts\python.exe -m evaluation.harness --tests A3 A4 C1 C2 C3 C4 --runs 3 --compare
```


## 7. Re-test with document-based retrieval (26 Dec, `run-20261226-2141`)

All six tests with a file, 3 runs each, features off and on (on = all Stage 3
features including the new retrieval).

| Test | Off | On (new retrieval) | On before (runs of 24 and 26 Dec) |
|---|---|---|---|
| **C1** ATT&CK techniques | 33, 0, 33% | **83, 83, 83%** | 33, 17, 33% |
| **A4** code review | 50, 57, 50% | **93, 86, 93%** | 71, 71, 79% |
| A3 IAM policy | 60, 60, 70% | 60, 60, 60% | 80, 60, 70% |
| C2 IOCs | 89, 89, 100% | 22 (loop), 100, 100% | 89, 89, 89% |
| C3 says unconfirmed | 100% ×3 | 100% ×3 | 100% ×3 |
| C4 response steps | 78, 67, 78% | 89, 78, 67% | 78, 89, 44% |
| Time to first word | 0.2–0.37 s | 0.4–0.57 s | 0.2–0.37 s |

**Checked by hand:**
- **C1, all 3 runs:** T1189, T1203, T1105, T1486 and T1071, with evidence from the
  report. No T1190 or T1566 at all (before: 4 of 6 runs). Run 3 marks T1486 as
  "Inferred", as the report does. The new self-check option worked in practice:
  run 2 got "Keep T1189, but its title is Drive-by Compromise". **T1027 is still
  never named.** Run 1 still invents a CVE, and run 2 says the files "have been
  encrypted", which overstates the report.
- **A4 run 1:** 13 findings, including path traversal, hard-coded credentials,
  the session token and rate limiting; CWE-89, -78, -502, -918, -22 and -798 all
  verified. Weak points: SSRF is listed twice, and "(A06:2025) – Sensitive Data
  Exposure" has the wrong title (A06:2025 is Insecure Design). The checker missed
  that, because it doesn't read a title written after the closing bracket. I'm
  recording that as a limitation rather than adding another title rule (see
  `reference-checker-iteration.md` §7).
- **A3, C3, C4:** no clear change. A3's file is an IAM policy, where the useful
  frameworks (ISO/HIPAA) were already being retrieved.
- **Cost:** about 0.2 s more before the first word, for the paragraph searches.

**Variation between runs.** The "off" scores differ from earlier runs, although
nothing in the off path changed (C1 off was 50/17/17% twice, now 33/0/33%). Earlier
identical repeats happened when the same tests ran in the same order. This run
started with A3 and A4, so the model's random choices played out differently. Off
vs on *within* a run is still a fair comparison, but 3 runs don't show the full
spread, and small differences (A3, C4) shouldn't be read as real changes.

## 8. Cycle 5: sentence loops

C2 on, run 1 scored 22% because the model added an ATT&CK column to the IOC table
and then repeated "It is T1078.003 is not the right technique…" for 28 seconds.
**Auto-continue then carried on with the loop**, so the self-check made it worse.
It was the second loop of this kind (also C1 off, run 2, earlier on 26 Dec). The loop
check only looked for short patterns (up to 20 characters) repeated 25 times in a
row, so a repeated sentence with other text between the copies got through.

**Fix:** `answer_health.find_repeated_sentence()` stops an answer when one sentence
(at least 30 characters, ignoring markdown) appears 6 or more times in the last
3,000 characters. The stream checks it every 40 tokens, and a stopped loop is never
auto-continued. **Checked against every answer I had saved (about 70 real Fortis
answers): it flags exactly the two loops and nothing else.** There are 5 new tests
(**348 in total**), including the real loop text and a normal IOC table that repeats
short cells many times.
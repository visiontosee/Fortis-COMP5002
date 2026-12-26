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
`server/static/index.html`): troubleshooting log entry 12. None of the repo's sample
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
2. So for "initial access", retrieval could only offer the entries it had: **T1190
   and T1566**. The model cited them in 4 of 6 C1 runs, even though the report says
   "no user action, normal browsing", which is a drive-by.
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

## 5. Next test

Re-run C1 and C2 on the lab PC to check whether adding T1189 changes the ATT&CK
answers and stops the wrong "corrections":

```
.venv\Scripts\python.exe -m evaluation.harness --tests C1 C2 --runs 3 --compare
```
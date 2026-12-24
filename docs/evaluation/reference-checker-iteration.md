# Reference checker: second iteration (24 Dec)

This is one test → find errors → fix → test again cycle. The first harness run
(`harness-results/run-20261224-0113`) was followed by a manual check of all 18 answers.
That check found errors in my own reference checker and self-check, and this page
records the fixes and the re-test.

## 1. What the manual check found

| # | Problem | Example (harness answer) | Effect |
|---|---|---|---|
| 1 | A sentence after an ID was read as its title | `A.8.8: The presence of these vulnerabilities indicates…` (A4 on, run 2) | False "wrong title" flags, so citation accuracy was too low |
| 2 | HIPAA sub-paragraphs were read as the title | `164.308(a)(2)(ii)` was reported as being called "ii" (A3 on, runs 1 and 3) | Confusing flag text |
| 3 | The self-check model picked wrong 2025 IDs for OWASP 2021 references | `A01:2021` became A02:2025 and `A02:2021` became A02:2025 (A4 on, run 2) | 2 of 2 wrong suggestions |
| 4 | Bare OWASP IDs (`A02`) were always treated as 2025, even in answers that said they used 2021 | B1 off, run 3; summary table in A4 on, run 3 | References wrongly counted as **verified** |

Problem 4 wasn't on my original list. I only noticed it when I compared the
checker's output before and after fixes 1–3.

## 2. Fixes

All the fixes are in `core/reference_checker.py` and `core/self_check.py`:

- **Descriptions aren't titles** (`is_description()`). Text after an ID that reads
  as a sentence is no longer compared with the official title. It counts as a
  description if it starts like one ("This", "The", "Requires"…), uses words like
  "you/must/should", or is longer than 15 words.
- **HIPAA:** `(ii)(A)` and similar parts are now read as part of the reference.
- **OWASP 2021 → 2025 uses a fixed mapping instead of the model.** The answer's own
  title is used first, because the number is sometimes wrong too ("A02:2021 Broken
  Access Control"). Otherwise the official 2021 → 2025 mapping is used. If the title
  matches neither edition (e.g. "A06:2021 Broken Authentication"), no replacement is
  suggested. These suggestions no longer call the model.
- **Bare OWASP IDs follow the answer's edition:** they count as 2021 if the answer
  says it uses 2021 and never mentions 2025.

There are 11 new regression tests, each built from a real line in the harness
answers. The suite now has **323 tests, all passing** (312 before).

## 3. Re-test

`evaluation/rescore_answers.py` re-checks the **same saved answers** with the new
checker. Because the answers don't change, the difference comes only from the
checker change. Full output: `harness-results/run-20261224-0113-answers-recheck-*.md`.

| Test | Citation accuracy before → after | Main reason |
|---|---|---|
| A3 off | 31% → 37% | 1 false alarm removed (a description) |
| A3 on | 50% → 75% | 3 flags removed in run 3: 2 false alarms and 1 real error (see section 4) |
| A4 off | 58% → 58% | No change |
| A4 on | 59% → 60% | 2 false alarms removed (A.8.8), but 4 table IDs in run 3 were wrongly "verified" before |
| B1 off | 42% → 34% | 2021 answers no longer get credit for bare IDs that happen to match 2025 titles |
| B1 on | 100% → 100% | No change |

**B1 OWASP precision / recall (off):** 17% / 17% → **0% / 0%**. The old 17% came
only from fix 4's bug: bare IDs in 2021 answers were checked as 2025 IDs. With
the features on, it stays at 100% / 90%.

So the Stage 3 improvement is **larger** than the first harness run reported for
both A3 (+19 → +38 points) and B1 (+58 → +66 points).

## 4. Trade-off

Ignoring descriptions removed 6 false alarms but also lost 1 real catch. In
A3 on, run 3, `164.308(a)(2)(ii)` is used for unique user IDs, which belongs under
164.312(a)(2)(i). It used to be flagged only by accident (the "ii" bug). It now
counts as verified, because the ID is real and no title was given.

The checker checks **IDs and titles, not whether a control fits the finding**. That
is still a limitation (see also "A.8.1 → A.5.1", where the suggestion matched the
wrong title rather than the finding).

## 5. Next test

The self-check suggestions need a new harness run on the lab PC (GPU). The set of
flagged references has changed, so the model now gets different repair questions:

```
.venv\Scripts\python.exe -m evaluation.harness --tests A3 A4 --runs 3
```

Then I'll mark each suggested correction right or wrong again and compare with
the first run's **8 of 13 (62%)**.
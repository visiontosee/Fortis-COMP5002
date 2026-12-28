# Evaluation harness

`evaluation/harness.py` reruns my core tests automatically (Stage 3 engineering
enhancement: benchmark automation). Test definitions are in `evaluation/tests.json`
(same files, questions and expected issues as `test-plan.md`).

## What it does

- Starts its own Fortis server on port 8799 with a **temporary data folder**, so my real
  engagements aren't touched (it still uses my downloaded models).
- Sends one untimed warm-up question so model loading isn't counted.
- For each test: new engagement, uploads the test file, asks the exact question over real
  HTTP (like the app), and times the first word and the whole answer.
- Saves every answer as text (`harness-results/run-<date>.json`) and writes a summary
  table (`harness-results/run-<date>.md`).
- Scores automatically: coverage (keywords per expected issue), whether the worst issue
  came first (A2, A3), citation accuracy (reference checker), OWASP precision/recall (B1),
  and whether the answer was cut off / continued / looped, plus suggested corrections.
- `--runs N` repeats each test (covers D1, repeatability).
- `--compare` runs each test with my Stage 3 features off, then on
  (`FRAMEWORK_ROUTING`, `CONTEXT_TITLES`, `REFERENCE_CHECK`, `SELF_CHECK`), on the same
  machine, model and day.

## How to run (lab PC, from the repo folder)

```powershell
# all core tests, 3 runs each, Stage 3 features on
.\.venv\Scripts\python.exe -m evaluation.harness --runs 3

# before/after on the same day
.\.venv\Scripts\python.exe -m evaluation.harness --tests A3 A4 B1 --runs 3 --compare

# score a saved answer without running the model (for checking against my manual scores)
.\.venv\Scripts\python.exe -m evaluation.harness --score-file docs\evidence\PC-lab-A4-after-self-check.txt --test A4
```

## How far the automatic scores can be trusted

Keyword scoring is cruder than my manual scoring: it can't tell "found" from "mentioned
in passing", and it can't give half points. So my **manual scores stay the reference**.

**Check against a manually scored answer** (A4 after the self-check, which I scored as
9.5 / 14):

| | Coverage |
|---|---|
| My manual score | 9.5 / 14 = 68% |
| Harness, first version | 11 / 14 = 79% |
| Harness, after fixing the MD5 rule | 10 / 14 = 71% |

- The first version counted "MD5 for password hashing" as found because the keyword
  `hash_password` appeared in **code the answer quoted**, not in a finding. I removed that
  keyword, so quoted code no longer counts.
- The remaining difference is the session token: the answer was cut off right after its
  heading, so I gave it half a point, but keyword matching can only say found / not found.

So for this answer the harness was within half a point of my manual score, but it tends
to **over-count** when an answer quotes code or names an issue without explaining it.

## Limits

- Keyword rules can over-count (quoted code, passing mentions) and can't give partial marks.
- "Worst issue first" only checks which issue is mentioned first, not the severity labels.
- Citation accuracy counts each distinct ID once and only checks against Fortis's own data
  (IDs not in the data are "can't be checked", not wrong).
- `--compare` "off" isn't the original Fortis: my bug fixes (setup, tests, model dialog,
  security fixes) stay in, only the four Stage 3 features are switched off.
- Answers vary between runs, so small differences between "off" and "on" with only a few
  runs may just be chance.
# Evidence: start here

This folder has the evidence for my COMP5002 CW2 report. The files are listed in the
order I'd read them.

## Main documents

| File | What it shows |
|---|---|
| [`evaluation/stage3-results.md`](evaluation/stage3-results.md) | **Stage 3:** each enhancement, why I made it, and the before/after results |
| [`evaluation/results.md`](evaluation/results.md) | **Stage 2:** baseline results for every test and setup (laptop 2B, lab 4B, lab 2B) |
| [`evaluation/test-plan.md`](evaluation/test-plan.md) | My Stage 2 test plan (A–D) and how I scored the tests. Its C1–C4 are report/table checks, not the dataset tests below |
| [`evaluation/decisions.md`](evaluation/decisions.md) | Why I kept my laptop results and added the lab PC |
| [`troubleshooting-log.md`](troubleshooting-log.md) | Every error I hit, its cause, the fix and the evidence (rows 1–17, lab PC L1–L6) |
| [`ai-log.md`](ai-log.md) | How I used AI, day by day (20 Nov – 29 Dec) |

## Supporting detail

| File | What it shows |
|---|---|
| [`evaluation/harness.md`](evaluation/harness.md) | How the evaluation harness works and how to run it |
| [`evaluation/dataset-results.md`](evaluation/dataset-results.md) | My original dataset (Cerber report from CW1): dataset tests C1–C4 (in `evaluation/tests.json`) and the retrieval strategies |
| [`evaluation/reference-checker-iteration.md`](evaluation/reference-checker-iteration.md) | The test → fix → re-test cycles for the reference checker and self-check |
| `evaluation/harness-results/` | Every harness run: `run-<date>.md` (summary), `.json` (full data), `-answers/` (each answer as text), `-recheck-` (saved answers re-scored offline) |

## Per-test logs (Stage 2)

| Files | Test |
|---|---|
| `baseline-firewall-q1.md` to `q3.md` | Firewall config, laptop (my first tests) |
| `A3-iam-policy.md`, `A4-vulnerable-app.md` | IAM policy and code review, laptop 2B |
| `PC-lab-A3-iam-policy.md`, `PC-lab-A4-vulnerable-app.md`, `PC-lab-B1-owasp.md` | The same tests (and B1) on the lab PC, 4B and 2B |

## Scripts

| File | What it does |
|---|---|
| `evaluation/gpu-benchmark.py` | GPU vs CPU speed on the lab PC (183 vs 17.7 tokens/s) |
| `evaluation/retrieval-check.py` | Shows which framework entries Fortis retrieves for a question (B1) |
| `evaluation/retrieval-check-c1.py` | Compares five retrieval strategies on C1, offline |

## Screenshots and logs: `evidence/`

- Screenshots are numbered `01-` to `44-` in date order: laptop setup and tests (01–20),
  lab PC (21–35), then Stage 3 (36–44). Each name says what it shows
  (e.g. `29-lab-A4-4B-answer.png`).
- I kept one screenshot per answer or fix; the scores and details are written in the
  docs. `09`–`11` combine the NIST and CIS pages I checked the references against.
- `.txt` files: setup, build and test output copied from the terminal.
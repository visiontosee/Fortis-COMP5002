# Results summary

One row per test and setup. "Before" = original Fortis (my fork with only the
setup/test/display bug fixes from the troubleshooting log). The "After Stage 3" column
gives the headline result from the harness on the lab PC (4B); full details are in
`stage3-results.md`. Stage 3 was only rerun on the lab 4B setup.

Scoring method: see `test-plan.md`. Full details and screenshots are in each test file.

## Setups

| Setup | Machine | Model | Engine |
|---|---|---|---|
| **Laptop 2B** | Laptop, 16 GB RAM, no NVIDIA GPU | Qwen3.5 2B Q4_K_M | Prebuilt CPU wheel |
| **Lab 4B** | Lab PC, RTX 5080 16 GB | Qwen3.5 4B Q4_K_M | Native CUDA build, all layers on GPU |
| **Lab 2B** | Lab PC, RTX 5080 16 GB | Qwen3.5 2B Q4_K_M | Native CUDA build, all layers on GPU |

## Core tests – before Stage 3 (and headline after)

| Test | Setup | Coverage | Worst issue ranked highest? | Reference accuracy | Time (first word / finish) | Problems | File | After Stage 3 |
|---|---|---|---|---|---|---|---|---|
| A1 (old test 1, first message) | Laptop 2B | 5/9 = 56% | **No** (`permit ip any any` rated only Medium) | 0/4 (RA-3 wrong topic, SC-1 wrong title, "CIS-AC-2" and "CIS-N-1" made up) | ~30–60 s total, not stopwatch-timed, included model loading | 9 mistakes; rerun needed under fair rules | `baseline-firewall-q1.md` | |
| A2 (old test 2, long chat) | Laptop 2B | – | **No** (picked SSHv1, not `permit ip any any`) | – | 1 min 14 s / 2 min 19 s | Rerun needed under fair rules | `baseline-firewall-q2.md` | |
| A3 | Laptop 2B | 7/10 = 70% | **No** (missed `FullAdminAccess`; everything "Critical") | 0/10 | 25 s / 2 min 46 s | Follow-up gave wrong statement | `A3-iam-policy.md` | |
| A3 | Lab 4B | 6/10 = 60% | **Yes** | 2–3/4 real, ~1 relevant | ~1 s / 8 s | – | `PC-lab-A3-iam-policy.md` | 63% off vs 70% on (3 runs each): no clear change (`stage3-results.md` §6) |
| A3 (run 1) | Lab 2B | – | – | – | 2 s / 11 s | **Repetition loop**, answer never finished | `PC-lab-A3-iam-policy.md` | |
| A3 (run 2) | Lab 2B | 7.5/10 = 75% | **No** (missed `FullAdminAccess`; MFA "Informational") | 0/4 relevant | ~1 s / 7 s | – | `PC-lab-A3-iam-policy.md` | |
| A4 | Laptop 2B | 7.5/14 = 54% | – | 1/8, no CWEs | 43 s / 4 min 07 s | **Cut off** at 2048 tokens; unsafe pickle fix | `A4-vulnerable-app.md` | |
| A4 | Lab 4B | 7.5/14 = 54% | – | 2/6, CWEs 4/6 correct | ~1 s / 15 s | **Cut off** at 2048 tokens; weak path traversal and SSRF fixes | `PC-lab-A4-vulnerable-app.md` | 44% off vs **87% on** (5 runs each); cut off 5/5 → 1/5 (§9) |
| B1 | Lab 4B | 2.5/10 = 25% (2021 list) | – | – | ~1 s / 11 s | Asked for 2025: **made-up list**, ~20% | `PC-lab-B1-owasp.md` | OWASP 2025 precision 0% → **100%**, recall 90% (§1, §6) |
| B1 | Lab 2B | 2.5/10 = 25% ("2023" list) | – | 1/3 relevant | ~1 s / 7 s | Asked for 2025: 10% | `PC-lab-B1-owasp.md` | |
| D1 | – | – | – | – | – | Not run as planned (A2 × 3); repeatability measured by the harness instead | – | Every harness test repeated 3–5 times; the "off" scores vary between runs (§9) |

## Main patterns so far

- **References are the weakest area in every test**, on both machines and both models.
  The retrieval check showed part of the cause: for B1, Fortis's search returned no
  OWASP entries at all (`retrieval-check-B1.txt`).
- **Answers get cut off at 2048 tokens with no warning** (A4 on both machines).
- **The 2B misses the most serious IAM issue** (`FullAdminAccess`) on both machines;
  the 4B finds it. So model size matters for priority, not just the GPU.
- **Plain coverage can rank answers the wrong way round** (A3: the 2B scored highest
  but missed the worst issue).
- **The same model varies between runs** (A3 2B: one run looped, one completed).
- **On the GPU, the 2B and 4B take about the same time**, so speed isn't a reason
  to use the smaller model there.
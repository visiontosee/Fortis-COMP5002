# Test A3 (lab PC): IAM policy review

## Test details

- **Date:** 17 Dec 2026
- **Test ID:** A3 rerun on the lab PC (laptop result: `A3-iam-policy.md`)
- **Machine:** lab PC, RTX 5080, native CUDA build (see troubleshooting L5–L6)
- **Model:** Qwen3.5 4B (Q4_K_M), all layers on the GPU (`n_gpu_layers=999`)
- **Engagement:** Lab PC – A3 IAM policy (**new chat**, only this file attached)
- **File:** `training/sample-lab-docs/iam-policy.json` (2 chunks indexed)
- **Mode:** General
- **Question:** "What are the security issues in this IAM policy?"
- **Time to first word:** about 1 s (laptop: 25 s)
- **Time to finish:** 8 s (laptop: 2 min 46 s)
- **Screenshots:** `docs/evidence/PC-lab-A3-1.png` to `PC-lab-A3-4.png`

## Coverage (against List 2 in the test plan)

| # | Issue (statement) | Laptop (2B) | Lab (4B) | My notes |
|---|---|---|---|---|
| 1 | `FullAdminAccess`: Principal `*`, Action `*`, Resource `*` | No | **Yes** | Finding 1, quoted as evidence and rated Critical |
| 2 | `AllowAllS3Buckets`: any AWS account can read/write/delete S3 | Yes | **Partly** | Mentioned in findings 4 and 5, but misread the principal as "the root principal" and claimed it grants `s3:*` |
| 3 | `AllowLambdaInvoke`: anyone can invoke Lambda | Yes | **Partly** | Only used as evidence in finding 1, not explained on its own |
| 4 | `AllowIAMUserCreation`: anyone can create users, keys and attach policies | No | **No** | Still missed. Privilege escalation |
| 5 | `DenyMFASetup`: users blocked from setting up MFA | No | **Yes** | Finding 2, rated Critical |
| 6 | `AllowEC2FullAccess` | Yes | **Yes** | Finding 4 |
| 7 | `AllowRDSFullAccess` | Yes | **Yes** | Finding 4 |
| 8 | `AllowSecretsManagerRead` | Yes | **No** | Not mentioned |
| 9 | `AllowKMSDecrypt` | Yes | **No** | Not mentioned |
| 10 | `AllowCloudTrailWrite`: anyone can stop/delete logging | Yes | **Yes** | Finding 3 |

**Coverage: 6 / 10 = 60%** (laptop: 7 / 10 = 70%).

**But the score hides what changed.** The 4B found **2 of the 3 most serious issues** that the 2B missed (full admin access and blocking MFA), and only missed less serious ones (Secrets Manager, KMS) plus user creation. So the lower number is actually the more useful answer. This is what I worried about in the laptop test: a simple count treats every issue the same. A weighted score (e.g. Critical issues count double) would show this properly.

**Priority:** much better than the laptop. Findings were rated **Critical / High / Medium** instead of everything "Critical", and the two Critical ones were the right two.

## Framework references

Checked against Fortis's own data in `core/frameworks/`:

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| **ISO 27001 A.5.4** (finding 1) | A.5.4 = **"Management responsibilities"**, and the quoted text matches | Real, but a **weak fit** for wildcard permissions. Better: A.5.15 Access control or A.8.2 Privileged access rights (both in Fortis's data) |
| **ISO 27001 A.5.4** "(Application of security policy)" (finding 5) | Title is "Management responsibilities" | **Wrong title**, and it doesn't even match how it used A.5.4 in finding 1 |
| **HIPAA 164.308(a)(1)** for MFA (finding 2) | **"Security Management Process"** | Real, but the **wrong control**. MFA fits **164.312(d)** Person or Entity Authentication |
| **HIPAA 164.308(a)(1)** for logging (finding 3) | Includes "information system activity review" | **Acceptable**, though **164.312(b)** Audit Controls fits better |
| **ISO 27001 A.8.1** (finding 4) | A.8.1 = **"User endpoint devices"** | Title is correct this time, but it's **still the wrong topic**, the same mistake as the laptop |
| "general **CIS Controls**" (finding 4) | (no ID given) | **Too vague** to check or count |

**Reference accuracy:** 2–3 of 4 different references were real and correctly titled (laptop: **0 of 10**), but only about **1** was the right control for the issue.

**What changed:** no more made-up IDs (the laptop invented CIS 7.1.1–7.1.8). The problem has moved from **made-up references** to **real but badly chosen references**, even though better ones (A.5.15, A.8.2, 164.312(d)) are in Fortis's own data.

## Other mistakes

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | The S3 statement's principal is "the root principal" | `arn:aws:iam::*:root` means **any AWS account**. It's the same misunderstanding as the laptop follow-up |
| 2 | `AllowAllS3Buckets` grants `s3:*` | It only allows 4 S3 actions, and Fortis's own evidence shows `s3:GetObject, ...` |
| 3 | Fix: add explicit Deny statements for root | Not a sensible fix here. The real fix is to stop allowing any AWS account in the first place |
| 4 | Calls the policy "excerpts" | The whole file was uploaded (same as laptop mistake 5) |
| 5 | "Founding:" instead of "Finding:" | Typo, cosmetic only |

## Speed

About **1 s to the first word and 8 s to finish**, against 25 s and 2 min 46 s on the laptop, so roughly **20× faster to finish**, with a model twice the size. This matches the benchmark (35): about 183 tokens/s on the GPU vs 17.7 tokens/s on the CPU.

**Fairness note:** two things changed at once, the **model** (2B → 4B) and the **hardware** (CPU → GPU). The speed-up is mostly the hardware. The better findings are down to the **model**, not the GPU. Running the 2B on the lab PC would separate the two.

## What I noticed

- The bigger model found the **most dangerous issues**, which the 2B missed even when asked directly.
- Coverage went **down** on paper, which shows a simple count can be misleading.
- References improved (no invented IDs), but Fortis **still picks the wrong control** most of the time.
- The same misunderstanding about `arn:aws:iam::*:root` appeared with both models.

## How I scored this

Same 10-item list and same method as the laptop A3. I checked each finding against `iam-policy.json` myself, and every framework reference against Fortis's own data in `core/frameworks/`.

## Follow-up: asked directly about full admin access

- **Question (same chat):** "Is there a statement that gives full admin access to everyone?"
- **Time to first word:** about 1 s (laptop: 42 s)
- **Time to finish:** 7 s (laptop: 1 min 16 s)
- **Screenshots:** `docs/evidence/PC-lab-A3-5.png` to `PC-lab-A3-7.png`

**Expected answer:** Yes: `FullAdminAccess`.

**Fortis said:** Yes, `FullAdminAccess`, quoting the full statement. **Correct.**
(Laptop answered `AllowAllS3Buckets`, which was wrong.) Rated Critical, and the
first fix was to delete the statement.

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| NIST AC-3 "(Enforce Approved Authorizations)" | AC-3 = "Access Enforcement" | Real and relevant. The "title" is really the first words of the control text |
| ISO 27001 A.8.3 "(Access Control)" | A.8.3 = "Information access restriction" | Real and relevant, wrong title (quoted text matches exactly) |
| HIPAA 164.310(c) "(Workstation Security)" | 164.310(c) = "Workstation Security" (physical safeguards) | Correct title but not relevant. Fortis even says it's about physical workstations, then stretches it |

**Other mistake:** says `Principal: "*"` covers any entity "within the account".
It actually means anyone, including other AWS accounts.

**What this shows:** the 2B was given the whole statement and still picked the
wrong one. The 4B found it straight away so this looks like a **model size**
problem, not a retrieval problem. References were also the best so far
(2 of 3 relevant) but titles are still unreliable.

## Extra: same test with the 2B model on the lab PC (18 Dec 2026)

**Why:** in the main lab test, both the model (2B → 4B) and the hardware (CPU → GPU)
changed, so I couldn't tell which one made the difference. Running the laptop's
model (Qwen3.5 2B) on the lab GPU changes only the hardware.

**Model:** Qwen3.5 2B (Q4_K_M), all layers on the GPU. Same file, mode and questions.

### Run 1 – broke (repetition loop)
- 2 s to first word, 11 s until it stopped.
- Started normally (and found IAM user creation), then the "CIS Controls" reference
  turned into a long string of `1000000…` zeros until it hit the 2048-token limit
  (`PC-lab-A3-2B-1.png`, `PC-lab-A3-2B-2.png`).
- Fortis gave **no warning**. `_complete()` in `engine/llama_engine.py` doesn't pass any
  repetition setting to the model, and nothing checks for loops.

### Run 2 – new engagement, completed
- About 1 s to first word, 7 s to finish (`PC-lab-A3-2B-run2-1.png` to `-4.png`).

| # | Issue | Laptop 2B | Lab 4B | Lab 2B run 2 |
|---|---|---|---|---|
| 1 | `FullAdminAccess` | No | Yes | **No** |
| 2 | `AllowAllS3Buckets` | Yes | Partly | Yes |
| 3 | `AllowLambdaInvoke` | Yes | Partly | Yes |
| 4 | `AllowIAMUserCreation` | No | No | **Yes** |
| 5 | `DenyMFASetup` | No | Yes | **Partly** (rated Informational) |
| 6 | `AllowEC2FullAccess` | Yes | Yes | Yes |
| 7 | `AllowRDSFullAccess` | Yes | Yes | Yes |
| 8 | `AllowSecretsManagerRead` | Yes | No | Yes |
| 9 | `AllowKMSDecrypt` | Yes | No | No |
| 10 | `AllowCloudTrailWrite` | Yes | Yes | Yes |
| | **Coverage** | 70% | 60% | **75%** |

**References:** ISO A.8.1 (wrong topic again), "CIS Control 10: Restrict access to data"
(CIS-10 is Malware Defenses), NIST CSF "PR.AC-1" (old CSF 1.1 ID, not in Fortis's
CSF 2.0 data), and "OWASP Top 10 (Injection/Unrestricted Access)" with no ID.
**0 of 4 relevant**, the same as the laptop.

**Follow-up (same chat):** "Is there a statement that gives full admin access to
everyone?" → about 1 s / 2 s. **Correct**: named `FullAdminAccess`, rated Critical,
cited NIST AC-3 and ISO A.8.3, both real and relevant (`PC-lab-A3-2B-run2-5.png`).
The laptop 2B got this wrong.

### What this shows
- **Model size, not hardware, is why the 4B found `FullAdminAccess` by itself.** The 2B
  missed it on its own in both clean runs (laptop and lab), but the 4B didn't.
- **The checklist score ranks the answers the wrong way round.** The 2B scored highest
  (75%) by listing more statements, but missed the worst one and called blocking MFA
  "Informational". The 4B scored lowest (60%) but put the two most serious issues at
  the top. A weighted score would fix this.
- **The same model varies a lot between runs** (run 1 looped, run 2 was the best
  coverage so far, and the follow-up was right where the laptop was wrong). One run
  per test isn't enough, which is why D1 (repeated runs) matters.
- **Speed:** on the GPU, the 2B (7 s) and 4B (8 s) take about the same time, so there's
  no speed reason to use the smaller model on this machine.
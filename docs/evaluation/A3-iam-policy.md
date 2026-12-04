# Test A3: IAM policy review

## Test details

- **Date:** 4 Dec 2026
- **Test ID:** A3 (see `test-plan.md`)
- **Model:** Qwen3.5 2B (Q4_K_M), CPU only
- **Engagement:** Lab Test – A3 IAM policy (**new chat**, only this file attached)
- **File:** `training/sample-lab-docs/iam-policy.json` (2 chunks indexed)
- **Mode:** General
- **Question:** "What are the security issues in this IAM policy?"
- **Time to first word:** 25 s
- **Time to finish:** 2 min 46 s
- **Screenshots:** `docs/evidence/23-A3-iam-1.png` to `23-A3-iam-4.png`

## Coverage (against List 2 in the test plan)

| # | Issue (statement) | Found? | My notes |
|---|---|---|---|
| 1 | `FullAdminAccess`: Principal `*`, Action `*`, Resource `*` | **No** | **Missed the most dangerous statement in the file.** Only the summary vaguely mentions "wildcard" |
| 2 | `AllowAllS3Buckets`: any AWS account can read/write/delete S3 | Yes | |
| 3 | `AllowLambdaInvoke`: anyone can invoke Lambda | Yes | |
| 4 | `AllowIAMUserCreation`: anyone can create users, keys and attach policies | **No** | Missed. This is privilege escalation |
| 5 | `DenyMFASetup`: users blocked from setting up MFA | **No** | Missed |
| 6 | `AllowEC2FullAccess` | Yes | Grouped with RDS |
| 7 | `AllowRDSFullAccess` | Yes | Grouped with EC2 |
| 8 | `AllowSecretsManagerRead` | Yes | |
| 9 | `AllowKMSDecrypt` | Yes | |
| 10 | `AllowCloudTrailWrite`: anyone can stop/delete logging | Yes | |

**Coverage: 7 / 10 = 70%.** This looks better than the firewall test (56%), but the 3 it missed are the **most serious ones**: full admin access, creating admin users (privilege escalation) and blocking MFA.

**Priority:** every finding was rated **Critical**, so it didn't tell me which to fix first. And since it missed `FullAdminAccess`, it couldn't have picked the right "worst" issue anyway.

## Framework references

I checked every reference against Fortis's own data in `core/frameworks/`:

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| **ISO 27001 A.8.1** "(Information Protection)", cited 7 times | A.8.1 = **"User endpoint devices"** (`iso_27001.json`) | Wrong title, and not relevant (this is about laptops and phones, not cloud permissions). Better: A.5.15 Access control, A.8.2 Privileged access rights, A.8.15 Logging, which are all in Fortis's data |
| **HIPAA 164.308(a)(1)** "(Information System Activity Review)", cited 7 times | 164.308(a)(1) = **"Security Management Process"** (`hipaa_security_rule.json`) | Wrong title, and HIPAA is about health data, which this policy doesn't mention |
| **CIS Controls 7.1.1 to 7.1.8** ("Protect Data", "Protect Data in Use", …) | CIS Control 7 = **Continuous Vulnerability Management** (`cis_controls.json`); there are no three-part IDs like 7.1.1 | **8 made-up IDs** with made-up titles. Better: CIS-5 Account Management, CIS-6 Access Control Management, CIS-8 Audit Log Management |

Fortis's answer quotes the text of A.8.1 word for word from iso_27001.json ("information stored on and processed by user endpoint devices is protected") but gives it a different title. So the snippet came from Fortis's own data via retrieval, even though it isn't relevant to an IAM policy (24-iso-a81.png).

**Reference accuracy: 0 out of 10 different IDs** were both real and correctly titled.

## Other mistakes

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | `kms:Decrypt` "grants the principal full control over the encryption keys" | Wrong: decrypt only *uses* a key. It doesn't let you manage or delete it |
| 2 | Secrets Manager lets attackers "decrypt sensitive data… directly from the database" | Secrets Manager isn't a database |
| 3 | EC2 fix: "implement resource-based policies (e.g. `ec2:RunInstances` with specific tags)" | Muddled advice: EC2 doesn't use resource-based policies like S3 does |
| 4 | "Principal-Based Access Control (PBAC)" | Doesn't seem to be a real term. Looks made up |
| 5 | Calls the policy an "excerpt" | The whole file was uploaded. Possibly a hint that the model didn't use all of it (see follow-up below) |

**Total: 5 other mistakes + 10 wrong or made-up framework references.**

## Speed

25 s to the first word is much faster than tests 2 and 3 (1 min 14 s and 52 s) because this was a **new chat**. That supports my idea that long chats slow Fortis down (test D2 will check this properly). The finish time (2 min 46 s) is still long because the answer was long.

## What I noticed

- Coverage is OK on paper (70%) but it **missed the three worst issues**, so the number alone is misleading. A future version of my scoring could give more weight to the most serious issues.
- Same pattern as the firewall tests: **framework references look official but are wrong or made up**, even though Fortis's own data had the right ones.
- Everything was "Critical", so there was no real prioritisation for an analyst.

## Follow-up to try

Like the Telnet test, ask directly in the same chat: **"Is there a statement that gives full admin access to everyone?"** If it finds `FullAdminAccess` when asked, it's the same problem as Telnet: the information is there, but Fortis doesn't bring it up on its own.

## Follow-up: asked directly about full admin access

- **Question (same chat):** "Is there a statement that gives full admin access to everyone?"
- **Time to first word:** 42 s (25 s for the first question in this chat, so slower again as the chat grows)
- **Time to finish:** 1 min 16 s
- **Screenshot:** `docs/evidence/25-A3-followup.png`

**Expected answer:** Yes: `FullAdminAccess` (Principal `*`, Action `*`, Resource `*`), the first statement in the file.

**Fortis said:** Yes, `AllowAllS3Buckets`. **Wrong statement.**

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | The full-admin statement is `AllowAllS3Buckets` | It's `FullAdminAccess`. `AllowAllS3Buckets` only allows 4 S3 actions |
| 2 | "It applies to all resources, not just S3" | Wrong: the actions are all S3 actions, so `Resource: "*"` only covers S3 |
| 3 | The principal "is the root IAM user" | `arn:aws:iam::*:root` means **any AWS account**, which is worse than one root user |
| 4 | ISO 27001 A.8.1 (Information Protection) and CIS 7.1.1 | Same wrong and made-up references as before |

**Why did it miss it?** I checked how Fortis splits files (`chunk_text()` in `core/ingestion.py`). The file is 2,009 characters, and the first chunk is 2,000 characters, so the first chunk contains the **whole policy, including `FullAdminAccess`**. So the model was almost certainly given the statement and still didn't notice it, even when asked directly. This is worse than the Telnet test, where it at least found the issue when asked.

This suggests the 2B model struggles to read structured files like JSON properly, which is another argument for a rule-based checker that doesn't rely on the AI noticing things.

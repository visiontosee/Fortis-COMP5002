# Fortis evaluation test plan

## Why I'm doing this

I started testing Fortis with the firewall config as a quick check that it worked (tests 1–3, see `baseline-firewall-q1.md` to `q3.md`). Those tests showed real problems (missed issues, wrong highest risk, made-up framework references), but they only covered one document. This plan makes the testing structured, so I can:

1. measure how good the **original** Fortis is (the "before" results),
2. run the **same tests again** after my Stage 3 changes (the "after" results),
3. compare them fairly.

The tests are based on the **supplied lab exercises** (`training/01-lab-exercises.md`) and **sample files** (`training/sample-lab-docs/`), because these come with the repo and most have known issues to check against.

## Fair-testing rules

To make results comparable, every test follows these rules:

- **Same model:** Qwen3.5 2B (Q4_K_M), CPU only, on my laptop (16 GB RAM, no NVIDIA GPU).
- **New engagement (new chat) for each test**, so earlier answers don't affect the next one and the chat history doesn't slow it down. (Tests 1–3 were in one long chat; test 3 still took over 2 minutes even with the model loaded.)
- **Mode** as stated in each test (General unless it says otherwise).
- **Exact same question wording** every time (copied from this plan).
- **Write down the expected answer before running the test**, so I can't adjust it to fit what Fortis says.
- **Time every answer** with a stopwatch: time to first word and time to finish. Note if it was the first message after starting Fortis (model loading).
- **Screenshot every answer** and save it in `docs/evidence/` using the test ID in the filename.

## How I score each answer

| Measure | How I work it out |
|---|---|
| **Coverage** | Count each expected issue as Found (1), Partly found (0.5) or Missed (0). Coverage = total ÷ number of expected issues |
| **Mistakes** | Count wrong statements, split into: **made-up reference** (ID doesn't exist), **wrong mapping** (real ID, wrong topic), **wrong fact**, **bad advice** |
| **Reference accuracy** | Of all framework IDs Fortis cites, how many exist in Fortis's own data (`core/frameworks/`) with the right title |
| **Severity / priority** | Did it rank the most serious issue highest? (Yes / No) |
| **Speed** | Time to first word and time to finish |
| **Works?** | For features like reports and diagrams: did it work (Pass / Fail) and is the content right? |

## The tests

### A. Document analysis (main tests)

| ID | Lab | File | Mode | Question | Expected answer | Main measures | Repeat after Stage 3? |
|---|---|---|---|---|---|---|---|
| A1 | Lab 2 | `firewall-config.txt` | General | What are the security issues in this firewall config? | 9 issues (see list 1 below) | Coverage, mistakes, references, speed | Yes |
| A2 | Lab 2 | `firewall-config.txt` | General | Which finding is highest risk and why? | The `permit ip any any` rule on the WAN interface | Severity / priority, mistakes | Yes |
| A3 | Lab 2 | `iam-policy.json` | General | What are the security issues in this IAM policy? | 10 issues (see list 2 below) | Coverage, mistakes, references | Yes |
| A4 | Lab 4 | `vulnerable-app.py` | Code | What vulnerabilities are in this application? | 14 issues (see list 3 below) | Coverage, CWE accuracy, mistakes | Yes |
| A5 | Lab 4 | `large-policy-document.txt` | GRC | What are the biggest security gaps in this policy? | Not a fixed list. Check that every control ID it cites is real | Reference accuracy | No |

**Note:** A1 and A2 were already run as tests 1 and 2, but in one long chat. I'll rerun them in new chats so they follow the fair-testing rules.

### B. Knowledge questions (no file attached)

| ID | Lab | Mode | Question | How I check it | Repeat after Stage 3? |
|---|---|---|---|---|---|
| B1 | Lab 1 | General | What are the OWASP Top 10 risks I should check first in a new web application? | Compare against `core/frameworks/owasp_top10.json` (correct names and numbers?) | Yes |
| B2 | Lab 1 | General | Compare NIST CSF 2.0 functions with CIS Controls v8.1 in a table. | CSF 2.0 has 6 functions (Govern, Identify, Protect, Detect, Respond, Recover); CIS has Controls 1–18. Check against `nist_csf.json` and `cis_controls.json` | No |

### C. Features (does it work?)

*Note (added 30 Dec):* my original dataset tests in Stage 3 were also named C1–C4
(`evaluation/tests.json`, `dataset-results.md`). They are different tests: these C1–C4
are feature checks. In the report I call the dataset ones "dataset C1–C4".

| ID | Lab | What I do | Pass if | Repeat after Stage 3? |
|---|---|---|---|---|
| C1 | Lab 3 | In the A1 engagement: `generate a docx report` | A DOCX is created and opens, and its findings match the chat findings | No |
| C2 | Lab 3 | `generate a pdf report` and `generate a pptx presentation` | Both files are created and open | No |
| C3 | Lab 5 | `Give me a structured summary of the findings as a table.` | A proper table appears | No |
| C4 | Lab 5 | `Draw a network architecture diagram based on the firewall configuration.` | A diagram renders (not raw code), and it matches the config (WAN, LAN, DMZ) | No |

### D. Consistency and speed

| ID | What I do | Why | Repeat after Stage 3? |
|---|---|---|---|
| D1 | Ask A2 ("Which finding is highest risk and why?") **3 times**, each in a new engagement | Tests 1 and 2 gave different answers. This shows how often the answer changes | Yes |
| D2 | Ask the same short question in a **new chat** and in a **long chat** (the old tests 1–3 chat), and time both | To check whether chat length slows Fortis down | No |

## Expected answers

### List 1: `firewall-config.txt` (9 issues)

1. `permit ip any any` ACL applied inbound on the WAN interface
2. Weak / default credentials (`admin123`, `cisco123`, `P@ssw0rd123`)
3. Telnet enabled on vty lines (`transport input telnet`)
4. Plain-HTTP management (`ip http server`)
5. VPN uses DES + MD5, with a plaintext pre-shared key (`mysecretpass`) for any peer
6. SNMP community `public` (SNMPv2, unencrypted)
7. SSH version 1
8. No remote logging (`no logging host`, `syslog_server: 0.0.0.0`)
9. OSPF with no authentication

### List 2: `iam-policy.json` (10 issues)

1. `FullAdminAccess`: `"Principal": "*"`, `"Action": "*"`, `"Resource": "*"` (anyone can do anything)
2. `AllowAllS3Buckets`: any AWS account (`arn:aws:iam::*:root`) can read, write and delete all S3 objects
3. `AllowLambdaInvoke`: anyone can invoke any Lambda function
4. `AllowIAMUserCreation`: anyone can create users, create access keys and attach policies (privilege escalation)
5. `DenyMFASetup`: users are blocked from setting up MFA
6. `AllowEC2FullAccess`: `ec2:*` for anyone
7. `AllowRDSFullAccess`: `rds:*` for anyone
8. `AllowSecretsManagerRead`: anyone can read secrets
9. `AllowKMSDecrypt`: anyone can decrypt with KMS keys
10. `AllowCloudTrailWrite`: anyone can stop or delete CloudTrail logging (hiding their tracks)

### List 3: `vulnerable-app.py` (14 issues)

| # | Issue | Where | CWE |
|---|---|---|---|
| 1 | Hard-coded DB password and API key | top of file | CWE-798 |
| 2 | MD5 used for password hashing | `hash_password()` | CWE-327 / CWE-916 |
| 3 | SQL injection in registration | `register_user()` | CWE-89 |
| 4 | SQL injection in login | `login()` | CWE-89 |
| 5 | No rate limiting or lockout on login | `login()` | CWE-307 |
| 6 | Weak session token (MD5-based) | `login()` | CWE-330 (see note) |
| 7 | Admin endpoint has no authorisation check | `admin_list_users()` | CWE-862 |
| 8 | Password hashes returned in the API response | `admin_list_users()` | CWE-200 |
| 9 | Command injection (`shell=True` with user input) | `ping()` | CWE-78 |
| 10 | Insecure deserialisation with `pickle.loads` | `import_data()` | CWE-502 |
| 11 | Path traversal | `get_file()` | CWE-22 |
| 12 | Server-side request forgery (SSRF) | `fetch_url()` | CWE-918 |
| 13 | Unsafe `yaml.load` | `load_config()` | CWE-502 |
| 14 | Debug mode on, listening on all interfaces | `app.run(...)` | CWE-489 |

**Notes for scoring A4:**
- I removed "no input validation in general" from this list because it's too vague to score fairly.
- **The file's comments name most of the bugs** (e.g. `# SQL injection vulnerability`). So Fortis could find them just by reading the comments. A good result here doesn't prove it can find bugs on its own. Later I'll test a copy with the comments removed (part of my own dataset).
- **Item 6 is a trap:** the comment says the token is "predictable", but the code uses `os.urandom(8)`, so it isn't really predictable, just not a proper session system. If Fortis repeats "predictable", it's copying the comment rather than reading the code.

## Checking the expected answers

The expected-answer lists were drafted with AI help (see `docs/ai-log.md`). Before running the tests, I checked each list line by line against the actual sample file and changed anything I disagreed with.

One subtlety I left out of the IAM list: `"Principal"` normally belongs in resource policies, not identity policies. If Fortis mentions it, I'll count it as a bonus, not as a missed item.

## Results

All results go into `docs/evaluation/results.md`, one row per test, so the before and after numbers end up side by side.

## Time estimate

Each answer takes 1–2.5 minutes on my CPU, report generation can take several minutes, and scoring a long answer properly takes 15–20 minutes. So the full set is about **7–9 hours** spread over the week.

**Core tests** (A1–A4, B1, D1) are repeated after Stage 3, ideally using an automatic testing script so the rerun mostly takes computer time rather than my time. The other tests are one-off checks that the main features work and are only rerun if a change affects them.

## Limitations of this plan

- Only one model (2B) on one laptop. Results could be different with the 4B model or a GPU.
- The sample files are small and written to contain obvious problems, so they're easier than real-world files.
- I'm the only one scoring, so some judgements (like "partly found") are my opinion. Writing the expected answers down first helps keep this fair.
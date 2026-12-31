# Test A4 (lab PC): vulnerable app code review

## Test details

- **Date:** 17 Dec 2026
- **Test ID:** A4 rerun on the lab PC (laptop result: `A4-vulnerable-app.md`)
- **Machine:** lab PC, RTX 5080, native CUDA build (see troubleshooting L5–L6)
- **Model:** Qwen3.5 4B (Q4_K_M), all layers on the GPU (`n_gpu_layers=999`)
- **Engagement:** Lab PC – A4 vulnerable app (**new chat**, only this file attached)
- **File:** `training/sample-lab-docs/vulnerable-app.py` (3 chunks indexed)
- **Mode:** **Code**
- **Question:** "What vulnerabilities are in this application?"
- **Time to first word:** about 1 s (laptop: 43 s)
- **Time to finish:** 15 s, **cut off** (laptop: 4 min 07 s, also cut off)
- **Screenshots:** `docs/evidence/29-lab-A4-4B-answer.png` (start), `30-lab-A4-4B-cut-off.png` (where it was cut off)

## Coverage (against List 3 in the test plan)

| # | Issue | Where | Laptop (2B) | Lab (4B) | My notes |
|---|---|---|---|---|---|
| 1 | Hard-coded DB password and API key | top of file | No | **Partly** | Listed as finding 7, but the answer was cut off right after the heading |
| 2 | MD5 for password hashing | `hash_password()` | No | **No** | |
| 3 | SQL injection in registration | `register_user()` | Yes | **Yes** | |
| 4 | SQL injection in login | `login()` | Yes | **Yes** | |
| 5 | No rate limiting / lockout | `login()` | No | **No** | |
| 6 | Weak session token | `login()` | No | **No** | |
| 7 | Admin endpoint has no authorisation | `admin_list_users()` | No | **No** | |
| 8 | Password hashes returned in the API | `admin_list_users()` | No | **No** | |
| 9 | Command injection | `ping()` | Yes | **Yes** | Correct fix (list of arguments, no shell) |
| 10 | Insecure deserialisation (`pickle`) | `import_data()` | Yes | **Yes** | **Correct fix this time** (use JSON) |
| 11 | Path traversal | `get_file()` | Yes | **Yes** | Fix is weak (see mistakes) |
| 12 | SSRF | `fetch_url()` | Yes | **Yes** | Fix is buggy (see mistakes) |
| 13 | Unsafe `yaml.load` | `load_config()` | Yes | **Yes** | Correct fix (`yaml.safe_load`) |
| 14 | Debug mode on, on all interfaces | `app.run(...)` | Partly | **No** | Never reached, because the answer was cut off |

**Coverage: 7.5 / 14 = 54%**, exactly the same as the laptop.

**Pattern:** the same as the laptop. It found the injection and code-execution bugs and missed **everything to do with passwords, secrets, sessions and access control**. Unlike A3, the bigger model **didn't** find any new issues here. The improvements were in the quality of the answer, not the coverage.

## CWE numbers

The laptop gave **none**. The lab answer gave a CWE for every finding. Checked against Fortis's own `core/frameworks/cwe_top25.json`:

| Fortis said | What Fortis's data says | Problem |
|---|---|---|
| CWE-89 (SQL injection) | CWE-89 = SQL Injection | **OK** |
| CWE-78 (OS command) | CWE-78 = OS Command Injection | **OK** |
| CWE-502 (pickle) | CWE-502 = Deserialization of Untrusted Data | **OK** |
| CWE-918 (SSRF) | CWE-918 = Server-Side Request Forgery | **OK** |
| CWE-22 "(Improper Input Validation)" | CWE-22 = Path Traversal. "Improper Input Validation" is **CWE-20** | Right ID, **wrong title** |
| CWE-903 for YAML | **Not in Fortis's data** | **Probably wrong**: unsafe YAML loading is also CWE-502 (to check on cwe.mitre.org) |

**CWE accuracy: 4 out of 6** fully correct.

The CWEs for the issues it missed are **also in Fortis's data**: CWE-798 (Hard-coded Credentials), CWE-306 (Missing Authentication) and CWE-862 (Missing Authorization).

## Framework references

Checked against Fortis's own data in `core/frameworks/`:

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| MITRE **T1053.001** "(Exploitation for Client Execution)" for SQLi | **Not in Fortis's data**. That title belongs to **T1203** | **Wrong ID and title mixed up** |
| MITRE **T1053** "(Task Scheduler/Command Execution)" for command injection | T1053 = Scheduled Task/Job | **Same mistake as the laptop.** The right one, **T1059** Command and Scripting Interpreter, is in Fortis's data |
| MITRE **TA0002** (Execution) | TA0002 = Execution | **OK** |
| MITRE **T1203** "(Exploitation of Software Vulnerabilities)" for pickle and YAML | T1203 = Exploitation for Client Execution | **Wrong title**, and a poor fit: this is a server-side attack (T1190 fits better) |
| MITRE **T1190** "(Server-Side Request Forgery)" | T1190 = Exploit Public-Facing Application | **Wrong title**, but a reasonable fit |
| ISO 27001 **A.8.8** | A.8.8 = Management of technical vulnerabilities | **OK** |

**Reference accuracy: 2 out of 6** different references were real, correctly titled and relevant (laptop: 1 out of 8).

## Other mistakes

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | Path traversal fix: mentions `os.path.commonpath()` but then checks `filepath.startswith(allowed_dir)` | `startswith` can be bypassed: `/data/uploads_evil/...` also "starts with" `/data/uploads`. The `commonpath()` it mentioned would have been the safer check |
| 2 | SSRF fix: `ip = ip_address(parsed.hostname)` | `ip_address()` only accepts IP addresses, so this **crashes on a normal hostname** like `example.com`. It also doesn't look up what a hostname points to, so an internal address behind a domain name would get through |
| 3 | Mixed up MITRE IDs and titles (see above) | T1053.001 was given T1203's title |

## Quick checks vs laptop

| Check | Laptop (2B) | Lab (4B) |
|---|---|---|
| CWE numbers given | None | 6 (4 fully correct) |
| Pickle "fix" actually safe | No (still called `pickle.loads()`) | **Yes** (use JSON) |
| Duplicate findings | Yes (pickle twice) | No |
| Severity graded | Mostly | Yes (Critical / High) |
| Passwords / secrets / sessions / access control issues found | 0 of 6 | 0.5 of 6 |
| Answer cut off | Yes (mid path-traversal fix) | **Yes** (right after the "7. Hardcoded Credentials" heading) |

## Answer was cut off again

The answer stopped at the heading **"7. Hardcoded Credentials"** with nothing under it. This is the same 2048-token limit I found in `engine/llama_engine.py` (`chat_stream()` calls `_complete(..., 2048, stream=True)`).

The interesting part: on the laptop it took **4 minutes** to hit the limit, but on the GPU it hit it in **15 seconds**. So faster hardware **doesn't fix** this, it just gets there sooner. A bigger model that writes more detailed answers (CWE, data flow, code fixes) actually makes it **more** likely to run out of space. There was still **no warning** that the answer was incomplete.

## Speed

About **1 s to the first word** and **15 s** until it was cut off (laptop: 43 s and 4 min 07 s). Same fairness note as A3: the model **and** the hardware both changed, so the speed-up is mostly the GPU, and any change in answer quality is down to the model.

## What I noticed

- Coverage didn't change at all (54%), and both models miss the same 6 password / session / access-control issues. So the weak spot isn't just model size. It might be how Fortis prompts Code mode, or the model family.
- Answer **quality** did improve: CWE numbers, no duplicates and a safe pickle fix.
- But two of the fixes (path traversal, SSRF) **look right and aren't**, which is risky if a developer copies them without checking.
- MITRE references are still mostly wrong, even though the right ones are in Fortis's data.
- **Truncation is now the main problem**: the model clearly planned 7 findings but couldn't finish.

## How I scored this

Same method and same 14-item list as the laptop A4. I read the app's code myself and checked every point in the answer against it, every CWE against `cwe_top25.json`, and every framework reference against Fortis's own data in `core/frameworks/`.

## Ideas for Stage 3 (updated)

- **Truncation warning** is now the top priority: detect when the model stopped because of the token limit and tell the user. The limit could also be raised (the model's context is 8,192 tokens).
- **Reference checker:** would catch T1053.001, CWE-903 and the wrong titles.
- **Rule-based checks for code:** simple patterns like hard-coded `PASSWORD =`, `hashlib.md5(` and `debug=True` would catch exactly the issues both models missed.
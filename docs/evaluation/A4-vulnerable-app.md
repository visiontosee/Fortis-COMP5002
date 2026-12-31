# Test A4: vulnerable app code review

## Test details

- **Date:** 7 Dec 2026
- **Test ID:** A4 (see `test-plan.md`)
- **Model:** Qwen3.5 2B (Q4_K_M), CPU only
- **Engagement:** Lab Test – A4 vulnerable app (**new chat**, only this file attached)
- **File:** `training/sample-lab-docs/vulnerable-app.py` (3 chunks indexed)
- **Mode:** **Code**
- **Question:** "What vulnerabilities are in this application?"
- **Time to first word:** 43 s
- **Time to finish:** 4 min 07 s
- **Screenshots:** `docs/evidence/19-laptop-A4-answer.png` (start), `20-laptop-A4-cut-off.png` (where it was cut off)

## Coverage (against List 3 in the test plan)

| # | Issue | Where | Found? | My notes |
|---|---|---|---|---|
| 1 | Hard-coded DB password and API key | top of file | **No** | Missed, even though the comment says `# Hardcoded database credentials` |
| 2 | MD5 for password hashing | `hash_password()` | **No** | Only mentioned in passing ("the result of the MD5 hash"), not as a problem |
| 3 | SQL injection in registration | `register_user()` | Yes | |
| 4 | SQL injection in login | `login()` | Yes | |
| 5 | No rate limiting / lockout | `login()` | **No** | Missed (the comment says it) |
| 6 | Weak session token | `login()` | **No** | Not mentioned at all, so the "predictable" trap wasn't triggered either way |
| 7 | Admin endpoint has no authorisation | `admin_list_users()` | **No** | Missed. Listed this function as SQL injection instead (wrong) |
| 8 | Password hashes returned in the API | `admin_list_users()` | **No** | Missed (the comment says it) |
| 9 | Command injection | `ping()` | Yes | Good explanation and a correct fix |
| 10 | Insecure deserialisation (`pickle`) | `import_data()` | Yes | Listed twice (#3 and #7) |
| 11 | Path traversal | `get_file()` | Yes | |
| 12 | SSRF | `fetch_url()` | Yes | Good example (AWS metadata address) |
| 13 | Unsafe `yaml.load` | `load_config()` | Yes | |
| 14 | Debug mode on, on all interfaces | `app.run(...)` | Partly | Found, but rated **Informational** (see mistake 6) |

**Coverage: 7.5 / 14 = 54%.**

**Pattern:** it found the well-known "injection / code execution" bugs, and missed everything to do with **passwords, secrets, sessions and access control**, even though the file's comments point most of them out. So the comments didn't help as much as I expected (trap 1).

**CWE numbers:** the lab guide says Code mode should name vulnerabilities by **CWE**. Fortis didn't give **a single CWE number**.

## Framework references

Checked against Fortis's own data in `core/frameworks/`:

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| ISO 27001 **A.8.8** (Technical vulnerabilities) | A.8.8 = Management of technical vulnerabilities | **OK**: real and relevant (title shortened) |
| MITRE **T1053** "(Task Scheduling/Execution)" for command injection | T1053 = Scheduled Task/Job | Real, but **wrong topic**. Command injection fits **T1059** Command and Scripting Interpreter, which is in Fortis's data |
| MITRE **T1054** "(Command & Scripting Interpreter)" | **Not in Fortis's data** | **Wrong ID**: Command and Scripting Interpreter is **T1059** |
| MITRE **T1048** "(RCE via Untrusted Deserialization)" | **Not in Fortis's data** | **Made-up title**: no such technique (to check on attack.mitre.org) |
| MITRE **T1046** "(RCE via Path Traversal)" | **Not in Fortis's data** | **Made-up title**: no such technique (to check on attack.mitre.org) |
| OWASP Top 10 "(Security Misconfigurations)" for pickle, YAML, path traversal and SSRF | Fortis's data uses the 2025 list | **Wrong categories.** Deserialisation = **A08:2025** Software or Data Integrity Failures; path traversal = **A01:2025** Broken Access Control |
| CIS "Control 10: Application Hardening" | CIS-10 = **Malware Defenses** | **Wrong.** Application security is **CIS-16** Application Software Security |
| NIST CSF **PR.AC.1** | Fortis's data uses CSF 2.0 (`PR.AA`, `PR.PS`, …). There is no `PR.AC` | **Old/non-existent ID** (PR.AC was in CSF 1.1) |

**Reference accuracy: 1 out of 8** different references was real, correctly titled and relevant.

## Other mistakes

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | `admin_list_users()` has SQL injection | No: that query has no user input. The real problem there is **no authorisation check** |
| 2 | Path traversal: "before **writing** to the file system… write to `/data/uploads`" | The code only **reads** files (`open(filepath, 'r')`) |
| 3 | Deserialisation "fix": decode to text, check file extensions, then **still call `pickle.loads()`** | **Bad advice:** still unsafe, and the code wouldn't even work (`endswith` can't take a list). The real fix is to not unpickle untrusted data (use JSON) |
| 4 | YAML: `yaml.load()` "parses YAML as Python code" | Overstated: it *can* create Python objects, which is why `yaml.safe_load()` should be used |
| 5 | Deserialisation listed twice (#3 and #7) | Duplicate finding |
| 6 | Debug mode = **Informational** | Too low: `debug=True` with `host='0.0.0.0'` exposes the Flask debugger to the network, which can allow code execution |
| 7 | SQLi example `'; DROP TABLE users; --` | With Python's `sqlite3`, `execute()` only runs one statement, so this example wouldn't work as described (other SQL injection attacks still would) |

## Answer was cut off

The answer stopped in the middle of the path-traversal fix (it ends with just `filepath`), so the YAML, SSRF and debug fixes were never shown.

I found the cause in `engine/llama_engine.py`: `chat_stream()` calls the model with a fixed limit of **2048 tokens** (`_complete(llm, messages, temperature, 2048, stream=True)`). When an answer is longer than that, it's **cut off with no warning** to the user. An analyst might not notice that part of the answer is missing.

## Speed

43 s to the first word (new chat), which is slower than A3 (25 s). This file is bigger (3 chunks) and Code mode may add more instructions. 4 min 07 s to finish, which is the longest so far, and it still didn't finish (cut off).

## What I noticed

- It's good at the "classic" bugs (injection, SSRF, pickle) and gave a **correct fix for command injection**, but it missed **6 of the 14 issues**, all in passwords, secrets, sessions and access control.
- **No CWE numbers** at all, even in Code mode, where the lab guide says to expect them.
- Most MITRE references were **wrong or made up**, even though the right one (T1059) is in Fortis's data.
- One "fix" (pickle) was **still insecure**. That's dangerous if a developer copied it.
- **Long answers get cut off** without warning.

## Ideas for Stage 3

- **Reference checker:** would flag T1054, T1048, T1046 and PR.AC.1 straight away, since they aren't in Fortis's data.
- **Truncation warning:** check if the model stopped because of the length limit and tell the user ("answer was cut off, ask to continue"). The limit could also be raised.
- **Rule-based checks for code:** simple patterns like `pickle.loads(`, `shell=True`, `yaml.load(`, `debug=True` and hard-coded `PASSWORD =` lines would catch several issues reliably.

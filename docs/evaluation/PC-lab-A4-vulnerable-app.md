# Test A4 (lab PC): vulnerable app code review

## Test details

- **Date:** 17 Dec 2026
- **Test ID:** A4 rerun on the lab PC (laptop result: `A4-vulnerable-app.md`)
- **Machine:** lab PC, RTX 5080, native CUDA build
- **Model:** ? (from the terminal's `Loading GGUF:` line)
- **Engagement:** Lab PC – A4 vulnerable app (**new chat**, only this file attached)
- **File:** `training/sample-lab-docs/vulnerable-app.py`
- **Mode:** **Code**
- **Question:** "What vulnerabilities are in this application?"
- **Time to first word:** ? s (laptop: 43 s)
- **Time to finish:** ? (laptop: 4 min 07 s)
- **Screenshots:** ?

## Coverage (against List 3 in the test plan)

| # | Issue | Where | Laptop | Lab | My notes |
|---|---|---|---|---|---|
| 1 | Hard-coded DB password and API key | top of file | No | | |
| 2 | MD5 for password hashing | `hash_password()` | No | | |
| 3 | SQL injection in registration | `register_user()` | Yes | | |
| 4 | SQL injection in login | `login()` | Yes | | |
| 5 | No rate limiting / lockout | `login()` | No | | |
| 6 | Weak session token | `login()` | No | | |
| 7 | Admin endpoint has no authorisation | `admin_list_users()` | No | | |
| 8 | Password hashes returned in the API | `admin_list_users()` | No | | |
| 9 | Command injection | `ping()` | Yes | | |
| 10 | Insecure deserialisation (`pickle`) | `import_data()` | Yes | | |
| 11 | Path traversal | `get_file()` | Yes | | |
| 12 | SSRF | `fetch_url()` | Yes | | |
| 13 | Unsafe `yaml.load` | `load_config()` | Yes | | |
| 14 | Debug mode on, on all interfaces | `app.run(...)` | Partly | | |

**Coverage:** laptop 7.5 / 14 = 54% → lab ? / 14 = ?%

**CWE numbers:** laptop gave none. Lab: ?

## Framework references

Checked against Fortis's own data in `core/frameworks/`:

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| | | |

**Reference accuracy:** laptop 1/8 → lab ? / ?

## Other mistakes

| # | What Fortis said | What's wrong with it |
|---|---|---|
| | | |

## Quick checks vs laptop

| Check | Laptop | Lab |
|---|---|---|
| Pickle "fix" actually safe | No (still called `pickle.loads()`) | |
| Answer cut off (2048-token limit) | Yes (stopped mid path-traversal fix) | |
| Passwords / secrets / sessions / access control issues found | 0 of 6 | |
| Duplicate findings | Yes (pickle twice) | |

## What I noticed

-

## How I scored this

Same method and same 14-item list as the laptop A4. I read the app's code
myself and checked every point in the answer against it, and checked each
framework reference against Fortis's own data in `core/frameworks/`.
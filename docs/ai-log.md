# AI use log (COMP5002 CW2, Fortis)

**AI tool:** Claude (Anthropic), used as a chat assistant throughout.

**How to read this log:** each entry says what I asked for, what the AI did, and what I
did myself, including how I checked the AI's work. Code the AI wrote is declared as
AI-written: I applied it, checked it and tested it.

**Note on November:** I only started keeping this log properly in December. The
November entries were written on 29 Dec from my Git commits (dated, in my own words),
my troubleshooting log (entries 1–6, dated 20–22 Nov), my evidence files, and my notes
from the AI chat. Anything I couldn't confirm is marked.

---

## November 2026: deploying Fortis (Stage 1)

### 20 Nov: planning, prerequisites and the first setup run

**What I asked for:**
- Help planning CW2 from the brief, week by week.
- Help setting up Fortis on my laptop.

**What the AI did:**
- Helped me turn the brief into a weekly plan. 
- Explained the prerequisites. My laptop has no NVIDIA GPU (AMD integrated graphics), so
  Fortis runs on the CPU, and the 2B model tier fits my 16 GB of RAM.
- When `setup.ps1` crashed at line 76, explained the cause: with
  `$ErrorActionPreference = "Stop"`, Windows PowerShell 5.1 treats pip's harmless
  warning on stderr as a fatal error. It pointed out that the script's own `Invoke-Native`
  helper wasn't used on the pip calls.

**What I did:**
- Checked my laptop's specs and saved screenshots **before** setup (commit `8f580d6`).
- Ran setup, and when it broke, saved the error log and a screenshot **before** fixing
  anything (`488cfeb`; troubleshooting entries 1–2).

### 22 Nov: fixing setup, the tests and the model dialog

**What I asked for:** help getting setup and the tests to pass, and with the model
picker when Fortis opened.

**What the AI did:**
- When my first fix didn't work, suggested wrapping **all 6** pip calls in
  `Invoke-Native`, not just the one that failed.
- Explained why the report tests failed on a fresh install (no model yet, so the stub gate
  returns 409), and suggested the `conftest.py` fixture so they don't depend on a model.
- Helped work out why a single test passed on its own but failed in the full run: a test
  leaves a fake model file in `%APPDATA%`. Suggested adding `FORTIS_MODELS_DIR` to the
  test sandbox.
- For the empty model dialog, found the cause in the code: the UI looked for role
  `'general'`, but the backend calls it `'chat'`. 

**What I did:**
- Found that my find-and-replace hadn't applied (checked with `Select-String`) and made
  the 6 edits, checking them with `git diff` (`5ee648c`; entry 3).
- Ran the planted-file experiment that proved the test leak: it passed with the file and
  failed after I deleted it (`9716e6d`; entry 5).
- Applied the test fixes and confirmed **239 passed twice in a row** (`72780ad`).
- Got setup working, with Fortis opening after 4 fixes (`969082a`).
- Noticed the empty "chat" section in the model picker and made and checked the
  1-line fix (`a67e643`; entry 6).

### 23 Nov: first model and evidence

**What I did:**
- Downloaded the Qwen 2B model in Fortis (`b1ead19`).
- Added all the evidence screenshots and linked them in the troubleshooting log (`318d3a8`).

**AI involvement:** none recorded for this day. 

---

## December 2026: evaluating Fortis (Stage 2)

### 3 Dec: baseline tests and checking framework references

**What I asked for:** to verify the NIST/CIS corrections from my baseline test.

**What the AI did:** searched the sources: the IA-5, SC-1 and SC-13 titles were confirmed,
and CIS has only Controls 1–18.

**What I did:**
- Confirmed this by checking the official NIST and CIS pages myself (`09-nist-check-passwords.png`, `10-nist-check-crypto-cm7.png`, `11-cis-check.png`).
- Ran baseline tests 2 and 3: Fortis picked the wrong highest risk, and its wrong
  references were made up by the model (`e79aacc`, `b016505`).

### 4 Dec: title-bar fix, test plan and A3

**What I asked for:** help scoring A3 and checking its references.

**What the AI did:** scored A3 and checked the references against `core/frameworks`.

**What I did:**
- Checked the missed statements against `iam-policy.json`, and confirmed A.8.1 in
  `iso_27001.json`.
- Fixed the title bar saying "no engagement selected" on startup: I added `refreshFiles()`
  in `index.html` (`18cd405`; entry 7).
- Made my first test plan (`1d373e1`) and ran A3 and its follow-up (`dbe8c3b`, `25580f1`).

### 7 Dec: A4 (vulnerable app)

**What I asked for:** to score A4 against my expected list.

**What the AI did:**
- Scored coverage and checked the references against `core/frameworks`.
- Suggested 7 technical mistakes in the answer.
- Found the 2048-token limit in `llama_engine.py`.

**What I did:**
- Verified the truncation, the MITRE (T-) IDs, `admin_list_users` and the OWASP
  categories in the files .
- Tested the sqlite3 claim by running it and checked the debug-mode point against
  the Flask docs.

### 15–17 Dec: lab PC (GPU)

**What I asked for:** help setting up Fortis on a university AI lab PC (RTX 5080), after
my lecturer arranged remote access.

**What the AI did:**
- Helped me set up Python on a PC without admin rights, and check that files survive
  logging out.
- Helped diagnose the failed GPU build: CUDA 13.0 on the PC vs wheels built for CUDA 12.4,
  then the illegal-instruction crash (no AVX-512 on this CPU), then CUDA 13.0 needing the
  VS 2022 compiler.
- Gave the commands for the native CUDA build and a fair GPU vs CPU benchmark
  (warm-up + repeated runs).

**What I did:**
- Ran every step on the lab PC, tested fixes in a separate test venv first, and kept build
  logs (`495e50a`, `fc77d41`; lab entries L1–L6).
- Noticed that my first benchmark wrongly showed the GPU as slower, because it included
  start-up time, and redid it fairly (GPU about 183 tokens/s vs CPU 17.7, about 10×).
- Organised the lab evidence (`f128a98`).

**[check: the emails to Dr. Chin and about the limitations. If the AI helped draft them,
note it here or in a separate entry.]**

### 18 Dec: model dialog didn't detect the 4B model

**What I did:** found that the 4B showed "will download" even though the engine log said
it was loaded. The cause was `all(...)` instead of `any(...)` in `model_manager.py`. I made
the 1-line fix and checked it, and the tests still passed (entry 8).


---

## December 2026: enhancing Fortis (Stage 3)

### 18–21 Dec: Stage 3 code

The AI wrote the code for framework routing, titles in the context, the answer health
check, the reference checker and the security fixes, along with their tests. I applied
each change, checked `git diff`, ran the tests, and checked the results on the lab PC.
My own checking found a case the reference checker missed (A03:2025 written
inside the same brackets), which was then fixed. I also checked the Git history before
changing the link code, to see whether it was deliberate.

### 21 Dec: security fixes (links, CORS, text selection)

**What I asked for:** help with three problems I found while testing the reference
checker: source links did nothing, I couldn't select text in the app, and I asked
whether my changes were safe.

**What the AI did:**
- Explained that the link path was wrong (`/open-external` vs `/api/open-external`) and
  that pywebview disables text selection by default.
- Pointed out the wildcard CORS in `core/main.py` and gave me a `curl` command to test it.
- Wrote the fixes:
  - removed the CORS middleware
  - fixed the link path
  - limited external links to trusted framework sites
  - enabled text selection
- Wrote `test_security_fixes.py` (14 tests).

**What I did:**
- Found the link and text-selection problems while using the app.
- Asked whether the fixes had security measures, because I didn't want to make Fortis
  easier to attack.
- Ran the `curl` check before and after, including other origins I chose
  (`41-cors-wildcard-before.png`, `42-cors-wildcard-after.png`).
- Clicked the links to check they opened the official MITRE/CWE pages.
- Applied the code and ran the tests.

### 23–24 Dec: evaluation harness and first checker cycle

**What I asked for:** a way to test Fortis automatically and repeatably, because the
brief's Table 9 lists an evaluation harness, and my results so far were single manual runs.

**What the AI did:**
- Wrote `evaluation/harness.py`, `evaluation/tests.json`, `evaluation/export_answers.py`,
  `evaluation/rescore_answers.py` and `test_harness.py`.
- After I checked the answers, wrote the checker fixes (descriptions read as titles,
  HIPAA sub-paragraphs, OWASP 2021→2025 mapping, bare OWASP IDs), with 11 regression
  tests built from real lines in my answers.
- Wrote `reference-checker-iteration.md` from my findings.

**What I did:**
- Asked how I'd know the harness was reliable, and compared its score with my own
  manual score of A4 (68% vs 79% harness, then 71% after the MD5 rule fix).
- Ran the harness on the lab GPU (3 runs, features off and on).
- **Read and checked all 18 answers.** That's how the checker bugs were found:
  for example, a correct ISO reference flagged as wrong, a missed command injection,
  and a harness false negative for SQL injection.
- Marked all 13 suggested corrections right or wrong.
- Applied the fixes, re-ran the tests (323) and the re-check, and checked that my
  output matched.

### 26 Dec (morning): second checker cycle and original dataset

**What I asked for:**
- A second test → fix → re-test cycle, because I didn't want the engineering to be a
  one-off test.
- An original dataset for Table 9.

**What the AI did:**
- Marked the new suggested corrections with me (7 of 11 right) and fixed two small
  checker bugs (bold titles, "include").
- Wrote `evaluation/dataset/cerber-incident-report.md` from **my CW1 report**, and the
  README with the answer key.
- Wrote tests C1–C4 and new harness scoring (IOC precision/recall, wrong claims).
- When C1 crashed, found the report-detector bug and fixed `core/report_intent.py` and
  the UI check.
- After I sent the dataset answers, found the missing T1189, the self-check "correcting"
  right IDs, and its own harness bug (NIST IDs counted as domains). Wrote those fixes,
  the tests and `dataset-results.md`.

**What I did:**
- Chose to do the extra cycle and to base the dataset on my CW1 work.
- **Checked that the incident report matches my CW1 analysis** (facts, IOCs, and what
  was observed vs inferred, following my CW1 feedback).
- Ran all the harness runs on the lab GPU and sent the answers.
- Noticed when only some files had been replaced (333 tests instead of 336) and fixed it
  before committing.

### 26 Dec (evening): document-based retrieval and the loop fix

**What I asked for:** to find out why adding T1189 hadn't changed anything.

**What the AI did:**
- Suspected that framework retrieval only searched with the question.
- Wrote `retrieval-check-c1.py` to test that, then extended it to compare five
  strategies on the real files.
- Built the best one (`core/document_retrieval.py`, 7 tests).
- Found the sentence loop in a C2 answer and wrote `find_repeated_sentence()` (5 tests),
  checking it against all my saved answers.
- **Corrected its own earlier mistake:** it had written that retrieval offered
  T1190/T1566, but the check showed retrieval offered no techniques at all. It fixed
  entry 14 and `dataset-results.md`.
- Drafted troubleshooting entries 9–17 and the new sections of `stage3-results.md`.

**What I did:**
- Ran the retrieval checks on the lab PC and sent the outputs (C1 and A4, each strategy).
- Ran the full re-test (36 answers) and sent the answers.
- Applied all the files and checked each one landed (`Select-String` checks, 348 tests).
- Checked the documentation, including entry 9's date and the screenshot names.

### 28 Dec: CI (GitHub Actions)

**What I asked for:** CI/CD testing from Table 9, after asking how long it would take
compared with CVE enrichment.

**What the AI did:**
- Worked out which packages the tests really need and wrote `requirements-ci.txt`.
- Tested it in a fresh environment first, which showed that forcing the stub engine
  breaks 10 report tests.
- Wrote `.github/workflows/tests.yml` with read-only permissions.

**What I did:**
- Set up the folders. I first put `tests.yml` in the wrong place and created `workflows`
  as a file instead of a folder, found that from the explorer icons, and fixed it.
- Pushed the workflow and watched the first run on GitHub (passed, 348 tests, 1 min 6 s).
- Took the screenshot (`44-ci-green-run.png`).

### 28 Dec: CVE enrichment (CISA KEV)

**What I asked for:** how long CVE enrichment would take, then to try it if possible.

**What the AI did:**
- Compared the CVEs from my dataset answers with the KEV list before building anything,
  which showed CVE-2017-11882 is an Office flaw and the other invented ones aren't listed.
- Proposed enrichment plus grounding (was the CVE in my documents?) and kept it offline.
- Wrote `scripts/update_kev.py`, the CVE checks in `core/reference_checker.py`, the chat
  wiring and 10 tests.
- Re-checked my saved answers offline (7 of 7 invented CVEs marked "not in your documents").
- Wrote section 12 of `stage3-results.md`.

**What I did:**
- **Downloaded the KEV catalog from cisa.gov** (the AI's workspace can't reach that
  site) and sent it.
- Applied the files, ran the tests (358) and saved the re-check as evidence.

### 28–29 Dec: confirming the results with 5 runs

**What I asked for:** whether 1–2 tests are enough to justify a conclusion, and how to
know when something is confirmed.

**What the AI did:** explained the difference between one-off proofs (bugs, deterministic
code) and claims about the model's answers, which need repeats, and suggested 5 runs for my
two main results.

**What I did:** ran C1 and A4 five times, off vs on. C1 scored 83% in all 5 runs (vs about
30% off), and A4 87% vs 44%.

---

## How I checked the AI's work overall

- Every number in my docs comes from a test, harness run or check I ran, on my
  laptop or the lab PC.
- I saved evidence **before** fixing things (setup logs, screenshots), so before/after
  comparisons are real.
- I checked framework references against the official sources and Fortis's own data, not
  just the AI's word.
- I didn't accept the harness's scores without checking answers. That found
  three bugs in code the AI had written (the checker, the harness's MD5 rule, and the IOC
  extractor).
- When the AI was wrong (for example "T1190/T1566 came from retrieval", or a test count
  of 349), the mistake was found by checking and is corrected in the docs, not hidden.
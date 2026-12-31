# Troubleshooting log

| # | Date | What I did | Error (exact text) | Cause | Fix | Evidence |
|---|------|-----------|--------------------|-------|-----|----------|
| 1 | 20 Nov 2026 | Checked prerequisites | `nvidia-smi` not recognised | No NVIDIA GPU (AMD Radeon integrated graphics) | None needed: Fortis falls back to CPU inference; 2B tier chosen to fit 16 GB RAM | `01-laptop-ram-16gb.png`, `02-laptop-disk-space.png` |
| 2 | 20 Nov 2026 | Ran `setup.ps1` (run 1) | `WARNING: Skipping llama_cpp_python as it is not installed.` → `NativeCommandError` at setup.ps1:76; script stopped | `$ErrorActionPreference = "Stop"` + Windows PowerShell 5.1 treats pip's stderr warning as a terminating error. The script's own `Invoke-Native` helper (used on line 71) was not used on the pip calls | Wrapped the pip calls in `Invoke-Native { ... }` | `setup-run-1.txt`, `03-setup-crash-line76.png`, `04-setup-line76-code.png` |
| 3 | 22 Nov 2026 | Reran setup after fix #2 (run 2) | Same error at line 76 | My find-and-replace had not applied (file unchanged, confirmed with `Select-String`) | Edited by hand and wrapped all 6 pip calls (lines 76, 82, 89, 95, 101, 117), not just the one that failed, to fix the whole class of bug. Checked with `git diff` (6 lines changed) | `setup-run-2.txt`, fix commit diff |
| 4 | 22 Nov 2026 | Setup run 3 | Engine installed OK (CPU), but self-tests: `10 failed, 229 passed`, all report tests; `assert 409 == 400` | Report tests assumed an AI model was installed. On a fresh install the stub gate returns 409. Setup runs the tests before any model can be downloaded, so setup could never pass on a new machine | Added an autouse fixture in `desktop/tests/conftest.py` so report tests don't depend on a model being present (stub-gate tests still switch it on themselves) | `setup-run-3.txt`, `test-failure-detail.txt` |
| 5 | 22 Nov 2026 | Ran a single failing test on its own | It passed (a false pass) | Test pollution: `test_tiers_roles.py` writes a fake model selection to the real `%APPDATA%\Fortis\models\active_model.json` and never cleans up. Proved by experiment: passed with the file, failed with `assert 409 == 400` after deleting it | Added `FORTIS_MODELS_DIR` to the temp test sandbox in `conftest.py`. Verified: 239 passed twice in a row and `Test-Path` returned False | `05-test-pollution-experiment.png`, `tests-after-fix.txt` |
| 6 | 22 Nov 2026 | Opened the Model dialog | "CHAT & ANALYSIS, No tiers available for this role"; the 0.8B tier did not appear anywhere, even though Fortis suggested 2b | `server/static/index.html` line 835 filtered on role `'general'`, but the backend (`engine/model_manager.py`) tags tiers `'chat'`. Likely confused with the chat box's "General" analyst mode | Changed `'general'` to `'chat'` (1-line fix, checked with `git diff`) | `06-model-dialog-no-tiers.png`, `07-model-dialog-fixed.png` |
| 7 | 4 Dec 2026 | Started Fortis with an existing engagement | Title bar said "No engagement selected" even though one was selected | In `server/static/index.html`, `loadEngagements()` drew the engagement list but never refreshed the selected engagement's details on startup | Added `await refreshFiles();` after `renderEngagements();` (checked with `git diff`) | `15-title-bar-bug.png`, `16-title-bar-fixed.png` |
| 8 | 18 Dec 2026 | Opened the Model dialog on the lab PC after downloading Qwen3.5 4B | 4B still said "will download from Hugging Face" and no model was marked "active", even though the engine log showed `Loading GGUF: Qwen3.5-4B-Q4_K_M.gguf` | `tier_status()` in `engine/model_manager.py` used `all(...)` on the tier's match list `["-4b", "_4b"]`, so a file name had to contain **both** `-4b` and `_4b`. The real file only has `-4b`. "Active" is only checked for downloaded tiers, so it couldn't show either. Also affects the 2B (`["-2b", "_2b"]`). `current_tier()` in the same file already used `any(...)` | Changed `all` to `any` (1-line fix, checked with `git diff`). 239 tests still pass; 4B now shows "downloaded ✓" and "active" | `31-lab-model-dialog-4b-not-detected.png`, `32-lab-model-dialog-4b-fixed.png` |
| 9 | 19–23 Dec 2026 | Added Stage 3 files (`core/framework_router.py`, then `evaluation/harness.py`) | 70 tests failed with import errors; later the harness exited silently with no output | The files had been created but the code wasn't saved: both were 0 bytes (checked with `Get-Item ... \| Select Length`) | Pasted the full code again and saved. Now I check file sizes before running anything new | `pytest` output before and after |
| 10 | 21 Dec 2026 | Clicked a framework link and tried to copy text in the Fortis desktop window | Links did nothing; text couldn't be selected | `desktop/app.py` called `/open-external`, but the route is `/api/open-external`. pywebview disables text selection by default | Fixed the path and turned on `text_select`. While there, limited external links to trusted framework sites (https only, exact host match), so a link in an answer can't open an arbitrary site | `git diff`, `test_security_fixes.py` |
| 11 | 21 Dec 2026 | Checked the local API's CORS headers with `curl` | `access-control-allow-origin: *` on every response | `core/main.py` used `CORSMiddleware(allow_origins=["*"])`, so any website open in my browser could call Fortis's API on localhost and read the answers | Removed the middleware (the desktop window loads the page from the same origin, so it isn't needed). `curl` now shows no CORS header | `41-cors-wildcard-before.png`, `42-cors-wildcard-after.png` |
| 12 | 24 Dec 2026 | Checked the 18 harness answers by hand | Reference checker flagged correct references (e.g. "A.8.8: The presence of these vulnerabilities…" as a wrong title); self-check suggested wrong OWASP IDs | Sentences after an ID were read as titles; `164.308(a)(2)(ii)` was read as the title "ii"; the model picked the wrong 2025 ID for OWASP 2021 references (2 of 2); bare "A02" was always treated as 2025, even in 2021 answers | Descriptions are no longer compared with titles; HIPAA sub-paragraphs read as one reference; fixed OWASP 2021→2025 mapping instead of the model; bare IDs follow the answer's edition. Re-checked the same answers with `rescore_answers.py`; a second cycle on 26 Dec fixed bold titles and "include" | `reference-checker-iteration.md` |
| 13 | 26 Dec 2026 | Ran my original dataset in the harness (C1) | `HTTP Error 400: Bad Request` after Fortis started "analysing" | `detect_report_request` fired whenever "give/write/make…" and "report" appeared anywhere, so "…the evidence **from the report**" counted as a request to make a Word report | The action word must now be at most 7 words before the deliverable, and "report" after from/in/of/according to counts as a source, not a request (`core/report_intent.py`, same rule in `server/static/index.html`). The original report tests still pass | `test_chat_report_export.py`, `dataset-results.md` |
| 14 | 26 Dec 2026 | Checked the C1/C2 answers by hand | Answers used T1190/T1566 for a drive-by; the self-check "corrected" a right T1189 into T1190 (3 times) | T1189 Drive-by Compromise wasn't in Fortis's ATT&CK data (the T1190/T1566 picks came from the model's memory, see 16), and the self-check couldn't keep a cited ID even when only its title was wrong. Also, new data entries never reached an already seeded install | Added T1189 to `mitre_attack.json`; `vectorstore.py` now adds new entries to existing installs (never mixed with a loaded official document); the self-check can now say "Keep T1189, but its title is…" | `dataset-results.md` |
| 15 | 26 Dec 2026 | Checked the harness's IOC precision for C2 by hand | Every run seemed to list made-up domains `de.ae`, `de.cm`, `pr.ac` | My IOC extractor read NIST CSF IDs (DE.AE, PR.AC) as domains, because .ae/.cm/.ac are real country domains | Excluded NIST CSF IDs. Real result: no made-up indicators in any of the 6 runs | `test_harness.py`, `dataset-results.md` |
| 16 | 26 Dec 2026 | Re-ran C1/C2 after adding T1189 | No error, but exactly the same scores as before, so T1189 never reached the model | Framework entries were chosen by searching with the question alone. For C1 that returned 4 ATT&CK tactics and no techniques; for A4 it returned T1203/A.8.8/T1053/TA0002, exactly what every A4 answer cited. Proved with `retrieval-check-c1.py` | Compared 5 strategies without running the model; chose "one search per document paragraph, ATT&CK tactics skipped" (C1: 0/6 → 5/6 expected techniques given to the model; A4: 0/4 → 6/8 relevant). New `core/document_retrieval.py` with an on/off switch | `retrieval-check-c1.py` output, `test_document_retrieval.py`, `dataset-results.md` §6 |
| 17 | 26 Dec 2026 | Full harness re-test after the retrieval change | C2 on, run 1 scored 22%: the answer repeated "It is T1078.003 is not the right technique…" for 28 s, and auto-continue carried on with the loop | The loop check only caught short patterns (≤20 characters) repeated 25 times in a row; a repeated *sentence* with other text between copies got through (also seen in C1 off earlier that day) | Added `find_repeated_sentence()` (one sentence ≥30 characters seen 6+ times in the last 3,000 characters), checked every 40 tokens; loops are never auto-continued. Tested on ~70 saved real answers: flags only the 2 loops | `test_answer_health.py`, `dataset-results.md` §8 |

## Lab PC session (15–16 Dec 2026)

After my meeting with my lecturer I got remote access to one of the AI lab PCs
(RTX 5080, 16 GB VRAM) so I could test bigger models than my laptop can run.

### L1 – Python not installed on the lab PC
**Problem:** `python --version` and `py --version` both said not found.
**Cause:** Lab PCs don't come with Python, and I don't have admin rights.
**Fix:** Installed Python per-user from python.org (no admin needed).

### L2 – Installed the wrong Python version
**Problem:** I accidentally installed Python 3.14.0 first.
**Why it matters:** My laptop uses 3.13.0, and I want both machines the same so
results are comparable and packages behave the same.
**Fix:** Uninstalled 3.14.0 and installed 3.13.0. The newest 3.13 release
(3.13.18) only had source code, no Windows installer, so I picked 3.13.0 to
match my laptop exactly.

### L3 – Checking my files survive logging out
**Problem:** Some lab PCs wipe user files at logout, which would mean
reinstalling everything every session.
**Test:** Made a test folder, checked it with `Test-Path`, logged out and back in,
then checked again. My first check said `False` because I had forgotten to run
`mkdir` first. After redoing it properly it was `True` before and after logout,
and `python --version` still showed 3.13.0.
**Result:** User installs persist, so I only need to set up once.

### L4 – GPU build failed silently, Fortis fell back to CPU
**Problem:** `setup.ps1` said the CUDA version of llama-cpp-python failed to
install and fell back to CPU (see `lab-setup-run-1.txt`). Tests still passed
(239), so it would have been easy to miss that the GPU wasn't being used at all.
Fortis's Model dialog also says "GPU detected but CUDA engine not installed —
re-run setup" (`21-lab-model-dialog-cuda-missing.png`), but re-running setup can't fix this, because it fails the
same way every time.
**Why I couldn't see the reason:** setup runs pip with `--quiet`, which hides
the actual error.
**What I checked:**
1. `pip download` from the cu124 index worked (wheel 0.3.37, ~594 MB), so the
   download itself was fine.
2. `nvcc --version` showed the lab PC has **CUDA 13.0**, but the wheel is
   built for **CUDA 12.4**.
3. In a separate test venv (`cudatest`), `import llama_cpp` failed with
   "Could not find module ...llama.dll (or one of its dependencies)",
   which means it was missing the CUDA 12 DLLs.
**Fix (tested in cudatest only):** Installed the CUDA 12 runtime as pip packages
(`nvidia-cuda-runtime-cu12` 12.4.127 and `nvidia-cublas-cu12` 12.4.5.8) and
added their `bin` folders to PATH. After that the import worked, it found the
RTX 5080 (compute capability 12.0) and GPU offload was True.
**Outcome:** This turned out to be a dead end. The import worked, but running a
model crashed (see L5), so I didn't put this fix into Fortis.

### L5 – Both prebuilt engine builds crash on the lab PC's CPU
**Problem:** Loading the 4B model crashed with `Windows Error 0xc000001d`
(illegal instruction) in the CUDA build, even with 0 GPU layers (33a), and the
normal CPU build Fortis installs (0.3.38) crashed too (33b).
**Why setup didn't catch it:** setup only checks `import llama_cpp` works,
and the 239 tests never load a real model, so everything said "ready".
**My first guess was wrong:** I thought only the CUDA build was broken, but
testing the CPU build disproved that.
**Cause:** Compiling llama-cpp-python on the lab PC (`GGML_NATIVE=ON`) ran
its own CPU check: `HAS_AVX2 - Success`, `HAS_AVX512 - Failed` (see
`build-gpu-log.txt`). Intel's spec page for the Core Ultra 7 265 doesn't list
AVX-512 either. So the prebuilt wheels are most likely built expecting AVX-512,
which this CPU doesn't have.
**Fix:** A build compiled on this machine runs the same model fine (`22-lab-native-build-works.png`).

### L6 – GPU build: CUDA 13.0 doesn't work with Visual Studio 2026
**Problem:** Building with CUDA failed: "unsupported Microsoft Visual Studio
version! Only the versions between 2019 and 2022 are supported". With
`-allow-unsupported-compiler` NVIDIA's compiler crashed instead
(`cudafe++ ... ACCESS_VIOLATION`) (see `build-gpu-log.txt`).
**Fix:** The lab PC also has VS 2022. Using its compiler (19.44) the CUDA
build worked in about 3 minutes (see `build-gpu-log-2.txt`).
**Result:** GPU offload works on the RTX 5080. Fair test (warm-up + 3 runs,
temperature 0, 4B model): GPU ≈ 183 tokens/s vs CPU ≈ 17.7 tokens/s, about
10× faster (`23-lab-gpu-vs-cpu-benchmark.png`). My first quick test showed the GPU as slower because it
included one-off GPU start-up time, so I added a warm-up run and repeated runs.
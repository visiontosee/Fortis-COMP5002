# Troubleshooting log

| # | Date | What I did | Error (exact text) | Cause | Fix | Evidence |
|---|------|-----------|--------------------|-------|-----|----------|
| 1 | 20 Nov 2026 | Checked prerequisites | `nvidia-smi` not recognised | No NVIDIA GPU (AMD Radeon integrated graphics) | None needed: Fortis falls back to CPU inference; 2B tier chosen to fit 16 GB RAM | `01-ram-16gb.png`, `02-disk-space.png` |
| 2 | 20 Nov 2026 | Ran `setup.ps1` (run 1) | `WARNING: Skipping llama_cpp_python as it is not installed.` → `NativeCommandError` at setup.ps1:76; script stopped | `$ErrorActionPreference = "Stop"` + Windows PowerShell 5.1 treats pip's stderr warning as a terminating error. The script's own `Invoke-Native` helper (used on line 71) was not used on the pip calls | Wrapped the pip calls in `Invoke-Native { ... }` | `setup-run-1.txt`, `03-setup-crash-line76.png`, `04-setup-line76-before.png` |
| 3 | 22 Nov 2026 | Reran setup after fix #2 (run 2) | Same error at line 76 | My find-and-replace had not applied (file unchanged, confirmed with `Select-String`) | Edited by hand and wrapped all 6 pip calls (lines 76, 82, 89, 95, 101, 117), not just the one that failed, to fix the whole class of bug. Checked with `git diff` (6 lines changed) | `setup-run-2.txt`, fix commit diff |
| 4 | 22 Nov 2026 | Setup run 3 | Engine installed OK (CPU), but self-tests: `10 failed, 229 passed`, all report tests; `assert 409 == 400` | Report tests assumed an AI model was installed. On a fresh install the stub gate returns 409. Setup runs the tests before any model can be downloaded, so setup could never pass on a new machine | Added an autouse fixture in `desktop/tests/conftest.py` so report tests don't depend on a model being present (stub-gate tests still switch it on themselves) | `setup-run-3.txt`, `test-failure-detail.txt` |
| 5 | 22 Nov 2026 | Ran a single failing test on its own | It passed (a false pass) | Test pollution: `test_tiers_roles.py` writes a fake model selection to the real `%APPDATA%\Fortis\models\active_model.json` and never cleans up. Proved by experiment: passed with the file, failed with `assert 409 == 400` after deleting it | Added `FORTIS_MODELS_DIR` to the temp test sandbox in `conftest.py`. Verified: 239 passed twice in a row and `Test-Path` returned False | `08-planted-file-experiment.png`, `tests-after-fix.txt`, `10-tests-after-fix.png` |
| 6 | 22 Nov 2026 | Opened the Model dialog | "CHAT & ANALYSIS, No tiers available for this role"; the 0.8B tier did not appear anywhere, even though Fortis suggested 2b | `server/static/index.html` line 835 filtered on role `'general'`, but the backend (`engine/model_manager.py`) tags tiers `'chat'`. Likely confused with the chat box's "General" analyst mode | Changed `'general'` to `'chat'` (1-line fix, checked with `git diff`) | `12-model-dialog-chat-empty.png`, `13-model-dialog-fixed.png` |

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
install and fell back to CPU (31). Tests still passed (239), so it would have
been easy to miss that the GPU wasn't being used at all.
**Why I couldn't see the reason:** setup runs pip with `--quiet`, which hides
the actual error.
**What I checked:**
1. `pip download` from the cu124 index worked (wheel 0.3.37, ~594 MB), so the
   download itself was fine.
2. `nvcc --version` showed the lab PC has **CUDA 13.0** (33), but the wheel is
   built for **CUDA 12.4**.
3. In a separate test venv (`cudatest`), `import llama_cpp` failed with
   "Could not find module ...llama.dll (or one of its dependencies)" (34),
   which means it was missing the CUDA 12 DLLs.
**Fix (tested in cudatest only):** Installed the CUDA 12 runtime as pip packages
(`nvidia-cuda-runtime-cu12` 12.4.127 and `nvidia-cublas-cu12` 12.4.5.8) and
added their `bin` folders to PATH. After that the import worked, it found the
RTX 5080 (compute capability 12.0) and GPU offload was True (35).
**Still to do:** (a) check a real model actually runs on the GPU, since the 5080
is newer than CUDA 12.4; (b) put the fix into `setup.ps1` / the engine so
Fortis uses it automatically.
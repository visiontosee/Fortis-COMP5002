<img width="410" height="153" alt="ChatGPT Image Sep 21, 2026, 07_58_18 AM" src="https://github.com/user-attachments/assets/8c417fd3-1622-4879-a2e4-f0bfe9040d3e" />



# AI Cybersecurity Advisor — Desktop (Fortis)

A fully local cybersecurity advisory **desktop app**. Upload any document
(policy, config, code, log, architecture doc) and get a structured security
analysis grounded in NIST CSF / OWASP Top 10 / CIS Controls, downloadable as
DOCX, PPTX, or PDF.

No Docker. No cloud APIs. One script, one window. All data stays on the
machine (`%APPDATA%\Fortis` on Windows, `~/.local/share/Fortis` elsewhere) —
models, vector store, uploads, reports, engagement store, and chat history.

## My COMP5002 CW2 work

This is my fork of [kenobicjj/Fortis](https://github.com/kenobicjj/Fortis) for
COMP5002 CW2. I deployed it (Stage 1), tested it on a laptop and a lab PC (Stage 2),
and improved it based on what the tests showed (Stage 3).

- **Report:** `report.pdf` (added at submission)
- **Demo video:** link added at submission
- **Start here for the evidence:** [`docs/README.md`](docs/README.md)

### What I changed (Stage 3)

| Change | Main files | Result (details in `docs/evaluation/stage3-results.md`) |
|---|---|---|
| Framework-aware retrieval + titles in the context | `core/framework_router.py`, `core/rag.py` | B1 OWASP precision 0% → 100% |
| Document-based framework retrieval | `core/document_retrieval.py` | C1 ATT&CK coverage 30% → 83%, A4 44% → 87% (5 runs each) |
| Answer health check (cut-offs, loops) | `core/answer_health.py` | Cut-offs are flagged and continued; repeating loops are stopped |
| Reference checker (ATT&CK, CWE, OWASP, NIST, CIS…) | `core/reference_checker.py` | Made-up or wrong references are flagged under each answer |
| Self-check (check → fix → re-check) | `core/self_check.py` | Suggested corrections, 7 of 11 right; shown as suggestions only |
| CVE enrichment and grounding (offline CISA KEV copy) | `core/cve/`, `scripts/update_kev.py` | 7 of 7 invented CVEs flagged |
| Evaluation harness | `evaluation/` | Repeatable off-vs-on runs with saved results |
| Original dataset (from my CW1 Cerber analysis) | `evaluation/dataset/` | Tests C1–C4 |
| CI | `.github/workflows/tests.yml` | 358 tests run on every push |
| Security and bug fixes | see `docs/troubleshooting-log.md` | e.g. CORS wildcard removed, setup and model dialog fixes |

The main Stage 3 features can be switched off in settings, so the harness can compare off and on.

### Running the tests and the harness

```powershell
# All tests (no model or GPU needed; the same as CI)
.\.venv\Scripts\python.exe -m pytest desktop/tests -q

# Harness: each test 3 times, Stage 3 features off then on (needs a downloaded model)
.\.venv\Scripts\python.exe -m evaluation.harness --runs 3 --compare
```

Results are saved in `docs/evaluation/harness-results/`. More options are in
`docs/evaluation/harness.md`.

Everything below this point is the original Fortis README, apart from the repo layout,
which I updated.

## Quick start

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File setup.ps1
```
```bash
# macOS / Linux
bash setup.sh
```

Then in the app: **⚙ Model** → pick a tier (a suggestion is pre-marked for
your hardware; the ~3.4 GB download happens once) → **+ New engagement** →
attach a document (📎) → chat.

## Model tiers (Qwen3.5, llama.cpp GGUF, auto-suggested by hardware)

| Tier | Size | Runs on |
|---|---|---|
| 0.8B | ~1.0 GB | anything |
| 2B | ~2.7 GB | 8 GB RAM |
| 4B *(default)* | ~3.4 GB | 4 GB+ VRAM or 16 GB RAM |
| 9B | ~6.6 GB | 8 GB+ VRAM |

## RAG modes

Retrieval quality is tiered via `RAG_LEVEL` (see `.env.example`):

- **basic** — dense embeddings only (the original behavior).
- **standard** *(default)* — adds hybrid BM25+RRF keyword retrieval, chunk
  enrichment headers, and heuristic query condensation. Pure Python, no
  model — runs on any hardware.
- **full** — adds LLM query condensation and cross-encoder reranking;
  reranking auto-disables below 8 GB RAM.

## Architecture

```
┌──────────────────────────────────────────────┐
│ desktop/app.py    pywebview native window    │
│   └── server/app.py   FastAPI (127.0.0.1)    │
│         ├── /api/*      UI: model mgmt, etc. │
│         ├── core routers: engagements,       │
│         │   upload, chat, report             │
│         └── server/static  chat UI           │
├──────────────────────────────────────────────┤
│ engine/  llama.cpp GGUF runtime              │
│          model tiers + download manager      │
│          hardware detection                  │
├──────────────────────────────────────────────┤
│ core/    ingestion · ChromaDB · embeddings   │
│          RAG + persona · map-reduce analysis │
│          DOCX/PPTX/PDF renderers · SQLite    │
│          (engagements + chat history)        │
└──────────────────────────────────────────────┘
```

- `core/` is the battle-tested RAG backend, reused as a library (same API,
  same report schema, same offline test suite - run with 'python -m pytest desktop/tests/'.
- `engine/` replaces Ollama with in-process llama.cpp; models are Qwen3.5
  Q4_K_M GGUFs pulled from Hugging Face with resume support.
- `server/` adds the UI-facing API (model picker, slash commands) and the
  chat interface (streaming, markdown tables, engagement sidebar, report
  generation from chat).

## Engagements

Documents, chat grounding, chat history, and reports are scoped to a
persistent **engagement** (a client + a piece of work). Create/switch/close
them with sidebar buttons or slash commands (`/new-engagement Client ::
Name`, `/engagements`, `/use <id>`, `/whoami`, `/close-engagement`,
`/report [docx|pptx|pdf]`).

Everything survives restarts — including the conversation: chat turns are
stored per engagement (newest 500) and restored automatically when you
reopen the app or switch back. **Clear chat** (top bar) deletes the saved
transcript for the active engagement; uploaded documents and reports are
kept. Asking for a report in chat ("generate a pdf report") generates the
real file into the reports folder and replies with a download link.

## Headless / server mode

```bash
python -m server.app --port 8757     # same UI at http://127.0.0.1:8757
```

## What this is / isn't

- IS: a document- and config-review advisor that maps findings to
  recognized frameworks and produces consultant-style deliverables.
- ISN'T: a malware sandbox, network scanner, or PCAP deep-inspection tool.
  The persona says so if asked.

Privacy: everything — models, documents, chat history, reports — stays in
`%APPDATA%\Fortis` (or `~/.local/share/Fortis`). Nothing is sent anywhere;
there are no telemetry or cloud calls.

## Repo layout

```
Fortis-COMP5002/
├── setup.ps1 / setup.sh       # one-command setup + launch
├── core/                      # RAG backend: ingestion, Chroma, RAG, reports,
│   │                          # report intent, engagement/chat store
│   │                          # + my Stage 3 modules (router, document retrieval,
│   │                          #   answer health, reference checker, self-check)
│   ├── frameworks/            # NIST/OWASP/CIS/ATT&CK/… seed corpus + PDF loader
│   ├── cve/                   # offline CISA KEV copy (my CVE check)
│   ├── reports/               # docx/pptx/pdf renderers + schema
│   └── routers/               # API routes (chat, upload, report, …)
├── engine/                    # llama.cpp runtime, GGUF tiers, hw detection
├── server/                    # FastAPI app, UI API, static chat UI
├── desktop/app.py             # pywebview launcher
├── desktop/tests/             # offline test suite (no GPU/network), run by CI
├── evaluation/                # my harness, test definitions, dataset
├── scripts/                   # update_kev.py (refreshes the KEV copy)
├── docs/                      # my evidence: logs, results, screenshots
├── .github/workflows/         # CI: runs the tests on every push
└── training/                  # workshop guides + lab docs (sample test files)
```
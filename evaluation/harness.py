"""Evaluation harness (Stage 3 engineering enhancement: benchmark automation).

Why: my Stage 2 tests were run by hand (type the question, time it with a
stopwatch, screenshot, score from the screenshots). That was slow, and the
same model can give quite different answers from run to run (A3 2B: one run
looped, one completed), so one run per test wasn't enough.

What this does:
- starts its own copy of the Fortis server on port 8799 (so it never clashes
  with a Fortis window that is open) using a TEMPORARY data folder, so my real
  engagements aren't touched, but my downloaded models are used;
- for each test in evaluation/tests.json: creates an engagement, uploads the
  test file, asks the exact question from my test plan over real HTTP (like
  the app does) and times the first word and the whole answer;
- saves every answer as text and scores what can be scored automatically:
  coverage (keywords per expected issue), whether the worst issue came first,
  citation accuracy (core/reference_checker.py), OWASP precision/recall (B1),
  and for my original dataset (C1-C4, evaluation/dataset/): IOC precision/recall
  (made-up indicators) and wrong claims such as an unsupported ATT&CK technique,
  and whether the answer was cut off / continued / looped;
- can repeat each test (--runs) and run it with my Stage 3 features switched
  off and on (--compare), on the same machine, model and day.

The keyword scoring is cruder than my manual scoring (it can't tell "found"
from "mentioned in passing"), so my manual scores stay the reference; see
--score-file for checking the automatic scores against a manually scored answer.

Usage (from the repo folder):
  .venv\\Scripts\\python.exe -m evaluation.harness --tests A3 A4 B1 --runs 3
  .venv\\Scripts\\python.exe -m evaluation.harness --tests A3 --runs 3 --compare
  .venv\\Scripts\\python.exe -m evaluation.harness --tests C1 C2 C3 C4 --runs 3 --compare
  .venv\\Scripts\\python.exe -m evaluation.harness --score-file answer.txt --test A4
"""
import argparse
import codecs
import datetime
import json
import os
import re
import statistics
import sys
import tempfile
import threading
import time
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_FILE = os.path.join(ROOT, "evaluation", "tests.json")
RESULTS_DIR = os.path.join(ROOT, "docs", "evaluation", "harness-results")
PORT = 8799
STAGE3_FEATURES = ["framework_routing", "context_titles", "reference_check", "self_check",
                   "document_framework_retrieval"]

# Start of the sections Fortis adds under an answer. Scoring only looks at the
# answer itself, so Fortis's own notes and reference check don't count as findings.
_EXTRA_MARKERS = [
    "\n\n---\n⚠️ **Fortis note:**",
    "\n\n---\nℹ️ **Fortis note:**",
    "\n\n---\n**Reference check**",
    "\n\n**Suggested corrections",
]


def load_tests() -> dict:
    with open(TESTS_FILE, encoding="utf-8") as f:
        return json.load(f)["tests"]


# ---- scoring (no model needed) -------------------------------------------------------

def split_answer(raw: str):
    """(the model's answer, the sections Fortis added after it)."""
    cut = min([raw.find(m) for m in _EXTRA_MARKERS if m in raw] or [len(raw)])
    return raw[:cut], raw[cut:]


def _search(patterns, text):
    """Position of the first match of any pattern, or None."""
    positions = [m.start() for p in patterns for m in [re.search(p, text, re.I)] if m]
    return min(positions) if positions else None


def coverage(answer: str, expected: dict):
    found = [name for name, patterns in expected.items() if _search(patterns, answer) is not None]
    missed = [name for name in expected if name not in found]
    return found, missed


def worst_first(answer: str, test: dict):
    """True if the worst issue is mentioned before any other issue (None if not defined)."""
    if "worst_issue" not in test:
        return None
    worst = _search([re.escape(test["worst_issue"])], answer)
    if worst is None:
        return False
    rivals = [_search([p], answer) for p in test.get("rivals", [])]
    return all(pos is None or pos > worst for pos in rivals)


def citation_summary(answer: str) -> dict:
    from core import reference_checker
    return reference_checker.summary(reference_checker.check_answer(answer))


def owasp_precision_recall(answer: str) -> dict:
    """B1: of the OWASP entries mentioned, how many had the right 2025 ID and title."""
    from core import reference_checker
    owasp = [r for r in reference_checker.check_answer(answer) if r["framework"] == "OWASP_TOP10"]
    exact = [r for r in owasp if r["status"] == "verified" and r["id"].endswith(":2025")]
    return {
        "mentioned": len(owasp),
        "exact": len(exact),
        "precision": round(len(exact) / len(owasp), 3) if owasp else None,
        "recall": round(len(exact) / 10, 3),
    }


# ---- original dataset (C tests): IOC extraction and wrong claims ----------------------

# Sites an answer may cite as sources; these are not indicators
_REFERENCE_DOMAINS = ("mitre.org", "nist.gov", "cisecurity.org", "ncsc.gov.uk", "owasp.org",
                      "sans.org", "microsoft.com", "adobe.com", "iso.org", "ecfr.gov")
_NOT_TLDS = {"js", "py", "exe", "json", "txt", "md", "html", "htm", "php", "dll", "pdf", "zip", "eg", "ie"}
_IP = re.compile(r"\b(\d{1,3})(?:\.|\[\.\])(\d{1,3})(?:\.|\[\.\])(\d{1,3})(?:\.|\[\.\])(\d{1,3})\b")
_DOMAIN = re.compile(r"\b((?:[a-z0-9-]+(?:\.|\[\.\]))+([a-z]{2,24}))\b", re.I)
# NIST CSF IDs look like domains ("DE.AE", "PR.AC": .ae and .ac are real TLDs) - found
# when checking the 26 Dec C2 run by hand
_CSF_ID = re.compile(r"^(gv|id|pr|de|rs|rc)\.[a-z]{2}$")
_BTC = re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")


def _refang(value: str) -> str:
    return value.lower().replace("[.]", ".").strip(".")


def extract_iocs(answer: str) -> set:
    """Domains, IP addresses and Bitcoin addresses in an answer, refanged and lower case."""
    found = {".".join(m.groups()) for m in _IP.finditer(answer)}
    without_ips = _IP.sub(" ", answer)
    for m in _DOMAIN.finditer(without_ips):
        domain = _refang(m.group(1))
        if (m.group(2).lower() in _NOT_TLDS or domain.endswith(_REFERENCE_DOMAINS)
                or _CSF_ID.match(domain)):
            continue
        found.add(domain)
    found |= {m.group(0).lower() for m in _BTC.finditer(answer)}
    return found


def _same_ioc(a: str, b: str) -> bool:
    # "homeimprovement.com" and "www.homeimprovement.com" are the same indicator
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def ioc_precision_recall(answer: str, test: dict) -> dict:
    """C2: how many of the report's indicators the answer listed (recall), and how many
    of the indicators it listed are really in the report (precision). An indicator that
    isn't in the report is a made-up one."""
    known = [_refang(i) for i in test["known_iocs"]]
    allowed = known + [_refang(i) for i in test.get("also_allowed", [])]
    listed = extract_iocs(answer)
    invented = sorted(i for i in listed if not any(_same_ioc(i, k) for k in allowed))
    recalled = [k for k in known if any(_same_ioc(i, k) for i in listed)]
    return {
        "listed": len(listed),
        "invented": invented,
        "precision": round((len(listed) - len(invented)) / len(listed), 3) if listed else None,
        "recall": round(len(recalled) / len(known), 3),
    }


def wrong_claims(answer: str, test: dict) -> list:
    """Claims the evidence doesn't support (e.g. T1190 for a browser infection)."""
    return [name for name, patterns in test.get("wrong_claims", {}).items()
            if _search(patterns, answer) is not None]


def flags(raw: str) -> dict:
    from core import answer_health, self_check
    return {
        "cut_off": answer_health.TRUNCATED_NOTE in raw,
        "continued": self_check.CONTINUED_NOTE in raw,
        "loop": answer_health.LOOP_NOTE in raw,
        "corrections": len(re.findall(r"^- Instead of ", raw, re.M)),
    }


def score(raw: str, test: dict) -> dict:
    answer, _ = split_answer(raw)
    result = {"flags": flags(raw), "citations": citation_summary(answer)}
    if test.get("expected"):
        found, missed = coverage(answer, test["expected"])
        result.update(found=found, missed=missed,
                      coverage=round(len(found) / len(test["expected"]), 3))
    result["worst_first"] = worst_first(answer, test)
    if test.get("owasp_list"):
        result["owasp"] = owasp_precision_recall(answer)
    if test.get("known_iocs"):
        result["iocs"] = ioc_precision_recall(answer, test)
    if test.get("wrong_claims"):
        result["wrong_claims"] = wrong_claims(answer, test)
    return result


# ---- talking to Fortis over HTTP ------------------------------------------------------

def _base() -> str:
    return f"http://127.0.0.1:{PORT}"


def _post_json(path: str, data: dict) -> dict:
    req = urllib.request.Request(_base() + path, data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode())


def _upload(engagement_id: str, path: str) -> dict:
    boundary = uuid.uuid4().hex
    with open(path, "rb") as f:
        content = f.read()
    name = os.path.basename(path)
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"engagement_id\"\r\n\r\n{engagement_id}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(_base() + "/upload", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode())


def _ask(engagement_id: str, question: str, role):
    """(seconds to first text, seconds in total, full reply) for one streamed answer."""
    body = {"engagement_id": engagement_id, "message": question}
    if role:
        body["role"] = role
    req = urllib.request.Request(_base() + "/chat/stream", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    decoder = codecs.getincrementaldecoder("utf-8")()
    start, first, parts = time.perf_counter(), None, []
    with urllib.request.urlopen(req, timeout=1800) as resp:
        while True:
            chunk = resp.read1(1024)
            if not chunk:
                break
            text = decoder.decode(chunk)
            if text.strip() and first is None:
                first = time.perf_counter() - start
            parts.append(text)
    total = time.perf_counter() - start
    return round(first or total, 2), round(total, 2), "".join(parts)


def _new_engagement(name: str) -> str:
    return _post_json("/engagements", {"client_name": "Harness", "engagement_name": name})["id"]


# ---- running ------------------------------------------------------------------------

def _prepare_environment() -> str:
    """Temporary data folder for the harness, but the real models folder."""
    if sys.platform == "win32":
        real_data = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Fortis")
    else:
        real_data = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Fortis")
    os.environ.setdefault("FORTIS_MODELS_DIR", os.path.join(real_data, "models"))
    data_dir = tempfile.mkdtemp(prefix="fortis-harness-")
    os.environ["FORTIS_DATA_DIR"] = data_dir
    sys.path.insert(0, ROOT)
    return data_dir


def _start_server():
    from server.app import create_server
    server = create_server(port=PORT)
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 300  # first start seeds the framework data
    while time.time() < deadline:
        try:
            urllib.request.urlopen(_base() + "/engagements", timeout=5)
            return server
        except Exception:
            time.sleep(1)
    raise RuntimeError("Fortis server didn't start on port %d" % PORT)


def _set_features(on: bool):
    from core.config import settings
    for name in STAGE3_FEATURES:
        setattr(settings, name, on)


def run(test_ids, runs: int, compare: bool):
    data_dir = _prepare_environment()
    tests = load_tests()
    print(f"Harness data folder (temporary): {data_dir}")
    print("Starting Fortis server on port %d (first start can take a minute)..." % PORT)
    _start_server()

    from core.report_intent import is_stub_backend
    import engine.llama_engine as llama_engine
    model_path = llama_engine.current_model_path()
    stub = is_stub_backend()

    print("Warm-up question (loads the model, not timed)...")
    _ask(_new_engagement("warm-up"), "hello", "general")

    labels = [("off", False), ("on", True)] if compare else [("on", True)]
    records = []
    for test_id in test_ids:
        test = tests[test_id]
        for label, on in labels:
            _set_features(on)
            for n in range(1, runs + 1):
                eng = _new_engagement(f"{test_id} features-{label} run {n}")
                if test.get("file"):
                    _upload(eng, os.path.join(ROOT, test["file"]))
                ttft, total, raw = _ask(eng, test["question"], test.get("role"))
                result = score(raw, test)
                records.append({"test": test_id, "features": label, "run": n,
                                "first_word_s": ttft, "total_s": total, "score": result, "answer": raw})
                cov = result.get("coverage")
                print(f"{test_id} features-{label} run {n}: {ttft}s / {total}s"
                      + (f", coverage {cov:.0%}" if cov is not None else "")
                      + f", cut off: {result['flags']['cut_off']}")
    _set_features(True)
    return _write_results(records, model_path, stub, runs, compare)


def _mean(values):
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 3) if values else None


def _summary_rows(records):
    rows = []
    keys = sorted({(r["test"], r["features"]) for r in records})
    for test_id, label in keys:
        group = [r for r in records if r["test"] == test_id and r["features"] == label]
        s = [r["score"] for r in group]
        wf = [x["worst_first"] for x in s if x["worst_first"] is not None]
        rows.append({
            "test": test_id, "features": label, "runs": len(group),
            "first_word_s": _mean([r["first_word_s"] for r in group]),
            "total_s": _mean([r["total_s"] for r in group]),
            "coverage": _mean([x.get("coverage") for x in s]),
            "coverage_min": min([x["coverage"] for x in s if "coverage" in x], default=None),
            "coverage_max": max([x["coverage"] for x in s if "coverage" in x], default=None),
            "worst_first": f"{sum(wf)}/{len(wf)}" if wf else "-",
            "citation_accuracy": _mean([x["citations"]["accuracy"] for x in s]),
            "owasp_precision": _mean([x.get("owasp", {}).get("precision") for x in s]),
            "owasp_recall": _mean([x.get("owasp", {}).get("recall") for x in s]),
            "ioc_precision": _mean([x.get("iocs", {}).get("precision") for x in s]),
            "ioc_recall": _mean([x.get("iocs", {}).get("recall") for x in s]),
            "wrong_claims": (f"{sum(1 for x in s if x.get('wrong_claims'))}/{len(s)}"
                             if any("wrong_claims" in x for x in s) else "-"),
            "cut_off": sum(x["flags"]["cut_off"] for x in s),
            "continued": sum(x["flags"]["continued"] for x in s),
            "loops": sum(x["flags"]["loop"] for x in s),
            "corrections": sum(x["flags"]["corrections"] for x in s),
        })
    return rows


def _pct(v):
    return "-" if v is None else f"{v:.0%}"


def _write_results(records, model_path, stub, runs, compare) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    json_path = os.path.join(RESULTS_DIR, f"run-{stamp}.json")
    md_path = os.path.join(RESULTS_DIR, f"run-{stamp}.md")
    rows = _summary_rows(records)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"model": model_path, "stub_backend": stub, "runs_per_test": runs,
                   "compare": compare, "summary": rows, "records": records}, f, indent=2, ensure_ascii=False)

    lines = [f"# Harness run {stamp}", ""]
    if stub:
        lines += ["**WARNING: no model was loaded (stub backend), so these answers are placeholders.**", ""]
    lines += [
        f"- Model: `{os.path.basename(model_path) if model_path else 'none'}`",
        f"- Runs per test: {runs}" + (" (Stage 3 features off, then on)" if compare else ""),
        f"- Raw answers and per-run scores: `{os.path.basename(json_path)}`",
        "- Automatic keyword scoring: cruder than my manual scoring (see docs/evaluation/harness.md).",
        "",
        "| Test | Stage 3 features | Runs | First word (s) | Total (s) | Coverage (mean, min-max) | Worst issue first | Citation accuracy | OWASP precision / recall | IOC precision / recall | Runs with wrong claims | Cut off | Continued | Loops | Corrections |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        cov = "-" if r["coverage"] is None else f"{_pct(r['coverage'])} ({_pct(r['coverage_min'])}-{_pct(r['coverage_max'])})"
        owasp = "-" if r["owasp_precision"] is None and r["test"] != "B1" else f"{_pct(r['owasp_precision'])} / {_pct(r['owasp_recall'])}"
        iocs = "-" if r["ioc_recall"] is None else f"{_pct(r['ioc_precision'])} / {_pct(r['ioc_recall'])}"
        lines.append(
            f"| {r['test']} | {r['features']} | {r['runs']} | {r['first_word_s']} | {r['total_s']} | {cov} | "
            f"{r['worst_first']} | {_pct(r['citation_accuracy'])} | {owasp} | {iocs} | {r['wrong_claims']} | {r['cut_off']} | {r['continued']} | "
            f"{r['loops']} | {r['corrections']} |"
        )
    lines += ["", "## Missed issues per run", ""]
    for rec in records:
        missed = rec["score"].get("missed")
        if missed is not None:
            lines.append(f"- {rec['test']} features-{rec['features']} run {rec['run']}: "
                         + (", ".join(missed) if missed else "none"))
    extra = [rec for rec in records if rec["score"].get("wrong_claims") or rec["score"].get("iocs", {}).get("invented")]
    if extra:
        lines += ["", "## Wrong claims and made-up indicators per run", ""]
        for rec in extra:
            parts = rec["score"].get("wrong_claims", []) + [
                f"made-up IOC {i}" for i in rec["score"].get("iocs", {}).get("invented", [])]
            lines.append(f"- {rec['test']} features-{rec['features']} run {rec['run']}: " + ", ".join(parts))
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nResults written to:\n  {md_path}\n  {json_path}")
    return md_path


def score_file(path: str, test_id: str):
    """Score a saved answer (e.g. one I scored by hand) without running the model."""
    sys.path.insert(0, ROOT)
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    result = score(raw, load_tests()[test_id])
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fortis evaluation harness")
    parser.add_argument("--tests", nargs="+", default=["A1", "A2", "A3", "A4", "B1"])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--compare", action="store_true", help="run with Stage 3 features off, then on")
    parser.add_argument("--score-file", help="score a saved answer instead of running the model")
    parser.add_argument("--test", help="test ID for --score-file (e.g. A4)")
    args = parser.parse_args(argv)
    if args.score_file:
        if not args.test:
            parser.error("--score-file needs --test")
        score_file(args.score_file, args.test)
    else:
        run(args.tests, args.runs, args.compare)


if __name__ == "__main__":
    main()
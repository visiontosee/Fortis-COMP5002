"""Re-check saved harness answers with the CURRENT reference checker.

Why: when I change the reference checker, I want to see what the change does
to answers I have already checked by hand, without re-running the model
(the answers stay exactly the same, so only the checker's change is measured).

It reads the answer files that evaluation/export_answers.py saved, removes
Fortis's own notes (like the harness does), runs core/reference_checker.py on
each answer and writes a table: verified / to fix / not in data / accuracy per
answer, plus every flagged reference, so I can compare with my manual check.

Usage (from the repo folder):
  .venv\\Scripts\\python.exe -m evaluation.rescore_answers docs\\evaluation\\harness-results\\run-20261224-0113-answers
"""
import argparse
import datetime
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import reference_checker  # noqa: E402
from evaluation import harness  # noqa: E402
from evaluation.harness import split_answer  # noqa: E402

_FLAGGED = ("wrong_title", "wrong_edition", "invalid")


def _test_file_text(answer_file: str):
    """The uploaded test file for this answer (e.g. C1-... -> the Cerber report), used as
    the 'documents' when checking whether CVEs came from them. None if there's no file."""
    test_id = os.path.basename(answer_file).split("-")[0]
    test = harness.load_tests().get(test_id, {})
    path = os.path.join(ROOT, test["file"]) if test.get("file") else None
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return test.get("question", "") + "\n" + f.read()
    return None


def rescore(folder: str):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        with open(path, encoding="utf-8") as f:
            answer, _ = split_answer(f.read())
        results = reference_checker.check_answer(answer, context=_test_file_text(path))
        s = reference_checker.summary(results)
        flagged = [r for r in results if r["status"] in _FLAGGED]
        cves = [r for r in results if r["framework"] == "CVE" and r["status"] not in _FLAGGED]
        rows.append({"file": os.path.basename(path), "summary": s, "flagged": flagged, "cves": cves})
    return rows


def _pct(v):
    return "–" if v is None else f"{round(v * 100)}%"


def to_markdown(folder: str, rows) -> str:
    lines = [
        f"# Re-check of saved answers ({datetime.datetime.now():%Y-%m-%d %H:%M})",
        "",
        f"Answers: `{folder}`. Same answers, current reference checker.",
        "",
        "| Answer | Verified | To fix | Not in data | Citation accuracy | CVEs not in documents |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        s = r["summary"]
        to_fix = s["wrong_title"] + s["wrong_edition"] + s["invalid"]
        lines.append(f"| {r['file']} | {s['verified']} | {to_fix} | {s['not_in_data']} | {_pct(s['accuracy'])} "
                     f"| {s['cve_not_grounded']} |")
    lines += ["", "## Flagged references", ""]
    for r in rows:
        if r["flagged"] or r["cves"]:
            lines.append(f"**{r['file']}**")
            for f in r["flagged"] + r["cves"]:
                fix = f" → suggested {f['replacement']}" if f.get("replacement") else ""
                grounded = {True: ", in the documents", False: ", NOT in the documents"}.get(f.get("grounded"), "")
                detail = f["note"] or f.get("official_title", "")
                lines.append(f"- {f['id']} ({f['status']}{grounded}): {detail}{fix}")
            lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", help="folder of saved answers (*.txt)")
    parser.add_argument("--out", help="where to save the table (default: <folder>-recheck-<time>.md)")
    args = parser.parse_args(argv)
    rows = rescore(args.folder)
    if not rows:
        sys.exit(f"No .txt answers found in {args.folder}")
    out = args.out or f"{args.folder.rstrip(os.sep)}-recheck-{datetime.datetime.now():%Y%m%d-%H%M}.md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(to_markdown(args.folder, rows))
    print(to_markdown(args.folder, rows))
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
"""Self-check workflow (Stage 3 innovation: an autonomous check -> fix -> re-check loop).

Why: the answer health check and the reference checker only *flag* problems.
In testing, A4 was cut off on every run (findings like "debug mode" were never
reached), and answers kept citing real IDs for the wrong topic, e.g.
"(A03:2025 Injection)" for SQL injection, when Injection is A05:2025.

What this does after an answer, without the user asking:
1. Auto-continue: if the answer was cut off by the length limit, ask the model
   to carry on from where it stopped (at most MAX_CONTINUATIONS times).
2. Reference repair: for each reference the checker flagged, take the sentence
   it was used in, find candidate entries from Fortis's own data that match
   that sentence, and ask the model to pick the right one (or NONE).
   The cited ID itself is one of the options, because sometimes only its title
   is wrong. The pick is then checked: it must be one of the offered candidates,
   so the model can't invent a new ID. Only checked picks are shown, as
   "Suggested corrections".
   Old OWASP editions are the exception: the reference checker already knows
   the 2025 replacement from the official mapping, so the model isn't asked
   (in the 24 Dec harness run it picked the wrong one in 2 of 2 cases).

Can be switched off with SELF_CHECK=0 (core/config.py).
"""
import re
from typing import Awaitable, Callable, Dict, List

from .config import settings
from . import reference_checker, vectorstore

MAX_CONTINUATIONS = 1   # each continuation adds up to 2048 tokens to the context
MAX_REPAIRS = 5         # flagged references repaired per answer
CANDIDATES_PER_REF = 4

CONTINUE_PROMPT = (
    "Your previous answer was cut off because it reached the length limit. "
    "Continue exactly where it stopped, without repeating anything already written "
    "and without a new introduction."
)
CONTINUED_NOTE = (
    "\n\n---\nℹ️ **Fortis note:** this answer reached the length limit and was "
    "continued automatically."
)

# ---- 1. auto-continue -------------------------------------------------------------


def continuation_messages(messages: List[Dict[str, str]], partial: str) -> List[Dict[str, str]]:
    """Messages for continuing a cut-off answer.

    Keeps only the system prompt and the current question (which already holds the
    retrieved context) and drops older chat history, so the original prompt, the
    partial answer and the continuation still fit in the model's context window.
    """
    system = [m for m in messages[:1] if m.get("role") == "system"]
    question = messages[-1:]
    return system + question + [
        {"role": "assistant", "content": partial},
        {"role": "user", "content": CONTINUE_PROMPT},
    ]


# ---- 2. reference repair ----------------------------------------------------------

_NEEDS_REPAIR = {"wrong_title", "wrong_edition", "invalid"}


def _sentence_around(answer: str, pos: int) -> str:
    """The line of the answer a reference was used in (what it was meant to support)."""
    start = answer.rfind("\n", 0, pos) + 1
    end = answer.find("\n", pos)
    line = answer[start:end if end != -1 else len(answer)]
    if len(line.strip(" -*")) < 40:  # short heading-like line: add the line before it
        prev_start = answer.rfind("\n", 0, max(start - 1, 0)) + 1
        line = answer[prev_start:start] + " " + line
    return re.sub(r"\s+", " ", line).strip(" -*")[:300]


def _candidates(ref: Dict, sentence: str) -> List[str]:
    """Candidate IDs from Fortis's data for the topic of the sentence."""
    framework = ref["framework"]
    index = reference_checker.load_index().get(framework, {})
    ids: List[str] = []
    other = re.search(r"belongs to (\S+?) \(", ref.get("note", ""))
    if other and other.group(1) in index:
        ids.append(other.group(1))
    hits = vectorstore.query_frameworks_hybrid(
        sentence, CANDIDATES_PER_REF, settings.rerank_candidate_multiplier, framework=framework
    )
    for hit in hits:
        control_id = hit["metadata"].get("control_id")
        if control_id in index and control_id not in ids:
            ids.append(control_id)
    return ids[:CANDIDATES_PER_REF + 1]


def build_repair_prompt(problems: List[Dict]) -> List[Dict[str, str]]:
    lines = [
        "You are checking framework references in a security answer. For each numbered "
        "problem, choose the ONE option whose title best matches what the sentence is about, "
        "or NONE if no option fits. An option with the same ID as the wrong reference means "
        "the ID was right and only its title was wrong. Reply with one line per problem, in the form "
        "`<number>: <option ID or NONE>`, and nothing else.",
        "",
    ]
    for n, p in enumerate(problems, 1):
        lines.append(f'{n}. Sentence: "{p["sentence"]}"')
        lines.append(f'   Wrong reference: {p["ref"]["id"]} ({p["ref"]["note"]})')
        lines.append("   Options:")
        for cid in p["candidates"]:
            entry = p["index"][cid]
            lines.append(f"   - {cid}: {entry['title']}: {entry['text'][:140]}")
        lines.append("")
    return [{"role": "user", "content": "\n".join(lines)}]


def parse_choices(reply: str, problems: List[Dict]) -> Dict[int, str]:
    """{problem number: chosen ID}, keeping only IDs that were actually offered."""
    choices = {}
    for m in re.finditer(r"^\s*(\d+)\s*[:.)\-]\s*`?([A-Za-z0-9.:\-()]+)`?", reply or "", re.M):
        n = int(m.group(1))
        if not 1 <= n <= len(problems):
            continue
        offered = {c.lower(): c for c in problems[n - 1]["candidates"]}
        pick = m.group(2).strip(".").lower()
        if pick in offered:
            choices[n] = offered[pick]
    return choices


async def repair_references(
    answer: str, results: List[Dict], chat_fn: Callable[..., Awaitable[str]]
) -> str:
    """'Suggested corrections' section for flagged references ("" if none can be fixed)."""
    flagged = [r for r in results if r["status"] in _NEEDS_REPAIR and r["framework"] not in ("CIS_INVALID", "CVE")]
    # (CVEs aren't repaired: Fortis's CVE list only has known-exploited CVEs, so it can't
    # offer the right one, and guessing a CVE would be worse than flagging it)
    # fixed replacements (old OWASP editions) need no model
    fixed = [r for r in flagged if r.get("replacement")]
    flagged = [r for r in flagged if not r.get("replacement")]
    problems = []
    for ref in flagged[:MAX_REPAIRS]:
        sentence = _sentence_around(answer, ref.get("pos", 0))
        candidates = _candidates(ref, sentence)
        # The cited ID itself stays an option when it's in Fortis's data: sometimes the
        # ID is right and only the title is wrong ("T1189 (Exploit Public-Facing
        # Application)"). Without this, the model was forced to replace a correct ID
        # (C2, 26 Dec: T1189 -> T1190 twice).
        index = reference_checker.load_index()[ref["framework"]]
        if ref["id"] in index and ref["id"] not in candidates:
            candidates.append(ref["id"])
        if candidates:
            problems.append({"ref": ref, "sentence": sentence, "candidates": candidates, "index": index})
    choices = {}
    if problems:
        reply = await chat_fn(build_repair_prompt(problems), temperature=0.0, max_tokens=200)
        choices = parse_choices(reply, problems)
    if not choices and not fixed:
        return ""

    lines = ["\n\n**Suggested corrections (self-check):** Fortis re-checked the flagged "
             "references against its framework data and suggests:"]
    owasp = reference_checker.load_index()["OWASP_TOP10"]
    seen = set()
    for ref in fixed:
        if (ref["id"], ref["replacement"]) in seen:
            continue
        seen.add((ref["id"], ref["replacement"]))
        new = ref["replacement"]
        lines.append(f"- Instead of {ref['id']}, use **{new}: {owasp[new]['title']}** ✅ "
                     "(from the OWASP 2025 list, no model needed) · [source](https://owasp.org/Top10/2025/)")
    for n, chosen in sorted(choices.items()):
        p = problems[n - 1]
        entry = p["index"][chosen]
        url = reference_checker._official_url(p["ref"]["framework"], chosen, entry["url"])
        link = f" · [source]({url})" if url else ""
        if chosen == p["ref"]["id"]:
            lines.append(f"- Keep {chosen}, but its title is **{entry['title']}** ✅{link}")
        else:
            lines.append(f"- Instead of {p['ref']['id']}, use **{chosen}: {entry['title']}** ✅{link}")
    return "\n".join(lines)
"""Reference checker (Stage 3 security enhancement).

Why: in every test, Fortis's answers cited framework controls that were wrong,
for example "T1053.001 (Exploitation for Client Execution)", "CWE-22 (Improper
Input Validation)", "CIS Control 5: Secure Configuration of Enterprise Assets"
and "NIST AC-3 (Least Privilege)". They look official, so an analyst could
trust them without checking (see docs/evaluation/results.md).

What this does, after each answer:
1. find_references() finds framework IDs in the answer (MITRE ATT&CK, CWE,
   OWASP, CIS Controls, NIST 800-53, NIST CSF, ISO 27001, HIPAA, PCI DSS,
   SOC 2, GDPR) and the title the answer gave each one, if any.
2. check_answer() looks every ID up in Fortis's own framework data
   (core/frameworks/*.json) and gives it a status:
     verified        - the ID is in the data and the title (if given) matches
     wrong_title     - the ID is in the data but the answer's title doesn't match
     wrong_edition   - e.g. an OWASP 2021 ID, when the data is the 2025 list;
                       the 2025 replacement is looked up from the official
                       2021 -> 2025 mapping (no model involved)
     invalid         - not a real ID format (e.g. "CIS-AC-2", "CIS Control 25")
     not_in_data     - can't be checked: Fortis only holds part of some
                       frameworks (e.g. 39 ATT&CK entries), so this does NOT
                       mean the ID is made up
   If a wrong title matches a different entry, it says which one
   ("that title belongs to T1203").
3. format_section() turns the results into a short "Reference check" section
   with the official title and a link for each reference (enrichment).
4. summary() counts the results, for my citation-accuracy metric.

Fixes after the harness run of 24 Dec (see docs/evaluation/harness.md):
- a sentence after an ID ("A.8.8: Failure to remediate this vulnerability")
  is a description, not a title, so it is no longer flagged as a wrong title;
- HIPAA sub-paragraphs like "164.308(a)(2)(ii)" are read as one reference
  (before, "(ii)" was read as the title "ii");
- OWASP 2021 IDs get a fixed 2025 replacement from the official mapping,
  because the self-check model picked the wrong one in 2 of 2 cases;
- bare OWASP IDs ("A02") follow the edition the answer says it uses.

It only reads local data (nothing is sent anywhere). It can be switched off
with REFERENCE_CHECK=0 for before/after testing.
"""
import json
import os
import re
from typing import Dict, List, Optional, Tuple

_DATA_DIR = os.path.join(os.path.dirname(__file__), "frameworks")

_FILES = {
    "MITRE_ATTACK": "mitre_attack.json",
    "CWE_TOP25": "cwe_top25.json",
    "OWASP_TOP10": "owasp_top10.json",
    "CIS_CONTROLS": "cis_controls.json",
    "NIST_800-53": "nist_800_53.json",
    "NIST_CSF": "nist_csf.json",
    "ISO_27001": "iso_27001.json",
    "HIPAA": "hipaa_security_rule.json",
    "PCI_DSS": "pci_dss.json",
    "SOC_2": "soc2_tsc.json",
    "GDPR": "gdpr.json",
}

DISPLAY_NAMES = {
    "CVE": "CVE",
    "MITRE_ATTACK": "MITRE ATT&CK", "CWE_TOP25": "CWE", "OWASP_TOP10": "OWASP Top 10",
    "CIS_CONTROLS": "CIS Controls", "NIST_800-53": "NIST SP 800-53", "NIST_CSF": "NIST CSF",
    "ISO_27001": "ISO 27001", "HIPAA": "HIPAA", "PCI_DSS": "PCI DSS", "SOC_2": "SOC 2",
    "GDPR": "GDPR",
}

# Words that don't help decide whether a title matches (incl. framework names,
# so "(CIS Controls v8.1)" counts as "no title given", not as a wrong title).
_STOPWORDS = set("""
a an and are as at be by for from in into is it its not no of on or the this that to
use used using with via may can all any per each control controls cis nist sp rev owasp
top mitre att ck attack iso iec cwe csf hipaa pci dss soc gdpr article art requirement req
version technique techniques tactic framework reference ref see
""".split())

_INDEX: Optional[Dict[str, Dict[str, Dict]]] = None


# ---- framework data ------------------------------------------------------------

def _title_of(framework: str, entry: Dict) -> str:
    if entry.get("title"):
        return entry["title"]
    if framework == "CWE_TOP25":  # text starts "CWE-79: <title>. <description>"
        text = entry.get("text", "")
        after = text.split(":", 1)[-1].strip()
        return re.split(r"\.\s", after, maxsplit=1)[0].strip()
    if framework == "NIST_CSF":
        return entry.get("category", "")
    return ""


def load_index() -> Dict[str, Dict[str, Dict]]:
    """{framework: {id: {"title", "text", "url"}}} from core/frameworks/*.json."""
    global _INDEX
    if _INDEX is None:
        index = {}
        for framework, filename in _FILES.items():
            with open(os.path.join(_DATA_DIR, filename), encoding="utf-8") as f:
                entries = json.load(f)
            index[framework] = {
                e["id"]: {
                    "title": _title_of(framework, e),
                    "text": e.get("text", ""),
                    "url": e.get("source_url", ""),
                }
                for e in entries
            }
        _INDEX = index
    return _INDEX


# ---- CVEs: offline copy of CISA's Known Exploited Vulnerabilities list (28 Dec) -------------
# Why: in my dataset tests, 4 of 12 answers named a CVE although the report names none, and
# CVE-2017-11882 was given for a Flash exploit although it's a Microsoft Office flaw.
# Fortis stays offline, so it checks a local copy (core/cve/cisa_kev.json, made with
# scripts/update_kev.py). KEV only lists *known exploited* CVEs, so "not in the list"
# doesn't mean an ID is made up.
_KEV_FILE = os.path.join(os.path.dirname(__file__), "cve", "cisa_kev.json")
_kev_cache: Optional[Dict] = None


def load_kev() -> Dict:
    """{"version": ..., "entries": {cve_id: entry}}; empty if the file is missing."""
    global _kev_cache
    if _kev_cache is None:
        try:
            with open(_KEV_FILE, encoding="utf-8") as f:
                data = json.load(f)
            _kev_cache = {"version": data.get("catalogVersion", ""),
                          "entries": {v["cveID"].upper(): v for v in data.get("vulnerabilities", [])}}
        except (OSError, ValueError):
            _kev_cache = {"version": "", "entries": {}}
    return _kev_cache


def _kev_title(entry: Dict) -> str:
    name = entry.get("vulnerabilityName") or ""
    product = f"{entry.get('vendorProject', '')} {entry.get('product', '')}".strip()
    return name if name.lower().startswith(product.lower()) else f"{product}: {name}"


def _official_url(framework: str, ref_id: str, data_url: str = "") -> str:
    """Link for checking a reference: the exact page where the format is known."""
    if framework == "MITRE_ATTACK":
        if ref_id.startswith("TA"):
            return f"https://attack.mitre.org/tactics/{ref_id}/"
        return "https://attack.mitre.org/techniques/" + ref_id.replace(".", "/") + "/"
    if framework == "CWE_TOP25":
        return f"https://cwe.mitre.org/data/definitions/{ref_id.split('-')[1]}.html"
    return data_url


# ---- finding references in an answer ----------------------------------------------

_NIST_FAMILIES = "AC|AT|AU|CA|CM|CP|IA|IR|MA|MP|PE|PL|PM|PS|PT|RA|SA|SC|SI|SR"

# (framework, regex, function turning a match into an ID)
_PATTERNS: List[Tuple[str, "re.Pattern", object]] = [
    ("MITRE_ATTACK", re.compile(r"\b(TA\d{4}|T\d{4}(?:\.\d{3})?)\b"), lambda m: m.group(1)),
    ("CWE_TOP25", re.compile(r"\bCWE[- ](\d{1,4})\b"), lambda m: f"CWE-{m.group(1)}"),
    ("OWASP_TOP10", re.compile(r"\bA(\d{2}):(20\d{2})\b"), lambda m: f"A{m.group(1)}:{m.group(2)}"),
    ("CIS_INVALID", re.compile(r"\bCIS-([A-Z]{1,4})-?(\d+)\b"), lambda m: m.group(0)),
    ("CIS_CONTROLS", re.compile(r"\bCIS[- ]?(\d{1,2})(?:\.\d+)*\b"), lambda m: f"CIS-{int(m.group(1))}"),
    ("CIS_CONTROLS", re.compile(r"\bCIS\b[^\n]{0,30}?\bControls?\s*#?(\d{1,2})(?:\.\d+)*\b"),
     lambda m: f"CIS-{int(m.group(1))}"),
    ("NIST_800-53", re.compile(rf"\b({_NIST_FAMILIES})-(\d{{1,2}})\b"), lambda m: f"{m.group(1)}-{int(m.group(2))}"),
    ("NIST_CSF", re.compile(r"\b(GV|ID|PR|DE|RS|RC)\.([A-Z]{2})(?:-\d{1,2})?\b"),
     lambda m: f"{m.group(1)}.{m.group(2)}"),
    ("ISO_27001", re.compile(r"\bA\.([5-8])\.(\d{1,2})\b"), lambda m: f"A.{m.group(1)}.{m.group(2)}"),
    # deeper sub-paragraphs like "(ii)(A)" are part of the same reference, not a title
    ("HIPAA", re.compile(r"\b164\.(3\d\d)(\s*\([a-z]\))?(\s*\(\d+\))?(?:\((?:[ivx]+|[A-Z])\))*"),
     lambda m: "164." + m.group(1) + "".join((g or "").replace(" ", "") for g in m.groups()[1:3])),
    ("PCI_DSS", re.compile(r"\bReq(?:uirement)?\.?\s*(\d{1,2}(?:\.\d{1,2})?)\b"), lambda m: f"Req{m.group(1)}"),
    ("SOC_2", re.compile(r"\b(CC\d(?:\.\d{1,2})?|PI1)\b"), lambda m: m.group(1)),
    ("GDPR", re.compile(r"\bArt(?:icle|\.)\s*(\d{1,2})\b"), lambda m: f"Art.{m.group(1)}"),
]

_CVE = re.compile(r"\bCVE-(\d{4})-(\d{4,7})\b", re.I)
_BARE_OWASP = re.compile(r"\bA(0[1-9]|10)\b(?!:)")


def _tokens(text: str) -> List[str]:
    words = re.findall(r"[a-z]+", (text or "").lower())
    # compare on the first 5 letters so "authorization"/"authorizations" match
    return [w[:5] for w in words if w not in _STOPWORDS and len(w) > 1]


def _overlap(claim_tokens: List[str], reference: str) -> float:
    if not claim_tokens:
        return 0.0
    ref = set(_tokens(reference))
    return sum(1 for t in claim_tokens if t in ref) / len(claim_tokens)


def _claimed_title(text: str, start: int, end: int) -> Tuple[str, str]:
    """The title the answer gave next to an ID, and where ("after"/"before"/"")."""
    after = text[end:end + 160]
    stripped = after.lstrip(" *_`]")
    if stripped.startswith("("):
        close = stripped.find(")")
        claim = stripped[1:close if close != -1 else 120]
        return claim.strip(" *"), "after"
    if stripped[:1] in (":", "–", "—", "-"):
        # stop at the end of the name: "– Injection) | MITRE..." -> "Injection"
        claim = re.split(r"[\n.;(\[)|]|\s/\s|\*\*|:", stripped[1:].strip(" *"), maxsplit=1)[0]
        return claim.strip(" *"), "after"
    # title straight after the ID inside the same brackets, e.g. "(A03:2025 Injection)"
    # or "(A04:2025 Cryptographic Failures / A03:2025 Misconfiguration)".
    # Only used when the ID itself follows "(" or "/", so normal sentences like
    # "CWE-89 is the most common..." aren't read as titles.
    before = text[max(0, start - 2):start]
    if before.endswith("(") or before.rstrip().endswith("/"):
        inside = re.match(r"\s+([A-Za-z][^()\n/:]{1,60}?)\s*(?:\)|/)", after)
        if inside:
            return inside.group(1).strip(" *"), "after"
    # title written before the ID, e.g. "Broken Access Control (A01:2025)"
    if start > 0 and text[start - 1] == "(" and not re.match(r"\s*[/,&]", after):
        line = text[:start - 1].rsplit("\n", 1)[-1]
        line = re.split(r":|\*\*|\d+\.\s", line)[-1]
        return line.strip(" *-"), "before"
    return "", ""


# Official OWASP Top 10 2021 -> 2025 mapping (owasp.org/Top10/2025). SSRF (A10:2021)
# was merged into Broken Access Control.
OWASP_2021 = {
    "A01": ("Broken Access Control", "A01:2025"),
    "A02": ("Cryptographic Failures", "A04:2025"),
    "A03": ("Injection", "A05:2025"),
    "A04": ("Insecure Design", "A06:2025"),
    "A05": ("Security Misconfiguration", "A02:2025"),
    "A06": ("Vulnerable and Outdated Components", "A03:2025"),
    "A07": ("Identification and Authentication Failures", "A07:2025"),
    "A08": ("Software and Data Integrity Failures", "A08:2025"),
    "A09": ("Security Logging and Monitoring Failures", "A09:2025"),
    "A10": ("Server-Side Request Forgery", "A01:2025"),
}

# How descriptions start; titles don't start like this
_DESCRIPTION_START = re.compile(
    r"^(this|the|these|those|that|it|its|while|although|if|when|any|all|an?|is|are|was|were|"
    r"requires?|required|mandates?|ensures?|implied|directly|explicitly|"
    r"adversaries|attackers|failure to)\b", re.I)
# "A.8.8: Technical vulnerabilities include exposed credentials" (26 Dec run)
_DESCRIPTION_WORDS = re.compile(r"\b(you|your|our|must|should|cannot|includes?|including|allows?|leaves)\b", re.I)


def is_description(claim: str) -> bool:
    """True if the text after an ID reads as a sentence about it, not as its title,
    e.g. "Requires robust technical controls" or "The presence of these vulnerabilities...".
    A description can't be checked against the official title, so it isn't flagged."""
    words = claim.split()
    return bool(words) and (
        bool(_DESCRIPTION_START.match(claim))
        or bool(_DESCRIPTION_WORDS.search(claim))
        or len(words) > 15
    )


def _owasp_edition(answer: str) -> str:
    """Which edition bare OWASP IDs ("A02") belong to: 2021 only if the answer
    says it uses 2021 and never mentions 2025."""
    says_2021 = re.search(r"OWASP[^\n]{0,30}\b2021\b|\bA\d{2}:2021\b", answer)
    says_2025 = re.search(r"OWASP[^\n]{0,30}\b2025\b|\bA\d{2}:2025\b", answer)
    return "2021" if says_2021 and not says_2025 else "2025"


# the name may end in bold markers: "**A06:2021 Broken Access Control** (..." (26 Dec run)
_OWASP_NAME_AFTER = re.compile(r"\s+((?:[A-Z][\w&'-]*\s?){1,5})(?=[,.;)\n*]|$)")


def find_references(answer: str) -> List[Dict]:
    """Every framework ID mentioned in the answer, with any title given for it."""
    found, taken = [], []

    def add(framework, ref_id, m):
        if any(s <= m.start() < e for s, e in taken):
            return  # already counted (e.g. "CIS-9" matched by two patterns)
        taken.append((m.start(), m.end()))
        claim, where = _claimed_title(answer, m.start(), m.end())
        if not claim and framework == "OWASP_TOP10":
            # OWASP lists often write the name straight after the ID: "A03:2021 Injection,"
            name = _OWASP_NAME_AFTER.match(answer[m.end():m.end() + 80])
            if name:
                claim, where = name.group(1).strip(), "after"
        if is_description(claim):
            claim, where = "", ""
        found.append({"framework": framework, "id": ref_id, "claim": claim, "where": where, "pos": m.start()})

    for framework, pattern, to_id in _PATTERNS:
        for m in pattern.finditer(answer or ""):
            add(framework, to_id(m), m)

    if re.search(r"\bOWASP\b", answer or "", re.I):  # bare "A07" only counts in OWASP answers
        edition = _owasp_edition(answer)
        for m in _BARE_OWASP.finditer(answer):
            add("OWASP_TOP10", f"A{m.group(1)}:{edition}", m)
    for m in _CVE.finditer(answer or ""):
        add("CVE", f"CVE-{m.group(1)}-{m.group(2)}", m)
    return found


# ---- checking --------------------------------------------------------------------

def _best_other(framework: str, ref_id: str, claim_tokens: List[str]) -> Optional[str]:
    """Another entry in the same framework whose title matches the claimed title.
    Needs at least 2 meaningful words, so a one-word title can't match by chance,
    unless that one word IS the whole title (e.g. "Injection" = A05:2025)."""
    if len(claim_tokens) < 2:
        for other_id, entry in load_index().get(framework, {}).items():
            if other_id != ref_id and _tokens(entry["title"]) == claim_tokens:
                return other_id
        return None
    best, best_score = None, 0.0
    for other_id, entry in load_index().get(framework, {}).items():
        if other_id == ref_id:
            continue
        score = _overlap(claim_tokens, entry["title"])
        if score > best_score:
            best, best_score = other_id, score
    return best if best_score >= 0.67 else None


def _owasp_replacement(ref_id: str, claim: str, claim_tokens: List[str]) -> Dict:
    """Note and fixed 2025 replacement for an older OWASP ID (no model involved).
    The answer's own title is used first, because the number is sometimes wrong
    too (e.g. "A02:2021 Broken Access Control"); otherwise the official mapping."""
    index = load_index()["OWASP_TOP10"]
    number, year = ref_id.split(":")
    if claim_tokens:
        by_title = _best_other("OWASP_TOP10", "", claim_tokens)
        if by_title:
            return {"replacement": by_title,
                    "note": f'an older edition ({year}); in the 2025 list, "{claim}" is '
                            f'{by_title} {index[by_title]["title"]}'}
    if year == "2021" and number in OWASP_2021:
        old_title, new_id = OWASP_2021[number]
        if claim_tokens and _overlap(claim_tokens, old_title) < 0.5:
            return {"replacement": None,
                    "note": f'an older edition (2021), and the title "{claim}" doesn\'t match '
                            f'{ref_id} ({old_title}) either'}
        return {"replacement": new_id,
                "note": f"an older edition (2021); {ref_id} {old_title} is "
                        f'{new_id} {index[new_id]["title"]} in the 2025 list'}
    return {"replacement": None, "note": f"an older edition ({year}); Fortis's data is the 2025 list"}


def _check_one(ref: Dict) -> Dict:
    framework, ref_id = ref["framework"], ref["id"]
    claim_tokens = _tokens(ref["claim"])
    result = dict(ref, status="verified", official_title="", url="", note="", replacement=None)

    if framework == "CVE":
        return _check_cve(ref, claim_tokens, result)

    if framework == "CIS_INVALID":
        result.update(framework="CIS_CONTROLS", status="invalid",
                      url="https://www.cisecurity.org/controls",
                      note="not a real CIS Controls ID: CIS Controls are numbered 1 to 18")
        return result

    if framework == "OWASP_TOP10" and not ref_id.endswith(":2025"):
        result.update(status="wrong_edition", url="https://owasp.org/Top10/2025/")
        result.update(_owasp_replacement(ref_id, ref["claim"], claim_tokens))
        return result

    if framework == "CIS_CONTROLS" and not 1 <= int(ref_id.split("-")[1]) <= 18:
        result.update(status="invalid", url="https://www.cisecurity.org/controls",
                      note="CIS Controls are numbered 1 to 18")
        return result

    index = load_index().get(framework, {})
    lookup_id = ref_id
    if framework == "MITRE_ATTACK" and ref_id not in index and "." in ref_id:
        lookup_id = ref_id.split(".")[0]  # sub-technique: check the parent technique
    entry = index.get(lookup_id)

    if entry is None:
        other = _best_other(framework, ref_id, claim_tokens) if claim_tokens else None
        note = "not in Fortis's data, so it can't be checked here"
        if other:
            note += f'; the title "{ref["claim"]}" belongs to {other} ({index[other]["title"]})'
            result["status"] = "wrong_title"
        else:
            result["status"] = "not_in_data"
        result.update(note=note, url=_official_url(framework, ref_id))
        return result

    result.update(official_title=entry["title"], url=_official_url(framework, ref_id, entry["url"]))
    if lookup_id != ref_id:
        result["official_title"] = f"{entry['title']} (parent technique {lookup_id})"
        result["note"] = f"sub-technique not in Fortis's data; checked parent {lookup_id}"

    if claim_tokens:
        title_score = _overlap(claim_tokens, entry["title"])
        text_score = _overlap(claim_tokens, entry["text"])
        other = _best_other(framework, lookup_id, claim_tokens)
        if ref["where"] == "after":
            wrong = title_score < 0.5 and not (text_score >= 0.8 and len(claim_tokens) >= 4)
        else:  # a heading before the ID is often a paraphrase: only flag clear swaps
            wrong = title_score < 0.5 and other is not None
        if wrong:
            result["status"] = "wrong_title"
            result["note"] = f'the answer calls it "{ref["claim"]}"' + (
                f'; that title belongs to {other} ({index[other]["title"]})' if other else "")
    return result


def _check_cve(ref: Dict, claim_tokens: List[str], result: Dict) -> Dict:
    url = f"https://nvd.nist.gov/vuln/detail/{ref['id']}"
    entry = load_kev()["entries"].get(ref["id"].upper())
    if entry is None:
        result.update(status="not_in_data", url=url,
                      note="not in CISA's Known Exploited Vulnerabilities list (Fortis's CVE data), "
                           "so it can't be checked here")
        return result
    title = _kev_title(entry)
    extra = f"added to KEV {entry.get('dateAdded', '')}"
    if (entry.get("knownRansomwareCampaignUse") or "").lower() == "known":
        extra += ", known ransomware use"
    result.update(official_title=f"{title} ({extra})", url=url)
    # a description in the answer that doesn't match the product, e.g. "Flash" for an Office CVE
    if claim_tokens and _overlap(claim_tokens, f"{entry.get('vendorProject', '')} {entry.get('product', '')} "
                                                f"{entry.get('vulnerabilityName', '')}") < 0.5:
        result.update(status="wrong_title", note=f'the answer calls it "{ref["claim"]}"')
    return result


_SEVERITY = {"invalid": 0, "wrong_title": 1, "wrong_edition": 2, "not_in_data": 3, "verified": 4}


def check_answer(answer: str, context: Optional[str] = None) -> List[Dict]:
    """One result per distinct reference, keeping the worst status if it appears twice.
    context: the question and document excerpts the model was given. If passed, each CVE
    is marked with whether it came from them ("grounded") or from the model's own knowledge."""
    results: Dict[Tuple[str, str], Dict] = {}
    context_upper = (context or "").upper()
    for ref in find_references(answer):
        checked = _check_one(ref)
        if checked["framework"] == "CVE" and context is not None:
            checked["grounded"] = checked["id"].upper() in context_upper
        key = (checked["framework"], checked["id"])
        if key not in results or _SEVERITY[checked["status"]] < _SEVERITY[results[key]["status"]]:
            results[key] = checked
    return sorted(results.values(), key=lambda r: _SEVERITY[r["status"]])


def summary(results: List[Dict]) -> Dict[str, float]:
    """Counts for my citation metric. Accuracy only uses references that could be checked."""
    counts = {s: sum(1 for r in results if r["status"] == s) for s in _SEVERITY}
    checkable = counts["verified"] + counts["wrong_title"] + counts["wrong_edition"] + counts["invalid"]
    counts["total"] = len(results)
    counts["checkable"] = checkable
    counts["accuracy"] = round(counts["verified"] / checkable, 3) if checkable else None
    counts["cve_not_grounded"] = sum(1 for r in results if r.get("grounded") is False)
    return counts


_ICONS = {"verified": "✅", "wrong_title": "⚠️", "wrong_edition": "⚠️", "invalid": "❌", "not_in_data": "❓"}
MAX_LISTED = 15


def format_section(results: List[Dict]) -> str:
    """Markdown 'Reference check' section to add under an answer ("" if no references)."""
    if not results:
        return ""
    s = summary(results)
    lines = [
        "\n\n---\n**Reference check** (checked against Fortis's built-in framework data): "
        f"{s['verified']} verified, {s['wrong_title'] + s['wrong_edition'] + s['invalid']} to fix, "
        f"{s['not_in_data']} not in Fortis's data"
        + (f", {s['cve_not_grounded']} CVE(s) not in your documents" if s["cve_not_grounded"] else "")
    ]
    for r in results[:MAX_LISTED]:
        framework_name = DISPLAY_NAMES.get(r["framework"], r["framework"])
        name = r["id"] if r["id"].startswith(framework_name) else f"{framework_name} {r['id']}"
        link = f" · [source]({r['url']})" if r.get("url") else ""
        if r["status"] == "verified":
            detail = r["official_title"] + (f" ({r['note']})" if r["note"] else "")
        elif r["status"] == "wrong_title" and r["official_title"]:
            detail = f"{r['note']}, but {r['id']} is **{r['official_title']}**"
        else:
            detail = r["note"]
        if r.get("grounded") is False:
            detail += ". ⚠️ Not in your documents: it comes from the model's own knowledge, so check it"
        lines.append(f"- {_ICONS[r['status']]} {name}: {detail}{link}")
    if len(results) > MAX_LISTED:
        lines.append(f"- … and {len(results) - MAX_LISTED} more")
    return "\n".join(lines)
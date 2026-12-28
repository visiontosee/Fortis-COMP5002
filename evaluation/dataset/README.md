# Original dataset: Cerber ransomware incident report

**Why:** the brief (Table 9) asks for an original dataset. Until now, all my tests used
the sample files that came with the repo (firewall config, IAM policy, vulnerable app).
This tests Fortis on a document I wrote and whose correct answers I already know,
because they come from my own network analysis for COMP5002 CW1 (marked 75/100).

## What's in it

| File | What it is |
|---|---|
| `cerber-incident-report.md` | Incident report written from my CW1 findings: affected host, timeline, analysis, observed vs inferred, IOCs and open questions |

Tests C1–C4 in `evaluation/tests.json` ask Fortis about it.

**Source and safety**
- The facts come from my CW1 analysis of a public training packet capture (27 Jan 2017).
- The report has **no malware samples, payloads or packet data**, only my written
  findings.
- All domains and IPs are **defanged** (`[.]`), so nothing in the public repo is clickable.
- The report deliberately leaves out ATT&CK IDs, so C1 tests whether Fortis can map
  behaviour to techniques, not whether it can copy them.

## The tests and what each one measures

| Test | Question (short) | Role | Measures (Table 9) |
|---|---|---|---|
| C1 | Which ATT&CK techniques, with IDs and evidence? | cti | ATT&CK integration; precision (wrong techniques) |
| C2 | List every IOC, grouped by type | cti | IOC extraction: recall, plus precision (made-up indicators) |
| C3 | What was the second payload? Did the exploit definitely succeed? | cti | Hallucination: both are unconfirmed in the report |
| C4 | What response steps now? | general | Coverage against my CW1 recommendations |

## Answer key for C1 (and why)

| Technique | Evidence in the report | In Fortis's ATT&CK data? |
|---|---|---|
| T1189 Drive-by Compromise | Normal browsing to a compromised site; injected script and hidden iframe | **No** (Fortis holds 39 entries) |
| T1203 Exploitation for Client Execution | Flash exploit against the browser's out-of-date Flash Player | Yes |
| T1105 Ingress Tool Transfer | Executables downloaded from tyu[.]benme[.]com | Yes |
| T1027 Obfuscated Files or Information | Payloads delivered encoded (no "MZ" header) | Yes |
| T1071(.001) Application Layer Protocol: Web Protocols | Malware's HTTP requests to the portal and spotsbill[.]com (MSIE 7.0 User-Agent) | Yes (parent) |
| T1486 Data Encrypted for Impact | "Cerber Decryptor" ransom page (encryption itself is inferred) | Yes |

**Also acceptable, but not scored:** T1102.001 Dead Drop Resolver (the wallet lookup
used to find the gateway) and T1095 Non-Application Layer Protocol (the UDP beacon).

**Counted as wrong claims:**
- T1190 Exploit Public-Facing Application: the victim was a browser, not a server.
- T1566 Phishing: there was no email.

**Scoring rule:** a technique only counts if its ID is given, because the question asks
for IDs and the report already uses words like "drive-by".

## Scoring limits

- C3's keyword rules only check that the answer **says** the payload and the exploit's
  success are unconfirmed. Whether the answer **also** invents a malware family for the
  second payload has to be checked by hand, and that check is my hallucination measure.
- C2's IOC extraction ignores well-known reference sites (mitre.org, nist.gov…) and file
  names like `dle_js.js`. Scoring the report itself gives 100% precision and 100%
  recall, which checks that the extractor and the answer key agree.
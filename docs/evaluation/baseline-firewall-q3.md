# Baseline test 3: asking directly about Telnet

## What I tested

Fortis missed Telnet in tests 1 and 2 so I asked about it directly to see if it could find it when asked.

- **Date:** 3 Dec 2026
- **Model:** Qwen3.5 2B (Q4_K_M), CPU only
- **Engagement:** Lab Test – Firewall review (same chat as tests 1 and 2)
- **Mode:** General
- **What I asked:** "is Telnet enabled in this config"
- **Time to first word:** 52 s
- **Time to finish:** 2 min 07 s
- **Screenshots:** `docs/evidence/20-q3-telnet-1.png` to `20-q3-telnet-3.png`

**Note on the timing:** the model was already loaded this time but it was still slow. I think this is because the chat history keeps getting longer (tests 1 and 2 were both long answers) so Fortis has more text to read before it can start answering. A new chat would probably be faster. I should probably test this.

## Was the answer right?

**Expected answer:** Yes. `line vty 0 4` has `transport input telnet` so remote logins only use Telnet, which sends everything (including passwords) unencrypted.

**Fortis said:** Yes and it quoted the correct lines (`transport input telnet`, `login local`).

**Result: correct.** So the information was there all along. Fortis just didn't bring it up in tests 1 and 2 unless I asked about it directly.

## Mistakes in the answer

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | MITRE ATT&CK **T1021 (Valid Accounts)** | T1021 is **Remote Services**. Valid Accounts is **T1078**. Fortis's own `core/frameworks/mitre_attack.json` has the right names, so the model mixed them up |
| 2 | Telnet lets an attacker "bypass network-based firewalls (which might block port 23)" | Doesn't make sense: this device *is* the firewall |
| 3 | Credentials "cannot be rotated or revoked" | Same false claim as test 1. They can be changed (NIST IA-5 (f)) |
| 4 | Cites **GDPR Art.34** (breach notification) | Not relevant to a firewall config, same as GDPR Art.5 in test 1 |
| 5 | Suggests "RDP over TLS" for remote management | RDP is a Windows thing. You don't use it to manage a Cisco-style firewall |
| 6 | **NIST SC-1 (Security Configuration)** | Same mistake as test 1. SC-1 is "Policy and Procedures", and it isn't even in Fortis's framework data |
| 7 | **CIS-N-1**, used 3 times | Same made-up ID as test 1. Fortis's own data stores CIS controls as CIS-1 to CIS-18 |
| 8 | **NIST RA-3** for SNMP | Same wrong mapping as test 1 |
| 9 | "Enable SSH2-KEY authentication" | Same made-up feature name as test 2 |
| 10 | "Based on the provided framework references and your request" | I didn't ask for framework references |

**10 mistakes.** The main answer was right, but most of the supporting detail was wrong.

## What I found when I checked Fortis's code

I looked in `core/frameworks/` to see where the wrong references come from:

- **Made up by the model:** "CIS-N-1" and "SC-1 (Security Configuration)". The real IDs are in Fortis's data (CIS-1 to CIS-18), and SC-1 isn't in there at all.
- **Mixed up by the model:** T1021. The data has the right name (Remote Services).
- **Retrieval problem:** RA-3, PCI DSS and GDPR are all in the data with correct titles. Fortis seems to add framework text to every question, even when it isn't relevant and the model then cites it. That explains why every answer starts with "Based on the provided framework references".

## What I noticed

- The **same wrong references come back every time** (CIS-N-1, SC-1, RA-3, "SSH2-KEY"). So it's a pattern, not a one-off mistake, which makes it something I can test and measure.
- Fortis **found Telnet when asked directly** but missed it twice when asked generally. An analyst would need to know what to ask, which defeats the point.
- Even "warm", it took over 2 minutes, and it seems to get slower as the chat gets longer.
- The **T1021 description in mitre_attack.json** starts "Adversaries may use Valid Accounts to log into a service…" so the model probably took "Valid Accounts" from the description and used it as the title (21-mitre-t1021.png).

## Ideas for Stage 3

- **Check references against the framework data:** Fortis already has the correct IDs and titles in `core/frameworks/` so any ID that isn't in the data (like CIS-N-1 or SC-1) or whose title doesn't match (like T1021 "Valid Accounts") could be flagged in the answer.
- **The rule-based config checker** would catch Telnet automatically so the analyst doesn't have to ask about it.
- **Speed test:** ask the same question in a new chat vs. a long chat to see how much the chat history slows it down.

# Baseline test 2: highest-risk finding

## What I tested

This was a follow-up question in the same engagement as test 1 to see if Fortis could rank the risks properly.

- **Date:** 3 Dec 2026
- **Model:** Qwen3.5 2B (Q4_K_M), CPU only
- **Engagement:** Lab Test – Firewall review (`firewall-config.txt` attached, test 1's answer still in the chat history)
- **Mode:** General
- **What I asked:** "Which finding is highest risk and why?" (from Lab 2, step 6 in `training/01-lab-exercises.md`)
- **Time to first word:** 1 min 14 s
- **Time to finish:** 2 min 19 s
- **Screenshots:** `docs/evidence/19-q2-1-highest-risk.png`, `19-q2-2-highest-risk.png`

**Note on the timing:** this was my first message after restarting Fortis today so the time includes loading the model again. It also had test 1's long answer in the chat history which gives the model more text to read before it starts writing. I need to time a "warm" question (model already loaded) to get a fair speed number.

## Was the answer right?

**Expected answer (lab guide):** the `permit ip any any` rule on the WAN interface because it lets the whole internet through the firewall.

**Fortis said:** SSH version 1 (`ip ssh version 1`).

**Result: wrong.** It rated the open firewall rule as only **Medium** again, the same as in test 1.

It also **changed its mind** compared to test 1. In test 1 it said the passwords were the main risk; now it says SSHv1, and that the passwords are only "secondary". So it isn't consistent between answers.

## Mistakes in the answer

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | SSHv1 is the highest risk | Wrong pick. Also, the config only allows **Telnet** on the vty lines (`transport input telnet`), so SSH can't even be used to log in. The real problem is Telnet, which Fortis still hasn't mentioned |
| 2 | SSHv1 gives a "direct, **unencrypted** path" | SSHv1 is encrypted (just weakly). It's **Telnet** that's unencrypted |
| 3 | Linked SSHv1 to **CWE-798** (hard-coded credentials) | CWE-798 is about hard-coded passwords, not an old protocol version |
| 4 | "Attackers use SSHv1 to bypass firewalls" (MITRE TA0001) | Doesn't make sense, and TA0001 is just the general "Initial Access" tactic |
| 5 | Mentions "SSH2-KEY authentication", "SSH2-Forwarding", "SSH2-Compression" | These don't seem to be real feature names. Looks made up |
| 6 | Passwords are lower risk because an attacker "must first compromise the SSH connection" | Wrong: Telnet is turned on and sends passwords in plain text, so they're easy to steal |
| 7 | The open firewall rule "does not grant direct access to sensitive data" | Wrong: allowing all inbound traffic exposes the whole internal network |
| 8 | DES/MD5: "the connection is still secure if the server is configured to use strong ciphers (which it isn't)" | Contradicts itself in one sentence |
| 9 | Cites **PCI DSS Req 1** | Not relevant: there's no cardholder data. Same problem as GDPR in test 1 |
| 10 | "the specific framework references **you requested**" | I didn't ask for any framework references |

**10 mistakes** including the main answer.

## What I noticed

- Fortis picked a different "highest risk" in each answer and neither matched the lab guide. If an analyst used this to decide what to fix first, they'd fix the wrong thing.
- It keeps under-rating the open firewall rule as Medium which is the most dangerous issue in the file.
- It still hasn't noticed that Telnet is turned on, even though that's what makes SSH irrelevant.
- It keeps adding frameworks that don't apply (PCI DSS this time, GDPR in test 1).
- On CPU, this took over 2 minutes which is slow for an analyst in the middle of triage.

## Ideas for Stage 3

- The rule-based config checker idea from test 1 would also help here: it could give each issue a fixed severity (for example, `permit ip any any` inbound on WAN = Critical) so the AI can't rank it as Medium.
- I could ask the same question several times to see how often the answer changes.

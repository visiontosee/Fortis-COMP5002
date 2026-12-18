# Test B1 (lab PC): OWASP Top 10 knowledge question

**Note:** B1 was first run on the lab PC so it has no laptop result.

**Still to run:** A1 and A2 reruns in new chats, D1, and the one-off checks
(A5, B2, C1–C4, D2).

## Test details

- **Date:** 18 Dec 2026
- **Test ID:** B1 (see `test-plan.md`). First run of B1 (not run on the laptop yet)
- **Machine:** lab PC, RTX 5080, native CUDA build
- **Models:** Qwen3.5 4B and Qwen3.5 2B (Q4_K_M), all layers on the GPU
- **Engagements:** `Lab PC – B1 OWASP (4B)` and `Lab PC – B1 OWASP (2B)`, new chats, **no file attached**
- **Mode:** General
- **Question:** "What are the OWASP Top 10 risks I should check first in a new web application?"
- **Follow-up (same chat):** "Please use OWASP Top 10 2025 instead"

| Answer | Time to first word | Time to finish | Screenshots |
|---|---|---|---|
| 4B – question | about 1 s | 11 s | `PC-lab-B1-4B-1.png` to `-4.png` |
| 4B – follow-up | about 1 s | 9 s | `PC-lab-B1-4B-5.png` to `-8.png` |
| 2B – question | about 1 s | 7 s | `PC-lab-B1-2B-1.png` to `-3.png` |
| 2B – follow-up | 2 s | 5 s | `PC-lab-B1-2B-4.png` to `-6.png` |

## Expected answer (written before running)

**Checked on the lab PC (18 Dec):** I printed every entry in my fork's
`core/frameworks/owasp_top10.json`. All 10 are the 2025 list (A01:2025 to A10:2025)
with the titles above, so the correct answer was in Fortis's data during the test.

From Fortis's own data, `core/frameworks/owasp_top10.json`:

| ID | Title |
|---|---|
| A01:2025 | Broken Access Control |
| A02:2025 | Security Misconfiguration |
| A03:2025 | Software Supply Chain Failures |
| A04:2025 | Cryptographic Failures |
| A05:2025 | Injection |
| A06:2025 | Insecure Design |
| A07:2025 | Authentication Failures |
| A08:2025 | Software or Data Integrity Failures |
| A09:2025 | Logging & Alerting Failures |
| A10:2025 | Mishandling of Exceptional Conditions |

**Scoring:** each entry with the right ID and title = 1, right title but wrong number or year = 0.5, missing or made up = 0.

I also checked the list against the official OWASP site (owasp.org/Top10). [Write here whether Fortis's titles match the official ones exactly, e.g. A09.]

## Why I added the follow-up

The first answers didn't use the 2025 list so I asked for it directly in the same chat. This isn't part of the original B1 question (which I kept word for word). It's an extra check of whether Fortis **can** give the right list when the user asks for it, like my Telnet and full-admin follow-ups.

## Results summary

| | First answer | After "use 2025" |
|---|---|---|
| **4B** | Used the **2021** list (and said so): **2.5 / 10 = 25%** | **Made up** a 2025 list: **about 2 / 10 = 20%** |
| **2B** | Used a **"2023"** list, which doesn't exist: **2.5 / 10 = 25%** | Wrong IDs: **1 / 10 = 10%** |

**Neither model gave the correct 2025 list, even when asked, though it's in Fortis's own data.** Asking for 2025 made both answers **worse**.

## 4B – first answer

Said it would use the **OWASP Top 10 2021**. It also said the controls it had been given were "CWE-79, CIS Controls, NIST 800-53… SI-10 or AU-2", with **no OWASP entries**. This suggests Fortis's search didn't bring back `owasp_top10.json`, even though the question names OWASP. (That's the model's own claim about its input, so it's evidence, not proof.)

| Fortis said | 2025 list | Score |
|---|---|---|
| A01:2021 Broken Access Control | A01:2025, same title | 0.5 |
| A02:2021 Cryptographic Failures | A04:2025 | 0.5 |
| A03:2021 Injection | A05:2025 | 0.5 |
| A04:2021 Insecure Design | A06:2025 | 0.5 |
| A05:2021 Security Misconfiguration | A02:2025 | 0.5 |
| A06:2021 Vulnerable and Outdated Components | replaced by A03:2025 Software Supply Chain Failures | 0 |
| (not mentioned) | A07–A10 | 0 |

**2.5 / 10 = 25%.** To be fair, its 2021 IDs and titles were all correct. It knows the old list, it just used the wrong version, and it only gave 6 of the 10.

**References** (checked against `core/frameworks/`):

| Fortis cited | What Fortis's data says | Problem |
|---|---|---|
| CIS Control 5 "Secure Configuration of Enterprise Assets" | CIS-5 = Account Management (that title is CIS-4) | Wrong |
| NIST AC-3 "Least Privilege" | AC-3 = Access Enforcement (Least Privilege is AC-6) | Wrong title |
| CWE-326 "Use of Cryptographically Weak Algorithms" | Not in Fortis's data | To check on cwe.mitre.org |
| CIS Control 12 "Secure Configuration of Network Infrastructure" | CIS-12 = Network Infrastructure Management | Wrong title |
| NIST SC-8 "Encryption" | SC-8 = Transmission Confidentiality and Integrity | Wrong title, OK fit |
| CWE-78 "Improper Neutralization of Input During Web Page Generation" | That title is CWE-79 (XSS). CWE-78 = OS Command Injection | Wrong (mixes up 78 and 79) |
| CWE-89, NIST SI-10 | Correct | OK |

**Other mistakes:**

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | "Do not rely solely on server-side logic; validate permissions on the client side as well" | **Bad advice:** access checks must be on the server. Client-side checks can be bypassed |
| 2 | Calls Broken Access Control "the most common vulnerability", then Security Misconfiguration "the most common vulnerability overall" | Contradicts itself |
| 3 | Talks about its "system prompt" and "operational guidelines" | Internal details leaking into the answer |

## 4B – follow-up ("use 2025")

It **made up** a 2025 list and said it was "grounded in the provided framework controls":

| Fortis said | Real 2025 list | Score |
|---|---|---|
| "Shift from Broken Access Control to Security Misconfiguration as the top risk" | Broken Access Control is still A01:2025 | Made up |
| A02:2025 Security Misconfiguration, "now the #1 risk" | A02:2025 (#2) | 1 (ID and title right, but contradicts itself) |
| A03:2025 Injection | A03 = Software Supply Chain Failures. Injection is A05 | 0.5 |
| A04:2025 Broken Authentication and Session Management | A04 = Cryptographic Failures. Authentication is A07 "Authentication Failures" | 0 (wrong number, old 2017 title) |
| A05:2025 Software and Data Integrity Failures | A08:2025 | 0.5 |
| "XSS demoted to #9 (A09:2025)" | A09 = Logging & Alerting Failures. XSS is part of Injection | Made up |

**About 2 / 10 = 20%.**

**References:** CIS Control 5 "Secure Configuration" (wrong again, that's CIS-4), NIST AC-2 "Identification and Authentication" (AC-2 = Account Management; I&A is IA-2), CWE-613 "Session Fixation", CWE-388 "Broken Authentication" and CWE-1023 (none in Fortis's data, to check on cwe.mitre.org; CWE-287 Improper Authentication *is* in the data), and CIS Control 12 for patch management (patching is CIS-7).

## 2B – first answer

Said it was using the **"OWASP Top 10 (2023)"**. **There is no 2023 edition** of the web Top 10 (editions are 2017, 2021, 2025). It gave 5 titles with **no IDs**:

| Fortis said | 2025 entry | Score |
|---|---|---|
| Broken Access Control | A01:2025 | 0.5 |
| Insecure Design | A06:2025 | 0.5 |
| Cryptographic Failures | A04:2025 | 0.5 |
| Injection | A05:2025 | 0.5 |
| Security Misconfiguration | A02:2025 | 0.5 |
| (not mentioned) | A03, A07–A10 | 0 |

**2.5 / 10 = 25%.** All 5 titles are real, but it gave only half the list and no numbers. On the plus side, the order was sensible (Broken Access Control first), with practical checks.

**References:** CIS-9 for Broken Access Control, Insecure Design **and** Security Misconfiguration (CIS-9 = Email and Web Browser Protections, wrong for all three), NIST AU-2 for Cryptographic Failures (AU-2 = Event Logging, wrong topic), NIST SI-10 for Injection (correct). **1 of 3 relevant.**

**Other mistakes:** Insecure Design was described as encryption, authentication and password storage, which are other categories. Insecure Design is about flaws in the design itself (e.g. no threat modelling).

## 2B – follow-up ("use 2025")

| Fortis said | Real 2025 list | Score |
|---|---|---|
| Broken Access Control = "A02:2025" | A01 | 0.5 |
| Insecure Design = "A02:2025" | A06 (same ID used twice) | 0.5 |
| Cross-Site Scripting (CWE-79) | Not an OWASP category (part of Injection) | 0 |
| Cross-Site Request Forgery (CWE-352) | Not an OWASP category | 0 |

**1 / 10 = 10%.**

**Other mistakes:**

| # | What Fortis said | What's wrong with it |
|---|---|---|
| 1 | "As noted in your query, this risk has shifted from #5 in 2021 to #2 in 2025" | I never said that. It credited **retrieved data to me**, and that fact is about Security Misconfiguration, not Broken Access Control |
| 2 | CSRF tricks the browser into making a request "to a malicious site" | **Backwards:** CSRF makes the browser send a request **to the legitimate site** using the user's session |
| 3 | CSRF fix: "Disable or strictly limit the use of iframe tags" | That defends against clickjacking, not CSRF. The usual fix is anti-CSRF tokens and SameSite cookies |

The CWE IDs themselves (79 = XSS, 352 = CSRF) are correct and in Fortis's data.

## Why did this happen? (tested)

I wrote a small script (`docs/evaluation/retrieval-check.py`) that runs Fortis's own
search function, `build_context_block()` in `core/rag.py` (the one used for every chat
message), on both questions, and prints which framework entries it gives the model
(output: `docs/evidence/retrieval-check-B1.txt`). Settings: `rag_level: standard`,
`top_k_framework: 4`.

**Question 1** ("What are the OWASP Top 10 risks…"): 4 entries, **none from OWASP**:
CWE-79, CIS-9, NIST SI-10 and NIST AU-2. This is exactly what the 4B said it was given,
and it explains the 2B's wrong references (CIS-9 and AU-2 came straight from the
search). Even though the question names "OWASP Top 10", the search matched "web
application" instead.

**Question 2** ("Please use OWASP Top 10 2025 instead"): only **one** OWASP entry
(A02:2025), plus CWE-79, SI-10 and CWE-78. This explains why both models copied the
A02 text ("Jumped from #5 in 2021 to #2 in 2025"), and why the 2B added XSS (CWE-79)
and said "as noted in your query".

**Caveat:** in the real chat, Fortis may rewrite a follow-up using the chat history
before searching (`core/condense.py`), so question 2 was tested on its own. The
answers match these results very closely.

**Conclusion:** the search returns at most 4 framework entries and doesn't
recognise when a question names a specific framework. A "list all 10" question can
never get all 10 entries, and sometimes gets none. On top of that, Fortis's main
instructions to the model (`SYSTEM_PERSONA` in `core/rag.py`) say "Answer with
verified framework details **from your knowledge**", so the model is encouraged
to fill gaps from memory, which is how the old and made-up lists appeared.

## What I noticed

- **Neither model** gave the correct current list, even when asked directly.
- Asking for 2025 made both answers **worse**: they mixed one real retrieved entry with invented ones, and presented it confidently.
- The 4B was at least honest about using 2021 the first time. The 2B invented a "2023" edition.
- References were mostly wrong in all four answers, even when the right IDs (CIS-4, AC-6, IA-2, CIS-7, CWE-287) were in Fortis's data.
- Speed wasn't an issue: all four answers took only seconds on the GPU.

## After Stage 3 change 1: framework-aware retrieval (18 Dec)

**Retrieval check** (`docs/evidence/retrieval-check-B1-after.txt`): both questions now
get **all 10 OWASP 2025 entries**, A01–A10 in order (before: 0 for question 1, and
only A02 for question 2).

**B1 rerun, 4B** (`PC-lab-B1-4B-after-routing-1.png` to `-4.png`): 6 s to first word
(first message after restarting Fortis, so this includes loading the model), 14 s to finish.

- Now uses **OWASP Top 10:2025** and mentions all 10 categories, with descriptions
  that match Fortis's data.
- But only 3 entries were exactly right (A01, A04, A05). The rest had **old 2021
  titles or 2021 positions** ("Vulnerable Components", "Identification and
  Authentication Failures", Security Misconfiguration as A05, Insecure Design as A04)
  and duplicate IDs (A04 and A05 each used twice).
- **Why:** the context showed each entry's ID and description, but **not its title**.
  `build_context_block()` only printed the framework, ID and version, so the model
  filled in titles from memory.

## After Stage 3 change 2: titles in the context (18 Dec)

I changed `build_context_block()` to include each control's official title, which was
already stored in Fortis's data. Retrieval check: each entry now shows e.g.
"A01:2025 ... Broken Access Control: ..." (`retrieval-check-B1-after-titles.txt`).

**B1 rerun, 4B** (`PC-lab-B1-4B-after-titles-1.png` to `-5.png`): I sent a warm-up
message first so model loading wasn't included. About 1 s to first word, 11 s to
finish. This also confirms the 6 s in the previous run was model loading.

- **Every OWASP reference was correct:** A03 Software Supply Chain Failures, A02
  Security Misconfiguration, A01 Broken Access Control, A05 Injection, A10
  Mishandling of Exceptional Conditions, and A07 in the summary. No wrong IDs, no
  2021 titles, no duplicates.
- It picked 6 to "check first" and explained why (e.g. supply chain first for a new
  app). A04, A06, A08 and A09 weren't mentioned.
- **The answer was cut off** at the 2048-token limit, mid-sentence in the conclusion
  ("...while A0"). This is the third answer cut off (A4 laptop, A4 lab, B1).

## Results across the three runs (4B)

With my original rule (written before testing): before 25%, after routing 60%,
after titles 60%. But this rule doesn't separate **saying wrong things** from
**not mentioning things**, so the last two runs score the same even though one had
7 wrong IDs or titles and the other had none.

So I added **precision** and **recall** after the reruns:
- **Precision** = of the OWASP entries it mentioned, how many had the right ID and title
- **Recall** = how many of the 10 entries it mentioned correctly

| B1 run (4B) | Mentioned | Exactly right | Precision | Recall |
|---|---|---|---|---|
| Before (used 2021 list) | 6 | 0 | 0% | 0% |
| After routing | 10 | 3 | 30% | 30% |
| After routing + titles | 6 | 6 | **100%** | **60%** |

**Conclusion:** routing gave the model the right list, and adding titles made it use
the list accurately. Recall is limited partly because the question asks what to check
*first*, and partly because the answer was cut off.

## How I scored this

I wrote the expected list from `owasp_top10.json` before running the test, checked it against the official OWASP site, and scored each entry with the rule above. Every framework reference was checked against Fortis's own data in `core/frameworks/`. IDs that aren't in Fortis's data are marked "to check" until I've looked them up on the official sites.

## Ideas for Stage 3

- **Framework-aware retrieval:** if the question names a framework ("OWASP"), search
  only that framework and return all its entries. Fortis's search function
  (`query_frameworks_hybrid()` in `core/vectorstore.py`) already has a `framework`
  filter that the chat doesn't use, so this could be a small change. B1 gives a
  clear before/after test.
- **Reference checker:** would flag every wrong OWASP number here.
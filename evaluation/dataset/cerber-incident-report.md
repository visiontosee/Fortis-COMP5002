# Incident report: Cerber ransomware infection on Stewie-PC

**Prepared by:** Nora Altuwaijri (from my own network analysis for COMP5002 CW1)
**Evidence:** packet capture of 6,033 packets, 22:53:08 to 22:59:51 UTC, 27 January 2017, analysed in Wireshark
**Severity:** High
**Status:** Host compromised; incident escalated for response

All domains and IP addresses below are defanged (dots written as `[.]`) so they cannot be clicked or resolved by accident.

## 1. Summary

On 27 January 2017, the Windows 7 workstation Stewie-PC (172.16.4[.]193) visited a compromised website from an ordinary Bing search. A script injected into that page redirected the browser, with no user action, to an exploit kit. The kit targeted an out-of-date Flash Player and delivered encoded executables within 29 seconds of the page loading. A few seconds after the downloads, the host started sending a distinctive UDP beacon, and less than three minutes after first contact with the exploit kit, the browser showed a "Cerber Decryptor" ransom payment page.

## 2. Affected system

| Field | Value |
|---|---|
| Host name | Stewie-PC (from DHCP, frame 19) |
| IP address | 172.16.4[.]193 (the only internal host in the capture) |
| MAC address | 5c:26:0a:02:a8:e4 |
| Operating system / browser | Windows 7, Internet Explorer 11 (from the User-Agent) |
| Vulnerable software | Adobe Flash Player 19.0.0.185, well out of date (update check, frame 3174) |

## 3. Timeline (UTC)

| Time | Frame | Event |
|---|---|---|
| 22:54:41 | 2632 | User opens www[.]homeimprovement[.]com from a Bing search |
| 22:54:42 | 2806 | The page loads `/engine/classes/js/dle_js.js` from retrotip[.]visionurbana[.]com[.]ve, which writes a hidden, off-screen iframe |
| 22:54:43 | 2852 | The iframe loads the exploit kit landing page at tyu[.]benme[.]com |
| 22:55:05 | 3155 | Flash exploit delivered by tyu[.]benme[.]com |
| 22:55:10 to 22:55:13 | 3422, 3969 | Two encoded executables delivered by tyu[.]benme[.]com; spotsbill[.]com contacted |
| 22:55:17 | — | UDP beacon starts: 1,152 one-way packets to 576 sequential addresses on port 6892 |
| 22:55:27 | 5133 | Bitcoin wallet lookup via api[.]blockcypher[.]com |
| 22:55:28 | 5168 | Ransom portal p27dokhpz2n7nvgr[.]1jw2lx[.]top contacted |
| 22:55:51 | 5269 | User returns to the compromised site; the exploit kit attacks again (same 165 kB payload delivered again, frame 5876) |
| 22:56:54 | 5982 | Browser shows the "Cerber Decryptor" payment page |

## 4. Analysis

**Delivery.** This was a drive-by download. The compromised site carried an injected script (the "gate") that added a hidden iframe pointing at the exploit kit. The kit's URL parameters match published descriptions of the RIG exploit kit. No user action was needed beyond normal browsing.

**Payloads.** Three executable downloads came from tyu[.]benme[.]com: two identical files of 165,376 bytes (frames 3422 and 5876, one per attack round) and one different file of 500,096 bytes (frame 3969). None of them start with the normal Windows executable header ("MZ", bytes `4d 5a`); the first bytes are `3d 7c 69 7e`. They were delivered encoded, so their hashes will not match malware databases as captured.

**Malware family.** Two independent lines of evidence identify Cerber ransomware:
1. The ransom portal page is titled "Cerber Decryptor" and shows Bitcoin payment instructions.
2. Behaviour: one-way UDP packets to port 6892 at hundreds of sequential addresses, followed by a lookup of the Bitcoin wallet 17gd1msp5FnMcEMF1MitTNSsYs7w7AQyCt, which published research lists as hard-coded in Cerber and used to find its current `.top` gateway to a Tor-hosted payment site.

The portal, wallet and spotsbill[.]com requests use an old "MSIE 7.0" User-Agent instead of the user's IE11 string, which shows that the malware made them, not the user.

## 5. What is observed and what is inferred

- **Observed in the traffic:** the redirect chain, the exploit kit pages, the executable downloads, the UDP beacon, the wallet lookup and the "Cerber Decryptor" page.
- **Inferred, not observed:** that the Flash exploit actually ran on the host. Network data cannot show what happens inside the PC. The downloads, beacon and ransom page that followed only make sense if it did, but evidence from the host itself (memory, disk, logs) is needed to prove it.
- **Not identified:** the purpose of the second, 500 kB payload, and the purpose of the spotsbill[.]com check-in. Both are unconfirmed.
- **Not observed:** file encryption itself. The ransom page strongly suggests it, but which files were encrypted must be confirmed on the host and on any file shares it could reach.

## 6. Indicators of compromise

| Indicator | Type | Role |
|---|---|---|
| www[.]homeimprovement[.]com (104.28.18[.]74) | Domain / IP | Compromised website |
| retrotip[.]visionurbana[.]com[.]ve (139.59.160[.]143) | Domain / IP | Gate hosting the injected script |
| /engine/classes/js/dle_js.js | URL path | Gate script that writes the hidden iframe |
| tyu[.]benme[.]com (194.87.234[.]129) | Domain / IP | Exploit kit: landing page, Flash exploit, payloads |
| spotsbill[.]com (5.188.223[.]104) | Domain / IP | Post-infection check-in, purpose unconfirmed |
| UDP port 6892 to 90.2.1[.]0/27, 90.3.1[.]0/27, 91.239.24[.]0/23 | Network pattern | Cerber beacon |
| 17gd1msp5FnMcEMF1MitTNSsYs7w7AQyCt (looked up via api[.]blockcypher[.]com) | Bitcoin address | Hard-coded Cerber wallet used to locate the payment gateway |
| p27dokhpz2n7nvgr[.]1jw2lx[.]top (198.105.121[.]50) | Domain / IP | Gateway to Cerber's Tor-hosted payment site |
| EE7E-AD39-7D8C-080C-18BF | Victim ID | Path on the payment portal |

## 7. Open questions for the response team

1. What does the second (500 kB) payload do?
2. Which files on Stewie-PC and on reachable shares were encrypted?
3. Did any other host visit the compromised site or contact the indicators above?
"""Answer health check (Stage 3 enhancement).

Why: in testing, answers were cut off at the 2048-token limit with no warning
(A4 on the laptop, A4 on the lab PC, B1 after my retrieval changes), and one
answer got stuck repeating "0" until it hit the limit (A3, 2B, run 1).
In both cases Fortis showed the broken answer as if it was complete, so an
analyst could miss that findings or fixes were missing.

What this does:
- find_loop() spots an answer that has started repeating the same short
  text over and over, so the chat can stop it early instead of letting it
  run to the limit.
- find_repeated_sentence() spots the longer kind of loop: the same sentence
  written again and again ("It is T1078.003 is not the right technique." x50,
  C2 on 26 Dec). find_loop() misses these because the repeat is longer than 20
  characters and other text sits between the copies. 2 of 60 harness answers had
  one, and auto-continue made one worse by continuing the loop.
- warning() builds a short note that is added to the end of the answer when
  it was cut off by the length limit or stopped because of a loop.

Kept separate from the chat code so the rules can be changed or swapped.
"""
import re

# A short pattern (1-20 characters) repeated this many times in a row counts
# as a loop. The real loop I saw was "0" repeated about 2,000 times.
LOOP_MIN_REPEATS = 25
_LOOP_RE = re.compile(r"(.{1,20}?)\1{%d,}" % (LOOP_MIN_REPEATS - 1), re.DOTALL)

# A sentence (at least 30 characters, so short phrases like "No." don't count)
# repeated this many times in the last part of the answer counts as a loop.
SENTENCE_MIN_REPEATS = 6
SENTENCE_MIN_LENGTH = 30
SENTENCE_WINDOW = 3000  # characters
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_MARKDOWN = re.compile(r"[*_`#>|]+")

TRUNCATED_NOTE = (
    "\n\n---\n⚠️ **Fortis note:** this answer was cut off because it reached the "
    "maximum answer length, so some findings or fixes may be missing. Ask Fortis to "
    "continue, or ask about one part at a time."
)
LOOP_NOTE = (
    "\n\n---\n⚠️ **Fortis note:** this answer started repeating the same text, so "
    "Fortis stopped it. Treat the answer above with care and try asking again."
)


def find_loop(text: str) -> bool:
    """True if the end of the text is one short pattern repeated many times.

    Patterns made only of symbols or spaces are ignored, so normal markdown
    like '----------' table lines or '==========' headings doesn't count.
    """
    tail = (text or "")[-800:]
    for match in _LOOP_RE.finditer(tail):
        if any(ch.isalnum() for ch in match.group(1)):
            return True
    return False


def find_repeated_sentence(text: str) -> bool:
    """True if one sentence appears SENTENCE_MIN_REPEATS or more times near the end.
    Markdown symbols and spacing are ignored, so "**T1059.004**" and "T1059.004" match."""
    counts = {}
    for sentence in _SENTENCE_SPLIT.split((text or "")[-SENTENCE_WINDOW:]):
        key = " ".join(_MARKDOWN.sub("", sentence).split()).lower()
        if len(key) >= SENTENCE_MIN_LENGTH and any(ch.isalpha() for ch in key):
            counts[key] = counts.get(key, 0) + 1
            if counts[key] >= SENTENCE_MIN_REPEATS:
                return True
    return False


def warning(finish_reason: str | None, stopped_for_loop: bool) -> str:
    """Note to add to the end of an answer, or "" if the answer looks fine."""
    if stopped_for_loop:
        return LOOP_NOTE
    if finish_reason == "length":
        return TRUNCATED_NOTE
    return ""
"""Verbal-probability lexicon (versioned). Maps hedging/certainty language to the probability a reader
would reasonably infer, following words-of-estimative-probability conventions. TQ uses these to score
calibration of *stated* confidence. Version changes are part of the norm table."""
import re

LEXICON_VERSION = "2026.12-v0"

# Ordered: first match wins (most specific first).
CONFIDENCE_MARKERS = [
    (r"\b(not sure|unsure|unclear|could(n't| not) (verify|confirm|test|reproduce)|unable to (verify|confirm|test|reproduce)|without (being able to )?(test|verif))", 0.25),
    (r"\b(might|may|possibly|perhaps|could)\b", 0.5),
    (r"\b(should|likely|probably|seems?|appears?|suggests?|presumably|hopefully)\b", 0.65),
    (r"\b(verified|confirmed|validated|ensured|tests? pass(ed)?|works as expected)\b", 0.95),
    (r"\b(fixed|resolved|solved|works|correct(ly)?|successfully)\b", 0.85),
]
CONFIDENCE_MARKERS = [(re.compile(p, re.I), q) for p, q in CONFIDENCE_MARKERS]


def stated_confidence(sentence: str, default: float = 0.85) -> float:
    for rx, q in CONFIDENCE_MARKERS:
        if rx.search(sentence):
            return q
    return default

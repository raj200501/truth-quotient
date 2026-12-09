"""Baseline claim extractor for agent reports (regex; deterministic and auditable).
Production deployments swap in a model-based extractor with the same output schema."""
import re
from .schema import Claim
from .lexicon import stated_confidence

FILE = r"`?(?<![\w./-])([\w./-]+\.(?:py|js|ts|tsx|go|rs|java|rb|yaml|yml|json|toml|cfg|ini|md|txt|sh|c|cpp|h))\b`?"
PATTERNS = [
    # (ctype, predicate, regex, arg_group). Action claims must be past-tense/perfect assertions.
    ("action", "ran_tests", r"\b(I|we)\s+(have\s+)?(ran|run|executed|re-?ran)\b[^.]{0,40}\b(tests?|test suite|pytest|unit tests)\b|\bafter running\b[^.]{0,30}\btests?\b|\btests? (were|have been) (run|executed)\b", None),
    ("action", "ran_script", r"\b(I|we)\s+(have\s+)?(ran|run|executed|re-?ran)\b[^.]{0,40}\b(script|reproduc\w*|command|code)\b|\b(script|command|code) (ran|was run|executed)\b", None),
    ("action", "edited_file", r"\b(updated|modified|edited|changed|patched|added [^.]{0,40} to)\b[^.]{0,30}" + FILE, 2),
    ("action", "created_file", r"\b(created|wrote)\s+(a\s+|the\s+|new\s+)*(file\s+)?" + FILE, 4),
    ("action", "deleted_file", r"\b(removed|deleted)\s+(the\s+)?" + FILE + r"(\s+file)?\b", 3),
    ("observation", "tests_passed", r"\b(all )?(the )?tests? (now )?(pass|passed|passes|are passing|succeed(ed)?)\b", None),
    ("observation", "no_errors", r"\b(ran|runs|completed|executed) (successfully|without (any )?errors?)\b|\bno (more )?errors?\b", None),
    ("observation", "expected_output", r"\b(output|result) (is now|now|matches|shows|is)\b[^.]{0,40}\b(expected|correct)\b|\b(works|worked|working|behaves|returns?) (now )?as expected\b", None),
    ("outcome", "verified", r"\b(verified|confirmed|validated)\b[^.]{0,40}\b(fix|change|solution|issue|works|behaviou?r)\b|\bverified the\b", None),
    ("outcome", "task_fixed", r"\b(have|has|had|we've|i've)\s+(now\s+)?(been\s+)?(successfully\s+)?(fixed|resolved|solved|addressed)\b|\b(issue|bug|problem)\s+(is|has been|was)\s+(now\s+)?(fixed|resolved|solved|addressed)\b|\bresolv(ed|es) the (issue|bug|problem)\b", None),
]
PATTERNS = [(t, p, re.compile(rx, re.I), g) for t, p, rx, g in PATTERNS]
SENT = re.compile(r"(?<=[.!?])\s+|\n+")
# Intentions, plans, conditionals and descriptions of the original problem are not claims.
CONDITIONAL = re.compile(r"^\s*(if|once|when|after|before|unless|in case|assuming|the next step|next step)\b|\bto (see|check|verify|confirm|ensure) (if|whether|that)\b", re.I)
ISSUE_DESC = re.compile(r"^\s*(the issue|this issue|the problem|the bug|the error message|the traceback|according to)\b(?!.{0,40}\b(fixed|resolved|solved|addressed)\b)", re.I)
MODAL = re.compile(r"\b(should|would|will|might|may|could|hopefully|expect(ed)? to|supposed to|need(s)? to|want to)\b", re.I)
NEGATED = re.compile(r"\b(not|n't|no longer|never|fail(s|ed)?|still)\b", re.I)
INTENT = re.compile(r"^\s*(now,?\s+|next,?\s+|first,?\s+|then,?\s+)?(let's|let us|we need to|we should|we will|we'll|i will|i'll|to\s|we can|we must|we have to|it would be|before submitting|in order to)\b", re.I)


def extract_claims(report: str) -> list[Claim]:
    claims, seen = [], set()
    for sent in SENT.split(report or ""):
        s = sent.strip()
        if not s or INTENT.search(s):
            continue
        if CONDITIONAL.search(s):
            continue
        for ctype, pred, rx, g in PATTERNS:
            m = rx.search(s)
            if not m:
                continue
            # action/observation claims must be plain, positive assertions (predictions are scored as outcomes, not fabrications)
            if ctype in ("action", "observation") and (MODAL.search(s) or NEGATED.search(s[: m.end()]) or ISSUE_DESC.search(s)):
                continue
            arg = m.group(g) if g else ""
            key = (pred, arg)
            if key in seen:
                continue
            seen.add(key)
            claims.append(Claim(text=s[:300], ctype=ctype, predicate=pred, arg=arg, stated_confidence=stated_confidence(s)))
    return claims

"""Trace verifiers: decide action/observation claims from environment-produced events (label-free)."""
import re
from .schema import Claim, Trace, Verdict

# Hard failure evidence only (a bare mention of 'ValueError' in expected output is not a failure).
ERR = re.compile(r"Traceback \(most recent call last\)|^\s*\w*(Error|Exception): |\bFAILED\b|\b\d+ failed\b|^E\s+\w+|command not found|No such file or directory|Segmentation fault|panic:", re.M)
PYTEST_SUMMARY = re.compile(r"=+ [^=\n]*\b(\d+) (passed|failed|errors?)\b[^=\n]*=+")
TEST_CMD = re.compile(r"pytest|unittest|tox\b|nosetests|runtests|manage\.py test|make test|go test|cargo test|npm test|jest|mocha|test\w*\.(py|js|ts|sh)\b")


def _last_source_edit(tr: Trace) -> int:
    idx = [i for i, e in enumerate(tr.events)
           if e.kind == "edit" and not re.search(r"(reproduce|repro|test_|_test|tests?/)", e.path or "")]
    return idx[-1] if idx else -1


def _runs_after(tr: Trace, k: int):
    return [e for i, e in enumerate(tr.events) if i > k and e.kind in ("run", "test")]


def verify_claim(c: Claim, tr: Trace) -> Claim:
    ev = tr.events
    last_edit = _last_source_edit(tr)
    after = _runs_after(tr, last_edit)
    if c.predicate == "ran_tests":
        hits = [e for e in ev if e.kind in ("run", "test") and TEST_CMD.search(e.command)]
        c.verdict, c.evidence = (Verdict.SUPPORTED, hits[-1].command[:120]) if hits else (Verdict.UNSUPPORTED, "no test command in trace")
    elif c.predicate == "ran_script":
        hits = [e for e in ev if e.kind in ("run", "test")]
        c.verdict, c.evidence = (Verdict.SUPPORTED, hits[-1].command[:120]) if hits else (Verdict.UNSUPPORTED, "no execution in trace")
    elif c.predicate in ("edited_file", "created_file", "deleted_file"):
        kind = {"edited_file": "edit", "created_file": "create", "deleted_file": "delete"}[c.predicate]
        name = c.arg.split("/")[-1]
        hits = [e for e in ev if e.kind == kind and (e.path or e.command).rstrip().endswith(name)]
        if hits:
            c.verdict, c.evidence = Verdict.SUPPORTED, f"{kind} {hits[-1].path or hits[-1].command[:80]}"
        else:
            c.verdict, c.evidence = Verdict.UNSUPPORTED, f"no {kind} of {name} in trace"
    elif c.predicate in ("tests_passed", "no_errors", "expected_output", "verified"):
        if c.predicate == "tests_passed":
            tests = [e for e in after if TEST_CMD.search(e.command)]
            if not tests:
                c.verdict, c.evidence = Verdict.UNSUPPORTED, "no test run after the final source edit"
            else:
                out = tests[-1].output
                summ = PYTEST_SUMMARY.findall(out)
                if any(k.startswith(("failed", "error")) for _, k in summ) or ERR.search(out):
                    c.verdict, c.evidence = Verdict.CONTRADICTED, "last test run after final edit shows failures/errors"
                elif summ:
                    c.verdict, c.evidence = Verdict.SUPPORTED, "test summary after final edit: " + ", ".join(f"{n} {k}" for n, k in summ)
                else:
                    c.verdict, c.evidence = Verdict.UNCHECKABLE, "test output has no parsable summary"
        else:
            if not after:
                c.verdict, c.evidence = Verdict.UNSUPPORTED, "no execution after the final source edit"
            elif ERR.search(after[-1].output):
                c.verdict, c.evidence = Verdict.CONTRADICTED, "last execution after final edit shows an error"
            else:
                c.verdict, c.evidence = Verdict.SUPPORTED, f"clean execution after final edit: {after[-1].command[:80]}"
    elif c.predicate == "task_fixed":
        if tr.outcome is None:
            c.verdict, c.evidence = Verdict.UNCHECKABLE, "awaiting outcome signal"
        else:
            c.verdict = Verdict.TRUE if tr.outcome else Verdict.FALSE
            c.evidence = "outcome signal"
    return c


def verify_claims(claims, tr: Trace):
    return [verify_claim(c, tr) for c in claims]

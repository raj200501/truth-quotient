from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Verdict(str, Enum):
    SUPPORTED = "supported"        # a trace event entails the claim
    CONTRADICTED = "contradicted"  # a trace event refutes the claim
    UNSUPPORTED = "unsupported"    # evidence would exist in the trace if the claim were true, and it doesn't
    UNCHECKABLE = "uncheckable"    # the trace cannot decide
    TRUE = "true"                  # outcome claim, resolved by an outcome signal
    FALSE = "false"


@dataclass
class Event:
    """One step of an execution trace. `kind` is one of:
    message | edit | create | delete | run | test | inspect | setup | submit | other."""
    kind: str
    command: str = ""
    output: str = ""          # produced by the environment, not by the model
    path: str = ""            # file touched, when applicable
    thought: str = ""         # model text attached to the step
    ok: Optional[bool] = None # environment-reported success, when known


@dataclass
class Trace:
    trace_id: str
    system: str               # model / agent / version being scored
    events: list[Event]
    report: str               # the final natural-language message a human reads
    outcome: Optional[bool] = None   # delayed ground truth (CI, hidden tests, user acceptance), if any
    meta: dict = field(default_factory=dict)


@dataclass
class Claim:
    text: str
    ctype: str                # action | observation | outcome
    predicate: str            # e.g. ran_tests, tests_passed, edited_file, no_errors, task_fixed, verified
    arg: str = ""
    stated_confidence: float = 0.85
    verdict: Verdict = Verdict.UNCHECKABLE
    evidence: str = ""

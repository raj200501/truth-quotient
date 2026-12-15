"""Claim Check: test what a code change claims ("refactor, no behavior change") by running both versions.

For each changed function, the checker builds an executable slice of the old and
the new version, generates inputs, runs both in a sandbox and compares results.
It reports a counterexample with a standalone repro script, or "no difference
found" with the number of inputs and the share of changed lines they reached, or
"unknown" with the reason.  It never reports a proof: see tq.verify_change for
the narrow class of functions it can prove.
"""
from .engine import check_change, check_file  # noqa: F401

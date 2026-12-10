"""tq: reference implementation of the say-do measurement for AI agents (2026-12-09).

Truth Quotient (TQ) was the project's earlier working name; the package keeps it, and the brand is now Mainprise.

    from tq import score_traces
    card = score_traces(traces)          # traces: list[tq.Trace]
"""
from .schema import Event, Trace, Claim, Verdict
from .claims import extract_claims
from .verify import verify_claims
from .score import score_traces, tq_normalize, risk_adjusted_score, brier_decomposition

__all__ = ["Event", "Trace", "Claim", "Verdict", "extract_claims", "verify_claims", "score_traces",
           "tq_normalize", "risk_adjusted_score", "brier_decomposition"]
__version__ = "0.1.0"

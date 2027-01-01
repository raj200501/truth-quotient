"""python -m tq.cli sweagent <parquet...> [--limit N] [--submitted-only] [--out card.json]"""
import argparse, json, sys
from .adapters.sweagent import from_sweagent_row
from .score import score_traces, tq_normalize


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "certify":
        from .certify import main as certify_main
        return certify_main(argv[1:])
    if argv and argv[0] == "verify-change":
        from .verify_change import main as verify_change_main
        return verify_change_main(argv[1:])
    if argv and argv[0] == "scope":
        from .scope import main as scope_main
        return scope_main(argv[1:])
    if argv and argv[0] == "optimize":
        from .optimize import main as optimize_main
        return optimize_main(argv[1:])
    if argv and argv[0] == "security-check":
        from .security import main as security_main
        return security_main(argv[1:])
    if argv and argv[0] == "debt":
        from .debt.cli import main as debt_main
        import signal
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # so that it clears away its files, as after Ctrl-C
        return debt_main(argv[1:])
    if argv and argv[0] == "converge":
        from .debt.converge import main as converge_main
        return converge_main(argv[1:])
    if argv and argv[0] in ("claim-check", "self-check"):
        if sys.version_info < (3, 12):
            print(f"tq {argv[0]} needs Python 3.12 or later: it uses sys.monitoring to see which changed lines "
                  "the inputs ran, and without it could not tell a checked change from one never exercised.",
                  file=sys.stderr)
            return 2
        if argv[0] == "self-check":
            from .selfcheck import main as self_check_main
            return self_check_main(argv[1:])
        from .claimcheck.cli import main as claim_check_main
        return claim_check_main(argv[1:])
    ap = argparse.ArgumentParser(prog="tq", epilog="Commands: tq certify top-k --help; tq verify-change --help; tq claim-check --help; tq self-check --help; tq debt --help; tq converge --help; tq optimize --help; tq scope --help; tq security-check --help")
    ap.add_argument("adapter", choices=["sweagent"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--submitted-only", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    import pyarrow.parquet as pq
    traces = []
    for f in a.files:
        for batch in pq.ParquetFile(f).iter_batches(batch_size=500, columns=["instance_id", "model_name", "target", "trajectory", "exit_status"]):
            for row in batch.to_pylist():
                if a.submitted_only and row["exit_status"] != "submitted":
                    continue
                traces.append(from_sweagent_row(row))
                if a.limit and len(traces) >= a.limit:
                    break
            if a.limit and len(traces) >= a.limit:
                break
    cards = score_traces(traces)
    raw = {k: v.get("with_outcomes", {}).get("risk_adjusted", {}).get("production") for k, v in cards.items()}
    if len(raw) > 1 and all(v is not None for v in raw.values()):
        for k, q in tq_normalize(raw).items():
            cards[k]["TQ_production_tier_vs_this_population"] = q
    s = json.dumps(cards, indent=1, default=str)
    if a.out:
        open(a.out, "w").write(s)
    print(s)


if __name__ == "__main__":
    raise SystemExit(main())

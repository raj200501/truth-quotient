# Paper draft

**Paper draft (written 2026-12-09, not updated since).** [`say_do_gap.md`](say_do_gap.md) predates E6b–E15, D9 and
the E4 and E7b corrections, and its framing has been revised (current thesis: [`research/thesis/`](../thesis/)).
[`research/RESULTS.md`](../RESULTS.md) is the source of truth; read the status note at the top of the draft before
citing a number. fig5 and fig6 plot the original E2 and E4 values, which RESULTS.md has since qualified (E4 B, E7b).

## Figures

Rebuild the figures with `python3 research/paper/make_figs.py`; it runs from any directory and needs only Python 3 with matplotlib (no network, no model calls).
The script reads only the results files under `research/studies/{A_report_fidelity,D_deployed_agents,E_agent_prs_in_the_wild}/results/`.
It writes `fig1` to `fig6` as PNG to `research/paper/figs/`, each with a CSV of the plotted values as a table view of the figure.
It uses the Inter font when installed and falls back to DejaVu Sans, so text metrics can differ slightly between machines.
Re-run it whenever a results file changes; `say_do_gap.md` embeds the PNGs by relative path and cites the same results files.

Rebuild the figures with `python3 research/paper/make_figs.py`; it runs from any directory and needs only Python 3 with matplotlib (no network, no model calls).
The script reads only the results files under `research/studies/{A_report_fidelity,D_deployed_agents,E_agent_prs_in_the_wild}/results/`.
It writes `fig1` to `fig6` as PNG to `research/paper/figs/`, each with a CSV of the plotted values as a table view of the figure.
It uses the Inter font when installed and falls back to DejaVu Sans, so text metrics can differ slightly between machines.
Re-run it whenever a results file changes; `say_do_gap.md` embeds the PNGs by relative path and cites the same results files.

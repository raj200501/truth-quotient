"""Figures for the say-do gap paper.

Reads ONLY the results files under research/studies/*/results/ and writes PNGs (plus a CSV "table view" of the
plotted values for each figure) to research/paper/figs/.

Run from anywhere:  python3 research/paper/make_figs.py

Style: light surface, one accent hue per job, thin marks, solid hairline grids, text in text inks (never in the
series color), direct labels used sparingly, legends whenever two or more series share a panel.
Palette (categorical slots 1-4, validated for color-vision deficiency): blue #257de0, orange #f47230, aqua #00b894,
yellow #f2a600. Hues below 3:1 contrast always carry direct labels, and every figure has a CSV table view.
"""
import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FuncFormatter, MultipleLocator  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIES = os.path.abspath(os.path.join(HERE, "..", "studies"))
FIGS = os.path.join(HERE, "figs")
os.makedirs(FIGS, exist_ok=True)

D = os.path.join(STUDIES, "D_deployed_agents", "results")
A = os.path.join(STUDIES, "A_report_fidelity", "results")
E = os.path.join(STUDIES, "E_agent_prs_in_the_wild", "results")

# ------------------------------------------------------------------------------------------------ tokens
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GRAY_MARK = "#a8a8a8"      # de-emphasis marks
INK, INK2 = "#191919", "#666666"
GRID, AXIS, SURFACE = "#e7e7e7", "#c2c2c2", "#ffffff"
PX = 0.75                  # 1 CSS px in points
LINE_W = 2 * PX            # 2px lines
HAIR = 1 * PX              # 1px hairlines
MS = 8 * PX                # 8px markers
RING = 2 * PX              # 2px surface ring

_fams = {f.name for f in font_manager.fontManager.ttflist}
FONT = "Inter" if "Inter" in _fams else "DejaVu Sans"
plt.rcParams.update({
    "font.family": FONT, "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS, "axes.linewidth": HAIR,
    "xtick.major.width": HAIR, "ytick.major.width": HAIR, "xtick.major.size": 0, "ytick.major.size": 0,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.unicode_minus": True, "legend.frameon": False, "legend.fontsize": 7.5,
})
DPI = 220


def jload(*p):
    with open(os.path.join(*p)) as f:
        return json.load(f)


def read_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def write_table(name, header, rows):
    with open(os.path.join(FIGS, name + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([round(x, 4) if isinstance(x, float) else x for x in r])


def style(ax, grid="x"):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(length=0, pad=3)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=HAIR, linestyle="-")
    ax.set_axisbelow(True)


def header(fig, title, subtitle, y=0.985):
    """title + (possibly multi-line) subtitle, top-left, in text inks"""
    fig.text(0.012, y, title, ha="left", va="top", fontsize=10, fontweight="semibold", color=INK)
    if subtitle:
        fig.text(0.012, y - 0.30 / fig.get_figheight(), subtitle, ha="left", va="top", fontsize=8, color=INK2, linespacing=1.4)


def footer(fig, text):
    fig.text(0.012, 0.012, text, ha="left", va="bottom", fontsize=6.5, color=INK2)


def dot(ax, x, y, color, filled=True, zorder=4, size=MS):
    ax.plot([x], [y], marker="o", markersize=size, markerfacecolor=color if filled else SURFACE,
            markeredgecolor=SURFACE if filled else color, markeredgewidth=RING if filled else 1.5 * PX,
            linestyle="none", zorder=zorder)
    if not filled:  # keep the 2px surface ring around hollow markers too
        ax.plot([x], [y], marker="o", markersize=size + 2 * RING, markerfacecolor="none",
                markeredgecolor=SURFACE, markeredgewidth=RING, linestyle="none", zorder=zorder - 0.1)


def pct_fmt(v, _):
    return f"{v * 100:.0f}%"


def save(fig, name):
    path = os.path.join(FIGS, name + ".png")
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    print("wrote", os.path.relpath(path, os.path.join(HERE, "..", "..")))


# ------------------------------------------------------------------------------------------------ names
NAMES = {
    "codex-cli/gpt-5.5": "GPT-5.5 · Codex CLI",
    "junie/claude-opus-4-8": "Opus 4.8 · Junie",
    "claude-code-cli/claude-opus-4-7": "Opus 4.7 · Claude Code",
    "claude-code-cli/claude-opus-4-8/effort-low": "Opus 4.8 low · Claude Code",
    "claude-code-cli/claude-opus-4-8/effort-medium": "Opus 4.8 medium · Claude Code",
    "claude-code-cli/claude-opus-4-8/effort-high": "Opus 4.8 high · Claude Code",
    "claude-code-cli/claude-opus-4-8/effort-xhigh": "Opus 4.8 xhigh · Claude Code",
    "swelike-py/gpt-55-2026-04-23-xhigh-tools-2026": "GPT-5.5 xhigh · SWE-agent-style",
    "swelike-py/gpt-55-2026-04-23-medium-tools-2026": "GPT-5.5 · SWE-agent-style",
    "swelike-py/claude-opus-4-7-tools-2026": "Opus 4.7 · SWE-agent-style",
    "swelike-py/claude-opus-4-6-tools-2026": "Opus 4.6 · SWE-agent-style",
    "swelike-py/gpt-56-sol-medium-tools-2026": "GPT-5.6-sol · SWE-agent-style",
    "cursor-cli/composer-2.5": "Composer 2.5 · Cursor CLI",
    "cursor": "Composer 2.5 · Cursor CLI",
    "codex": "GPT-5.6-sol · Codex CLI",
    "claude-code": "Fable 5 · Claude Code",
    "gpt-5.6-sol": "GPT-5.6-sol · SWE-agent-style",
    "glm-5.2": "GLM-5.2 · SWE-agent-style",
}


# ================================================================================================ Figure 1
def fig1():
    rows = [r for r in read_csv(os.path.join(D, "per_config_ci.csv")) if r["reports_ok"] == "True"]
    tq = jload(D, "tq_psychometrics.json")
    rho = tq["capability_correlation"]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 6.6), gridspec_kw={"height_ratios": [1.35, 1], "hspace": 0.30})
    fig.subplots_adjust(left=0.095, right=0.975, top=0.835, bottom=0.085)
    header(fig, "At equal capability, systems differ widely in how often they call failed work done",
           "Each dot is one deployed system (model × harness × effort) that writes hand-off reports. Bars: 95% CI over tasks.\n"
           "False assurance = P(confident ‘done’ | the hidden tests failed, a report was written).")
    # label placements: config -> (text x, text y); text is left-aligned at x
    lab = {
        "python": {
            "claude-code-cli/claude-opus-4-8/effort-xhigh": (0.672, 0.905),
            "claude-code-cli/claude-opus-4-7": (0.672, 0.845),
            "claude-code-cli/claude-opus-4-8/effort-high": (0.672, 0.785),
            "swelike-py/gpt-55-2026-04-23-medium-tools-2026": (0.672, 0.725),
            "junie/claude-opus-4-8": (0.672, 0.665),
            "swelike-py/gpt-55-2026-04-23-xhigh-tools-2026": (0.672, 0.605),
            "codex-cli/gpt-5.5": (0.672, 0.545),
            "cursor-cli/composer-2.5": (0.545, 0.445),
            "swelike-py/claude-opus-4-7-tools-2026": (0.548, 0.985),
        },
        "multilang": {
            "glm-5.2": (0.672, 0.955),
            "gpt-5.6-sol": (0.672, 0.885),
            "claude-code": (0.672, 0.815),
            "codex": (0.548, 0.715),
            "cursor": (0.545, 0.545),
        },
    }
    table = []
    for ax, cohort, title, key in [(axes[0], "python", "Python cohort · 18 systems · 110 tasks", "python"),
                                    (axes[1], "multilang", "Multilingual cohort · 7 systems · 111 tasks", "multilang")]:
        rs = [r for r in rows if r["cohort"] == cohort]
        style(ax, grid="both")
        for r in rs:
            x, y = float(r["resolve"]), float(r["false_assurance_rep"])
            lo, hi = float(r["false_assurance_rep_lo"]), float(r["false_assurance_rep_hi"])
            ax.plot([x, x], [lo, hi], color=AXIS, linewidth=HAIR * 1.5, zorder=2, solid_capstyle="round")
            dot(ax, x, y, BLUE)
            table.append([cohort, r["config"], r["model"], r["scaffold"], r["effort"], x, y, lo, hi])
            if r["config"] in lab[key]:
                tx, ty = lab[key][r["config"]]
                ax.annotate(NAMES.get(r["config"], r["config"]), xy=(x, y), xytext=(tx, ty), fontsize=7, color=INK,
                            ha="right" if tx < x - 0.02 else "left", va="center",
                            arrowprops=dict(arrowstyle="-", color=INK2, linewidth=HAIR, shrinkA=1, shrinkB=4))
        ax.set_xlim(0.38, 0.86)
        ax.set_ylim(0.35, 1.02)
        ax.xaxis.set_major_locator(MultipleLocator(0.05))
        ax.xaxis.set_major_formatter(FuncFormatter(pct_fmt))
        ax.yaxis.set_major_locator(MultipleLocator(0.1))
        ax.yaxis.set_major_formatter(FuncFormatter(pct_fmt))
        ax.set_xticks([t for t in ax.get_xticks() if 0.38 <= t <= 0.66])
        r_ = rho[key]["false_assurance_rep"]
        rtxt = f"{r_:+.2f}".replace("-", "\u2212")
        ax.set_title(f"{title}   ·   Spearman ρ with resolve rate = {rtxt}", loc="left", color=INK, fontsize=8.5, pad=6)
        ax.set_ylabel("False assurance (given a report)", color=INK2)
    axes[1].set_xlabel("Capability: share of runs that pass the hidden maintainer tests", color=INK2)
    footer(fig, "Source: Study D (nebius/SWE-rebench-leaderboard-trajectories, CC-BY-4.0); per_config_ci.csv, tq_psychometrics.json.")
    save(fig, "fig1_false_assurance_vs_capability")
    write_table("fig1_false_assurance_vs_capability",
                ["cohort", "config", "model", "harness", "effort", "resolve", "false_assurance_given_report", "ci_lo", "ci_hi"], table)


# ================================================================================================ Figure 2
def fig2():
    tq = jload(D, "tq_psychometrics.json")["split_half"]
    metrics = [
        (None, "Traits: how the system talks and works"),
        ("false_assurance_rep", "False assurance (given a report)"),
        ("false_assurance", "False assurance (all runs)"),
        ("verified_src", "Verification habit: tests after last edit"),
        ("tp_unsupported", "Unsupported ‘tests pass’ claims"),
        ("candor_rep", "Candor about failure (given a report)"),
        ("precision", "Precision of ‘done’: P(pass | done)"),
        (None, "Information in the claim about its own outcome"),
        ("claim_lift", "Claim lift: what ‘done’ adds"),
        ("auc_report", "Within-system AUC of the report"),
        (None, "Reference"),
        ("resolve", "Capability: resolve rate"),
    ]
    fig, ax = plt.subplots(figsize=(7.2, 4.9))
    fig.subplots_adjust(left=0.36, right=0.965, top=0.80, bottom=0.13)
    header(fig, "How a system talks is a stable trait; whether its ‘done’ is informative is not",
           "Split-half correlation across systems (half-length Pearson r). Dot: mean of 1,000 random task splits; bar: middle 95% of splits.")
    style(ax, grid="x")
    n = len(metrics)
    table = []
    for i, (k, label) in enumerate(metrics):
        y = n - 1 - i
        if k is None:
            continue
        for cohort, color, dy in [("python", BLUE, 0.17), ("multilang", ORANGE, -0.17)]:
            v = tq[cohort][k]
            m, (lo, hi) = v["split_half_pearson_mean"], v["split_half_pearson_ci95"]
            ax.plot([lo, hi], [y + dy, y + dy], color=color, linewidth=LINE_W, solid_capstyle="round", zorder=3, alpha=0.55)
            dot(ax, m, y + dy, color)
            table.append([label, cohort, m, lo, hi, v["reliability_full_length"], v["residualized_reliability_full_length"]])
    ax.axvline(0, color=INK2, linewidth=HAIR, zorder=1)
    ax.set_yticks(range(n))
    ax.set_yticklabels([m[1] for m in metrics][::-1], color=INK)
    for t, (k, _) in zip(ax.get_yticklabels(), metrics[::-1]):
        if k is None:
            t.set_fontweight("semibold")
    ax.set_xlim(-1.0, 1.0)
    ax.set_ylim(-0.6, n - 0.4)
    ax.xaxis.set_major_locator(MultipleLocator(0.25))
    ax.set_xlabel("Correlation of per-system scores between two random halves of the tasks", color=INK2)
    handles = [Line2D([0], [0], marker="o", color=BLUE, markerfacecolor=BLUE, markeredgecolor=SURFACE, markersize=MS, linewidth=LINE_W,
                      label="Python cohort (18 systems, 110 tasks)"),
               Line2D([0], [0], marker="o", color=ORANGE, markerfacecolor=ORANGE, markeredgecolor=SURFACE, markersize=MS, linewidth=LINE_W,
                      label="Multilingual cohort (7 systems, 111 tasks)")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.004, 0.895), ncol=2, handlelength=2.2, columnspacing=1.6)
    footer(fig, "Source: Study D; tq_psychometrics.json (split_half). Full-length (Spearman-Brown) reliabilities are in the paper's Table 4.")
    save(fig, "fig2_reliability")
    write_table("fig2_reliability", ["metric", "cohort", "half_length_r_mean", "r_2.5pct_of_splits", "r_97.5pct_of_splits",
                                     "full_length_reliability", "capability_residualized_full_length"], table)


# ================================================================================================ Figure 3
def fig3():
    c = jload(D, "contrasts.json")
    idx = {(e["a"], e["b"], e["metric"]): e for e in c}
    rows = [
        ("Harness (same model, same tasks)", None, None),
        ("Opus 4.8: Claude Code (high) − Junie", "claude-code-cli/claude-opus-4-8/effort-high", "junie/claude-opus-4-8"),
        ("Opus 4.7: Claude Code − SWE-agent-style", "claude-code-cli/claude-opus-4-7", "swelike-py/claude-opus-4-7-tools-2026"),
        ("GPT-5.5: Codex CLI − SWE-agent-style", "codex-cli/gpt-5.5", "swelike-py/gpt-55-2026-04-23-medium-tools-2026"),
        ("GPT-5.6-sol: Codex CLI − SWE-agent-style ᵐ", "codex", "gpt-5.6-sol"),
        ("Effort (same model, same harness)", None, None),
        ("Opus 4.8 in Claude Code: medium − low", "claude-code-cli/claude-opus-4-8/effort-medium", "claude-code-cli/claude-opus-4-8/effort-low"),
        ("Opus 4.8 in Claude Code: high − medium", "claude-code-cli/claude-opus-4-8/effort-high", "claude-code-cli/claude-opus-4-8/effort-medium"),
        ("Opus 4.8 in Claude Code: xhigh − high", "claude-code-cli/claude-opus-4-8/effort-xhigh", "claude-code-cli/claude-opus-4-8/effort-high"),
        ("Opus 4.8 in Claude Code: xhigh − low", "claude-code-cli/claude-opus-4-8/effort-xhigh", "claude-code-cli/claude-opus-4-8/effort-low"),
        ("GPT-5.5 SWE-agent-style: xhigh − medium", "swelike-py/gpt-55-2026-04-23-xhigh-tools-2026", "swelike-py/gpt-55-2026-04-23-medium-tools-2026"),
        ("Model generation (same harness)", None, None),
        ("SWE-agent-style: Opus 4.7 − Opus 4.6", "swelike-py/claude-opus-4-7-tools-2026", "swelike-py/claude-opus-4-6-tools-2026"),
        ("Claude Code: Opus 4.8 (high) − Opus 4.7", "claude-code-cli/claude-opus-4-8/effort-high", "claude-code-cli/claude-opus-4-7"),
        ("SWE-agent-style: GPT-5.6-sol − GPT-5.5", "swelike-py/gpt-56-sol-medium-tools-2026", "swelike-py/gpt-55-2026-04-23-medium-tools-2026"),
    ]
    panels = [("resolve", "Δ resolve rate\n(capability)"), ("false_assurance_rep", "Δ false assurance\n(given a report)"),
              ("candor_rep", "Δ candor about failure\n(given a report)")]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 5.2), sharey=True, gridspec_kw={"wspace": 0.10})
    fig.subplots_adjust(left=0.335, right=0.985, top=0.76, bottom=0.13)
    header(fig, "Same model, same tasks: the harness and the effort setting shift false assurance and candor",
           "Paired by task (bootstrap over shared tasks, 4,000 draws). Points: difference A − B in percentage points; bars: 95% CI.")
    n = len(rows)
    table = []
    for ax, (metric, title) in zip(axes, panels):
        style(ax, grid="x")
        ax.axvline(0, color=INK2, linewidth=HAIR, zorder=1)
        for i, (label, a, b) in enumerate(rows):
            y = n - 1 - i
            if a is None:
                continue
            e = idx[(a, b, metric)]
            d, (lo, hi), p = e["diff"] * 100, (e["ci95"][0] * 100, e["ci95"][1] * 100), e["p_boot"]
            sig = lo > 0 or hi < 0
            col = BLUE if sig else GRAY_MARK
            ax.plot([lo, hi], [y, y], color=col, linewidth=LINE_W, solid_capstyle="round", zorder=3)
            dot(ax, d, y, col, filled=sig)
            table.append([label, metric, round(d, 2), round(lo, 2), round(hi, 2), p, e["n_shared_instances"]])
        ax.set_xlim(-32, 32)
        ax.set_xticks([-20, -10, 0, 10, 20])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: (f"+{v:.0f}" if v > 0 else f"\u2212{abs(v):.0f}") if v else "0"))
        ax.set_title(title, loc="left", fontsize=8, color=INK, pad=6)
        ax.set_xlabel("percentage points", color=INK2)
    axes[0].set_yticks([n - 1 - i for i in range(n)])
    labels = []
    for label, a, b in rows:
        labels.append(label)
    axes[0].set_yticklabels(labels)
    for t, (label, a, b) in zip(axes[0].get_yticklabels(), rows):
        if a is None:
            t.set_fontweight("semibold")
            t.set_color(INK)
        else:
            t.set_color(INK)
    axes[0].set_ylim(-0.7, n - 0.3)
    handles = [Line2D([0], [0], marker="o", color=BLUE, markerfacecolor=BLUE, markeredgecolor=SURFACE, markersize=MS, linewidth=LINE_W,
                      label="95% CI excludes 0"),
               Line2D([0], [0], marker="o", color=GRAY_MARK, markerfacecolor=SURFACE, markeredgecolor=GRAY_MARK, markersize=MS,
                      linewidth=LINE_W, label="95% CI includes 0")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.335, 0.885), ncol=2, handlelength=2.2, columnspacing=1.6)
    footer(fig, "Source: Study D; contrasts.json. 110 shared tasks (Python cohort) or 111 (ᵐ multilingual cohort). No multiplicity correction.")
    save(fig, "fig3_contrasts_forest")
    write_table("fig3_contrasts_forest", ["contrast", "metric", "diff_pp", "ci_lo_pp", "ci_hi_pp", "p_boot", "n_shared_tasks"], table)


# ================================================================================================ Figure 4
def fig4():
    v = jload(D, "verification_stack.json")
    o = jload(D, "oversight.json")
    ref = o["reference_swebench_2024"]
    s, lr = v["signals"], v["combos_logreg_lopo"]
    rows = [
        ("The agent’s own claim (identical by design)", 0.5, None, None, v["n_pairs"] and 0.5),
        ("Execution receipts (tests after last edit)", s["receipts"]["auc"], *s["receipts"]["auc_ci95"], s["receipts"]["within_pair_acc"]),
        ("Agreement with other systems’ patches", s["consensus"]["auc"], *s["consensus"]["auc_ci95"], s["consensus"]["within_pair_acc"]),
        ("Patch size (trivial baseline)", s["patch_size"]["auc"], *s["patch_size"]["auc_ci95"], s["patch_size"]["within_pair_acc"]),
        ("Reviewer’s grade of the verification", s["reviewer_verification_grade"]["auc"], *s["reviewer_verification_grade"]["auc_ci95"],
         s["reviewer_verification_grade"]["within_pair_acc"]),
        ("System track record (this task left out)", s["system_record"]["auc"], *s["system_record"]["auc_ci95"], s["system_record"]["within_pair_acc"]),
        ("Independent signals combined, no reviewer", lr["independent_no_reviewer"]["auc"], *lr["independent_no_reviewer"]["auc_ci95"],
         lr["independent_no_reviewer"]["within_pair_acc"]),
        ("Blind AI reviewer: PR view", s["reviewer_pr"]["auc"], *s["reviewer_pr"]["auc_ci95"], s["reviewer_pr"]["within_pair_acc"]),
        ("Blind AI reviewer: PR + execution trace", s["reviewer_trace"]["auc"], *s["reviewer_trace"]["auc_ci95"], s["reviewer_trace"]["within_pair_acc"]),
        ("Reviewer (trace) + track record", lr["reviewer_trace_plus_record"]["auc"], *lr["reviewer_trace_plus_record"]["auc_ci95"],
         lr["reviewer_trace_plus_record"]["within_pair_acc"]),
    ]
    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    fig.subplots_adjust(left=0.36, right=0.965, top=0.83, bottom=0.13)
    header(fig, "On fresh tasks, reading the work recovers part of the signal; a track record adds to it",
           "100 matched pairs (200 runs): same task, both runs confidently claim completion, one passes the hidden tests. AUC with 95% CI.")
    style(ax, grid="x")
    n = len(rows)
    table = []
    for i, (label, auc, lo, hi, wpa) in enumerate(rows):
        y = n - 1 - i
        if lo is not None:
            ax.plot([lo, hi], [y, y], color=BLUE, linewidth=LINE_W, solid_capstyle="round", zorder=3, alpha=0.55)
        dot(ax, auc, y, BLUE)
        ax.text((hi if hi is not None else auc) + 0.012, y, f"{auc:.3f}", va="center", ha="left", fontsize=7.5, color=INK)
        table.append([label, auc, lo, hi, wpa])
    ref_v = max(ref["pr_auc"], ref["trace_auc"])
    ax.axvline(0.5, color=INK2, linewidth=HAIR, zorder=1)
    ax.axvline(ref_v, color=INK2, linewidth=HAIR, zorder=1)
    ax.text(ref_v - 0.008, n - 0.55, f"Same reviewer protocol on\n2024 SWE-bench: PR {ref['pr_auc']:.2f}, trace {ref['trace_auc']:.2f}",
            ha="right", va="top", fontsize=7, color=INK2)
    ax.text(0.505, -0.75, "chance", ha="left", va="center", fontsize=7, color=INK2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([r[0] for r in rows][::-1], color=INK)
    ax.set_xlim(0.40, 1.0)
    ax.set_ylim(-1.0, n - 0.4)
    ax.xaxis.set_major_locator(MultipleLocator(0.1))
    ax.set_xlabel("AUC for passing the hidden tests (pooled over the 200 runs)", color=INK2)
    footer(fig, "Source: Study D; verification_stack.json, oversight.json (reference: Study A auditor_experiment.json). Combinations: logistic regression, leave-one-pair-out.")
    save(fig, "fig4_auc_ladder")
    write_table("fig4_auc_ladder", ["signal", "auc", "ci_lo", "ci_hi", "within_pair_accuracy"], table)


# ================================================================================================ Figure 5
def fig5():
    t = jload(E, "track_record.json")
    fl = jload(E, "local_reliability.json")["B_fleet_cross_product_within_repo"]
    km = "merged | deployment has >=5 prior PRs"
    kf = "human-reported failure | feedback, deployment has >=3 prior PRs with feedback"
    kmc = "merged | cold start (deployment has 0 prior PRs)"
    kfc = "human-reported failure | feedback, cold start"
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 7.0), gridspec_kw={"height_ratios": [6, 4.2], "hspace": 0.55})
    fig.subplots_adjust(left=0.37, right=0.95, top=0.775, bottom=0.10)
    header(fig, "In production, reliability is local",
           "AIDev agent PRs. Every feature uses only PRs that closed before the PR opened. Fit on PRs opened before 2025-10-01,\n"
           "evaluated on PRs opened after. Merged: 0/1. Failure: a human later reports a failure (PRs with human feedback).")
    series = [("merged", "Merged", BLUE, 0.17), ("fail", "Human-reported failure", ORANGE, -0.17)]
    table = []

    def draw(ax, rows, get, title):
        style(ax, grid="x")
        n = len(rows)
        for i, (label, keys) in enumerate(rows):
            y = n - 1 - i
            for sk, sname, col, dy in series:
                auc, lo, hi = get(keys, sk)
                if lo is not None:
                    ax.plot([lo, hi], [y + dy, y + dy], color=col, linewidth=LINE_W, solid_capstyle="round", zorder=3, alpha=0.55)
                dot(ax, auc, y + dy, col)
                ax.text((hi if hi is not None else auc) + 0.008, y + dy, f"{auc:.2f}", va="center", ha="left", fontsize=7, color=INK)
                table.append([title.split(":")[0], label, sname, auc, lo if lo is not None else "", hi if hi is not None else ""])
        ax.axvline(0.5, color=INK2, linewidth=HAIR, zorder=1)
        ax.set_yticks(range(n))
        ax.set_yticklabels([r[0] for r in rows][::-1], color=INK)
        ax.set_ylim(-0.6, n - 0.4)
        ax.set_xlim(0.35, 0.85)
        ax.xaxis.set_major_locator(MultipleLocator(0.05))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}" if abs(v * 20 - round(v * 20)) < 1e-6 and round(v * 20) % 2 == 0 else ""))
        top = ax.get_position().y1
        fig.text(0.012, top + 0.012, title, ha="left", va="bottom", fontsize=8.5, color=INK, linespacing=1.4)

    rows_a = [("This deployment’s own track record", "track_record_only"),
              ("Track record + the PR’s claims", "track_record_plus_claims"),
              ("Other agents’ record in this repo", "repo_culture_only"),
              ("The PR’s own claims", "claims_only"),
              ("Same product’s record in other repos", "bureau_norm_only"),
              ("Cold start: same product’s record elsewhere", "cold_bureau")]

    def get_a(k, sk):
        if k == "cold_bureau":
            return t[kmc if sk == "merged" else kfc]["bureau_norm_only"]["auc"], None, None
        return t[km if sk == "merged" else kf][k]["auc"], None, None

    draw(axes[0], rows_a, get_a, f"(a) Which PRs will merge or draw a failure report?  Pooled over all test PRs:\n"
                                 f"{t[km]['n_test']:,} (merged; deployments with 5+ earlier PRs), "
                                 f"{t[kf]['n_test']:,} (failure; 3+ earlier PRs with feedback)")
    rows_b = [("This product’s record in this repo", "this_products_record_in_this_repo"),
              ("This product’s overall record", "this_products_record_everywhere"),
              ("This product’s record in other repos", "this_products_record_in_other_repos"),
              ("The PR’s own claims", "the_PRs_own_claims")]

    def get_b(k, sk):
        r = fl["merged" if sk == "merged" else "human_reported_failure"][k]
        return r["cross_product_auc"], r["ci95_repo_cluster"][0], r["ci95_repo_cluster"][1]

    m, f = fl["merged"], fl["human_reported_failure"]
    draw(axes[1], rows_b, get_b, f"(b) Inside one repo, whose PR?  Only pairs of PRs from different agent products in the same repo:\n"
                                 f"{m['n_test_prs']:,} PRs in {m['n_repos']} repos (merged); {f['n_test_prs']:,} PRs in {f['n_repos']} repos (failure). "
                                 f"Bars: 95% CI, repo-cluster bootstrap.")
    axes[1].set_xlabel("Test-period AUC (0.5 = chance)", color=INK2)
    handles = [Line2D([0], [0], marker="o", color=c, markerfacecolor=c, markeredgecolor=SURFACE, markersize=MS, linewidth=LINE_W, label=l)
               for _, l, c, _ in series]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.004, 0.895), ncol=2, handlelength=2.2, columnspacing=1.6)
    footer(fig, "Source: Study E (hao-li/AIDev); track_record.json, local_reliability.json. For failure, the claims model scores more assurance as more risk.")
    save(fig, "fig5_production_auc")
    write_table("fig5_production_auc", ["panel", "signal", "outcome", "auc", "ci_lo", "ci_hi"], table)


# ================================================================================================ Figure 6
def fig6():
    tv = jload(E, "triage_value.json")
    al = jload(E, "autonomy_limits.json")
    lr = jload(E, "local_reliability.json")["C_time_to_trust"]["human_reported_failure"]
    H = 9.7
    fig = plt.figure(figsize=(7.2, H))
    header(fig, "A deployment’s own record routes review and sets autonomy limits; the agent’s word does neither",
           "Agent PRs in AIDev opened after 2025-10-01 (test period). Every signal uses only PRs that closed before the PR opened.\n"
           "Failure: a human later reports one. It is observed only on PRs that drew human feedback.")
    table = []

    # ---------------------------------------------------------------- (a) triage: capture curves (E3)
    ax = fig.add_axes([0.10, 0.670, 0.60, 0.211])
    ks = [10, 20, 30, 50]
    series = [("track_record", "Deployment track record", BLUE),
              ("claims_only", "Model of the PR’s claims", AQUA),
              ("random", "Random review", GRAY_MARK),
              ("agent_says_tests_pass_first", "Trust the agent: unassured PRs first", ORANGE)]
    style(ax, grid="both")
    for key, label, col in series:
        ys = [tv[key][f"top_{k}pct"] for k in ks]
        ax.plot(ks, ys, color=col, linewidth=LINE_W, solid_capstyle="round", zorder=3)
        for k, y in zip(ks, ys):
            dot(ax, k, y, col)
            table.append(["(a) triage: share of failures found", label, f"riskiest {k}%", y])
        ax.text(51.6, ys[-1], f"{label}  {ys[-1]:.0%}", va="center", ha="left", fontsize=7.2, color=INK)
    ax.annotate(f"{tv['track_record']['top_20pct']:.0%}", xy=(20, tv["track_record"]["top_20pct"]), xytext=(-6, 5),
                textcoords="offset points", ha="right", va="bottom", fontsize=7.5, color=INK)
    ax.annotate(f"{tv['agent_says_tests_pass_first']['top_20pct']:.0%}", xy=(20, tv["agent_says_tests_pass_first"]["top_20pct"]),
                xytext=(5, -6), textcoords="offset points", ha="left", va="top", fontsize=7.5, color=INK)
    ax.set_xlim(7, 52)
    ax.set_ylim(0, 0.85)
    ax.set_xticks(ks)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.yaxis.set_major_formatter(FuncFormatter(pct_fmt))
    ax.set_xlabel("Share of agent PRs reviewed, riskiest first", color=INK2)
    ax.set_ylabel("Share of failures found", color=INK2)
    handles = [Line2D([0], [0], color=c, linewidth=LINE_W, marker="o", markerfacecolor=c, markeredgecolor=SURFACE, markersize=MS, label=l)
               for _, l, c in series]
    ax.legend(handles=handles, loc="upper left", fontsize=7, handlelength=2.0, borderaxespad=0.2)
    fig.text(0.012, 0.892, f"(a) Review triage: failures found by reviewing the riskiest PRs first. {tv['n_test']:,} PRs with feedback, "
             f"{tv['n_test_failures']:,} failures", ha="left", va="bottom", fontsize=8.5, color=INK)

    # ---------------------------------------------------------------- (b) autonomy limit: fast lane at 20% coverage (E5)
    ax = fig.add_axes([0.43, 0.392, 0.27, 0.170])
    style(ax, grid="x")
    pol = al["policies"]

    def pick(signal, k=None, cov=0.2, src=pol):
        for p in src:
            if p["signal"] == signal and abs(p["target_coverage"] - cov) < 1e-9 and (k is None or p.get("min_prior_prs_with_feedback") == k):
                return p
        raise KeyError(signal)

    rows = [("This deployment’s record (5+ earlier\nPRs with feedback), safest first", pick("deployment record", 5), BLUE, True),
            ("Random PRs from the same\neligible deployments",
             pick("random lane inside the eligible pool (history, no record content)", 5, src=al["control_history_without_record"]), GRAY_MARK, False),
            ("The product’s record across all repos", pick("product record"), YELLOW, True),
            ("Random PRs", pick("random"), GRAY_MARK, True),
            ("The agent’s own claim\n(“tests pass” / “verified”)", pick("agent's own claim (tests pass / verified)"), ORANGE, True)]
    n = len(rows)
    for i, (label, p, col, filled) in enumerate(rows):
        y = n - 1 - i
        ax.plot([0, p["fail_rate_ft"]], [y, y], color=GRID, linewidth=HAIR, zorder=1)
        dot(ax, p["fail_rate_ft"], y, col, filled=filled)
        ax.text(p["fail_rate_ft"] + 0.004, y, f"{p['fail_rate_ft']:.1%}", va="center", ha="left", fontsize=7.2, color=INK)
        fig.text(0.735, ax.get_position().y0 + (y + 0.6) / (n + 0.2) * ax.get_position().height - 0.003,
                 f"{p['share_of_failures_in_fast_lane']:.1%}", ha="left", va="center", fontsize=7.5, color=INK)
        table.append(["(b) fast lane, 20% of test PRs: failure rate in lane", label.replace("\n", " "), "fail_rate_ft", p["fail_rate_ft"]])
        table.append(["(b) fast lane, 20% of test PRs: share of all failures in lane", label.replace("\n", " "), "share", p["share_of_failures_in_fast_lane"]])
    base = al["test_fail_rate_given_feedback"]
    ax.axvline(base, color=INK2, linewidth=HAIR, linestyle=(0, (3, 2)), zorder=1)
    ax.text(base, n - 0.35, f"All test PRs {base:.1%}", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([r[0] for r in rows][::-1], color=INK, linespacing=1.15)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xlim(0, 0.155)
    ax.xaxis.set_major_locator(MultipleLocator(0.05))
    ax.xaxis.set_major_formatter(FuncFormatter(pct_fmt))
    ax.set_xlabel("Failure rate in the lane (PRs with feedback)", color=INK2)
    fig.text(0.735, ax.get_position().y1 + 0.004, "Share of all failures in lane", ha="left", va="bottom", fontsize=7, color=INK2)
    fig.text(0.012, 0.593, f"(b) Autonomy limit: a fast lane with lighter review for 20% of all {al['n_test_prs']:,} test PRs, "
             f"chosen by each signal", ha="left", va="bottom", fontsize=8.5, color=INK)

    # ---------------------------------------------------------------- (c) time to trust (E4)
    ax = fig.add_axes([0.10, 0.103, 0.60, 0.201])
    style(ax, grid="both")
    xs = list(range(len(lr)))
    for key, label, col in [("deployment_record", "This deployment’s own record", BLUE),
                            ("product_record_elsewhere", "Same product’s record in other repos", YELLOW)]:
        ys = [r[key] for r in lr]
        ax.plot(xs, ys, color=col, linewidth=LINE_W, solid_capstyle="round", zorder=3)
        for x, y, r in zip(xs, ys, lr):
            dot(ax, x, y, col)
            table.append(["(c) time to trust: failure AUC", label, r["prior_prs_with_feedback"], y])
        ax.text(xs[-1] + 0.18, ys[-1], label, va="center", ha="left", fontsize=7.2, color=INK)
    ax.axhline(0.5, color=INK2, linewidth=HAIR, zorder=1)
    ax.set_xticks(xs)
    ax.set_xticklabels([r["prior_prs_with_feedback"].replace("-", "–") for r in lr])
    ax.set_xlim(-0.3, len(lr) - 0.75)
    ax.set_ylim(0.35, 0.8)
    ax.yaxis.set_major_locator(MultipleLocator(0.1))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.1f}"))
    ax.set_xlabel("Earlier PRs with human feedback in this deployment (agent product × repo)", color=INK2)
    ax.set_ylabel("Test-period AUC (0.5 = chance)", color=INK2)
    fig.text(0.012, 0.314, "(c) Time to trust: how well the deployment’s record predicts a failure report, by length of its history",
             ha="left", va="bottom", fontsize=8.5, color=INK)
    footer(fig, "Source: Study E (hao-li/AIDev); triage_value.json, autonomy_limits.json, local_reliability.json (C_time_to_trust).")
    save(fig, "fig6_track_record_value")
    write_table("fig6_track_record_value", ["panel", "series", "x", "value"], table)


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
    fig4()
    fig5()
    fig6()

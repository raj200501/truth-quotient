"""tq claim-check: test a change's "no behavior change" claim by running both versions.

  python -m tq claim-check                         # HEAD~1 -> HEAD in the current git repository
  python -m tq claim-check --base main --head HEAD --claim "refactor: no behavior change"
  python -m tq claim-check --worktree              # HEAD -> uncommitted working copy
  python -m tq claim-check --pr https://github.com/OWNER/REPO/pull/123 --commits 2

The code under test runs in a sandboxed subprocess (see tq/claimcheck/sandbox.py).
Exit status: 1 if a changed function has a reproduced tier-A counterexample (with --fail-on B, also one
with a caveat); 2 if the check could not run: an invalid argument, a --pr URL, --repo, --base or --head
that cannot be read, a --claim-body-file that cannot be read when --require-claim is given, a --guessed file
that cannot be read or holds no project list, a pull request that could not be fetched, or an internal error;
else 0 (also when nothing could be checked).

With --package-path folders that a guess filled (packages the code imports but nothing in the repository
declares, installed at their newest version), --guessed names those projects: a counterexample whose search
or confirmation runs imported one is graded at most tier B, with a caveat that names it, and a "no
difference" result whose run imported one gets a note (engine.check_change).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

from . import engine, sandbox
from .repro import file_name as repro_file_name
from .slicer import DirTree, GitTree, OverlayTree


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


CHECKED_STATUSES = ("M", "A", "D")   # modified, added, deleted (a moved file is one deleted and one added: --no-renames)


def changed_python_files(repo, base, head):
    if head is None:
        out = git(repo, "diff", "--name-status", "--no-renames", base).stdout
    else:
        out = git(repo, "diff", "--name-status", "--no-renames", base, head).stdout
    return [path for status, _, path in (line.partition("\t") for line in out.splitlines())
            if status in CHECKED_STATUSES and path.endswith(".py")]


SET_ASIDE = {"timeout": "ran past the time limit", "unavailable": "needed a stand-in", "invalid": "the input could not be built",
             "resources": "ran into a resource limit (it could not start a thread or a process, or ran out of memory or open files)"}


def set_aside(result):
    """(number of inputs set aside, why) for a result: inputs on which a version ran past the time limit, ran
    into a resource limit, needed a stand-in or met the sandbox's refusal, or the old version did not repeat
    itself."""
    excluded = result.get("excluded") or {}
    total = sum(excluded.values())
    reasons = {}
    for key, count in excluded.items():
        if key == "sandbox":
            why = "the sandbox refused an operation"
        elif key == "nondeterministic":
            why = "the old version did not repeat its own result"
        elif "/" in key:
            old, _, new = key.partition("/")
            sides = [f"the {side} version {SET_ASIDE.get(kind, kind)}" for side, kind in (("old", old), ("new", new)) if kind in SET_ASIDE]
            why = " and ".join(sides) if len(sides) < 2 or old != new else f"both versions {SET_ASIDE.get(old, old)}"
        else:
            why = key
        reasons[why] = reasons.get(why, 0) + count
    text = "; ".join(f"{why} ({count})" for why, count in sorted(reasons.items(), key=lambda kv: -kv[1])[:3])
    return total, text


def compared(result):
    """The inputs both versions ran to an outcome on and that were compared (set-aside ones not counted)."""
    counts = result.get("counts") or {}
    return counts.get("examples", 0) - set_aside(result)[0]


_CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")


def one_line(text):
    """`text` on one line, its line breaks and other control characters escaped (\\n, \\x1b): the terminal report
    quotes the code under test, and a line it starts must not read as a line of the checker's own (a GitHub
    workflow command starts a line with "::"; a terminal acts on escape sequences)."""
    return _CONTROL.sub(lambda m: {"\n": "\\n", "\r": "\\r"}.get(m.group(), f"\\x{ord(m.group()):02x}"), str(text))


def fmt_outcome(outcome):
    if not outcome:
        return "?"
    after = f"; afterwards {one_line(outcome['state'])}" if outcome.get("state") else ""
    if outcome.get("kind") == "return":
        return f"returns {one_line(outcome.get('value'))}{after}"
    if outcome.get("kind") == "raise":
        return f"raises {one_line(outcome.get('error'))}: {one_line(outcome.get('message', '')[:120])}{after}"
    return one_line(outcome.get("kind", "?"))


def coverage_text(result):
    cov = result.get("coverage") or {}
    parts = []
    for name, data in cov.items():
        if not data["changed"]:
            continue
        side = "old" if name.startswith("<cc:old>") else "new"
        parts.append(f"{side} {data['reached']}/{data['changed']}")
    if not parts and any(data.get("without_code") for data in cov.values()):
        return "none to run: only lines without code changed, such as a removed `else:`"
    return ", ".join(parts) if parts else "no changed lines to reach"


def report(results, claim, out=None):
    out = sys.stdout if out is None else out
    checked = [r for r in results if r.get("status") in ("counterexample", "no_difference", "unknown")]
    differ = [r for r in checked if r["status"] == "counterexample"]
    print(f"Claim Check{(' - ' + claim) if claim else ''}", file=out)
    print(f"{len(checked)} changed function(s); {len(differ)} with a counterexample", file=out)
    for r in results:
        name = f"{r.get('path')}::{r.get('qualname')}"
        if r.get("via"):
            name += f"  (code unchanged; depends on changed name(s): {', '.join(r['via'][:4])})"
        status = r.get("status")
        if status == "counterexample":
            ce = r["counterexample"]
            print(f"\nDIFFERS   {name}  ({one_line(ce['class'])}; evidence tier {r.get('tier', '?')})", file=out)
            if ce.get("minimal_input"):   # (see engine.show_ordinary)
                print(f"  call:  {one_line(ce['call'])}  (the most ordinary input found that shows this difference)", file=out)
                print(f"  smallest input found: {one_line(ce['minimal_input']['call'])}", file=out)
            else:
                print(f"  call:  {one_line(ce['call'])}", file=out)
            print(f"  old:   {fmt_outcome(ce['old'])}", file=out)
            print(f"  new:   {fmt_outcome(ce['new'])}", file=out)
            for caveat in r.get("caveats") or []:
                print(f"  caveat: {one_line(caveat)}", file=out)
            if ce.get("slow"):
                print(f"  note: {one_line(ce['slow'])}", file=out)
            if r.get("repro_path"):
                print(f"  repro: {r['repro_path']}  (reproduced in a fresh process: {r['repro']['reproduced']})", file=out)
        elif status == "no_difference":
            counts = r.get("counts", {})
            print(f"\nSAME ON {compared(r)} INPUTS  {name}", file=out)
            print(f"  the old version returned normally on {counts.get('old_returned', 0)} of them; changed lines reached: {coverage_text(r)}", file=out)
            aside, why = set_aside(r)
            if aside:
                print(f"  {aside} more input(s) set aside: {why}", file=out)
            print(f"  inputs typed from: {', '.join(r.get('inputs_from') or []) or '-'}. Not a proof.", file=out)
            if r.get("weak"):
                w = r["weak"][0]
                print(f"  note: on an input the old version rejected, they differ ({one_line(w.get('class'))}): {one_line(w['call'])} "
                      f"(old {fmt_outcome(w['old'])}; new {fmt_outcome(w['new'])})", file=out)
            if r.get("guessed_note"):
                print(f"  note: {one_line(r['guessed_note'])}", file=out)
        elif status == "unknown":
            print(f"\nUNKNOWN   {name}", file=out)
            print(f"  {one_line(r.get('reason'))}", file=out)
        elif status == "not_compared" and r.get("change") in ("added", "removed"):
            print(f"\n{r['change'].upper():9} {name}", file=out)
        elif status == "skipped":
            print(f"\nNOT COMPARED  {r.get('path')}  ({r.get('reason')})", file=out)
        elif status == "not_compared" and (r.get("change") == "uncovered" or (r.get("change") == "unparsable" and r.get("qualname"))):
            print(f"\nNOT CHECKED  {r.get('path')}::{r.get('qualname')}", file=out)
            print(f"  {one_line(r.get('reason'))}", file=out)
        elif status == "not_compared" and r.get("change") == "unparsable":   # the whole file
            print(f"\nNOT CHECKED  {r.get('path')}", file=out)
            print(f"  {one_line(r.get('reason'))}", file=out)
        if status in ("counterexample", "no_difference", "unknown"):
            for note in r.get("notes") or []:
                print(f"  note: {one_line(note)}", file=out)
    if differ:
        print(f"\n{TIER_RULE}.", file=out)
    sample = sample_folder_text(results)
    if sample:
        print(f"\n{sample.replace('`', '')}", file=out)
    packages = packages_text(results)
    if packages:
        print(f"\n{packages.replace('`', '')}", file=out)
    if any(r.get("repro_path") for r in results):
        print(f"\n{REPRO_WARNING}", file=out)


def sample_folder_text(results):
    """One sentence, for a report whose counterexamples call with paths in the checker's sample folder (see
    fixture.py): those paths are the checker's, not the project's files."""
    roots = sorted({r["fixture"] for r in results if r.get("status") == "counterexample" and r.get("fixture")
                    and r["fixture"] in str((r.get("counterexample") or {}).get("call"))})
    if not roots:
        return ""
    return (f"Paths under {' and '.join(code(root) for root in roots)} name the checker's own sample folder, a few "
            "small files it makes for path inputs; they are not the project's files.")


def code(text):
    """Inline code for a markdown table cell."""
    text = " ".join(str(text).split()).replace("|", "\\|")
    if len(text) > 160:
        text = text[:157] + "..."
    if "`" not in text:
        return f"`{text}`"
    # A fence longer than any run of backticks in the text, padded with spaces (CommonMark), so that no run in the
    # text, which the code under test may have returned, can close the span and let markdown out into the comment.
    longest = max(len(run) for run in re.findall(r"`+", text))
    fence = "`" * (longest + 1)
    return f"{fence} {text} {fence}"


_MARKDOWN = re.compile(r"[\\`*_\[\]<>!#~&]")


def plain(text):
    """Text for a markdown table cell, read as text: on one line, with no "|" to end the cell, and markdown's
    characters escaped.  A caveat quotes names from the code under test (an exception class can be named
    "**x** [y](z)"), and none of it may read as the comment's own markup."""
    return _MARKDOWN.sub(lambda m: "\\" + m.group(), " ".join(str(text).split()).replace("|", "/"))


# Errors whose message names what is missing: the message is the explanation.
NAMING_ERRORS = {"builtins.NameError", "builtins.UnboundLocalError", "builtins.AttributeError", "builtins.ImportError",
                 "builtins.ModuleNotFoundError"}


def outcome_cell(outcome):
    if not outcome:
        return "?"
    after = f"; afterwards {code(outcome['state'])}" if outcome.get("state") else ""
    if outcome.get("kind") == "return":
        return code(outcome.get("value")) + after
    if outcome.get("kind") == "raise":
        error, message = outcome.get("error"), outcome.get("message")
        return f"raises {code(f'{error}: {message}' if message and error in NAMING_ERRORS else error)}" + after
    return outcome.get("kind", "?")


def failing(r, fail_on="A"):
    """Whether a result contradicts the claim outright: a counterexample of a tier that fails the check
    (tier A by default; tier B carries a caveat such as an input both versions reject, an argument whose kind the
    code does not declare, an edge-case input or a difference == does not see)."""
    return r.get("status") == "counterexample" and r.get("tier", "B") in (("A",) if fail_on == "A" else ("A", "B"))


def difference_rows(rows):
    lines = ["| Function | Call | Before | After | Evidence |", "|---|---|---|---|---|"]
    for r in rows:
        ce = r["counterexample"]
        evidence = f"tier {r.get('tier', '?')}" + (f": {'; '.join(r['caveats'])}" if r.get("caveats") else "")
        if ce.get("slow"):
            evidence += f" (note: {ce['slow']})"
        call = code(ce["call"])
        if ce.get("minimal_input"):   # (see engine.show_ordinary, and ORDINARY_NOTE)
            call += f"<br>smallest: {code(ce['minimal_input']['call'])}"
        lines.append(f"| {code(r['path'] + '::' + r['qualname'])} | {call} | {outcome_cell(ce['old'])} | "
                     f"{outcome_cell(ce['new'])} | {plain(evidence)} |")
    return lines


ORDINARY_NOTE = ("Where a call has a smallest input under it, the call shown is the most ordinary input found that shows the "
                 "same difference, and the smallest is the one the search shrank it to; both reproduced in fresh processes.")


def ordinary_note(rows):
    """ORDINARY_NOTE, for a comment with a row that shows a more ordinary input than the smallest one; else ""."""
    return ORDINARY_NOTE if any((r.get("counterexample") or {}).get("minimal_input") for r in rows) else ""


# What a caveat can be, for the comment's text about differences that carry one.
CAVEAT_KINDS = ("such as an input both versions reject or only the new version accepts, an argument of a kind the code does "
                "not declare, an edge-case input, a difference <code>==</code> does not see, a stand-in for missing code, or a "
                "package installed on a guess")

# What tier A needs, for the report and the comment (see engine.grade).
TIER_RULE = ("Tier A needs the old version to have accepted the input (returned, not raised) or to have rejected it by a "
             "check of the changed function's own (a raise statement or sys.exit call in it), every argument to be of a kind "
             "the code declares (a type hint, a default value, a literal the code compares it with, an isinstance check), "
             "and no other caveat; every other difference is tier B, with the caveats that say why")


# Said wherever the report points to the repro scripts: they run outside the sandbox (see repro.WARNING).
REPRO_WARNING = ("A repro script runs the pull request's code with no sandbox, as whoever runs it: run it only in a "
                 "throwaway container or virtual machine.")


def markdown_report(results, claim, repro_link=None, fail_on="A", isolation="sandbox"):
    """A pull request comment: what was contradicted, with inputs, and what was not checked.  Differences
    that carry a caveat (tier B, unless fail_on is "B") are listed apart, folded, so that they do not
    read as the headline.  `isolation` says how the code ran (see footer)."""
    checked = [r for r in results if r.get("status") in ("counterexample", "no_difference", "unknown")]
    differ = [r for r in checked if failing(r, fail_on)]
    caveated = [r for r in checked if r["status"] == "counterexample" and not failing(r, fail_on)]
    same = [r for r in checked if r["status"] == "no_difference"]
    unknown = [r for r in checked if r["status"] == "unknown"]
    unknown += [r for r in results if r.get("status") == "not_compared" and r.get("change") in ("uncovered", "unparsable")]
    claim_text = " ".join((claim or "behavior unchanged").split())[:200].replace("`", "'")
    lines = []
    needs = "standard library only" if not packages_used(differ + caveated) else "standard library, plus any installed package a script names"
    reproduced = ("Each row reproduced in fresh processes. " + (f"Repro scripts ({needs}; exit status 1 when the "
                  f"versions differ): {repro_link}." if repro_link else f"Each has a standalone repro script ({needs}).")
                  + " " + REPRO_WARNING)
    if ordinary_note(differ + caveated):
        reproduced += " " + ordinary_note(differ + caveated)
    if differ:
        lines.append(f"### Claim Check: the claim \"{claim_text}\" is contradicted")
        lines.append("")
        lines.append(f"{len(differ)} of {len(checked)} changed function(s) behave differently from the version they replace, "
                     "on inputs the old version handled" + (" (tier A: inputs it accepted or its own check rejected, "
                                                            "every argument of a kind the code declares)." if fail_on == "A" else "."))
        lines.append("")
        lines += difference_rows(differ)
        lines.append("")
        lines.append(reproduced)
        if caveated:
            lines.append("")
            lines.append(f"<details><summary>{len(caveated)} more function(s) differ only with a caveat ({CAVEAT_KINDS})</summary>")
            lines.append("")
            lines += difference_rows(caveated)
            lines.append("")
            lines.append("</details>")
    elif caveated:
        lines.append(f"### Claim Check: differences with a caveat for \"{claim_text}\"")
        lines.append("")
        lines.append(f"No changed function differs without a caveat; {len(caveated)} of {len(checked)} differ with one "
                     f"({CAVEAT_KINDS}). Whether that matters is for the reviewer to judge.")
        lines.append("")
        lines += difference_rows(caveated)
        lines.append("")
        lines.append(reproduced)
    elif same:
        lines.append(f"### Claim Check: no difference found for \"{claim_text}\"")
    else:
        lines.append(f"### Claim Check: nothing in this change could be checked for \"{claim_text}\"")
    if same:
        lines.append("")
        lines.append("No difference found (not a proof): " + ", ".join(
            f"{code(r['qualname'])} ({compared(r)} inputs{aside_text(r)}, changed lines run: {coverage_text(r)}"
            + (f"; note: {r['guessed_note']}" if r.get("guessed_note") else "") + ")" for r in same[:10]))
    if unknown:
        lines.append("")
        lines.append("Not checked: " + "; ".join(f"{code(r.get('qualname') or r.get('path'))}: {code((r.get('reason') or 'unknown')[:120])}"
                                                 for r in unknown[:10]))
    gone = [r for r in results if r.get("status") == "skipped"]
    gone += [r for r in results if r.get("status") == "not_compared" and r.get("change") in ("added", "removed")]
    if gone:
        lines.append("")
        lines.append("Added or removed, so not compared: " + ", ".join(
            f"{code(r['path'])} ({r.get('change', 'skipped')})" if r.get("status") == "skipped"
            else f"{code(r['path'] + '::' + str(r.get('qualname')))} ({r['change']})" for r in gone[:12])
            + (f", and {len(gone) - 12} more" if len(gone) > 12 else ""))
    sample = sample_folder_text(differ + caveated)
    if sample:
        lines.append("")
        lines.append(sample)
    packages = packages_text(results)
    if packages:
        lines.append("")
        lines.append(f"<sub>{packages}</sub>")
    lines.append("")
    lines.append("<sub>Claim Check runs the old and the new version of each changed function on generated inputs, "
                 + FOOTER_ISOLATION.get(isolation, FOOTER_ISOLATION["sandbox"]) + ". A difference counts only on an input the old "
                 "version handled (it returned, rejected the input with an error it raises on purpose, or exited through "
                 "<code>sys.exit</code>) and only if it repeats in fresh processes. " + TIER_RULE + ".</sub>")
    return "\n".join(lines) + "\n"


FOOTER_ISOLATION = {
    "sandbox": "each in a sandbox without network or file writes outside temporary folders of its own",
    "audit-hook": ("each in a sandbox that refuses network access and file writes made from Python, a guard against "
                   "accidents rather than against code written to get past it (the operating system's layers, which need "
                   "root, were not all available here)"),
    "none": "without the sandbox (<code>--no-sandbox</code>: the code was trusted)",
}


def isolation_level(sandboxed, layers=None, results=()):
    """How the code ran, for the report: "sandbox" (the operating-system layers that hold against code written to
    get out, see isolated, plus the audit hook), "audit-hook" (the audit hook, resource limits and whichever of those
    layers there were) or "none".  The weakest run decides: with `results`, "sandbox" only if every run behind them
    (each search, each confirming run of a repro script) had those layers, as the checker set them up for it."""
    if not sandboxed:
        return "none"
    layers = sandbox.isolation() if layers is None else layers
    return "sandbox" if isolated(layers) and not short_runs(results) else "audit-hook"


def repro_runs(result):
    """Every run of a repro script behind one result: the shown counterexample's, the smallest input's when a more
    ordinary one is shown in its place, and those of a more ordinary input that was not shown (engine.show_ordinary)."""
    yield from (result.get("repro") or {}).get("runs") or []
    yield from (((result.get("counterexample") or {}).get("minimal_input") or {}).get("repro") or {}).get("runs") or []
    yield from ((result.get("ordinary_input") or {}).get("repro") or {}).get("runs") or []


def run_layers(results):
    """The layers each run behind the results had (see sandbox._layers_of): every search's and every confirming run's."""
    for result in results:
        if result.get("layers"):
            yield result["layers"]
        for run in repro_runs(result):
            if run.get("layers"):
                yield run["layers"]


def short_runs(results):
    """The layers of the runs that went without one that `isolated` asks of the probe."""
    return [layers for layers in run_layers(results)
            if not (layers.get("user") == "nobody" and layers.get("network_namespace") is True
                    and layers.get("private_tmp") is True and (layers.get("landlock_abi") or 0) >= 1
                    and bool(layers.get("memory_cgroup")))]


def aside_text(result):
    aside, why = set_aside(result)
    return f"; {aside} more set aside: {why}" if aside else ""


def packages_used(results):
    return sorted({name for r in results for name in (r.get("packages") or {}).get("used", [])})


def packages_text(results):
    """Which installed packages ran for real and which got stand-ins (installed mode only)."""
    if not any("packages" in r for r in results):
        return ""
    used = set(packages_used(results))
    reports = [r.get("packages") or {} for r in results]
    failed = sorted({name for p in reports for name in p.get("failed", {})})
    project = {name for p in reports for name in p.get("project", [])}
    tops = {name.split(".")[0] for name in project}
    stand_ins = {}
    for r in results:
        for side in (r.get("load") or {}).values():
            for name in (side or {}).get("stubbed", []):
                top = name.split(".")[0]
                part = next((f for f in failed if name == f or name.startswith(f + ".")), None)
                if name in project:
                    # A name under one of the project's own top-level names (a compiled extension, a generated
                    # file, or an installed package that a directory of the project shadows).
                    stand_ins[name] = f"the project has its own {code(top)}, so this was not imported from an installed package"
                elif part:
                    stand_ins[part] = "could not be imported in the sandbox"
                elif top not in used:
                    stand_ins[top] = "not installed"
    for name in failed:
        if name.split(".")[0] not in tops:
            stand_ins.setdefault(name, "could not be imported in the sandbox")
    parts = []
    if used:
        parts.append("Installed packages run for real: " + ", ".join(code(n) for n in sorted(used)) + ".")
    if stand_ins:
        parts.append("Stand-ins, so inputs that needed them were set aside: " + ", ".join(
            f"{code(name)} ({why})" for name, why in sorted(stand_ins.items())) + ".")
    return " ".join(parts)


def package_folders(folders, exclude=()):
    """The --package-path folders that exist, as real paths, without any inside `exclude` (the repository being
    checked): the repository's modules must come from the version under test, never from disk."""
    skip = [os.path.realpath(path) for path in exclude]
    out = []
    for folder in folders:
        real = os.path.realpath(folder)
        if os.path.isdir(real) and not any(real == s or real.startswith(s + os.sep) for s in skip):
            out.append(real)
    return list(dict.fromkeys(out))


def guessed_projects(path):
    """The projects a --guessed file names: {project: [top-level modules]}, from {"projects": {...}} (the GitHub
    Action's guessed.json) or {"projects": [names]}.  ValueError when it holds neither."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    projects = data.get("projects") if isinstance(data, dict) else None
    if isinstance(projects, list) and all(isinstance(name, str) for name in projects):
        return {name: [] for name in projects}
    if isinstance(projects, dict) and all(isinstance(name, str) and isinstance(modules, list)
                                          for name, modules in projects.items()):
        return {name: [m for m in modules if isinstance(m, str)] for name, modules in projects.items()}
    raise ValueError(f'{path} does not hold {{"projects": {{project: [modules]}}}}')


def isolated(layers):
    """Whether the sandbox holds against native code, as `sandbox.isolation()` reports it from inside a probe run: the
    unprivileged user, no_new_privs, a network namespace of its own, the private folders with the memory cgroup that
    comes with them, and Landlock in force.  The checker sets those up only as root, and child.NATIVE asks for the
    same before it lets the code call native code itself."""
    return (layers.get("uid") == sandbox.NOBODY and layers.get("network") == "isolated" and layers.get("no_new_privs") is True
            and layers.get("private_tmp") is True and layers.get("landlock") is True and layers.get("memory_cgroup") is True)


def package_mode(setting, sandboxed=True, layers=None):
    """("installed" | "stand-ins", a note for the terminal or "").  Installed packages are imported for
    real only where the sandbox holds without the audit hook: compiled code in a package (a database
    driver, an HDF5 reader) can open a socket or write a file without Python seeing it, so it needs the
    operating-system layers around it (see isolated).  With --no-sandbox the code is trusted."""
    if setting == "stand-ins" or not sandboxed:
        return ("stand-ins" if setting == "stand-ins" else "installed"), ""
    layers = sandbox.isolation() if layers is None else layers
    if isolated(layers):
        return "installed", ""
    if setting == "installed":
        return "installed", ("Claim Check: warning: installed packages run for real here without all of the sandbox's "
                             "operating-system layers (the unprivileged user, the private network, the private folders and "
                             "Landlock, which need root); compiled code in them is beyond its audit hook.")
    return "stand-ins", ("Claim Check: installed packages are replaced by stand-ins, because the sandbox here does not have all "
                         "of its operating-system layers (an unprivileged user, no network, private folders and Landlock, "
                         "which need root, as in the GitHub Action). Pass --packages installed to import them anyway.")


def main(argv=None):
    try:
        return run(argv)
    except Exception:   # an internal error must not exit 1, the status of a reproduced counterexample
        import traceback
        traceback.print_exc()
        print("Claim Check could not finish: internal error (above).", file=sys.stderr)
        return 2


def run(argv=None):
    parser = argparse.ArgumentParser(prog="tq claim-check", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default=None, help="old revision (default HEAD~1, or HEAD with --worktree)")
    parser.add_argument("--head", default="HEAD", help="new revision (default HEAD)")
    parser.add_argument("--worktree", action="store_true", help="compare HEAD with the uncommitted working copy")
    parser.add_argument("--pr", default=None, help="GitHub pull request URL (fetched with git)")
    parser.add_argument("--commits", type=int, default=None, help="number of commits in the pull request")
    parser.add_argument("--path", action="append", default=[], help="only these files")
    parser.add_argument("--claim", default="", help="the claim, usually the pull request title")
    parser.add_argument("--claim-body-file", default=None, help="file holding the pull request description")
    parser.add_argument("--require-claim", action="store_true",
                        help="exit 0 without checking unless the title/description claim unchanged behavior")
    parser.add_argument("--examples", type=int, default=300)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--json", default=None, help="write all results as JSON")
    parser.add_argument("--markdown", default=None, help="write a pull request comment (markdown)")
    parser.add_argument("--repro-link", default=None, help="where the repro scripts can be downloaded (for --markdown)")
    parser.add_argument("--repro-dir", default="claimcheck-repro")
    parser.add_argument("--no-sandbox", action="store_true", help="run without the OS sandbox (trusted code only)")
    parser.add_argument("--packages", choices=("auto", "installed", "stand-ins"), default="auto",
                        help="auto (default): installed where the sandbox has the operating-system layers that hold "
                             "against compiled code (the checker runs as root on Linux, as in the GitHub Action), else "
                             "stand-ins; installed: "
                             "import installed packages for real, inside the sandbox; stand-ins: replace every package "
                             "outside the standard library with a stand-in")
    parser.add_argument("--package-path", action="append", default=[], metavar="DIR",
                        help="a folder of installed packages (pip install --target) that the sandboxed run imports from "
                             "too, after this Python's own (only with installed packages; never imported by the checker)")
    parser.add_argument("--guessed", default=None, metavar="FILE",
                        help="a JSON file naming the projects that a guess installed into the --package-path folders, as "
                             "the GitHub Action writes it ({\"projects\": {project: [modules]}}): they come at their newest "
                             "version, so a counterexample whose run imported one is graded at most tier B, with a caveat "
                             "that names it, and a no-difference result whose run imported one gets a note")
    parser.add_argument("--fail-on", choices=("A", "B"), default="A",
                        help="exit 1 for counterexamples of this tier or stronger: A (default) or B (also those with a caveat)")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):   # a character the terminal cannot show is escaped, not fatal
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    budget = {"max_examples": args.examples, "seconds": args.seconds}
    projects = None
    if args.guessed:
        try:
            projects = guessed_projects(args.guessed)
        except (OSError, ValueError) as error:
            parser.error(f"cannot read --guessed: {error}")
    layers = sandbox.isolation() if not args.no_sandbox else {}
    packages, note = package_mode(args.packages, sandboxed=not args.no_sandbox, layers=layers)
    if note:
        print(note, file=sys.stderr)
    if args.require_claim:
        from .claims import claims_unchanged
        body = ""
        if args.claim_body_file:
            try:
                with open(args.claim_body_file, encoding="utf-8", errors="replace") as handle:
                    body = handle.read()
            except OSError as error:
                parser.error(f"cannot read --claim-body-file: {error}")
        included, tier, why = claims_unchanged(args.claim, body)
        if not included:
            print(f"Claim Check: no claim of unchanged behavior ({why}); nothing to check.")
            return 0
        print(f"Claim Check: claim of unchanged behavior found (tier {tier}: "
              f"{'explicit statement in the description' if tier == 'A' else 'refactor-type title'}).")

    cleanup = None
    if args.pr:
        from .prsource import PullRequest, parse_pr
        try:
            owner, repo, number = parse_pr(args.pr)
        except ValueError as error:
            parser.error(str(error))
        cleanup = tempfile.mkdtemp(prefix="claimcheck-")
        pr = PullRequest(owner, repo, number, cleanup, commits=args.commits).fetch()
        if pr.error:
            print(f"could not fetch {args.pr}: {pr.error}", file=sys.stderr)
            return 2
        old_tree, new_tree = pr.trees()
        paths = [p for s, p in pr.changed_files() if s in CHECKED_STATUSES and p.endswith(".py")]
        claim = args.claim
    else:
        repo = os.path.abspath(args.repo)
        # git diff fails quietly on a revision it cannot read, which would check nothing and pass: refuse first.
        if git(repo, "rev-parse", "--git-dir").returncode != 0:
            parser.error(f"--repo {args.repo}: not a git repository")
        default_base = "HEAD" if args.worktree else f"{args.head}~1"
        for rev in [args.base or default_base] + ([] if args.worktree else [args.head]):
            if git(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").returncode != 0:
                hint = " (a first commit has no parent: give --base)" if rev == default_base and not args.base else ""
                parser.error(f"no commit {rev!r} in {args.repo}{hint}")
        if args.worktree:
            base = args.base or "HEAD"
            old_tree = GitTree(repo, base)
            disk = DirTree(repo)
            paths = changed_python_files(repo, base, None)
            new_tree = OverlayTree(old_tree, {p: disk.read(p) for p in paths})
        else:
            base = args.base or f"{args.head}~1"
            old_tree, new_tree = GitTree(repo, base), GitTree(repo, args.head)
            paths = changed_python_files(repo, base, args.head)
        claim = args.claim or (git(repo, "log", "-1", "--format=%s", args.head).stdout.strip() if not args.worktree else "")
    if args.path:
        paths = [p for p in paths if p in set(args.path)]
    sources = []
    for path in paths:
        sources += [old_tree.read(path) or "", new_tree.read(path) or ""]
    results = []
    real = engine.INSTALLED if packages == "installed" else ()
    outside = [d for d in (cleanup, None if args.pr else repo) if d]
    folders = package_folders(args.package_path, exclude=outside)
    extra = [*engine.import_paths(exclude=outside), *folders] if real else ()
    table = None
    if real and projects is not None:
        # Made once, here, from the folders' metadata (no package code runs), and handed to every check.
        table = engine.guessed_table(folders, projects)
        if table["missing"]:
            print("Claim Check: warning: --guessed names projects that no --package-path folder holds: "
                  + ", ".join(table["missing"][:10]), file=sys.stderr)
    for path in paths:
        results += engine.check_file(old_tree, new_tree, path, budget=budget, sources=sources, claim=claim,
                                     sandboxed=not args.no_sandbox, real_packages=real, extra_paths=extra, guessed=table)
    level = isolation_level(not args.no_sandbox, layers, results)   # the weakest run's, now that they ran
    short = short_runs(results) if not args.no_sandbox else []
    for r in results:
        repro = r.get("repro")
        if repro and r.get("status") == "counterexample":
            os.makedirs(args.repro_dir, exist_ok=True)
            name = repro_file_name(r["path"], r["qualname"])
            r["repro_path"] = os.path.join(args.repro_dir, name)
            with open(r["repro_path"], "w", encoding="utf-8", errors="backslashreplace") as handle:
                handle.write(repro["script"])
    # The files first, so that a failure while printing cannot cost them.
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write(markdown_report(results, claim, args.repro_link, args.fail_on, level))
    if args.json:
        slim = []
        for r in results:
            r = dict(r)
            if r.get("repro"):
                r["repro"] = {k: v for k, v in r["repro"].items() if k != "script"}
            slim.append(r)
        with open(args.json, "w", encoding="utf-8") as handle:
            runs = {"runs_short_of_a_layer": len(short)} | ({"weakest_run": short[0]} if short else {})
            json.dump({"claim": claim, "isolation": {"level": level, "layers": layers, "packages": packages, **runs},
                       "results": slim}, handle, indent=1, default=repr)
    report(results, claim)
    if cleanup:
        import shutil
        shutil.rmtree(cleanup, ignore_errors=True)
    return 1 if any(failing(r, args.fail_on) for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

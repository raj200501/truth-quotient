"""Which of a run's modules came from packages installed on a guess, and what a result then says.

A guess (deps.guess: an import that nothing in the repository declares, mapped to a project among the most
downloaded on PyPI) installs the newest version of the project that has a wheel, which may not be the version the
project's users run.  So a counterexample whose search or confirmation imported such a package is graded at most
tier B, with a caveat that names it, and a "no difference" result whose run imported one keeps its verdict and gets
a note (engine.check_change).

Whoever installed the guess knows the folder and the projects (the study's runner, the GitHub Action, the CLI's
--guessed), and makes the table once per check, outside the code under test (`table`): each guessed distribution's
module files, from its RECORD (importlib.metadata) in that folder.  The sandboxed run takes a snapshot of sys.modules
at its end, after both versions and the control copies ran (runtime.module_files, in child.main and in the repro
script's runs), and `attribute` names the projects whose files those modules came from.  By file, not by module
name: a namespace package that a guessed and a declared project share (google, azure) counts only when a module the
guessed project installed was loaded.  Modules the checker imports itself are not in package folders, and a
stand-in is no module, so neither counts.

Standard library only: the search's process imports this module too (importlib.metadata only where a table is made).
"""
import os
import re

MAX_MODULES = 12          # module names kept for one project in a result
MAX_FALLBACK = 50_000     # files listed for a distribution without a RECORD


def canonical(name):
    """A project name normalized as in PEP 503 (deps.canonical, which this module does not import)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _listed(folder, entry):
    """The files the distribution whose metadata folder is `entry` lists (its RECORD, as importlib.metadata reads
    it), each relative to `folder` and inside it; None when it lists none."""
    import importlib.metadata
    import pathlib
    try:
        files = importlib.metadata.PathDistribution(pathlib.Path(folder, entry)).files
    except Exception:   # an unreadable or malformed RECORD: the distribution lists nothing
        return None
    if files is None:
        return None
    out = []
    for path in files:
        text = os.path.normpath(str(path))
        if not os.path.isabs(text) and text != ".." and not text.startswith(".." + os.sep):
            out.append(text)
    return out


def _under(folder, modules):
    """The files under the top-level modules `modules` in `folder` (a package folder of that name, or a module file
    named after it), relative to the folder: for a distribution without a RECORD."""
    out = []
    try:
        entries = os.listdir(folder)
    except OSError:
        return out
    for entry in entries:
        if entry.split(".")[0] not in modules:
            continue
        path = os.path.join(folder, entry)
        if os.path.isdir(path) and not os.path.islink(path) and entry in modules:
            for root, dirs, files in os.walk(path):
                out += [os.path.relpath(os.path.join(root, name), folder) for name in files]
                if len(out) > MAX_FALLBACK:
                    return out[:MAX_FALLBACK]
        elif os.path.isfile(path):
            out.append(entry)
    return out


def table(folders, projects):
    """What the sandbox needs to tell which modules came from a guess: {"files": {folder: {project: [module files,
    relative to the folder]}}, "missing": [projects found in no folder]}.

    `projects` names the distributions installed on a guess: {project: [top-level modules]}, as deps.provided_modules
    gives them (the runner's install.inferred.installed_modules, the Action's guessed.json), or a list of names.
    `folders` are the pip --target folders they were installed into; each is keyed by its real path.  A distribution
    is matched by its metadata folder's name, as deps.provided_modules names it.  Its files are those its RECORD lists
    that a module can be loaded from (a source, bytecode or extension file, by this Python's suffixes; not the
    __pycache__ copies), inside the folder.  A file that a distribution not named in `projects` lists too, in the same
    folder, is left out: that one put it there first, and pip --target keeps what a folder already holds (a guess
    installs after what the repository declares).  A distribution without a RECORD counts with every file under the
    top-level modules `projects` gives it."""
    if isinstance(projects, dict):
        wanted = {canonical(str(name)): [str(m) for m in (modules or ()) if isinstance(m, str)]
                  for name, modules in projects.items()}
    else:
        wanted = {canonical(str(name)): [] for name in projects or ()}
    import importlib.machinery
    suffixes = tuple(importlib.machinery.all_suffixes())
    out, found = {}, set()
    for folder in dict.fromkeys(folders or ()):
        real = os.path.realpath(folder)
        try:
            entries = sorted(os.listdir(real))
        except OSError:
            continue
        mine, others = {}, set()
        for entry in entries:
            if not entry.endswith(".dist-info"):
                continue
            project = canonical(entry[:-len(".dist-info")].rsplit("-", 1)[0])
            files = _listed(real, entry)
            if project in wanted:
                found.add(project)
                if files is None:
                    files = _under(real, set(wanted[project]))
                mine.setdefault(project, set()).update(
                    f for f in files if f.endswith(suffixes) and "__pycache__" not in f.split(os.sep))
            elif files:
                others.update(files)
        lists = {project: sorted(files - others) for project, files in sorted(mine.items())}
        lists = {project: files for project, files in lists.items() if files}
        if lists:
            out.setdefault(real, {}).update(lists)
    return {"files": out, "missing": sorted(set(wanted) - found)}


def folders(table):
    """The folders of a table, as real paths."""
    return sorted((table or {}).get("files") or {})


def owners(table):
    """{the real path of a module file: the project that installed it} for a table."""
    out = {}
    for folder, projects in sorted(((table or {}).get("files") or {}).items()):
        for project in sorted(projects):
            for path in projects[project]:
                out.setdefault(os.path.join(folder, path), project)
    return out


def outermost(names, limit=MAX_MODULES):
    """The names among `names` (dotted module names) that no other one contains: polars for polars, polars.io and
    polars.io.csv; google.cloud.storage for it and its submodules.  At most `limit`, sorted."""
    names = set(names)
    keep = [name for name in names
            if not any(".".join(name.split(".")[:count]) in names for count in range(1, name.count(".") + 1))]
    return sorted(keep)[:limit]


def attribute(files, table):
    """{project: [modules]} for the modules in `files` ({module name: the real path of its file}, the snapshot
    runtime.module_files takes) whose file a distribution of the table installed: for each such project, the
    outermost of those modules (see outermost)."""
    owner = owners(table)
    found = {}
    for module, path in (files or {}).items():
        project = owner.get(path) if isinstance(path, str) else None
        if project is not None and isinstance(module, str):
            found.setdefault(project, set()).add(module)
    return {project: outermost(modules) for project, modules in sorted(found.items())}


def merge(*found):
    """The union of several attributions ({project: [modules]}), as one."""
    out = {}
    for one in found:
        for project, modules in (one or {}).items():
            out.setdefault(project, set()).update(modules or ())
    return {project: outermost(modules) for project, modules in sorted(out.items())}


def names(found, limit=4):
    """The projects of an attribution in plain words: "polars" (a module named as its project), "pyyaml's yaml",
    "polars and pyyaml's yaml"; past `limit` projects, "and 3 more"."""
    parts, several = [], False
    for project, modules in sorted(found.items()):
        modules = [m for m in modules or () if m] or [project]
        if all(canonical(m) == project for m in modules):
            parts.append(project)
        else:
            several = several or len(modules) > 1
            shown = ", ".join(modules[:3]) + (f" and {len(modules) - 3} more" if len(modules) > 3 else "")
            parts.append(f"{project}'s {shown}")
    if len(parts) > limit:
        parts = parts[:limit] + [f"{len(parts) - limit} more"]
    if len(parts) == 1:
        return parts[0]
    return ("; " if several else ", ").join(parts[:-1]) + (";" if several else "") + " and " + parts[-1]


def _why(found):
    """Why a package installed on a guess weakens a result, for one project or several."""
    if len(found) == 1:
        return ("installed on a guess at its newest version, since nothing in the repository names a version; the "
                "project's users may run another version")
    return ("installed on a guess at their newest versions, since nothing in the repository names a version; the "
            "project's users may run other versions")


def caveat(found):
    """A counterexample's caveat: the run imported packages installed on a guess (`found`, an attribution)."""
    return f"the run imported {names(found)} ({_why(found)})"


def note(found):
    """A "no difference" result's note: the run imported packages installed on a guess (`found`, an attribution)."""
    return f"the run imported {names(found)} ({_why(found)}, on which the old and the new code may differ where they did not here)"


UNKNOWN = ("the checker could not tell which of the packages installed on a guess the run imported (they come at their "
           "newest versions, since nothing in the repository names a version; the project's users may run other versions)")

"""For this crate and ../posts: prove it and a program that uses it with Rattle, run the program, and plant bugs, which
Rattle has to refuse.

  python check.py /path/to/rattle/rattle [--bazel bazelisk] [--workspace DIR] [--root BAZEL_OUTPUT_ROOT] [--log check.log]

The first argument is the folder `rattle/` of Rattle's repository, with its compiler at build/rattle (see README.md).
This crate's bugs are those of ../tla/check.py. The last two changes there are harmless rewrites, and are here only for
comparison: the proof is written for one text, so a refusal alone doesn't say that the code is wrong.

The first build in a workspace also proves Rattle's logic and standard library (about 25 minutes on 4 cores), and Bazel keeps
that by the workspace's path. So give a --workspace to keep; its folders for the crates and programs are written again each time.
"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
POSTS = os.path.join(HERE, "..", "posts")
# In the form of ../tla/check.py: (what, function, where, old text, new text, something: it is a bug)
POSTS_CHANGES = [
    ("posts: a lower score ranks higher", "before", "code", "a.0 > b.0 ||", "a.0 < b.0 ||", "Ensures"),
    ("posts: a tie in score goes to the higher ID", "before", "code", "a.1 <= b.1", "a.1 >= b.1", "Ensures"),
    ("posts: ties are not broken", "before", "code", "(a.0 == b.0 && a.1 <= b.1)", "a.0 == b.0", "Ensures"),
    ("posts: ties are not broken, in code and spec", "before", "both", None, None, "Ensures"),
    ("posts: the sort's comparison is backwards", "top_k", "code", "if !before(b, a) {", "if !before(a, b) {", "Ensures"),
    ("posts: the copy is not sorted", "top_k", "code", "copy.sort_unstable_by(", "let _ = (", "Ensures"),
    ("posts: the guard skips the first later post", "meets_b", "code", "let mut j = m;", "let mut j = m + 1;", "Ensures"),
    ("posts: the shortcut is always taken", "top_k", "code", "if meets_b(posts, k) {", "if true {", "NoFault"),
    ("posts: contract: as many items as asked for, even past the end", "top_k_prefix", "specs", "length out ≡ min k (length xs)",
     "length out ≡ k", "Ensures"),
    ("posts: contract: what is left out ranks before the result", "top_k_prefix", "specs", "Separated out rest", "Separated rest out",
     "Ensures"),
    ("posts: contract: the guard may do nothing, but allocates", "meets_b", "code", "let n = posts.len();", "let n = posts.len();\n    "
     "let mut kept: Vec<u64> = Vec::new();\n    kept.push(1);", "Allows"),
]
# What a function may do is in specs/Allows.antt, which the TLA+ model doesn't have.
TOPK_CHANGES = [
    ("contract: the guard may do nothing, but allocates", "meets_b", "code", "let n = keys.len();", "let n = keys.len();\n    "
     "let mut kept: Vec<u64> = Vec::new();\n    kept.push(1);", "Allows"),
    ("contract: top_k may do nothing, but allocates", "top_k", "allows", '("top_k", allocations)', '("top_k", no_more)', "Allows"),
]


def tla_changes():
    spec = importlib.util.spec_from_file_location("tla_check", os.path.join(HERE, "..", "tla", "check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CHANGES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rattle")
    parser.add_argument("--bazel", default="bazelisk")
    parser.add_argument("--root")
    parser.add_argument("--workspace")
    parser.add_argument("--jobs", default="4")
    parser.add_argument("--log")
    args = parser.parse_args()
    lines, bad = [], 0

    def say(ok, text):
        nonlocal bad
        bad += ok is False
        lines.append(f"{'BAD ' if ok is False else 'ok  ' if ok else 'note'} {text}")
        print(lines[-1], flush=True)

    with tempfile.TemporaryDirectory() as temporary:
        folder = os.path.abspath(args.workspace or temporary)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "MODULE.bazel"), "w") as handle:
            handle.write('bazel_dep(name = "rattle")\n'
                         f'local_path_override(module_name = "rattle", path = "{os.path.abspath(args.rattle)}")\n')

        def copy(source, name):
            target = os.path.join(folder, name)
            if os.path.exists(target):
                shutil.rmtree(target)
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("check.*", "__pycache__", "program"))
            return target

        def replace(crate, where, old, new):
            path = os.path.join(crate, *{"code": ("src", "lib.rt"), "specs": ("specs", "Lib.antt"),
                                         "allows": ("specs", "Allows.antt")}[where])
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            if old not in text:
                sys.exit(f"the text to change is not there: {old}")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text.replace(old, new, 1))

        def build(name):
            """(whether Rattle accepts the target, what it printed)"""
            command = [args.bazel, *([f"--output_user_root={args.root}"] if args.root else []), "build", f"--jobs={args.jobs}",
                       "--noshow_progress", f"//{name}:{name}"]
            run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
            return run.returncode == 0, run.stdout + run.stderr

        for source, name, program, changes in ((HERE, "topk", "program", tla_changes() + TOPK_CHANGES), (POSTS, "posts", "posts_program", POSTS_CHANGES)):
            copy(source, name)
            copy(os.path.join(source, "program"), program)
            accepted, out = build(name)
            say(accepted, f"{name}: " + ("every proof is accepted" if accepted else f"refused:\n{out[-3000:]}"))
            accepted, out = build(program)
            axioms = re.findall(r"^.*axiom.*$", out, re.M | re.I)
            say(accepted and not axioms, f"{name}: a program that uses it: " + (
                f"refused:\n{out[-3000:]}" if not accepted else f"axioms: {axioms}" if axioms else "verdict given, with no axioms"))
            if accepted:
                status = subprocess.run([os.path.join(folder, "bazel-bin", program, program)]).returncode
                with open(os.path.join(source, "program", "src", "main.rt"), encoding="utf-8") as handle:
                    promised = int(re.search(r"ensures \{ result ≡ (\d+) \}", handle.read()).group(1))
                say(status == promised, f"{name}: the executable from that verdict exits with {status}; its contract says {promised}")
            for what, _, where, old, new, bug in changes:
                crate = copy(source, name)
                if where == "both":
                    replace(crate, "code", "(a.0 == b.0 && a.1 <= b.1)", "a.0 == b.0")
                    replace(crate, "specs", "((a.0 ≡ b.0) × (a.1 ≤ b.1))", "(a.0 ≡ b.0)")
                else:
                    replace(crate, where, old, new)
                accepted, out = build(name)
                if not accepted and name not in "".join(re.findall(r"^error.*\n.*", out, re.M)):
                    sys.exit(f"{what}: the build failed, but not on the crate:\n{out[-3000:]}")
                goals = re.findall(r"^    goal ([\w-]+), line (\d+)", out, re.M)
                why = ("open goals " + ", ".join(f"{g} (line {n})" for g, n in goals) if goals else
                       "; ".join(re.findall(r"^error: ([^\n]{0,160})", out, re.M)[:2]))
                say(not accepted if bug else None, f"{what}: " + (f"refused: {why}" if not accepted else "accepted"))
            copy(source, name)
        lines.append(f"{len(lines) - bad} of {len(lines)} as expected" if bad else "all as expected")
        print(lines[-1])
    if args.log:
        with open(args.log, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

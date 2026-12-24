"""Prove the crate and a program that uses it with Rattle, run the program, and plant bugs, which Rattle has to refuse.

  python check.py /path/to/rattle/rattle [--bazel bazelisk] [--workspace DIR] [--root BAZEL_OUTPUT_ROOT] [--log check.log]

The first argument is the folder `rattle/` of Rattle's repository, with its compiler at build/rattle (see README.md).
The bugs are those of ../tla/check.py. The last two changes there are harmless rewrites, and are here only for
comparison: the proof is written for one text, so a refusal alone doesn't say that the code is wrong.

The first build in a workspace also proves Rattle's logic and standard library (about 25 minutes on 4 cores), and Bazel keeps
that by the workspace's path. So give a --workspace to keep; its folders topk and program are written again each time.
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

        def build(target, change=None):
            """(whether Rattle accepts the target, what it printed)"""
            crate, program = os.path.join(folder, "topk"), os.path.join(folder, "program")
            for old_copy in (crate, program):
                if os.path.exists(old_copy):
                    shutil.rmtree(old_copy)
            shutil.copytree(HERE, crate, ignore=shutil.ignore_patterns("check.*", "__pycache__", "program"))
            shutil.copytree(os.path.join(HERE, "program"), program)
            if change:
                _, _, where, old, new, _ = change
                path = os.path.join(crate, *{"code": ("src", "lib.rt"), "specs": ("specs", "Lib.antt")}[where])
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
                if old not in text:
                    sys.exit(f"{change[0]}: the text to change is not there")
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(text.replace(old, new, 1))
            command = [args.bazel, *([f"--output_user_root={args.root}"] if args.root else []), "build", f"--jobs={args.jobs}",
                       "--noshow_progress", target]
            run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
            return run.returncode == 0, run.stdout + run.stderr

        accepted, out = build("//topk:topk")
        say(accepted, "the crate: " + ("every proof is accepted" if accepted else f"refused:\n{out[-3000:]}"))
        accepted, out = build("//program:program")
        axioms = re.findall(r"^.*axiom.*$", out, re.M | re.I)
        say(accepted and not axioms, "a program that uses it: " + (
            f"refused:\n{out[-3000:]}" if not accepted else f"axioms: {axioms}" if axioms else "verdict given, with no axioms"))
        if accepted:
            status = subprocess.run([os.path.join(folder, "bazel-bin", "program", "program")]).returncode
            say(status == 136, f"the executable from that verdict exits with {status}; its contract says 136")
        for change in tla_changes():
            accepted, out = build("//topk:topk", change)
            if not accepted and "topk" not in "".join(re.findall(r"^error.*\n.*", out, re.M)):
                sys.exit(f"{change[0]}: the build failed, but not on the crate:\n{out[-3000:]}")
            reasons = re.findall(r"^    goal ([\w-]+), line (\d+)", out, re.M)
            why = ("open goals " + ", ".join(f"{g} (line {n})" for g, n in reasons) if reasons else
                   "; ".join(re.findall(r"^error: ([^\n]{0,160})", out, re.M)[:2]))
            say(not accepted if change[5] else None, f"{change[0]}: " + (f"refused: {why}" if not accepted else "accepted"))
        lines.append(f"{len(lines) - bad} of {len(lines)} as expected" if bad else "all as expected")
        print(lines[-1])
    if args.log:
        with open(args.log, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

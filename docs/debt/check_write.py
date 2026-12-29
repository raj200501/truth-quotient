"""What `tq debt --write` does to files, apart from what it proves.

    python3 docs/debt/check_write.py FOLDER..

Works on a copy.  In every file that is changed, no comment may be lost or added, nothing may differ outside the functions that
are proved, and Python has to compile it if it did before.  A second run must find nothing more to do.  Needs TLC and Rattle
as `tq debt` does ($TQ_TLA_JAR, ..).
"""

import ast
import collections
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import tokenize
import warnings

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tq.debt import cli, tidy   # noqa: E402


def comments(text):
    return collections.Counter(t.string.strip() for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT)


def without(text, names):
    tree = ast.parse(text)
    for name, function in tidy.functions(tree).items():
        if name in names:
            function.body = [ast.Pass()]
    return ast.dump(tree)


def compiles(path):
    try:
        compile(path.read_bytes(), path, "exec")
    except (SyntaxError, ValueError):
        return False
    return True


def wrong(old, new, proved):
    """What is wrong with a file that was changed"""
    before, after = cli.source(old)[0], cli.source(new)[0]
    if comments(before) != comments(after):
        yield f"comments: lost {dict(comments(before) - comments(after))}, added {dict(comments(after) - comments(before))}"
    if without(before, proved) != without(after, proved):
        yield "something else than the functions that are proved is different"
    if compiles(old) and not compiles(new):
        yield "it doesn't compile"


def write(folder, out):
    subprocess.run([sys.executable, "-W", "ignore", "-m", "tq", "debt", folder, "--write", "--json", out], cwd=ROOT, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    proved = collections.defaultdict(set)
    for r in json.loads(out.read_text()):
        if r["verdict"] == "proved":
            proved[pathlib.Path(r["file"])].add(r["function"])
    return proved


def main():
    warnings.simplefilter("ignore")
    files = changed = again = bad = 0
    for top in map(pathlib.Path, sys.argv[1:]):
        with tempfile.TemporaryDirectory() as temp:
            copy, out = pathlib.Path(temp, "copy"), pathlib.Path(temp, "out.json")
            shutil.copytree(top, copy, symlinks=True, ignore=lambda folder, names: [n for n in names if pathlib.Path(folder, n).is_file() and not n.endswith(".py")])
            proved = write(copy, out)
            for new in sorted(copy.rglob("*.py")):
                old = top / new.relative_to(copy)
                if new.is_symlink() or not old.is_file():
                    continue
                files += 1
                if old.read_bytes() != new.read_bytes():
                    changed += 1
                    for what in wrong(old, new, proved[new]):
                        bad += 1
                        print(f"WRONG {old}: {what}")
            more = write(copy, out)
            again += sum(map(len, more.values()))
            for path, names in more.items():
                print(f"AGAIN {top / path.relative_to(copy)}: {', '.join(sorted(names))}")
    print(f"{files:,} files, {changed:,} changed, {bad} wrong, {again} functions with more to do in a second run")
    sys.exit(bool(bad or again or not files))


if __name__ == "__main__":
    main()

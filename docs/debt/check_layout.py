"""Attack how `tq debt` writes a small function anew: only the lines that change, and every comment kept.

It makes functions as check_values.py does, and gives them a layout with comments, blank lines, conditions over several lines and
numbers such as 0x1.  The result has to be the code that was meant, with each comment once and in the same order, and one for a tool,
such as # noqa, at the same line of code.

    python docs/debt/check_layout.py [--many 20000] [--seed 1]
"""
import argparse
import ast
import collections
import pathlib
import random
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[2])]
from check_values import Maker   # noqa: E402
from tq.debt import rules   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402

TOOL = re.compile(r"  # noqa: c\d+$")


def messy(text, pick):
    out, n = [], 0
    for line in text.splitlines():
        indent = line[:len(line) - len(line.lstrip())]
        if not indent:
            out.append(line)
            continue
        while pick.random() < .15:
            n += 1
            out.append(pick.choice(["", f"{indent}# c{n}"]))
        line = re.sub(r"\b[0-3]\b", lambda m: pick.choice([m[0], m[0], f"0x{m[0]}", f"0b{int(m[0]):b}"]), line)
        found = re.fullmatch(r"\s+(if|elif|while) (.*):", line)
        if found and pick.random() < .2:
            n += 1
            out += [f"{indent}{found[1]} (", f"{indent}        {found[2]}" + pick.choice(["", f"  # c{n}"]), f"{indent}):"]
        elif pick.random() < .12:
            n += 1
            out.append(f"{line}  # {pick.choice(['', '', 'noqa: '])}c{n}")
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--many", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    pick, count, bad = random.Random(args.seed), collections.Counter(), []
    fallback, by_line = [0], rules.line_by_line

    def counted(*given):
        found = by_line(*given)
        fallback[0] += found is None
        return found
    rules.line_by_line = counted
    for _ in range(args.many):
        text = messy(Maker(pick).function(), pick)
        module = Module(text)
        try:
            read(module, "f")
        except Unsupported:
            continue
        cleaner = rules.Cleaner(module, module.functions["f"], {"FLAG": False})
        if not cleaner.run():
            continue
        count["functions rewritten"] += 1
        new = rules.rewritten(text, module.functions["f"], cleaner.body)
        tools = [line for line in text.splitlines() if TOOL.search(line)]
        if new is None:
            count["left, for a comment for a tool"] += 1
            if not tools:
                bad.append(f"left for nothing\n{text}")
            continue
        got, want = Module(new).functions["f"], ast.parse("def f():\n" + "\n".join(rules.body_text(cleaner.body))).body[0]
        if [ast.dump(s) for s in got.body] != [ast.dump(s) for s in want.body]:
            bad.append(f"other code\n{text}\n{new}")
        if re.findall(r"# .*?(c\d+)$", new, re.M) != re.findall(r"# .*?(c\d+)$", text, re.M):
            bad.append(f"other comments\n{text}\n{new}")
        if any(line not in new.splitlines() for line in tools):
            bad.append(f"a comment for a tool at another line\n{text}\n{new}")
        count["lines before"] += len(text.splitlines())
        count["lines that stay as they are"] += sum((collections.Counter(text.splitlines()) & collections.Counter(new.splitlines())).values())
    for what, n in count.items():
        print(f"{n:,} {what}")
    print(f"{fallback[0]:,} written anew as a whole")
    for text in bad[:5]:
        print("BAD", text)
    print(f"{len(bad)} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

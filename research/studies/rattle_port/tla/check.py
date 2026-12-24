"""Compile the crate to TLA+, model-check it with TLC, and test the compiler.

  python check.py tla2tools.jar [--len 5] [--key 3] [--umax 6] [--log check.log]

1. Crate: TLC runs every function on every input in the bounds and checks NoFault, Ensures and Terminates.
2. rustc: the same source, clauses removed, is built with overflow and bounds checks on and run on the same inputs.
   The inputs TLC finished and their results must be exactly the program's.
3. Planted bugs: small changes to the source or the spec, each with the property TLC has to report; and rewrites that
   change nothing, which have to pass.
4. Invariants (../rattle/proofs/Invariants.antt), checked the way a proof has to use them (see rattle2tla.py): each holds
   on entry, is kept by a pass from every state it allows, and is enough for the contract; each measure falls.  Then each
   part of each invariant is left out in turn, which must break something, or the part is not needed.
Needs Java and rustc.  Exit status 1 if anything is not as expected.
"""
import argparse
import itertools
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rattle2tla  # noqa: E402

CRATE = os.path.join(HERE, "..", "rattle")
CODE, SPECS = "code", "specs"
# (what, function, where, old text, new text, the property that must fail; None: must pass)
CHANGES = [
    ("guard: the first comparison starts at 0", "meets_b", CODE, "let mut i = 1;", "let mut i = 0;", "NoFault"),
    ("guard: ties count as out of order", "meets_b", CODE, "keys[i - 1] > keys[i]", "keys[i - 1] >= keys[i]", "Ensures"),
    ("guard: k is not capped at the length", "meets_b", CODE, "let m = if k < n { k } else { n };", "let m = k;", "NoFault"),
    ("guard: k = 0 is not special", "meets_b", CODE, "if m > 0 {", "if true {", "NoFault"),
    ("guard: the first later item is skipped", "meets_b", CODE, "let mut j = m;", "let mut j = m + 1;", "Ensures"),
    ("guard: j is never advanced", "meets_b", CODE, "            j += 1;\n", "", "Terminates"),
    ("shortcut: no check against the length", "top_k_prefix", CODE, "while i < k && i < keys.len() {", "while i < k {", "NoFault"),
    ("shortcut: one item too many", "top_k_prefix", CODE, "while i < k && i < keys.len() {", "while i <= k && i < keys.len() {", "Ensures"),
    ("shortcut: the index is read before it is checked", "top_k_prefix", CODE, "while i < k && i < keys.len() {",
     "while keys[i] <= keys[i] && i < k && i < keys.len() {", "NoFault"),
    ("shortcut: no precondition", "top_k_prefix", CODE, "    requires { specs.B keys.now k }\n", "", "Ensures"),
    ("spec: B without 'outranks the rest'", "top_k_prefix", SPECS, "Sorted (take k xs) × Separated (take k xs) (drop k xs)",
     "Sorted (take k xs)", "Ensures"),
    ("contract: as many items as asked for, even past the end", "top_k_prefix", SPECS, "length out ≡ min k (length xs)",
     "length out ≡ k", "Ensures"),
    ("contract: what is left out ranks before the result", "top_k_prefix", SPECS, "Separated out rest", "Separated rest out", "Ensures"),
    ("contract: one item more", "top_k_prefix", CODE, "result ≡ take k s", "result ≡ take (k + 1) s", "Ensures"),
    ("contract: the guard looks at the first k only", "meets_b", CODE, "↔ specs.B keys.now k", "↔ specs.Sorted (take k keys.now)", "Ensures"),
    ("top_k: the copy is not sorted", "top_k", CODE, "        copy.sort_unstable();\n", "", "Ensures"),
    ("top_k: the shortcut is always taken", "top_k", CODE, "if meets_b(keys, k) {", "if true {", "NoFault"),
    ("same: the loop's two conditions swapped", "top_k_prefix", CODE, "while i < k && i < keys.len() {",
     "while i < keys.len() && i < k {", None),
    ("same: top_k always sorts", "top_k", CODE, "if meets_b(keys, k) {", "if false {", None),
]


SMALL = (3, 2, 4)      # bounds for the planted bugs
HEADS = (4, 2, 5)      # and for the invariants, where a loop also starts from every state its invariant allows


def without_each_part(text):
    """(what is left out, the file without it) for each part of each loop's invariant."""
    for record in re.finditer(r"^(\w+) = record \{\n(.*?)^\}", text, re.S | re.M):
        for field in re.finditer(r"(loop-\w+) = λ now\.([^;]*);", record.group(2)):
            parts = field.group(2).split("×")
            for i, part in enumerate(parts):
                rest = " ×".join(parts[:i] + parts[i + 1:]) or " 0 ≤ 0"
                start = record.start(2) + field.start(2)
                yield (record.group(1), f"{record.group(1)}, {field.group(1)}, without {' '.join(part.split())}",
                       text[:start] + " " + rest + text[start + len(field.group(2)):])


def tlc(jar, module, name, total, bounds, workers, dump=False, properties=("NoFault", "Ensures")):
    """{"result": None or the property that failed, "states": .., "why": .., "done": {input: result}}"""
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(HERE, "RattlePrelude.tla")) as handle:
            prelude = handle.read()
        config = ("SPECIFICATION Spec\nCONSTANTS\n  MaxLen = {}\n  MaxKey = {}\n  UMax = {}\n  Undef = Undef\n".format(*bounds)
                  + "".join(f"INVARIANT {p}\n" for p in properties) + ("PROPERTY Terminates\n" if total else "") + "CHECK_DEADLOCK FALSE\n")
        for file, text in (("RattlePrelude.tla", prelude), (f"{name}.tla", module), (f"{name}.cfg", config)):
            with open(os.path.join(folder, file), "w", encoding="utf-8") as handle:
                handle.write(text)
        command = ["java", "-XX:+UseParallelGC", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", str(workers),
                   *(["-dump", "states"] if dump else []), f"{name}.tla"]
        run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
        out = {"done": {}, "why": "", "states": 0}
        counts = re.findall(r"([\d,]+) distinct states found", run.stdout)
        out["states"] = int(counts[-1].replace(",", "")) if counts else 0
        failed = re.search(r"Error: Invariant (\w+) is violated", run.stdout)
        if "Model checking completed. No error has been found." in run.stdout:
            out["result"] = None
        elif failed:
            out["result"] = failed.group(1)
        elif "Temporal properties were violated" in run.stdout:
            out["result"] = "Terminates"
        else:
            sys.exit(f"TLC did not finish on {name}:\n{run.stdout[-3000:]}{run.stderr[-500:]}")
        if out["result"]:
            last = run.stdout[run.stdout.rfind("\nState "):]
            value = lambda v: (re.search(rf"/\\ {v} = (.*)", last) or [None, "?"])[1]   # noqa: E731
            out["why"] = f"keys = {value('keys')}, k = {value('k')}: " + (
                value("fault").strip('"') if out["result"] == "NoFault" else "runs for ever" if out["result"] == "Terminates"
                else f"result {value('result')}" if out["result"] == "Ensures" else "at the loop's head")
        if dump:
            with open(os.path.join(folder, "states.dump")) as handle:
                states = handle.read().split("\nState ")
            for state in states:
                values = dict(re.findall(r"/\\ (\w+) = (.*)", state))
                if values.get("pc") == '"done"':
                    key = (numbers(values["keys"]), int(values["k"]))
                    out["done"].setdefault(key, set()).add(
                        values["result"] == "TRUE" if values["result"] in ("TRUE", "FALSE") else numbers(values["result"]))
        return out


def numbers(text):
    return tuple(int(n) for n in re.findall(r"\d+", text))


def rust_results(source, bounds):
    """{function: {(keys, k): result}} from the real compiler, on every input in the bounds."""
    code, _ = rattle2tla.cut_clauses(source)
    code = re.sub(r"#!?\[(targets\([^\n]*\)|total)\]", "", code)
    keys = [seq for n in range(bounds[0] + 1) for seq in itertools.product(range(bounds[1] + 1), repeat=n)]
    main = """
fn main() {
    let all: Vec<Vec<u64>> = vec![%s];
    for keys in &all {
        for k in 0..=%d {
            println!("meets_b|{:?}|{}|{}", keys, k, meets_b(keys, k));
            println!("top_k_prefix|{:?}|{}|{:?}", keys, k, top_k_prefix(keys, k));
            println!("top_k|{:?}|{}|{:?}", keys, k, top_k(keys, k));
        }
    }
}
""" % (", ".join("vec!" + str(list(s)) for s in keys), bounds[2])
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "main.rs"), "w") as handle:
            handle.write(code + main)
        subprocess.run(["rustc", "--edition", "2021", "-C", "overflow-checks=on", "-A", "warnings", "main.rs", "-o", "main"],
                       cwd=folder, check=True)
        lines = subprocess.run([os.path.join(folder, "main")], capture_output=True, text=True, check=True).stdout.splitlines()
    out = {}
    for line in lines:
        name, items, k, result = line.split("|")
        out.setdefault(name, {})[(numbers(items), int(k))] = result == "true" if result in ("true", "false") else numbers(result)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("jar")
    parser.add_argument("--len", type=int, default=5)
    parser.add_argument("--key", type=int, default=3)
    parser.add_argument("--umax", type=int, default=6)
    parser.add_argument("--log")
    args = parser.parse_args()
    bounds, lines, bad = (args.len, args.key, args.umax), [], 0

    def say(ok, text):
        nonlocal bad
        bad += not ok
        lines.append(f"{'ok  ' if ok else 'BAD '} {text}")
        print(lines[-1], flush=True)

    with open(os.path.join(CRATE, "src", "lib.rt"), encoding="utf-8") as handle:
        code = handle.read()
    with open(os.path.join(CRATE, "specs", "Lib.antt"), encoding="utf-8") as handle:
        specs = handle.read()
    lines.append(f"lists of up to {args.len} items 0..{args.key}; k and every integer 0..{args.umax}")
    print(lines[-1])
    compiled, rust = rattle2tla.compile_source(code, specs), rust_results(code, bounds)

    for name, (module, total) in compiled.items():
        run = tlc(args.jar, module, name, total, bounds, 3, dump=True)
        checked = "NoFault, Ensures" + (", Terminates" if total else "")
        say(run["result"] is None, f"{name}: {checked}: " + (f"{run['result']} fails: {run['why']}" if run["result"] else
                                                             f"hold in all {run['states']:,} states, {len(run['done']):,} inputs"))
        # The shortcut has a precondition: TLC runs it only where B holds, which is what the guard decides.
        wanted = {i: {r} for i, r in rust[name].items() if name != "top_k_prefix" or rust["meets_b"][i]}
        say(run["done"] == wanted, f"{name}: rustc's program gives the same result on the same {len(wanted):,} inputs"
            if run["done"] == wanted else f"{name}: differs from rustc's program")

    def planted(change):
        what, name, where, old, new, expected = change
        source = code if where == CODE else specs
        if old not in source:
            return False, f"{what}: the text to change is not there"
        changed = source.replace(old, new, 1)
        module, total = rattle2tla.compile_source(*((changed, specs) if where == CODE else (code, changed)))[name]
        run = tlc(args.jar, module, name, total, SMALL, 1)
        return run["result"] == expected, f"{what}: " + (f"{run['result']} fails: {run['why']}" if run["result"] else "passes")

    with open(os.path.join(CRATE, "proofs", "Invariants.antt"), encoding="utf-8") as handle:
        invariants = handle.read()

    def inductive(name, text, bounds):
        module = rattle2tla.compile_inductive(code, specs, text)[name]
        properties = re.findall(r"^(NoFault|Ensures|Invariant_\w+|Measure_\w+) ==", module, re.M)
        return tlc(args.jar, module, f"{name}_inductive", False, bounds, 1, properties=properties), properties

    def kept(name):
        run, properties = inductive(name, invariants, HEADS)
        return run["result"] is None, f"{name}, by its invariants: {', '.join(properties)}: " + (
            f"{run['result']} fails: {run['why']}" if run["result"] else f"hold in all {run['states']:,} states")

    def needed(variant):
        name, what, text = variant
        run, _ = inductive(name, text, SMALL)
        return run["result"] is not None, f"{what}: " + (f"{run['result']} fails: {run['why']}" if run["result"] else "NOT NEEDED")

    with ThreadPoolExecutor(4) as pool:
        for ok, text in itertools.chain(pool.map(planted, CHANGES), pool.map(kept, compiled),
                                        pool.map(needed, without_each_part(invariants))):
            say(ok, text)
    lines.append(f"{bad} not as expected")
    print(lines[-1])
    if args.log:
        with open(args.log, "w") as handle:
            handle.write("\n".join(lines) + "\n")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())

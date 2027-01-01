"""snowflake-id-toolkit (from PyPI) under TLC: do two servers ever make the same id?

  python docs/debt/check_snowflake.py FOLDER [--fixed]      needs $TQ_TLA_JAR

FOLDER has snowflake-id-toolkit, unpacked (in ids/snowflake-id-toolkit).  Two servers, each with a number of its own and the library's own generator, make ids while time goes on by whole milliseconds.  The layout is a small one: one bit for the server
and one for the sequence, so two ids in a millisecond.  What the generator does is tried for every time, last time and sequence that come up, and is the table that TLC gets.  The rules:
  Unique  no id is made twice
  Own     every id says which server it is from"""
import os
import re
import subprocess
import sys
import tempfile

END = 3


def main():
    sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "ids", "snowflake-id-toolkit"))
    import snowflake_id_toolkit._generator as module
    from snowflake_id_toolkit._config import SnowflakeIDConfig
    clock = [0]

    class Generator(module.SnowflakeIDGenerator):
        _config, _id_cls = SnowflakeIDConfig(timestamp_bits=8, node_id_bits=1, sequence_bits=1), int

        @classmethod
        def get_current_timestamp(cls):
            return clock[0]

        def _wait_for_next_timestamp(self):   # time goes on while it waits
            clock[0] += 1
            if "--fixed" in sys.argv:
                self._sequence = -1
            return clock[0]

    def make(node, now, last, sequence):
        clock[0] = 0
        g = Generator(node)
        clock[0], g._last_generation_timestamp, g._sequence = now, last, sequence
        number = g.generate_next_id()
        return int(number), clock[0], g._last_generation_timestamp, g._sequence

    table, todo = {}, [(node, now, -1, 0) for node in (0, 1) for now in range(END + 1)]
    while todo:
        key = todo.pop()
        if key in table or key[1] > END or key[3] > 3:   # without the fix the sequence grows on and on
            continue
        table[key] = made = make(*key)
        todo += [(key[0], now, made[2], made[3]) for now in range(made[1], END + 1)]
    top = max(v[3] for v in table.values())
    rows = " @@ ".join(f"<<{', '.join(map(str, k))}>> :> <<{', '.join(map(str, v))}>>" for k, v in sorted(table.items()))
    text = f"""---- MODULE Snowflake ----
(* Written by check_snowflake.py: Make[node, now, last, sequence] is the id that the library makes, the time after it, and what the generator keeps. *)
EXTENDS Integers, TLC
Make == {rows}
VARIABLES now, kept, made, twice, foreign
vars == <<now, kept, made, twice, foreign>>
Init == now = 0 /\\ kept = [n \\in 0..1 |-> <<-1, 0>>] /\\ made = {{}} /\\ twice = FALSE /\\ foreign = FALSE
Tick == now < {END} /\\ now' = now + 1 /\\ UNCHANGED <<kept, made, twice, foreign>>
Id(n) == LET key == <<n, now, kept[n][1], kept[n][2]>> IN
  /\\ key \\in DOMAIN Make
  /\\ LET got == Make[key] IN
     /\\ now' = got[2] /\\ kept' = [kept EXCEPT ![n] = <<got[3], got[4]>>] /\\ made' = made \\union {{got[1]}}
     /\\ twice' = (twice \\/ got[1] \\in made) /\\ foreign' = (foreign \\/ (got[1] \\div 2) % 2 # n)
Next == Tick \\/ \\E n \\in 0..1 : Id(n)
Spec == Init /\\ [][Next]_vars
Unique == ~twice
Own == ~foreign
====
"""
    found = {}
    for rule in ("Unique", "Own"):
        with tempfile.TemporaryDirectory() as folder:
            for name, content in (("Snowflake.tla", text), ("Snowflake.cfg", f"SPECIFICATION Spec\nINVARIANT {rule}\n")):
                with open(os.path.join(folder, name), "w") as f:
                    f.write(content)
            run = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", os.environ["TQ_TLA_JAR"], "tlc2.TLC", "-workers", "1", "-deadlock", "-metadir", folder + "/meta", "Snowflake.tla"], cwd=folder, capture_output=True, text=True)
        broken = f"Invariant {rule} is violated" in run.stdout
        if not broken and "No error has been found" not in run.stdout:
            raise RuntimeError(run.stdout[-1500:])
        found[rule] = broken, int(re.findall(r"([\d,]+) distinct states", run.stdout)[-1].replace(",", "")), run.stdout
    bad = [r for r in found if found[r][0]]
    print(f"{'FAILS' if bad else 'holds'}  snowflake-id-toolkit, 2 servers, 2 ids in a millisecond: " + ", ".join(f"{r} {'fails' if found[r][0] else 'holds'}" for r in found) + ("" if bad else f" ({found['Unique'][1]:,} states)") + f"; the highest sequence is {top}, and 1 fits")
    if found["Unique"][0]:
        states, before = re.split(r"State \d+: ", found["Unique"][2])[1:], (0, [(-1, 0), (-1, 0)])
        for state in states:
            now = int(re.search(r"now = (\d+)", state)[1])
            kept = [(int(a), int(b)) for a, b in re.findall(r"<<(-?\d+), (-?\d+)>>", re.search(r"kept = (.*)", state)[1])]
            for n in (0, 1):
                if kept[n] != before[1][n]:
                    number = table[(n, before[0], *before[1][n])][0]
                    print(f"         {now} ms: server {n} makes {number:05b}, which says server {number >> 1 & 1}")
            before = now, kept
    return 0


if __name__ == "__main__":
    sys.exit(main())

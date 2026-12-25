# `tq debt` on published packages

*25 Dec 2026.* Source packages from PyPI, unpacked twice. In one copy we ran

```sh
python -m tq debt --write bs4 docutils markdown networkx ply example pycparser pyparsing dateutil simplejson tabulate
```

on each package's own folder (for ply its examples too), tests included where they are inside. It took 5½ minutes on 4 cores. Then we ran the packages' tests in both
copies, with Python 3.12 (ply: 3.11), and compared the outcome of each test by name (docutils: the failures and the totals).

| Package | Functions changed, all proved | Tests | Outcomes that changed |
|---|---|---|---|
| beautifulsoup4 4.12.3 | 16 | 659 | 0 |
| configobj 5.0.8 | 20 | none in the package | |
| docutils 0.21.2 | 86 | 1,656 | 0 |
| Markdown 3.7 | 36 | 970 | 0 |
| networkx 3.2.1 | 121 | 4,806 | 0 |
| ply 3.11 | 197 | 85 | 0 |
| pycparser 2.22 | 34 | 130 | 0 |
| pyparsing 3.1.4 | 26 | 1,675 | 0 |
| python-dateutil 2.8.2 | 36 | 2,072 | 0 |
| simplejson 3.19.3 | 12 | 137 | 0 |
| tabulate 0.9.0 | 18 | 284 | 0 |

Some tests fail or are skipped in both copies alike, because of newer versions of Python and of the packages they use.

What changed, counted once for each edit: 512 times `else` or `elif` after a branch that has already left, 185 needless `pass`, 69 nested ifs, 14 times `not x in y`, 7 needless `return`, 5 empty ifs, 2 pairs of branches that do the same, 3 ifs that
return True or False and 3 empty `else`. In all 160 files changed, with 2,046 lines out and 1,441 in. One rewrite in simplejson was not covered: it has 22 tests in one piece.
Two files of ply's examples are Python 2 and were not read.

The tests can't show that nothing changed: they may never run a line that did. That is what the proofs are for.

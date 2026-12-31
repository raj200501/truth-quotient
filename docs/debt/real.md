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

## Older packages

*29 Dec 2026.* The same with 12 packages from 2014 to 2021, only their own folders. Among them is `boto`, which its authors have since retired. It took 4½ minutes. Their tests ran
with Python 3.11, with stand-ins for a few names that newer Pythons have moved (`collections.Mapping` and the like), and without a few test files that can't start there.

| Package | Year | Functions changed, all proved | Test outcomes compared | Changed |
|---|---|---|---|---|
| nltk 3.5 | 2020 | 447 | 335 | 0 |
| boto 2.49.0 | 2018 | 317 | 1,175 | 0 |
| web.py 0.62 | 2020 | 68 | 56 | 0 |
| paramiko 2.7.2 | 2020 | 50 | 334 | 0 |
| Pygments 2.7.4 | 2021 | 49 | 3,322 | 0 |
| Werkzeug 0.16.1 | 2020 | 39 | 554 | 0 |
| Mako 1.1.6 | 2021 | 36 | 470 | 0 |
| Jinja2 2.11.3 | 2021 | 23 | 750 | 0 |
| pyserial 3.5 | 2020 | 20 | 46 | 0 |
| pexpect 4.8.0 | 2020 | 17 | 111 | 0 |
| xlrd 1.2.0 | 2018 | 16 | 82 | 0 |
| docopt 0.6.2 | 2014 | 5 | not run | |

In all, 1,087 functions in 409 files, with 4,112 lines out and 3,066 in. By edit: 1,444 times `else` or `elif` after a branch that has already left, 107 nested ifs, 26 needless `pass`,
26 needless `return`, 19 times `not x in y`, 14 pairs of branches that do the same, 10 ifs that return True or False, 7 empty ifs, 5 times statements that never run and
3 empty `else`. None of the 1,087 is of the second kind, the rewrites of loops and flags. One rewrite was not covered: a test is asked again on some ways through the function only.

At first Rattle left one right rewrite unproved, `modified` in web.py, as it got 9 tests in one piece. The tool now goes through such parts statement by statement.

## Python's standard library

*29 Dec 2026.* The library of Python 3.13.18, 540 files without its tests. `tq debt --write` changed 806 functions in 201 files, each proved, in 2¼ minutes: 2,558 lines out, 1,793 in. By far the most edits drop
an `else` or `elif` after a branch that has already left. One rewrite was refused.

Then Python's own tests, on the original and on the changed library: 471 of the 481 test files, 42,206 tests by its count. Each had the same outcome. In both runs the same 17 files have failures, as this
machine is not set up for them all, and 43 files are skipped, such as those for Windows or for modules that this build of Python doesn't have.

The same tests can also mean that nothing looked. So we ran them once more, noting which of the changed functions ran: 655 of the 806. Of the other 151, 28 are in `importlib`, whose core Python has built in and doesn't
read from the file, and 14 in the interactive prompt. For these there is only the proof.

## Django

*29 Dec 2026.* Django 4.2.16, 871 files and 151,569 lines without its tests. `tq debt --write` changed 505 functions in 203 files, each proved, in 1½ minutes: 1,792 lines out, 1,347 in. Nearly all, 456, have an `else` or `elif` after
a branch that has already left; if you like those, `--skip "else after"` leaves them alone.

Django's own 16,338 tests, with SQLite on Python 3.12, had the same outcome before and after. 1,375 are skipped and 5 fail in both. 368 of the 505 functions ran in them. Most of the others are for maps
(`contrib/gis`), or for PostgreSQL, MySQL and Oracle, which we didn't set up.

## Modern code

*29 Dec 2026.* Packages with much `async`, `match` and newer type syntax. Each function that changed is proved:

| Package | Functions changed | Test outcomes compared | Changed |
|---|---|---|---|
| SQLAlchemy 2.0.36 | 969 | 21,923 | 0 |
| mypy 1.13.0 | 456 | not run | |
| textual 0.85.2 | 83 | not run | |
| trio 0.27.0 | 68 | 691 | 0 |
| anyio 4.6.2 | 40 | 1,067 | 0 |
| black 24.10.0 | 36 | 377 | 0 |
| rich 13.9.4 | 31 | not run | |
| httpx 0.27.2 | 15 | not run | |
| starlette 0.41.2 | 13 | 851 | 0 |
| attrs 24.2.0 | 0 | not run | |

Some tests fail or can't start in both, mostly as this machine has newer versions of what they need.

At first mypy didn't end in 9 minutes, as its longest files have 7,000 to 9,000 lines and the time grew with the square of that. The tool read the whole file again for each function in it, and asked Rattle about one function
at a time if it was given one file. Now mypy and SQLAlchemy take 2¼ minutes each. On Django and on Python's library it writes the same as before, to the byte.

## Changes that people made

*29 Dec 2026.* 24 pairs of releases that follow each other, of ten packages (nltk 3.5 to 3.9.1, Jinja2 2.11.3 to 3.1.4, Werkzeug 0.16.1 to 2.3.8, and so on). Which of the changes
between them kept what a function does? 5,154 functions changed. We sorted them with the comparison that `--against` uses, and ran `--against` itself, with its proofs, on the 34 below:

| | Functions |
|---|---|
| Only the docstring or the type hints changed, or nothing that counts | 1,256 |
| Control flow was rearranged, and it does the same: each proved by TLC and Rattle | 34 |
| Not shown to be the same | 3,864 |

Until now `--against` refused any function whose docstring or type hints had changed. It now sets them aside and says so, as code that reads them could tell.

Of the last row we picked out the 113 functions where the statements stayed and only the control flow or the tests changed, and skimmed the changes. Nearly all plainly do something new.
One looked like tidying: `Synset._needs_root` of nltk 3.6. The tool refuses it, and says where the two part. For adjectives and adverbs it gave `None` before, and `True` since,
so `path_similarity` of *good* and *bad* went from `None` to 0.33. The release notes have it ("synset similarities work for all pos"), so it was meant. We noticed no mistake, but this was no full review.

### Whole releases

`--against` also takes two folders. On seven of the releases, with all proofs (a line for a file that only one release has, or for the rest of a file, counts as not covered):

| Release | Proved the same | Different | Not proved | Not covered | Time |
|---|---|---|---|---|---|
| nltk 3.6 → 3.6.7 | 238 | 1 | 604 | 443 | 2 min 49 s |
| Werkzeug 1.0.1 → 2.0.3 | 260 | 0 | 296 | 217 | 1 min 50 s |
| networkx 3.1 → 3.2.1 | 45 | 0 | 115 | 1,077 | 55 s |
| Jinja2 2.11.3 → 3.1.4 | 327 | 0 | 196 | 172 | 54 s |
| pyparsing 3.0.9 → 3.1.4 | 53 | 0 | 104 | 97 | 36 s |
| paramiko 2.12.0 → 3.4.0 | 41 | 0 | 68 | 75 | 23 s |
| requests 2.25.1 → 2.28.2 | 2 | 0 | 32 | 36 | 9 s |

The one that is different is a help page of nltk with new links. Not proved is mostly new wording or new features: the tool shows for each where the two versions part.

Three more, later, with all the spellings below. They are among the biggest files that we have, and took 20 seconds, 45 seconds and 3½ minutes:

| Release | Lines in the report | Proved |
|---|---|---|
| mypy 1.12.0 → 1.13.0 | 74 | 3 |
| SQLAlchemy 2.0.30 → 2.0.36 | 316 | 49 |
| Python's library 3.12 → 3.13 | 1,710 | 288 |

We read about 150 of the shortest refusals for Python's library. Nearly all are changes in what it does, such as a new check or parameter. A few are not, such as `self.f` for `lambda: self.f()`.

### Modern spellings

Many of the refusals were edits like `super(C, self)` to `super()`, `"{}".format(x)` to an f-string, `dict(a=1)` to `{"a": 1}` or `IOError` to `OSError`. `--against` now reads those as the same:

| Release | Lines in the report | Proved before | Proved now |
|---|---|---|---|
| nltk 3.6 → 3.6.7 | 1,286 | 238 | 680 |
| Werkzeug 1.0.1 → 2.0.3 | 773 | 260 | 289 |
| networkx 3.1 → 3.2.1 | 1,237 | 45 | 45 |
| Jinja2 2.11.3 → 3.1.4 | 695 | 327 | 351 |
| pyparsing 3.0.9 → 3.1.4 | 254 | 53 | 81 |
| paramiko 2.12.0 → 3.4.0 | 184 | 41 | 47 |
| requests 2.25.1 → 2.28.2 | 70 | 2 | 19 |

Of the 1,512 now proved, 119 assume nothing, 989 only that nothing reads the docstring or type hints, and 404 have a condition to look at under `assumes`, such as
"format() and str() give the same for x".

These spellings are matched in Python, before the proof, so we checked that part on its own ([`check_modern.py`](check_modern.py)): 15,975 such expressions of the packages here and of
Python's library. 13,574 could be run in both spellings, with stand-ins that note what happens, and gave the same. Of 49,709 planted mistakes, 380 make no difference and the others are all seen.
The first run found an error of ours: `set([7, 8, 47])` and `{7, 8, 47}` are equal, but can give their members in another order. That is now a condition.
At first `"%s" % x` was left alone, as it does something else if x is a tuple. [Now](#changes-that-pyupgrade-and-flynt-made) that is a condition.

Some of these work on whole statements, which that check doesn't go over. So we also rewrote [Python's own library](#pythons-standard-library) with every rule wherever it fits: 955 functions got another spelling, 54 return
directly, and in 37 `any`, `all`, `bool` or a loop that yields changed. All of the 42,206 tests that Python has for it had the same outcome as before. The conditions were not looked at, so that also says that they hold there, as far as the tests see.

### The same releases again

*29 Dec 2026.* With all that was added below for the tools that rewrite code, more of what people changed is proved, and nothing that was is lost:

| Release | Proved then | Proved now |
|---|---|---|
| nltk 3.6 → 3.6.7 | 680 | 724 |
| Werkzeug 1.0.1 → 2.0.3 | 289 | 306 |
| networkx 3.1 → 3.2.1 | 45 | 45 |
| Jinja2 2.11.3 → 3.1.4 | 351 | 376 |
| pyparsing 3.0.9 → 3.1.4 | 81 | 87 |
| paramiko 2.12.0 → 3.4.0 | 47 | 49 |
| requests 2.25.1 → 2.28.2 | 19 | 28 |
| Python's library 3.12 → 3.13 | 288 | 303 |

We read most of the new ones, and one was wrong. It said that `"%02x" % min(255, 50 + n / 10)` and `"{:02x}".format(..)` are the same if that is a plain int, but what is divided with `/` never is. Such a value is refused now.
It is also a mistake in nltk: `ChartMatrixView.update`, in the window for chart parsers, fails with a TypeError in 3.6 and with a ValueError in 3.9.1, once there is an edge to color. We ran both, with a stand-in for the window.

The attack with planted mistakes, on 12 pairs of releases, most of them new to it, found a worse one, which was ours. For a while `--against` took a variable for unread if only a function inside reads it:

    def f(a):
        text = b"one"        # b"two" in the new version: "proved"
        def inner(sock):
            sock.send(text)
        return g(dict(a=a), inner)

It now knows what the functions inside mention, and the attack has this case among its own examples. We ran the comparisons since then again, and no verdict had come from it.

### Pairs written to mislead it

*29 Dec 2026.* We wrote 98 pairs of small functions that look alike, and ran both of each: 86 really differ. The tool called 27 of those proved. Most stated a condition that is broken there, such as "x is a plain int", which is what a condition is for. But 14 were wrong or of no use, and are refused now:

- Conditions that are seen to be false in the code itself: `x > 2`, `not x`, `float(x)` or `x * 0.5` as "a plain int", and a name that was just set to a tuple as "no tuple".
- `a + [a.pop()]` and `[*a, a.pop()]`, where the second one also has what was taken out.
- `tuple(list(a))` and `tuple(a)`, which gives `a` itself if that is a tuple.
- A variable that is read through `sys._getframe()`.
- `assertEquals` in a class that defines its own.

Of the 13 that are left, 12 state the condition that is broken. In the last a module replaces `list` through `globals()["list"] = ..`, and the tool took `list()` for `[]`; since 30 Dec 2026 it refuses that, see "A file that changes its own names". No approval in the examples above was lost by this.

A second set has 114 pairs, of which 106 differ, about the order of evaluation, `try` and `finally`, loops, closures, `match`, generators and whole numbers. Three were proved, each on a condition that is broken there, such as "a is an int". We then put each of the 212 pairs beside harmless changes to newer spellings, in five ways, as the hole above only opened there. Nothing more came through, and of the harmless changes alone, 1,032 of 1,060 are proved.

A third set has 52 pairs in newer syntax: `match`, `except*`, `:=`, type parameters, `async` loops, f-strings, `/` and `*` in parameters. One was proved, `f"{x}"` for `f"{x!s}"`, on the condition that `format()` and `str()` give the same. Of all 264 pairs beside harmless changes, nothing more came through, and of the harmless changes alone, 1,292 of 1,320 are proved. The tool takes a `match` as one block: it neither tidies the inside, nor proves a rewrite of it.

`docs/debt/check_lookalikes.py` does all of this again, in about 9 minutes. It leaves out syntax that the Python running it doesn't know.

It also found two ways to stop a whole run: a number like 9223372036854775807, which TLC can't work with, and a function with so many numbers that there are too many inputs to try. TLC now leaves such a function open, and the others are still judged.

## CPython's own tests as the code

*29 Dec 2026.* The files in `Lib/test` of Python 3.13 have the strangest Python there is: 613,598 lines. `tq debt` went through them in under 4 minutes and proved 370 changes in 168 files. We wrote these into a copy and ran the 110 test modules that they are in, before and after: 23,807 tests each time.

30 tests fail that did not before, and each one is about the source of its own file: 25 in `test_sys_settrace` and one in `test_compile` compare line numbers, and 4 in `test_inspect` compare source text. That is the limit in DEBT.md, "Code that looks at its own source, line numbers or bytecode can tell". No other test changed.

It showed what the tool could not read. A file with `# coding: latin-1`, or with a byte-order mark as editors on Windows write it, was skipped. Both work now, and keep their encoding. And one function with code nested very deeply, such as 1,500 `elif`, stopped the whole run; now only its file is left alone.

## Fourteen more old packages

*29 Dec 2026.* sympy 1.6, mpmath 1.1.0, docutils 0.16, pycparser 2.20, python-dateutil 2.8.0, simplejson 3.17.0, Markdown 3.1, CherryPy 18.6.0, ply 3.11, SQLObject 3.8.0, passlib 1.7.2, dnspython 2.0.0, html5lib 1.1 and tornado 6.0.4: a million lines, of which `tq debt` changed 3,961 functions. We ran the tests of twelve of them (those of CherryPy and html5lib don't start on Python 3.11, and of sympy most folders), with 14,383 outcomes before and after:

- Two tests of ply fail now, `test_yacc_badid` and `test_lex_dup2`. Both compare a message with a line number in it, such as `yacc_badid.py:36`, and a `pass` above that line is gone.
- Three tests of dnspython differ, which ask a server on the internet. They change from run to run with the old code too.
- All others are the same.

Three things came out of it. sympy lost a comment above code that never runs; now no tidying of control flow is accepted that loses one, whichever rule it comes from. A character such as U+2028 in a string, where Python's `splitlines()` stops but Python's parser doesn't, stopped the whole run. And one file of sympy, with 7,321 lines, took 6½ minutes; it takes 2½ now, with the same result.

## Ansible, Twisted, SCons and fourteen others

*29 Dec 2026.* ansible 2.9.10, Twisted 20.3.0, SCons 4.0.1, pylint 2.5.3, astroid 2.4.2, Whoosh 2.7.4, rdflib 5.0.0, Babel 2.8.0, WebOb 1.8.6, pyasn1 0.4.8, peewee 3.13.3, kombu 4.6.11, configobj 5.0.6, waitress 1.4.4, beautifulsoup4 4.9.1, bottle 0.12.18 and tablib 2.0.0: 2.8 million lines in 18 minutes, with 5,922 functions proved. Eleven of them have tests that we could run, with 22,612 outcomes:

- None changed because of what a function does.
- pylint and astroid keep code to be judged as test data. `tq debt` tidied that too, and 42 and 2 tests failed. With their own test data, and the rest rewritten, they give the same as before. Leave out folders like that.
- Some tests of Whoosh and ansible depend on the order in which they run, and one of Twisted and one of astroid come and go. Without running them side by side, those of Whoosh, ansible and Twisted are the same.

It showed that a link in a folder was followed: ansible has 300 such links, and a link that leads out of the folder had `--write` change a file outside of it. Links are left alone now.

## Sixteen more releases, compared

*29 Dec 2026.* `--against` on updates that people made: rdflib 5 → 6, waitress 1.4.4 → 2.1.2, Twisted 20.3 → 21.2, Babel 2.8 → 2.9.1, tablib 2 → 3, tornado 6.0.4 → 6.1, dnspython 2.0 → 2.1, passlib 1.7.2 → 1.7.4, SQLObject 3.8 → 3.10, kombu 4.6.11 → 5.2.4, Markdown 3.1 → 3.4.1, python-dateutil 2.8.0 → 2.8.2, astroid 2.4.2 → 2.8, peewee 3.13.3 → 3.15, SCons 4.0.1 → 4.4 and beautifulsoup4 4.9.1 → 4.11.1. It proves 3,367 changed functions the same, 2,518 of them in Twisted.

- **Their own tests.** For twelve of them we put only the proved functions into the old release, 3,019 in all, and ran its tests: 15,422 outcomes. Three tests differ: one asks a server on the internet, and the other two come and go with the old release alone. All others are the same.
- **Planted mistakes.** Of 308,801, no harmful one passes. 232 take back what was refused, such as a function that returned nothing, returns something in the new release, and returns nothing again with the mistake.

## Run by an older Python

*29 Dec 2026.* On ten of the packages above, `tq debt --write` run by Python 3.11, 3.12 and 3.13 gives the same 4,710 records, 1,063 of them proved, and writes the same files, byte for byte.

## futurize, modernize and yapf

*29 Dec 2026.* The first two move code off Python 2. On nine old packages, `--against` proves 8 of the functions that each of them changed, all `sorted(list(x))` for `sorted(x)`, and refuses 661 and 383. That is right for most: `list(d.items())` for `d.items()` gives another object, and whether that matters depends on what is done with it. So `--against` is of little use for judging these two tools. yapf only changes the layout, and the tool says that no function changed. Of 52,037 planted mistakes, no harmful one passes.

## Django

*30 Dec 2026.* Django 2.2.28, with its tests. `tq debt --write` tidies 553 functions in 240 files, all proved, with 1,832 lines out and 1,333 in, in a minute and a half. Most have an `else` after a branch that leaves. Django's own 12,761 tests, run with SQLite on Python 3.11, end the same before and after, one by one: 15 fail or stop in both.

The 31 old packages above, run again on the same day's code, give the same 9,883 proofs. Of the files written, only two of theirs differ, as an edit that would lose a comment is no longer made. In Ansible, 296 files that are links are now left alone.

## Formatters and linters

*30 Dec 2026.* Many projects refuse code that `black` would lay out differently. We formatted ten of the old packages with it, 3,079 files, and then ran `tq debt --write`. Of 1,634 functions that it tidied, `black` wants another layout in 10 places, each a statement that now fits on fewer lines, so run the formatter after it. At first there were some more, where an empty line stayed behind after a `pass` or `return`; the tool now takes those along.
Ruff's findings, without those on long lines, go from 28,757 to 26,950. A few rules get up to 8 more, such as SIM201: the tool writes `not a == b`, as `a != b` can be something else.

## Tools for type hints and docstrings

*30 Dec 2026.* On eight of the old packages:

| Tool | proved | not proved | not covered |
| --- | --- | --- | --- |
| autotyping, `--aggressive` | 27,525 | 1,921 | 203 |
| docformatter 1.7.8 | 13,605 | 220 | 81 |
| com2ann | 296 | 17 | 23 |
| no_implicit_optional | 138 | 0 | 10 |
| teyit | 67 | 466 | 0 |

- **docformatter changes strings that are no docstrings**, and the tool refuses those functions: it joins the lines of HTML and of templates, and puts a full stop after texts, as in `u"""Failed: '%s'.""" % uri` in rdflib. A function of only `return """<html>`, `<p>two` and `"""`, on three lines, is enough to see it. In tornado it changes what two tests of templates load.
- The hints that were refused are in functions inside others, as Python evaluates those each time the outer one runs.
- teyit writes `assertIsNone(x)` for `assertTrue(x is None)`, and another check gives another message.
- add-trailing-comma changes no function.

This was slow at first, ten minutes for autotyping's 29,649 records. Where only a hint or a docstring changed, the tool no longer compares spellings, and takes half of that. The verdicts are the same.

## Extreme files

*30 Dec 2026.* We made 15 files such as a function of 20,000 lines, 90 `if` in each other, and a list of 60,000 numbers. None made the tool crash. It leaves a file alone, and says so, if something in it is nested too deeply, such as 900 `elif` or a sum of 3,000 terms.
Files with many functions were slow, as the tool read the whole file again for each edit. Now it works on one statement at the top of the file at a time, and compares the whole file once at the end. With 1,000 functions to tidy that takes 6 seconds in place of 137, with 8,000 it takes 74. On eleven old packages and Python's library the records and the files written are the same as before, byte for byte.

## Single commits

*30 Dec 2026.* As a reviewer would use `--against`: 255 commits of click, pytest, httpx, attrs, black, packaging and sphinx whose message starts with "simplify", "refactor", "clean up" or the like. It proves all of 12 commits and a part of 36 more: 355 records, of which 15 are for functions whose code changed. We read those 15, and all are right. Of the 12, 9 only change docstrings or type hints.
So for most of what people call a clean-up it gives no proof. Many do change something, such as black's "Remove unnecessary if-statement" and sphinx's `cls(namespace, overrides)` for `cls(namespace, overrides or {})`, and it says where. Others rely on what the reader knows, such as that a `cast` does nothing. Of 25,968 planted mistakes, no harmful one passes.

## Commits that fix something

*30 Dec 2026.* A fix changes what the code does, so here a proof is suspect. We took 801 commits of click, pytest, httpx, attrs, black, packaging, werkzeug, jinja and requests with a line in their message that starts with "fix", "correct", "handle", "prevent", "avoid" or the like, and compared their files outside the tests. It proves all of 76, and a part of 54 more. We looked at each of the 76: they fix docstrings, type hints and the hints of variables, and none changes what the code does. In all there are 19 proofs for functions whose code changed: 9 use f-strings, and 10 change the hint of a variable. We read those too, and all are right.
"Does the same" goes both ways, so we also compared each commit the other way round, new to old: all 1,656 verdicts are the same.

## The tool against itself

*30 Dec 2026.* On eleven old packages that it had not seen (Fabric, Pygments, boto, celery, feedparser, gunicorn, nose, paramiko, reportlab, web.py, xlrd; 2,269 files) `--write` edited 863 functions, a second run found nothing more to do, and `--against` compared the old files with the new ones. It refused one of the 863, though the edit was right: a line that never runs was put in the modern spelling, which gave conditions that nothing needs. Now it takes the two versions as they are written if they do the same without that. All 863 are proved, and one more has two conditions less.
Of 46,663 planted mistakes none passes. One seemed to: it set a variable that nothing reads to another number. `check_against.py` now counts that as no difference.

## A file that changes its own names

*30 Dec 2026.* With `globals()["list"] = tuple` in a file, the tool took `list()` for `[]`, a limit that we knew. With `N = 3` and `globals()["N"] = 4` it took `N` for 3, on the condition that nothing changes `N`, which the same file breaks. Now it sees what a file sets in itself or among the builtins through `globals()`, `sys.modules[..]`, `builtins`, `setattr()` of these, or `exec()`. If the name is written there, only that name is in doubt; if not, or if `globals()` is handed to something else, every name is.
Of the 264 look-alike pairs, each tried in several forms, none is now proved wrongly without a condition that says so. Of the harmless changes beside them 1,290 of 1,320 are proved, 2 fewer than before. On the 31 old packages all 10,165 records are the same as before.
A limit that is left: if another file replaces a builtin such as `list` in this one, the tool does not see it, and no condition says so.

## Business applications, and tabs

*30 Dec 2026.* ERPNext 12.29, Frappe 12.23 and Odoo 13: 7,686 files of accounting, stock, payroll and the like. The first run tidied 470 functions in Odoo and 1 in the other two, whose blocks are indented with tabs: the tool left every such file alone. Now it works on files where all blocks are indented with tabs. A line moves only if it is indented as the block is, so 16 files that have both are still left alone.
It tidies 1,127 functions in 604 files: 470 in Odoo, 347 in Frappe and 310 in ERPNext. All files compile, a second run finds nothing more to do, and `--against` proves all 1,127 again. Of 66,195 planted mistakes none passes. We did not run the applications' own tests, which need a database.

## What it leaves

*30 Dec 2026.* On Airflow 1.10.15, Superset 0.38.1, Zulip 3.4, Buildbot 2.10.5 and mitmproxy 6.0.2 (4,283 files) we let ruff 0.17 list the same kinds of debt before and after (RET505 to RET508, SIM102, SIM103, SIM114, PIE790, PLR1711, E713, E714). It finds 955 before and 180 after `--write`, which tidied 771 functions.
It was 201 at first: a message in two strings on two lines, `"a "` and `"b"`, was taken for a text whose lines can't move. Only a line that starts inside a string is one now.
Of the 180 that are left, 44 need a line over 100 characters. 46 are an `if` that returns True or False; those that we looked at have a test that need not give a bool, so `return x` would give something else. 21 are a `return None` that is written out. Others have a comment at the `else` or the `if`, are branches of an `elif`, or have a test over several lines.
`--against` proves all 771 again, all files compile, and of 43,902 planted mistakes none passes.

## Real functions, by their values

*30 Dec 2026.* Of 53,729 functions at the top of a file, in the 31 old packages and Python's library, the tool can read 281 (0.5%) well enough for a proof by values. The others take `*args`, set attributes, or call something else: for those there is only the proof by control flow.
We planted 484 changes in 218 of the 281, one at a time, and ran both versions in Python on up to 6,000 inputs of the types that the tool names. 32 don't run by themselves. 303 give something else for some input: none is proved. 91 are proved, and give the same for every input.
78 of the 91 only change a docstring, and there the tool did not say that nothing may read it, as it does in a proof by control flow. Now it does. It also proved a change of a docstring or of type hints on that condition when the same file reads them, as with `f.__doc__` or `get_type_hints(f)`. Now it refuses that.

## What it approves of Ruff's unsafe fixes

*30 Dec 2026.* Before, we read what the tool refuses of these; now we read what it approves, with more rules (SIM, RET, PIE, C4, PERF, FURB, UP, PLR, PLW, PLC, E7, FLY, RSE, B, TRY, LOG, G) on 14 packages. It proves 7,267 functions, does not prove 2,859 and does not cover 2,748. We looked at 75 kinds of change that it approves without a condition: all are right.
Where Ruff turns `"%s" % x` into another form, x must be no tuple. Of 1,745 such places in proved functions 1,672 have a condition for x, and in the other 73 x can't be a tuple, as in `"%s" % ", ".join(a)`.
For such an x the tool still asked that `format()` and `str()` give the same. They do for every text, so that condition is gone: 41 of 2,027 on five packages, with the same verdicts.

## Guesses that the file itself contradicts

*30 Dec 2026.* `def f(a=2.5)` with `not (a < 1)` for `a >= 1` was proved, "a is an int", though its own default is none. So was `f"{a}"` for `"%s" % a`, "a is no tuple", with `f((1, 2))` in the same file. Now the tool compares such conditions with the defaults of a function at the top of a file and with the values written out in calls of it there. Of the 281 real functions that it reads by their values, 12 had a guess that is wrong by this: `ports` in a test of Twisted was taken for an int, and is bytes.
It also leaves `super(C, self)` alone if `C` stands for something else in the file too.
On 936 changed functions of Twisted, pylint, SCons and Babel all records are as before. Of the look-alike pairs 56 are still proved on a condition that is broken, 6 fewer than before: there the value that breaks it comes from elsewhere, so read the `assumes` lines.
Would it help to look at calls of methods, and at calls from other files? We tried it on 12,213 functions that Ruff changed in 29 packages. 577 conditions are on a parameter, and no call with a value written out breaks one: the one that seemed to is of another function with the same name. So we left it at that.

## The attacks, run again

*30 Dec 2026.* The tool has changed much since we recorded the attacks on it, so we ran all of them again: `check.py`, `check_flow.py`, `check_values.py` and `check_wild.py` (both with a new seed), `check_modern.py`, and `check_write.py` on three packages. No wrong change is proved, and no file is written wrongly.
Two of the scripts stopped with an error of their own, and are fixed: `check_modern.py` at a link to nowhere, and `check_wild.py` at a function with nothing in it to change.

## Annotations that are not true

*30 Dec 2026.* `def f(a: bool = 5)` with `if a:` for `if a == True:` was proved, and no condition said that `a` must be a bool: the tool believed the annotation. Python doesn't, and `f()` gives another result. An annotation is now a condition like any other, "a is a bool (as its annotation says)", and it is compared with the defaults and the calls in the file.
This is rare. Of 37,842 functions in 14 newer packages the tool reads 41 by their values, 14 of them with such an annotation, and none of those is contradicted in its file.

## A constant, and then `from m import *`

*30 Dec 2026.* A settings file often sets `NEW = False` and then has `from local_settings import *`, which may set it to True. The tool took `NEW` for a flag that is always False, and removed `if NEW:` with what is in it. Now it doesn't take such a name for a constant. If the import comes first, it still does.
For a constant that both versions read, `assumes` now says that it stays an int or a bool. And `f(D)` with `D = 5` in the file now contradicts "a is a bool", as `f(5)` did.
None of the 163 files with such an import in our old packages has a constant before it.

## More ways to change a flag

*30 Dec 2026.* `check_flags.py` puts a flag that is False in a small repository, and beside it 36 things that may change it or don't. What another file mentions was seen each time: in scripts, notebooks, settings, a Dockerfile. In its own file seven ways went unseen, and the code behind the flag was removed: its name in a string (as in `__all__`, `getattr(m, "NEW")` or a list of flags), `execfile`, `f.__globals__`, the `f_globals` of a frame, and `load_into(__name__)`. In all of these the flag now stays.
Not seen is another file that sets names that it computes, as in `for k in x: setattr(a, k, True)`. The `assumes` line says so.

## Ways to change a function that a copy calls

*30 Dec 2026.* If `b1` is a copy of `a1`, the tool writes `return a1(xs, k)` in it, so `b1` changes with `a1`. We tried 44 files where something may replace `a1`, or not. Seven went unseen: in another file `a.a1, z = x`, `with x as a.a1`, `del a.a1`, `patch.multiple("a", a1=x)` and `a.a1.__code__ = x`; in the same one `a1.__code__ = ..` and `load_into(__name__)`. In these the copy now stays.
For another file it is now enough that it has `a.a1` without a call, so a copy may also stay without need, as with `map(a.a1, y)`.

## The 31 packages, once more

*30 Dec 2026.* We let today's tool rewrite the 31 old packages again, as much has changed in it. Nothing that it did before is missing. New are clean-ups in 122 functions in 110 files, parts that it left alone before: nearly all have a message of several strings in them, as in `raise ValueError("a " "b")`.
For 14 of the 17 packages with new ones we ran the tests of the old code and of the new: 26,500 tests, with the same outcomes. That took some care. Whoosh and ansible need one process at a time, as their tests share files and state; three single tests (in rdflib, sympy and tornado) vary by themselves; and astroid and pylint need their own test samples back, as 26 of their tests read those as text.
Not tested: CherryPy's tests don't start on Python 3.11, peewee's aren't in its package, and we have none for SCons.

## Python 3.14

*30 Dec 2026.* On Python 3.14.6 the tests of `tq debt` pass. In its standard library it reads 3,911 functions, and gives the same verdict as on 3.13 for the 3,863 that 3.13 can read too: the other three files have t-strings or `except A, B:`.
A t-string keeps the text of its parts, so `t"{str(a)}"` is not `t"{a}"`, and not even `t"{a==1}"` is `t"{a == 1}"`. Of 24 such changes none was approved. New ways to read type hints (`__annotate__`, `annotationlib`) went unseen, and are now known, as is `getfullargspec`.
It proved 922 clean-ups. We had them written into 250 files of the library, but for 22 that would make a line too long, and ran Python's own tests on both: 41,785 tests with the same outcomes. `test_site` failed first, as the two runs shared a home folder; by itself it passes. Sixteen test files fail in our container with either library.

## Type checkers and linters

*30 Dec 2026.* A clean-up that keeps what the code does can still upset a type checker. We had 26 current packages (SQLAlchemy, pydantic, aiohttp, trio and others) cleaned up, 2,425 functions, and compared what mypy says before and after. It had 27 new complaints. Most were about `if sys.version_info ..: return .. else: ..`, where mypy skips the branch for another Python, and doesn't once the `else` is gone. The others came from a function defined in both branches, and from `if TYPE_CHECKING:` joined with the `if` in it.
These now stay, and so does a `return` with only a docstring above it, which says that nothing is done on purpose. With that, 2,390 functions are cleaned up and mypy has no new complaint; 10 old ones are gone. Of Ruff's 53,231 (rules E, F, W, B, SIM, RET, PL, UP and C4) 50,471 are left.

## Formatters, and comments for tools

*30 Dec 2026.* Of 27 current packages, 589 of the files that the tool changes are as black wants them at 88 columns. After the clean-up 50 were not. In about half of the places it had joined two tests in a line of up to 100, its own limit. It now takes the line length of the project's black, ruff or flake8, which leaves 27 files: there a line that has moved to the left fits on one line now, and once black wants an empty line. That is for the formatter to do, after `--write`.
In all changed files there are 4,472 comments such as `# type: ignore`, `# noqa` and `# pragma: no cover`. Each is still at its own line of code; in 15 of these an `elif` is now an `if`.

## Half the time

*30 Dec 2026.* For SQLAlchemy (258 files) the tool needed 100 seconds and for the core of pandas (175) 137, on 4 processors. TLC and Rattle took a small part of it, as they judge many functions at once; the rest was reading and editing Python, on one processor. Files are now done in several processes, and it takes 52 and 61. What it prints, its JSON and every file it writes are the same to the byte. Files with a flag or a copy of a function, where the result depends on other files, are still done one after the other.
`--against` for two folders does the same: SQLAlchemy and what Ruff makes of it (4,542 functions that differ) take 63 seconds and not 159, the core of pandas 56 and not 102.
We killed the run, stopped it with Ctrl-C and killed single workers: nothing goes on running, and no file is missing from the result.

## Ruff's unsafe fixes, put to the test

*30 Dec 2026.* Does it matter which of Ruff's fixes the tool approves? We took SQLAlchemy with its own tests, on SQLite, and four versions of it:

| Version | Tests |
|---|---|
| As it is | 28,068 pass |
| All that Ruff does with `--unsafe-fixes --preview` | none runs: importing it fails, as a class that is a `dict` became a `UserDict` |
| The changed functions that are approved, 3,197 | 28,062 pass, and 6 fail |
| All 4,559 changed functions, without what Ruff changes outside of them | 607 fail, and 382 have errors, when pytest gives up |

Most of the 607 come from `x in (a, b)` that became `x in {a, b}`, which a list doesn't survive. Of 115 functions with such a change 114 were refused, and in the other one it is in a function inside it, which was refused.
The 6 are tests that compare type hints as text, `Optional[X]` with `X | None`. For each the tool had said "nothing reads its type hints, which changed" under `assumes`, but not that some of the project does. Now it names the files.

On the way we found that the tool asked Git where the project starts, and that Git doesn't say if the folder belongs to another user, as is common in a container. Then, and without Git, it looked for a flag only in the folder of the file itself. So `a.x.NEW = True` in `b/y.py` went unseen, and the code behind `NEW` in `a/x.py` was removed. It now finds the project by itself.

## Where the tool didn't look

*30 Dec 2026.* Before it folds a flag the tool looks for its name in the rest of the project. We put a file that sets the flag where such a search may miss it. In seven places it did, and removed code that is in use: in a file of more than 5 MB, behind a link to a file or to a folder, in UTF-16 (as PowerShell writes it), in the repository around a submodule, in a doctest in a `.rst` file, and in a folder that is only called `venv`. With a named pipe in the project the tool never ended. All of these are fixed, and `check_flags.py` has 12 cases for them.

## Four projects it had never seen

*30 Dec 2026.* The current source of each, cleaned with `--write`, with the project's own tests before and after.

| Project | Functions proved | Files changed | Tests |
|---|---|---|---|
| Dulwich | 140 | 51 | 4,501, the same outcome of each |
| Luigi | 145 | 51 | 1,524, the same outcome of all but one |
| Pyramid | 24 | 12 | 2,755, the same outcome of each |
| Scrapy | 0 | 0 | nothing to do |

The one is `test_tasks_parallel`, which has to end within 4 seconds: by itself it failed 3 of 6 times before and 3 of 6 after. Luigi's `test/contrib` came in the next round: 233 more tests, the same outcome of each. In Dulwich 42 tests fail and in Luigi 59 fail or can't start here, before as well as after.

We also ran the tool three times at once on the same 784 files of Ansible, and the files are what one run makes of them. With the output going to a full disk, a closed pipe or an encoding that can't show it, no file is ever half written. With the output closed it used to crash before it did anything, and now works.

## Salt, Trac and jsonschema, and a run that never ended

*30 Dec 2026.* As above, with the projects' own tests before and after.

| Project | Functions proved | Files changed | Tests, all with the same outcome |
|---|---|---|---|
| Salt | 1,215 | 449 | 9,591 (its unit tests of modules, states and utils) |
| Trac | 216 | 67 | 2,611 |
| jsonschema | 9 | 6 | 8,467 |

A run that was stopped at a bad moment, 2 of 82 times with Ctrl-C, went on for ever. If a process is killed while it sends a result, Python's `concurrent.futures` waits for the rest of it, and that could also happen when memory runs out. So what we said above of killed workers was not true every time. The tool now shares out the work by itself. We stopped it at 144 moments, and all of them ended, with no process and no file left; and we killed 30 workers at random in 5 runs, and each run printed the same to the byte. A run that is told to end (`SIGTERM`, as from `timeout`) now clears away its temporary files too.

## Commits that were taken back

*30 Dec 2026.* If a project reverts a commit something was wrong with it, so a proof that it changed nothing is suspect. We took 433 such commits that change up to 53 Python files each, from aiohttp, Celery, Django, Luigi, Matplotlib, mypy, pandas, pip, SymPy and Scrapy.

- In 20 all that it could read is proved. All of that is docstrings. In 2 of the 20 it couldn't read one of the files.
- In 24 it found nothing to judge. In 10 of them the code is the same but for spaces and comments, and 14 are in a file that it couldn't read, as those in Python 2.
- 389 are not approved as a whole. In 23 of these some of the functions are proved. The biggest is Django's change of `try`/`except`/`pass` to `contextlib.suppress()`. Django took it back "because try/except performs better", and not because it did something else.

The 14 misled us: the report left out what it couldn't read, and the last line said "no function changed". Now both name such files.

## Set up by the page

*30 Dec 2026.* We followed [`DEBT.md`](../DEBT.md) from nothing: a clone, installed on Python 3.11 and 3.12, without a workspace or anything of Bazel's. The first function was proved after 22½ minutes and with 8.6 GB on disk, given a built Rattle.

Three things were in the way. A wrong path for Rattle, given once, spoiled the workspace, so that the right one was refused afterwards. The 22 minutes went by without a word. And what the tool said of missing parts didn't tell how to give them. All are fixed, and the page now has the disk space.

## Nine large applications, and a flag that Django reads

*30 Dec 2026.* mitmproxy, Wagtail, NetBox, Zulip, Frappe, Saleor, Superset, Sentry and Home Assistant as they are now: 46,677 files. It tidies 2,207 functions in 1,327 files, all of them control flow. We did not run their tests.

It took no flag away and merged no copy. We looked at what it held back in Wagtail, NetBox and Zulip (in mitmproxy and Frappe there was nothing, and we did not look at the four largest), and that was right: NetBox's `DEBUG = False` and Wagtail's `USE_TZ` look like switches that nobody uses, but are settings. This led to a mistake of ours. If a settings file used such a flag in a function of its own and nothing else in the project mentioned it, the tool removed the branch, as it should, and then the line of the flag. But Django reads `CSRF_COOKIE_HTTPONLY = True` by its name, and without the line cookies are less safe. No proof covered that. The line now stays, and the tool names the flag.

The search of the project for a flag was done again and again for the same file. Done once, Zulip takes 44 seconds and not 147, and Sentry 158 and not 332, with the same report. Home Assistant is written for Python 3.14, and an older one can't read its files with `except A, B:`; the tool now says to run it with a newer one. In Sentry it refused one good change of its own, in a `match`.

## Code that is compiled from Python

*31 Dec 2026.* Numba and TorchScript compile Python functions, and refuse much of what Python allows. So a change that is the same to Python could still stop a function from compiling.

- **TorchVision 0.20.1, with PyTorch 2.5.1:** the tool tidies 98 functions. Of 889 functions and models 524 compile with `torch.jit.script`, among them all 121 models, and the same 524 do afterwards. 32 of the changed functions compile by themselves; others are methods, which compile as a part of a model, or don't compile before either.
- **Numba 0.68.1:** STUMPY (29 functions), QuantEcon.py (45) and PyNNDescent (84), with their own tests: 553 of STUMPY's (8 of its test files), all 879 of QuantEcon's and the first 793 of PyNNDescent's have the same outcome. PyNNDescent's take too long here to run them all.
- **By hand:** 13 functions for TorchScript and 10 for Numba with what these treat specially, such as `if x is None`, `isinstance` and `torch.jit.is_scripting()`, where one branch isn't compiled. All were tidied. What compiled before still does, and Numba's give the same results.

## pyrefact, which breaks things

*31 Dec 2026.* pyrefact 100 rewrites much more than Ruff does. We ran it with `--safe` on click, more-itertools, humanize, tqdm, dateutil, boltons, toolz and tablib as they are now, and `--against` judged the 821 changes: 232 proved, 129 not proved, 460 not covered.

| Version | Tests of the eight |
|---|---|
| As they are | 10,911 |
| With the functions that are proved, 228 | the same outcome of each but tqdm's `test_version`, which goes by how tqdm is installed |
| All that pyrefact wrote | only humanize passes. click, dateutil, tqdm, toolz and more-itertools can't be imported or tested, boltons and tablib have 34 and 50 failures and errors |

Most of what breaks them is outside of functions, such as names that other files import. But among the 129 there are real mistakes too:

- `toolz.second` lost the first of two `next(seq)`, and gives the first item.
- `(w.capitalize() or "_" for w in ..)` in boltons became `(True for w in ..)`, and `self.length or 1` in click became `True`.
- `"\x1b[A"` in tqdm became `"\\x1b[A"`, which a terminal shows as text.
- `reversed(list(zip(..)))` in boltons became `reversed(zip(..))`, which raises an error.

Others are harmless, such as `raise ValueError(TEXT)` with a new constant. "Not proved" doesn't say which. pyrefact also moved imports out of 60 functions, and none of these was approved.

## All attacks on the final code

*31 Dec 2026.* The tool changed a good deal in two days, so we ran the check scripts again: `check.py`, `check_flags.py` (93 cases), `check_against.py --self-test`, `check_values.py`, `check_wild.py`, `check_lookalikes.py`, `check_flow.py`, and `check_write.py` on Babel, rdflib and pylint. None found a change that was approved and is wrong. Three things came up:

- When a small function is written anew, its comments end up above its statements. For `# noqa` or `# pragma: no cover` that is the wrong place, and `# pylint: disable` holds for the rest of the function there. Our count of 4,472 such comments, above, was of control flow, where each stays at its line. See the next section.
- `check_values.py` called one verdict wrong that was right. The tool had named the input `[-2]`, which the script had not tried. Now it runs the input that the tool names.
- One of pylint's test functions needed two runs, one for an unused variable and one for an `else`. Now one run does both: each step has its own proof, and the report gives what both assume.

## What a rewrite does to the rest of a function

*31 Dec 2026.* The rewrites of small functions were proved, but not nice to read. To take away one unused variable, the tool had Python print the whole function anew: `0xFF` became `255`, `0o755` became `493`, a condition over five lines became one, and a comment above the second `if` ended up above the first. Now it changes only the lines that have to, and those keep the author's numbers and quotes:

```diff
-    unused = 0
-    if on == True:
+    if on:
         return x == 0xFF or x == 1_000_000 or x == 0b1010 or x == 0o755
```

`docs/debt/check_layout.py` makes functions with comments, blank lines, conditions over several lines and numbers such as `0x1` all over. In 52,785 rewrites the code was the one meant each time, no comment was lost or out of order, and each `# noqa` was at its own line; 10,822 of them were left alone for a `# noqa` on a line that had to change. 2,460 have two statements on one line and were still printed as a whole.

## All steps at once

*31 Dec 2026.* `docs/debt/check_whole.py` cleans made-up functions with messy layouts from start to end, and takes every rewrite by values as right, so that a wrong one isn't stopped by a proof but shows. Python then runs each function before and after on 40 random inputs. Of 40,000 functions 32,152 were changed, 1,486 of them in two steps. None gave another answer, and no comment was lost, out of order or, if for a tool, at other code. 46 had a little more to do in a second run, as one step made room for another.

With mistakes put into the results (`--self-test`, 1,500 functions), all 1,410 with a comment lost or at the wrong line were noticed, and 1,936 of the 2,201 with another comparison, number or answer. We didn't look into the other 265: such a change can leave every answer as it was, or need an input that wasn't tried.

## A guess that a proof leaned on

*31 Dec 2026.* We read the changes to small functions in 31 old packages, and three of twelve were wrong. In three modules of Ansible 2.9 for OpenStack the tool wrote:

```diff
-    if state == 'absent' and role:
-        return True
-    return False
+    return state == 'absent' and role
```

`role` has no annotation. As the code tests it, the tool guessed a bool, proved the change for that and said so in `assumes`. But it is an object, or `None`, and the module gives the answer to Ansible as `changed`. `--write` would have written this. For the same reason `if role == False` became `if not role`, which differs for `None`.

Anything can be tested, so a guess of this kind is no longer enough. A change where the new version uses the value of such a parameter where the old one didn't, or drops a comparison with `True` or `False`, needs the annotation `role: bool`. `--against` has the same check. Over all 31 packages these three changes are gone and the other 5,956 are as before. The nine left among small functions are right by our reading. Our scripts missed this as the functions that they make are annotated.

## The other guesses

*31 Dec 2026.* `docs/debt/check_types.py` makes small functions without annotations, cleans them without the proofs, and calls them with `None`, NaN, texts, objects, tuples, sets and dicts. It found two more changes that lean on a guess:

- `not x < 0` became `x >= 0`, which differs for NaN and for sets. Now `<` is turned round only for what is an int for sure, by an annotation or by how it is made. Otherwise the change says `not x < 0`.
- `for i in range(len(xs))` with `xs[i]` became `for x in xs`, which differs for a dict, and for a pandas Series with an index of its own. We kept this one, as nearly all such loops go over lists. `assumes` now says in so many words that `xs` is no dict or Series.

In 11,367 changed functions and 328,316 calls nothing else differed. One limit: the script calls with one odd value at a time.

`--against` gives the same warnings about somebody else's rewrite: pylint, for one, suggests `a >= b` for `not a < b`. It says so if the new version has a `<` or a `<=` where the old one had only the other.

## Python 3.14

*31 Dec 2026.* Under Python 3.14.6 we ran the tool on CPython's own tests at tag v3.14.0, which use the newest syntax, such as `t".."` and `except A, B:`. In 1,112 files it changed 163, with nothing wrong by `check_write.py` and nothing more to do in a second run. In 98 of the changed test files, without those for networks, processes and signals, 19,077 tests ran before and after. All but 30 had the same outcome. Those 30, in `test_sys_settrace`, `test_inspect` and `test_compile`, compare line numbers or the source itself, which any edit changes. 66 failed before too, as the release and the tests aren't of the same version.

One thing came up. `t"{not a in b}"` keeps the text of its expression, so `a not in b` isn't the same there. The proof refused that, but with it went the rest of the tidying in the function. Now the tool leaves the inside of such a string alone, as it did for `f".."`.

## The same on every Python

*31 Dec 2026.* `tests/test_debt.py` passes on Python 3.11, 3.12, 3.13 and 3.14. On old releases of Babel, pylint, rdflib and Twisted the tool gave the same 901 proved functions, and the same new code to the letter, on 3.11, 3.13 and 3.14. Of a file with `print "x"` it said that it may be for a *newer* Python; now it says that it looks like Python 2, which has to be brought to Python 3 first.

## Twelve more projects

*31 Dec 2026.* Nova, Neutron, Galaxy, cloud-init, Electrum, Spack, youtube-dl, Biopython, Buildbot, ERPNext, Frappe and NetworkX, as they are today: 17,267 Python files. The tool proved changes to 3,937 functions in 1,790 files, in about half a minute to 2¼ minutes for each project. `check_write.py` found nothing wrong in them, and nothing more to do in a second run. In cloud-init 173 of the functions are outside its tests, and all 6,066 tests had the same outcome before and after.

All 3,937 are changes of control flow, which rest on no guess about types. The rewrite of small functions by their values, where our latest mistakes were, found nothing to do in any of the twelve; in 31 old packages it was 9 of 5,956.

## Ten business rules

*31 Dec 2026.* We wrote ten functions as they are found in old billing code, with annotations: shipping cost, refunds, retries, late fees and so on. That is a small test, and our own idea of such code. The tool cleaned seven of them and proved each change. Of the others, two had nothing for it to do, and one uses `*` and `//`, which it doesn't cover.

Then we wrote the ten anew by hand, with four mistakes, and ran `--against`. It approved none of the four, but gave an input for only one. That showed two gaps:

- TLC tried at most 12 numbers, so of `code == 429`, `503`, `>= 500` and `!= 501` it left out 501, where the new version was wrong. Without a list among the parameters it now tries up to 200. Where it has to leave some out, the numbers in the code itself come first.
- `a if c else b` was not read. Now it is, as an `if`, where it is all that a `return` or an assignment gives.

After that it names the input for three of the four (day 30, code 501, day 7) and refuses the fourth, which is in the function with `*`. Of the six right ones it proved three at first. For two more the proof lacked something small: a variable that gets its first value inside an `if`, and `if flag: return True`, `return False`. Now it proves five; the sixth has `max(0, sum(items) - credit)`, which it doesn't cover. On 100 random pairs with `a if c else b` it proves 23 and not 17, none of them a pair that Python tells apart.

Not proved yet are the opposite, a flag that ends in `return False`, against `not any(..)`, and `n = 10 if big else 0` before a loop that counts on from `n`.

## Ten more, not seen before

*31 Dec 2026.* The first ten functions had shown us what to mend, so they say little about others. So we wrote ten more, about stock, grades, leave, access rights and PINs, each with a right and a wrong new version, before running the tool on any. It cleaned six of the ten. Of the wrong versions it approved none and gave an input for six; of the right ones it proved six.

Three of the four that it missed use things that ordinary code is full of: a text with a name (`ADMIN = "admin"`), `len(digits) == 4 and all(..)`, and `next((s for s in slots if s >= size), -1)`. It reads those now, and so proves nine of the ten right versions and gives an input for nine of the ten wrong ones. That second number is again one of a test that we know. The tenth has `enumerate`, which it doesn't cover.

`check_values.py --conditional` makes random functions with the new forms: of 200 pairs it proved 69, all the same to Python. Of the 82 that Python tells apart it proved none.

## Ten that it mostly can't prove

*31 Dec 2026.* The twenty functions above keep to lists and numbers, which suits the tool. Ten more use what ordinary code uses: a dict of rates, `sum`, `max`, `min`,
`startswith`, texts put together, `//` and `%`, an object that sends mail. It cleaned six of the ten, by their control flow. But of ten right new versions it proved two, and
of ten wrong ones it could say what was wrong with one: the other nine were "not proved" or "not covered", just like most of the right ones, which helps nobody who has to choose.

So for a rewrite that it can't prove, `--against` now runs both versions on small inputs. It gives an input for nine of the ten wrong ones, as `is_invoice('INV'): before False, after True`.
The tenth sends mail, and such code is never run. Of the right ones it still proves two, and says of the other eight that no difference was found, which is not a proof.

At first it tried lists of up to 5 items, and of 213 random pairs that differ it gave an input for 104: the others differ on longer lists only. It now goes up to 12 items, and
to the lengths around each number in the code up to 200, and gives an input for 212. (Those are functions of a list, a number and a bool, not real code.)
`check_values.py` tries its random pairs this way too, and fails if one that is proved turns out to differ.

## Trying functions of real code

*31 Dec 2026.* [`check_tried.py`](check_tried.py) runs the functions of real code on small inputs: those of 13,664 files, 17 old packages and what is installed beside them for the tests, numpy and pip
among it. When only functions with plain type hints were tried, that was 69 of them. Old code has no hints, so now it guesses types there, and takes
2,198 of the 26,730 that have parameters. Most others use something that isn't run, such as objects, modules or files.

- None of them ever differed from itself.
- Of 5,617 copies with a mistake in them it gives an input for 4,246. For 958 it finds no difference, and some have none, such as one with another type hint. The other 413 can't be tried, or not to any end.
- `tq debt` cleans 205 of them. Of those, 187 could be compared with the old ones, on 82,932 inputs, and none differed. That check owes nothing to the provers.

## Trying changes that people made

*31 Dec 2026.* We ran `--against` on two releases, years apart, of 17 published packages, such as click, Jinja2, networkx, packaging, requests and urllib3. Where no proof covered a
function that had changed, it could try few: most have methods, decorators, `*args`, objects or modules in them. 1,835 functions at the top of a file had changed. In 136 both versions had the
same parameters and were made of what it runs, 70 of those tables of numbers in idna.

- It said "different" 72 times: for idna's tables, which moved from Unicode 11 to 15, and for `make_default_short_help` in click and `_normalize_string` in packaging. It gave a hint for
  `remove_quotes` in sqlparse. In the packages themselves the last three give what it says.
- For twelve it found no difference. We read those. Eleven are the same as far as we can see. The twelfth, `get_encoding_from_headers` in requests, now gives `utf-8` for `application/json`. It
  had tried headers with that key, and that text elsewhere, but not together. Now it tries each text in the code under each key in the code, and finds it.
- At first it gave up when the type hints of the two versions differed, though hints are just what a newer version adds. Now it goes by the version that has them.

## Trying methods

*31 Dec 2026.* In those releases twice as many methods and nested functions had changed as functions at the top of a file, and none was tried. Now a method is, if it only reads and sets plain values on `self`: it is run as a
function of a dict, so there is no object. What the attributes hold is a guess, so this gives hints and no verdicts, seven of them for these packages:

- Real: `Parameter.get_error_hint` in click quotes with `'` and no longer `"`, on all inputs (and in the package itself). `Url.netloc` in urllib3 gives nothing if there is no host. `TemplateNotFound.__str__` in Jinja2
  makes a text of a message that isn't one.
- Of no use: `temporary_identifier` in Jinja2 differs only if a counter is 0.5. `ProgressBar.eta` and `format_pos` in click and `UnionAtlas.__len__` in networkx differ for attributes that don't go together,
  or are of a type that they never have.

So it says on how many inputs they differ: all 2,762 for the quotes, 1 of 7 for the counter. That helps only so far. The change in requests above shows on 1 of 128.

`check_tried.py` compares each method with itself too. That found six false alarms: methods that keep or print something like `<map object at 0x7f9b72e92c20>`, which is another each time. Such results are now passed over, and it has none.

In the 13,664 files above it takes 9,462 of 102,291 methods with parameters. Of 10,390 copies of those with a mistake it gives an input for 7,226, and of 5,658 copies of functions for 4,283. Our first count
for methods, 35%, was wrong: most of what we had planted there put another name for `self`, which can't be tried and which nobody writes. But it also led to two things that were missing, bytes such as
`b"\r\n"` and lists in lists for `tokens[i][2][0]`, which are tried now.

Of the 708 functions and methods that `tq debt` cleans in those files, 687 could be compared with the old ones, on 202,357 inputs, and none differed.

## Attacking what runs code

*31 Dec 2026.* `--against` runs parts of the files it judges, and a rewrite may come from a stranger. So we tried to break out of it, with some sixty functions that try to reach a file, a process, or Python's insides.
None did. Two came further than they should: one could read the list of builtins that it is given, and `"a".encode("idna")` made Python load a file of its own library.
Neither can now, and behind that filter there is a second wall that doesn't depend on it: Python's audit hook, which ends the process at the first file, import, process or socket. The tests open a way
to all of Python on purpose, and see that this wall alone stops six ways to do harm, and that without it five of them leave their mark.

We also had every function and method that it takes in the 17 old packages and what is installed beside them, 9,147, run into that wall if it could. Only Python itself did, for its text encodings and when a run ended in an error.
We aren't security experts: for code from someone you don't trust at all, run the tool in a container.

## Proofs that rest on a guess

*31 Dec 2026.* Without type hints a proof says `assumes: count is an int (it has no annotation)`, which is easy to read past. Of ten everyday simplifications without hints it proved six, and two of those
are wrong for other types: `count != 0` as `count > 0 or count < 0` raises an error for a text or `None`, and `if rate == 0: return 0` before `return rate` gives `False` for `False` once it is dropped.
The verdict is still `proved`, as it holds under what is assumed, but now such a call comes first in that list. With a type hint there is nothing to guess, and no such line.

That is about rewrites by others. Of what `tq debt` itself rewrites by values we tried 11 functions in the 17 old packages and 250 random ones, without hints, and found no call that breaks one. (Dicts with the
numbers 0, 1, .. as keys weren't among them. Those can break a loop over indexes, and `assumes` says so.)

## This repository

*29 Dec 2026.* Its 243 Python files have 91,132 lines. Apart from `legacy_orders.py`, which is messy on purpose for the demo, `tq debt` finds one thing to tidy that it can prove: `not (.. in ..)` in `tq/claimcheck/slicer.py`. That is applied, and all tests give the same as before. Five more functions are left alone, as a line would get longer than 100.

## What writing does to the files

*29 Dec 2026.* A proof is about what a function does, not about the file that it is in. So `docs/debt/check_write.py` looks at the files: it runs `tq debt --write` on a copy, twice. In 10,373 files (3.7 million lines, some packages in there more than once) it changed 1,180, with 3,753 functions. Nothing was different outside these functions, every file still compiled if it did before, and a second run found nothing more to do.

But 5 files had lost a comment. `pass  # pragma: no cover` was taken away as a line that does nothing, and the comment with it, though a coverage tool reads that one. The same could happen to a `return` or `continue` at the end. Such a line stays now. Run again: 1,178 files changed, no comment lost.

## Changes that pyupgrade and flynt made

*29 Dec 2026.* Two more tools that rewrite code, on the same packages: pyupgrade 3.22.0 (`--py39-plus`), and flynt 1.0.6 (`-tc -tj`), which makes f-strings of `%` and of texts that are added up.

| | Functions | Proved | Not proved | Not covered |
|---|---|---|---|---|
| pyupgrade | 2,833 | 2,298 | 461 | 74 |
| flynt | 3,117 | 2,323 | 792 | 2 |

With what was added [for 2to3](#changes-that-2to3-made), 2,486 of pyupgrade's functions are proved.

Both make mistakes, which the tool refused or, in the last case, reported as not covered:

- pyupgrade writes `a, b = [x for x in y]` as `a, b = (*y)`, which isn't Python. A test file of nltk can't be read after it.
- flynt on Python 3.13 writes `"raise TemplateRuntimeError(%r)" % "extended multiple times"` without the quotes, in code of Jinja2 that writes code. A template that extends twice is then a `SyntaxError` without that message.
- flynt writes `"x" + query` as `f"x{query}"`. In web.py `query` is no text but an `SQLQuery`, which stays one if a text is added. 11 tests fail after it. It is the same with `Markup` in Jinja2, where a test fails.
- flynt writes `r"0[xX]" + _hex + r"+\b"` as `rf"0[xX]{_hex}" + "+\b"`. Without its `r`, `\b` is no end of a word but a backspace, and Pygments no longer reads those numbers. One test fails.

The third was a lesson for us. We had just taught the tool that `"x" + a` and `f"x{a}"` are the same if a is a plain text, and it said "proved", with that condition, for the very functions that break. So this is
now "not proved", and says which values to look at: 769 of flynt's functions.

New conditions are "x is no tuple" for `"%s" % x`, and "x is a plain int" for `"%d" % x`. All of the number formats give the same as an f-string on the numbers that we tried, or are left alone.

To check, we put only the proved changes into the packages, 2,179 of flynt's (as run on Python 3.11, like these tests) and 2,271 of pyupgrade's. The 6,647 outcomes of the tests of eight packages stay the same.

At first the comparison with flynt's version didn't end in 9 minutes: the tool started TLC for each function that it refused. Python shows a difference before that, so TLC is now only asked where Python finds none, and it takes 2 minutes.

## Changes that black, autoflake and autopep8 made

*29 Dec 2026.* Three more, on the same packages. A line for "the rest of a file" counts as a file:

| | Functions | Proved | Not proved | Not covered | Files | Proved |
|---|---|---|---|---|---|---|
| black 26.12.0 | 779 | 779 | 0 | 0 | 446 | 427 |
| autoflake 2.4.0 | 168 | 121 | 4 | 43 | 289 | 0 |
| autopep8 2.4.0 (`-a -a`, only the rules that change code) | 267 | 178 | 80 | 9 | 22 | 0 |

black only changes the layout, and the indent of docstrings. The 19 files that are left read a docstring themselves, as those with `docopt(__doc__)` do.

autoflake ran with `--remove-all-unused-imports --remove-unused-variables`, and breaks much:

- An import that a file doesn't use can be there for others. Without them `import paramiko` fails, and so do all tests of Jinja2, Werkzeug and boto. The tool never proves that an import can go, and lists those that did.
- boto has `content = ..` and then `return self.template % vars()`. autoflake takes `content = ` away, as nothing seems to read it, and the function fails with `KeyError: 'content'`. The tool refuses this too.

autopep8 makes `assert type(e) == LookupError, "text"` into `assert isinstance(e, LookupError,) "text"`, which isn't Python. In nltk it makes `type(self) == type(other)` into `isinstance(self, type(other))`, so that an object can be
equal to one of a class above it. That is refused.

With only the proved changes of autoflake and autopep8 put in, 299 functions, the 6,647 test outcomes stay the same. So they do with all that black changed.

Two things in the tool are new. `x = f()` and `f()` are the same if nothing reads x, on condition that it makes no difference when the value is thrown away. And for what is outside the functions it now says what changed,
and if that is only a docstring, it is proved on condition that nothing reads it.

## Changes that 2to3 made

*29 Dec 2026.* `2to3` of Python 3.11, with all its rules and `idioms`, on the same packages. It is for code that only runs on Python 2, and these run on Python 3 already, so this is no fair use of it: nearly all tests of
Jinja2, Werkzeug, nltk and web.py fail after it. It is a good test of ours, though. Of 1,388 functions that changed, 611 are proved, 702 not, and 75 are not covered.

With only the proved ones put in (601; for 10 others that is not simple), the 6,647 test outcomes stay the same.

Refused, and rightly: `print("x", a)` as `print(("x", a))`, which prints a tuple; `"\ufeff"` as `"\\ufeff"`, six characters and not one; and `type(x) is T` as `isinstance(x, T)`.

Refused with care: `for k in d.keys()` as `for k in list(d.keys())`, about a third of what is left. That is the same only if the loop doesn't change `d`.

New since then: the old names of `unittest` (`assertEquals` for `assertEqual`), which are gone in Python 3.12, `while 1`, `set([.. for ..])` as `{.. for ..}`, and `sorted(list(x))` as `sorted(x)`.
Before these, 401 functions were proved.

## Changes that Ruff made

*29 Dec 2026.* Ruff 0.16.9 rewrote the 12 older packages, tests included, with its rules SIM, RET, UP, PIE, C4, RUF and a few of PL and E, for Python 3.11. Then `--against` judged the functions that changed:

| Ruff's fixes | Functions | Proved | of these, with a condition | Not proved | Not covered |
|---|---|---|---|---|---|
| those it calls safe | 2,981 | 2,571 | 783 | 357 | 53 |
| and the unsafe ones | 5,798 | 3,282 | 1,516 | 2,176 | 340 |

(That was at first. With the spellings that came with [flynt](#changes-that-pyupgrade-and-flynt-made), 4,544 of the last row are proved.)

We went through the refusals among the safe fixes, one of each kind. Most are right, such as `assertEquals` to `assertEqual`. One is not:

    '{0} {}'.format(a, b)      # an error: Python doesn't allow the two ways of numbering together
    f'{a} {a}'                 # what Ruff makes of it: runs, with the wrong value

That is in `timer` of nltk's `sentiment/util.py`, which crashes in nltk 3.5 for this reason. After the fix it is still a crash, as it formats the name of the function as a number. nltk 3.9.1 has the same line, so
`timer` crashes there too. `cmp_chunks` in nltk 3.9.1 has the first kind of error on one line, and crashes at the first word outside a chunk. We ran both to see it.

Our own rule for `.format` made the same mistake if there was one argument. It is fixed, and a test now goes through all small formats. No verdict above depended on it.

### The unsafe ones

Ruff calls these unsafe, and rightly so. We skimmed one of each kind of refusal, without `%` formats and a few more rules, and without tests, and ran those that looked wrong. Two are, both from `x == True` to `x`:

- nltk 3.5, `punkt`: x is True, False or `"unknown"`, which is true. "He met Dr. Smith today." becomes two sentences.
- boto 2.49.0, `SDBConverter.encode_bool`: the text `"false"` is now written as `true`.

`tq debt` refused both. The packages' own tests notice neither, nor anything else that Ruff changed: over all eleven packages, with the unsafe fixes too, no outcome differs, apart from one that
fails in the original as well now and then.

### This repository

The same fixes on this repository and three small ones, 411 changed functions: 191 proved, 99 of them with a condition, 151 not proved, 69 not covered.

Some of Ruff's unsafe fixes break our study code, which compares columns of a pandas table. In [Study D](../../research/studies/D_deployed_agents/analyze.py):

    (df.any_test_src_passed == True) & (df.last_test_src_failed != True)
    df.any_test_src_passed & (not df.last_test_src_failed)      # Ruff: a ValueError, whatever is in the table

`df.last_test_src_failed == True` became `df.last_test_src_failed`, which leaves a missing value missing instead of False. `tq debt` refused these. We applied none of the fixes here.

Going through the refusals gave four more spellings. The first two are `x = v; return x` for `return v`, and other hints on a function's own variables. To check the first, we applied it wherever
it fits in the 11 packages, 136 functions: the outcomes of their own tests stayed the same. Those packages have no such hints, so for these there are only our unit tests.

The other two are `[*a, b]` for `a + [b]`, and `with contextlib.suppress(E): ..` for `try: .. except E: pass`. With all four the proved ones went from 60 to 190. Both have conditions. For lists, a must be a plain list, and working out b must not change it:

    a = [1, 2]
    a + [a.pop()]      # [1, 2]
    [*a, a.pop()]      # [1, 2, 2]

`suppress` also takes E out of an ExceptionGroup, which `except E` doesn't. That one is matched as a statement, so `check_modern.py` doesn't go over it; it has unit tests, and the packages' own tests saw no difference after Ruff's edits of this kind.

Three more came later: `return any(..)` or `return all(..)` for a loop that returns True or False, `return bool(c)` for an `if` that does, and `yield from y` for `for x in y: yield x`. The first has a condition if something is called in it, as a
StopIteration can't leave `any(..)` unchanged. The last assumes that the function's callers only go over what it gives.

### What the attack on it found

[`check_against.py`](check_against.py) found no wrong verdict here, but one more bug in nltk: `load_chart` and `save_chart` in `app/chartparser_app.py` have a bare `raise` before the line that shows the error, so nobody ever sees
that message. A change to its text passed, rightly. It is so in nltk 3.5 and still in 3.9.1.

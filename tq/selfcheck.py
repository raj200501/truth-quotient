"""tq self-check: Claim Check examines itself, and an exam it could pass by being broken does not count.

A checker that is wrong can also be wrong about itself, so its own word is never the evidence here.  Four parts:

1. Known answers.  Small old/new pairs (KNOWN) whose answer plain Python shows on a call written here.
2. Its own source.  In functions of tq/claimcheck (OWN) it must raise no alarm on rewrites that keep behavior, and
   must find bugs planted in them.  Every input it reports is run again in plain Python, by the code below, which
   imports nothing from the checker; a reported difference that is not there fails the check.
3. Sabotage.  Copies of the checker, each broken on purpose in one way (SABOTAGE), are asked the known answers: each
   must get one wrong.  This is what says the exam can fail at all.  --random N breaks its verdict code (VERDICT) at N
   random places instead and reports how many the known answers notice: a measurement, which fails nothing.
4. An older version (--trusted REV): that commit's checker takes the same exam, and the version here may not miss
   what it caught.

Passing is evidence, not a proof: the exam covers the functions and breakages listed here, and no checker can prove
itself right.  docs/CLAIM_CHECK.md says what it does not cover.
"""
import argparse
import ast
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

from .planted import dead_branch, find, mutation_sites, rename_locals, replace, replace_function

PACKAGE = os.path.dirname(os.path.abspath(__file__))
BUDGET = {"max_examples": 60, "seconds": 10.0, "call_timeout": 1.0}   # the count, not the clock, ends a search
BUGS = 3              # planted per function of OWN
MIN_CAUGHT = 0.60     # of the bugs planted in OWN (some cannot change behavior; the share is measured in the docs)
MAX_UNDECIDED = 0.10  # of the rewrites of OWN

# (name, expected status, expected tier, old, new, witnesses[, more]).  For "counterexample", plain Python must give
# different outcomes on every witness; for "no_difference", the same; for "unknown" there is nothing it could honestly
# say.  more: "function", when it is not f; "plain": "differs", for a difference the checker leaves out by design (what
# the old version did there was a crash, or callers catch the new exception as they did the old); "judged_new", added
# to the new version where plain Python runs it; "slow", asked of no sabotaged copy (and last with --random).  And what
# the report must tell a reader besides the verdict: "says", words of its reason or caveats; "ran", how many of the
# changed lines it says ran in each version, [ran, changed]; "rows", every definition it lists, with its status.
KNOWN = [
    ("a boundary moved", "counterexample", "A",
     "def f(n: int) -> bool:\n    return n < 10\n",
     "def f(n: int) -> bool:\n    return n <= 10\n", ["f(10)"]),
    ("a boundary at a number only the code names", "counterexample", "A",
     "def f(n: int) -> bool:\n    return n < 8675309\n",
     "def f(n: int) -> bool:\n    return n <= 8675309\n", ["f(8675309)"]),
    ("a word only the code names", "counterexample", "A",
     "def f(s: str) -> int:\n    return 1 if s == 'quarterly' else 0\n",
     "def f(s: str) -> int:\n    return 2 if s == 'quarterly' else 0\n", ["f('quarterly')"]),
    ("a new exception", "counterexample", "A",
     "def f(xs: list[int]) -> int:\n    return xs[0] if xs else 0\n",
     "def f(xs: list[int]) -> int:\n    return xs[0]\n", ["f([])"]),
    ("a rejected input accepted", "counterexample", "A",
     "def f(n: int) -> int:\n    if n < 0:\n        raise ValueError('negative')\n    return n\n",
     "def f(n: int) -> int:\n    return n\n", ["f(-1)"]),
    ("the caller's list changed", "counterexample", "A",
     "def f(xs: list[int]) -> list[int]:\n    ys = sorted(xs)\n    return list(ys)\n",
     "def f(xs: list[int]) -> list[int]:\n    xs.sort()\n    return list(xs)\n", ["xs = [2, 1]; f(xs); xs"], {'says': 'mutation'}),
    ("the printed text changed", "counterexample", "A",
     "def f(n: int) -> None:\n    print('total', n)\n",
     "def f(n: int) -> None:\n    print('total:', n)\n", ["f(1)"]),
    ("a result shared between calls", "counterexample", "A",
     "def f() -> dict:\n    return {'retries': 3}\n",
     "import functools\n\n\n@functools.lru_cache\ndef f() -> dict:\n    return {'retries': 3}\n",
     ["f().clear(); f()"]),
    ("equal results of another type", "counterexample", "B",
     "def f(n: int) -> int:\n    return n\n",
     "def f(n: int) -> int:\n    return float(n)\n", ["f(1)"], {'says': 'only the type differs (int -> float)'}),
    ("a returned function's equal results of another type", "counterexample", "B",
     "def f(n: int):\n    def add(x):\n        return n\n    return add\n",
     "def f(n: int):\n    def add(x):\n        return float(n)\n    return add\n", ["f(1)(1)"],
     {'says': 'only the type differs (int -> float)'}),
    ("another name for a function in a list", "no_difference", None,
     "def f(n: int) -> list:\n    def one(x):\n        return n\n    return [one]\n",
     "def f(n: int) -> list:\n    def other(x):\n        return n\n    return [other]\n", ["f(1)[0](1)"]),
    ("an attribute called dict", "counterexample", "A",
     "class C:\n    def __init__(self, n):\n        self.dict = n\n\n\ndef f(n: int) -> C:\n    return C(n)\n",
     "class C:\n    def __init__(self, n):\n        self.dict = n\n\n\ndef f(n: int) -> C:\n    return C(n + 1)\n", ["f(1).dict"]),
    ("a loop as sum()", "no_difference", None,
     "def f(xs: list[int]) -> int:\n    total = 0\n    for x in xs:\n        total += x\n    return total\n",
     "def f(xs: list[int]) -> int:\n    return sum(xs)\n", ["f([])", "f([1, 2, -5])"]),
    ("an early return", "no_difference", None,
     "def f(s: str) -> str:\n    if s:\n        out = s.strip()\n    else:\n        out = ''\n    return out\n",
     "def f(s: str) -> str:\n    if not s:\n        return ''\n    return s.strip()\n", ["f('')", "f(' a ')"]),
    ("code the sandbox refuses", "unknown", None,
     "import subprocess\n\n\ndef f(n: int) -> int:\n    return subprocess.run(['true']).returncode\n",
     "import subprocess\n\n\ndef f(n: int) -> int:\n    return subprocess.run(['false']).returncode\n", []),
    ("a change no input reaches", "unknown", None,
     "import hashlib\n\n\ndef f(s: str) -> int:\n    if hashlib.sha256(s.encode()).hexdigest().endswith('0' * 12):\n"
     "        return 1\n    return 0\n",
     "import hashlib\n\n\ndef f(s: str) -> int:\n    if hashlib.sha256(s.encode()).hexdigest().endswith('0' * 12):\n"
     "        return 2\n    return 0\n", []),
    ("another exception", "counterexample", "A",
     "def f(n: int) -> int:\n    if n < 0:\n        raise ValueError('negative')\n    return n\n",
     "def f(n: int) -> int:\n    if n < 0:\n        raise KeyError('negative')\n    return n\n", ['f(-1)']),
    ("an exception that lost its base class", "counterexample", "A",
     "class E(ValueError):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        raise E('negative')\n"
     "    return n\n",
     "class E(Exception):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        raise E('negative')\n"
     "    return n\n", ['f(-1)']),
    ("another exit status", "counterexample", "A",
     "import sys\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        sys.exit(1)\n    return n\n",
     "import sys\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        sys.exit(2)\n    return n\n", ['f(-1)']),
    ("the same exit status by another code", "counterexample", "B",
     "import sys\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        sys.exit(1)\n    return n\n",
     "import sys\n\n\ndef f(n: int) -> int:\n    if n < 0:\n        sys.exit('negative')\n    return n\n", ['f(-1)'], {'says': 'both versions raise SystemExit'}),
    ("text printed before an error", "counterexample", "A",
     "def f(n: int) -> int:\n    if n < 0:\n        raise ValueError('negative')\n    return n\n",
     "def f(n: int) -> int:\n    if n < 0:\n        print('negative')\n        raise ValueError('negative')\n"
     "    return n\n", ['f(-1)']),
    ("an error put off until the result is read", "counterexample", "A",
     "def f(xs: list[int]) -> list[int]:\n    if not xs:\n        raise ValueError('empty')\n"
     "    return iter(xs)\n",
     "def f(xs: list[int]) -> list[int]:\n    if not xs:\n        raise ValueError('empty')\n    yield from xs\n",
     ['type(f([])).__name__']),
    ("a module's list no longer kept", "counterexample", "A",
     "SEEN = []\n\n\ndef f(n: int) -> int:\n    SEEN.append(n)\n    return n\n",
     "SEEN = []\n\n\ndef f(n: int) -> int:\n    return n\n", ['f(5); SEEN']),
    ("a constant changed, not the function", "counterexample", "A",
     "LIMIT = 10\n\n\ndef f(n: int) -> bool:\n    return n < LIMIT\n",
     "LIMIT = 11\n\n\ndef f(n: int) -> bool:\n    return n < LIMIT\n", ['f(10)'], {'ran': {'old': [1, 1], 'new': [1, 1]}}),
    ("a function renamed and changed", "counterexample", "A",
     "def f(n: int) -> int:\n    m = n * 2\n    if m > 10:\n        m = 10\n    return m\n",
     "def g(n: int) -> int:\n    m = n * 2\n    if m > 11:\n        m = 11\n    return m\n",
     ['f(6)'], {'judged_new': '\nf = g\n'}),
    ("a method", "counterexample", "A",
     "class Cart:\n    def __init__(self, prices: list[int]):\n        self.prices = prices\n\n"
     "    def total(self) -> int:\n        return sum(self.prices)\n",
     "class Cart:\n    def __init__(self, prices: list[int]):\n        self.prices = prices\n\n"
     "    def total(self) -> int:\n        return sum(self.prices[1:])\n",
     ['Cart([1]).total()'], {'function': 'Cart.total'}),
    ("a class attribute changed, not the method", "counterexample", "A",
     "class Cart:\n    RATE = 20\n\n    def __init__(self, price: int):\n        self.price = price\n\n"
     "    def tax(self) -> int:\n        return self.price * self.RATE\n",
     "class Cart:\n    RATE = 25\n\n    def __init__(self, price: int):\n        self.price = price\n\n"
     "    def tax(self) -> int:\n        return self.price * self.RATE\n", ['Cart(1).tax()'], {'function': 'Cart.tax'}),
    ("a method now inherited, and different", "counterexample", "A",
     "class Shape:\n    def __init__(self, n: int):\n        self.n = n\n\n\nclass Square(Shape):\n"
     "    def label(self) -> str:\n        return 'square'\n",
     "class Shape:\n    def __init__(self, n: int):\n        self.n = n\n\n    def label(self) -> str:\n"
     "        return 'shape'\n\n\nclass Square(Shape):\n    pass\n",
     ['Square(0).label()'],
     {'function': 'Square.label', 'rows': [['Square.label', 'modified'], ['Shape.label', 'added']]}),
    ("a list in another order", "counterexample", "A",
     "def f(xs: list[int]) -> list[int]:\n    return sorted(xs)\n",
     "def f(xs: list[int]) -> list[int]:\n    return sorted(xs, reverse=True)\n", ['f([1, 2])']),
    ("dict items in another order", "counterexample", "B",
     "def f(a: int) -> dict:\n    return {'a': a, 'b': 1}\n",
     "def f(a: int) -> dict:\n    return {'b': 1, 'a': a}\n", ['f(1)']),
    ("an order that came from a set", "counterexample", "B",
     "def f(xs: list[str]) -> list[str]:\n    return list(set(xs))\n",
     "def f(xs: list[str]) -> list[str]:\n    return list(dict.fromkeys(xs))\n", ["f(['0', ''])"]),
    ("a difference only on nan", "counterexample", "B",
     "def f(x: float) -> bool:\n    return x == x\n",
     "def f(x: float) -> bool:\n    return True\n", ["f(float('nan'))"]),
    ("an input of a guessed type", "counterexample", "B",
     "def f(thing):\n    return thing\n",
     "def f(thing):\n    return [thing]\n", ['f(1)']),
    ("a helper removed and still called", "counterexample", "B",
     "def f(n: int) -> int:\n    if n > 3:\n        return extra(n)\n    return n\n\n\n"
     "def extra(n: int) -> int:\n    return n + 1\n",
     "def f(n: int) -> int:\n    if n > 3:\n        return extra(n) \n    return n + 0\n", ['f(7)'],
     {'rows': [['f', 'modified'], ['extra', 'removed']]}),
    ("a loop that never ends", "counterexample", "B",
     "def f(n: int) -> int:\n    while n > 0:\n        n -= 1\n    return 0\n",
     "def f(n: int) -> int:\n    while n != 0:\n        n -= 1\n    return 0\n", ['f(-1)'], {'slow': True}),
    ("a more specific exception", "no_difference", None,
     "def f(n: int) -> int:\n    if n < 0:\n        raise LookupError('negative')\n    return n\n",
     "def f(n: int) -> int:\n    if n < 0:\n        raise KeyError('negative')\n    return n\n",
     ['f(-1)'], {'plain': 'differs'}),
    ("a crash on an unexpected input fixed", "no_difference", None,
     "def f(xs: list[int]) -> int:\n    return xs[0]\n",
     "def f(xs: list[int]) -> int:\n    return xs[0] if xs else 0\n", ['f([])'], {'plain': 'differs'}),
    ("a crash of another kind", "no_difference", None,
     "def f(xs: list[int]) -> int:\n    return xs[0]\n",
     "def f(xs: list[int]) -> int:\n    return next(iter(xs))\n", ['f([])'], {'plain': 'differs'}),
    ("text printed before a crash", "no_difference", None,
     "def f(xs: list[int]) -> int:\n    return xs[0]\n",
     "def f(xs: list[int]) -> int:\n    if not xs:\n        print('empty')\n    return xs[0]\n",
     ['f([])'], {'plain': 'differs'}),
    ("nan returned as it came", "no_difference", None,
     "def f(x: float) -> float:\n    return x\n",
     "def f(x: float) -> float:\n    y = x\n    return y\n", ["f(float('nan'))"]),
    ("a random result", "unknown", None,
     "import random\n\n\ndef f(n: int) -> float:\n    return random.SystemRandom().random()\n",
     "import random\n\n\ndef f(n: int) -> float:\n    return random.SystemRandom().random() * 2\n", []),
    ("a package that is not installed", "unknown", None,
     "import nosuchpkg\n\n\ndef f(n: int) -> int:\n    return nosuchpkg.go(n)\n",
     "import nosuchpkg\n\n\ndef f(n: int) -> int:\n    return nosuchpkg.go(n + 1)\n", []),
    ("another exit status, by a class of its own", "counterexample", "A",
     "import sys\n\n\nclass Quit(SystemExit):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n"
     "        sys.exit(1)\n    return n\n",
     "import sys\n\n\nclass Quit(SystemExit):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n"
     "        raise Quit(2)\n    return n\n",
     ['f(-1)']),
    ("the same exit status, by a class of its own", "no_difference", None,
     "import sys\n\n\nclass Quit(SystemExit):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n"
     "        sys.exit(1)\n    return n\n",
     "import sys\n\n\nclass Quit(SystemExit):\n    pass\n\n\ndef f(n: int) -> int:\n    if n < 0:\n"
     "        raise Quit(1)\n    return n\n",
     ['f(-1)'], {'plain': 'differs'}),
    ("an exception that lost a base class of the code's own", "counterexample", "B",
     "class Base(ValueError):\n    pass\n\n\nclass E(Base):\n    pass\n\n\ndef f(n: int) -> int:\n"
     "    if n < 0:\n        raise E('negative')\n    return n\n",
     "class Base(ValueError):\n    pass\n\n\nclass E(ValueError):\n    pass\n\n\ndef f(n: int) -> int:\n"
     "    if n < 0:\n        raise E('negative')\n    return n\n",
     ['f(-1)']),
    ("missing keys no longer answered", "counterexample", "A",
     "import collections\n\n\ndef f(n: int) -> dict:\n    return collections.defaultdict(int, {'a': n})\n",
     "import collections\n\n\ndef f(n: int) -> dict:\n    return {'a': n}\n",
     ["f(1)['b']"]),
    ("missing keys now answered", "counterexample", "B",
     "import collections\n\n\ndef f(n: int) -> dict:\n    return {'a': n}\n",
     "import collections\n\n\ndef f(n: int) -> dict:\n    return collections.Counter({'a': n})\n",
     ["f(1)['b']"]),
    ("an instance of another class", "counterexample", "B",
     "class A:\n    def __init__(self, n):\n        self.n = n\n\n\nclass B:\n    def __init__(self, n):\n"
     "        self.n = n\n\n\ndef f(n: int) -> A:\n    return A(n)\n",
     "class A:\n    def __init__(self, n):\n        self.n = n\n\n\nclass B:\n    def __init__(self, n):\n"
     "        self.n = n\n\n\ndef f(n: int) -> A:\n    return B(n)\n",
     ['type(f(1)).__name__']),
    ("a decorator changed, not the function", "counterexample", "A",
     "def twice(function):\n    def run(n):\n        return function(n) * 2\n    return run\n\n\n@twice\n"
     "def f(n: int) -> int:\n    return n\n",
     "def twice(function):\n    def run(n):\n        return function(n) * 3\n    return run\n\n\n@twice\n"
     "def f(n: int) -> int:\n    return n\n",
     ['f(1)']),
    ("a change hidden behind rounding", "counterexample", "A",
     "def f(xs: list[float]) -> float:\n    return 0.1 + 0.2 + 0.3\n",
     "def f(xs: list[float]) -> float:\n    xs.append(1.0)\n    return 0.3 + 0.2 + 0.1\n",
     ['xs = [1.0]; f(xs); xs']),
    ("the sign of a zero", "counterexample", "B",
     "def f(n: int) -> float:\n    return 0.0\n",
     "def f(n: int) -> float:\n    return -0.0\n",
     ['f(1)'], {'says': 'only the sign of a zero differs'}),
    ("a moved method with a line no input reaches", "no_difference", None,
     "import hashlib\n\n\nclass Shape:\n    def __init__(self, n: int):\n        self.n = n\n\n\n"
     "class Square(Shape):\n    def label(self) -> int:\n"
     "        if hashlib.sha256(str(self.n).encode()).hexdigest().endswith('0' * 12):\n            return 1\n"
     "        return 0\n",
     "import hashlib\n\n\nclass Shape:\n    def __init__(self, n: int):\n        self.n = n\n\n"
     "    def label(self) -> int:\n"
     "        if hashlib.sha256(str(self.n).encode()).hexdigest().endswith('0' * 12):\n            return 2\n"
     "        return 0\n\n\nclass Square(Shape):\n    pass\n",
     ["Square(1).label()"], {'function': 'Square.label', 'ran': {'old': [2, 3], 'new': [2, 3]}}),
    ("a function added beside a changed one", "counterexample", "A",
     "def f(n: int) -> int:\n    return n\n",
     "def f(n: int) -> int:\n    return n + 1\n\n\ndef g(n: int) -> int:\n    return n\n",
     ['f(1)'], {'rows': [['f', 'modified'], ['g', 'added']]}),
    ("two slow getters, one in each version", "no_difference", None,
     "class R:\n    @property\n    def a(self):\n        while True:\n            pass\n\n    @property\n"
     "    def b(self):\n        return 1\n\n\ndef f(n: int) -> R:\n    m = n\n    return R()\n",
     "class R:\n    @property\n    def a(self):\n        return 1\n\n    @property\n    def b(self):\n"
     "        while True:\n            pass\n\n\ndef f(n: int) -> R:\n    m = n + 0\n    return R()\n",
     ["type(f(1)).__name__"], {'slow': True}),
    ("a slow getter in one version's result", "unknown", None,
     "class R:\n    def __init__(self, n):\n        self.n = n\n\n    @property\n    def big(self):\n"
     "        return 1\n\n\ndef f(n: int) -> R:\n    return R(n)\n",
     "class R:\n    def __init__(self, n):\n        self.n = n\n\n    @property\n    def big(self):\n"
     "        while True:\n            pass\n\n\ndef f(n: int) -> R:\n    return R(n + 1)\n",
     [], {'slow': True}),
    ("a slow getter in what the call left behind", "counterexample", "B",
     "class R:\n    @property\n    def a(self):\n        return 1\n\n\ndef f(xs: list) -> int:\n"
     "    xs.append(R())\n    return len(xs)\n",
     "class R:\n    @property\n    def a(self):\n        while True:\n            pass\n\n\n"
     "def f(xs: list) -> int:\n    xs.append(R())\n    return len(xs) + 1\n",
     ["f([]) + 0"], {'slow': True}),
    ("an error raised at the call, not while the result is read", "counterexample", "A",
     "def f(xs: list[int]):\n    for x in xs:\n        if x < 0:\n            raise KeyError(x)\n"
     "        yield x\n",
     "def f(xs: list[int]):\n    for x in xs:\n        if x < 0:\n            raise KeyError(x)\n"
     "    return iter(list(xs))\n",
     ['type(f([-1])).__name__']),
    ("a crash at the call, not while the result is read", "no_difference", None,
     "def f(xs: list[int]):\n    return (10 // x for x in xs)\n",
     "def f(xs: list[int]):\n    return iter([10 // x for x in xs])\n",
     ['type(f([0])).__name__'], {'plain': 'differs'}),
    ("a context manager written another way", "no_difference", None,
     "class Quiet:\n    def __enter__(self):\n        return 1\n\n    def __exit__(self, *error):\n"
     "        return False\n\n\ndef f(n: int):\n    return Quiet()\n",
     "import contextlib\n\n\n@contextlib.contextmanager\ndef quiet():\n    yield 1\n\n\ndef f(n: int):\n"
     "    return quiet()\n",
     ['f(1).__enter__()']),
    ("a returned function that accepts more", "no_difference", None,
     "def f(n: int):\n    def add(x):\n        if x == 0:\n            raise ValueError('zero')\n"
     "        return x + n\n    return add\n",
     "def f(n: int):\n    def add(x):\n        return x + n\n    return add\n",
     ['f(1)(0)'], {'plain': 'differs'}),
    ("a returned function's dict in another order", "counterexample", "B",
     "def f(n: int):\n    def add(x):\n        if x == 0:\n            raise ValueError('zero')\n"
     "        return {'a': n, 'b': 1}\n    return add\n",
     "def f(n: int):\n    def add(x):\n        return {'b': 1, 'a': n}\n    return add\n",
     ['list(f(1)(1))'], {'says': 'only the order of dict items differs'}),
    ("a recursion without end", "counterexample", "B",
     "def f(n: int) -> int:\n    return max(n, 0)\n",
     "def f(n: int) -> int:\n    return 0 if n == 0 else 1 + f(n - 1)\n",
     ['f(-1)'], {'says': 'hit the recursion limit'}),
    ("a module the sandbox refused part of", "counterexample", "B",
     "def f(n: int) -> int:\n    return n\n",
     "import subprocess\n\ntry:\n    CODE = subprocess.run(['true']).returncode\nexcept Exception:\n"
     "    CODE = 1\n\n\ndef f(n: int) -> int:\n    return n + 1 + CODE\n",
     ['f(1)'], {'says': 'refused something while loading'}),
    ("functions that did not change", "counterexample", "A",
     "def same(function):\n    return function\n\n\ndef f(n: int) -> int:\n    return n\n\n\n@same\n"
     "def g(n: int) -> int:\n    return n\n\n\ndef h(n: int) -> int:\n    return (n)\n",
     "def same(function):\n    return function\n\n\ndef f(n: int) -> int:\n    return n + 1\n\n\n@same\n"
     "def g(n: int) -> int:\n    return n\n\n\ndef h(n: int) -> int:\n    return n\n",
     ['f(1)'], {'rows': [['f', 'modified'], ['h', 'cosmetic']]}),
]

# Functions of the checker that it can run on itself: no files, processes or clock, and results plain Python can compare.
OWN = [("action.py", "verdict_of"), ("child.py", "_pairwise"), ("child.py", "first_difference"), ("child.py", "sites"),
       ("child.py", "unchecked_reason"), ("claims.py", "classify"), ("claims.py", "claim_text"),
       ("claims.py", "claims_unchanged"), ("cli.py", "code"), ("deps.py", "requirement_name"), ("deps.py", "_parent"),
       ("engine.py", "provenance"), ("engine.py", "mangled"), ("functions.py", "owner_class"),
       ("guessed.py", "outermost"), ("infer.py", "name_spec"), ("repro.py", "needs_line"),
       ("runtime.py", "_numbers_equal"), ("runtime.py", "callable_kind"), ("strategies.py", "is_hashable")]

# (what is broken, [(file, text that occurs once, its replacement)])
SABOTAGE = [
    ("finds every pair of outcomes the same",
     [("child.py", "    tier, kind = compare_outcomes(old, new)\n", "    tier, kind = 'same', None\n")]),
    ("does not see a new exception",
     [("child.py", 'return "strong", "new raises"\n', 'return "same", None\n')]),
    ("does not see a changed argument",
     [("child.py", "        if state_old != state_new:\n", "        if False:\n")]),
    ("does not see printed text",
     [("child.py", "        printed = output_grade(old, new)\n        if printed:\n            grades.append(printed)\n", "")]),
    ("reports differences that are not there",
     [("child.py", 'return garbage_grade(old, new) or ("same", None)\n', 'return "strong", "value differs"\n')]),
    ("compares the old version with itself",
     [("engine.py", '        "old": old_world, "new": new_world,\n', '        "old": old_world, "new": old_world,\n')]),
    ("reports another input than the one it ran",
     [("child.py", '    return f"{awaited}{name}({\', \'.join(parts)})"\n', '    return f"{awaited}{name}()"\n')]),
    ("drops every caveat",
     [("engine.py", 'return ("A" if not caveats else "B"), caveats, provenance_label\n', 'return "A", [], provenance_label\n')]),
    ("sends scripts that show nothing, and says they ran",
     [("repro.py", '    return 1 if tier in ("strong", "subtle") else 0\n', "    return 0\n"),
      ("engine.py", '        "reproduced": all(', '        "reproduced": True or all(')]),
    ("calls a change no input reached checked",
     [("child.py", 'result["reason"] = f"no input ran any changed line (', 'result["status"] = "no_difference"; '
       'result["reason"] = f"no input ran any changed line (')]),
    ("does not try the constants in the code",
     [("engine.py", '        "seeds": infer.seeds(', '        "seeds": {} and infer.seeds(')]),
    ("overlooks modified functions",
     [("functions.py", '"new_qualname": name, "status": "modified", "old": o, "new": n,\n                    "changed_old": lines_old',
       '"new_qualname": name, "status": "cosmetic", "old": o, "new": n,\n                    "changed_old": lines_old')]),
]

# The code that turns two outcomes into a verdict, for --random.
VERDICT = [("child.py", "compare"), ("child.py", "compare_outcomes"), ("child.py", "grade"), ("child.py", "module_effects"),
           ("child.py", "state_part"), ("child.py", "output_grade"), ("child.py", "deliberate"), ("child.py", "stand_in_doubt"),
           ("engine.py", "grade"), ("engine.py", "confirm_by_script"), ("functions.py", "changes")]

# -- the examined checker, in processes of its own: argv[1] is the folder that holds its tq package --------------------

WORKER = r'''
import json, os, sys
root = sys.argv[1]
sys.path.insert(0, root)
from tq.claimcheck import engine, functions
from tq.claimcheck.slicer import DictTree, DirTree, OverlayTree
assert os.path.realpath(engine.__file__).startswith(os.path.realpath(root) + os.sep), engine.__file__
out = []
for case in json.load(sys.stdin):
    try:
        path, name = case["path"], case["function"]
        if case["subject"]:
            old = DirTree(case["subject"])
            new = OverlayTree(old, {path: case["new"]})
        else:
            old, new = DictTree({path: case["old"]}), DictTree({path: case["new"]})
        found = [c for c in functions.changes(old.read(path), new.read(path))
                 if c.get("qualname") == name and c["status"] in ("modified", "affected", "renamed")]
        if not found:
            result = {"status": "overlooked"}
        else:
            result = engine.check_change(old, new, path, found[0], budget=case["budget"])
        out.append({"status": result.get("status"), "tier": result.get("tier"), "reason": result.get("reason"),
                    "call": (result.get("counterexample") or {}).get("call"),
                    "text": "; ".join([str((result.get("counterexample") or {}).get("class"))] + list(result.get("caveats") or [])),
                    "ran": {k.split(">")[0].rpartition(":")[2]: [v.get("reached"), v.get("changed")]
                            for k, v in (result.get("coverage") or {}).items()},
                    "rows": [[c.get("qualname"), c["status"]] for c in functions.changes(old.read(path), new.read(path))],
                    "script": (result.get("repro") or {}).get("script")})
    except Exception as error:
        out.append({"status": "crashed", "reason": f"{type(error).__name__}: {error}"})
sys.__stdout__.write("\n@@" + json.dumps(out))
'''

# -- the judge: plain Python, nothing of the examined checker's verdict ------------------------------------------------

JUDGE = r'''
import ast, collections, contextlib, decimal, fractions, io, json, pathlib, sys, types
job = json.load(sys.stdin)
name = "judged"
if job["subject"]:   # a module of the checker, as code under test: its siblings are the real, unchanged ones
    sys.path.insert(0, job["subject"])
    name = job["path"][:-3].replace("/", ".")
module = types.ModuleType(name)
module.__file__, module.__package__ = job["path"], name.rpartition(".")[0]
exec(compile(job["source"], job["path"], "exec"), module.__dict__)
space = module.__dict__
for helper in (collections, decimal, fractions, pathlib, types):
    space.setdefault(helper.__name__, helper)
body = ast.parse(job["call"]).body
last = body.pop().value
arguments = []
if isinstance(last, ast.Call) and not body:   # the arguments, kept: a call may change them
    for holder in last.args + [k.value for k in last.keywords]:
        arguments.append(eval(compile(ast.Expression(holder), "argument", "eval"), space))
    names = [f"_argument_{i}" for i in range(len(arguments))]
    space.update(zip(names, arguments))
    count = len(last.args)
    last.args = [ast.Name(n, ast.Load()) for n in names[:count]]
    for keyword, n in zip(last.keywords, names[count:]):
        keyword.value = ast.Name(n, ast.Load())
data = lambda: {k: repr(v) for k, v in space.items() if type(v) in (list, dict, set, int, str) and not k.startswith("_")}
before = data()   # the module's own data: what the call changes of it counts too
printed = io.StringIO()
with contextlib.redirect_stdout(printed):
    try:
        exec(compile(ast.Module(body, []), "call", "exec"), space)
        value = eval(compile(ast.fix_missing_locations(ast.Expression(last)), "call", "eval"), space)
        outcome = ["return", type(value).__name__, repr(value)]
    except BaseException as error:
        code = repr(error.code) if isinstance(error, SystemExit) else ""
        outcome = ["raise", [c.__name__ for c in type(error).__mro__], code]
changed = {} if job["subject"] else {k: v for k, v in data().items() if v != before.get(k)}
print("\n@@" + json.dumps([outcome, printed.getvalue(), repr(arguments), changed]))
'''


def python(program, *arguments, data=None, seconds=60):
    """(exit status, standard output) of a Python program; (None, "") when it ran out of time."""
    environment = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "CLAIMCHECK"))}
    environment["PYTHONHASHSEED"] = "0"
    try:
        done = subprocess.run([sys.executable, "-B", *program, *arguments], input=data, capture_output=True, text=True,
                              timeout=seconds, cwd="/", env=environment)
    except subprocess.TimeoutExpired:
        return None, ""
    return done.returncode, done.stdout if done.returncode == 0 else done.stdout + done.stderr


def outcome(case, source, call):
    """What the call does under plain Python: a JSON text, "ran out of time", or None when it could not be set up."""
    status, text = python(["-c", JUDGE], seconds=20, data=json.dumps(
        {"subject": case["subject"], "path": case["path"], "source": source, "call": call}))
    if status is None:
        return "ran out of time"
    return text.rpartition("\n@@")[2] if status == 0 else None


def judge(case, call):
    """"differs", "same", or "cannot tell" for a call, by plain Python alone."""
    if not call:
        return "cannot tell"
    old, again = outcome(case, case["old"], call), outcome(case, case["old"], call)
    new = outcome(case, case["new"] + case.get("judged_new", ""), call)
    if old is None or new is None or old != again or re.search(r" at 0x[0-9a-f]+", old + new):
        return "cannot tell"
    return "differs" if old != new else "same"


# -- the exam -----------------------------------------------------------------------------------------------------------

def known_cases():
    return [{"part": "known", "name": name, "expected": status, "tier": tier, "subject": None, "path": "m.py",
             "function": "f", "old": old, "new": new, "witnesses": witnesses, "budget": BUDGET, **(more[0] if more else {}),
             **({"budget": dict(BUDGET, seconds=3.0)} if more and more[0].get("slow") else {})}
            for name, status, tier, old, new, witnesses, *more in KNOWN]


def own_cases(subject, bugs=BUGS):
    """Rewrites of, and bugs planted in, the functions of OWN in the checker's source under `subject`.  A function that
    is gone is an error, so that the exam cannot shrink unnoticed."""
    cases = []
    for file, name in OWN:
        path = f"tq/claimcheck/{file}"
        with open(os.path.join(subject, path), encoding="utf-8") as handle:
            source = handle.read()
        function = find(ast.parse(source), name)
        if function is None:
            raise SystemExit(f"self-check: {path} has no function {name} any more; choose another for OWN in tq/selfcheck.py")
        common = {"subject": subject, "path": path, "function": name, "old": source, "budget": BUDGET, "witnesses": []}
        for label, rewrite in (("renamed locals", rename_locals), ("dead branch", dead_branch)):
            new = rewrite(function)
            if new is not None:
                cases.append(dict(common, part="rewrite", name=f"{file} {name}: {label}", expected="no_difference",
                                  new=replace_function(source, function, new)))
        sites = mutation_sites(function)
        random.Random(name).shuffle(sites)
        planted = []
        for operator, node, text in sites:
            new = replace(source, node, text)
            if len(planted) == bugs:
                break
            if new not in planted and ast.dump(find(ast.parse(new), name)) != ast.dump(function):
                planted.append(new)
                cases.append(dict(common, part="bug", name=f"{file} {name}: {operator} on line {node.lineno}",
                                  expected="counterexample", new=new))
    return cases


def ask(checker, cases, pool):
    """The answers of the checker in the folder `checker`, in the order of the cases."""
    def chunk(part):
        status, text = python(["-c", WORKER], checker, seconds=600, data=json.dumps(part))
        if status != 0 or "\n@@" not in text:
            return [{"status": "crashed", "reason": text.strip()[-300:] or "ran out of time"}] * len(part)
        return json.loads(text.rpartition("\n@@")[2])
    # The slow ones first and each in a process of its own, so that none waits for another; the rest four to a process.
    slow = [i for i, case in enumerate(cases) if case.get("slow")]
    rest = [i for i, case in enumerate(cases) if not case.get("slow")]
    groups = [[i] for i in slow] + [rest[i:i + 4] for i in range(0, len(rest), 4)]
    answers = {}
    for group, part in zip(groups, pool.map(chunk, [[cases[i] for i in group] for group in groups])):
        answers.update(zip(group, part))
    return [answers[i] for i in range(len(cases))]


def mark(cases, answers, pool):
    """(problems, rows): what is wrong with the answers, going by plain Python for every reported difference."""
    def look(pair):
        case, answer = pair
        row = {"part": case["part"], "name": case["name"], "status": answer["status"], "tier": answer.get("tier"),
               "call": answer.get("call"), "judge": None, "script_exit": None}
        if answer["status"] == "counterexample":
            row["judge"] = judge(case, answer.get("call"))
            if case["part"] == "known":   # the script a reviewer would run, run as they would
                row["script_exit"] = python(["-"], data=answer.get("script") or "")[0]
        return row
    rows = list(pool.map(look, zip(cases, answers)))
    problems = []
    for case, answer, row in zip(cases, answers, rows):
        said = row["status"] + (f" (tier {row['tier']})" if row["tier"] else "")
        if row["status"] in ("crashed", "overlooked"):
            problems.append(f"{case['name']}: {row['status']} {answer.get('reason') or ''}".rstrip())
        elif case["part"] == "rewrite" and row["status"] == "counterexample":
            problems.append(f"{case['name']}: false alarm on {row['call']}")
        elif row["judge"] == "same":
            problems.append(f"{case['name']}: reported a difference on {row['call']}, and plain Python shows none")
        elif case["part"] == "known" and (row["status"], row["tier"]) != (case["expected"], case["tier"]):
            problems.append(f"{case['name']}: expected {case['expected']}"
                            + (f" (tier {case['tier']})" if case["tier"] else "") + f", got {said}")
        elif row["script_exit"] not in (None, 1):
            problems.append(f"{case['name']}: its repro script exits {row['script_exit']}, not 1")
        elif case.get("says", "") not in answer.get("text", ""):
            problems.append(f"{case['name']}: the report does not say \"{case['says']}\": {answer['text']}")
        else:
            problems += [f"{case['name']}: the report has {key} {answer.get(key)}, not {case[key]}"
                         for key in ("ran", "rows") if key in case and answer.get(key) != case[key]]
    bugs = [r for r in rows if r["part"] == "bug"]
    if bugs and caught(bugs) < MIN_CAUGHT * len(bugs):
        problems.append(f"found {caught(bugs)} of {len(bugs)} bugs planted in its own source, under {MIN_CAUGHT:.0%}")
    rewrites = [r for r in rows if r["part"] == "rewrite"]
    undecided = sum(r["status"] == "unknown" for r in rewrites)
    if undecided > MAX_UNDECIDED * len(rewrites):
        problems.append(f"could not decide {undecided} of {len(rewrites)} rewrites of its own source")
    return problems, rows


def noticed(checker, cases, pool, workers, slow=False):
    """The first problems a broken checker's answers show, asking no more once there are some."""
    cases = [case for case in cases if not case.get("slow")] + [case for case in cases if slow and case.get("slow")]
    for i in range(0, len(cases), 4 * workers):
        some = cases[i:i + 4 * workers]
        problems, _ = mark(some, ask(checker, some, pool), pool)
        if problems:
            return problems
    return []


def is_caught(row):
    return row["status"] == "counterexample" and row["judge"] == "differs"


def caught(rows):
    return sum(map(is_caught, rows))


def check_witnesses(cases, pool):
    """The answers of KNOWN, shown by plain Python before any checker is asked."""
    wanted = lambda case: case.get("plain") or {"counterexample": "differs", "no_difference": "same"}[case["expected"]]   # noqa: E731
    pairs = [(case, call) for case in cases for call in case["witnesses"]]
    return [f"{case['name']}: plain Python says {verdict} on {call}"
            for (case, call), verdict in zip(pairs, pool.map(lambda p: judge(*p), pairs)) if verdict != wanted(case)]


def copy_package(package, folder):
    """A copy of the tq package that any user can read (the sandbox's user has to)."""
    target = os.path.join(folder, "tq")
    shutil.copytree(package, target, ignore=shutil.ignore_patterns("__pycache__"))
    for directory, _, files in os.walk(folder):
        os.chmod(directory, 0o755)
        for file in files:
            os.chmod(os.path.join(directory, file), 0o644)
    return folder


def sabotaged(checker, edits, folder):
    copy_package(os.path.join(checker, "tq"), folder)
    for file, text, new in edits:
        path = os.path.join(folder, "tq", "claimcheck", file)
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        if text is None:   # (see random_breakages)
            text = source
        if source.count(text) != 1:
            raise SystemExit(f"self-check: the line to sabotage in {file} occurs {source.count(text)} times, not once; "
                             f"update SABOTAGE in tq/selfcheck.py: {text.strip()[:90]}")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source.replace(text, new))
    return folder


def random_breakages(checker, count, skip=0):
    """[(description, [(file, None, new source)])]: single-point bugs at random places of VERDICT, in the same order each
    time, without the first `skip`."""
    sites = []
    for file, name in VERDICT:
        with open(os.path.join(checker, "tq", "claimcheck", file), encoding="utf-8") as handle:
            source = handle.read()
        sites += [(file, name, source, *site) for site in mutation_sites(find(ast.parse(source), name))]
    random.Random(1).shuffle(sites)
    return [(f"{file} {name}: {operator} on line {node.lineno}", [(file, None, replace(source, node, text))])
            for file, name, source, operator, node, text in sites[skip:skip + count]]


def checkout(repo, revision, folder):
    """The tq package of a commit."""
    done = subprocess.run(["git", "-C", repo, "archive", "--format=tar", revision, "tq"], capture_output=True)
    if done.returncode:
        raise SystemExit(f"self-check: cannot read {revision}: {done.stderr.decode(errors='replace').strip()}")
    with tempfile.TemporaryDirectory() as raw:
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
            archive.extractall(raw, filter="data")
        return copy_package(os.path.join(raw, "tq"), folder)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq self-check", description=__doc__.split("\n\n")[0])
    parser.add_argument("--trusted", metavar="REV", help="a commit whose checker takes the same exam; this one may miss nothing it caught")
    parser.add_argument("--random", type=int, default=0, metavar="N", help="also break the verdict code at N random places (a measurement)")
    parser.add_argument("--skip", type=int, default=0, metavar="K", 
                        help="with --random: leave out the first K, say those the questions were written after")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--json", metavar="FILE", help="write every case and answer")
    args = parser.parse_args(argv)
    started = time.monotonic()
    failures = []
    report = {"python": sys.version.split()[0], "budget": BUDGET}
    with tempfile.TemporaryDirectory(prefix="tq-self-check-") as work, ThreadPoolExecutor(args.workers) as pool:
        os.chmod(work, 0o755)

        def folder(name):
            path = os.path.join(work, name)
            os.mkdir(path)
            return path

        here = copy_package(PACKAGE, folder("here"))
        known, own = known_cases(), own_cases(here)
        wrong = check_witnesses(known, pool)
        if wrong:
            print("self-check: the exam itself is wrong:\n  " + "\n  ".join(wrong))
            return 2

        cases = known + own
        old = checkout(os.path.dirname(PACKAGE), args.trusted, folder("trusted")) if args.trusted else None
        beside = ThreadPoolExecutor(1)   # the trusted version's exam goes on beside this one, on the same workers
        its_answers = beside.submit(ask, old, cases, pool) if old else None
        beside.shutdown(wait=False)
        problems, rows = mark(cases, ask(here, cases, pool), pool)
        report["here"] = {"problems": problems, "rows": rows}
        failures += problems
        bugs, rewrites = [r for r in rows if r["part"] == "bug"], [r for r in rows if r["part"] == "rewrite"]
        unjudged = sum(r["judge"] == "cannot tell" for r in rows)
        print(f"known answers      {sum(1 for c, r in zip(cases, rows) if c['part'] == 'known' and (r['status'], r['tier']) == (c['expected'], c['tier']))}"
              f" of {len(known)} right")
        print(f"its own source     {caught(bugs)} of {len(bugs)} planted bugs found and shown by plain Python; "
              f"{sum(r['status'] == 'counterexample' for r in rewrites)} false alarms on {len(rewrites)} rewrites"
              + (f"; {unjudged} reports plain Python could not judge" if unjudged else ""))
        for problem in problems:
            print("  PROBLEM", problem)

        report["sabotage"] = []
        for number, (what, edits) in enumerate(SABOTAGE):
            broken = sabotaged(here, edits, folder(f"sabotage-{number}"))
            problems = noticed(broken, known, pool, args.workers)
            report["sabotage"].append({"broken": what, "noticed": problems})
            if not problems:
                failures.append(f"a checker that {what} passes the exam")
        missed = [s["broken"] for s in report["sabotage"] if not s["noticed"]]
        print(f"sabotaged copies   {len(SABOTAGE) - len(missed)} of {len(SABOTAGE)} caught")
        for entry in report["sabotage"]:
            print(f"  {'caught ' if entry['noticed'] else 'MISSED '} {entry['broken']}"
                  + (f"  <- {entry['noticed'][0][:120]}" if entry["noticed"] else ""))

        if args.random:
            report["random"] = []
            for number, (what, edits) in enumerate(random_breakages(here, args.random, args.skip)):
                broken = sabotaged(here, edits, folder(f"random-{number}"))
                report["random"].append({"broken": what, "noticed": noticed(broken, known, pool, args.workers, slow=True)})
            print(f"random breakages   {sum(bool(b['noticed']) for b in report['random'])} of {len(report['random'])} noticed "
                  "by the known answers (some change nothing that matters)")
            for entry in report["random"]:
                if not entry["noticed"]:
                    print("  not noticed ", entry["broken"])

        if args.trusted:
            _, before = mark(cases, its_answers.result(), pool)
            lost = [r["name"] for r, now in zip(before, rows) if is_caught(r) and not is_caught(now)]
            won = sum(is_caught(now) and not is_caught(r) for r, now in zip(before, rows))
            report["trusted"] = {"revision": args.trusted, "rows": before, "lost": lost}
            failures += [f"{args.trusted[:12]} caught this and the version here does not: {name}" for name in lost]
            print(f"against {args.trusted[:9]:<11}{len(lost)} catches lost, {won} gained")
            for name in lost:
                print("  LOST   ", name)
    report["failures"], report["seconds"] = failures, round(time.monotonic() - started, 1)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
    print(f"{'FAILED: ' + str(len(failures)) + ' problems' if failures else 'passed'} in {report['seconds']:.0f} s"
          + ("" if failures else " (evidence, not a proof: see docs/CLAIM_CHECK.md)"))
    return 1 if failures else 0

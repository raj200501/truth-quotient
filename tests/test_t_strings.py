"""t-strings are new in Python 3.14, so there are no tests here for an older one.  CI runs this file with 3.14 in a job of its own,
which fails if it finds none.  They aren't skipped, as CI takes a skipped test for a broken setup (see conftest.py)."""
import ast
import sys

import pytest

from tq.debt import cli
from tq.debt.model import Module

if sys.version_info >= (3, 14):
    @pytest.mark.parametrize("old, new", [("t'{str(a)}'", "t'{a}'"), ("t'{a!s}'", "t'{a}'"), ("t'{a==1}'", "t'{a == 1}'"), ("t'{(a)}'", "t'{a}'"), ("t'{a.get(1, None)}'", "t'{a.get(1)}'"),
                                          ("t'{a}'", "f'{a}'")])
    def test_a_t_string_keeps_the_text_of_its_parts(old, new):
        [(_, _, (a, b))] = cli.changed(*(Module(f"def f(a):\n    return {x}\n") for x in (old, new)))
        assert ast.dump(a) != ast.dump(b)

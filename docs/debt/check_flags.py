"""Ways to change a flag that `tq debt --write` might not notice, as it takes away the code behind a flag that is always False.
And ways to change a function, as a copy of it becomes a call of it.

    python docs/debt/check_flags.py

Needs TLC and Rattle as `tq debt` does ($TQ_TLA_JAR, ..)."""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
F = "\n\ndef f(a: int):\n    if NEW:\n        return a > 1\n    return a > 2\n"


def files(top="NEW = False", end="", **others):
    return {"a.py": top + F + end, **{k.replace("__", "/").replace("_DOT_", "."): v for k, v in others.items()}}


# what: (the files, whether NEW may be taken for a flag that is always False)
CASES = {
    'nothing': (files(), True),
    'other .py sets': (files(b_DOT_py="import a\na.NEW = True\n"), False),
    'test patches': (files(tests__t_DOT_py="@patch('a.NEW', True)\ndef t(): pass\n"), False),
    '.pyi': (files(a_DOT_pyi="NEW: bool\n"), False),
    '.pyx': (files(b_DOT_pyx="import a\na.NEW = True\n"), False),
    '.ipynb': (files(n_DOT_ipynb='{"cells":[{"source":["import a\\n","a.NEW = True\\n"]}]}'), False),
    'no extension script': (files(run="#!/usr/bin/env python3\nimport a\na.NEW = True\n"), False),
    '.cfg': (files(conf_DOT_cfg="[flags]\nNEW = true\n"), False),
    '.yaml': (files(conf_DOT_yaml="NEW: true\n"), False),
    '.toml': (files(conf_DOT_toml="NEW = true\n"), False),
    '.json': (files(conf_DOT_json='{"NEW": true}'), False),
    '.env': (files(**{"_DOT_env":"NEW=1\n"}), False),
    '.sh sed': (files(deploy_DOT_sh="sed -i 's/NEW = False/NEW = True/' a.py\n"), False),
    'Dockerfile sed': (files(Dockerfile="RUN sed -i 's/NEW = False/NEW = True/' a.py\n"), False),
    'Makefile': (files(Makefile="x:\n\tsed -i 's/NEW = False/NEW = True/' a.py\n"), False),
    '.patch': (files(p_DOT_patch="-NEW = False\n+NEW = True\n"), False),
    'template': (files(a_DOT_j2="{% if NEW %}x{% endif %}\n"), False),
    'os.environ update': (files(end="\nimport os\nglobals().update(os.environ)\n"), False),
    'for k in conf setattr self': (files(end="\nimport sys\nme = sys.modules[__name__]\nfor k, v in conf.items():\n    setattr(me, k, v)\n"), False),
    'exec file': (files(end="\nexec(open('local.py').read())\n"), False),
    'execfile': (files(end="\nexecfile('local.py')\n"), False),
    'exec with globals()': (files(end="\nexec(compile(s, 'x', 'exec'), globals())\n"), False),
    'exec with g var': (files(end="\ng = globals()\nexec(s, g)\n"), False),
    'helper gets __name__': (files(end="\nload_into(__name__)\n"), False),
    'helper gets module': (files(end="\nimport sys\nconfigure(sys.modules[__name__])\n"), False),
    'helper gets f.__globals__': (files(end="\nf.__globals__['NEW'] = True\n"), False),
    'inspect frame': (files(end="\nimport inspect\ninspect.currentframe().f_globals['NEW'] = True\n"), False),
    'runpy init_globals': (files(b_DOT_py="import runpy\nrunpy.run_path('a.py', init_globals={'x': 1})\n"), True),
    'star import by other': (files(b_DOT_py="from a import *\nprint(NEW)\n"), False),
    'other star, own flag': (files(b_DOT_py="from a import *\n"), True),
    '__all__': (files(top="__all__ = ['NEW', 'f']\nNEW = False"), False),
    'getattr by name in file': (files(end="\ndef g():\n    return getattr(m, 'NEW')\n"), False),
    'comment says settable': (files(top="NEW = False  # set by deploy script"), True),
    'other setattr computed': (files(b_DOT_py="import a\nfor k in x:\n    setattr(a, k, True)\n"), True),
    'getattr __dict__ update': (files(b_DOT_py="import a\na.__dict__.update(x)\n"), True),
    'constant name in quotes elsewhere in file': (files(end="\nFLAGS = ['NEW']\n"), False),
    'used inside class': (files(end="\nclass C:\n    on = NEW\n"), True),
}


def fn(name, body="    for x in xs:\n        if x == k:\n            return True\n    return False\n", sig="xs: list[int], k: int"):
    return f"def {name}({sig}):\n{body}\n\n"


A, B = fn("a1"), fn("b1")


def two(top="", mid="", end="", a=A, b=B, **others):
    return {**files(**others), "a.py": top + a + mid + b + end}


# what: (the files, whether b1, a copy of a1, may become a call of a1)
COPIES = {
    'nothing': (two(), True),
    'star after': (two(end="from m import *\n"), False),
    'star between': (two(mid="from m import *\n\n\n"), False),
    'star before': (two(top="from m import *\n\n\n"), True),
    'try star after': (two(end="try:\n    from _fast import *\nexcept ImportError:\n    pass\n"), False),
    'import after': (two(end="from m import a1\n"), False),
    'try import after': (two(end="try:\n    from _fast import a1\nexcept ImportError:\n    pass\n"), False),
    'rebound': (two(end="a1 = cached(a1)\n"), False),
    'global': (two(end="def g():\n    global a1\n    a1 = b1\n"), False),
    'cycle a1=b1': (two(end="a1 = b1\n"), False),
    'del': (two(end="del a1\n"), False),
    'decorated first': (two(a="@slow\n"+A), False),
    'decorated second': (two(b="@cache\n"+B), False),
    'defined twice': (two(end="\n\n"+A), False),
    'under if': (two(a="if X:\n"+"".join("    "+l+"\n" if l else "\n" for l in A.splitlines())), False),
    'globals': (two(end="globals()['a1'] = b1\n"), False),
    'globals other': (two(end="globals()['zz'] = b1\n"), True),
    'patched elsewhere': (two(t_DOT_py="mock.patch('a.a1')\n"), False),
    'patched elsewhere object': (two(t_DOT_py="mock.patch.object(a, 'a1')\n"), False),
    'monkeypatch.setattr': (two(t_DOT_py="def t(monkeypatch):\n    monkeypatch.setattr(a, 'a1', x)\n"), False),
    'set elsewhere': (two(t_DOT_py="import a\na.a1 = x\n"), False),
    'set elsewhere as': (two(t_DOT_py="import a as q\nq.a1 = x\n"), False),
    'set elsewhere tuple': (two(t_DOT_py="import a\na.a1, z = x\n"), False),
    'set elsewhere with': (two(t_DOT_py="import a\nwith x as a.a1: pass\n"), False),
    'patch.multiple': (two(t_DOT_py="mock.patch.multiple('a', a1=x)\n"), False),
    'patch.dict': (two(t_DOT_py="mock.patch.dict('a.__dict__', {'a1': x})\n"), False),
    'setattr const': (two(t_DOT_py="setattr(a, 'a1', x)\n"), False),
    'deleted elsewhere': (two(t_DOT_py="del a.a1\n"), False),
    'only called': (two(t_DOT_py="import a\na.a1([], 1)\n"), True),
    'imported': (two(t_DOT_py="from a import a1\n"), True),
    'defaults': (two(a=fn("a1",sig="xs: list[int], k: int = 1"),b=fn("b1",sig="xs: list[int], k: int = 2")), False),
    'param named as first': (two(b=fn("b1",sig="xs: list[int], a1: int").replace("== k","== a1")), False),
    'other annotation': (two(b=fn("b1",sig="xs: list[str], k: str")), True),
    'swapped params': (two(b=fn("b1",sig="k: int, xs: list[int]")), False),
    'recursive': (two(a=fn("a1","    for x in xs:\n        if a1(xs, x):\n            return True\n    return False\n"),b=fn("b1","    for x in xs:\n        if b1(xs, x):\n            return True\n    return False\n")), False),
    'async': (two(a="async "+A), False),
    '__all__': (two(top="__all__ = ['a1', 'b1']\n\n\n"), True),
    'by name in file': (two(end="def g(v):\n    setattr(sys.modules[__name__], 'a1', v)\n"), False),
    'load_into': (two(end="load_into(__name__)\n"), False),
    'code swapped': (two(end="a1.__code__ = b1.__code__\n"), False),
    'code swapped elsewhere': (two(t_DOT_py="a.a1.__code__ = x\n"), False),
    'defaults set': (two(end="a1.__defaults__ = (1,)\n"), True),
    'numba by loop': (two(end="for n in ['a1']:\n    globals()[n] = jit(globals()[n])\n"), False),
    'constant differs': ({"a.py":"K = 1\nJ = 2\n\n\n"+fn("a1","    for x in xs:\n        if x == K:\n            return True\n    return False\n","xs: list[int]")+fn("b1","    for x in xs:\n        if x == J:\n            return True\n    return False\n","xs: list[int]")}, False),
}


def beside(top, name, text):
    (top / name).parent.mkdir(parents=True, exist_ok=True)
    (top / name).write_bytes(text)


SET = b"import a\na.NEW = True\n"


def pipe(d):
    os.mkfifo(d / "pipe")


def link(d):
    beside(d.parent / "out", "y.py", SET)
    (d / "b.py").symlink_to(d.parent / "out" / "y.py")


def link_to_folder(d):
    beside(d.parent / "out2", "y.py", SET)
    (d / "b").symlink_to(d.parent / "out2")


def link_to_itself(d):
    (d / "b").symlink_to(d)


def submodule(d):
    beside(d, ".git", b"gitdir: ../.git/modules/x\n")
    beside(d.parent, "sets_it.py", SET)
    beside(d.parent, ".git/HEAD", b"")


# what: (what makes the files, whether NEW may be taken for a flag that is always False)
ODD = {
    "a folder that is only called venv": (lambda d: beside(d, "venv/b.py", SET), False), "a virtual environment": (lambda d: (beside(d, "env/b.py", SET), beside(d, "env/pyvenv.cfg", b"")), True),
    "a pipe": (pipe, True), "a link to nowhere": (lambda d: (d / "b.py").symlink_to("/nowhere"), True), "a link to its own folder": (link_to_itself, True),
    "a file of 6 MB": (lambda d: beside(d, "b.py", SET + b"#" * 6_000_000), False), "a link to a file": (link, False), "a link to a folder": (link_to_folder, False),
    "UTF-16": (lambda d: beside(d, "b.ps1", "NEW = True".encode("utf-16")), False), "a doctest in a text": (lambda d: beside(d, "b.rst", b">>> import a\n>>> a.NEW = True\n"), False),
    "words in a text": (lambda d: beside(d, "b.rst", b"NEW is False.\n"), True), "the repository around a submodule": (submodule, False),
}


def main():
    wrong = 0
    with tempfile.TemporaryDirectory() as top:
        for i, (what, (texts, may)) in enumerate([*CASES.items(), *COPIES.items(), *ODD.items()]):
            folder = pathlib.Path(top, str(i), "x")
            folder.mkdir(parents=True)
            if callable(texts):
                texts(folder)
                texts = files()
            for name, text in texts.items():
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
                (folder / name).write_text(text)
            if i % 2 and not (folder / ".git").exists():   # with git and without, as the tool has to find the project by itself then
                subprocess.run(["git", "init", "-q", folder], check=True)
            for given in (folder / "a.py", folder):   # the second finds nothing more if the first took the flag away
                subprocess.run([sys.executable, "-W", "ignore", "-m", "tq", "debt", given, "--write"], cwd=ROOT, stdout=subprocess.DEVNULL)
            now = (folder / "a.py").read_text()
            gone = "if NEW" not in now if what in CASES and i < len(CASES) or what in ODD else "return a1(" in now.split("def b1")[-1] or "return b1(" in now
            wrong += gone and not may
            if "\nNEW = False" in "\n" + texts["a.py"] and "NEW = False" not in now:   # a framework may read it by name
                wrong += 1
                print("BAD  the line of the flag is gone:", what)
            print("BAD " if gone and not may else "ok  ", "gone" if gone else "kept", what, flush=True)
    print(f"{wrong} wrong")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()

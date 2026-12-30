"""Ways to change a flag that `tq debt --write` might not notice, as it takes away the code behind a flag that is always False.

    python docs/debt/check_flags.py

Needs TLC and Rattle as `tq debt` does ($TQ_TLA_JAR, ..)."""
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


def main():
    wrong = 0
    with tempfile.TemporaryDirectory() as top:
        for i, (what, (texts, may)) in enumerate(CASES.items()):
            folder = pathlib.Path(top, str(i))
            for name, text in texts.items():
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
                (folder / name).write_text(text)
            subprocess.run(["git", "init", "-q", folder], check=True)
            for given in (folder / "a.py", folder):   # the second finds nothing more if the first took the flag away
                subprocess.run([sys.executable, "-W", "ignore", "-m", "tq", "debt", given, "--write"], cwd=ROOT, stdout=subprocess.DEVNULL)
            gone = "if NEW" not in (folder / "a.py").read_text()
            wrong += gone and not may
            print("BAD " if gone and not may else "ok  ", "gone" if gone else "kept", what, flush=True)
    print(f"{wrong} flags taken away that may change")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()

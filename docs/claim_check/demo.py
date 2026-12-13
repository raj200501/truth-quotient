"""Claim Check demo: one agent-style "modernize helpers (no behavior change)" pull request.

Builds a throwaway git repository with a small package and one commit that rewrites six
helpers the way coding agents often do (replace a deprecated call, use a newer stdlib
function, add a cache), then runs `tq claim-check` on that commit exactly as a CI job
would.  All code here is written for the demo; nothing is downloaded.

  python docs/claim_check/demo.py            # writes docs/claim_check/output/
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from tq.claimcheck import cli  # noqa: E402

BEFORE = {
    "shop/__init__.py": "",
    "shop/timeutil.py": '''
        import datetime


        def to_utc_iso(ts: float) -> str:
            """ISO-8601 text for a Unix timestamp, in UTC."""
            return datetime.datetime.utcfromtimestamp(ts).isoformat()
        ''',
    "shop/batching.py": '''
        def chunk(ids: list[int], size: int) -> list[list[int]]:
            """Split ids into lists of at most size items."""
            if size < 1:
                raise ValueError("size must be positive")
            return [ids[i:i + size] for i in range(0, len(ids), size)]
        ''',
    "shop/client.py": '''
        def default_headers() -> dict:
            return {"Accept": "application/json", "User-Agent": "shop/2.3"}


        def request_headers(token: str) -> dict:
            headers = default_headers()
            headers["Authorization"] = "Bearer " + token
            return headers
        ''',
    "shop/stats.py": '''
        def mean(xs: list[float]) -> float:
            return sum(xs) / len(xs)
        ''',
    "shop/text.py": '''
        import re


        def slugify(title: str) -> str:
            return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        ''',
    "shop/inventory.py": '''
        def total_quantity(items: list[dict]) -> int:
            total = 0
            for item in items:
                total += item["qty"]
            return total
        ''',
}

AFTER = {
    "shop/timeutil.py": '''
        import datetime


        def to_utc_iso(ts: float) -> str:
            """ISO-8601 text for a Unix timestamp, in UTC."""
            return datetime.datetime.fromtimestamp(ts).isoformat()
        ''',
    "shop/batching.py": '''
        import itertools


        def chunk(ids: list[int], size: int) -> list[list[int]]:
            """Split ids into lists of at most size items."""
            if size < 1:
                raise ValueError("size must be positive")
            return list(itertools.batched(ids, size))
        ''',
    "shop/client.py": '''
        import functools


        @functools.lru_cache(maxsize=None)
        def default_headers() -> dict:
            return {"Accept": "application/json", "User-Agent": "shop/2.3"}


        def request_headers(token: str) -> dict:
            headers = default_headers()
            headers["Authorization"] = "Bearer " + token
            return headers
        ''',
    "shop/stats.py": '''
        import statistics


        def mean(xs: list[float]) -> float:
            return statistics.fmean(xs)
        ''',
    "shop/text.py": '''
        import re


        def slugify(title: str) -> str:
            return "-".join(word for word in re.split(r"\\W+", title.lower()) if word)
        ''',
    "shop/inventory.py": '''
        def total_quantity(items: list[dict]) -> int:
            return sum(item["qty"] for item in items)
        ''',
}

TITLE = "refactor: modernize helpers (no behavior change)"
BODY = """Modernizes a few helpers:

- replace deprecated `datetime.utcfromtimestamp` with `fromtimestamp`
- use `itertools.batched` for chunking
- cache `default_headers` (it is called on every request)
- use `statistics.fmean`, simplify `slugify` and `total_quantity`

No functional changes; all existing tests pass.
"""


def write(repo, files):
    for path, text in files.items():
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as handle:
            handle.write(textwrap.dedent(text).lstrip("\n"))


def git(repo, *args):
    subprocess.run(["git", "-C", repo, "-c", "user.name=demo", "-c", "user.email=demo@example.invalid", *args],
                   check=True, capture_output=True)


class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


def main():
    out = os.path.join(HERE, "output")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    repo = tempfile.mkdtemp(prefix="claimcheck-demo-")
    os.chmod(repo, 0o755)   # the sandboxed runs read the checkout as an unprivileged user
    try:
        git(repo, "init", "-q", "-b", "main")
        write(repo, BEFORE)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "shop helpers")
        write(repo, AFTER)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", TITLE, "-m", BODY)
        body_file = os.path.join(out, "pr_body.md")
        with open(body_file, "w") as handle:
            handle.write(BODY)
        for root, dirs, files in os.walk(repo):
            for name in dirs + files:
                os.chmod(os.path.join(root, name), 0o755 if name in dirs else 0o644)
        # Paths relative to the repository root, so that the saved output names no directory of this machine.
        os.chdir(ROOT)
        rel = os.path.relpath(out, ROOT)
        report = io.StringIO()
        with contextlib.redirect_stdout(Tee(sys.stdout, report)):
            status = cli.main(["--repo", repo, "--claim", TITLE, "--claim-body-file", body_file, "--require-claim",
                               "--markdown", os.path.join(rel, "comment.md"), "--json", os.path.join(rel, "results.json"),
                               "--repro-dir", os.path.join(rel, "repro"), "--repro-link", "output/repro/"])
        with open(os.path.join(out, "report.txt"), "w") as handle:
            handle.write(report.getvalue())
        print(f"\nexit status {status} (1: a tier-A counterexample was reproduced)")
        return status
    finally:
        shutil.rmtree(repo, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

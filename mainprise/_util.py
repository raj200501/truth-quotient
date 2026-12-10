"""Shared helpers: JSONL I/O, timestamps, canonical PR keys and reference extraction.

Reference extraction is how Mainprise stays metadata-only: a PR or commit body is scanned for references (PR numbers,
PR URLs, commit SHAs) and then dropped. Only the references are kept.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Iterable, Iterator

DAY = 86400.0

_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
_KEY = re.compile(r"^\s*([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)\s*$")
# owner/repo#123, https://github.com/owner/repo/pull/123 (or /issues/), bare #123, and 7-40 hex commit SHAs
_REF_FULL = re.compile(r"(?<![\w/.-])([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)\b")
_REF_URL = re.compile(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/(?:pull|pulls|issues)/(\d+)\b", re.I)
_REF_BARE = re.compile(r"(?<![\w/&])#(\d+)\b")
_REF_SHA = re.compile(r"(?<![\w])([0-9a-f]{7,40})(?![\w])")
_HAS_DIGIT_AND_LETTER = re.compile(r"(?=.*\d)(?=.*[a-f])")


def pr_key(repo: str, number) -> str:
    """Canonical PR key: lower-case owner/repo (no trailing '.git'), then #number. The holdout hashes exactly this
    string. `number` must be an int or a string of digits: 5.9 or True is an error, not #5 or #1.

    Naming rule: the repository name at the PR's lane-entry (merge) time, as recorded in the designation file, is the
    one that counts. A later rename or transfer does not change a recorded key; record the immutable repository id
    (`repo_id`) next to it so that a verifier can match renamed repositories."""
    if not isinstance(repo, str):
        raise ValueError(f"repo must be a string 'owner/name', got {repo!r}")
    repo = repo.strip().strip("/")
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if repo.count("/") != 1 or not all(_NAME.match(x) for x in repo.split("/")):
        raise ValueError(f"repo must be 'owner/name', got {repo!r}")
    if isinstance(number, bool) or not isinstance(number, (int, str)):
        raise ValueError(f"PR number must be an int or a digit string, got {number!r}")
    if isinstance(number, str):
        if not number.strip().isdigit():
            raise ValueError(f"PR number must be digits, got {number!r}")
        number = int(number.strip())
    if number <= 0:
        raise ValueError(f"PR number must be positive, got {number!r}")
    return f"{repo.lower()}#{number}"


def is_canonical_key(key) -> bool:
    """True iff `key` is exactly the canonical form of itself (so it hashes to the same u as the platform's PR)."""
    try:
        return isinstance(key, str) and pr_key(*parse_key(key)) == key
    except ValueError:
        return False


def parse_key(key: str) -> tuple[str, int]:
    m = _KEY.match(key)
    if not m:
        raise ValueError(f"not a PR key: {key!r}")
    return f"{m.group(1).lower()}/{m.group(2).lower()}", int(m.group(3))


def to_ts(x) -> float | None:
    """ISO 8601 string, epoch seconds or None -> epoch seconds (UTC) or None."""
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return None if x != x else float(x)          # NaN (missing in a data frame) -> None
    s = str(x).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_refs(text: str | None, repo: str) -> list[str]:
    """References in free text, normalised: PR keys ('owner/repo#N', bare '#N' resolved to `repo`) and commit SHAs
    ('sha:<hex>'). The text itself is not kept by any caller."""
    if not isinstance(text, str) or not text:
        return []
    out: list[str] = []
    seen = set()

    def add_key(r, n):
        try:
            add(pr_key(r, n))
        except ValueError:          # e.g. '#0' or a malformed name: not a reference
            pass

    def add(r):
        if r not in seen:
            seen.add(r)
            out.append(r)

    for m in _REF_URL.finditer(text):
        add_key(f"{m.group(1)}/{m.group(2)}", m.group(3))
    for m in _REF_FULL.finditer(text):
        add_key(f"{m.group(1)}/{m.group(2)}", m.group(3))
    for m in _REF_BARE.finditer(text):
        add_key(repo, m.group(1))
    for m in _REF_SHA.finditer(text):
        h = m.group(1)
        if _HAS_DIGIT_AND_LETTER.match(h):
            add("sha:" + h.lower())
    return out


def read_jsonl(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows: Iterable[dict]) -> int:
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True, default=_default) + "\n")
            n += 1
    return n


def iter_jsonl(path) -> Iterator[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def _default(o):
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
    except ImportError:  # pragma: no cover
        pass
    raise TypeError(f"not JSON serialisable: {type(o)}")

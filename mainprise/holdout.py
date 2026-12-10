"""Verifiable random holdout: which lane PRs go to a human audit.

Commit-reveal design
--------------------
1. Before a period starts, the organisation draws a secret 32-byte seed and publishes its commitment sha256(seed).
2. During the period, PR `owner/repo#N` is designated for a human audit iff
       u = int(HMAC-SHA256(seed, "owner/repo#N")) / 2**256  <  s
   where s is the PR's share (the period's share, or the probation share, see below).
3. After the period, the seed is revealed. Anyone can check sha256(seed) against the commitment and re-derive every
   designation. Nobody can choose which PRs are audited after seeing them: the seed is fixed before the PRs exist, and
   the PR key, not the PR's content, decides.

Shares, cap and probation
-------------------------
- Each period has its own share s_t (and normally its own seed and commitment).
- Probation: the first K lane PRs of a new deployment (a new agent product, or a new repository; both by default) are
  audited at a higher share max(s_t, s_probation). "First" is by lane-entry time (merge time), ties by PR key, counted
  over the whole input history, so the rule is deterministic and re-derivable.
- Cap: an optional maximum number of regular (non-probation) audits per period. If more regular PRs fall under s_t,
  the cap PRs with the smallest u are kept. Given the number kept, this is a simple random sample of the period's
  regular PRs, so the estimator uses the realised inclusion probability n_kept / N_regular (a Hajek weight).
  Probation PRs are never capped.

Mainprise never casts an approval and never gates a merge. The holdout only says which merged lane PRs a human audits.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass, field

from ._util import iso, pr_key, to_ts

TWO256 = float(2 ** 256)


# --------------------------------------------------------------------------------------------- commit / reveal
def new_seed() -> str:
    """A fresh 32-byte seed as hex (from the OS CSPRNG)."""
    return secrets.token_hex(32)


def _seed_bytes(seed_hex: str) -> bytes:
    try:
        b = bytes.fromhex(seed_hex.strip())
    except ValueError as e:
        raise ValueError("seed must be hex") from e
    if len(b) < 16:
        raise ValueError("seed must be at least 16 bytes (32 hex characters)")
    return b


def commitment(seed_hex: str) -> str:
    """The public commitment: sha256 of the seed bytes, as hex."""
    return hashlib.sha256(_seed_bytes(seed_hex)).hexdigest()


def verify_commitment(seed_hex: str, commitment_hex: str) -> bool:
    """True iff the revealed seed matches the published commitment."""
    try:
        c = commitment(seed_hex)
    except ValueError:
        return False
    return hmac.compare_digest(c, commitment_hex.strip().lower())


def uniform(seed_hex: str, key: str) -> float:
    """u = HMAC-SHA256(seed, key) / 2^256, in [0, 1). `key` must be the canonical PR key (see `pr_key`)."""
    d = hmac.new(_seed_bytes(seed_hex), key.encode("utf-8"), hashlib.sha256).digest()
    return int.from_bytes(d, "big") / TWO256


def is_designated(seed_hex: str, key: str, share: float) -> bool:
    return uniform(seed_hex, key) < share


# --------------------------------------------------------------------------------------------- schedule
@dataclass
class Period:
    id: str
    start: float
    end: float
    share: float
    commitment: str
    cap: int | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Period":
        s = float(d["share"])
        if not 0.0 <= s <= 1.0:
            raise ValueError(f"share must be in [0, 1], got {s}")
        cap = d.get("cap")
        return cls(id=str(d["id"]), start=to_ts(d["start"]), end=to_ts(d["end"]), share=s,
                   commitment=str(d.get("commitment", "")).lower(), cap=None if cap is None else int(cap))

    def to_dict(self) -> dict:
        return {"id": self.id, "start": iso(self.start), "end": iso(self.end), "share": self.share,
                "commitment": self.commitment, "cap": self.cap}


@dataclass
class Probation:
    k: int = 0                         # first K lane PRs of a new deployment are on probation (0 = off)
    share: float = 0.0                 # probation share (applied as max(s_t, share))
    by: tuple = ("agent", "repo")      # deployment keys: a PR is on probation if it is among the first K of ANY key
    established: dict = field(default_factory=dict)   # e.g. {"agent": ["Copilot"], "repo": ["org/app"]}: not new

    @classmethod
    def from_dict(cls, d: dict | None) -> "Probation":
        if not d:
            return cls()
        est = {k: {str(x).lower() for x in v} for k, v in (d.get("established") or {}).items()}
        return cls(k=int(d.get("k", 0)), share=float(d.get("share", 0.0)), by=tuple(d.get("by", ("agent", "repo"))),
                   established=est)


@dataclass
class Schedule:
    periods: list[Period]
    probation: Probation = field(default_factory=Probation)

    @classmethod
    def from_dict(cls, d: dict) -> "Schedule":
        ps = sorted((Period.from_dict(p) for p in d["periods"]), key=lambda p: p.start)
        for a, b in zip(ps, ps[1:]):
            if a.end > b.start:
                raise ValueError(f"periods {a.id} and {b.id} overlap")
        return cls(periods=ps, probation=Probation.from_dict(d.get("probation")))

    @classmethod
    def load(cls, path) -> "Schedule":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    def period_of(self, ts: float) -> Period | None:
        for p in self.periods:
            if p.start <= ts < p.end:
                return p
        return None


# --------------------------------------------------------------------------------------------- designation
def lane_time(pr: dict) -> float | None:
    """When the PR entered the lane: its merge time (an approval lane admits a PR when it merges)."""
    return to_ts(pr.get("merged_at") or pr.get("lane_at"))


def designate(prs: list[dict], schedule: Schedule, seeds: dict[str, str], require_commitment: bool = True) -> list[dict]:
    """Designate lane PRs for the human audit.

    prs: lane PRs (dicts with repo, number, merged_at; optional agent). seeds: period id -> revealed seed hex.
    Returns one row per lane PR that falls in a scheduled period, with u, share, stratum, designated and the inclusion
    probability the estimator uses. Raises ValueError if a seed does not match its period's commitment.
    """
    for p in schedule.periods:
        if p.id not in seeds:
            raise ValueError(f"no seed for period {p.id}")
        if require_commitment and not verify_commitment(seeds[p.id], p.commitment):
            raise ValueError(f"seed for period {p.id} does not match its published commitment")

    rows = []
    for pr in prs:
        t = lane_time(pr)
        if t is None:
            continue
        rows.append((t, pr_key(pr["repo"], pr["number"]), pr))
    rows.sort(key=lambda r: (r[0], r[1]))

    prob = schedule.probation
    seen: dict[tuple, int] = {}
    out = []
    for t, key, pr in rows:
        on_prob = False
        if prob.k > 0:
            for dim in prob.by:
                v = pr.get(dim) if dim != "repo" else key.split("#")[0]
                if v is None or str(v).lower() in prob.established.get(dim, ()):
                    continue
                c = seen.get((dim, v), 0)
                if c < prob.k:
                    on_prob = True
                seen[(dim, v)] = c + 1
        per = schedule.period_of(t)
        if per is None:
            continue
        share = max(per.share, prob.share) if on_prob else per.share
        u = uniform(seeds[per.id], key)
        out.append({"key": key, "period": per.id, "lane_at": iso(t), "agent": pr.get("agent"),
                    "stratum": "probation" if on_prob else "regular", "u": u, "share": share,
                    "provisional": u < share, "designated": u < share, "inclusion_prob": share})

    # cap on regular designations per period: keep the `cap` smallest u (a simple random sample given its size)
    for per in schedule.periods:
        if per.cap is None:
            continue
        reg = [r for r in out if r["period"] == per.id and r["stratum"] == "regular"]
        prov = sorted((r for r in reg if r["provisional"]), key=lambda r: r["u"])
        if len(prov) > per.cap:
            for r in prov[per.cap:]:
                r["designated"] = False
            eff = per.cap / len(reg)
            for r in reg:
                r["inclusion_prob"] = eff
                r["capped"] = True
    return out


def verify_designations(rows: list[dict], schedule: Schedule, seeds: dict[str, str]) -> list[str]:
    """Re-derive every designation from the revealed seeds; return a list of discrepancies (empty = verified)."""
    problems = []
    for p in schedule.periods:
        if not verify_commitment(seeds.get(p.id, ""), p.commitment):
            problems.append(f"period {p.id}: revealed seed does not match commitment {p.commitment}")
    if problems:
        return problems
    for r in rows:
        u = uniform(seeds[r["period"]], r["key"])
        if abs(u - r["u"]) > 1e-15:
            problems.append(f"{r['key']}: u differs ({r['u']} reported, {u} derived)")
        if (u < r["share"]) != bool(r["provisional"]):
            problems.append(f"{r['key']}: designation differs from u < share")
    for p in schedule.periods:
        reg = [r for r in rows if r["period"] == p.id and r["stratum"] == "regular"]
        prov = sorted((r for r in reg if r["provisional"]), key=lambda r: r["u"])
        keep = {r["key"] for r in (prov if p.cap is None or len(prov) <= p.cap else prov[:p.cap])}
        for r in reg:
            if bool(r["designated"]) != (r["key"] in keep):
                problems.append(f"{r['key']}: designation differs from the period's cap rule")
    for r in rows:
        if r["stratum"] == "probation" and bool(r["designated"]) != bool(r["provisional"]):
            problems.append(f"{r['key']}: probation designation differs from u < share")
    return problems


def realised_share(rows: list[dict]) -> float:
    return sum(r["designated"] for r in rows) / len(rows) if rows else 0.0

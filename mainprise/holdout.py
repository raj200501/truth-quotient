"""Verifiable random holdout: which lane PRs go to a human audit.

Commit-reveal design
--------------------
1. Before a period starts, a seed holder draws a secret seed of exactly 32 bytes. Two values are published: the seed
   commitment sha256(seed), and the period's configuration hash, which binds the period id, its start and end, its
   share, its cap, the probation rule (k, share, deployment keys, the list of established deployments), the lane
   definition (the lane rule and the AI reviewer list), the seed commitment and the optional public beacon round (see
   `config_hash`). The configuration cannot be changed after the PRs are seen.
2. PR `owner/repo#N` is designated for a human audit iff
       u = int(HMAC-SHA256(seed, "owner/repo#N")) / 2**256  <  s
   where s is the PR's share (the period's share, or the probation share, see below). If the period names a public
   beacon round, the HMAC key is HMAC-SHA256(seed, "mainprise-beacon\n" + beacon value) instead of the seed, so nobody,
   the seed holder included, knows any designation before the beacon value is published (after the period ends).
3. After the period, the seed is revealed. Anyone can check sha256(seed) and the configuration hash against the
   published values and re-derive every designation (`verify_designations`).

What this does and does not stop
--------------------------------
- It stops choosing audited PRs after the fact: the seed and the configuration are fixed before the PRs exist, and the
  canonical PR key, not the PR's content, decides.
- It does NOT stop a seed holder who also controls the lane from knowing designations in advance (and, say, delaying a
  merge into another period) unless the period uses a public beacon or the seed is held by the auditor, not by the
  audited organisation.
- Lane membership and merge times are self-reported unless the verifier enumerates the lane from the platform
  (`verify_designations(..., prs=...)`). Omitted PRs are only detectable that way. A digest of the lane list written
  by the organisation after the period would prove nothing about omissions, so none is used.
- Seeds are exactly 32 bytes. HMAC pads shorter keys with zero bytes, so a seed S and S followed by zero bytes would
  be different seeds with different commitments but the same designations; a fixed length rules that out.

Shares, cap and probation
-------------------------
- Each period has its own share s_t and its own seed. A seed may not be reused across periods. A share of 0 pauses
  the audit for that period: its lane PRs are counted, never designated, and the report says they are not covered.
- Probation: the first K lane PRs of a new deployment (a new agent product, or a new repository; both by default) are
  audited at a higher share max(s_t, s_probation). "First" is by lane-entry time (merge time), ties by PR key, counted
  over the lane PRs of the scheduled periods only (PRs before the first period do not count; deployments that predate
  the schedule belong in the committed `established` list). Deployment names are compared case-insensitively.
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

from ._util import is_canonical_key, iso, parse_key, pr_key, to_ts

TWO256 = float(2 ** 256)


# --------------------------------------------------------------------------------------------- commit / reveal
def new_seed() -> str:
    """A fresh 32-byte seed as hex (from the OS CSPRNG)."""
    return secrets.token_hex(32)


SEED_BYTES = 32


def _seed_bytes(seed_hex: str) -> bytes:
    """Seed hex -> bytes. Exactly 32 bytes: HMAC-SHA256 zero-pads shorter keys (and hashes longer ones), so with a
    free length two different seeds could give the same designations."""
    try:
        b = bytes.fromhex(str(seed_hex).strip())
    except ValueError as e:
        raise ValueError("seed must be hex") from e
    if len(b) != SEED_BYTES:
        raise ValueError(f"seed must be exactly {SEED_BYTES} bytes ({2 * SEED_BYTES} hex characters), got {len(b)}")
    return b


def commitment(seed_hex: str) -> str:
    """The public seed commitment: sha256 of the seed bytes, as hex."""
    return hashlib.sha256(_seed_bytes(seed_hex)).hexdigest()


def verify_commitment(seed_hex: str, commitment_hex: str) -> bool:
    """True iff the revealed seed matches the published commitment."""
    try:
        c = commitment(seed_hex)
    except ValueError:
        return False
    return hmac.compare_digest(c, str(commitment_hex).strip().lower())


def _hmac_key(seed_hex: str, beacon: str | None = None) -> bytes:
    k = _seed_bytes(seed_hex)
    if beacon is not None:
        k = hmac.new(k, b"mainprise-beacon\n" + str(beacon).strip().encode("utf-8"), hashlib.sha256).digest()
    return k


def uniform(seed_hex: str, key: str, beacon: str | None = None) -> float:
    """u = HMAC-SHA256(seed, key) / 2^256, in [0, 1). `key` must be the canonical PR key (see `pr_key`). With a beacon
    value, the HMAC key is HMAC-SHA256(seed, "mainprise-beacon\n" + beacon)."""
    d = hmac.new(_hmac_key(seed_hex, beacon), key.encode("utf-8"), hashlib.sha256).digest()
    return int.from_bytes(d, "big") / TWO256


def is_designated(seed_hex: str, key: str, share: float, beacon: str | None = None) -> bool:
    return uniform(seed_hex, key, beacon) < share


# --------------------------------------------------------------------------------------------- schedule
def _norm(v) -> str:
    return str(v).strip().lower()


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
        est = {str(k): {_norm(x) for x in v} for k, v in (d.get("established") or {}).items()}
        share = float(d.get("share", 0.0))
        if not 0.0 <= share <= 1.0:
            raise ValueError(f"probation share must be in [0, 1], got {share}")
        return cls(k=int(d.get("k", 0)), share=share, by=tuple(d.get("by", ("agent", "repo"))), established=est)

    def canonical(self) -> dict:
        return {"k": self.k, "share": self.share, "by": sorted(self.by),
                "established": {k: sorted(v) for k, v in sorted(self.established.items()) if v}}


LANE_RULES = ("ai_only_approved", "no_human_approval")


@dataclass
class LaneDef:
    """Which merged PRs are in the lane. rule None: every merged PR in the PR list (or its explicit `lane` field).
    rule 'ai_only_approved' / 'no_human_approval': inferred from review states with the AI reviewer list
    (ledger.in_lane). Committed in every period's configuration hash, so neither can be chosen after the period."""
    rule: str | None = None
    ai_reviewers: tuple = ()           # lower case, sorted; only used with a rule

    @classmethod
    def from_dict(cls, d: dict | None) -> "LaneDef":
        if not d:
            return cls()
        rule = d.get("rule") or None
        if rule is not None and rule not in LANE_RULES:
            raise ValueError(f"lane rule must be one of {LANE_RULES} or null, got {rule!r}")
        ai = d.get("ai_reviewers")
        if rule is not None and ai is None:
            from .ledger import DEFAULT_AI_REVIEWERS      # the default list, written out so the hash binds its content
            ai = DEFAULT_AI_REVIEWERS
        return cls(rule=rule, ai_reviewers=tuple(sorted({_norm(x) for x in (ai or ()) if _norm(x)})))

    def canonical(self) -> dict | None:
        if self.rule is None:
            return None
        return {"rule": self.rule, "ai_reviewers": list(self.ai_reviewers)}

    def ai_sha256(self) -> str:
        return hashlib.sha256("\n".join(self.ai_reviewers).encode("utf-8")).hexdigest()


@dataclass
class Period:
    id: str
    start: float
    end: float
    share: float
    commitment: str
    cap: int | None = None
    beacon: str | None = None          # public beacon round named before the period (e.g. "drand:quicknet:round 1234")
    config_hash: str | None = None     # published with the commitment; see config_hash()

    @classmethod
    def from_dict(cls, d: dict) -> "Period":
        s = float(d["share"])
        if not 0.0 <= s <= 1.0:
            raise ValueError(f"share must be in [0, 1], got {s}")
        cap = d.get("cap")
        start, end = to_ts(d["start"]), to_ts(d["end"])
        if start is None or end is None or not start < end:
            raise ValueError(f"period {d.get('id')}: start must be before end")
        return cls(id=str(d["id"]), start=start, end=end, share=s,
                   commitment=str(d.get("commitment") or "").strip().lower(), cap=None if cap is None else int(cap),
                   beacon=d.get("beacon") or None,
                   config_hash=(str(d["config_hash"]).strip().lower() if d.get("config_hash") else None))

    def to_dict(self) -> dict:
        return {"id": self.id, "start": iso(self.start), "end": iso(self.end), "share": self.share,
                "commitment": self.commitment, "cap": self.cap, "beacon": self.beacon, "config_hash": self.config_hash}


def config_hash(period: Period, probation: "Probation", lane: "LaneDef | None" = None) -> str:
    """sha256 of the canonical JSON of everything that decides a designation in this period except the seed itself:
    id, start, end, share, cap, the seed commitment, the beacon round, the probation rule and the lane definition (lane
    rule and AI reviewer list). Publish it with the seed commitment before the period starts."""
    obj = {"v": 2, "id": period.id, "start": iso(period.start), "end": iso(period.end), "share": float(period.share),
           "cap": period.cap, "seed_commitment": period.commitment, "beacon": period.beacon,
           "probation": probation.canonical(), "lane": (lane or LaneDef()).canonical()}
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass
class Schedule:
    periods: list[Period]
    probation: Probation = field(default_factory=Probation)
    lane: LaneDef = field(default_factory=LaneDef)

    @classmethod
    def from_dict(cls, d: dict) -> "Schedule":
        """Load a schedule. Raises ValueError on overlapping periods, a repeated period id, a seed commitment used for
        more than one period (seed reuse), or a stored config_hash that does not match the configuration."""
        ps = sorted((Period.from_dict(p) for p in d["periods"]), key=lambda p: p.start)
        for a, b in zip(ps, ps[1:]):
            if a.end > b.start:
                raise ValueError(f"periods {a.id} and {b.id} overlap")
        ids = [p.id for p in ps]
        if len(set(ids)) != len(ids):
            raise ValueError("period ids must be unique")
        cs = [p.commitment for p in ps if p.commitment]
        if len(set(cs)) != len(cs):
            raise ValueError("the same seed commitment appears in two periods: a seed may not be reused")
        sch = cls(periods=ps, probation=Probation.from_dict(d.get("probation")), lane=LaneDef.from_dict(d.get("lane")))
        for p in ps:
            if p.config_hash and p.config_hash != sch.hash_of(p):
                raise ValueError(f"period {p.id}: the schedule does not match its published configuration hash")
        return sch

    @classmethod
    def load(cls, path) -> "Schedule":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    def to_dict(self) -> dict:
        pr = self.probation
        return {"periods": [p.to_dict() for p in self.periods],
                "probation": {"k": pr.k, "share": pr.share, "by": list(pr.by),
                              "established": {k: sorted(v) for k, v in pr.established.items()}},
                "lane": self.lane.canonical()}

    def hash_of(self, p: Period) -> str:
        """The configuration hash of period `p` under this schedule's probation rule and lane definition."""
        return config_hash(p, self.probation, self.lane)

    def seal(self) -> "Schedule":
        """Fill in every period's config_hash (after its commitment is set)."""
        for p in self.periods:
            p.config_hash = self.hash_of(p)
        return self

    def period_of(self, ts: float) -> Period | None:
        for p in self.periods:
            if p.start <= ts < p.end:
                return p
        return None


def seal_dict(d: dict) -> dict:
    """Schedule dict -> the same dict with each period's config_hash filled in (validates it first)."""
    sch = Schedule.from_dict({**d, "periods": [{**p, "config_hash": None} for p in d["periods"]]}).seal()
    hashes = {p.id: p.config_hash for p in sch.periods}
    return {**d, "periods": [{**p, "config_hash": hashes[str(p["id"])]} for p in d["periods"]]}


# --------------------------------------------------------------------------------------------- designation
def lane_time(pr: dict) -> float | None:
    """When the PR entered the lane: its merge time (an approval lane admits a PR when it merges)."""
    return to_ts(pr.get("merged_at") or pr.get("lane_at"))


def _check_seeds(schedule: Schedule, seeds: dict, beacons: dict | None, require_commitment: bool):
    beacons = beacons or {}
    for p in schedule.periods:
        if p.id not in seeds:
            raise ValueError(f"no seed for period {p.id}")
        if require_commitment and not verify_commitment(seeds[p.id], p.commitment):
            raise ValueError(f"seed for period {p.id} does not match its published commitment")
        if p.beacon and p.id not in beacons:
            raise ValueError(f"period {p.id} names beacon {p.beacon!r}; its published value is needed")
    sb = [_seed_bytes(seeds[p.id]) for p in schedule.periods]
    if len(set(sb)) != len(sb):
        raise ValueError("the same seed is used for two periods: a seed may not be reused")


def designate(prs: list[dict], schedule: Schedule, seeds: dict[str, str], require_commitment: bool = True,
              beacons: dict[str, str] | None = None, require_config_hash: bool = False) -> list[dict]:
    """Designate lane PRs for the human audit.

    prs: lane PRs (dicts with repo, number, merged_at or lane_at; optional agent, repo_id). seeds: period id -> seed
    hex. beacons: period id -> published beacon value, for periods that name one. Returns one row per lane PR that
    falls in a scheduled period, with u, share, stratum, designated and the inclusion probability the estimator uses.
    Raises ValueError if a seed does not match its commitment, a seed is reused, or a PR appears twice; with
    `require_config_hash`, also if a period has no committed configuration hash.
    """
    _check_seeds(schedule, seeds, beacons, require_commitment)
    if require_config_hash:
        for p in schedule.periods:
            if not p.config_hash:
                raise ValueError(f"period {p.id} has no configuration hash: run commit-seed for it (its share, cap "
                                 "and probation rule must be committed before the period)")
    beacons = beacons or {}
    rows = []
    seen_keys = set()
    for pr in prs:
        t = lane_time(pr)
        if t is None:
            continue
        key = pr_key(pr["repo"], pr["number"])
        if key in seen_keys:
            raise ValueError(f"PR {key} appears more than once in the lane PR list")
        seen_keys.add(key)
        per = schedule.period_of(t)
        if per is None:                  # outside every scheduled period: not designated, not counted for probation
            continue
        rows.append((t, key, pr, per))
    rows.sort(key=lambda r: (r[0], r[1]))

    prob = schedule.probation
    seen: dict[tuple, int] = {}
    out = []
    for t, key, pr, per in rows:
        on_prob = False
        if prob.k > 0:
            for dim in prob.by:
                v = pr.get(dim) if dim != "repo" else key.split("#")[0]
                if v is None or _norm(v) == "":
                    continue
                v = _norm(v)
                if v in prob.established.get(dim, ()):
                    continue
                c = seen.get((dim, v), 0)
                if c < prob.k:
                    on_prob = True
                seen[(dim, v)] = c + 1
        share = max(per.share, prob.share) if on_prob else per.share
        u = uniform(seeds[per.id], key, beacons.get(per.id) if per.beacon else None)
        row = {"key": key, "period": per.id, "lane_at": iso(t), "agent": pr.get("agent"),
               "stratum": "probation" if on_prob else "regular", "u": u, "share": share,
               "provisional": u < share, "designated": u < share, "inclusion_prob": share}
        if pr.get("repo_id") is not None:
            row["repo_id"] = pr["repo_id"]
        out.append(row)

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


_FIELDS = ("period", "lane_at", "stratum", "share", "u", "provisional", "designated", "inclusion_prob", "capped")


def rename_map(rows: list[dict], prs: list[dict]) -> tuple[dict, list[str]]:
    """Match renamed or transferred repositories by their immutable repository id. rows: the designation file (keys
    use the repository name at merge time, with `repo_id`); prs: the verifier's lane PR list (current names, with
    `repo_id`). Returns ({current name: name recorded in the file}, problems). A repo_id recorded under two names is a
    problem. The caller should check that each listed rename is real (the old name redirects to the repository)."""
    names: dict = {}
    for r in rows:
        if r.get("repo_id") is None or not _parses(r.get("key")):
            continue
        names.setdefault(str(r["repo_id"]), set()).add(parse_key(r["key"])[0])
    problems = [f"repo_id {rid}: recorded under several names in the designation file: {', '.join(sorted(v))}"
                for rid, v in sorted(names.items()) if len(v) > 1]
    renames = {}
    for p in prs:
        rid = p.get("repo_id")
        if rid is None or str(rid) not in names or len(names[str(rid)]) != 1:
            continue
        recorded = next(iter(names[str(rid)]))
        current = pr_key(p["repo"], 1).split("#")[0]
        if current != recorded:
            renames[current] = recorded
    return renames, problems


def verify_designations(rows: list[dict], schedule: Schedule, seeds: dict[str, str], *, prs: list[dict] | None = None,
                        beacons: dict[str, str] | None = None, published: dict[str, str] | None = None,
                        require_config_hash: bool = True, info: dict | None = None) -> list[str]:
    """Re-derive every designation from the schedule and the revealed seeds; return the discrepancies (empty =
    verified).

    The designation file is not trusted: every row's period, stratum, share, u, designation and inclusion probability
    is recomputed with `designate` and compared field by field. Keys must be canonical and unique, and lane_at must
    fall inside the stated period.
    prs: the lane PR list as the verifier enumerated it (ideally from the platform, not from the audited
    organisation). Without it the re-derivation trusts the file's lane membership, lane times and agents, so omitted
    PRs cannot be detected.
    Lane PRs are matched to the designation file's keys by `repo_id` when both carry it, so a repository renamed
    after the period still verifies; the renames are listed in `info["renamed"]`. A lane PR merged in a gap between
    scheduled periods is a problem (a period may have been removed from the schedule).
    published: period id -> configuration hash as published before the period. Without it the stored config_hash is
    checked against the schedule only. With it, the schedule must hold exactly the published periods.
    info: optional dict, filled with {"renamed": {current name: recorded name}}.
    """
    problems = []
    if published is not None:
        ids = {p.id for p in schedule.periods}
        for pid in sorted(set(map(str, published)) - ids):
            problems.append(f"period {pid}: has a published configuration hash but is not in the schedule (a period "
                            "may have been removed)")
    for p in schedule.periods:
        if not verify_commitment(seeds.get(p.id, ""), p.commitment):
            problems.append(f"period {p.id}: revealed seed does not match commitment {p.commitment}")
        want = schedule.hash_of(p)
        if p.config_hash is None:
            if require_config_hash:
                problems.append(f"period {p.id}: no configuration hash, so its share, cap and probation rule were "
                                "not committed")
        elif p.config_hash != want:
            problems.append(f"period {p.id}: configuration does not match its configuration hash")
        if published is not None:
            if p.id not in published:
                problems.append(f"period {p.id}: no published configuration hash supplied")
            elif str(published[p.id]).strip().lower() != want:
                problems.append(f"period {p.id}: configuration differs from the published configuration hash")
    if problems:
        return problems
    try:
        _check_seeds(schedule, seeds, beacons, True)
    except ValueError as e:
        return [str(e)]

    by_key = {}
    for r in rows:
        k = r.get("key")
        if not is_canonical_key(k):
            problems.append(f"{k!r}: not a canonical PR key (expected {pr_key(*parse_key(k)) if _parses(k) else '?'})")
            continue
        if k in by_key:
            problems.append(f"{k}: listed more than once")
            continue
        by_key[k] = r
        per = next((p for p in schedule.periods if p.id == r.get("period")), None)
        t = to_ts(r.get("lane_at"))
        if per is None:
            problems.append(f"{k}: period {r.get('period')!r} is not in the schedule")
        elif t is None or not per.start <= t < per.end:
            problems.append(f"{k}: lane time {r.get('lane_at')} is outside its period {per.id}")
    if problems:
        return problems

    if prs is None:
        source = []
        for r in by_key.values():
            repo, num = parse_key(r["key"])
            source.append({"repo": repo, "number": num, "lane_at": r["lane_at"], "agent": r.get("agent")})
    else:
        renames, rp = rename_map(rows, prs)
        if rp:
            return rp
        if info is not None:
            info["renamed"] = dict(sorted(renames.items()))
        source = []
        for p in prs:
            cur = pr_key(p["repo"], p["number"]).split("#")[0]
            source.append(dict(p, repo=renames[cur]) if cur in renames else p)
        first = schedule.periods[0].start if schedule.periods else 0.0
        last = schedule.periods[-1].end if schedule.periods else 0.0
        for p in source:
            t = lane_time(p)
            if t is not None and first <= t < last and schedule.period_of(t) is None:
                problems.append(f"{pr_key(p['repo'], p['number'])}: lane PR merged at {iso(t)}, in a gap between "
                                "scheduled periods (a period may have been removed from the schedule)")
        if problems:
            return problems
    try:
        expected = {r["key"]: r for r in designate(source, schedule, seeds, beacons=beacons)}
    except ValueError as e:
        return [f"lane PR list: {e}"]
    for k in sorted(set(expected) - set(by_key)):
        problems.append(f"{k}: lane PR missing from the designation file"
                        + (" (it would have been designated)" if expected[k]["designated"] else ""))
    for k in sorted(set(by_key) - set(expected)):
        problems.append(f"{k}: in the designation file but not in the lane PR list")
    for k in sorted(set(by_key) & set(expected)):
        got, exp = by_key[k], expected[k]
        for f in _FIELDS:
            a, b = got.get(f), exp.get(f)
            if f == "capped":
                ok = bool(a) == bool(b)
                b = bool(b)
            elif isinstance(b, float):
                ok = isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= 1e-12
            elif f == "lane_at":
                ok = to_ts(a) == to_ts(b)
            else:
                ok = (bool(a) == b) if isinstance(b, bool) else (a == b)
            if not ok:
                problems.append(f"{k}: {f} is {a!r} in the file, {b!r} re-derived")
        if prs is not None and _norm(got.get("agent") or "") != _norm(exp.get("agent") or ""):
            problems.append(f"{k}: agent is {got.get('agent')!r} in the file, {exp.get('agent')!r} in the lane list")
        if (prs is not None and got.get("repo_id") is not None and exp.get("repo_id") is not None
                and str(got["repo_id"]) != str(exp["repo_id"])):
            problems.append(f"{k}: repo_id is {got['repo_id']!r} in the file, {exp['repo_id']!r} in the lane list")
    return problems


def _parses(k) -> bool:
    try:
        parse_key(k)
        return True
    except (ValueError, TypeError):
        return False


def realised_share(rows: list[dict]) -> float:
    return sum(r["designated"] for r in rows) / len(rows) if rows else 0.0

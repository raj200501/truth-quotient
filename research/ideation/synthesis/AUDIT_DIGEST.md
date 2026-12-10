# Round-1 audit digest

**Status (2026-12-10): historical.** Written 2026-12-09 under the old working name Truth Quotient and an earlier
thesis; the proposal names are discarded and several figures were later corrected (see [`../README.md`](../README.md)).
Current numbers: [`research/RESULTS.md`](../../RESULTS.md). Current thesis: [`research/thesis/`](../../thesis/).

*Synthesis of the 40 round-1 audits (8 proposals × 5 lenses) and the two E5 audits. 2026-12-09. Numbers are quoted
as the audits write them. When written, nothing in the proposals, audits, RESULTS.md or README was changed; the
proposals later gained dated status banners and inline correction brackets (2026-12-10).*

*Role-play: every lens (gp, seed, dd, buyer, inc) was written by an AI agent in this program. None is the view of a
real investor, buyer or company, and no investor or buyer was interviewed.*

**Sources**
- Proposals: `research/ideation/round1/<proposal>.md`.
- Audits: `research/ideation/round1/audits/<proposal>__<lens>.md`. Verdicts and scores come from the JSON block at the
  end of each audit.
- E5 audits: `research/studies/E_agent_prs_in_the_wild/audits/E5_replication.md` (**E5rep**) and `E5_skeptic.md`
  (**E5sk**).
- Status checks ("still present" / "corrected") are against `research/RESULTS.md` and `README.md` at d4a0cf4
  (22:49). Line numbers refer to those versions. RESULTS.md was rewritten after that (8c852a7, 23:20: E1, E3 and E5
  reruns), and the text cited in A1, A9, A11, A12, A13 and A14 has since changed, so re-check those statuses.
  README.md is unchanged.

**Reference codes.** `cf.gp` means `research/ideation/round1/audits/coding_fleet__gp.md`. Lenses: `.gp`, `.seed`,
`.dd`, `.buyer`, `.inc` (= `__incumbent.md`).

| Code | Proposal file | What it pitches |
|---|---|---|
| cf | `coding_fleet.md` | Afterdone: outcome-linked review allocation for multi-agent engineering orgs |
| con | `contrarian.md` | Holdout: sealed acceptance tests for agent work |
| feb | `friend_evidence_budget.md` | Evidence budgets for agent release claims (indexes `research/studies/rare_event_assurance/`) |
| fsc | `friend_shortcut_certification.md` | Lean-checked shortcut certification (indexes `research/studies/shortcut_certification/`) |
| ins | `insurer_first.md` | Afterproof: experience rating for AI agent deployments |
| lab | `lab_data.md` | Greenfail: outcome-labeled "done" data for agent labs |
| os | `open_standard.md` | Counterfoil: open agent receipts and per-deployment track records |
| ov | `outcome_verification.md` | Afterproof: independent verification for AI agents priced per outcome |

**Lenses.** gp: a GP whose fund holds an eval/observability company and an RL-environment/data company. seed: seed
investor. dd: technical due diligence with read-only reruns. buyer: Head of Developer Platform (600 engineers, ~200
repos, ~2,000 agent PRs a month, already paying for an AI reviewer and an analytics tool), except lab.buyer (the
lead of a lab's coding-agent RL-environment team) and ov.buyer (VP of Support Operations, ~150k Fin outcomes a month).
inc: an incumbent product lead told to neutralize the startup.

**Timing.** 9 audit files are stamped 03:17–03:33 (con.gp, con.seed, con.dd, con.buyer, cf.gp, feb.seed, lab.gp,
lab.seed, os.gp) and 31 are stamped 21:32–22:05. All of them predate the RESULTS.md corrections (e2de4c4 22:05,
ea13753 22:14, 20c5bb7 22:20, and 8c5d0f3 22:46, which withdrew "reliability is local" after the E4 skeptic audit) and
the README fix (bcc95a2 22:06). The ov audits cite Study F's INTERIM numbers.

**Later evidence the audits did not see.** A blind check of 270 failure-flagged comments (commit d6dbca5,
`research/studies/E_agent_prs_in_the_wild/results/label_blind_check.json`, 90 per class) found:
- Comments posted by the PR's own account: 73% AI- or automation-written, 17% report a problem with the PR.
- Comments addressed to an agent: 93% human-written, 86% report a problem.
- Other (third-party) comments: 52% report a problem.

A label that drops the PR's own account but keeps agent-addressed comments is about 67% genuine, against 50% for the
original label. This bears on F5, R3 and A16, where several audits treated agent-addressed comments as contamination.

---

## 1. Verdicts and scores

Scores are out of 10. Total is out of 60.

| Proposal | Lens | Verdict | Wedge | Moat | Novelty | Evidence | Founder fit | Fundability | Total |
|---|---|---|---|---|---|---|---|---|---|
| coding_fleet | gp | PASS | 4 | 2 | 2 | 4 | 6 | 3 | 21 |
| coding_fleet | seed | PASS | 4 | 2 | 3 | 4 | 5 | 3 | 21 |
| coding_fleet | dd | PASS | 4 | 2 | 2 | 4 | 5 | 3 | 20 |
| coding_fleet | buyer | PASS | 4 | 2 | 2 | 4 | 5 | 3 | 20 |
| coding_fleet | incumbent | PASS | 3 | 2 | 2 | 4 | 5 | 3 | 19 |
| **coding_fleet** | **mean** | **5 PASS** | **3.8** | **2.0** | **2.2** | **4.0** | **5.2** | **3.0** | **20.2** |
| contrarian | gp | PASS | 6 | 2 | 3 | 4 | 6 | 3 | 24 |
| contrarian | seed | PASS | 5 | 2 | 4 | 4 | 6 | 3 | 24 |
| contrarian | dd | PASS | 4 | 2 | 3 | 3 | 5 | 2 | 19 |
| contrarian | buyer | MAYBE | 5 | 2 | 4 | 3 | 6 | 4 | 24 |
| contrarian | incumbent | PASS | 4 | 2 | 3 | 4 | 5 | 3 | 21 |
| **contrarian** | **mean** | **4 PASS, 1 MAYBE** | **4.8** | **2.0** | **3.4** | **3.6** | **5.6** | **3.0** | **22.4** |
| friend_evidence_budget | gp | PASS | 3 | 2 | 2 | 3 | 5 | 2 | 17 |
| friend_evidence_budget | seed | PASS | 3 | 2 | 2 | 3 | 5 | 2 | 17 |
| friend_evidence_budget | dd | PASS | 3 | 2 | 3 | 3 | 5 | 2 | 18 |
| friend_evidence_budget | buyer | MAYBE | 3 | 2 | 3 | 3 | 5 | 3 | 19 |
| friend_evidence_budget | incumbent | PASS | 3 | 2 | 2 | 3 | 5 | 2 | 17 |
| **friend_evidence_budget** | **mean** | **4 PASS, 1 MAYBE** | **3.0** | **2.0** | **2.4** | **3.0** | **5.0** | **2.2** | **17.6** |
| friend_shortcut_certification | gp | PASS | 2 | 2 | 2 | 3 | 4 | 2 | 15 |
| friend_shortcut_certification | seed | PASS | 2 | 2 | 2 | 3 | 3 | 2 | 14 |
| friend_shortcut_certification | dd | PASS | 2 | 2 | 2 | 3 | 4 | 2 | 15 |
| friend_shortcut_certification | buyer | PASS | 2 | 2 | 2 | 3 | 3 | 2 | 14 |
| friend_shortcut_certification | incumbent | PASS | 2 | 2 | 2 | 3 | 3 | 2 | 14 |
| **friend_shortcut_certification** | **mean** | **5 PASS** | **2.0** | **2.0** | **2.0** | **3.0** | **3.4** | **2.0** | **14.4** |
| insurer_first | gp | PASS | 3 | 2 | 3 | 4 | 4 | 3 | 19 |
| insurer_first | seed | MAYBE | 5 | 3 | 4 | 5 | 5 | 4 | 26 |
| insurer_first | dd | PASS | 3 | 2 | 4 | 4 | 5 | 3 | 21 |
| insurer_first | buyer | PASS | 4 | 2 | 3 | 4 | 4 | 3 | 20 |
| insurer_first | incumbent | PASS | 3 | 2 | 3 | 4 | 4 | 3 | 19 |
| **insurer_first** | **mean** | **4 PASS, 1 MAYBE** | **3.6** | **2.2** | **3.4** | **4.2** | **4.4** | **3.2** | **21.0** |
| lab_data | gp | PASS | 4 | 2 | 2 | 3 | 4 | 3 | 18 |
| lab_data | seed | PASS | 4 | 2 | 3 | 4 | 4 | 3 | 20 |
| lab_data | dd | PASS | 3 | 2 | 2 | 3 | 4 | 2 | 16 |
| lab_data | buyer | PASS | 4 | 2 | 3 | 4 | 4 | 3 | 20 |
| lab_data | incumbent | PASS | 3 | 2 | 2 | 3 | 4 | 2 | 16 |
| **lab_data** | **mean** | **5 PASS** | **3.6** | **2.0** | **2.4** | **3.4** | **4.0** | **2.6** | **18.0** |
| open_standard | gp | PASS | 4 | 2 | 3 | 5 | 5 | 3 | 22 |
| open_standard | seed | PASS | 3 | 2 | 3 | 4 | 5 | 3 | 20 |
| open_standard | dd | PASS | 3 | 2 | 3 | 3 | 5 | 2 | 18 |
| open_standard | buyer | PASS | 3 | 2 | 4 | 4 | 5 | 3 | 21 |
| open_standard | incumbent | PASS | 3 | 2 | 3 | 4 | 5 | 2 | 19 |
| **open_standard** | **mean** | **5 PASS** | **3.2** | **2.0** | **3.2** | **4.0** | **5.0** | **2.6** | **20.0** |
| outcome_verification | gp | PASS | 5 | 2 | 3 | 3 | 4 | 3 | 20 |
| outcome_verification | seed | MAYBE | 5 | 3 | 5 | 3 | 4 | 4 | 24 |
| outcome_verification | dd | PASS | 6 | 2 | 4 | 2 | 3 | 3 | 20 |
| outcome_verification | buyer | PASS | 5 | 2 | 3 | 3 | 4 | 3 | 20 |
| outcome_verification | incumbent | PASS | 5 | 3 | 6 | 3 | 4 | 4 | 25 |
| **outcome_verification** | **mean** | **4 PASS, 1 MAYBE** | **5.2** | **2.4** | **4.2** | **2.8** | **3.8** | **3.4** | **21.8** |
| **All 40 audits** | **mean** | **36 PASS, 4 MAYBE, 0 INVEST** | **3.65** | **2.08** | **2.90** | **3.50** | **4.55** | **2.75** | **19.4** |

Reading the table:
- **Rank by mean total:** contrarian 22.4, outcome_verification 21.8, insurer_first 21.0, coding_fleet 20.2,
  open_standard 20.0, lab_data 18.0, friend_evidence_budget 17.6, friend_shortcut_certification 14.4.
- **Rank by mean fundability:** outcome_verification 3.4, insurer_first 3.2, coding_fleet 3.0, contrarian 3.0,
  lab_data 2.6, open_standard 2.6, friend_evidence_budget 2.2, friend_shortcut_certification 2.0.
- **Moat is the one score every lens agrees on:** 37 of 40 audits give 2/10. The three 3s are ins.seed, ov.seed and
  ov.inc. No audit gives a moat above 3.
- **Evidence** is highest for insurer_first (4.2) and lowest for outcome_verification (2.8; ov.dd gives 2). Founder fit
  is the highest-scoring dimension overall (4.55).
- **The four MAYBEs are all conditional.**
  - con.buyer: "MAYBE with conditions. I'd run the free retrospective audit in my CI next month, and I'd pay for a
    shadow pilot only after H1b and H2 clear. I won't sign an annual contract in Q1 2027".
  - feb.buyer: "I would take a $15k, 60-day, self-hosted shadow pilot of one component: random sentinel audits and
    drift reports on the agent PRs my AI reviewer auto-approves. I would not buy the proposal as written."
  - ins.seed: "MAYBE with conditions, at pre-seed only. The data supports one narrow product: a per-agent × repo fast
    lane for self-insured engineering orgs, sold as a $9,500 study. It does not support the bureau the pitch is built
    on. ... At seed, as written, I pass."
  - ov.seed: "Fund only after two paid audits find money."
  - Two of the four (feb.buyer, ins.seed) point at the same narrow product: an audited fast lane inside one org.

---

## 2. Fatal flaws, clustered

The 40 JSON blocks list 112 fatal flaws. Clustered across proposals, with the number of audits that list each as
fatal (an audit counts once per cluster; many flaws fall in two clusters):

| # | Cluster | Fatal in | Proposals hit |
|---|---|---|---|
| F1 | Feature, not company: incumbents already ship it or own the control point | 26 | cf 4, con 5, feb 5, fsc 5, ins 2, os 3, ov 2 |
| F2 | Pooled lift collapses inside one buyer (within owner or repo) | 16 | cf 5, ins 5, os 3, feb 3 |
| F3 | Receipts and green tests certify the weak layer | 9 | feb 4, os 5 |
| F4 | The agent's record is the repo's record | 7 | cf 4, ins 2, os 1 |
| F5 | The failure label is review rework or operator-written, not a loss | 7 | cf 1, ins 4, os 2 |
| F6 | Live certification is volume-starved; static scores drift | 6 | cf 3, feb 1, ins 2 |
| F7 | A PR-text or description model matches or beats the record within an org | 5 | cf 4, os 1 |
| F8 | Outcome labels do not beat label-free agreement | 5 | lab 5 |
| F9 | Nothing proprietary: the buyer already has or can't use the inputs | 5 | lab 5 |
| F10 | Certifies a hand-written Lean model, not customer code | 5 | fsc 5 |
| F11 | Targets a tiny slice and the wrong failure mode | 5 | fsc 5 |
| F12 | Statistics rest on a synthetic detector and the wrong base-rate regime | 4 | feb 4 |
| F13 | No relying party or payer for the neutral or insurer layer | 4 | ins 1, os 3 |
| F14 | Seal coverage: few agent PRs start from a pre-existing ticket | 4 | con 4 |
| F15 | Ticket-only tests have an information ceiling; adjudication is near chance | 4 | con 4 |
| F16 | No $1B path | 4 | con 1, os 1, ov 2 |
| F17 | Study F: the coding evidence does not transfer to customer service | 3 | ov 3 |
| F18 | "Held" certifies wrong executed writes | 3 | ov 3 |
| F19 | The fleet result (0.63) is one repo and operator-driven | 3 | cf 1, os 2 |
| F20 | No 90-day cash mechanism; contract terms block the audit | 2 | ov 2 |
| F21 | The money may sit under the proposal's own 5% kill line | 2 | ov 2 |
| F22 | The speedup vanishes against a realistic baseline | 2 | fsc 2 |
| F23 | Priced above the bundle; no net-new budget | 2 | cf 1, os 1 |
| F24 | Greenfail density measures unsolvability | 1 | lab 1 |
| F25 | Receipts are forgeable; the prototype doesn't hold the trust boundary | 1 | feb 1 |
| F26 | The bureau is what the buyer would refuse | 1 | ins 1 |

Seven of the eight proposals are hit by F1. The four proposals built on Study E (cf, ins, os, feb), and the E5 audits,
share one chain: F2 → F4 → F7 → F5. Inside one buyer the pooled lift shrinks to 1.1–1.6x. Most of what remains is the repo's
record. A PR-text model matches it. And the label is a review-comment regex.

### F1. Feature, not company (26 audits)
- **Fatal in:** cf.seed, cf.dd, cf.buyer, cf.inc. con.gp, con.seed, con.dd, con.buyer, con.inc. feb.gp, feb.seed,
  feb.dd, feb.buyer, feb.inc. fsc.gp, fsc.seed, fsc.dd, fsc.buyer, fsc.inc. ins.gp, ins.seed. os.gp, os.seed,
  os.inc. ov.gp, ov.inc.
- **Seller consolidation:** also fatal in ov.buyer and ov.seed (Salesforce buying Fin).
- **Variant:** for lab_data the same flaw takes the form of F9, nothing proprietary (lab 5/5).
- **cf:** CodeRabbit Triage, Qodo, gitStream, MergeShield and Copilot approvals (GA Oct 28, 2026) "already own the
  fast-track decision" (cf.inc). MergeShield charges $149/month for 1,500 analyses, and Dash0 AutoMerge already weighs
  past merges and reverts (cf.dd).
- **con:** "Withholding tests is a toggle GitHub or CodeRabbit can ship within a quarter" (con.gp). CodeRabbit Verify,
  Greptile TREX and Anthropic Code Review (about 20 min, $15–25) "already sell slow sandboxed review" (con.buyer).
- **feb:** required checks and merge queue (GA Jul 2023), Artifact Attestations (GA Jun 2024) and auto-validation of
  Copilot/Claude/Codex PRs (GA Jun 2026) (feb.gp). Against a real baseline the replay arm "rejects 0 additional failing
  artifacts" (feb.buyer). Vercel, Intercom and PostHog built fast lanes in-house (feb.dd).
- **fsc:**
  - Harmonic Aristotle (self-serve since Oct 27, 2026), Theorem ($6M, Khosla), Axiom ($200M at $1.6B), &Truth ($70M
    seed) and Lean Squad (fsc.gp, fsc.buyer).
  - AlphaProof Code (Nov 10, 2026) and Qodo's verification stack (Nov 16, 2026) (fsc.inc).
- **ins:** GitHub, Greptile, Grok Build, DX, Faros and Swarmia cover the parts. "Cowbell, Harbor, Klaimee and AIUC are
  building insurer scoring" (ins.gp).
- **os:** "GitHub owns the data, the signing root, the SLSA venue and distribution" (os.inc). GitHub reports per-repo
  coding-agent PRs created and merged (GA 2026-07-17) (os.seed).
- **ov:** "Salesforce closed its ~$3.6B Fin acquisition on 2026-09-10. ... Zendesk bills only LLM-'Verified
  resolutions' after a 72-hour window" (ov.gp). "Vendors neutralize it with a pricing edit" (ov.inc).

### F2. Pooled lift collapses inside one buyer (16 audits)
- **Fatal in:** cf.gp, cf.seed, cf.dd, cf.buyer, cf.inc. ins.gp, ins.seed, ins.dd, ins.buyer, ins.inc. os.seed,
  os.dd, os.buyer. feb.gp, feb.seed, feb.inc. Also E5sk.
- **Not fatal but flagged:** os.gp and os.inc flag 2.2x as pooled in their overclaims.
- **cf, riskiest-20% capture ranked within one owner (pooled: 44%):**
  - 27.9% [24.9, 30.2], 129 owners with ≥3 repos (cf.gp).
  - 27.3% [23.8, 29.8], 72 owners (cf.seed).
  - 30.9%, 15 owners, 7 of 15 below 30%; within-owner AUC 0.565 vs 0.717 pooled (cf.dd).
  - 31.4% [28.3, 34.2], 15 org-like owners (cf.buyer).
  - 28.2% [24.6, 30.8], 29 orgs (cf.inc).
- **ins:**
  - 23.7–31% (1.2–1.5x); E5 lane 8.5% vs 10.3% (ins.gp).
  - Within-org AUC 0.53, top-20% 25%, lane 9.1% vs 11.3% (ins.dd).
  - 32.2% (1.6x) for 11 owners with ≥2 agents and ≥10 repos, where pooling the same owners gives 50.7%; 26.7% (1.3x)
    for owners with ≥500 scored PRs (ins.buyer).
  - 23.8–31.2% (1.17–1.55x) (ins.inc).
  - Pooled records 0.50–0.54, within repo 0.51 (ins.seed).
- **os:**
  - 1.19x (742 owners) to 1.41x (237 fleet-like); E5 lane 7.8% vs 9.2% (0.85x, owner-clustered CI 0.65–1.01)
    (os.seed).
  - 1.19x (1.52x fleet-like); lane 10.4% vs 9.7% (os.dd).
  - 1.14x across 284 owners, median owner 0.87x; 1.52x across 27 fleet-like owners, 48% of them below K1's 1.5x; lane
    8.5% vs 10.2% (0.84x) (os.buyer).
- **feb:** within-repo track-record AUC 0.506 (feb.seed, feb.inc); "about 0.50 (E2)" (feb.gp).
- **E5sk:** within a repository, lane PRs fail +0.9pp [+0.1, +1.7] more often than the repo's other PRs; within-repo
  AUC 0.510.
- **The proposals' own kill lines sit on these numbers.** "K1's 30% kill line sits on the expected outcome" (cf.dd).
  "42% of those 36 owners fall below the 1.5x kill line on their own" (os.gp).

### F3. Receipts and green tests certify the weak layer (9 audits)
- **Fatal in:** feb.gp, feb.seed, feb.dd, feb.buyer. os.gp, os.seed, os.dd, os.buyer, os.inc.
- **How weak the signal is:**
  - Green tests after the last edit predict hidden-test pass at within-task AUC 0.58 (D1) and 0.53 (D7) (feb.buyer);
    0.528 [0.476, 0.583] in D7 (feb.seed).
  - Within task it is 0.49–0.50 in Claude Code, Codex and Cursor (feb.dd).
- **Green work still fails:**
  - 44.6% of runs that said done, claimed tests pass and were green still fail hidden tests (n=7,809) (feb.buyer,
    os.buyer, os.seed).
  - 77.0% of confident failures had green tests (os.gp). Tests were green in 67.1% of failed runs (os.seed).
- **Little to contradict:** only 2.4% of "tests pass" claims are contradicted by the agent's last run (os.buyer,
  os.seed).

### F4. The agent's record is the repo's record (7 audits + both E5 audits)
- **Fatal in:** cf.gp, cf.seed, cf.buyer, cf.inc. ins.gp, ins.inc. os.inc. Also E5rep (Issue 2, "major") and E5sk.
- **The repo record matches:**
  - Repo-only (all-agent) record: E3 capture 44.1% vs 44.0%. The E5 lane fails 4.20% and holds 8.9% of failures, vs
    4.18% and 9.4% (cf.inc, cf.seed, os.inc).
  - Owner-only record: 43.8% (cf.gp, ins.inc); AUC 0.712 vs 0.717 (ins.inc).
  - Repo record vs deployment record: 0.730 vs 0.730 (ins.gp).
- **What agent attribution adds within owners:**
  - +2.2 to +2.5pp (cf.gp); +0.1–1.9 points (cf.seed); median +0.5pp (cf.inc); 1–3pp (ins.inc).
- **E5sk:**
  - Repo-record lane 4.20% vs 4.18%, paired −0.02pp [−0.23, +0.16].
  - "Between-repository differences account for 105% of the lane's failure gap. The agent-specific part, choosing
    between agents inside multi-agent repos, accounts for 5%."
- **E5rep:** in multi-agent repos, a lane from other agents' records alone runs 3.76% vs 4.18% for the agent's own;
  own minus other CI [−1.8, +1.6]pp.

### F5. The failure label is review rework or operator-written, not a loss (7 audits)
- **Fatal in:** cf.gp. ins.gp, ins.seed, ins.dd, ins.buyer. os.dd, os.inc.
- **Not fatal but flagged:** cf.dd, cf.buyer, ins.inc, E5rep (Issue 4), E5sk (§d).
- **The regex label is weak:**
  - Precision 0.59 [0.52, 0.67], recall 0.31 [0.23, 0.42] (ins.seed).
  - 66 of 150 blind-confirmed defects are "tests/CI failing" feedback inside the review loop (ins.seed, ins.buyer).
  - 68% of flagged PRs merge (ins.gp, ins.dd); 70.0% vs 74.1% for unflagged ones (ins.buyer).
- **Operators write much of it:**
  - 76.8% of failure-flagged comments come from the PR author, repo owner, Copilot launcher or @agent (cf.dd).
  - In 34.5% of failure-flagged test PRs (4,296 of 12,442) the only reports come from the PR author's account
    (E5rep, ins.inc).
  - 60% of failure flags are the author's own comments or comments addressed to the agent. Removing them makes the
    assurance effect +0.2pp [−0.2, +0.6] and fleet AUC 0.55 (os.dd).
- **Post-merge outcomes are rare:** reverts run at 0.22–0.53% at Intercom, "too rare to learn per deployment in 3–5
  PRs" (cf.gp).
- **The lane survives cleaning:**
  - Cleaned/other-authored lane 3.42% vs 8.14% (E5rep). Non-author reports 3.21% vs 9.30% (E5sk).
  - Independent label: E3 49.3%, E5 lane 11.6% vs 24.8% for a random in-pool lane (cf.dd).
- **Later evidence (d6dbca5, not seen by the audits):**
  - The PR's own account is the contaminated part: 17% of its flagged comments report a problem.
  - Agent-addressed comments are mostly genuine: 86% report a problem.
  - So cf.dd's and os.dd's cleaning, which also dropped @agent instructions, removed mostly real reports.

### F6. Live certification is volume-starved; static scores drift (6 audits)
- **Fatal in:** cf.seed, cf.dd, cf.buyer. feb.buyer. ins.buyer, ins.inc.
- **E6 on the pooled stream:** the live lane certified 6.4% of PRs at a 2.5% target and was shut through February and
  March (cf.dd). Set-and-forget ran 3.37% against 2.5% (cf.buyer, ins.buyer, ins.inc).
- **cf.buyer replay, six largest single-owner streams (556–1,842 agent PRs/month):**
  - The controller "opened at 0 of 7 checkpoints at tau=2.5% in all six".
  - At tau=5% it opened in two orgs, and one ran 12.9%.
  - At half of each org's prior-quarter rate it stayed shut in 6 of 8.
- **feb.buyer, 20 subsamples at ~2,700 PRs/month:** "stayed closed all quarter in 13 of 20 (median coverage 0%, mean
  2.0%)". Certified coverage was 0% for the five largest AIDev owners.
- **Volume needed:** certifying a 2.5% target "needs roughly 1,000–5,000 observed lane PRs per 56-day window, while a
  500-engineer customer's whole 20% lane is about 340" (cf.seed).
- **Static scores decay:** a mod frozen on 2025-10-01 falls from AUC 0.70 to 0.63 within six months (ins.inc).

### F7. PR text matches or beats the record within an org (5 audits)
- **Fatal in:** cf.gp, cf.seed, cf.buyer, cf.inc. os.dd.
- **Numbers:**
  - A PR-text claims model beats the ledger by +3.9pp [1.0, 7.2] (cf.gp). PR text alone gets 30–32% (cf.seed).
  - A PR-text model gets 34.4%, and description length alone 29.7% (cf.buyer).
  - A description-only model gets 32.4% [29.2, 36.0] (cf.inc). Description-only gets 1.59x vs the record's 1.19x
    (os.dd).
- **Also flagged:** PR text alone 1.55x (os.inc).

### F8. Outcome labels do not beat label-free agreement (5 audits)
- **Fatal in:** lab.gp, lab.seed, lab.dd, lab.buyer, lab.inc.
- **Outcome head vs agreement alone:** +1.4pp [−2.2, +5.1] (lab.gp), [−2.5, +5.0] (lab.dd), [−2.5, +4.9] (lab.buyer).
- **Zero-label agreement + patch-size rank:** 61.2% vs the head's 60.5% (−0.7pp [−4.1, +2.9]) (lab.seed). Over all
  2,532 cells labels add +0.4pp [−0.7, +1.6] (lab.buyer).
- **Hand-off features only:** 52.9%, the same as self-report (lab.dd).
- **One open-weight peer:** GLM-5.2 alone scores 61.4% vs 60.5% (−0.9pp [−5.6, +3.4]) (lab.inc).
- **On Anthropic's own 188 contested cells:** +2.2pp [−3.7, +8.2] (lab.inc).

### F9. Nothing proprietary (5 audits)
- **Fatal in:** lab.gp, lab.seed, lab.dd, lab.buyer, lab.inc.
- **The inputs are public:**
  - SWE-rebench V2 gives away 32,079 tasks with images (lab.seed). The population is Nebius's CC-BY-4.0 data. The
    claim label is a regex and the reward is RLCR (lab.buyer).
  - The pilot re-derives in about 3.5 CPU-minutes (lab.dd).
- **The buyer can't use much of it:** "873 of the 2,791 greenfails are OpenAI or Cursor outputs a lab can't train on"
  (lab.buyer). Of 2,791: 1,059 (38%) Anthropic, 859 (31%) open-weight, 873 (31%) OpenAI or Cursor (lab.inc).
- **The paid pack has no population:** it takes ~13,500 agent runs per 150-task pack, and labs will not send
  pre-release runs (lab.seed).
- **Supply risk:** "Nebius sets the release cadence and the CC-BY license, and is one column away from publishing the
  day-0 audit for free" (lab.inc).

### F10–F11. Shortcut certification: wrong object, tiny slice (5 audits each)
- **F10, fatal in fsc.gp, fsc.seed, fsc.dd, fsc.buyer, fsc.inc:** the theorems concern "a hand-written Lean model (List
  Post with an Int score and a Nat ID)", and "nothing binds a certificate to the bytes that would be merged"
  (fsc.buyer).
- **F11, fatal in fsc.gp, fsc.seed, fsc.dd, fsc.buyer, fsc.inc:**
  - Perf-titled PRs are 2.1% of AIDev closed agent PRs (6,892 of 332,406) (fsc.gp).
  - 1,464 (0.41%) carry 90 of 18,092 human-reported failures (0.50%) (fsc.dd).
  - 2,269 (0.63%) start "perf:" and 82 (0.023%) pair performance with sort/rank/top-k (fsc.buyer).
  - D1's 44.6% green-but-failing runs "are issue fixes graded by tests the old code fails, so there is no reference to
    prove equivalence against" (fsc.seed).

### F12. Synthetic detector, wrong regime (4 audits)
- **Fatal in:** feb.gp, feb.seed, feb.dd, feb.inc.
- **The headline needs an unrealistic detector:** the sims draw scores from Beta(8,2) vs Beta(1,10), AUC 0.9999
  (feb.gp, feb.dd).
- **At measured AUCs, "79.58" becomes:** 5.5–7.3 (feb.gp); 5.06 (feb.seed); 4.7–7.4 (feb.dd); 3.8–7.3 (feb.inc).
- **Wrong base rates:** "Real failure rates are 9.9% (E5) to 44.6% (D1), not the 0.1% the rare-event math assumes"
  (feb.gp); "base rates are 4.8-44.6%, not 0.1%" (feb.dd, counting E6's 4.8%). "The gate contract (precision >=90%,
  escape <=0.1%) is infeasible at a 1% prior for any binormal AUC <=0.95" (feb.dd).
- **Too little data per deployment:** the median AIDev deployment has 2 PRs in 182 days, and none has 53,868 (feb.dd).

### F13. No relying party or payer (4 audits)
- **Fatal in:** ins.seed, os.gp, os.seed, os.buyer.
- **No insurer is buying:** "the coding-agent warranty that exists, Cognition's $10M Devin guarantee (June 2026), is
  measured by Cognition's own estimator agent and paid as funded usage, with no insurer or third party" (ins.seed).
- **Nobody relies on receipts:** "no relying party has asked for receipts" (os.gp). The spec competes with AIIR,
  Occasio, Chainloop, Patchwork, an IETF draft and Agent Trace, "none adopted by a relying party" (os.seed).
- **Payer and moat diverge:** "the buyer pays for a crowded, self-computable internal report, while the moat needs
  relying parties who don't pay" (os.buyer).

### F14–F15. Sealed tests: coverage and ceiling (4 audits each)
- **F14, fatal in con.gp, con.dd, con.buyer, con.inc:**
  - 19.5% of public agent PRs link an issue (Codex 9.2%, Cursor 6.7%). The sealable share is 20–40%, or $19–38k a year
    at list (con.buyer).
  - 17.4% link a pre-existing issue, "under the memo's 40% kill line" (con.dd). About 83% have no prior issue
    (con.inc).
  - GitHub TAM about $110M; a 10% share is about $16M ARR (con.gp).
- **F15, fatal in con.gp, con.dd, con.seed, con.buyer:**
  - 61/221 D tickets carry fix-derived specs. LLM adjudication is "capped near 0.74" (con.dd).
  - "A binary verdict has AUC = ½(1 + catch − false alarm), so H1b's pass bar (40%, 20%) equals 0.60" (con.dd).
  - Adjudication signals are near chance (consensus 0.55, record ~0.50); a 20% false-flag rate means about 330 false
    blocks a month per 300-agent-user account (con.seed).

### F16. No $1B path (4 audits)
- **Fatal in:** con.gp, os.gp, ov.gp, ov.seed.
- **ov.gp:**
  - DoubleVerify sold for $2.15B on $748M of 2025 revenue (2.9x), IAS for $1.9B on ~$590M.
  - At ~3x, $1B needs ~$330M of revenue, i.e. $16.5B of verified spend at 2%, more than the proposal's own 2035 total
    ($13.5B).
- **os.gp:** "DX (~$1B) is owned by Atlassian, spec stewards earn little".
- **Not fatal but flagged:** "Afterdone's realistic exit is a $20–60M tuck-in" (cf.gp). ins.gp names a tuck-in to
  Atlassian/DX, Datadog, Cowbell or AIUC.

### F17–F21. Outcome verification (customer service)
- **F17, Study F does not transfer (fatal in ov.gp, ov.dd, ov.buyer; flagged in ov.seed, ov.inc):**
  - τ² closing-claim within-task AUC 0.647 [0.617, 0.677], 8/8 systems above chance (coding: 2/25) (ov.gp); 0.71 on
    action tasks (ov.dd).
  - Phantom actions: 0 of 26 flags (ov.gp); "0/4,197 and 18/3,002" (ov.dd).
  - "The reader arm never ran" (ov.dd, ov.buyer).
  - Under Fin's rule, 78.5% of conversations would bill, and 15.3% of those failed. The simulated customer ends 99.8%
    of chats and never re-contacts (ov.buyer).
- **F18, "held" certifies wrong executed writes (fatal in ov.gp, ov.dd, ov.inc):**
  - 595 of 890 Fin-style billable failures (66.9%) left a successful state change, including 414 wrong and 67
    unwarranted writes (ov.dd).
  - Wrong executed actions are 35% of failures (55% in banking) (ov.gp).
- **F20, no 90-day cash mechanism (fatal in ov.buyer, ov.seed):**
  - Fin deducts only when the customer reopens the same conversation (ov.seed).
  - Intercom terms: "all fees are non-refundable", no billing audit right, §14 confidentiality, §2.7(f) bars publicly
    disseminating performance information (ov.buyer).
  - IAB v3.0 §XIII made a third-party count controlling only for publisher-approved, IAB/AAAA-certified ad servers
    (ov.buyer).
- **F21, the money may sit under K2's 5% (fatal in ov.dd, ov.inc):**
  - Genuine failures are "about 4–7% before subtracting a human baseline" (ov.dd).
  - 9.0–13.4% of billed τ² three-domain conversations fail; about 3–7% are agent-caused (ov.inc).

### F19. The fleet result is one repo (3 audits)
- **Fatal in:** cf.dd, os.dd, os.inc. Also flagged in cf.seed, cf.inc, ins.dd, ins.inc and ov.dd.
- **cf.dd:** "the fleet 0.63 is 79.7% one repo (openclaw/openclaw), 0.578 without the top 10 repos, and 0.46 [0.38,
  0.59] with the operator held fixed".
- **Cleaned label:** fleet AUC 0.55 (os.dd).

### F22–F26. Single-proposal flaws
- **F22, fatal in fsc.buyer, fsc.inc:** "sorted()[:k] takes 519 us vs 722 us for the guarded shortcut (0.72x ...), and
  heapq.nsmallest beats the guarded path in all five workload groups" (fsc.buyer). Guarded 1.23x vs heapq.nsmallest
  2.18x (fsc.inc).
- **F23, fatal in cf.buyer, os.seed:** "$1.50 per scored PR costs more than CodeRabbit's $1 per full review" (cf.buyer).
  "$2/agent PR plus a $1,500 floor is priced above the bundle" (os.seed).
- **F24, fatal in lab.dd:** "Spearman -0.89 with all-system resolve rate. The 25 densest tasks resolve 4% on average
  and 13 were never solved". The others treat it as fixable: 46% of greenfails sit on 45 tasks with a ≤10% pass rate
  (lab.buyer).
- **F25, fatal in feb.inc:** "a 3-line unittest.py returned status=pass for a broken app.py".
- **F26, fatal in ins.buyer:** "'100K insureds at $150 a pull' means a third party sells my company's rating to
  carriers".

---

## 3. Convergent recommendations

Listed roughly by the number of distinct audits that arrived at each one (the count is in each heading), with an
evidence-strength note. Counts include an audit if the item appears in its top fix, steal, mind-changer, best-defense
paragraph or body fixes. R14 and R15 were added in the check below.

### R1. Get paid on the buyer's own data before building more (28 audits)
- **Raised by:**
  - cf.seed, cf.dd, cf.buyer, cf.inc. con.seed, con.buyer, con.inc.
  - feb.gp, feb.seed, feb.dd, feb.buyer, feb.inc. fsc.seed. ins.seed, ins.buyer, ins.inc. lab.gp, lab.seed.
  - os.gp, os.seed, os.dd, os.buyer, os.inc. ov.gp, ov.seed, ov.dd, ov.buyer, ov.inc.
- **Variants:**
  - **Guaranteed or refundable, gated by the buyer's own check (9):**
    - ov.gp, ov.seed, ov.dd, ov.buyer (the buyer's 100-flag blind check at ≥90% precision).
    - os.seed, os.buyer (no fee, or a refund, below 1.3x held-out lift).
    - ins.seed ("Free if the lane's failure rate isn't under 60% of your baseline"); ins.buyer (refunded unless
      within-org post-merge lift reaches 1.8x).
    - con.buyer (refunded below 15 catches or 50% precision).
  - **Only cash counts (5):** lab.gp ("cash (not an LOI)"), lab.seed ("non-refundable"), con.seed ("non-refundable
    fee"), ins.seed ("no free pilots"), ov.seed ("paid and not refunded").
  - **≥$25k within ~90 days as the investor bar (8):** cf.inc, con.inc, feb.gp, ins.inc, lab.seed, os.gp, os.inc,
    and lab.gp at $40K. feb.inc sets $20k+. (ov.dd's $25k is a vendor credit the audits must win within 90 days, not
    the fee.)
  - **Entry prices named:**
    - $7,500: os.seed, os.buyer. $9,500: feb.seed, ins.seed. $5–10K: ins.buyer.
    - $10K: cf.buyer, con.buyer. $12K for 45 days: cf.seed.
    - $15K: cf.dd, con.seed, feb.seed (shadow), feb.buyer, fsc.seed, ov.seed, ov.buyer (contingent).
    - $6k: os.dd. $2K/month: feb.dd.
- **Evidence strength:** process consensus, not data. No audit found a paying customer. There is a tension between
  buyer-friendly guarantees and the non-refundable cash investors want.
- **Strongest formulations:**
  - `research/ideation/round1/audits/outcome_verification__dd.md` (steal): "a guaranteed fee gated by a buyer-run blind
    precision check, with no contingency fees".
  - `research/ideation/round1/audits/open_standard__seed.md` (top fix): "sell a $7.5k fixed-fee, customer-run
    within-org fast-lane backtest on blind labels, and set K1 on that within-org result".
  - `research/ideation/round1/audits/lab_data__gp.md` (mind-changer): ">=$40K in cash (not an LOI) by day 90".

### R2. Be the independent auditor of AI approval lanes, built on E6's sentinel loop (17 audits; later results: E6's controller locked itself out, and in E14 no organisation could certify a 20% stand-in approver lane at a budget of 5 per 1,000 with a holdout of 10% or less; the stand-ins are not real approvers; see RESULTS.md)
- **Raised by:**
  - **The loop itself (13):** cf.seed, cf.dd, cf.buyer, cf.inc. feb.gp, feb.seed, feb.dd, feb.buyer, feb.inc.
    ins.buyer, ins.inc. os.buyer, os.inc.
  - **Independence as the only defensible position (8 of 8 incumbent audits):** cf.inc, con.inc, feb.inc, fsc.inc,
    ins.inc, lab.inc, os.inc, ov.inc. This adds four audits beyond the 13.
- **Components the audits specify:**
  - Random sentinels with logged inclusion probabilities and 1/π (Horvitz–Thompson) weights (feb 5/5).
  - 14-day re-certification on lagged exact binomial bounds that can close the lane (cf.inc, feb.dd, feb.buyer,
    feb.inc, ins.buyer, ins.inc).
  - Drift alarms (feb.buyer). Certify per change class (cf.buyer).
  - Wrap the lanes buyers already run: Copilot approvals, Qodo, CodeRabbit Triage, gitStream (cf.inc).
  - Deliver change-management, SOC 2, ISO 42001 or AIUC-1 evidence (cf.seed, cf.inc, feb.dd, feb.buyer, feb.inc,
    ins.buyer, ins.inc), co-signed by an assurance firm (feb.inc).
  - **Precedent:** "Intercom had Schellman confirm its AI-approval evidence for SOC 2, ISO 42001 and AIUC-1" (feb.inc).
- **Evidence strength:** medium.
  - **For:**
    - E6 shows a set-and-forget lane drifts (3.37% vs 2.5%).
    - Sentinel labels "can't be backfilled" (cf.inc).
    - D8 shows AI reviewers weaken as agents improve (cf.inc).
  - **Against:**
    - The same audits show the frozen controller does not certify at one org's volume (cf.buyer, feb.buyer, cf.seed;
      see F6).
    - RESULTS.md (20c5bb7; lines 54 and 477) now reports that the controller "locked itself out". It calls
      certifying autonomy under drift "the open problem".
    - An escapes-per-1,000-PRs bound removed the lock-out on dev data only.
  - The volume problem is the gating test (see R2's thresholds in §6).
- **Strongest formulations:**
  - `research/ideation/round1/audits/coding_fleet__incumbent.md` (best defense):
    > "Single best defense: be the independent certifier of AI approvals. Run E6's controller (14-day
    > re-certification, random sentinels, exact binomial bound) over whichever lane the buyer runs, and sell the result
    > to the change-management control owner. Every incumbent above produces or approves code, so none can credibly
    > grade its own lane. ... The limit is volume: E6 certified only 6.4% of PRs on the whole public stream, so start
    > with the largest orgs and pool drift signals across customers."
  - `research/ideation/round1/audits/friend_evidence_budget__buyer.md` (top fix):
    > "Re-scope to the independent control loop for AI auto-approval that CodeRabbit, Cursor and Vercel lack: random
    > sentinel sampling with logged inclusion probabilities, Horvitz-Thompson escape rates, drift alarms, two-weekly
    > re-certification of the vendor's threshold, and a SOC 2 change-management evidence pack. Self-hosted,
    > metadata-only; drop receipts and Merkle from the pitch."
  - `research/ideation/round1/audits/open_standard__incumbent.md` (best defense): "own the randomization and the
    liability, not the record. ... Incumbents can copy the math in a quarter. They can't copy the independence."
  - `research/ideation/round1/audits/coding_fleet__seed.md` (steal): "an autonomy limit is a control loop, not a score,
    and its random-sentinel labels are the one dataset no incumbent can backfill."
- **The other incumbents' independence lines:**
  - con.inc: "make the seal a contract term. Be the escrowed acceptance oracle".
  - feb.inc: "be the independent auditor of AI approval, not another approver".
  - fsc.inc: "become the independent certificate authority for behaviour-preserving agent changes", sold "as the
    zero-audit tier of the outcome-record lane".
  - ins.inc: "own the audit, not the score".
  - lab.inc: "become the sealed, neutral, monthly done-precision attestation".
  - ov.inc: "be named as the controlling count before vendors define 'held'".

### R3. Replace the regex review-comment label with post-merge outcomes and an independent label (17 audits + E5rep, E5sk)
- **Raised by:** cf.gp, cf.seed, cf.dd, cf.buyer, cf.inc. ins.gp, ins.seed, ins.dd, ins.buyer, ins.inc. os.gp,
  os.seed, os.dd, os.buyer. feb.seed, feb.buyer, feb.inc. Also E5rep (Issue 4: fix the docstring or the filter, and
  report an other-authored robustness row) and E5sk (non-author row).
  - feb.buyer: "use reverts within 14 days, linked incidents and hotfix PRs". feb.seed: "first measure how often agent
    PRs in AIDev are reverted or fixed within 14 days", plus SZZ-style tracing of 300 public agent PRs.
  - cf.inc (body fix): "exclude `@copilot` steering, add reverts and fix-forwards, validate on 200 hand labels".
- **What to use instead, as specified:**
  - 30-day reverts. SZZ-traced fix-ups or fix-forwards within 30 days. Red main after merge. Incident-linked PRs.
  - Changes requested by non-operators (cf.buyer).
  - Exclude the PR author, repo owner, Copilot launcher and @agent instructions (cf.dd).
  - Blind-label ~300 PRs per partner (ins.seed, os.buyer, os.gp, os.seed), or validate on 200 hand labels (cf.buyer,
    cf.dd, cf.inc).
- **Method (ins.dd):** "take the commit SHAs on AIDev's 248,524 `merged` events, clone the ~1,000 busiest repos, and
  grep for `This reverts commit <sha>` and fix-ups within 30 days."
- **Evidence strength:** high that the current label is weak (F5). The core result partly survives cleaning (E5rep
  3.42% vs 8.14%; E5sk 3.21% vs 9.30%; cf.dd 11.6% vs 24.8%).
- **Partial dissent:** cf.inc's steal keeps a cleaned failure-comment label rather than GitHub's native change-request
  record, which "catches only 22.1%" (its lane fails 10.9%, worse than random). Its body fix still adds reverts and
  fix-forwards.
- **Status:**
  - RESULTS.md E6 (lines 475–476) reports that the drift holds on the third-party failure label (`clean_label.py`).
    E3, E4 and E5 in RESULTS.md still use the original label.
  - Later evidence (d6dbca5) qualifies cf.dd's exclusion rule. The PR's own account should go (17% genuine), but
    @agent-addressed comments should stay (86% genuine).
  - No post-merge (revert or SZZ) outcome has been computed yet.
- **Strongest formulations:**
  - `research/ideation/round1/audits/insurer_first__buyer.md` (top fix): "Replace the review-comment label with
    post-merge outcomes (30-day reverts, SZZ fix-ups, incident-linked PRs) computed in the customer's CI, and report
    every number within one org."
  - `research/ideation/round1/audits/insurer_first__seed.md` (top fix): "rerun E3 and E5 with reverts, SZZ-traced fixes
    within 30 days and red main after merge as the outcome, each checked on 300 hand-labelled PRs."

### R4. Re-base every number on the buyer's unit, against the baselines the buyer already has (14 audits + E5rep, E5sk)
- **Raised by:** cf.gp, cf.seed, cf.dd, cf.buyer. ins.gp, ins.dd, ins.buyer, ins.inc. os.gp, os.seed, os.dd,
  os.buyer, os.inc. feb.dd ("validate with unpooled per-owner and rolling-origin replays"). Also E5rep (Issue 2: add
  repo-record and other-agents lanes to the E5 table) and E5sk (suggested rewording, §4 A9).
- **Baselines named:**
  - The repo-only (all-agent) record: cf.gp, cf.seed, os.inc, ins.gp, ins.dd, ins.buyer, ins.inc, E5rep, E5sk. Four
    audits set the same bar: keep the agent unit only if it beats the repo record by ≥0.03 AUC within org (ins.gp,
    ins.buyer, ins.inc, os.inc). ins.inc: "rate the repo".
  - A PR-text or description model: cf.gp, os.dd.
  - PR size and the buyer's own AI reviewer's risk label: cf.buyer.
- **Statistics:** owner-clustered CIs (cf.dd, cf.gp); repo-clustered CIs (ins.buyer, os.buyer); headline at the median
  org (ins.dd).
- **Evidence strength:** high. Every audit that recomputed within-owner numbers from the founders' cache landed at
  1.14–1.6x (23.7–32.2% at a 20% budget), against 2.2x (44%) pooled. The 34.4% in cf.buyer is a PR-text model, not
  the record.
- **Strongest formulations:**
  - `research/ideation/round1/audits/coding_fleet__dd.md` (top fix): "Re-base every claim and kill line on the buyer's
    unit: within-owner metrics with owner-clustered CIs, an independent-reviewer label plus reverts and fix-forwards,
    and operator-controlled fleet tests."
  - `research/ideation/round1/audits/open_standard__incumbent.md` (top fix): "Use the repo-only record as the baseline;
    keep the agent unit only if it adds >=0.03 within-org AUC".
  - `research/ideation/round1/audits/insurer_first__dd.md` (top fix): "Run K1 within owner on reverts and re-headline
    every lift at the median org".

### R5. Pre-register against the strongest comparator, not a strawman (15 audits)
- **Raised by:** lab 5/5, con 5/5, fsc 5/5. (cf.gp, cf.buyer, os.dd and os.inc make the same point inside R4.)
- **lab:**
  - The outcome head must beat label-free agreement, or agreement + patch size, by ≥3pp.
  - Measure over all test cells, not outcome-selected contested cells, with a task-clustered CI above 0.
  - Drop tasks under a 10% cross-system pass rate. Run a blind K1 audit.
- **con:**
  - Run H2 against CodeRabbit Verify as shipped, a PR-time diff-blind writer and the producer's clean-room tests
    (con.inc).
  - Add an independent cross-family diff-aware arm at matched false alarm (con.dd).
  - Use tasks created after the writer's cutoff (con.gp, con.seed, con.buyer).
  - Strip fix-derived interface and contract sections back to the raw issue (con.dd).
  - Use ≥250 pairs or the 2,000-patch set (con.dd, con.seed).
- **fsc:**
  - Benchmark against heap top-k, heapq.nsmallest, partial sort and the language's own sort (fsc.seed, fsc.dd,
    fsc.buyer, fsc.inc).
  - Run head-to-head against Lean Squad (fsc.inc) and Harmonic's self-serve Aristotle (fsc.gp).
  - Use real agent PRs, not hand-written models.
- **Evidence strength:** high.
  - lab: the pre-registered +8.6pp becomes +1.4pp [−2.5, +5.0] against agreement.
  - fsc: heapq.nsmallest wins all five workload groups.
  - con: H2's comparator, "the same writer, shown the patch first", "is not CodeRabbit Verify" (con.gp).
- **Strongest formulations:**
  - `research/ideation/round1/audits/lab_data__dd.md` (top fix): "Pre-register the comparison that can fail: the
    outcome-trained head vs the best zero-label selector (agreement + patch-size rank) on blind-K1-audited contested
    cells of the next SWE-rebench release, >=3pp with the task-clustered CI above 0. If it fails, drop the lab-data
    wedge."
  - `research/ideation/round1/audits/contrarian__incumbent.md` (top fix): "Run H2 against Verify as shipped, a PR-time
    diff-blind writer and the producer's clean-room tests".

### R6. An agent's assurance never lowers review; at cold start, review the most-assured PRs first (14 audits)
- **Raised by:** cf.seed, cf.dd, cf.buyer, cf.inc. ins.seed, ins.buyer. os.gp, os.seed, os.dd, os.buyer, os.inc.
  con.buyer. fsc.buyer, fsc.inc (an uncertified "faster" or "verified" claim is UNKNOWN and gets full review).
- **Evidence strength:** medium-high.
  - **For:**
    - At cold start, claims predict failure backwards: "Claims score 0.61, with more assurance meaning more
      failures" (RESULTS E4D, lines 386–387).
    - "Within a repo, the claim is the only working PR-level signal, and it is inverted (0.573; 0.61 at cold
      start)" (os.seed).
    - Agents' own tests were green in 67.1% of 14,275 failed runs (con.buyer).
  - **Dissent (ins.dd):** "the 0.61 includes description length. The assurance flag alone scores 0.57". ins.dd also
    calls the surcharge manipulable.
- **Strongest formulations:**
  - `research/ideation/round1/audits/insurer_first__buyer.md` (steal): "a rule that an agent's 'tests pass' never
    lowers review depth (at cold start it predicts more failure, not less: AUC 0.61)."
  - `research/ideation/round1/audits/contrarian__buyer.md` (steal): "dropping auto-merge rules keyed on 'CI green plus
    agent says tests pass', since own tests were green in 67.1% of 14,275 failed runs".

### R7. Run inside the buyer's perimeter: self-hosted, no-egress, buyer-run (12 audits, including all 8 buyer audits)
- **Raised by:** cf.buyer, con.buyer, feb.buyer, fsc.buyer, ins.buyer, lab.buyer, os.buyer, ov.buyer. os.seed,
  ov.seed, ov.dd, ins.seed.
- **Evidence strength:** buyer-stated constraints.
  - Org-wide contents:read for SZZ means 3–6 weeks of security review, not 5 days (ins.buyer).
  - "No security review beyond a DPA" is false (ov.gp, ov.dd, ov.buyer).
  - Sigstore's public log leaks org, repo and workflow identity (os.buyer).
  - Labs will not send pre-release runs to a vendor that also serves their rivals (lab.seed, lab.buyer).
- **Dissent:** for third-party reliance the insurer audits want vendor-operated collection.
  - "an Afterproof-run, read-only GitHub App, a Sigstore-signed PR manifest, and an insurer right to re-pull 1%"
    (ins.gp).
  - An org-wide repo manifest (ins.dd). An "Afterproof-operated" certificate (ins.inc).
  - os.inc: "Compute the bound on GitHub's own data."
- **Strongest formulations:**
  - `research/ideation/round1/audits/outcome_verification__buyer.md` (top fix): "Ship it as an open-source warehouse
    package the buyer runs (no egress, salted IDs, no transcripts)."
  - `research/ideation/round1/audits/coding_fleet__buyer.md` (top fix): "Ship a self-hosted, fail-open layer of
    sentinel audits and re-certification around the auto-merge rules buyers already run".

### R8. Use task specification as a fast-lane input (8 audits)
- **Raised by:** cf.seed, cf.dd, cf.buyer, cf.inc. os.seed, os.buyer. lab.dd, lab.buyer. Used as evidence in con.dd,
  lab.inc and fsc.gp.
- **Evidence strength:** medium.
  - D1: confident green-and-done runs fail hidden tests 51.6% without an interface spec vs 28.5% with one. In Python
    the split is 49.9% vs 24.1% (lab.dd).
  - "An upper bound, since the section is fix-derived" (os.seed, os.buyer).
  - cf.dd adds that the human-report label "misses silent spec failures, exactly what a fast lane would wave through".
- **Strongest formulations:**
  - `research/ideation/round1/audits/coding_fleet__buyer.md`: "Fix: record spec quality; keep unspecified agent
    tickets out of any fast lane."
  - `research/ideation/round1/audits/open_standard__buyer.md`: "Require an acceptance or interface section in agent
    tasks. Green 'done' work failed 51.6% of the time without one and 28.5% with one, an upper bound."

### R9. Price flat per lane, org or period, or per confirmed outcome; not per scored PR or by uncapped percentage (11 audits)
- **Raised by:**
  - **Flat (8):** cf.seed, cf.inc, feb.buyer, ins.seed, ins.buyer, os.buyer, os.inc, ov.buyer.
  - **Per confirmed unit (3):** con.gp and con.inc (per confirmed catch); lab.buyer (per accepted task).
- **Evidence strength:** price comparisons as the audits wrote them.
  - $1.50 per scored PR vs CodeRabbit's $1 per full review (cf.buyer). MergeShield costs ~$0.10–0.15 per analysis
    (cf.dd).
  - $4 per ticket vs a full CodeRabbit review at $1–3 (con.gp). LinearB charges ~$1.35–1.50 per PR including AI review
    (os.seed).
  - "at 100k outcomes a month, 2% is $1,980, the floor; $60k per buyer needs about 250k a month" (ov.dd).
- **Flat prices named:**
  - $40k/yr up to 3,000 PRs/month (~$1.10–1.70/PR) (feb.buyer).
  - ≤$25K/yr for the controller (ins.buyer). $2,000/month up to 50 pairs (ins.seed).
  - $1,500/month (~$0.75/PR), max $24k in 2027 (os.buyer).
  - $2k/month (~$24k/yr), up to ~$45k/yr (ov.buyer). ov.buyer: "Never 2% of spend, uncapped."
- **Strongest formulations:**
  - `research/ideation/round1/audits/open_standard__incumbent.md`: "The live lane (E6, τ=2.5%) skips 5.8 reviews per
    100 PRs, so at $2 per PR each skipped review must be worth $34. Charge per certified period."
  - `research/ideation/round1/audits/coding_fleet__incumbent.md` (top fix): "priced flat per certified lane".

### R10. Drop custom receipts and Merkle freshness; consume the platform's evidence (6 audits)
- **Raised by:** feb.gp, feb.seed, feb.dd, feb.buyer, feb.inc. os.seed ("Drop the pooled 2.2x/4.2% pitch and the
  standard").
- **Evidence strength:** high for the narrow claim.
  - Against a required check, the replay arm "rejects 0 additional failing artifacts (its only gain is 3 cache hits of
    16)" (feb.buyer).
  - Receipts saved 3 replays, about 0.14 s (feb.dd, feb.inc).
  - protocol.json concedes a digest cache gives "equivalent identity guarantees" (feb.gp).
- **Strongest formulation:** `research/ideation/round1/audits/friend_evidence_budget__gp.md` (top fix): "Replace
  receipts.py/merkle.py with ingestion of GitHub required-check, merge-group and attestation results".

### R11. Steals that all five audits of one proposal arrived at
- **Three-valued verdicts plus guard-and-fallback (fsc 5/5).**
  - `research/ideation/round1/audits/friend_shortcut_certification__buyer.md`: "'survived testing' and 'proof failed'
    never count as a pass, and an agent's 'faster' or 'verified' without a hash-bound artifact is UNKNOWN and gets full
    review."
  - fsc.seed, fsc.dd and fsc.inc tie the guarded fast path to the fast lane or autonomy limit. fsc.seed calls it "a
    drift-proof deterministic top tier of Afterdone's fast lane". fsc.buyer keeps guarded fast paths for hand-picked hot
    paths only.
- **The controlling-measurement clause for outcome-priced contracts (ov 5/5).**
  - `research/ideation/round1/audits/outcome_verification__seed.md`: "The IAB v3.0 section XIII Controlling Measurement
    clause (a certified count controls invoices; a gap over 10% triggers reconciliation, then a make-good or a 10%
    upward adjustment) as a template for any outcome-priced agent contract."
  - ov.buyer adds a clause "that voids a billed resolution when the customer re-contacts on any channel within 7 days;
    it goes into my Q3 renewal redline regardless".
- **Greenfail and precision of "done" at a matched resolve rate as a KPI or release gate (lab 5/5).**
  - lab.gp, lab.seed, lab.dd and lab.inc adopt it. lab.buyer ranks its own environments by greenfail density plus a
    Brier term.
- **Credibility weighting Z = n/(n+k) for thin agent × repo cells (ins 5/5).**
  - ins.seed, ins.dd (k~9.6, Z=0.51 at 10 PRs), ins.buyer and ins.inc adopt it.
  - In its body, ins.gp computes k≈199 for a product class rate (Z=0.05 at 10 PRs) and k≈8.7 for today's label.

### R12. Smaller convergences (2–5 audits)
- **Config stamps and trust resets (5):** run-time configuration capture per PR, and trust resets on a model or effort
  change (cf.gp, cf.dd, cf.buyer, ins.gp, ins.inc). In D3, effort moved resolve +9.5pp and false assurance +14.8pp
  (ins.inc).
- **Agreement as a free verifier (4):** cross-system agreement as a zero-label best-of-N verifier: +6.4pp [2.8, 9.9]
  (lab.seed); +6.3pp, 59.3% excluding same-model systems (lab.dd); one-peer agreement (lab.buyer); 61.4% vs 52.9% for
  self-report (lab.inc).
- **RL reward data (4, all gp-lens):** per agent × repo outcome labels as RL reward data (cf.gp, ins.gp, os.gp,
  ov.gp). The feb fixtures also work as reward-hacking environments (feb.gp, feb.inc).
- **Rare-event arithmetic as a sales tool (4):** the 53,868-negatives arithmetic (feb.gp, feb.seed, feb.inc); the
  prior-shift table (feb.seed); a zero-FP audit-sizing calculator (feb.dd).
- **Audit what review let through (3):**
  - The AI reviewer's approvals against 30-day outcomes, "as leverage at renewal" (cf.buyer).
  - 5% random human review of AI-approved PRs, which "also measures the AI reviewer's ~30% miss rate (D5)"
    (feb.buyer).
  - A quarterly diff-blind escaped-defect audit of merged agent PRs, per agent and repo (con.buyer).
- **Drop the bureau and the portable annual mod as the first product (4):** ins.seed ("move insurers to the appendix
  until one asks"; the data "does not support the bureau the pitch is built on"), ins.buyer (a certified lane "instead
  of a portable mod"; see F26), ins.inc ("Re-scope from a portable annual mod" to a sentinel-audited certificate), ins.dd
  ("monthly mods with a published decay factor; warranties only with E6-style audited re-certification").
- **Hold the operator fixed and never score developers (4):**
  - cf.gp: "A 'deployment' is mostly one developer" (61% of deployments with 10+ PRs have a single author). "Limit v1
    to bot-authored agents (a third of PRs) and track interactive tools at repo level only."
  - cf.dd: "run leave-one-repo-out and same-operator pairs with a group bootstrap, and add an operator × repo record as
    a competing predictor".
  - cf.buyer: "compare agents per task type with the operator held fixed"; "never score operators or reviewers; ship a
    DPIA and works-council pack".
  - ins.buyer refuses "anything per developer, because local agents act under developer accounts and works-council and
    GDPR rules apply".
- **Two audits each:**
  - The 48-hour counterfactual backfill as the sales motion (cf.gp, cf.dd).
  - E5's evaluation design (fixed thresholds, a random lane from the eligible pool, a censoring check) (cf.seed,
    ins.gp).
  - The right-censoring lag: failing PRs close later, 1.2 vs 0.4 days (feb.dd, feb.inc).
- **Lean checker hygiene:**
  - Pin or hash-bind every artifact (fsc 5/5): artifact pinning (fsc.gp); an axiom allowlist with a hash-pinned
    artifact (fsc.seed, fsc.dd); pinned per-platform digests and hash-bound PROVEN verdicts (fsc.buyer); certificates
    hash-bound to the merged bytes (fsc.inc).
  - Replace the regex over `#print axioms` output (fsc.dd) with `lake check` (fsc.gp) or Lean FRO's comparator with a
    trusted challenge file (fsc.dd; `comparator --paranoid` in fsc.inc).

### R13. Convergent "what would change my mind" items
- **M1. A private, within-org backtest on post-merge or blind labels that beats the buyer's own baselines (11):**
  cf.gp, cf.seed, cf.dd, cf.buyer. ins.gp, ins.dd, ins.buyer, ins.seed. os.seed, os.dd, os.buyer. Thresholds are in
  §6.
- **M2. A pre-registered head-to-head on fresh data against the strongest free alternative (12):** lab 5/5. con.gp,
  con.dd. fsc 5/5.
- **M3. A paid pilot of ≥$25k within ~90 days, often from a third party that relies on the result (9):** cf.inc,
  con.inc, feb.gp, feb.inc ($20k+), ins.inc, lab.gp ($40K), lab.seed, os.gp, os.inc. (ov.dd's ≥$25k within 90 days is
  a vendor credit; see M5.)
- **M4. Random re-review of an existing AI-approval lane (5):** it finds escapes above the lane's revert rate or
  target, or the controller certifies at one org's volume (cf.inc, feb.gp, feb.dd, feb.buyer, feb.inc).
- **M5. A vendor concession within 60–90 days (ov 5/5):** a credit or written definition change, at ≥90% blind
  precision, with ≥5% excess unheld outcomes (≥8% in ov.inc).

### R14. Make "held" mean correct, not just recorded, and measure it against a randomized human baseline (ov 5/5)
- **Raised by:** ov.gp, ov.seed, ov.dd, ov.buyer, ov.inc. It is in every ov top fix.
- **Check executed actions against policy, entitlement or intent:**
  - ov.gp (top fix): "Reconcile every executed refund, credit, upgrade and cancellation against the buyer's policy and
    ledger, and report over-granted dollars."
  - ov.buyer: "reconcile executed refunds, credits and cancellations against policy and the ledger, and report
    over-granted dollars".
  - ov.dd (top fix): "Redefine 'held' for actions as policy-conformant, not merely recorded."
  - ov.seed: "check refunds, credits and upgrades against entitlement".
  - ov.inc (top fix): "Add recontact and intent-match tests to the action held rule".
- **Count re-contacts on any channel:** a 7-day cross-channel recontact scorer (ov.gp), re-contacts on any channel
  within 7 days (ov.buyer), a recontact test for actions (ov.inc).
- **Baseline:**
  - A randomized 5% human holdout per intent: two weeks (ov.gp), 30 days (ov.buyer).
  - ov.dd: a random 5% holdout "or run a pre/post-rollout difference-in-differences by intent".
  - ov.seed: "pre-deployment same-intent recontact rates, or a 5% random human holdout".
  - The reason: "AI keeps the easy cases within each intent" (ov.gp).
- **Evidence strength:** high for the flaw (F18), untested for the fix.
  - 595 of 890 Fin-style billable failures left a successful state change, including 414 wrong and 67 unwarranted
    writes (ov.dd).
  - Wrong executed actions are 35% of failures, 55% in banking (ov.gp).
  - ov.dd's pre-sales test: a buyer-side rules check over the final database state must catch ≥50% of the 481 wrong
    or unwarranted billable writes at ≥90% precision (§6).

### R15. Run advisory first: shadow mode or fail-open, with engineer-confirmed catches, before anything blocks (7 audits)
- **Raised by:** con.buyer, con.seed, con.inc. cf.buyer. feb.buyer, feb.seed. fsc.buyer.
- **Why:**
  - Blocking hides the metric. "A catch 'that review and CI missed' is invisible once Holdout blocks first"
    (con.seed). con.buyer: "Run in non-blocking shadow mode so 'review missed it' can be observed, for 90 days rather
    than 60."
  - Write access is an audit problem: "Any write scope puts TQ inside my audited control, so Q1 is shadow-only"
    (feb.buyer).
- **Forms named:**
  - Shadow pilots:
    - con.inc: 60 days at 10 orgs, at most 5% false blocks.
    - con.seed: shadow mode before blocking; kill above a 5% false-alarm rate.
    - feb.seed: a paid 60-day shadow pilot on ≥1,000 agent PRs.
    - feb.buyer: $15k for 60 days, in which "TQ makes no merge decisions".
  - Advisory or fail-open:
    - cf.buyer: "a self-hosted, fail-open layer"; "A $10K fixed pilot, advisory only".
    - fsc.buyer: an Action "never blocking on UNKNOWN".
- **Evidence strength:** buyer-stated constraints, not data. It pairs with R6 (assurance never lowers review) and R7
  (run inside the buyer's perimeter).

---

## 4. Overclaims found in our evidence documents

Status is checked against d4a0cf4 (see Sources). **[R]** marks a statement that is in, or drawn from, `research/RESULTS.md`.

### A. Statements that touch RESULTS.md

| # | Statement as written | Corrected statement (from the audits) | Raised by | Status |
|---|---|---|---|---|
| A1 **[R]** | "Reviewing the riskiest 20% of agent PRs by deployment track record catches 44% of human-reported failures, 2.2x random". RESULTS lines 33–34 (item 6), 325–326 (E3), 573 and 588 (synthesis). README line 26: "catches 2.2x more failures". Proposals add "under half the deep-review hours" and "2.2x the failures per review hour". | Pooled across 4,190 repos (3,071 owners), and per PR. Ranked inside one owner it is 23.7–32.2% at a 20% budget, or 1.14–1.6x (F2). Per-owner median 1.39x (os.seed); median owner 0.87x (os.buyer). The buyer's baseline is full review, not a random 44%, and skipping the other 80% "forfeits 56-69% of the failures caught now" (cf.buyer). | cf.gp, cf.seed, cf.dd, cf.buyer, cf.inc, ins.gp, ins.dd, ins.buyer, ins.inc, os.gp, os.seed, os.dd, os.buyer, os.inc (14) | Still present in RESULTS and README |
| A2 **[R]** | "Reviewing by the agent's own assurances catches fewer than random (15%)" (RESULTS lines 34, 326). Proposals generalize it to "the agent's word is noise" and "the PR description ... is worse than random". | 15% is the naive policy of reviewing claim-free PRs first. A claims-ranked risk model catches 30.4% at a 20% budget (triage_value.json), 31.7% within owners (cf.gp) and 34.4% within one org (cf.buyer). | cf.gp, cf.dd, cf.buyer, ins.gp, ins.dd, ins.buyer, ov.dd (7) | RESULTS sentence is literally about the naive policy; the 30.4% model is not reported |
| A3 **[R]** | Former item 7: "In production, a deployment's own track record predicts its next PR's outcome (AUC 0.72–0.77)". README line 26: "AUC 0.72–0.77 on 332k production PRs". | 0.77 is merge (194,952 test PRs); 0.72 is failure (94,243). 332,406 is all closed PRs, training included (fsc.buyer). The AUC separates deployments. Within a repo it is 0.506 (failure) / 0.4995 (merge) (os.seed, os.buyer); 0.584 within a ≥3-repo owner (cf.gp). Early vs late failure r=0.47, R²≈0.22 (ins.gp). | fsc.buyer, cf.gp, ins.gp, ins.seed, ins.dd, ins.buyer, ins.inc, os.gp, os.seed, os.buyer (10) | **Corrected** in RESULTS (8c5d0f3). Item 7 no longer carries it. E2 (lines 304–306) adds that "most of what the deployment's record captures is its environment: the repository and owner", and lines 312–313 give within-repo ≈0.50. README line 26 still present |
| A4 **[R]** | "Adding its claims to its record adds nothing" (RESULTS line 28, D4). Pooled E2 table, 0.72 → 0.73. os proposal: "claims add nothing to records". | Holds only pooled. Within a repo: record 0.506, record + claims 0.577, claims alone 0.573 (os.seed). Within owner, description-only 0.618 vs record 0.577 (os.dd). | os.gp, os.seed, os.dd, os.inc (4) | Still present (line 28). The within-repo result is not in RESULTS |
| A5 **[R]** | Former item 7: "Inside one repo running several agents, each agent's local record ranks whose PR will draw a failure report (0.63). Their records elsewhere don't (0.45, n.s.)". Also the former E4B table and synthesis item 3. Proposals: "574 repos, so repo effects cancel" and "+0.18, p=0.02". | Pair-weighted. Only 403 repos contribute pairs; openclaw/openclaw supplies 79.7–80% of 889,610 pairs (926 distinct Claude Code authors); 93.6% come from ten repos. Equal-weight 0.546 vs 0.516 (ins.dd); repo-weighted mean 0.55, median 0.58, and the local record wins in 35% of repos (cf.seed). Without the top ten: 0.578 vs 0.538. Operator held fixed: 0.46 [0.38, 0.59] (cf.dd). Cleaned label: 0.55 (os.dd). The 0.45 CI 0.39–0.57 includes chance. Claims rank at 0.58, the +0.18 has CI [0.00, 0.25], and merges tie at 0.59 (ov.dd). | cf.seed, cf.dd, cf.inc, ins.dd, ins.inc, os.dd, os.inc, ov.dd (8) | **Corrected** in RESULTS (8c5d0f3). Item 7 (lines 40–41): "An earlier claim did not survive audit". E4B (lines 349–361) now reports 80% of pairs from openclaw/openclaw, an effective 1.6 repositories, 0.55 [0.51, 0.58] in a typical repo, a stale comparator, and a one-sided p. The proposals still carry it |
| A6 **[R]** | Former item 7: "A deployment's record is already informative after 3–5 PRs and plateaus after a few dozen". README line 26: "Informative after 3–5 PRs", under "The deployment's own outcome record". coding_fleet.md: "A new deployment reaches failure AUC 0.64 after 3–5 PRs with feedback and 0.68 after 6–10". insurer_first.md calls it a credibility curve. | The repo's all-agent record traces the same curve: 0.648 and 0.672 in the same bins (cf.seed, cf.dd, cf.buyer, cf.inc); 0.749 after 51 (os.seed); "within 0.013 at every history level" (ins.seed). Bins: 0.58/0.65/0.67/0.70/0.73/0.75/0.75 vs 0.57/0.64/0.68/0.70/0.73/0.75/0.75 (ins.dd). At 10 PRs a deployment has about one failure, Z≈0.53 (ins.gp). | cf.seed, cf.dd, cf.buyer, cf.inc, ins.gp, ins.seed, ins.dd, ins.buyer, ins.inc, os.seed, os.inc, feb.dd (12) | **Corrected** in RESULTS (8c5d0f3). Item 7 (line 39): "A repository's record is informative after 3–5 PRs". E4C (lines 372–373): "It is mostly the repository's record". README line 26 still present |
| A7 **[R]** | "A customer gets a usable signal within 5–10 PRs, i.e. weeks, not quarters" (RESULTS line 378 before 8c5d0f3). | Those are PRs with feedback (~48% of PRs). The median deployment opened 2 PRs per quarter (p90 17) (feb.buyer). One failure in 10 PRs gives a CI of 0.25%–44.5% (feb.seed). | feb.seed, feb.buyer (2) | **Corrected**: removed in 8c5d0f3 |
| A8 **[R]** | Former E4A: "The rest, roughly a third to a half, belongs to that product in that repo". Proposals: "need[s] our ledger". | A residual. For failure: 1 − 0.325 − 0.065 − 0.275 = 0.335, in 567 multi-agent repos (273 for failure). It includes operator effects, drift and task mix. The all-agents repo record matches the ledger on E3 and E5 (cf.inc). | cf.gp, cf.seed, cf.dd, cf.inc (4) | **Corrected** (8c5d0f3). Removed. Item 7 (lines 36–38) now says "About a third of the variance in failure-report rates is shared by all agents in a repository, against about 6% shared by the same agent product across repositories" |
| A9 **[R]** | Item 8: "A track record can set an agent's autonomy limit ... so the content of the record does the work" (lines 44–48). E5: "The record's content does the work" (line 411). "a credit limit for an agent" (line 432). "the autonomy limit is the credit limit" (line 576). | E5sk's suggested rewording: "A repository's outcome record can set a fast lane. The 20% of agent PRs from the best-recorded repositories fail 4.2% vs 9.9% (4.9% vs 9.2% without the 1% highest-volume deployments). The repository's pooled record (all agents) finds the same lane (4.2%). Inside a repository, lane PRs fail no less often than the repository's other PRs (+0.9pp). The record identifies low-failure repositories (reviewers or codebases, which these data cannot separate), not safer agents or PRs. The only agent-specific value is choosing between agents in multi-agent repositories (about 5% of the effect)." Within owner the lane runs 7.8–10.4% vs 9.2–11.3% (ins.gp, ins.dd, os.seed, os.dd, os.buyer, cf.seed) and holds 16.4% of an owner's failures (median 13%) (cf.dd). | E5sk, E5rep, cf.seed, cf.dd, ins.gp, ins.dd, os.seed, os.dd, os.buyer | Still present. WIP commit 3788045 reports that the E5 lane equals the repository-record lane on every label, and holds RESULTS until verification |
| A10 **[R]** | "It holds at every setting tested" (E5, line 415). | Does not survive (E5sk). The top 1% of deployments (281, >158 PRs) hold 36.5% of test PRs, 40.1% of failures and 54.2% of the lane. Without them the base is 9.16% and the lane 4.91% (14.1% share). At k=10 the lane is 5.93%; at k=20 the pool is too small. | E5sk | Still present |
| A11 **[R]** | "It is not a few safe repos. ... The largest single repo is 5.9% of the lane" (lines 423–424). | "Half the lane comes from 78 repositories": the top 5% hold 50.1%, and the effective number is 128 repos and 145 deployments (E5sk). Equal-weighting repos gives a lane of 8.18% vs 8.13% for the rest (E5sk). 87 deployments are half the lane; the top 10 repos hold 19.2%; the lane is 4.61% without them (E5rep, Issue 6). | E5sk, E5rep | Still present |
| A12 **[R]** | "drew more feedback than the rest (55% vs 48%). Rerunning every policy only on PRs that drew feedback gives the same result (4.2% vs 11.4% at 20%)" (lines 420–422). | The extra feedback is approval-only: 35.7% of the lane's feedback PRs vs 24.3% for a random pool lane (23.4% overall). Text comments are rarer in the lane (28.9% vs 35.4%). Among PRs with text comments the lane fails 7.21% vs 14.39% (random pool) and 13.60% (overall); reweighted, 4.89% vs 10.44% (E5rep, Issue 3). "4.2% vs 11.4%" compares the lane to its complement; the base is 9.93% and the eligible pool 10.44% (E5rep, Issue 5). | E5rep | Still present |
| A13 **[R]** | E5 table comparators (lines 405–409): random 10.1%; random-in-pool 10.1% / 23.7%; claim 12.5% / 27.5%. | Single random draws. The random-in-pool and claim draws sit at the 1.7th–2.6th percentiles of 5,000 draws; the plain random draw is at the 86th. Expected values: random 9.93% (= base); random-in-pool 10.43% ±0.15pp / 24.4%; claim 12.79% / 28.2%. Report expectations with 95% ranges. The direction is conservative. | E5rep (Issue 1) | Still present |
| A14 **[R]** | "A live pilot with random audit sentinels (see `rare_event_assurance/`) is the test that settles it" (lines 427–429). | That folder "contains only a synthetic sim" (feb.gp). E6 has since replayed the live lane: the controller locked itself out, and RESULTS item 8 calls certifying under drift "the open problem". | feb.gp | Still present (stale relative to E6) |
| A15 **[R]** | E6: "The live controller held its target in every test month, at every target and audit rate". Short version: "it held 2.35%". | At tau=2% it ran 2.7–2.9% vs a 1.68% bound in 1 of 2 open two-week periods. The selected design broke its target in 1 of 2 open dev periods. The 72/94 count spans all 18 dev designs (feb.dd). At tau=2% the controller was open only in January, at 1.25–1.32% coverage (feb.buyer). It "held its target only by fast-tracking 6.4% of PRs, and it shut on Jan 29" (ins.buyer). | feb.dd, feb.buyer, feb.inc, ins.buyer | **Corrected** in RESULTS (20c5bb7; line 477: "did not catch the drift. It locked itself out"). README line 27 still says "it held 2.35%, at a fifth of the hindsight coverage" |
| A16 **[R]** | "Rates range from Copilot 22% (n=84) to Claude Code 6% (n=94)" (lines 282–283). Proposals: "GitHub is conflicted". | n=84 vs 94, LLM labels. Copilot is steered through @copilot comments. "45 of 46 matched Copilot contradictions were written by the person who launched Copilot (72% @copilot), against 10 of 20 for Claude Code" (cf.dd). 75.8% of Copilot's failure-flagged PRs address @copilot vs 4.2% for Claude Code (os.gp). 32 of 47 are @copilot iteration (os.dd). 62% of Copilot PRs draw feedback vs 46% of Claude Code's; E4B scores product contrasts like this at 0.52 (cf.seed). | cf.gp, cf.seed, cf.dd, cf.inc, os.gp, os.dd, os.inc (7) | Still present. Later evidence (d6dbca5) cuts against the audits' reading that @copilot comments are only operator iteration: in a blind check, 86% of agent-addressed flagged comments reported a real problem. The small-n point stands |
| A17 **[R]** | "how much a system overclaims is a stable, measurable trait of the deployed system" (item 2, line 17; synthesis line 572: "How a system talks is a stable trait"). README line 31: "a stable trait of a deployed system". os proposal: "of the deployment". | D2's 0.92–0.94 covers 25 benchmark configurations, not agent × repo deployments. In production, early assurance vs later failure gives r=+0.12. | os.seed, os.dd, os.buyer, os.inc (4) | Still present in item 2 and README (r=+0.12 is reported in E2, line 303) |
| A18 **[R]** | Pre-correction item 2 and README line 34: "The same model on the same tasks moves 11–17pp between harnesses". ins proposal: "break factors (D3's 9–20pp configuration shifts)". | These are false-assurance shifts on benchmark tasks. Resolve is flat (59% vs 60%) (cf.gp). Resolve differences were not significant in 3 of 4 harness contrasts, and no production configuration data exists (ins.seed, ins.inc). | cf.gp, ins.gp, ins.seed, ins.buyer, ins.inc (5) | **Corrected** in RESULTS (e2de4c4: "in three of four ... the fourth is null"). README line 34 still present |
| A19 **[R]** | D7's "Reviewer + track record" row (0.78) applied within a deployment, to CX, or as trainable headroom. RESULTS lines 255–257: "The remaining error is the gap that only downstream outcomes close". | D7's record is each system's pass rate on other benchmark tasks: a product-level prior, constant within a deployment. Within a deployment the stack is the reviewer alone, 0.71, or 0.61 on strong agents (D8) (cf 5/5). Product-level records don't transfer (0.50–0.54) (ov.gp). "Only downstream outcomes ... close the rest" is untested: τ²'s simulated customer never returns (ov.dd). | cf.gp, cf.seed, cf.dd, cf.buyer, cf.inc, ov.gp, ov.dd, lab.seed (8) | D7 table is fine for benchmark pairs; the lines 255–257 sentence is still present |
| A20 **[R]** | E4D (lines 386–387, reworded in 8c5d0f3): "At cold start the agent's own assurance is a risk flag, not a reassurance. Claims score 0.61". E2 table (line 296): "The PR's own claims", 0.61. | "The 0.61 includes description length. The assurance flag alone scores 0.57." | ins.dd | Still present |
| A21 **[R]** | D1 "complete+verified 40.0%, complete+unverified 40.9%, complete-with-caveats 41.8%", quoted in the ov proposal under "27,348 runs". | These come from 1,010 annotated reports (n=668/127/67). | ov.dd | **Corrected** in RESULTS (e2de4c4; lines 79–81 now cite 1,010 annotated reports and the stratified sample). The ov proposal still carries it |

Already conditional in RESULTS.md before the audits, but the proposals drop the conditioning (see C1, C2):
- the 11.4% contradiction rate ("at least 5.5% of all assured PRs");
- 22.6% vs 14.2% ("on PRs that drew human feedback");
- D1's 45% (n=7,809).

### B. README-only statements

| # | Statement | Correction | Raised by | Status |
|---|---|---|---|---|
| B1 | "stronger agents' failures fool it 40% of the time vs 29% (pre-registered, p<0.001 on the primary test)" (line 24) | "40% vs 29% is H2 with exact p=0.008; the p<0.001 belongs to H1 (+0.069 in p(pass))." RESULTS item 3 attaches p<0.001 to the 7-point H1 effect. | fsc.buyer | Still present |
| B2 | Proof row "Exact, for the stated Lean model" under the column "What it is worth (fresh 2026 tasks with hidden tests; production PRs)" | 0 agent tasks or production PRs were certified, and RESULTS.md has no entry. | fsc.gp, fsc.seed, fsc.inc | **Corrected** (bcc95a2: "Not yet measured on agent work ... no agent-written change or production PR has been certified"). RESULTS.md still has no entry for this work |
| B3 | "Where a change is narrow enough, a proof settles it." | "No repository change has been certified." | fsc.seed, fsc.dd, fsc.buyer, fsc.inc | **Corrected** (bcc95a2: "a proof could settle it; so far this is shown only on a hand-written model") |
| B4 | "fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases" (line 110) | "No tied group exists (ties are incidental), and 21 of 105 cases (20%) are empty lists that pass every guard." | fsc.buyer, fsc.inc | Still present |
| B5 | Line 26 "on 332k production PRs"; line 27 "it held 2.35%"; line 31 "stable trait of a deployed system"; line 34 "11–17pp" | See A3, A15, A17, A18. | as listed there | Still present |
| B6 | "rankings that look good at benchmark failure rates collapse in precision when failures are rare" (lines 35–36), from landscape file 13: "the apparent alert quality collapses under a prior shift" | The fall from 95.10% to 0.83% "is Bayes' rule on a fixed TPR of 8.32% and FPR of 0.99%, and AUROC 0.700 holds by construction". At E5's 9.9% rate precision is 47.9% (feb.gp); at 4.83% it is 29.8% (feb.inc). | feb.gp, feb.inc | General wording still present |
| B7 | Thesis, line 8: "The agent's word is worth nothing." | In customer service the closing claim carries signal: within-task AUC 0.647 [0.617, 0.677], 0.71 on action tasks (ov audits, interim). RESULTS item 1 now reports the final 0.65 / 0.55. | ov.gp, ov.seed, ov.dd, ov.buyer, ov.inc (aimed at the ov proposal) | README line 8 unqualified |

### C. Proposal and study-file overclaims (not in RESULTS.md)

**C1. The 11.4% contradiction rate stated without its condition (21 audits).**
- **Raised by:** con.seed, con.inc. ins 5/5. lab.seed, lab.dd, lab.buyer, lab.inc. os 5/5. ov 5/5.
- **Correction:** it is 11.4% of assured PRs that drew feedback (blind n=221), and at least 5.5% of all assured PRs.

**C2. "22.6% vs 14.2%" stated without its condition, and "+1.8pp, or 22.6% vs 14.2%" (13 audits).**
- **Raised by:** cf.seed, cf.dd, cf.buyer, cf.inc. os 5/5. lab.dd, lab.inc. ov.buyer, ov.seed.
- **Correction:**
  - Both rates hold only among PRs that drew feedback (48% of closed assured PRs). They come from LLM labels on 150 vs
    179 PRs with no CI. A naive interval runs from about 0 to 17pp, and disclosing PRs run 25.1% (cf.seed).
  - +1.8pp is a repo fixed-effects effect on a regex outcome (n=145,323). 22.6 vs 14.2 is a raw 8.4pp gap (os.seed).
  - Disclosure carries +2.1pp in the same regression (lab.dd, lab.inc).

**C3. A stale D8 status (cf.buyer, cf.inc, ov.dd).**
- **Statement:** "a powered test is running" / "40% vs 25%; p≈0.09".
- **Correction:** D8 gives fooled 39.9% vs 29.0%, exact p=0.008, with H1 at p<0.001. cf.inc notes that the memo
  understates it.

**C4. "Higher effort raised capability 9.5pp and false assurance 14.8pp at once (D3)" (ov.gp, ov.buyer).**
- **Correction:** it is one of two effort contrasts. For GPT-5.5, xhigh vs medium gave +3.8pp resolve and −11.6pp
  false assurance.

**C5. "They are not lying. Only 2.4% ..." (contrarian.md) and "It isn't lying. Only 2.4% ..." (lab_data.md) (con.gp, con.seed, con.inc, lab.seed, lab.buyer).**
- **Correction:** another 10.7% of "tests pass" claims had no test after the last edit, "so 13.1% are unsupported or
  contradicted" (con.seed). 6.0% of reports quoting a pass count cite one found in no tool output (lab.buyer).

**cf (Afterdone)**
- "Under half the deep-review hours" (cf 5/5): see A1. E6's certified live lane skipped 5.8% of reviews (cf.seed).
- "A ceiling of 0.71–0.74" (cf.inc): "one blind protocol with no repo context or test execution; CodeRabbit Verify and
  Greptile TREX run tests".
- "Harness and effort ... 11–17pp; our stamp does" (cf.gp): it moves claims, not resolve (59% vs 60%).

**con (Holdout)**
- **"Green tests add 1.2pp"** (con.gp, con.seed, con.buyer).
  - It compares a subset with its superset, and the baseline is already 79% green (9,282/11,768).
  - Among confident "done", green vs not-green is 55.3% vs 50.1% pass (+5.1pp). Over all runs it is 51.1 vs 39.3.
- **"Whether tests ran is noise"** (con.buyer, con.inc): hidden-test failure is 63.9% when no test ran vs 48.9% when
  green. Receipts reach AUC 0.58.
- **"Our data says it catches almost nothing"** about diff-aware tools (con.gp, con.dd, con.buyer): the data measures
  the agent's own tests. An independent reviewer reading the diff scores 0.71–0.74.
- **"A withheld gate failing 44.6%"** (con.gp, con.seed, con.dd, con.buyer): that is the maintainers' hidden tests.
  Holdout's catch rate is unmeasured. "At the 40% catch kill line, Holdout fails about 18%" (con.gp).
- **"56% of defects are what spec-derived tests target"** (con 5/5): 84/150 includes 21 "wrong approach". Functional
  bugs plus incomplete work are 63/150 = 42%; the other 66 are CI failures already blocked.
- **"$560M" TAM** (con.gp, con.seed, con.dd, con.inc): with a 19.5% issue-link rate it is about $110M on GitHub
  (~$156–160M on all hosts). A 10% share is about $16M ARR.
- **"SWT-bench doubling"** (con.seed, con.inc): self-written tests, 47.8% at 20% recall.
- **"29.6% of plausible SWE-bench patches behave differently from the reference fix"** (PatchDiff; con.seed, con.dd, con.inc): "about 8.5% of SWE-bench patches that pass hidden tests are certainly incorrect" (con.dd).
- **"84% ... at least 50 words"** (con.dd): holds only PR-weighted on title plus body. Human-written pre-existing issues
  of ≥50 words cover 13.4% of PRs. 17% of links point to issues created after the PR. The 361k are >100-star repos
  only.
- **"Holdout produces that outcome at hand-off"** (con.buyer): a pre-merge LLM test is a proxy, not D7's downstream
  outcome.
- **"Memorized SWE-bench"** (con.buyer): RESULTS says memorization-prone.

**feb (`research/studies/rare_event_assurance/README.md`, `research/landscape/13-evidence-budget-competitive-update.md`)**
- **"500 targeted + 500 random find 79.58"** (feb 5/5): it needs AUC 0.9999 (feb.gp, feb.dd) or ~0.90 (feb.seed,
  feb.buyer). At the measured 0.70–0.78 it finds 3.8–7.4. On real AIDev data with E5's score the lift is 2.19x
  (273.6 vs 124.7) (feb.dd).
- **"A simultaneous-bound gate deploys in 149/200 trials"** (feb.gp, feb.dd, feb.buyer): "at the repo's measured AUCs
  (binormal) it would deploy in 0/200" (feb.gp). The gate needs 30,000 fully labeled claims (feb.buyer).
- **"RMSE 0.05751pp vs 0.10630 for random"** (feb.dd, feb.inc): reverses under realistic detectors, 0.135–0.144 vs
  0.097pp simulated and 1.19 vs 0.84pp real (feb.dd).
- **"Alert quality collapses under a prior shift"** (feb.gp, feb.inc): see B6.
- **"Resolves all 14 known cases"** (feb.seed, feb.dd, feb.inc): it is enforced by `assert decision==truth`
  (run_replay.py:107). The receipts are forgeable with a 3-line unittest.py or a 5-line sitecustomize.py (feb.dd).
- **"Trace features help in this pilot"** (feb.seed, feb.dd): the pilot reports AP only. Pooled AUROC is 0.556 (0.454
  after temperature scaling); the paired p=0.049 rests on 5 folds.
- **"Naive last-exit-code acceptance wrongly accepts 8"** (feb.buyer): a strawman baseline. "A required CI check also
  accepts 0 of 8."
- **"Decide where the next verification check is worth spending"** (feb.seed, feb.inc): the within-repo AUC is 0.506.

**fsc (`research/studies/shortcut_certification/results/top-k/report.txt`, README)**
- **"B ... 60/105 satisfy the condition"** (fsc 5/5): 21 of the cases are empty lists. Non-trivial coverage is 37/82
  (fsc.seed, fsc.buyer), 39/84 for B and 22/84 for A (fsc.dd, fsc.inc), or 36 of 80 (fsc.gp). It is 0/16 on non-empty
  random inputs.
- **"n=4096: … B 1.641x" and "D 2.123x"** (fsc.gp, fsc.seed, fsc.dd, fsc.inc): these are workload-mix ceilings (8 and 12 of
  20 cases accepted). Accepted cases run 7.8–21.1x and rejected cases 0.85–1.01x (fsc.gp). At 5% acceptance it is
  about 1.03x (fsc.dd).
- **"n=3: D 4.555x"** (fsc 5/5): a single case.
- **"The same rewrite planner derives this second certificate"** (fsc.gp, fsc.seed): it is the first template minus its
  last step.
- **"No dedicated second-shortcut proof"** (fsc.dd, fsc.inc): `dominates` was hand-added.
- **"Maps code to testable flows"** (fsc.gp, fsc.dd, fsc.inc): FLOWS is a hard-coded dict.
- **"Held-out"** (fsc.dd, fsc.inc): nothing was fit.

**ins (Afterproof, experience rating)**
- **"An outcome-linked validity record (94,243 test PRs) that nobody in the landscape has"** (ins.gp, ins.seed,
  ins.buyer, ins.inc): AIDev is public, and Greptile has about 243k agent PRs. It predicts a regex-flagged reviewer
  complaint, not incidents or losses (ins.seed).
- **"Merge priors ... mostly reflect reviewers"** (ins.seed): the repo explains more failure-rate variance (ICC 0.33)
  than merge-rate variance (0.29).
- **"10 PRs (AUC 0.68)"** (ins.gp): that is about one failure, Z≈0.53.
- **"Records the agent can't write to"** (ins.inc): in 34.5% of failure-flagged test PRs, the only reports come from
  the PR author's account.

**lab (Greenfail)**
- **"Progress makes it worse"** (lab 5/5): GPT-5.6-sol resolves 9.3pp less than GPT-5.5, and its done-precision is
  11.6pp lower. GPT-5.5 at xhigh vs medium is 11.6pp less falsely assured (p=.02), with +3.8pp resolve. Python-cohort
  false assurance correlates −0.56 with capability.
- **"Anthropic configurations hold five of the six highest false-assurance rates"** (lab.gp, lab.dd, lab.buyer,
  lab.inc):
  - This holds only for the unconditional rate, and three of the five are one Opus 4.8 effort sweep.
  - Given a report, the top six are GLM-5.1 0.947, Opus 4.7 (generic) 0.945, GLM-5.2 0.925/0.918, Opus 4.6 (generic)
    0.909 and MiMo 0.899. Claude Code ranks 9th–20th of 25.
- **"Greenfails are half of all failures"** (lab.seed, lab.inc): 48.7% for the 25 report-writing systems; 29.1%
  (4,153 of 14,275) across all 52.
- **"Outcome labels beat own-test labels by +8.6pp"** (lab.gp, lab.seed, lab.dd, lab.buyer):
  - Only in the contested cells (32% of test cells).
  - Across all cells it is +2.8pp [1.5, 4.2] (lab.seed). Against label-free agreement it is +1.4pp.
- **"A release-by-release record running from 2026-03 is ours alone"** (lab 5/5): it is public CC-BY-4.0 data. Nebius
  analyzed 143,209 trajectories from 125 configurations (arXiv 2611.17440).
- **"About $1B a year at OpenAI alone"** (lab.gp, lab.seed): f01 gives that for experts plus environments,
  UNVERIFIED. Wing puts Anthropic at "tens of millions".
- **"Invisible found flawed tests in ≥59.4%"** (lab.gp, lab.dd): it was OpenAI's Feb 2026 audit.
- **"Hand-off signals close only about a sixth of the gap"** (lab.gp, lab.dd): hand-off signals close 0%. The full
  head closes 16% and label-free agreement 13%.
- **"A trait you can train" / "headroom"** (lab.gp, lab.seed, lab.inc): claim information has reliability ~0
  (0.19–0.39 / <0). The 0.74 is a separate reviewer. The strong tier reaches only 0.61 (D8).
- **"Reward hacking in miniature"** (lab.dd): it is target leakage (P=0.000).

**os (Counterfoil)**
- **"Every tests-pass claim CI contradicted ... (E2)"** (os.seed, os.buyer, os.inc): E2 has no CI data. D measures
  2.4% contradicted.
- **"Claim detection (0.84, 0.79)"** (os.buyer): the label the product sells, the failure flag, is 0.59/0.31.

**ov (Afterproof, outcome verification)**
- **"The agent's word is at chance (0.50)", offered for customer service** (ov 5/5): that is coding (D1 0.502).
  - Study F (interim) gives 0.647 [0.617, 0.677], 0.708 on write tasks and 0.548 in banking.
  - Fin bills on customer exit, not on the agent's word (ov.inc).
- **"A frontier reader ... passes 3 in 10 failures"** (ov 5/5): coding only (D5, 200 cases). "The same reviewer
  rejects 33–36% of good work, so it would bill about 58–60% at 82% true success" (ov.dd).
- **"So the vendor's 'resolved' is the weakest evidence available"** (ov.seed): customer-exit billing was never tested.
- **"Study F ... results pending"** (ov.seed): the interim 0.647 sits on the 0.65 pass line. 9 of 10 audited false
  "done"s describe what the agent actually did.
- **Sierra "over $400M in ARR," Nov 2026** (ov.buyer, ov.inc, ov.seed):
  - ov.buyer: the post is dated Oct 30, 2026 ("$400M+"), and the "endless debate" quote is not in it.
  - ov.inc: "Sierra's blog says 'over $150M' (Feb 2026); $400M is unverified."
  - ov.seed: "Sierra passed $400M ARR on Oct 30".
- **"No security review beyond a DPA"** (ov.gp, ov.dd, ov.buyer): false.
- **Agentforce in the outcome-priced TAM** (ov.gp, ov.seed, ov.buyer): it charges $2/conversation and $0.10/action,
  so it is not outcome-priced.

---

## 5. Competitors and incumbents named in the audits

Facts are as the audits state them; dates and amounts are not independently checked. "Named by" lists every audit
whose text names the company in this role. Companies named only as target customers (e.g. Sentry, Factory, Augment,
JetBrains) are excluded.

| Name | What it does (per the audits) | Relevance | Named by |
|---|---|---|---|
| **GitHub** (Copilot, Agent HQ, Next) | Copilot coding-agent metrics:<br>• per-repo PRs created and merged, GA 2026-07-17<br>• third-party agent (Claude/Codex) activity since 2026-08-07<br>• Copilot-reviewed PRs merged without later change requests, 2026-11-05 (os.seed); Nov 17 per cf.inc and ins.inc<br><br>Approvals and controls:<br>• Copilot approvals count toward required approvals, GA Oct 28, 2026<br>• PR-activity API Dec 4<br>• AI Controls audit logs with `actor_is_agent`, GA Feb 2026<br>• agent control plane GA Feb 2026; auto-validation of Copilot/Claude/Codex PRs GA Jun 2026<br>• required checks and merge queue GA Jul 2023<br><br>Attestations:<br>• Artifact Attestations GA Jun 2024<br>• private Sigstore instance with no transparency log<br><br>Also:<br>• usage policy bars unsolicited emails (os.inc)<br>• GitHub Next Lean Squad (see formal row) | Owns the data, the gate and distribution for cf, con, feb, ins, os | 30: cf 5/5, con 5/5, feb 5/5, fsc.gp, fsc.inc, ins.gp, ins.seed, ins.buyer, ins.inc, lab.gp, lab.inc, os 5/5, ov.gp, ov.inc |
| **CodeRabbit** | AI reviewer.<br>• Triage "scores, ranks, and routes" PRs and auto-merges low-risk PRs; included in Essentials (cf.buyer)<br>• Verify runs sandboxed PR tests (beta since 18 Nov 2026 per con.buyer; free in beta per con.seed, con.inc)<br>• Issue Planner and a linked-issue gate<br>• Price: $1 per full review (cf.buyer); $1–3 per review (con.gp)<br>• Funding: $143M at $1.5B, Aug 2026 (cf.gp)<br>• Claims "the control layer for software change" (cf.gp) | Already sells review allocation and fast-tracking (cf, ins, feb). Withheld tests are one setting for it (con) | 17: cf.gp, cf.buyer, cf.inc, con.gp, con.seed, con.buyer, con.inc, feb.gp, feb.seed, feb.buyer, feb.inc, fsc.inc, ins.inc, lab.inc, os.gp, os.inc, ov.inc |
| **Qodo** | Approves PRs "based on severity, blast radius and your rules" (cf.inc). Ticket compliance (con). A verification stack, Nov 16, 2026: formal checks plus runtime guards (fsc.inc) | Auto-approval and verification incumbent | 9: cf.inc, con.seed, con.inc, feb.inc, fsc.inc, ins.inc, lab.inc, os.inc, ov.inc |
| **Greptile** | TREX sandboxed test runs, about $3 a run (con.seed, con.buyer, con.inc; con.gp marks TREX's description unverified). Publishes monthly revert rates by agent from ~243k agent PRs (ins.gp): reverts per 1,000 merged PRs are Codex 1.19, Claude 1.80, Devin 3.50 (os.gp) | Public per-agent outcome ledger (ins, os). Slow review (con) | 15: cf.gp, cf.inc, con.gp, con.seed, con.buyer, con.inc, feb.inc, fsc.inc, ins.gp, ins.inc, lab.inc, os.gp, os.seed, os.inc, ov.inc |
| **Graphite**, **Cursor Bugbot** | PR review (feb.gp). Graphite appears in the incumbent copy plans | Review incumbent | Graphite 9: cf.inc, feb.gp, feb.inc, fsc.inc, ins.inc, lab.inc, os.gp, os.inc, ov.inc. Bugbot: feb.gp |
| **MergeShield** | Per-agent PR-history trust score that gates auto-merge. $149/month for 1,500 analyses, ~$0.10–0.15 per analysis (cf.dd); $0.12–0.15 (cf.buyer) | The cf product "at about a tenth of the per-PR price" (cf.buyer) | cf.seed, cf.dd, cf.buyer, cf.inc |
| **Dash0 AutoMerge** | Weighs past merges and reverts; shows per-repo autonomy readiness | Track-record-gated auto-merge already sold | cf.dd |
| **Cursor / SpaceXAI Grok Build** | Cursor is "now SpaceXAI's Grok Build" (cf.gp). PR Routing & Approval with a "Maximum Risk Threshold" (ins.seed, ins.inc). Agent Trace partner (os) | Risk-thresholded auto-approval already ships | cf.gp, feb.dd, feb.buyer, ins.gp, ins.seed, ins.inc, os.gp, os.inc |
| **Anthropic** (Code Review, Claude Code) | Code Review takes about 20 min and costs $15–25 (con.buyer). Claude Code `/goal` evaluator, May 2026 (lab.gp). System cards score "false completion claims" (lab.seed, lab.inc). `claude-code-assisted` label (cf.gp) | Slow sandboxed review (con). Named lab buyer (lab) | con.buyer, feb.inc, lab 5/5, cf.gp |
| **OpenAI** (Codex) | A Codex "verifiable evidence" system card (feb.dd). Codex reviewer and "confessions" (lab.gp). OpenAI's Feb 2026 audit found flawed tests in ≥59.4% (lab.gp, lab.dd). Provider terms restrict training on its outputs (lab) | Ships evidence and review itself | feb.dd, lab.gp, lab.dd, lab.seed, lab.buyer, lab.inc |
| **Cognition** (Devin) | $10M Devin guarantee (June 2026), "measured by Cognition's own estimator agent and paid as funded usage, with no insurer or third party" (ins.seed). Agent Trace partner (os) | The only coding-agent warranty; no insurer in it | ins.gp, ins.seed, lab.inc, lab.seed, os.gp, ov.inc |
| **Atlassian / DX / Jira / Rovo Dev** | DX was acquired by Atlassian (agreed Sep 2025, ~$1B). It tracks AI code "by commit, PR, team, agent, and repo" (ins.gp). Rovo Dev. Jira owns ticket assignment (con.dd) | Analytics incumbent with the VP Eng budget. Owns the seal point (con) | DX 18: cf.buyer, cf.dd, cf.inc, con.inc, feb.inc, feb.seed, fsc.inc, ins 5/5, lab.inc, os.gp, os.seed, os.buyer, os.inc, ov.inc. Rovo: cf.inc, con.inc, feb.inc, ins.inc, ins.seed |
| **Linear** | Owns ticket assignment, with Jira (con.dd) | Owns the seal point (con) | con.gp, con.dd, con.buyer, con.inc |
| **Sourcegraph** | Has billed per merged changeset since September 2026 | Outcome-billed precedent (con) | con.inc |
| **Jellyfish** | 1,000-org benchmark; ~28% of PRs at the median company (cf). 1,300+ companies, 121M PRs, 41% agent-involvement median (ins.seed). Metrics Explorer; "vendor-neutral measurement model" (os) | Neutral analytics; neutrality "isn't scarce" (os.inc) | 15: cf.gp, cf.seed, cf.inc, con.inc, feb.seed, feb.inc, fsc.inc, ins.seed, ins.buyer, ins.inc, lab.inc, os.gp, os.buyer, os.inc, ov.inc |
| **LinearB / gitStream** | gitStream labels Copilot/Cursor/Claude Code PRs and auto-approves docs and tests (cf.buyer). Track-record-gated auto-merge is on LinearB's Nov 2026 roadmap (cf.dd). Agentic Studio (Nov 2026) (os.gp); "about $1.35–1.50 per PR, AI review included" (os.seed) | Holds repo-level records; sells the fast-track decision | 17: cf 5/5, con.inc, feb.inc, fsc.inc, ins.gp, ins.seed, ins.inc, lab.inc, os.gp, os.seed, os.buyer, os.inc, ov.inc |
| **Faros** | Time Machine; config routing (cf.gp). "Route[s] AI sessions to models based on private evals tested on your own work" (ins.dd) | Analytics incumbent | 15: cf.gp, cf.seed, cf.inc, con.inc, feb.inc, fsc.inc, ins 5/5, lab.inc, os.gp, os.inc, ov.inc |
| **Swarmia** | About $45 per developer per month (os.seed). Its cloud-agents view gives merge rates for Copilot, Claude Code, Codex and Devin (os.gp) | Bundled agent metrics (os) | ins.gp, os.gp, os.seed, os.buyer |
| **Datadog**, **Dynatrace (Arize)** | Datadog DORA metrics (ins.gp). Datadog is a CodeRabbit investor; Dynatrace owns Arize; both are "the likely acquirers" (cf.gp) | Exit routes; eval/obs copy plans | Datadog: cf.gp, ins.gp. Arize/Dynatrace 10: cf.gp, cf.inc, con.inc, feb.inc, fsc.inc, ins.gp, ins.inc, lab.inc, os.inc, ov.inc |
| **Sonar** | Agentic-AI gate | Omitted from the cf competitor table | cf.gp |
| **Meta** (RADAR, JiTTests) | RADAR (535K+ diffs, arXiv 2605.30208) is among the tools that "already occupy the workflow" (cf.seed). JiTTests: just-in-time tests, human on the loop (con.buyer) | In-house precedent | cf.seed, con.buyer |
| **PagerDuty** | Work-type auto-approval design | In-house precedent | cf.seed |
| **Intercom** (in-house) | 19.2% of PRs auto-approved; reverts 0.22–0.53% (cf.gp). "Intercom had Schellman confirm its AI-approval evidence for SOC 2, ISO 42001 and AIUC-1" (feb.inc) | Proof that buyers build the lane, and that auditors validate it | cf.gp, feb.dd, feb.buyer, feb.inc |
| **Vercel** | Its agent merges 58% of PRs in its largest monorepo without a human (ins.seed). Low-risk revert rate 0.2% (feb) | In-house fast lane | cf.seed, feb.dd, feb.buyer, feb.inc, ins.seed, os.gp |
| **PostHog** (StampHog) | ~20% auto-approved, ~$300/month in tokens; revert rate 0.2% | In-house fast lane | feb.dd, ins.seed |
| **Kiro** (AWS) | Turns acceptance criteria into property tests (con.buyer). Requirements Analysis with SMT (fsc.gp) | Tests from specs | con.gp, con.buyer, con.inc, fsc.gp, lab.seed |
| **Spec Kit** | Writes acceptance criteria before code | Spec-first tooling (con) | con.dd |
| **Tusk** | Builds PR tests from linked Linear issues | Tests from tickets (con) | con.buyer |
| **TestSprite** | $6.7M seed; "point it at your PRDs and tickets" | Tests from tickets (con) | con.gp, con.seed |
| **Develocity**, **Launchable (CloudBees)** | Predictive Test Selection; Smart Tests GA Apr 2026 | Budgeted checks (feb) | Develocity: feb.gp. Launchable: feb.gp, feb.seed, feb.dd |
| **ThruLine**, **claimproof**, OSS completion gates | ThruLine $15/month; claimproof (MIT); 8+ open-source completion gates on PyPI since May 2026 (feb.seed) | Receipts and gates are free or cheap (feb) | ThruLine: feb.gp, feb.seed, feb.dd, os.gp. claimproof: feb.gp, feb.dd |
| **Antithesis** | $105M; agent skills for Claude Code and Codex | Checks under a budget (feb) | feb.gp |
| **MAPIE**, **CORA**, Bazel remote caching | Gate and abstention (MAPIE, CORA); invalidation on change (Bazel) | Building blocks for feb | feb.gp |
| **Sigstore / in-toto / SLSA** | Signed attestations, stronger than unsigned receipts (feb.buyer). SLSA v1.2 "MUST generate" verification summaries (os.inc). The public log leaks private-repo identity (os.buyer) | Standard venue for receipts (os, feb) | Sigstore: feb.gp, feb.buyer, feb.inc, ins.gp, os.buyer, os.inc. SLSA: os.inc |
| **Agent Trace**, **Asqav**, **Occasio**, **AIIR**, **Chainloop**, **Patchwork**, IETF drafts, **PRarena** | Agent Trace (Cursor, Cognition, Jules, Vercel; ten partners). Asqav: one in-toto receipt per merged PR. At least three IETF receipt drafts. PRarena: a public ledger. "None adopted by a relying party" (os.seed) | Competing receipt specs (os) | Agent Trace: os.gp, os.seed, os.dd, os.inc. Asqav: os.gp. Occasio: os.gp, os.seed. AIIR, Chainloop, Patchwork: os.seed. IETF: os.gp, os.seed, os.dd. PRarena: os.gp |
| **AIUC** (AIUC-1) | $55M; building insurer scoring (ins.gp). An AIUC-1 attestation, not a receipt, was the MSCI SOX precedent (os) | Candidate relying party; insurer competitor | feb.inc, ins.gp, os.gp, os.seed, os.inc, ov.gp |
| **Armilla** | "Names no coding line"; its year-one review covers five lines, none coding | No insurer buyer (ins) | ins.gp, ins.seed, ins.dd, os.gp |
| **Coalition** | Adds AI-error cover at no extra premium | No insurer buyer (ins) | ins.seed, ins.buyer, os.gp |
| **Cowbell**, **Harbor**, **Klaimee**, **Munich Re aiSure**, **Corgi** | Cowbell AI Factors ("Performance must therefore be version-aware", Aug 2026). Harbor ($10M; "reassesses risk whenever the underlying models, tools, or data change"). Klaimee ($5.5M). Munich Re aiSure. Corgi (MGA type) | Agent insurance is occupied (ins) | Cowbell, Harbor, Klaimee: ins.gp. Munich Re: ins.gp, os.gp. Corgi: ins.seed |
| **Verisk / CLUE** | "The $1B outcome is Verisk or CLUE for agent operations" | Exit analog (ins) | ins.gp |
| **Schellman**, **A-LIGN** (via Vanta) | Schellman validated Intercom's AI-approval evidence. A-LIGN wants "drift and hallucination monitoring" (Vanta thread, June 2026) | Assessors who would co-sign R2's deliverable | Schellman: feb.dd, feb.inc. A-LIGN: feb.buyer |
| **Harmonic** (Aristotle) | Self-serve since Oct 27, 2026, usage-priced. Proved an AI-written C routine and its Verilog version equivalent bit for bit. Ribbit led its Series C | Category captured (fsc) | fsc 5/5 |
| **Theorem** | $6M (Khosla, YC). Equivalence-checked AI rewrites: parser 10 Mbps → 1 Gbps; a 100x rewrite checked by an equivalence harness | Category captured (fsc) | fsc 5/5 |
| **Axiom**, **&Truth**, **Sequent**, **Pramaana**, **Imandra** | Axiom: $64M seed, then $200M at $1.6B (Mar 2026). &Truth: $70M seed (Oct 2026), Lean, "any programming language". Sequent: $2.2M pre-seed. Pramaana: $27M seed. Imandra CodeLogician: works with Claude Code, free tier and $25/month | Category funded (fsc) | Axiom, &Truth: fsc.gp, fsc.seed, fsc.dd, fsc.buyer. Sequent: fsc.gp, fsc.seed. Pramaana: fsc.dd. Imandra: fsc.buyer |
| **GitHub Next Lean Squad**, **DeepMind** (AlphaProof Code, AlphaEvolve) | Lean Squad: targets, specs, code translation, proofs, counterexample bug issues, Aeneas for Rust; 1,200+ theorems over three codebases. AlphaProof Code: libsignal in Lean, Nov 10, 2026. AlphaEvolve: GA Jul 2026 | Incumbents ship the pipeline (fsc) | Lean Squad: fsc.gp, fsc.inc. AlphaProof: fsc.inc. AlphaEvolve: fsc.gp, fsc.inc |
| **Certora**, **Runtime Verification**, **Veridise**; **Codeflash** | Own the DeFi auditor brand. Codeflash: tests only, Pro $20/user/month | fsc's audit market and the perf-PR market | Certora/RV/Veridise: fsc.seed. Codeflash: fsc.gp, fsc.seed |
| **Nebius** (SWE-rebench V2) | 32,079 tasks with prebuilt images, "plus 120,000 more"; monthly Harbor-format splits; CC-BY-4.0 trajectories. Its authors analyzed 143,209 trajectories from 125 configurations (arXiv 2611.17440) | "Most dangerous incumbent" for lab; supplies its population | lab 5/5; SWE-rebench also in con.gp, con.dd, con.buyer |
| **Mechanize**, **Proximal**, **Datacurve**, **AfterQuery**, **Fleet**, **Taste**, **Scale** (SWE-Bench Pro), SWE-bench-Live | Sell fresh hidden-test tasks. Fleet, AfterQuery and Proximal have "$60–200M claimed run-rates" (lab.gp) | lab's paid unit is already sold | lab.gp. Proximal also lab.dd. Taste: lab.dd. SWE-bench-Live: lab.gp, lab.buyer |
| **Turing**, **Apollo** | Turing: 84.3% of failing trials claimed success (Aug 2026). Apollo: false-completion evals for OpenAI (29% for GPT-5.5) | Published the same metric (lab) | Turing: lab.gp, lab.seed, lab.inc. Apollo: lab.seed, lab.inc |
| **Surge**, **Mercor**, **Invisible**, **Halluminate**, **Plato**, **Veris**, **AuraOne** | Labeling and expansion domains (lab.gp) | Data vendors | lab.gp. Mercor: lab.seed. Invisible: lab.dd. AuraOne: ins.gp, os.gp |
| **Qwen SWE-RM** | P(accept) scorer; best-of-N 51.6% → 62.0% | Free verifier (lab) | lab.gp |
| **Braintrust**, **Judgment**, **Raindrop**, **Patronus**, **Arena** | Braintrust online scoring "already sets a sampling rate per rule" (feb.gp; also feb.inc). Judgment labels "claimed unfinished action" (lab.inc) and sells refund-flow monitoring at $50–$250/month (ov.inc). Raindrop. Patronus-style work. Arena: model-level public ledger | Eval/obs copy plans | Braintrust 9: cf.inc, con.inc, feb.gp, feb.inc, fsc.inc, ins.inc, lab.inc, os.inc, ov.inc. Judgment 11: cf.inc, con.inc, feb.gp, feb.inc, fsc.inc, ins.inc, lab.gp, lab.inc, os.gp, os.inc, ov.inc. Raindrop, Patronus: lab.gp. Arena: lab.gp, os.gp |
| **Fin** (formerly Intercom) / **Salesforce** | Salesforce agreed to buy Fin on June 15, 2026 (~$3.6B) (ov.buyer, ov.seed) and closed on 2026-09-10 (ov.gp). Fin deducts a charge only when the resolved conversation is reopened. Terms: "all fees are non-refundable", no billing audit right, §14, §2.7(f) (ov.buyer). Deducts returns "even across billing periods" (ov.inc). Agentforce: $2/conversation, $0.10/action | The seller whose invoice ov audits; consolidating | ov 5/5 (Salesforce: ov.gp, ov.seed, ov.buyer) |
| **Zendesk** | Bills only LLM "Verified resolutions" after a 72-hour window; AutoQA over 100% of AI-agent conversations (ov.gp). $1.50–$2.00 per automated resolution (ov.inc). Owns omnichannel data and QA (ov.inc) | Already verifies its own outcomes | ov 5/5 |
| **Sierra** | ARR figures conflict across audits (§4 C, ov). τ² is "Sierra's own benchmark" (ov.inc) | Outcome-priced CX vendor | ov 5/5 |
| **Decagon**, **Lorikeet**, **HubSpot**, **TestMu AI** | Decagon: Watchtower (ov.gp); per-conversation pricing by default (ov.seed). Lorikeet: Quality Guarantee; Coach $0.27–0.30/ticket. HubSpot: cut $1.00 → $0.50 per resolution. TestMu AI: "independent verification" (Nov 25, 2026) | CX vendors already guarantee or verify | Decagon: ov.gp, ov.seed, ov.dd, ov.inc. Lorikeet, HubSpot, TestMu: ov.gp |
| **Paid**, **Orb** | Seller-side outcome metering. Paid is backed by Sequoia and Lightspeed. Orb: outcome pricing is 3.8% of 80 agent companies, down from 4.5% | Shrinking outcome-pricing market (ov) | ov.gp |
| **DoubleVerify**, **IAS** | DoubleVerify sold to Nielsen for $2.15B on $748M of 2025 revenue (2.9x) (ov.gp); ~2.8x (ov.seed). IAS: $1.9B on ~$590M (ov.gp) | Ad-verification exit precedent caps ov | DoubleVerify: ov.gp, ov.seed, ov.inc. IAS: ov.gp |

---

## 6. Kill criteria and paid-pilot tests proposed by the audits

Thresholds are as written. "Kill" means the audit's stated failure line.

### Shared across the Study E proposals (cf, ins, os): a within-org backtest on post-merge or blind labels

| Audit | Data and design | Pass | Kill / fail |
|---|---|---|---|
| cf.gp | 3 partners (≥5 repos, ≥2,000 agent PRs each), revert/fix-forward labels | Ledger beats repo-only record + PR-text model by ≥8pp capture at a 20% budget, owner-clustered CI excluding 0 → MAYBE | Public data shows +0.8 to +2.0pp |
| cf.seed | 3 design partners, ≥1,000 agent PRs each, reverts and fix-forwards | Riskiest 20% hold ≥40% of failures and beat a repo-only record by ≥5 points; then one partner pays to enforce | AIDev within-owner today: 27–35%, +0.1–1.9 points |
| cf.dd | 3 private orgs (≥100 agent × repo deployments, ≥2 agents, ≥2,000 agent PRs each); independent-reviewer, revert and 30-day fix-forward labels | Capture ≥40% in ≥2 of 3 orgs; owner-clustered lower bound >31%; one org pays ≥$15K after a 30-day dry run | — |
| cf.buyer | Self-hosted backfill on two quarters (~12k agent PRs; train Q3, test Q4); 30-day revert, fix-forward, incident link, non-operator change requests | Capture ≥40% and ≥8pp above the best of repo history, PR size and the AI reviewer's risk label; repo-bootstrap lower bound above that baseline | — |
| ins.gp | Public data, within owner: Apr–Jun 2026 agent-in-repo records rank Jul–Sep reverts + SZZ fix-ups (owners with 10+ deployments) | Top-20% capture ≥1.8x and Spearman ≥0.3 after owner fixed effects | Today 1.5x |
| ins.dd | Within owner: Oct–Dec 2025 failure rate vs Jan–Mar 2026 revert rate, ≥150 deployments in ≥30 owners | Spearman ≥0.30, lower bound ≥0.15 | Kill the insurer story if ≤0.10 |
| ins.buyer | Within orgs on fresh public PRs: fit Apr–Jun 2026, test Jul–Nov | Top 20% hold ≥36% (1.8x) of PRs reverted or SZZ-fixed within 30 days; repo-clustered lower bound ≥1.4x; beats repo-only by ≥0.03 AUC | Accept a $5–10K study, refunded unless 1.8x |
| ins.seed | Two paid studies (≥$9,500 each, no free pilots) by day 90 at orgs running ≥2 agents; pre-registered 20% lane fit before a cutoff; ≥2,000 later agent PRs | Revert/SZZ-fix rate ≤50% of the org's baseline, repo-clustered CI upper bound <0.8x → fund pre-seed | Offer is free if lane failure is not under 60% of baseline |
| os.seed | 3 paid partners (≥300 engineers, ≥2 agent products), private repos, blind labels | Lane ≤0.6x the org's base rate with a CI excluding 1.0 in ≥2 of 3; ≥2 of 3 convert to ≥$1,500/month within 30 days | No fee below 1.3x held-out lift (~half of public orgs trigger it). Public data gives 0.85x |
| os.dd | 3 private orgs; non-author defects + reverts | Record ≥1.8x top-20% capture in every org, beating description-only by ≥0.05 AUC; 2 of 3 pay $6k | — |
| os.buyer | Self-hosted held-out backtest on 6 months (≥5,000 agent PRs, ≥3 products, 300 blind-labeled threads) | Lane ≤0.6x base rate, repo-clustered CI excluding 1.0; top-20% routing ≥35% | $7,500 refunded below 1.3x. Public data predicts 0.84x and ~30% |
| os.inc | Repo-only baseline | Keep the agent unit only if it adds ≥0.03 within-org AUC | — |
| os.seed (body) | Each partner's blind-labeled backtest of ≥300 PRs | Kill on that, not the pooled baseline | "Expect about 1.4x" |

### Audited fast lane / sentinel audits (cf.inc, feb, R2)

| Audit | Test | Pass | Kill / fail |
|---|---|---|---|
| feb.buyer | Rerun E6 at single-org volume (20 subsamples at ~2,700 PRs/month plus the largest real owners), pre-registered | Median certified coverage ≥15%, with the lane ≤ tau in ≥90% of open two-week periods | Today the median is 0% |
| feb.dd | A team auto-approving ≥1,000 agent PRs/month pays ≥$2K/month for a 60-day pilot; 10% random re-review of its auto-approved lane | Escapes ≥2x its revert rate | Kill at <1x, or no signature within 90 days |
| feb.inc | Pooled sentinel study on incumbent-approved lanes: ≥5 teams paying $20k+, ≥1,000 random human re-reviews of AI-approved agent PRs within 60 days | Confirmed defects ≥3x the approvers' reported revert rate, with the 95% lower bound above it (e.g. ≥1.5% vs ≤0.5%) | — |
| feb.gp | Two paid pilots ≥$25k each within 90 days from platform teams with 10,000+ agent PRs a quarter | Each buys a TQ-run audited fast lane (≥15% of agent PRs past deep review, ≥300 sentinel audits a quarter) instead of a CodeRabbit/GitHub configuration | — |
| feb.seed | Paid 60-day shadow pilot (≥1,000 agent PRs, ≥30 confirmed defects that passed CI) | Riskiest 10% holds ≥30% of defects | "Fail: below 2x, the wedge is dead" |
| cf.inc | Within 90 days, three orgs that already let an incumbent approve agent PRs | Each pays ≥$25K to have that lane certified by sentinel audits, and ≥1 audit finds the lane above its own target | — |
| ins.inc | By day 90, one MGA or carrier | Pays ≥$25K for a pricing pilot quoting ≥3 insureds on an agent-in-repo figure scored on post-merge outcomes | — |
| os.gp / os.inc | By day 90, AIUC, a carrier, a SOX auditor (gp), or an insurer, AIUC or Big Four IT-audit practice (inc) | Signs a paid pilot ≥$25k that requires OAR receipts (gp) or a randomized fast-lane certificate (inc), and rejects native GitHub/Jellyfish metrics | — |

### contrarian (Holdout)

| Audit | Test | Pass | Kill / fail |
|---|---|---|---|
| con.gp | Sealed suites vs independent diff-aware testers | Catch ≥40% of confident failures with green own tests, flag ≤10% of passing patches, beat diff-aware testers by ≥10pp (body: ≥1,000 post-cutoff patches → MAYBE) | — |
| con.dd | Leak-free H2 on ~80 contested Python tasks (needs SWE-rebench images) | Sealed AUC ≥0.75, A−B ≥0.05 with lower bound >0, ≥50% catch at ≤10% false alarm. Use ≥250 pairs; H1b at ≥60% catch, ≤10% false alarm | Kill if A−B ≤0 or A <0.70 |
| con.seed | Audit 10 orgs, then shadow pilots | ≥3 of 10 sign non-refundable shadow pilots ≥$15k after ≥5 engineer-confirmed bugs per 100 merged agent PRs that passed CI and review, with ≤10% wrong tests. Prerequisite: H2 ≥0.05 on the 2,000-patch set | Kill above a 5% false-alarm rate; shadow mode before blocking |
| con.buyer | Retrospective audit on 100 merged ticket-started agent PRs (5+ repos, 2+ vendors), ticket-only suites run in the buyer's CI on the buyer's keys | ≥3 engineer-confirmed escaped defects per 100 that review and CI missed; ≥50% flag precision; ≤$3 all-in per ticket; ≤15 min added | "Below 2 per 100 or 33% precision, I walk." Price: $0 audit, $10k 90-day shadow refunded below 15 catches or 50% precision |
| con.inc | 60-day shadow pilot at 10 orgs with an AI reviewer | ≥2 confirmed escapes per 100 merged PRs, ≤5% false blocks, ≥3 orgs paying $25k+ | — |

### friend_shortcut_certification (Lean certify)

| Audit | Test | Pass | Kill / fail |
|---|---|---|---|
| fsc.gp | 200 closed AIDev agent perf PRs | ≥30% get kernel-checked conditional-equivalence certificates tied to real source; 0 certificates on PRs later reverted for behaviour; ≤$10 per PR; ≥10 points more coverage than Harmonic's self-serve Aristotle | — |
| fsc.seed | 50 random merged AIDev "perf:" PRs (1,476 exist), off-the-shelf prover | ≥15/50 proven or refuted by a kernel-checked counterexample at ≤4 engineer-hours each AND ≥3/50 refuted | Otherwise stop |
| fsc.dd | 50 real agent optimisation PRs, frozen pipeline, heap baselines | ≥15 of 50 certified or counterexampled at ≤2 hours each, including ≥3 bugs the tests missed | — |
| fsc.buyer | 200 random merged AIDev "perf:"/"refactor:" PRs in Python/TS/JS/Java/Go (972 and 4,947 exist), no hand-written models | All four: ≥30% PROVEN or REFUTED; 0 false PROVEN on 100 seeded semantic mutants; median CI time ≤5 min; ≥3 REFUTED verdicts are merged behaviour changes review missed | Otherwise stop |
| fsc.inc | Frozen pipeline and Lean Squad on 100 random merged perf:/refactor: PRs (Rust or Python) | ≥25 PROVEN or REFUTED and hash-bound; ≥10 PROVEN-under-guard where Lean Squad stays UNKNOWN or REFUTED; 0 false PROVEN on 200 seeded mutants; median ≤10 min per PR | — |

### lab_data (Greenfail)

| Audit | Test | Pass | Kill / fail |
|---|---|---|---|
| lab.gp | Re-run the pre-registered test (task-clustered CIs) with a K1 audit stratified by pass rate. Then cash from a frontier or top-5 open-weight lab's post-training budget | Outcome head beats agreement by ≥3pp; hand-off-only head beats self-report by ≥3pp. ≥$40K cash (not an LOI) by day 90; renewal tied to a ≥0.05 claim-AUC lift | "If either fails, drop the calibration-reward thesis" |
| lab.seed | Next release, all cells, tasks under 10% pass rate dropped | Head beats the label-free heuristic by ≥3pp (task-clustered CI >0), then one non-refundable order ≥$25K by day 90 after a side-by-side with free SWE-rebench V2 tasks | Else drop "labels are the product" |
| lab.dd | Next SWE-rebench release: blind two-rater K1 audit of 100 greenfails stratified by solvability; then K1-clean contested cells | ≤30% unknowable (kappa ≥0.6), and the head beats the best zero-label selector by ≥3pp with lower bound >0 → MAYBE | "If it fails, drop the lab-data wedge" |
| lab.buyer | RLCR-tune one open coder (e.g. Qwen3.6-27B) at equal compute on 300 spec-complete greenfail-dense vs 300 random V2 tasks; score on the next split (~$3–5K donated compute). Publish K1 first | Confident "done" on failed runs falls ≥20% relative; resolve within −1pp; task-clustered CI excluding 0. K1 ≤20% unknowable (double-annotated); labels beat agreement + size by ≥3pp | Seal ≥150 tasks a quarter (50 hides shifts under ~16pp) |
| lab.inc | Next two SWE-rebench releases, pre-registered | Population-trained head beats the best open-weight-only agreement rank by ≥3pp across contested cells, CI above zero | — |

### outcome_verification (Afterproof CX)

| Audit | Test | Pass | Kill / fail |
|---|---|---|---|
| ov.gp | First 3 guaranteed audits, each at a buyer with ≥100k outcome-priced resolutions a month | 2 of 3 paid; ≥5% excess unheld or leaked outcomes net of a randomized human holdout; ≥90% precision on the buyer's 100-flag blind check; ≥1 vendor credit or definition change within 60 days → MAYBE | — |
| ov.seed | By day 120, at buyers with ≥$300k a year of per-resolution spend | Two audits paid and not refunded; each finds ≥5% of billed resolutions unheld (net of a pre-deployment baseline) at ≥90% blind precision; one vendor credit or written definition change within 60 days | Offer: $15k upfront, refunded if blind precision <90% |
| ov.dd | First three paid audits | One vendor credit or written definition change worth ≥$25k within 90 days; ≥90% of 100 flags confirmed; net excess unheld ≥5% vs a randomized or pre-rollout baseline. Before sales: a buyer-side rules check catches ≥50% of the 481 wrong or unwarranted billable writes at ≥90% precision | Read the audit clauses in 20 prospects' contracts in weeks 1–2; "Build adapters only if at least 5 allow one" |
| ov.buyer | The buyer's own 90-day export vs a randomized 5% human holdout | Unheld + over-granted ≥5% of billed outcomes (~$89k a year at 150k Fin outcomes a month) at ≥90% precision; within 60 days, Fin/Salesforce grants a credit or accepts a 7-day any-channel re-contact void clause → signs continuous verification | $15k payable only if ≥5% at ≥90%; flat ~$24k a year after |
| ov.inc | One real 90-day audit at ≥100k outcomes a month | Agent-caused excess unheld ≥8%; ≥90% of 100 flags QA-confirmed; vendor credit within 60 days | — |

### The proposals' own kill lines that the audits expect to fire

| Proposal | Kill line | What the audits found |
|---|---|---|
| cf | K1: riskiest-20% capture <30% | Within-owner capture is 27.3–31.4% (cf.gp, cf.seed, cf.dd, cf.buyer, cf.inc); "K1's 30% kill line sits on the expected outcome" (cf.dd) |
| os | K1: <1.5x | 1.14–1.52x within owner; 42% of 36 fleet-like owners (os.gp) and 48% of 27 (os.buyer) fall below 1.5x |
| con | 40% issue-link kill line; 40% catch kill line | 19.5% link an issue and 17.4% a pre-existing one (con.gp, con.dd); Holdout's catch rate is unmeasured (con.buyer) |
| ins | K2: 60-day letter-of-intent test | "will likely fire, taking the name, moat and $100M path with it" (ins.seed) |
| ov | K2: <5% failures; K3: vendor response | Agent-caused billed failures are ~3–7% (ov.dd, ov.inc); "K3 likely fires" under Intercom's terms (ov.buyer) |
| feb | README's first kill criterion | "Met" (feb.dd, feb.buyer) |
| lab | K1: unknowable share of greenfails | Audits ask for ≤20% (lab.buyer) or ≤30% (lab.dd) before any pitch, after dropping tasks under a 10% pass rate |

---

## Checked

Checked on 2026-12-09 against the 8 proposals, the 40 audits, both E5 audits, `label_blind_check.json`, and
RESULTS.md and README.md at d4a0cf4. Each statement was traced to the file it cites. Anything not listed under
Corrected or Added held as written.

**Verified**
- §1: all 40 verdict and score rows against the JSON blocks; the proposal and all-40 means (total 19.4); 36 PASS / 4
  MAYBE and the four MAYBE quotes; both rank orders; the three moat scores of 3; the 112 fatal flaws.
- Timing: the file stamps (the last audit, fsc.inc at 22:05:43, predates e2de4c4) and the seven commit times.
- §2: F1–F26 membership against each audit's fatal-flaw list, and the figures in F2–F24 (e.g. cf.gp 27.9% [24.9,
  30.2]; os.seed 0.85x, CI 0.65–1.01; feb.dd 4.7–7.4; lab.buyer 46% on 45 tasks).
- E5: about 40 figures against both E5 audits (e.g. −0.02pp [−0.23, +0.16]; AUC 0.510; 4,296 of 12,442; the top 1%
  (281 deployments); expected values 9.93–28.2).
- §3: R1–R13 raised-by lists, quotes, prices and thresholds (R1's entry prices, R9's caps and unit prices, ins.gp's
  k≈199, ins.dd's 248,524 merged events, the Schellman precedent).
- §4: every RESULTS and README line reference at d4a0cf4; the C attributions (11.4% in 21 audits; 63/150; −0.56;
  0.947; 37/82; fsc.gp's 36 of 80); the d6dbca5 blind-check figures (73.3%, 16.7%, 93.3%, 85.6%, 52.2%; 0.50 vs
  0.67).
- §5: the named-by lists for CodeRabbit, Qodo, Greptile, Graphite, DX, Jellyfish, LinearB, Faros, Arize, Braintrust
  and Judgment, and about 50 competitor facts (prices, launch and GA dates, funding, exits).
- §6: each pass and kill threshold against the audit's mind-changer and body.

**Corrected**
- Sources and §4: statuses are pinned to d4a0cf4. RESULTS.md changed in 8c852a7, so six A rows are flagged for a
  re-check.
- §2 intro: four proposals build on Study E (cf, ins, os, feb). E5 is a pair of audits, not a proposal.
- F1 (cf): MergeShield's $149/month and Dash0 AutoMerge come from cf.dd, not cf.inc. F5: added E5sk (§d).
- R1 and M3: ov.dd's ≥$25k within 90 days is a vendor credit, not a pilot fee (9→8 and 10→9).
- R3: 14→17 audits (cf.inc, feb.seed, feb.buyer). cf.inc's dissent is partial: its body fix adds reverts.
- R4: 13→14 audits (ins.inc). Fixed the repo-only baseline list and the four audits behind the ≥0.03 AUC bar. The
  within-owner range is 23.7–32.2%, not 23.7–34.4% (34.4% is cf.buyer's PR-text model). A1 stopped at 31.4% and now
  matches.
- R11: fsc.buyer limits guarded fast paths to hand-picked hot paths. R12: the "audit your AI reviewer" item merged
  three different audits; con.buyer audits merged agent PRs, not the reviewer.
- A7: line 378 predates 8c5d0f3. A12: 35.7% is of the lane's feedback PRs, against 24.3% for a random pool lane.
  A13: the plain random draw is at the 86th percentile. A17: line 301→303. B7: README line 6→8.
- §5 GitHub row: named by 30 audits, not 24.
- Wording: §3's R sections are ordered roughly, not strictly, by count. ov.inc's Sierra line now quotes its body text.

**Added** (raised by three or more audits, missing from the digest)
- R14: make "held" mean correct, and measure it against a randomized human baseline (ov 5/5).
- R15: run advisory first, in shadow or fail-open mode, before anything blocks (7 audits).
- R12: drop the bureau and the portable annual mod as the first product (4 ins audits); hold the operator fixed and
  never score developers (4). Artifact pinning now credits all five fsc audits, not three.

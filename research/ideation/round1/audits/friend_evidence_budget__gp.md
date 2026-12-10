# GP audit: evidence budgets for agent release claims (co-founder track)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

## 1. Verdict

**PASS.** Every usable part ships at GitHub, CodeRabbit or Gradle, or is free code, and the positive results rest on a synthetic detector with AUC 0.9999. Keep the random sentinel audits as the measurement layer of the E5 autonomy-limit pitch. They are not a company.

**E4 and E5 make the sentinels necessary and the rest of the track redundant.**
- E5's fast lane fails 4.2% of the time, against 10.1% for a random lane. A lane that skips review loses its labels, and E5 names sentinels as the test.
- E5 got that lane from outcome records alone, with no receipts, Merkle tree or gate.
- The proposal's unit, the agent's claim, points the wrong way. At cold start, claims predict failure at 0.61, with more assurance meaning more failures (E4-D). A lane built on claims fails 12.5% of the time (E5).

## 2. Scores

| Dimension | Score | Why |
|---|---|---|
| Wedge | 3 | Real buyer (platform teams approving agent PRs), but five features and no single paid job. The job buyers pay for, fewer deep reviews at a known failure rate, is E5's |
| Moat | 2 | Outcomes don't pool: records from other repos predict at 0.50–0.54 (E2), failure records at 0.51 (E4). The estimators and hashing are textbook |
| Frontier novelty | 2 | GitHub, CodeRabbit, Develocity and Braintrust each ship a leg today. The rest is a sprint |
| Evidence | 3 | Honest and reproducible, but there is no modern agent or buyer in the track: Beta-distributed scores, 30 authored fixtures and 362 reports from 2024 Llama agents |
| Founder fit | 5 | Rigorous statistics and honest kill criteria. Sandboxed, signed execution and enterprise selling are not shown |
| Fundability (Q1 2027) | 2 | No seed lead funds a sampling estimator plus receipts against GitHub and a $1.5B CodeRabbit |

## 3. Fatal flaws

1. **Feature, not company.** Each leg already exists:
   - *Invalidation on change:* GitHub required checks run on the head commit, and merge queue (GA July 2023) tests the combined change, catching the Merkle fixture where both branches pass and the merge fails.
   - *Signed binding*, which the prototype lacks: GitHub Artifact Attestations (GA June 2024).
   - *Budgeted checks:* Develocity Predictive Test Selection and Launchable (CloudBees).
   - *Risk routing of PRs:* CodeRabbit Triage ($1.5B, August 2026).
   - *Automatic validation of agent PRs:* GitHub, for Copilot, Claude and Codex PRs (GA June 2026).
   - *Claim receipts:* claimproof (MIT) and ThruLine ($15/month).

   `protocol.json` itself concedes that a digest cache "can provide equivalent identity guarantees".
2. **The targeting value comes from someone else's ranker, and that ranker is weak.**
   - `run_budgeted_audit.py` scores visible failures with Beta(8,2) and passes with Beta(1,10), which gives AUC 0.9999.
   - I re-ran its policy (500 targeted plus 500 random checks; binormal scores; 200 populations of 100,000 at a 0.1% failure rate) at the founders' measured AUCs. It finds 5.5 failures with the D5 reviewer (0.74) and 7.3 with D7's reviewer plus track record (0.78), against 79.58.
   - Within a repo, track records rank PRs at about 0.50 (E2). The working ranker is the AI reviewer that CodeRabbit, Copilot and Cursor sell.
3. **Wrong unit, wrong regime.**
   - Receipts on the agent's own tests score 0.58, 0.52 and 0.53 (D1, D6, D7). Green, claimed-passing, "done" runs still fail hidden tests 44.6% of the time.
   - TQ's receipts bind an approved suite instead, but for new agent work that suite is the hidden test nobody has in advance.
   - Receipts stop stale or faked evidence, the 2024 failure mode; frontier failures are "invisible to themselves" (RESULTS.md).
   - Real failure rates are 9.9% (E5) to 44.6% (D1), not the 0.1% the rare-event math assumes.

## 4. Fixable flaws

- **Synthetic detectors.** Refit the audit and gate simulations to the D5, D7 and E5 score distributions at E5 base rates. At AUC 0.74, a 90%-precision alert cannot exist at a 1% prior: precision is about 14% even at 1% recall.
- **Statistics one customer can't reach.** Estimating a 4.2% lane to ±2pp takes about 387 random audits per window, and confirming a 2.5% target with zero failures takes 119. Target fleets with at least 10,000 agent PRs a quarter.
- **Rebuilding GitHub.** Drop `receipts.py` and `merkle.py`. Ingest required-check, merge-group and attestation results instead.
- **Claims as the unit.** Make the unit the deployment (agent × repo × harness), and use claims only as a negative risk feature.
- **No buyer contact.** Pitch a priced offer to 10 platform teams before more code.

## 5. Overclaims

- **"500 targeted + 500 random find 79.58"** (README). That needs a near-perfect detector. At AUC 0.74–0.78 the policy finds 5.5–7.3: recall 5–7%, not 79.64%.
- **"a simultaneous-bound gate deploys in 149/200 trials"** (README). The scores come from Beta(8,2) and Beta(1,10) (`risk_gate.json`). At the repo's measured AUCs (binormal), it would deploy in 0/200.
- **"the apparent alert quality collapses under a prior shift"** (`13-…md`). The fall from 95.10% to 0.83% is Bayes' rule on a fixed TPR of 8.32% and FPR of 0.99%, and the AUROC of 0.700 is invariant by construction. At E5's real 9.9% failure rate, the same threshold gives 47.9% precision.
- **"A live pilot with random audit sentinels (see `rare_event_assurance/`) is the test that settles it"** (RESULTS.md, E5). That folder contains only a synthetic simulation. E6 (`certified_autonomy.py`) has no results yet.

## 6. What would change my mind

Two paid pilots of at least $25k each, signed within 90 days, from platform teams running 10,000+ agent PRs a quarter. Each must buy a TQ-run audited fast lane rather than a CodeRabbit or GitHub configuration, with at least 15% of agent PRs past deep review and 300+ sentinel audits a quarter. That shows buyers pay a neutral party for measurement. Fewer than two, and the PASS stands.

## 7. What I'd steal

- **Eval company:** mix top-risk scoring with a random sentinel slice and report Horvitz–Thompson rates; the sales slide is 7.958% naive against 0.09994% true. Use the 53,868-negatives arithmetic on customers demanding rare-event SLAs.
- **RL-environment company:** the fixture list as reward-hacking environments: weakened tests, a failing command behind a green pipeline, printed fake results, narrowed scope, and branches that pass alone but fail merged.

## 8. Portfolio-overlap map

| Part | Who already does it, or will within 12 months |
|---|---|
| Evidence attached to claims | claimproof; ThruLine; Judgment's "Fixes Without Evidence"; GitHub agent validation |
| Invalidation on change | GitHub required checks and merge queue; Bazel remote caching |
| Signed binding | GitHub Artifact Attestations / Sigstore |
| Checks under a budget | Develocity PTS; Launchable; CodeRabbit Triage; Antithesis ($105M, agent skills for Claude Code and Codex); PR review by Cursor Bugbot/Graphite, Copilot and Codex |
| Random audits and rates by workflow | My eval company: Braintrust online scoring already sets a sampling rate per rule, so HT weights are a sprint |
| Gate and abstention | MAPIE; CORA |
| Autonomy policy | GitHub agent control plane (GA Feb 2026) with block/approve policies per agent operation (Sep 2026); merge rights are one ruleset away |
| Claim → artifact → outcome pairs | My RL-environment company and the labs want these as reward labels; selling them costs an assurance vendor its neutrality |

**The $1B outcome** is a neutral system of record that sets and audits agents' merge and deploy rights across vendors. It would rest on E5 records, sentinel-audited lane rates and signed evidence that auditors accept. GitHub owns the substrate, and CodeRabbit sells the control layer. Evidence budgets alone make a $10–40M tuck-in.

```json
{"path": "research/ideation/round1/audits/friend_evidence_budget__gp.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["Feature, not company. GitHub required checks and merge queue (GA Jul 2023) test the combined change, which covers the Merkle merged-branch fixture. Also shipping: Artifact Attestations (GA Jun 2024), auto-validation of Copilot/Claude/Codex PRs (GA Jun 2026), CodeRabbit Triage ($1.5B), Develocity PTS, Launchable, claimproof and ThruLine. protocol.json concedes a digest cache gives equivalent identity guarantees", "The targeting value comes from someone else's weak ranker. The sims draw scores from Beta(8,2) vs Beta(1,10) (AUC 0.9999). At the founders' measured AUCs of 0.74-0.78 the 500+500 policy finds 5.5-7.3 failures, not 79.58, and track records rank PRs within a repo at about 0.50 (E2)", "Wrong unit and wrong regime. Receipts score 0.58/0.52/0.53 (D1/D6/D7), and 44.6% of green, claimed-pass runs fail hidden tests. Claims point the wrong way (0.61 at cold start; the claim lane fails 12.5% vs 10.1% for random). Real failure rates are 9.9-44.6%, not 0.1%"], "top_fix": "Fold the sentinel-audit accounting into the E5/E6 autonomy-limit pitch as its measurement layer. Refit the audit and gate sims to D5/D7/E5 score distributions at E5 base rates. Replace receipts.py/merkle.py with ingestion of GitHub required-check, merge-group and attestation results", "mind_changer": "Two paid pilots of at least $25k each, signed within 90 days, from platform teams with 10,000+ agent PRs a quarter. Each buys a TQ-run audited fast lane (at least 15% of agent PRs past deep review, at least 300 sentinel audits a quarter) instead of a CodeRabbit/GitHub configuration", "steal": "Eval co: random sentinel slice plus Horvitz-Thompson rates in online scoring (the slide: 7.958% naive vs 0.09994% true), and the 53,868-negatives arithmetic for rare-event SLA requests. RL co: the fixture list (weakened tests, failing command behind a green pipeline, printed fake results, narrowed scope, merged-branch failure) as reward-hacking environments", "overclaims": ["'500 targeted + 500 random find 79.58': this needs an AUC-0.9999 detector. At the measured AUCs of 0.74-0.78 the policy finds 5.5-7.3, so recall is 5-7%, not 79.64%", "'a simultaneous-bound gate deploys in 149/200 trials': the scores come from Beta(8,2) vs Beta(1,10). At the repo's measured AUCs (binormal) it would deploy in 0/200 (about 14% precision at 1% recall at a 1% prior)", "'the apparent alert quality collapses under a prior shift': the fall from 95.10% to 0.83% is Bayes' rule on a fixed TPR of 8.32% and FPR of 0.99%, and AUROC 0.700 holds by construction. At E5's 9.9% rate, precision is 47.9%", "'A live pilot with random audit sentinels (see rare_event_assurance/) is the test that settles it': that folder contains only a synthetic sim, and E6 certified_autonomy.py has no results yet"], "summary": "PASS. Receipts, freshness checks, budgeted checks and gating already ship at GitHub, CodeRabbit, Develocity, Launchable and Braintrust, or exist as free code. The positive results rest on an AUC-0.9999 synthetic detector: at the founders' measured AUCs, 5.5-7.3 failures are found, not 79.58. E4/E5 make random sentinels necessary for autonomy limits, but show the claim unit is noise. Keep the sentinels as E5's measurement layer; alone this is a $10-40M tuck-in."}
```

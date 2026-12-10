# Incumbent audit: evidence budgets for agent release claims (`friend_evidence_budget.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09. I checked README numbers against the JSONs, re-ran the audit policy at measured AUCs, attacked `tq/receipts.py` in a scratch directory, and read vendor pages.*

## 1. Verdict
**PASS.** Every part except random re-review of approved PRs already ships on GitHub or in this year's approval products, and that part is a sprint. The role I can't copy, a neutral auditor of AI approvals, is not what this proposal sells.

**E4–E6 strengthen the sentinels and weaken the product.** Failure risk is local (E4: 0.63 in the same repo vs 0.45 in other repos), and E5's 4.2% lane needs only PR history that GitHub and Jellyfish already hold. E6's sentinels stop drift (2.35% vs 3.37%) but certify only 6.4% of PRs, against 29.9% in hindsight.

## 2. Scores
- **Wedge 3.** Five features. The job buyers pay for is safe auto-approval. Qodo (November 18, 2026), Cursor and LinearB sell it. Vercel (58% of PRs in its largest monorepo) and Intercom (19.2%) built it in-house.
- **Moat 2.** `protocol.json` concedes "a correct Git/digest-based dependency cache can provide equivalent identity guarantees". The local history E5 needs already sits in GitHub, Jellyfish and LinearB.
- **Novelty 2.** Merge queue (GA 2023) invalidates stale evidence, Attestations (GA 2024) sign it, Claude and Codex PRs are validated by default (GA June 2026), and Qodo re-checks every commit. The missing piece, random re-review of auto-approved PRs, is one sprint.
- **Evidence 3.** Numbers match the JSONs, but positives rest on a stipulated detector and 16 fixtures checked by `assert decision==truth`; E6, the only real-data support, imports none of this code.
- **Founder fit 5.** Rare rigor. No hermetic execution, signing, SOC 2 or sales capacity.
- **Fundability 2.** No customer, and the source forbids claiming "first" or "only".

## 3. Fatal flaws
1. **The trust boundary is mine, and the prototype doesn't hold it.** `run_contract` runs `-m unittest` from the agent's workspace and hashes only the declared paths, so a 3-line `unittest.py` placed there returned `status=pass` for a broken `app.py`. My hosted runners already prevent this. Once fixed, a receipt is worth only what a required check on the head commit is worth: replay-all is right on all 14 fixtures by construction, and reuse saved 3 replays (about 0.14 s). Receipts catch fabrication, only 0.6% of banking action claims (Study F).
2. **The allocator runs on my signal.** Within a repo, the deployment record ranks failures at AUC 0.506. The only PR-level ranker is AI review (D5: 0.71–0.74), which CodeRabbit, Qodo, Copilot and Claude Code Review sell. At AUCs of 0.70–0.78, the 500+500 policy finds 3.8–7.3 failures, not 79.58.

## 4. Fixable flaws
- **Execution.** Consume required-check results on the merge-group commit, verify Sigstore attestations against the workflow identity, and keep my attack as a regression test.
- **Detectors.** Refit to D5 and E5 scores at 4.8–9.9% base rates. At AUC 0.78 and 4.8%, the mix finds 250 failures vs 48 for uniform audits, but its Horvitz–Thompson (HT) error is worse (0.99 vs 0.65pp). Publish the break-even AUC.
- **Outcome.** E6 certifies human-reported failures (4.8%); buyers track reverts (0.2% for Vercel's low-risk PRs, 0.22–0.53% at Intercom). Re-run E6 on 14-day reverts and follow-up fixes.
- **Buyer.** Teams that auto-approve 19–58% won't pay to hear "6.4%". Sell to the change-management control owner. Intercom had Schellman confirm its AI-approval evidence for SOC 2, ISO 42001 and AIUC-1.
- **Unit.** Claims point the wrong way (AUC 0.61 at cold start; a lane built on claims fails 12.5%). Use agent × repo × harness.

## 5. Overclaims
- **"500 targeted + 500 random find 79.58."** Needs the stipulated Beta(8,2)/Beta(1,10) detector (AUC ≈0.91 in my rerun). At the measured 0.70–0.78, it finds 3.8–7.3.
- **"Its RMSE is 0.05751 percentage points, versus 0.10630 for random auditing."** At 0.70–0.78 this reverses: 0.12–0.15pp vs 0.09–0.10pp.
- **"Receipt/replay resolves all 14 known cases without an unsafe acceptance."** Enforced by `assert decision==truth` (`run_replay.py`:107), and the receipts are forgeable.
- **"the apparent alert quality collapses under a prior shift"** (file 13). Bayes' rule on a fixed TPR of 8.32% and FPR of 0.99%. At the observed base rates (9.9% and 4.83%), precision is 47.9% and 29.8%, not 0.83%.
- **"The live controller held its target in every test month, at every target and audit rate"** (E6). At a 2% target it broke target in 1 of 2 open two-week periods, fast-tracking 1.3% of PRs.
- **"decide where the next verification check is worth spending."** The within-repo AUC is 0.506.

## 6. What would change my mind
A pooled sentinel study on incumbent-approved lanes: at least 5 teams paying $20k or more, and at least 1,000 random human re-reviews of AI-approved agent PRs within 60 days. I change my mind if confirmed defects run at least 3× the approvers' reported revert rate, with the 95% lower bound above it (for example ≥1.5% vs ≤0.5%).

## 7. Steal
E6's loop, shipped as "certified auto-approval": a random 5% holdout with logged inclusion probabilities and 1/π weights (it keeps 95% of the savings), re-certification every 14 days that can close the lane, and a right-censoring lag, because failing PRs close later (1.2 vs 0.4 days). Also the 53,868-negatives arithmetic to refuse rare-event SLAs, and the fixtures as RL reward-hacking tests.

## 8. Copy plans

| Incumbent | Copy in 6–12 months | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Agent HQ ruleset: auto-merge on a good per-repo agent record and green merge-group checks; random X% to required review; escape rates per agent | All agents' PRs, runners, attestations, rulesets, control plane (GA February 2026), bundling | Copilot is a producer; findings go back to the agent ("attempts to resolve them before finalizing"); no GitLab or Bitbucket | Cover every forge; publish escape rates per vendor |
| Frontier lab (Claude Code, Codex, SpaceX's Cursor) | Signed evidence bundles in agent reports; a holdout in Cursor's approval agent; RL on the fixtures | Agent loop, transcripts | Self-grading; own agent only; no post-merge outcomes; stronger agents fool reviewers more (D8) | Never sell outcome pairs to labs |
| CodeRabbit / Greptile / Graphite / Qodo | Sentinel holdout and an approval-quality view on existing auto-approval (one quarter) | Apps on every forge; PR-level risk score | Exposing their own false approvals; Graphite belongs to SpaceX through Cursor | Audit approvers; never become one |
| Faros / LinearB / Jellyfish / DX | Per-agent, per-repo autonomy limits; gitStream rule "approve if record ≥ X, sample 5%" | Outcome history (Jellyfish: 100M+ PRs); VP Eng budget | No execution or signed evidence; DX belongs to Atlassian (Rovo Dev) | Sit in the merge path |
| Braintrust / Arize (Dynatrace) / Judgment | Rebrand: per-rule sampling exists, so HT-weighted rates are a sprint | Sampling, judges, review queues | Not in the merge path; wrong buyer; traces add +0.035, n.s. (D5) | Never pitch as evals |

**Single best defense: be the independent auditor of AI approval, not another approver.** Certify each agent × repo lane with random sentinel re-reviews, logged inclusion probabilities and 14-day re-certification, across every forge and approver (Copilot, Qodo, CodeRabbit, Cursor, in-house tools). Deliver the result as control-testing evidence that a SOC 2, ISO 42001 or AIUC-1 assessor co-signs. Every incumbent above either builds the agent or sells the approval, so none can credibly certify its own lane.

```json
{"path": "research/ideation/round1/audits/friend_evidence_budget__incumbent.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["The trust boundary belongs to incumbents, and the prototype doesn't hold it: run_contract runs -m unittest from the agent's workspace and hashes only declared paths, so a 3-line unittest.py returned status=pass for a broken app.py. Once fixed, a receipt is worth only what a required check on the head commit is worth; replay-all is right on 14/14 by construction, and receipts saved 3 replays (~0.14 s)", "The allocator runs on incumbents' signal: the deployment record ranks failures within a repo at AUC 0.506; the only PR-level ranker is AI review (D5 0.71-0.74), which CodeRabbit, Qodo, Copilot and Claude Code Review sell; at AUC 0.70-0.78 the 500+500 policy finds 3.8-7.3 failures, not 79.58"], "top_fix": "Re-scope to the independent auditor of AI-approved lanes: consume required-check results and Sigstore attestations instead of executing checks, re-run E6 on reverts and follow-up fixes, and sell sentinel-certified lanes as change-management control evidence co-signed by an assurance firm", "mind_changer": "Pooled sentinel study on incumbent-approved lanes: at least 5 teams paying $20k+ and at least 1,000 random human re-reviews of AI-approved agent PRs within 60 days; confirmed defects must run at least 3x the approvers' reported revert rate, with the 95% lower bound above it (e.g. >=1.5% vs <=0.5%)", "steal": "E6's loop as 'certified auto-approval': a 5% random holdout with logged inclusion probabilities and 1/pi weights, 14-day re-certification that can close the lane, and a right-censoring lag (failing PRs close later, 1.2 vs 0.4 days); the 53,868-negatives arithmetic against rare-event SLAs; the fixtures as RL reward-hacking tests", "overclaims": ["'500 targeted + 500 random find 79.58': needs the stipulated Beta(8,2)/Beta(1,10) detector (AUC ~0.91); at measured AUCs of 0.70-0.78 it finds 3.8-7.3", "'RMSE 0.05751pp vs 0.10630 for random': reverses at AUC 0.70-0.78 (0.12-0.15pp vs 0.09-0.10pp)", "'resolves all 14 known cases without an unsafe acceptance': enforced by assert decision==truth (run_replay.py:107), and the receipts are forgeable", "'alert quality collapses under a prior shift': Bayes on a fixed TPR of 8.32% and FPR of 0.99%; at observed base rates (9.9%, 4.83%) precision is 47.9%/29.8%, not 0.83%", "E6 'held its target in every test month, at every target and audit rate': at a 2% target it broke its target in 1 of 2 open two-week periods while fast-tracking 1.3% of PRs", "'decide where the next verification check is worth spending': the within-repo track-record AUC is 0.506"], "summary": "PASS. Invalidation, signing, independent checks and risk-gated auto-approval already ship (GitHub merge queue, attestations and agent validation; Qodo; Cursor; LinearB), and the receipts are forgeable from the workspace. The positive results rest on a stipulated detector: at measured AUCs the audit finds 3.8-7.3 failures, not 79.58. E4-E6 strengthen random sentinels and weaken the product: sentinels stop drift but certify only 6.4% of PRs. The only defensible position is the independent auditor of AI-approved lanes, which no incumbent can credibly be."}
```

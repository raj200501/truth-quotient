# Counterfoil (`open_standard.md`): technical DD audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*2026-12-09. I recomputed every number read-only from `data/cache/E/`, `data/cache/D/` and `data/raw/aidev/` with the repo's own models; the scratch code is outside the repo. I checked competitor facts on primary pages.*

## 1. Verdict
**PASS.** The pooled numbers reproduce exactly, but the product is sold one org at a time. Inside one org:
- review routing falls to 1.2–1.5x, and a zero-history heuristic does as well or better;
- the fast-lane gain mostly disappears;
- "which agent to trust in which repo" rests on ten repos, plus a failure label that is 60% authors' own comments and instructions to the agent.

## 2. Scores
| | Score | Why |
|---|---|---|
| Wedge | 3 | Real buyer, but 2.2x routing is 1.19x inside one owner |
| Moat | 2 | No data moat (conceded). OAR joins Agent Trace and ≥3 IETF receipt drafts |
| Novelty | 3 | New research. GitHub already reports per-repo PRs its coding agent created and merged, and since November 5, Copilot-reviewed PRs merged without a later human change request |
| Evidence | 3 | Leakage-safe and robust pooled; every buyer-level claim fails a within-owner, clean-label or repo-weighted check |
| Founder fit | 5 | The spec, GitHub Action and ledger can be built at $0. Setting a standard needs standing they lack |
| Fundability | 2 | No customers, and the within-owner collapse takes an afternoon to reproduce |

## 3. Fatal flaws
1. **The sold numbers compare orgs, not PRs inside one org.** E3 ranks PRs from 3,071 owners together (E5 from 13,655), and 1% of deployments hold 39% of failure flags. I re-ranked within each owner using the same model:

| Ranking unit | Top-20% capture | AUC within unit | E5 lane vs baseline |
|---|---|---|---|
| Pooled (claimed) | 44.0% (2.2x) | 0.72 | 4.2% vs 9.9% |
| Owner, ≥2 deployments (514) | 23.7% [20.7, 25.9] (1.19x) | 0.577 | 10.4% vs 9.7% |
| Owner, ≥2 products and ≥5 repos (36) | 30.4% (1.52x); 11 of 22 owners below 1.5x | 0.591 | 7.8% vs 9.3% |
| Same 514 owners, PR description only | 31.7% (1.59x) | 0.618 | n/a |
| Repo | 18.4% (0.92x) | 0.506 | 12.8% vs 9.9% |

   Run live (E6), the lane fast-tracked 6.4% of PRs against 30% in hindsight.
2. **The outcome label mostly records the operator, not a reviewer.** `extract.py` says it excludes the PR author but doesn't.
   - 32% of failure flags come only from the author's own comments (Claude Code 54%, Codex 66%). 33% include a failure comment addressed to the agent (72% of Copilot's).
   - Removing both drops 60% of flags (rate 10.2% to 5.3%). Separately, 59% of merged agent PRs were merged by their own author.
   - On the cleaned label, the assurance effect falls from +1.8pp to +0.2pp [−0.2, +0.6], and the fleet AUC from 0.63 to 0.55 [0.45, 0.58].
   - Receipts built on these labels would attest workflow habits.
3. **The receipt countersigns the weak layer.**
   - Execution receipts, the closest proxy for CI at the claimed commit, score 0.58 (D1) and 0.53 (D7).
   - Runs that said done, claimed tests pass and had green tests still fail the hidden tests 44.6% of the time (I get 44.8–45.6%).
   - The informative layer, outcomes, is native GitHub data.

## 4. Fixable flaws
- **Pair weighting:** 10 of 403 repos supply 94% of fleet pairs. Without them the AUC is 0.578; with equal repo weights, 0.546. Fix: report both and cap pairs per repo.
- **Variance split:** the "10% product" share is an ICC over 6 products, 0.07 [0.02, 0.30]. Fix: call it unresolved.
- **Time-to-trust:** this is the repo's curve. At 3–5 PRs, any agent's record in the repo scores 0.648, this agent's own 0.635. Fix: fit it in multi-agent repos.
- **Buyer coverage:** 6 of 15,837 owners run ≥2 agents across ≥50 repos. Fix: make no buyer claim before three private backfills.
- **Spec:** a new format competes with existing ones. Fix: publish OAR as an Agent Trace or SCITT profile.

## 5. Overclaims
- "11.4% of such PRs draw feedback that directly contradicts the claim" → that is among assured PRs that drew feedback (LLM labels). Across all assured PRs the floor is 5.5%.
- "+1.8pp, or 22.6% vs 14.2% on blind labels" → two different measures: a fixed-effects estimate on a regex label, and raw LLM-label rates (+8.4pp, n=150/179). Disclosure shows the same +2.1pp.
- "review routing by track record (2.2x random)" → 1.19x within an owner, 0.92x within a repo.
- "Claims add nothing to records" → only pooled. Within a repo, claims lift the AUC from 0.506 to 0.577. Within an owner, claims alone score 0.618 vs the record's 0.577.
- "picks the riskier one at 0.63" → that is pair-weighted. Repo-weighted it is 0.546; on the cleaned label 0.548, n.s.
- "Overclaiming is a stable trait of the deployment" → D2 measured 25 benchmark systems, not agent × repo deployments. In production, early assurance predicts later failures at only r=+0.12.
- "(22% of 84)" → a weighted LLM label. 32 of Copilot's 47 labelled contradictions carry @copilot failure comments; Copilot's cleaned failure rate is 3.9% vs Claude Code's 4.3%.

## 6. What would change my mind
Three private orgs, each with ≥2 agents, ≥20 repos and ≥1,000 agent PRs. Count only defects reported by someone other than the author, not addressed to the agent, plus 30-day reverts, blind-checking 300 per org. The record must reach ≥1.8x top-20% capture in every org and beat the description-only ordering by ≥0.05 within-org AUC. Two of the three must pay $6k.

## 7. What I'd steal
- **Pilot hypothesis:** in fleet-like owners on the cleaned label, routing by record catches 43.1% [34.9, 52.3] at the top 20% (2.2x; 21 owners). But 7 of 13 owners fall below 1.5x individually.
- **Cold-start rule:** review the most assured, longest PRs first, worth 1.4–1.6x within an owner with no history.
- **Neutrality rules:** no product ranking and no preview.

## 8. Weakest numbers and $0 fixes
1. **2.2x routing and the 4.2% lane.** Fix: rerun `triage_value.py` and `autonomy_limits.py` ranked within owner, with owner-clustered CIs, against the description-only baseline. Rewrite K1 to require that the record beat that baseline by ≥0.05 within-org AUC. I ran this; the results are in §3.
2. **The failure label.** Fix: exclude author and agent-addressed comments, then rerun E2–E6. Add 30-day reverts from GH Archive, and hand-check 50 of 300 LLM-checked PRs.
3. **The fleet result (0.63 vs 0.45).** Fix: preregister it on GH Archive PRs from April–November 2026, which falls after AIDev and so is out of sample. Use the cleaned label and equal repo weights. Drop "which agent to trust" if the AUC is under 0.58.

```json
{"path": "research/ideation/round1/audits/open_standard__dd.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["Within one owner, record routing is 1.19x (1.52x fleet-like), a description-only ordering gets 1.59x, and the E5 lane gives 10.4% vs 9.7%", "60% of failure flags are the author's own comments or comments addressed to the agent; on the cleaned label the assurance effect is +0.2pp n.s. and fleet AUC 0.55", "Receipts sign CI evidence (AUC 0.58/0.53; 44.6% of green 'tests pass' runs fail hidden tests)"], "top_fix": "Rerun E3/E5/E4B within owner on a cleaned label against a description-only baseline; make K1 record-beats-baseline by >=0.05 AUC", "mind_changer": "In 3 private orgs, record >=1.8x top-20% capture on non-author defects plus reverts, beating the description-only ordering by >=0.05 AUC, and 2 of 3 pay $6k", "steal": "Cleaned-label fleet routing (2.2x, 21 owners) as pilot hypothesis; cold-start rule; no-ranking neutrality", "overclaims": ["11.4% is among assured PRs with feedback; floor 5.5%", "+1.8pp and 22.6% vs 14.2% are different measures", "2.2x routing is 1.19x within owner", "Claims add nothing only pooled; within repo 0.506 to 0.577", "Fleet 0.63 is pair-weighted; repo-weighted 0.546", "D2 measured benchmark systems, not deployments", "Copilot 22% of 84 is mostly @copilot iteration (32 of 47)"], "summary": "Pooled results reproduce, but per org routing is 1.2-1.5x, the lane mostly vanishes, the fleet result dies on a cleaned label, and receipts sign weak CI evidence."}
```

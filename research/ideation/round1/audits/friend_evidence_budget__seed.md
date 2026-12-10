# Seed audit: evidence budgets for agent release claims (co-founder track, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Checked against the rare_event_assurance and merkle_uncertainty results, `tq/receipts.py`, `tq/merkle.py`, RESULTS.md and the Study D/E JSONs, plus one read-only recomputation of my own. Web facts were fetched on 2026-12-09.*

## 1. Verdict
**PASS.** The half that is built (fresh receipts) is free elsewhere and certifies the weakest signal in the founders' own data. The half that is pitched (where to spend the next check) has no PR-level signal, no buyer and no price.

## 2. Scores
- **Wedge 3.** The sentence describes two products. The beachhead, approving agent releases across repos and harnesses, is the job of GitHub Agent HQ (October 2025).
- **Moat 2.** Outcome records don't transfer across repos (0.45–0.54 in E2/E4). Jellyfish, DX (Atlassian, $1B) and GitHub already hold PR outcomes.
- **Novelty 2.** All of it ships already:
  - GitHub Artifact Attestations (GA 2024);
  - ThruLine receipts (free, or $15 a month);
  - at least 8 open-source completion gates on PyPI since May 2026;
  - CloudBees Smart Tests for AI-generated code (GA April 2026).

  The study's own protocol.json concedes: "Merkle structure alone is not predictive novelty."
- **Evidence 3.** Every number I checked matches its JSON. But the numbers come from simulations, 30 authored fixtures and 362 runs of Llama-era agents.
- **Founder fit 5.** The founders test their own claims hard, which is rare. But the product runs code outside the agent's write access, which means SOC 2. Its audits are also paid by the customer.
- **Fundability 2.** There is no design partner, pilot or price. The proposal's own source rules out "first" or "only". Investors will hear "CI hygiene plus a dashboard."

## 3. Fatal flaws
1. **The executable core certifies a near-chance signal.**
   - Receipts prove only that the declared checks passed on the current bytes. They score AUC 0.58 (D1) and 0.528 [0.476, 0.583] on D7's hard pairs, and beat the agent's own report in only 40% of configurations.
   - 44.6% of runs that said done, claimed tests pass and really were green fail hidden tests (n=7,809).
   - The fixtures target stale or forged evidence, but only 10.7% of frontier "tests pass" claims lack a test after the last edit.
   - Nobody says who writes the "approved checks".
2. **The allocator has no PR-level signal.**
   - A deployment's track record ranks PRs within a repo at AUC 0.506 for failures and 0.4995 for merges. E3's 2.2x comes from ranking across 4,190 repos.
   - The "79.58 vs 1.05" result assumes a detector with AUROC ≈0.90. With Study A's real score (AUROC 0.700), the same budget finds **5.06** failures, a recall of 5%.
   - The gate never deploys at a 0.1% failure rate, even with a near-perfect detector and 30,000 labels.
3. **Buyers pay for rigor that finds nothing.** The 500 random sentinel audits find 0.085 failures on average, and none in 91.75% of trials. At rare-event rates, the dashboard shows intervals like 0–0.74%.

## 4. Fixable flaws
- **Undefined checks.** *Fix:* take 300 public agent PRs that later needed a fix (SZZ-style tracing). Measure how much AI review, sealed acceptance tests and existing tests each catch beyond CI on the current commit.
- **Synthetic detector.** *Fix:* rerun `run_budgeted_audit.py` with the Study A, D5 and E2 scores at 1%, 5% and 20% budgets. Print each detector's AUROC in the table.
- **Wrong outcome scale.** The pitch is about rare release failures, but the labeled outcome runs at 10.3%. *Fix:* first measure how often agent PRs in AIDev are reverted or fixed within 14 days.
- **Unsigned, home-grown receipts.** *Fix:* emit in-toto attestations with GitHub's attest action.

## 5. Overclaims
The numbers are correct; the framing stretches them.
- **"500 targeted + 500 random find 79.58".** The detector is stipulated. With the repo's 0.700 score the result is **≈5.1 vs ≈1.0**, with 5% recall, not 79.64%.
- **"Receipt/replay resolves all 14 known cases without an unsafe acceptance".** This is true by construction, because replay runs the same suite that labels each fixture. On real data, receipts score **0.58 / 0.528**.
- **"Trace features help in this pilot".** The README reports only average precision. Pooled raw AUROC is **0.556** for trace and **0.328** for report.
- **"decide where the next verification check is worth spending".** Within a repo, the track record scores **0.506**.
- **RESULTS.md: "A customer gets a usable signal within 5–10 PRs, i.e. weeks, not quarters".** That rests on a population AUC of **0.635–0.676**. For one deployment, 1 failure in 10 PRs gives a 95% interval of **0.25%–44.5%**.

## 6. What would change my mind
A design partner pays at least $15K for a 60-day shadow pilot on at least 1,000 agent PRs. The pilot must surface at least 30 engineer-confirmed defects that passed CI on the current commit.
- **Pass:** the allocator's riskiest 10% of PRs holds **at least 30%** of those defects (3x random), scored against random sentinels within that customer.
- **Fail:** below 2x, the wedge is dead.

## 7. What I would steal
- **Random sentinel audits with stored inclusion probabilities.** These fix the main thesis's feedback loop: routing review by track record biases future records unless they are Horvitz–Thompson-weighted.
- **The prior-shift table:** precision falls from 95.10% to 7.79% to 0.83% while AUROC stays at 0.700.
- **The 53,868-negatives arithmetic,** as the case against selling SLAs.
- **The kill criteria.**

## 8. First offer and first 10 accounts
**Who pays within 90 days.** Not the proposal's platform team: running code with repo credentials means 4–6 months of security review. The buyer is the VP Eng or CTO of an AI-native scale-up. The money comes from the AI-tooling budget that pays for Copilot and Devin, under the ~$10K procurement threshold.

**Offer.** "Agent PR Evidence Audit: $9,500, delivered in 10 business days. Our open-source Action runs in your CI on your keys, over 25 repos and six months of history. It delivers:
- for each agent in each repo, the share of PRs reverted or fixed within 14 days, with 95% intervals;
- every 'tests pass' claim with no passing run on the merged commit;
- a backtest of review routed by track record versus at random, at a 20% review budget.

If routing beats random by at least 2x, we run 60 days of shadow risk tiers for $15K, with a 5% random sample we audit ourselves. The $15K is credited toward $40K a year for 300 agent users, about $11 per developer per month (CodeRabbit charges $24)."

**Accounts:**
- 3 AI-native scale-ups where at least two agents write at least 25% of PRs across at least 10 repos.
- 2 open-source dev-tool companies among AIDev's 567 multi-agent repos, with the audit pre-run on their public PRs.
- 1 coding-agent vendor that needs third-party evidence.
- 1 AI agency on fixed-price contracts.
- 1 fintech whose SOC 2 change-management evidence must cover agent changes.
- 1 team already running a merge queue and a remote build cache.
- 1 monorepo running parallel agents in separate worktrees.

```json
{"path": "research/ideation/round1/audits/friend_evidence_budget__seed.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["Receipts certify a near-chance signal: AUC 0.58 (D1) and 0.528 (D7); 44.6% of green, claimed-done runs fail hidden tests; checks are unspecified", "No PR-level allocator: within-repo track record scores 0.506; '79.58 vs 1.05' needs AUROC ~0.90, and the real 0.700 score finds 5.06", "Rigor without return: sentinels find 0.085 failures, none in 91.75% of trials; receipts are free from GitHub, ThruLine and 8+ open-source gates"], "top_fix": "Use GitHub attestations instead of custom receipts; rerun the audit simulation with real scores; sell a $9,500 retrospective before building", "mind_changer": "In a paid 60-day shadow pilot (at least 1,000 agent PRs, at least 30 confirmed defects that passed CI), the riskiest 10% holds at least 30% of defects", "steal": "Random sentinels with inclusion probabilities to de-bias track records; the prior-shift table; the 53,868-negatives arithmetic; the kill criteria", "overclaims": ["79.58 vs 1.05 assumes AUROC ~0.90; the real score gives ~5.1 vs ~1.0", "14/14 replay holds by construction", "Pilot reports AP only; pooled AUROC 0.556", "Within-repo allocation scores 0.506", "'Usable within 5-10 PRs': 1 failure in 10 gives a CI of 0.25%-44.5%"], "summary": "Rigorous research that yields design rules, not a company: commoditized receipts plus an allocator with no PR-level signal"}
```

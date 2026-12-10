# Seed audit: "Afterdone" (coding-fleet lens, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Checked against `RESULTS.md` (including the new D1 split, D8, E5 and E6) and `studies/*/results/*.json`. I also reran E3, E4B and E5 read-only on `data/cache/E/e4_features.parquet`, using `autonomy_limits.py`'s cutoff, smoothing and `dep_risk`; the rerun reproduces E5's 4.18%/9.44% lane and E4B's 0.625 exactly. "Within owner" means ranking only one owner's PRs, as a single customer would. Competitor pages were fetched 2026-12-09.*

## 1. Verdict
**PASS.** The agent-in-repo record adds 0–2 points over repo-level records that incumbents already hold, and the in-org triage lift sits on the memo's own K1 kill line. The founders' own E6 shows that an honestly certified fast lane skips about 6% of reviews, and a mid-size customer's volume cannot certify one at all.

## 2. Scores
- **Wedge 4.** The buyer, budget line, 48-hour deliverable and price are named, but one customer gets only about 1.4–1.6× random triage.
- **Moat 2.** The 48-hour backfill proves anyone with org read access can rebuild the ledger, minus config stamps: merges, reviews, check conclusions and reverts persist, and only Actions log text expires. The network effects need pooled data, which the no-egress install forbids.
- **Novelty 3.** Others are already there:
  - Meta's RADAR (535K+ diffs, arXiv 2605.30208).
  - Vercel, where 58% of monorepo PRs merge without human review.
  - MergeShield ("tracks agent trust, and auto-merges proportionally").
  - PagerDuty's work-type auto-approval design.
  - GitHub's per-repo agent PR metrics, GA since July 2026.
  - Faros: "where your codebase sits matters roughly twice as much as which frontier model you pick."
- **Evidence 4.** "Claims are noise" is solid, and D8 now pre-registers the reading ceiling. But every cut a buyer sees (one org, a repo baseline, live certification) undercuts the product.
- **Founder fit 5.** Two rigorous engineers can build it on $0. No DevEx network, enterprise sales or SOC 2.
- **Fundability 3.** A pre-seed on the research is possible. A Q1 2027 seed needs paid pilots and within-org proof.

## 3. Fatal flaws
1. **The agent's record is the repo's record.**
   - A lane built from all agents' history in the repo runs 4.20% failure and holds 8.9% of failures. Agent × repo gives 4.18% and 9.4%.
   - At a 20% budget, both catch 46.1% of failures.
   - Within owners, agent × repo adds 0.1–1.9 points.
   - That is a gitStream or Jellyfish filter.
2. **For one customer, the value collapses.**
   - Ranked within owner, the riskiest 20% hold 27.3% [23.8, 29.8] of failures across 72 owners with ≥100 feedback PRs and ≥3 deployments. The figure is 28.5% for 27 larger owners and 31.4% for the 11 largest.
   - PR text alone (claims, description length) gets 30–32%.
   - The within-owner fast lane fails 8.8% of the time vs a 10.6% base.
   - E6's certified live lane covered 6.4% of PRs, even on the pooled public stream.
   - Its exact bound needs roughly 1,000–5,000 observed lane PRs per 56-day window to certify a 2.5% target (true rates of 1.5–2%). A 500-engineer customer's whole 20% lane is about 340.

## 4. Fixable flaws
- **The fleet view rests on one repo.**
  - openclaw/openclaw supplies 80% of E4B's 889,610 pairs.
  - Weighting repos equally, the local record scores 0.55 (median 0.58). It beats the record elsewhere in only 35% of repos.
  - Agents are also handed different work, and spec quality alone moves failure: in D1's split, done-with-green-tests failed 51.6% without an interface spec and 28.5% with one.
  - *Fix:* a randomized bake-off that routes 10–20% of eligible issues to the other agent for 30 days.
- **Within a deployment, the record ranks nothing (≈0.50).** That leaves claims-as-risk (0.57 within repo) and the AI reviewer, which D8 shows is weakest on strong agents (0.61 vs 0.69). *Fix:* test spec-quality and work-type features within each repo.
- **Pricing.**
  - A $1.50 meter taxes the adoption the buyer is pushing.
  - A 500-engineer org at 15% agent share (about 900 PRs a month) pays the $36K floor, while §6's $100K ACV needs about 5,600 a month.
  - *Fix:* flat tiers.
- **Security and neutrality.** An org-wide App triggers vendor review, and they have no SOC 2. GitHub already ships per-repo agent metrics. *Fix:* ship self-hosted only, and sell auditability rather than the referee line.

## 5. Overclaims
- **"Catches 44% … 2.2× random" and "under half the deep-review hours".** The 44% is pooled across 4,190 repos. Within one owner it is 27–31%, and E6's certified lane skipped 5.8% of reviews.
- **"574 repos … 0.63 [0.56, 0.65]".** One repo supplies 80% of the pairs, and only 403 repos supply any.
- **"0.78 in the lab, D7", stacked within a deployment.** D7's record is a *system's* pass rate on other benchmark tasks, compared across pairs of different systems. Within a deployment it is constant, so the stack reduces to the reviewer: 0.71–0.74.
- **"Failure AUC 0.64 after 3–5 PRs … 0.68 after 6–10".** The repo's all-agent record scores 0.648 and 0.672 in the same bins (`local_reliability.json` C).
- **"22.6% … against 14.2% without the claim".**
  - Both rates are among PRs that drew feedback.
  - They rest on LLM labels for 150 and 179 PRs, with no CI; a naive interval on the gap runs from about 0 to 17pp.
  - Disclosing PRs run 25.1%.
- **"Reviewers contradict Copilot's assurances in 22% … against 6% for Claude Code".**
  - The samples are 84 and 94.
  - Copilot is steered by "@copilot" comments, which is what the example contradictions are, and 62% of its PRs draw feedback vs 46% of Claude Code's.
  - E4B scores product-level contrasts like this one at 0.52.
- **"A third to a half belongs to that agent in that repo".** That is the residual after the repo, product and noise shares, from 567 multi-agent repos. It also absorbs drift and task mix.

## 6. What would change my mind
Private histories from three design partners, each with ≥1,000 agent PRs and with reverts and fix-forwards as outcomes, in which:
- the agent × repo record's riskiest 20% hold ≥40% of failures;
- the same record beats a repo-only record by ≥5 points;
- one of the three then pays to enforce it.

On AIDev today, within owner, the figures are 27–35% and +0.1–1.9 points.

## 7. What I would steal
- E6's "an autonomy limit is a control loop, not a score." Its random-sentinel labels are the one dataset no incumbent can backfill.
- E5's control: a random lane drawn from the same eligible pool.
- "Claims never raise trust."

## 8. First offer and first 10 accounts
**Offer: "Agent Merge-Lane Audit", $12,000 fixed, 45 days.** It audits whatever lane the buyer already runs (gitStream auto-approve, Claude Code auto-merge or Vercel Agent) and sells no lane of its own.
- **Setup:** a self-hosted Action on a read-only token.
- **Weeks 1–2:** a backfill comparing agent × repo, repo-only, AI-reviewer and random policies.
- **Weeks 3–6:** 10% random sentinel reviews under E6's controller.
- **Deliverable:** an escaped-defect evidence pack for the change-management control.
- **Close:** if GRC accepts the pack, the fee is credited to a flat $36K first year.

**First 10 accounts:**
- **4 mid-market SaaS companies** (200–1,000 engineers) that turned on agent auto-merge this year.
- **3 open-core dev-tool companies** whose agent PRs are public in AIDev (Sentry-, Grafana- or Automattic-type). Send each a precomputed report.
- **2 fintech or healthtech scale-ups** whose SOC 2 or PCI controls block auto-merge.
- **1 in-house builder** (PagerDuty- or Rootly-type), as an unpaid benchmark partner.

Skip GitHub, Vercel, Cursor, Atlassian, and anyone above 2,000 engineers.

```json
{"path": "research/ideation/round1/audits/coding_fleet__seed.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["The agent's record is the repo's record. On the founders' own cached features, a lane built on the repo-only record (all agents) runs 4.20% failure and holds 8.9% of failures, vs 4.18% and 9.4% for agent x repo. At a 20% budget both catch 46.1% of failures, and within owners agent x repo adds only 0.1-1.9 points. That makes it a feature for GitHub, LinearB, Jellyfish or Faros, which already hold the data.", "For one customer the value collapses. Ranked within one owner, the riskiest 20% hold 27.3% [23.8, 29.8] of failures (72 owners), 28.5% (27) and 31.4% (11), at the memo's own K1 kill line, and PR text alone gets 30-32%. The within-owner fast lane fails 8.8% vs a 10.6% base. E6's certified live lane covered 6.4% of PRs on the pooled public stream. Certifying a 2.5% target needs roughly 1,000-5,000 observed lane PRs per 56-day window, while a 500-engineer customer's whole 20% lane is about 340."], "top_fix": "Stop selling the agent's record and sell an audit of the auto-merge lane the buyer already runs: 5-10% random sentinel reviews under E6's controller, an escaped-defect evidence pack for change-management controls, and flat pricing. The record becomes one input, and the sentinel labels become the asset.", "mind_changer": "Private histories from three design partners (at least 1,000 agent PRs each, with reverts and fix-forwards as outcomes) where the agent x repo record's riskiest 20% hold at least 40% of failures and beat a repo-only record by at least 5 points, followed by one partner paying to enforce the check. On AIDev today the within-owner figures are 27-35% and +0.1-1.9 points.", "steal": "From E6: an autonomy limit is a control loop, not a score, and its random-sentinel labels are the one dataset no incumbent can backfill. From E5: the control of a random lane drawn from the same eligible pool. Also 'claims never raise trust': as a risk flag, PR text catches 30-32% of failures within orgs from the first PR.", "overclaims": ["'Reviewing the riskiest 20% of PRs catches 44% of human-reported failures, 2.2x random' and 'under half the deep-review hours': the 44% is pooled across 4,190 repos. Ranked within one owner it is 27-31% (32-35% with claims), and E6's certified live lane skipped 5.8% of reviews.", "'574 repos ... 0.63 [0.56, 0.65]': the AUC is pair-weighted. openclaw/openclaw supplies 80% of the 889,610 pairs, and only 403 repos supply any. With repos weighted equally the mean is 0.55 (median 0.58), and the local record beats the record elsewhere in 35% of repos.", "'0.78 in the lab, D7' (stacked within a deployment) and 'Adding the record lifts it to 0.78': D7's record is a system's pass rate on other benchmark tasks, compared across pairs of different systems. Within a deployment the record is constant (within-repo AUC about 0.50), so the stack is the reviewer alone: 0.71-0.74, and 0.61 on strong agents in D8.", "'failure AUC 0.64 after 3-5 PRs with feedback and 0.68 after 6-10': the repo's all-agent record scores 0.648 and 0.672 in the same bins (local_reliability.json, section C).", "'22.6% of cases, against 14.2% without the claim': both rates hold only among PRs that drew feedback. They come from LLM labels on 150 vs 179 PRs with no CI, and a naive interval on the gap runs from about 0 to 17pp. PRs that disclose a limitation run 25.1%.", "'Reviewers contradict Copilot's assurances in 22% ... against 6% for Claude Code': the samples are 84 vs 94. Copilot is steered through '@copilot' PR comments, and 62% of its PRs draw feedback vs 46% of Claude Code's. E4B scores product-level contrasts like this one at 0.52.", "'a third to a half belongs to that agent in that repo': this is the residual after the repo, product and noise shares, in 567 multi-agent repos (273 for failure). It also absorbs drift and task mix."], "summary": "Rigorous research, wrong asset. On the founders' own data, a repo-level record that GitHub, LinearB, Jellyfish and Faros already hold matches the agent-in-repo record: the fast lane runs 4.20% vs 4.18%, and capture is 46.1% vs 46.1%. Within one owner the riskiest 20% hold 27-31% of failures, which is at the memo's K1 kill line. The fleet result is 80% one repo. E6 shows a certified live lane skips about 6% of reviews, and mid-size volumes cannot certify one at all. MergeShield, Vercel, Meta's RADAR, PagerDuty and GitHub already occupy the workflow. What could close in 90 days is a $12K self-hosted audit of the buyer's existing auto-merge lane, not Afterdone as pitched."}
```

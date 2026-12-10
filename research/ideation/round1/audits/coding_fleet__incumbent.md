# Incumbent audit: Afterdone (`coding_fleet.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09. Read-only reruns on the founders' cached E features reproduce 44.0%, 4.18%/9.44% and 0.625 exactly. Competitor facts come from vendor pages and GitHub's changelog, fetched today (search quota exhausted).*

## 1. Verdict
**PASS.** The ledger is the repo's record, which every incumbent holds. The decision it feeds is already sold by the companies that own the merge button.

## 2. Scores
- **Wedge 3.** Concrete buyer and backfill, but one org's backfill shows 28% capture at a 20% budget, below a PR-text model.
- **Moat 2.** An all-agents repo record matches the ledger; the core is open source; K2 is untested.
- **Novelty 2.** CodeRabbit Triage, Qodo auto-approve, gitStream, Copilot approvals and MergeShield already ship it.
- **Evidence 4.** Pooled results reproduce and D8 is pre-registered; every buyer-level cut weakens the product.
- **Founder fit 5.** Buildable for $0; GitHub's bundling isn't outsellable.
- **Fundability 3.** "Which CodeRabbit feature is this?" has no answer today.

## 3. Fatal flaws
1. **The asset is the repo's record, not the agent's.** A record of *all* agents in the repo, which any incumbent can build without agent attribution, matches the ledger.
   - E3 capture at a 20% budget: 44.1%, against the ledger's 44.0%.
   - E5 lane: fails 4.20% and holds 8.9% of failures, against 4.18% and 9.4%.
   - Within 29 orgs (≥200 test PRs with feedback, ≥3 repos, ≥10 failures): ledger 28.2% [24.6, 30.8], repo record 25.5%, median gap +0.5pp.
2. **At the buyer's unit, incumbents' own input beats the ledger, and they own the gate.**
   - In those 29 orgs, a model of the PR description alone catches 32.4% [29.2, 36.0].
   - CodeRabbit Triage "scores, ranks, and routes" PRs and promises to "fast-track safe, routine PRs". Qodo "approves the PRs that meet your conditions based on severity, blast radius and your rules". A Copilot approval "counts toward your repository's required approvals" (GA Oct 28, 2026).
   - Adding a record feature is a sprint for any of them.

## 4. Fixable flaws
- **Stale competitor table.** It omits CodeRabbit Triage, Qodo, Copilot approvals, GitHub's per-repo review-outcome insights (Nov 17) and MergeShield ("Each agent earns a trust score based on their PR history"). *Fix:* add them; position as their auditor.
- **ROI on hindsight.** E6's live lane skipped 5.8% of reviews and stayed shut two of three months. *Fix:* price on E6, not E5.
- **The label is the real IP.** A record on GitHub's native signal, change requests per repo, catches 22.1%; its lane fails 10.9%, worse than random. *Fix:* exclude `@copilot` steering, add reverts and fix-forwards, validate on 200 hand labels.
- **Spec blind spot.** In D1's new split, confident green runs fail 51.6% without an interface spec and 28.5% with one. Ticket owners (Atlassian: Jira, Rovo Dev, DX) see that PR-level risk; the record can't. *Fix:* add a linked-issue and acceptance-criteria feature.
- **Price.** $1.50 per PR against MergeShield's $0.12–0.15 per analysis. *Fix:* flat price per certified lane.

## 5. Overclaims
- **"Catches 44% … 2.2× random" and "under half the deep-review hours".** Pooled across 4,190 repos. Within one org it is 28.2% (1.4×), and the baseline is full review, not a random 44%.
- **"0.78 in the lab, D7", stacked "within a deployment".** D7 pairs a trace-view reviewer with each system's pass rate on other benchmark tasks, which is constant within a deployment. That leaves the PR-view reviewer: 0.708, and 0.61 on strong agents (D8).
- **"574 repos … 0.63".** 403 repos contribute pairs, and openclaw/openclaw supplies 79.7%. It is 0.578 without the top 10 repos; the equal-weight median is 0.579.
- **"The agent-in-repo share (a third to a half of variance) … need[s] our ledger".** It is a residual (failure: 1 − 0.325 − 0.065 − 0.275 = 0.335), and the all-agents record matches the ledger.
- **"Failure AUC 0.64 after 3–5 PRs … 0.68 after 6–10".** The repo's all-agent record scores 0.648 and 0.672.
- **"22.6% … against 14.2%".** Both are among PRs that drew feedback (48% of closed assured PRs); n=150 and 179.
- **"Copilot 22% … Claude Code 6% … GitHub is conflicted".** n=84 and 94, and Copilot is steered through PR comments by design, so its "contradictions" include instructions ("@copilot the integration tests failed - investigate and fix").
- **"A ceiling of 0.71–0.74".** One blind protocol with no repo context or test execution; CodeRabbit Verify and Greptile TREX run tests. Conversely, D8 (fooled 40% vs 29%, p=0.008; primary test p<0.001) makes the memo's "directional" claim significant.

## 6. Mind-changer
Within 90 days, three orgs that already let an incumbent approve or fast-track agent PRs (Copilot approvals, Qodo, CodeRabbit Triage or gitStream) each pay ≥$25K to have that lane certified by sentinel audits, and at least one audit finds the lane above its own target.

## 7. Steal
E6: an autonomy limit is a control loop. As GitHub I'd ship it inside Copilot approvals: approve only while 10% random audits keep escapes under target, re-certified every 14 days. Also the failure-comment label, and a cold-start penalty on assurance (claims predict failure backwards, AUC 0.61).

## 8. Copy plans

| Incumbent | Copy or blunt in 6–12 months | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Gate Copilot approvals on each agent's per-repo record; add agent tiles to Repository insights; extend the Dec 4 PR-activity API to Agent HQ's third-party agents; bundle free | All PR, comment, review and check data; Copilot's config; rulesets; every org | Copilot is a rated party; other bots' PRs go unattributed; its native label is weak (22.1%) | Audit Copilot's approvals; publish escape rates across agent vendors |
| Frontier lab (Claude Code, Codex; RL team) | Add revert and failure rates to contribution metrics; let the agent tier itself by repo record; train on outcomes keyed to config | Config and traces; the Claude GitHub app already reads merged PRs | Sees one agent; no metrics under Zero Data Retention; can't rank rivals | Stay multi-vendor; never resell the ledger as training data |
| CodeRabbit / Greptile / Graphite / Qodo | Add the author's record to Triage's or Qodo's risk rank and auto-approve | Webhooks, comments, LLM labels; 20K customers, 22K teams | Grading their own approvals; post-merge outcomes; Graphite carries Cursor's agents | Measure escapes from their approvals with random sentinels |
| Faros / LinearB / Jellyfish / DX | Add `agent_record` to gitStream rules; Faros Time Machine already routes model, harness and reasoning level | Repo records matching the ledger; incidents; Jellyfish's 1,000-org benchmark can test K2 | Dashboards, not gates (gitStream aside); paid to show AI ROI; Atlassian sells Rovo Dev | Sell them a certified escape-rate feed |
| Braintrust / Arize / Judgment | Narrative only; Judgment's claimed-unfinished-action monitor is a claim checker (receipts 0.58, D1) | Scorers, traces | No merge gate; customers build agents; Dynatrace (Arize) could link incidents to PRs | Never pitch as evals; use incident links as labels |

**Single best defense: be the independent certifier of AI approvals.** **[Later: E14 found no organisation could certify a 20% stand-in approver lane (budget 5 per 1,000, holdout 10% or less); the current wedge is independent measurement with intervals, not certification. See `research/RESULTS.md` E14.]** Run E6's controller (14-day re-certification, random sentinels, exact binomial bound) over whichever lane the buyer runs, and sell the result to the change-management control owner. Every incumbent above produces or approves code, so none can credibly grade its own lane. Sentinel labels can't be backfilled, and D8 shows AI reviewers weaken as agents improve. The limit is volume: E6 certified only 6.4% of PRs on the whole public stream, so start with the largest orgs and pool drift signals across customers.

```json
{"path": "research/ideation/round1/audits/coding_fleet__incumbent.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["The asset is the repo's record, not the agent's. A record of all agents in the repo, which GitHub, LinearB, Jellyfish and every AI reviewer can build without agent attribution, matches the ledger: E3 capture at a 20% budget is 44.1% vs 44.0%, and the E5 lane fails 4.20% and holds 8.9% of failures vs 4.18% and 9.4% (read-only rerun on the founders' cached features). Within 29 orgs (>=200 test PRs with feedback, >=3 repos, >=10 failures), the ledger catches 28.2% [24.6, 30.8] vs 25.5% for the repo record, a median gap of +0.5pp.", "At the buyer's unit, the incumbents' own input beats the ledger, and they own the gate. In the same 29 orgs a model of the PR description alone catches 32.4% [29.2, 36.0]. CodeRabbit Triage scores, ranks and routes PRs to fast-track safe ones; Qodo approves PRs 'based on severity, blast radius and your rules'; Copilot approvals count toward required approvals (GA Oct 28, 2026). Adding a record feature is a sprint for any of them."], "top_fix": "Stop selling review allocation. Sell independent certification of the AI approval lane the buyer already runs (Copilot approvals, Qodo, CodeRabbit Triage, gitStream): E6's 14-day re-certification with random sentinels and an exact binomial bound, delivered to the change-management control owner, priced flat per certified lane.", "mind_changer": "Within 90 days, three orgs that already let an incumbent approve or fast-track agent PRs each pay >=$25K to have that lane certified by sentinel audits, and at least one audit finds the lane above its own failure target.", "steal": "E6's 'an autonomy limit is a control loop': inside Copilot approvals, approve only while 10% random audits keep the escape rate under target, re-certified every 14 days. Also the failure-comment label (GitHub's native change-request record catches only 22.1%) and the cold-start penalty on assurance (claims predict failure backwards, AUC 0.61).", "overclaims": ["'Catches 44% ... 2.2x random' and 'under half the deep-review hours': pooled across 4,190 repos; 28.2% (1.4x) within one org, and the baseline is full review, not a random 44%", "'0.78 in the lab, D7' stacked 'within a deployment': D7 pairs a trace-view reviewer with each system's pass rate on other benchmark tasks, which is constant within a deployment, leaving the PR-view reviewer at 0.708 (0.61 on strong agents, D8)", "'574 repos ... 0.63': 403 repos contribute pairs and openclaw/openclaw supplies 79.7%; 0.578 without the top 10 repos; equal-weight median 0.579", "'The agent-in-repo share (a third to a half of variance) ... need[s] our ledger': a residual (failure 1 - 0.325 - 0.065 - 0.275 = 0.335), and the all-agents repo record matches the ledger on E3 and E5", "'Failure AUC 0.64 after 3-5 PRs ... 0.68 after 6-10': the repo's all-agent record scores 0.648 and 0.672 in the same bins", "'22.6% ... against 14.2%': both rates are among PRs that drew feedback (48% of closed assured PRs), n=150 and 179", "'Copilot 22% ... Claude Code 6% ... GitHub is conflicted': n=84 and 94, and Copilot is steered through PR comments by design, so its contradictions include instructions ('@copilot the integration tests failed - investigate and fix')", "'A ceiling of 0.71-0.74': one blind protocol with no repo context or test execution; CodeRabbit Verify and Greptile TREX run tests", "Understated: D8 now confirms stronger agents fool reviewers more (fooled 40% vs 29%, p=0.008; primary H1 p<0.001), not just directionally"], "summary": "PASS. The pooled research reproduces exactly, but the ledger is the repo's record: a record of all agents in the repo, which every incumbent holds, matches it on E3 (44.1% vs 44.0%) and E5 (4.20% vs 4.18%). Inside one org the ledger catches 28.2% at a 20% budget, below a PR-description model (32.4%) of the kind AI reviewers already read. CodeRabbit Triage, Qodo, gitStream, MergeShield and Copilot approvals (GA Oct 2026, counting toward required reviews) already own the fast-track decision. The one defensible position is the independent certifier of those AI approval lanes, built on E6's sentinel controller and sold to change-management owners, with volume as the binding constraint."}
```

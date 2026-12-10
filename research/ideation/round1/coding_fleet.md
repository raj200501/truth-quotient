# Afterdone: outcome-linked review allocation for multi-agent engineering orgs

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Round 1, coding-fleet lens, 2026-12-09. Figures are from `research/RESULTS.md` (studies D1–D7, E–E4, A); f00–f12 are the landscape files. Competitor pages were fetched 2026-12-09; nothing else was re-verified.*

## 1. Pitch

**Afterdone**: *Trust the record, not the report.*

Afterdone is a GitHub app that keeps an outcome-linked track record for every coding-agent deployment in your org: one agent, in one configuration, in one repository. It uses those records to decide which agent PRs get deep human review, which agent to trust in which repo, and whose "done" may gate a merge.

*Afterdone is a working name; the USPTO knockout search (classes 9 and 42) is pending.*

## 2. The insight

Whether an agent PR is right is predicted by how that agent's earlier PRs held up *in this repository*. The agent's claims are noise or worse, and its reputation elsewhere barely helps.

- **The agent's word is noise, and acting on it backfires.** On 27,348 runs of 52 deployed systems on fresh 2026 tasks, a confident "done" predicts hidden-test results at within-task AUC **0.50** (D1). In production, PRs asserting "tests pass" or "verified" draw human defect reports in **22.6%** of cases, against **14.2%** without the claim (E; blind labels, n=400). Reviewing claim-free PRs first catches **15%** of failures in a 20% budget, worse than random (E3).
- **The deployment's own record works.** In 361k agent PRs, a deployment's earlier outcomes predict whether its next PR draws a failure report at AUC **0.72**, and whether it merges at 0.77 (E2). Reviewing the riskiest 20% of PRs catches **44%** of human-reported failures, 2.2× random (E3).
- **Reliability is local.** A product's record in *other* repositories predicts at only **0.50–0.54** (E2). Of the variance in deployments' outcome rates, about 10% follows the product, about 30% the repo, and a third to a half belongs to that agent in that repo (E4). *[The "reliability is local" headline was later withdrawn after audit; see RESULTS.md E4 B.]*
- **The local record ranks agents in a fleet.** Comparing PRs from different agents in the same repo (574 repos, so repo effects cancel), an agent's local record ranks whose PR draws a failure report at **0.63** [0.56, 0.65]. Its record elsewhere scores 0.45 and the PR's claims 0.58; local beats elsewhere by +0.18 [0.00, 0.25], p=0.02. For merges the two tie at 0.59 (E4). *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*
- **Reading has a ceiling.** Blind frontier AI reviewers reach **0.71** (PR view) to 0.74 (full trace; +0.035, not significant) on fresh tasks, and pass about 3 in 10 failed completions (D5). Directionally, stronger agents fool them more: in the PR view, 40% of the strongest third's failed runs pass, against 25% of the weakest third's (p≈0.09, 100 failed runs; a powered test is running). *[Superseded by the pre-registered D8 test: 40% vs 29%, exact p=0.008. See RESULTS.md D8.]* Reviewer plus track record reaches **0.78**, with 82% pair accuracy (D7).
- **Configuration changes behavior at equal capability.** False assurance (claiming success on failed work) is a stable trait, with split-half reliability 0.92/0.94 (D2). The same model on the same tasks moves 11–17pp between harnesses: Opus 4.8 resolves 59% in Claude Code and 60% in Junie, yet its false assurance differs by 11.6pp. More effort raised Opus 4.8's false assurance by 14.8pp but cut GPT-5.5's by 11.6pp (D3). A model update or effort change can break a record.

**Where our data undercuts the lens.**
- **Routing is supported only per repo, and modestly.** The paired CI touches zero, merges show no edge, and per-task routing is untested. Faros already sells routing.
- **Part of the record is the repo,** since most repos run one agent (E4), and analytics vendors hold repo data. Within one deployment the record can't rank PRs (≈0.50; E2); that takes PR-level evidence.
- **A claim checker is the wrong product** (receipts reach 0.58; D1), and **a cross-customer bureau is unproven**: even within one org, failure risk doesn't carry to a new repo (0.51; E4).

So Afterdone allocates review and autonomy across deployments, recommends which agent to trust in each repo, and stacks PR-level evidence within each deployment.

## 3. Wedge

**First buyer.** The Head of Developer Productivity or Platform Engineering champions it and owns the dev-tool budget; the VP Engineering signs. Target: 200–2,000 engineers on GitHub, two or more agents (typically Copilot coding agent plus Claude Code or Codex), and agent PRs at 15%+ of merges across 100+ agent × repo deployments.

**Why now.** "Coding agents are flooding pipelines with massive PRs" ([CodeRabbit](https://www.coderabbit.ai/)). 63% of large US firms require human validation of agent output, and the average team uses 4 AI coding tools (f11). GitHub's Agent HQ lets teams assign work to several vendors' agents ([GitHub](https://github.blog/news-insights/company-news/welcome-home-agents/)).

**First install: "Afterdone for GitHub".** An org-level GitHub App that writes only check runs and labels, or a CLI in the customer's CI so code never leaves.
1. **Backfill and Review-Budget Report, in 48 hours.** It finds agent PRs (bot authors, commit trailers, branch prefixes), parses their claims (assurance flag precision 0.84, recall 0.79; E), and links each PR to merges, change requests, red CI, reverts, 30-day fix-forwards and failure comments. Then it reruns E3 on the org's history: "your riskiest 20% of agent PRs last quarter held X% of your failures."
2. **Live tiers.** Each agent PR gets its deployment's tier (`deep`, `standard` or `fast-lane`), and a required check allows auto-merge only where the record has earned `fast-lane`. Within a deployment, the org's AI-review verdict is stacked with the record (0.78 in the lab, D7; unproven in production). Claims never raise trust; at cold start, assurance is the strongest failure signal, and it points the wrong way: more assurance, more failures (AUC 0.61; E4).
3. **Fleet view.** For each repo with two or more agents, it shows whose PRs draw failures *here* (0.63; E4), as a recommended default agent per repo, not an auto-router.
4. **Config stamps.** An optional one-line Action records model, harness and effort per PR; any change opens a new record segment on probation.

**Price.** A $15K flat 90-day pilot, credited to year one. Then **$1.50 per agent PR scored**, tiering down to $0.75, with a $36K floor: $54K/year at 3,000 agent PRs a month. CodeRabbit lists $24–72 per developer per month (f11).

**ROI and time-to-value.**
- **ROI:** catching 44% of failures takes reviewing 20% of agent PRs instead of 44%, so under half the deep-review hours (E3).
- **Day 2:** backfilled deployments score at once. A new deployment reaches failure AUC 0.64 after 3–5 PRs with feedback and 0.68 after 6–10 (merge AUC 0.74 after 3–5), so within weeks (E4).
- **Cold start:** a new repo inherits the org's merge prior (0.65), which mostly reflects its reviewers (any agent's record there gives 0.64). Failure risk doesn't carry over (0.51; E4), so new deployments start in `deep` with the AI reviewer.

**Why a 2-person startup.** We sell neither an agent nor a reviewer, so we can grade both: "When vendors grade their own homework, buyers need someone they can trust" (a16z, f06). The install writes only checks and labels, the core is open source, and buyers see the counterfactual on their own history before paying.

## 4. Why funded companies aren't doing this

AI code review judges the diff. Engineering analytics judges the spend. Afterdone judges the deployment, from its outcomes, at the merge decision.

| Company | What it does instead | Overlap, honestly |
|---|---|---|
| **Arena** | A model-level Alignment Index from its own harness (Deceptive Completion in 10% of sessions, 48% in code debugging); sells to labs (f02) | Measures say-do gaps, but per model. Product records barely transfer to a given repo (0.50–0.54; E2) |
| **Judgment Labs** | A per-tenant "Fixes Without Evidence" judge with no norms (f12) | Claim checking, which caps near 0.58 (D1). No post-merge outcomes |
| **Braintrust, LangSmith, Arize (now Dynatrace), Galileo (now Splunk)** | Traces and evals for teams *building* agents (f02) | Can't see inside vendor agents; Codex keeps some traces server-side (f11) |
| **Transluce, Patronus, Goodfire, Mercor, Scale, Surge, SF Data, Mechanize** | Research (overselling in 34.7% of sessions), lab environments, weight-level probes, data for labs (f02, f06, f12) | None sells to the org deploying the agents |
| **CodeRabbit, Greptile, Graphite** (Graphite sells via Cursor) | Diff review. CodeRabbit calls itself "the central validation layer for AI code"; Greptile adds a codebase graph and TREX sandbox tests; Graphite, stacked PRs ([CodeRabbit](https://www.coderabbit.ai/), [Greptile](https://www.greptile.com/), [Graphite](https://graphite.com/)) | Complements: their verdict is our PR-level input. No deployment outcome record, no neutral grading of their own misses; frontier reviewers pass ~30% of failed fresh work (D5) |
| **Jellyfish, DX, LinearB, Faros** | Adoption, cost and ROI ([Jellyfish](https://jellyfish.co/), [DX](https://getdx.com/), [LinearB](https://linearb.io/), [Faros](https://www.faros.ai/solutions/build-your-own-bench)). Jellyfish benchmarks 1,000+ orgs; DX tracks "AI-generated code by … agent"; LinearB's gitStream "routes risky ones to the reviewers"; Faros routes "the model, the agent harness, and settings such as reasoning level" via AI-scored replays | **Closest.** They hold the repo-level share of our signal (about 30% of variance; E4). Faros's replays fit locality but are AI-judged and aimed at cost; LinearB scores code risk, not the producing agent. No public page shows outcome-ranked review per deployment |
| **GitHub Agent HQ** | Multi-vendor mission control; "your agent governance layer" sets which agents and models are allowed; metrics cover "Copilot's impact and usage" | The substrate, but also a rated party (§9) |

## 5. Moat and compounding

**What accumulates.** A ledger per deployment: config segments, claims, human and AI review verdicts, CI results, reverts, fix-forwards and incidents.

**Why it is hard to copy.**
- **Locality makes the asset unbuyable.** The predictive share lives in each buyer's own history, not in product averages (§2).
- **Part of it is perishable.** GitHub keeps Actions logs for 90 days by default ([docs](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization)), and PRs don't record model, harness or effort unless stamped. A competitor arriving a year later backfills a thinner ledger.
- **It compounds within a tenant.** Each new repo inherits merge priors (0.65; E4), though failure risk is learned per repo.
- **Neutrality,** plus a validity record we publish quarterly.

**Network effects, as hypotheses.** E2 and E4 kill the naive bureau. Three cross-customer effects could survive:
1. **Similarity-matched cold start:** priors from similar deployments (language, task mix, test density, harness config) that beat the 0.52–0.53 baseline.
2. **Change-point alerts:** a regression after a model update may show across customers before any one customer sees it (D3).
3. **Reviewer calibration:** which AI reviewer misses what, by stack.

If none holds, Afterdone is a sticky per-tenant product, not a bureau (K2).

## 6. Path to $100M+ ARR

| Step | Product (buyer) | Unit, ACV | Target | TAM logic |
|---|---|---|---|---|
| **1. Review allocation** | Deployment tiers, fleet view and stacked PR evidence (Platform/DevEx) | Per agent PR, ~$100K | 500 orgs → **$50M** | Coding was $4.0B of 2025 enterprise GenAI spend; AI agent and assistant spend grows 77.3% in 2026 (f11). At ~$15B coding-agent spend by 2028 (our extrapolation), a 3–8% verification layer (f11 estimate) is $0.45–1.2B |
| **2. Earned autonomy** | Record-gated auto-merge and permissions, extended to infra and data agents, with audit evidence (AIUC-1 lacks a report-vs-log control, f00) (CISO/GRC) | Per governed estate, ~$200K | 175 enterprises → **$35M** | Securing-AI spend $2.835B → $4.783B (2026–27); governance platforms $492M → >$1B by 2030 (f11) |
| **3. Deployment attestations** | Continuous "our agent-written code holds up" evidence for procurement teams, certifiers and insurers: telematics, not car-model averages, as locality demands | Subscription, ~$50K | 400 companies → **$20M** | Vendors already pay for trust artifacts (AIUC roster, f11); no insurer has asked yet (f00) |

Total ≈ $105M; willingness-to-pay figures are estimates. ACV scales with agent volume (OpenAI already runs 3.1 agent-workdays per human workday; f11).

## 7. 90-day plan on a $0 budget

| Days | Milestone | Evidence for the seed |
|---|---|---|
| 1–21 | **Open-source `afterdone` CLI and GitHub Action** (Apache-2.0). It productizes our E2–E4 code and the `tq/` claim parser into a deployment ledger, fleet view and counterfactual capture curve. We hand-audit 200 linked failures | Linker precision; installs; inbound DevEx leads |
| 7–45 | **Public Locality Index** from AIDev's 361k PRs plus GH Archive to Nov 2026: per-product spread across repos, agent rankings in multi-agent repos, contradiction rates (Copilot 22%, n=84; Claude Code 6%, n=94), and pages for the 2,588 public deployments with 10+ PRs that got feedback | The thesis in public; distribution through maintainers; data for K2 |
| 14–90 | **6 design partners.** A free 48-hour backfill, then a $15K pilot. Target: 5 onboarded, 2 paying, 1 with tiers live | K1 and K3; capture curves on private repos |
| 30–90 | **Paper: "Reliability is local"** [headline later withdrawn; RESULTS.md E4 B] (D1–D7, E–E4), after a novelty check against arXiv 2611.17440 (f09) | Credibility; citations |
| 45–90 | **Reviewer audit:** AI-review approvals compared with 30-day outcomes in partner repos | Proof of neutrality; partnership leverage |

All of it runs on free API quotas, public dumps and CPU.

## 8. Kill criteria

1. **K1: The record doesn't replicate in private repos.** E2–E4 used public repos and a noisy outcome: the failure-report flag has recall 0.31 (E), and noise is 28% of the variance in failure rates (E4).
   - *Test:* backfill 3 design partners, adding reverts and CI results to the labels.
   - *Kill if* the riskiest 20% of PRs hold under 30% of failures (against 44% in public data). *Drop the fleet view if* local records rank agents below 0.55 in partners' multi-agent repos.
2. **K2: There is no cross-customer value.**
   - *Test (AIDev, two weeks, $0):* predict each new deployment's first 10 PRs from similarity-matched deployments, and check whether shifts after known default-model releases co-move across repos.
   - *Kill the venture case if* matching beats the 0.52–0.53 cold start by under 0.05 AUC *and* the shifts don't co-move.
3. **K3: Nobody changes a decision or pays.**
   - *Kill if* fewer than 2 of 6 partners both switch on tiers and pay $15K by day 90.
   - *Fallback:* license the ledger to an analytics vendor.

## 9. Strongest objection

> "Your own data says reliability is local, so there's no bureau network effect, and about 30% of what you track is just the repo. What's left is a per-tenant feature built from data GitHub, LinearB or Faros already hold. Why is this a venture company?"

**Rebuttal.**
1. **Locality is why incumbents' data can't answer the buyer's question.** A product's record elsewhere predicts a new deployment at 0.50–0.54 (E2) and ranks agents inside a repo at 0.45, against 0.63 for the local record (E4). *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]* The PR description that buyers triage on today is worse than random (E3). The repo share is copyable; the agent-in-repo share (a third to a half of variance) and the config segments need our ledger.
2. **The referee can't be a player.** Reviewers contradict Copilot's assurances in 22% of blind-checked cases, against 6% for Claude Code (E). GitHub is conflicted about publishing that, as are Cursor-aligned Graphite and any reviewer grading its own misses. And PRs don't record the harness and effort settings that move a model's false assurance by 11–17pp (D3); our stamp does.
3. **Reading-based rivals hit a ceiling** of 0.71–0.74 on fresh work (D5), and stronger agents' failures may slip past more often (directional, D5). Adding the record lifts it to 0.78, with 82% pair accuracy (D7).
4. **Venture scale comes from autonomy and attestation** (steps 2–3), both local by construction.

If LinearB or Faros ships outcome-ranked tiers first, K3 will show it within 90 days, and our ledger becomes their acquisition target.

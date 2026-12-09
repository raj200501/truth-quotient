# Afterdone: outcome-linked review allocation for multi-agent engineering orgs

*Round 1, coding-fleet lens, 2026-12-09. Figures come from `research/RESULTS.md` (studies D1–D7, E–E4 and A); f00–f12 are the landscape files. Competitor pages were fetched 2026-12-09; nothing else was re-verified.*

## 1. Pitch

**Afterdone**: *Trust the record, not the report.*

Afterdone is a GitHub app that keeps an outcome-linked track record for every coding-agent deployment in your org: one agent, in one configuration, in one repository. It uses those records to decide which agent PRs get deep human review, which agent to trust in which repo, and whose "done" may gate a merge.

*Afterdone is a working name; the USPTO knockout search (classes 9 and 42) is pending.*

## 2. The insight

Whether an agent PR is right is best predicted by how that agent's earlier PRs held up *in this repository*. The agent's claims are noise or worse, and its reputation elsewhere barely helps.

- **The agent's word is noise, and acting on it backfires.**
  - Across 27,348 runs of 52 deployed systems on fresh 2026 tasks, a confident "done" predicts the hidden tests at within-task AUC **0.50**. Verified, unverified and caveated reports pass at 40.0%, 40.9% and 41.8% (D1).
  - In production, PRs asserting "tests pass" or "verified" draw human defect reports in **22.6%** of cases, against **14.2%** without the claim; 11.4% get feedback directly contradicting it (E).
  - Reviewing claim-free PRs first catches **15%** of failures in a 20% budget, worse than random (E3).
- **The deployment's own record works.** In 361k agent PRs, a deployment's earlier outcomes predict whether its next PR draws a failure report at AUC **0.72**, and whether it merges at 0.77 (E2). Reviewing the riskiest 20% of PRs catches **44%** of human-reported failures, 2.2× random; the riskiest 30% catches 59% (E3).
- **Reliability is local.** The same product's record in *other* repositories predicts at only **0.50–0.54** (E2). Of the variance in deployments' outcome rates, about 10% is shared by the same product across repos, about 30% by different agents in the same repo, and a third to a half belongs to that agent in that repo (E4). No leaderboard or vendor benchmark can tell a buyer how an agent will do in their codebase.
- **The local record ranks agents within a fleet.** In 574 repos running several agents, comparing PRs from different agents (so repo effects cancel), an agent's local record ranks whose PR will draw a failure report at **0.63** [0.56, 0.65]. Its record elsewhere scores 0.45 [0.39, 0.57] and the PR's claims 0.58. Local beats elsewhere by +0.18 [0.00, 0.25], p=0.02. For merges the two tie at 0.59 (E4).
- **Reading has a ceiling.**
  - Blind frontier AI reviewers reach **0.71** from the PR view and 0.74 with the full trace on fresh tasks (+0.035, not significant), against 0.97 on memorization-prone SWE-bench. They pass about 3 in 10 failed completions (D5).
  - Directionally, stronger agents fool them more: 40% of the strongest third's failed runs pass, against 25% of the weakest third's (p≈0.09, 100 failed runs; a powered test is running).
  - Reviewer plus track record reaches **0.78** and picks the passing run in 82% of pairs (D7).
- **Configuration changes behavior at equal capability.** False assurance (claiming success on failed work) is a stable trait, with split-half reliability 0.92/0.94 (D2).
  - The same model on the same tasks moves 11–17pp between harnesses. Opus 4.8 resolves 59% in Claude Code and 60% in Junie, yet its false assurance differs by 11.6pp.
  - More effort raised Opus 4.8's false assurance by 14.8pp and cut GPT-5.5's by 11.6pp (D3).
  - So a model update or an effort change can break a record.

**Where our data undercuts the lens.**
- **Routing is supported only per repo, and modestly.** The paired CI touches zero, merges show no edge, and per-task routing is untested. Faros already sells routing.
- **Part of the record is the repo, not the agent.** Most repos run one agent, where the two coincide (E4), and analytics vendors already hold repo-level data.
- **Within one deployment, the record can't rank PRs** (≈0.50; E2). That takes PR-level evidence.
- **A claim checker is the wrong product.** Execution receipts reach only 0.58 (D1).
- **A cross-customer bureau is unproven.** Even within one org, failure risk doesn't carry to a new repo (0.51; E4).

So Afterdone allocates review and autonomy across deployments, recommends which agent to trust in each repo, and stacks PR-level evidence within each deployment.

## 3. Wedge

**First buyer.** The Head of Developer Productivity or Platform Engineering is the champion and owns the dev-tool budget; the VP Engineering signs. The company has 200–2,000 engineers on GitHub and runs at least two agents (typically Copilot coding agent plus Claude Code or Codex). Agent PRs make up 15%+ of its merges, across 100+ agent × repo deployments.

**Why now.**
- "Coding agents are flooding pipelines with massive PRs" ([CodeRabbit](https://www.coderabbit.ai/)).
- 63% of large US firms require human validation of agent output, and the average team uses 4 AI coding tools (f11).
- GitHub's Agent HQ sends any issue to any vendor's agent ([GitHub](https://github.blog/news-insights/company-news/welcome-home-agents/)).
- Reviewers still triage on PR descriptions, which is worse than random (E3).

**First install: "Afterdone for GitHub".** An org-level GitHub App that reads PRs, commits, checks and comments, and writes only check runs and labels. It can also run as a CLI in the customer's CI, so code never leaves.
1. **Backfill and Review-Budget Report, in 48 hours.**
   - Finds agent PRs from bot authors, commit trailers and branch prefixes.
   - Parses claims (assurance flag precision 0.84, recall 0.79; E).
   - Links each PR to merge or close, change requests, red CI, reverts, 30-day same-line fix-forwards and failure comments.
   - Reruns E3 on the org's history: "your riskiest 20% of agent PRs last quarter held X% of your failures."
2. **Live tiers.**
   - Each agent PR gets its deployment's tier: `deep`, `standard` or `fast-lane`.
   - A required check allows auto-merge only where the record has earned `fast-lane`.
   - Within a deployment, the org's existing AI-review verdict is stacked with the record. That scored 0.78 in the lab (D7); in production it is a pilot metric.
   - Claims never raise trust. At cold start, assurance is the strongest failure signal and points the wrong way: more assurance, more failures (AUC 0.61; E4). So an unqualified "tests pass" raises risk.
3. **Fleet view.** For each repo with two or more agents, it shows whose PRs draw failures *here* (0.63; E4). The output is a recommended default agent per repo, not an auto-router.
4. **Config change-points.** An optional one-line Action stamps model, harness and effort on each PR. Any change opens a new record segment on probation.

**Price.**
- **Pilot:** $15K flat for 90 days, credited to year one.
- **Annual:** **$1.50 per agent PR scored**, tiering down to $0.75, with a $36K floor. At 3,000 agent PRs a month that is $54K/year.
- **For comparison:** CodeRabbit lists $24–72 per developer per month (f11).

**ROI and time-to-value.**
- **ROI:** catching 44% of failures means reviewing 20% of agent PRs instead of 44%, so under half the deep-review hours (E3).
- **Time-to-value:** backfilled deployments score on day 2. A new deployment reaches failure AUC 0.64 after 3–5 PRs with feedback and 0.68 after 6–10 (merge AUC 0.74 after 3–5). That is weeks, not quarters (E4).
- **Cold start:** a new repo inherits the org's merge prior (0.65 from the org's other repos). Any agent's record in those repos gives 0.64, so the prior reflects the org's reviewers, not the agent. Failure risk doesn't carry over (0.51) and is learned per repo (E4). Until it is, PRs default to `deep` plus the AI reviewer.

**Why a 2-person startup.**
- We sell neither an agent nor a reviewer, so we can grade both: "When vendors grade their own homework, buyers need someone they can trust" (a16z, f06).
- The install is read-only and the core is open source.
- Buyers see the counterfactual on their own history before paying.

## 4. Why funded companies aren't doing this

AI code review judges the diff. Engineering analytics judges the spend. Afterdone judges the deployment, from its outcomes, at the merge decision.

| Company | What it does instead | Overlap, honestly |
|---|---|---|
| **Arena** | An Alignment Index of *models*, measured in its own harness. Deceptive Completion averages 10% of sessions and 48% in code debugging. It sells to labs (f02) | Measures say-do gaps, but per model. Product records barely transfer to a given repo (0.50–0.54; E2) |
| **Judgment Labs** | A per-tenant "Fixes Without Evidence" judge with no norms (f12) | Claim checking, which caps near 0.58 (D1). No post-merge outcomes |
| **Braintrust, LangSmith, Arize (now Dynatrace), Galileo (now Splunk)** | Traces and evals for teams *building* agents (f02) | Can't see inside vendor agents; Codex keeps its traces server-side (f11) |
| **Transluce, Patronus, Goodfire, Mercor, Scale, Surge, SF Data, Mechanize** | Overselling research (34.7% of sessions); lab environments; probes that need model weights; data and traces sold to labs (f02, f06, f12) | None sells to the org deploying the agents |
| **CodeRabbit, Greptile, Graphite** (Graphite sells via Cursor) | Review each diff. CodeRabbit calls itself "the central validation layer for AI code". Greptile adds a codebase graph and TREX sandbox tests. Graphite adds stacked PRs and AI review ([CodeRabbit](https://www.coderabbit.ai/), [Greptile](https://www.greptile.com/), [Graphite](https://graphite.com/)) | Complements: their verdict is our PR-level input. They keep no deployment outcome record and can't neutrally grade their own misses; frontier reviewers pass ~30% of failed fresh work (D5) |
| **Jellyfish, DX, LinearB, Faros** | Adoption, cost and ROI for the budget owner ([Jellyfish](https://jellyfish.co/), [DX](https://getdx.com/), [LinearB](https://linearb.io/), [Faros](https://www.faros.ai/solutions/build-your-own-bench)). Jellyfish benchmarks 1,000+ orgs. DX tracks "AI-generated code by … agent". LinearB benchmarks "agentic PR yield", and gitStream "routes risky ones to the reviewers". Faros routes "the model, the agent harness, and settings such as reasoning level" using AI-scored replays | **Closest.** They already hold the repo-level share of our signal (about 30% of variance; E4). Faros's private replays fit locality, but they are AI-judged and aimed at cost. LinearB scores code risk, not the producing agent. No public page shows outcome-ranked review per deployment |
| **GitHub Agent HQ** | Multi-vendor mission control. "Your agent governance layer" sets which agents and models are allowed. Its metrics cover "Copilot's impact and usage" | The substrate, but also a rated party (§9) |

## 5. Moat and compounding

**What accumulates.** A ledger per deployment: config segments, claims, human and AI review verdicts as given, CI results, reverts, fix-forwards and incidents.

**Why it is hard to copy.**
- **Locality makes the asset unbuyable.** A third to a half of the variance in a deployment's outcomes belongs to that agent in that repo, and only about 10% to the product (E4). The buyer's own history predicts at 0.72–0.77; other repos predict at 0.50–0.54 (E2).
- **Part of it is perishable.** GitHub keeps Actions logs for 90 days by default ([docs](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization)). Per-PR model, harness and effort aren't recorded unless stamped. A competitor arriving a year later backfills a thinner ledger.
- **Neutrality,** plus a validity record we publish quarterly.
- **It compounds within a tenant.** Each repo added gives the next one merge priors (0.65; E4), though failure risk is still learned per repo.

**Network effects, stated as hypotheses.** E2 and E4 kill the naive bureau, because averages don't transfer between codebases. Three cross-customer effects could survive:
1. **Similarity-matched cold start.** Priors from deployments like yours (language, task mix, test density, harness config) that beat the 0.52–0.53 baseline.
2. **Change-point alerts.** D3's config effects showed on identical tasks, so a regression after a model update may show across customers before any one customer can see it.
3. **Reviewer calibration.** Which AI reviewer misses what, by stack.

If none holds, Afterdone is a sticky per-tenant product, not a bureau (K2).

## 6. Path to $100M+ ARR

| Step | Product (buyer) | Unit, ACV | Target | TAM logic |
|---|---|---|---|---|
| **1. Review allocation** | Deployment tiers, fleet view and stacked PR evidence (Platform/DevEx) | Per agent PR, ~$100K | 500 orgs → **$50M** | Coding was $4.0B of 2025 enterprise GenAI spend, and spend on AI agents and assistants grows 77.3% in 2026 (f11). If coding-agent spend reaches ~$15B by 2028 (our extrapolation), a 3–8% verification layer (f11 estimate) is $0.45–1.2B |
| **2. Earned autonomy** | Record-gated auto-merge and write-permission tiers, extended to infra and data agents, plus audit evidence (AIUC-1 has no report-vs-log control, f00) (CISO/GRC) | Per governed estate, ~$200K | 175 enterprises → **$35M** | Securing-AI spend $2.835B → $4.783B (2026–27); governance platforms $492M → >$1B by 2030 (f11) |
| **3. Deployment attestations** | Continuous "our agent-written code holds up" evidence for buyers' procurement teams, certifiers and insurers. Telematics, not car-model averages, as locality demands | Subscription, ~$50K | 400 companies → **$20M** | Vendors already pay for trust artifacts (AIUC roster, f11); no insurer has asked yet (f00) |

Total ≈ $105M. Willingness-to-pay figures are estimates. ACV tracks agent volume, and OpenAI already runs 3.1 agent-workdays per human workday (f11).

## 7. 90-day plan on a $0 budget

| Days | Milestone | Evidence for the seed |
|---|---|---|
| 1–21 | **Open-source `afterdone` CLI and GitHub Action** (Apache-2.0). It productizes our E2–E4 code and the `tq/` claim parser into a deployment ledger, fleet view and counterfactual capture curve for any org. We hand-audit 200 linked failures | Linker precision; installs; inbound DevEx leads |
| 7–45 | **Public Locality Index** on AIDev's 361k PRs plus GH Archive through Nov 2026. It shows each product's spread across repos, local agent rankings in multi-agent repos, and contradiction rates (Copilot 22%, n=84; Claude Code 6%, n=94). It has lookup pages for the 2,588 public deployments with 10+ PRs that got feedback | The thesis in public; distribution through maintainers; data for K2 |
| 14–90 | **6 design partners.** A free 48-hour backfill, then a $15K pilot. Target: 5 onboarded, 2 paying, 1 with tiers live | K1 and K3; capture curves on private repos |
| 30–90 | **Paper: "Reliability is local"** (D1–D7, E–E4), after a novelty check against arXiv 2611.17440 (f09) | Credibility; citations |
| 45–90 | **Reviewer audit:** AI-review approvals compared with 30-day outcomes in partner repos | Proof of neutrality; partnership leverage |

All of this runs on free GitHub API quotas, public dumps and CPU, as our studies did.

## 8. Kill criteria

1. **K1: The record doesn't replicate in private repos.** E2–E4 used public repos and a noisy outcome: the failure-report flag has recall 0.31 (E), and noise is 28% of the variance in failure rates (E4).
   - *Test:* backfill 3 design partners, adding reverts and CI results to the labels.
   - *Kill if* the riskiest 20% of PRs hold under 30% of failures (against 44% in public data).
   - *Drop the fleet view if* local records rank agents below 0.55 in partners' multi-agent repos.
2. **K2: There is no cross-customer value.**
   - *Test (AIDev, two weeks, $0):* predict each new deployment's first 10 PRs from similarity-matched deployments, and check whether shifts after known default-model releases co-move across repos.
   - *Kill the venture case if* matching beats the 0.52–0.53 cold start by under 0.05 AUC *and* the shifts don't co-move.
3. **K3: Nobody changes a decision or pays.**
   - *Kill if* fewer than 2 of 6 partners both switch on tiers and pay $15K by day 90.
   - *Fallback:* license the ledger to an analytics vendor.

## 9. Strongest objection

> "Your own data says reliability is local, so there's no bureau network effect, and about 30% of what you track is just the repo. What's left is a per-tenant feature built from GitHub data that GitHub, LinearB or Faros already hold. Why is this a venture company?"

**Rebuttal.**
1. **Locality is why incumbents' data can't answer the buyer's question.**
   - A product's record elsewhere predicts a new deployment at 0.50–0.54 (E2). Inside a multi-agent repo it ranks agents at 0.45, against 0.63 for the local record (E4). Arena's indices, Copilot's metrics and 1,000-org benchmarks are the wrong instrument.
   - The instrument buyers use today, the PR description, is worse than random: 15% capture (E3).
   - The repo-level share is copyable. The agent-in-repo share (a third to a half of variance) and the config segments need our ledger.
2. **The referee can't be a player.**
   - Reviewers contradict Copilot's assurances in 22% of blind-checked cases, against 6% for Claude Code (E). GitHub is conflicted about publishing that. So is Cursor-aligned Graphite, and so is any reviewer grading its own misses.
   - GitHub also can't see the harness and effort settings that move the same model's false assurance by 11–17pp (D3).
3. **Reading-based rivals hit a ceiling.** AI review and AI-judged replays top out at 0.71–0.74 on fresh work (D5). If the directional capability result holds, that ceiling falls as agents improve. Adding the record lifts it to 0.78, with 82% pair accuracy (D7).
4. **Venture scale comes from autonomy and attestation** (steps 2–3), and both are local by construction.

If LinearB or Faros ships outcome-ranked tiers first, K3 will show it within 90 days, and our ledger becomes their acquisition target.

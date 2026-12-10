# T4: A cross-customer regression radar for agent products and model updates

*Candidate thesis, 2026-12-10. Working brand **Probata** (CAUTION in `BRAND_CANDIDATES.md`; needs clearance).
Evidence IDs are rows of `EVIDENCE_LEDGER.md` (as of 2026-12-10). Replay results are exploratory. Prices are
assumptions; `ECONOMICS.md` prices no ratings product.*

## 1. One sentence

Platform-engineering leads who let AI agents and AI approvers ship code buy an alert, and an automatic tightening of
their review lanes, when the agent product they use starts failing more across many customers' repositories, because
one organisation sees too few PRs to notice in time. The timing: AI approvals shipped in Oct–Nov 2026, and agent
vendors change models and harnesses without telling buyers.

## 2. The wedge product

**What ships in 90 days.**
1. **Public bulletin (free).** A weekly table of failure-report rates for each agent product on public GitHub PRs.
   Rates are compared inside repositories that used the product before and after, so a change in who uses it is not
   read as a regression. Change points carry intervals.
2. **Org connector (paid).** A read-only GitHub App that runs inside the customer's perimeter (R7), advisory only
   (R15). It tags each agent PR with product, version and configuration where visible (R12) and joins it to the
   network panel.
3. **Lane hook.** When a product is flagged, it shrinks the customer's E10-style random lane for that product or
   raises its audit rate. It never widens a lane.

**Who installs it.** The head of platform engineering or developer productivity, at an organisation running two or
more agent products and at least one AI approver.

**Day 1.** A 90-day backfill: the customer's failure-report rate per product beside the network's, and how many
weeks the customer alone would need to see a doubling.

**Day 30.** Weekly alerts labelled "product-wide", "yours only" or "both", each linked to its PRs.

**Day 90.** Proven or killed: whether product-wide shifts are common, whether they precede the customer's own signal,
and whether tightening on them removes escapes in replay (section 11).

## 3. Buyer and budget line

- **Buyer:** head of platform engineering or developer productivity. Second signer: the change-management control
  owner; A-LIGN reportedly wants "drift/hallucination monitoring" around AI review (secondhand, note 14).
- **Budget:** engineering-intelligence and AI-tooling spend: $29–59 a seat a month, Jellyfish median about $35K a year
  (`ECONOMICS.md` §5).
- **Paid for today instead:** nothing. Vendor dashboards (GitHub's stop at merge, note 15), engineering-intelligence
  tool comparisons, developer complaints.
- **Second buyer, untested:** an agent vendor's quality lead, for early warning on its own product.

## 4. Why now (dated events)

- **2025-04-29.** OpenAI rolled back a model update for sycophancy (note 05).
- **Sep 2025.** Anthropic published a postmortem of three infrastructure bugs that had degraded output quality for
  weeks.
- **Feb–Mar 2026.** Codex's failure-report rate rose from 4–7% to 13–15% across 700–1,244 public repositories
  (L-E4-5).
- **Feb 2026.** COSO's GenAI guidance lists drift monitoring for AI outputs used as control evidence (note 14).
- **2026-10-28.** Copilot approvals GA (note 15). The AICPA announced a SOC 2 exposure draft whose AI points of focus
  include drift detection (note 14). Octoverse: agents started over 40% of GitHub PRs in September 2026 (note 15).
- **2026-11-17.** OpenAI's newest agent system card reported a known-obstacle omission rate of 22.28%, against 11.09%
  for its predecessor (note 04). GitHub's new Copilot review outcome metrics stop at merge (note 15).
- **2026-11-18.** Dash0 AutoMerge GA. Arena launched its Agent Arena Index.
- **2026-11-23.** Claude Approvals beta (note 15).

## 5. Evidence

| # | Claim | Source and status | Honest caveat |
|---|---|---|---|
| 1 | When Codex's failure-report rate roughly doubled across 700+ repositories in Feb–Mar 2026, a 30-day cross-customer record caught it; a cumulative record did not. | L-E4-5, SINGLE-RUN (audit-computed in `E4_skeptic.md` §B4); the rise is corroborated by `E6_skeptic.md` and `E6b_verify.md` | One product, one episode, original label. Codex's repository count rose from 119 to 710 to 1,244 in the same months (`E4_skeptic.md` §B4), so a change in its user mix is not ruled out. |
| 2 | The drift-guarded lane did not catch it. Codex's base rate went 0.9% to 8.1%; its lane PRs failed 3.5–8.5% mid-quarter; it was 5.1% of lane PRs and 10.6% of escapes. | L-E6b-11, SINGLE-RUN (audit-computed in `E6b_verify.md`) | Product and all-PR guards gave identical lanes (`E6b_verify.md` point 8). |
| 3 | A set-and-forget lane drifted, partly because one product's failure rate tripled. | L-E6-1 VERIFIED; L-E6-2 SINGLE-RUN (`E6_skeptic.md`) | Without Codex it still ran 2.9–3.4% against 2.5%. One of three causes. |
| 4 | Products explain little of the variance in failure-report rates; repositories explain a third. | L-E4-1, VERIFIED-WITH-ISSUES (`E4_skeptic.md`, `local_reliability_verify.md`) | Product 0.06 (interval 0.02–0.44, six products; 0.00 on the third-party label). T4 sells change, not level. |
| 5 | A product's cumulative record elsewhere predicts failures in a given repository at chance. | L-E2-2 SINGLE-RUN; L-IMP-12 VERIFIED-WITH-ISSUES | Rules out "pick the best agent from our ratings". |
| 6 | Recent records beat old ones. | L-E4-4, SINGLE-RUN (audit-computed in `E4_skeptic.md`) | r=0.52 vs 0.29, one panel design. |
| 7 | Where E10's random lane went over budget, the cause was sudden drift the 7-day guard missed; the guard stayed at 1.0 while one organisation went from 0.2% to 10.9%. | L-E10-6, SINGLE-RUN (`E10_verify.md`) | Both were single organisations (nodetool-ai, vm0-ai); no product cause shown. A product radar may not have helped. |
| 8 | Inside one organisation, network records add nothing to a random lane. | L-E10-7 VERIFIED; L-IMP-14 EXPLORATORY | R-STRAT 5.06% at 1.57 per 1,000 vs R-ALL 6.35% at 1.70. The network's value is not within-organisation ranking. |
| 9 | One organisation's stream is small. The largest public organisation had 4,090 PRs in a 56-day window. | L-E8-2, VERIFIED-WITH-ISSUES (`E8_verify.md`) | Public repositories only. |
| 10 | On benchmark tasks, a model version change at a fixed harness moved false assurance +9.1pp and resolve −9.3pp. | L-D-12, SINGLE-RUN | One contrast. Frequency in production not measured. |
| 11 | A random lane gives an unbiased outcome for PRs that skipped review: lane PRs failed at 0.98 times the reviewed rate. | L-E10-5, SINGLE-RUN (`E10_verify.md`) | No customer runs one yet. |

## 6. The frontier asset

1. **A cleaned outcome panel of 361k public agent PRs** with blind-checked labels (L-E1-10, L-E1-11) and one dated
   product shift (L-E4-5). Public data; rebuildable (F9).
2. **A within-repository change-point method** separating product change from user mix. Not built (section 13).
3. **Randomized-holdout outcomes pooled across customers:** the only unbiased measure of what an agent or approver
   lets through unreviewed (L-E10-5). No vendor runs a random holdout of live approvals (note 15 §5). They cannot be
   backfilled, and a vendor grading itself is conflicted.

Only item 3 and independence are hard to copy. Items 1–2 are a quarter's work for GitHub, Jellyfish or amplifying.ai.

## 7. Competitive map (checked 2026-12-10)

| Company | What they do | What T4 does that they do not | Copy speed |
|---|---|---|---|
| **GitHub** | Owns PR data for all agents; Copilot approvals; review metrics that stop at merge | Neutral attribution across vendors; post-merge outcome change points | Weeks; conflicted on Copilot |
| **Jellyfish** | AI Impact vendor comparison across 1,300+ customers, 121M PRs | Outcome change detection per product version, tied to lane gating | One to two quarters. Most dangerous on data |
| **amplifying.ai** | Public trackers of agent PR volume and merge rates per agent | Failure outcomes, not merge rates; within-repository design; private connector | Weeks on public data |
| **Arena** | Agent Arena Index from sessions on its own platform | Outcomes in customers' repositories | A quarter, if it ingested customer data |
| **Marginlab** and similar daily trackers | Daily public-benchmark runs of an agent CLI to catch degradation | Production outcomes, not a fixed benchmark | Not their model |
| **Dash0 AutoMerge** | Per-customer gate; "agreement with humans"; replays configs on past PRs | Cross-customer signal; independence from the gate | Holdout in weeks; no cross-customer data |
| **Datadog, Braintrust, Raindrop** | Per-tenant trace monitoring and online scoring | Pooled across tenants; outcomes, not judge scores | A quarter (Datadog) |
| **Catchpoint** (LogicMonitor) | Synthetic prompts to LLMs across regions, with fallback routing | Real outcomes from real work | Not their model |

## 8. What the VCs' portfolios are not doing

From notes 06 and 12: **Arena** (a16z, Lightspeed, Felicis, Khosla, Kleiner) rates models on its own traffic.
**Judgment Labs** and **Raindrop** (Lightspeed; CRV, YC) and **Braintrust** (a16z, ICONIQ, Greylock, Elad Gil) and
**LangChain** (Benchmark, Sequoia, Amplify) monitor one tenant at a time. **Patronus** (Lightspeed) serves labs.
**Applied Compute** (Kleiner, Lux, Elad Gil) turns traces into training. **AIUC** (NFDG, Ribbit) tests vendors
quarterly without production logs. **Goodfire** (Menlo) monitors from inside the model. **Dash0** (Balderton) gates one
customer's PRs.

The gap: none measures a named agent product's outcomes across customers' own streams, dates the change to a version,
and feeds it to the gate. Part of the reason may be that such changes are rare (section 11).

## 9. Moat and network effects, honestly

E10 shows a large organisation can run its own random lane and hold its budget in expectation (30 of 32, L-E10-4).
Do-it-yourself is the default competitor.

What a network adds:
- **Faster detection of product-wide shifts.** Arithmetic, not evidence: seeing 5% double to 10% at 80% power needs
  about 430 feedback PRs per product per window (about 900 PRs); a 1.5x shift needs about 1,460. The average focal
  organisation opens about 1,265 agent PRs a quarter across all products (40,482 ÷ 32, L-E8). Alone it needs months
  per product; ten such customers on one product need about two weeks.
- **Attribution.** When an organisation's own guard fires, the network says whether the product moved everywhere.

What it does not add:
- Better lanes inside an organisation (L-E10-7, L-IMP-14).
- Help with organisation-specific jumps, which caused E10's misses (L-E10-6).
- Much loss avoidance. In E6b the drifting product was 10.6% of escapes (L-E6b-11). At 1.65 escapes per 1,000 that is
  about 0.17 per 1,000 PRs. At $1,000 per escape (the break-even cost in `ECONOMICS.md` §4.3, an assumption) a
  customer with 10,000 agent PRs a quarter avoids about $7K a year, even if the Radar catches every such escape.

Network effect: real but narrow. Detection speed grows with customers per product; nothing else compounds. The
defensible part is independence and holdout labels, not the statistics.

## 10. Business model and numbers

All prices are assumptions. `ECONOMICS.md` found no price anchor for ratings.

| Line | Price | Who | Ceiling (assumption) |
|---|---|---|---|
| Public bulletin | Free | Everyone | Distribution only |
| Org connector with lane hook | Flat $15K a year ($10–25K), per organisation, not per PR (R9) | Organisations with ≥1,500 agent PRs a quarter and an AI approver | Loss avoidance alone is about $7K a year at 10,000 PRs (section 9); the rest must be attribution and audit evidence |
| Vendor early warning | $50–100K a year | 10–15 agent and approver vendors | About $1.5M a year in total |
| Ratings for procurement or insurers | None | Not a buyer yet (F13) | Not counted |

**Volume.** The network needs about 900 PRs per product per two-week window, all customers combined. A customer's
fee clears loss avoidance alone only above about 20,000 agent PRs a quarter.

**Reading.** Standalone, T4 fails F1 ("feature, not company") and F16 (no $1B path) on these numbers. Its case is as
the cross-customer layer of a certified-lane or approver-audit product (T1, T2): the one input a single customer
cannot compute.

## 11. Top 5 risks and kill criteria

1. **Product-wide drift is rare.** Kill if a census of public agent PRs from Aug 2025 to Nov 2026 finds fewer than 2
   product-wide shifts of ≥1.5x, lasting ≥4 weeks, across the six largest products, that survive repository fixed
   effects.
2. **The flagship episode is user mix, not the product.** Kill the Codex example if, in repositories active with
   Codex both before and after Feb 2026, the within-repository rise is under 1.3x.
3. **No lead time.** Kill if, in replay, the Radar flags shifts a median of fewer than 7 days before the affected
   organisations' own 7-day guards or E10 bounds would.
4. **No safety value in the lane.** Kill if adding Radar-triggered tightening to E10's replay does not cut pooled
   escapes or the organisations over budget in expectation by ≥15% at ≤10% coverage loss.
5. **No payer, or an incumbent ships it.** Kill if 25 buyer and 5 vendor conversations yield no paid pilot of ≥$10K
   by day 90 (R1), or if GitHub or Jellyfish ships per-agent-version outcome alerts before we have 3 paying
   organisations.

## 12. 90-day plan ($0 spend)

| Weeks | Experiment or conversation | Kill test | What changes the plan |
|---|---|---|---|
| 1–3 | Extend the public panel to Nov 2026; build the within-repository change-point method | — | If newer data cannot be labelled at E1's precision, use AIDev only |
| 2–4 | Codex within-repository test | Risk 2 | Fails: no proven episode; fold T4 into T1 |
| 3–6 | Drift census, six products, joined to release dates | Risk 1 | Rare shifts: sell "attribution of local alarms" inside T1 |
| 5–8 | Replay lead time; E10 with a Radar hook | Risks 3, 4 | Lead time without fewer escapes: sell to vendors |
| 4–12 | Weekly public bulletin | — | Vendor disputes open vendor conversations |
| 2–12 | 25 platform leads, 5 vendor quality leads, 3 auditors | Risk 5 | Auditors want drift evidence, buyers do not: sell to the control owner (T2) |

Each conversation asks: did you notice the last agent regression, how, and how many days late?

## 13. Needs proof

| Claim we would like to make | Experiment that would settle it |
|---|---|
| Codex's Feb–Mar 2026 rise was a product change. | Within-repository before/after on repositories active in both periods, with repository fixed effects. |
| Product-wide regressions recur. | The census in risk 1, with change points matched to dated releases. |
| The network sees shifts first, and tightening prevents escapes. | Risks 3 and 4 replays. |
| E10's two misses had a product cause, or none. | Decompose nodetool-ai's and vm0-ai's drift periods by agent product. |
| Shifts show on post-merge outcomes, not only on comments. | Reverts and fix-forwards within 30 days on the same panel (R3). |
| Private organisations drift like public ones. | The same census on a design partner's private stream. |
| Version-level ratings help procurement. | A buyer test against L-E2-2, which says cumulative product records do not. Until then, never claim it. |
| Pooled holdout outcomes rate AI approvers. | Two or more customers running random lanes on the same approver; compare escape rates with intervals. |

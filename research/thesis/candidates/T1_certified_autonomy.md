# T1: Certified autonomy for coding agents

*Working name: Mainprise (CLEAR in round 2 of `research/thesis/BRAND_CANDIDATES.md`; not legal clearance). Written
2026-12-10. Evidence cites ledger rows (`research/thesis/EVIDENCE_LEDGER.md`, as of 2026-12-10) or audits in
`research/studies/E_agent_prs_in_the_wild/audits/`. E8–E10 claims are checked against the ledger's new rows and
the audits' may-claim lists. All replay results are
exploratory. "Failure" means a human reported one; no post-merge defect has been measured.*

## 1. One sentence
Engineering leaders who run coding agents at volume buy a controller that lets a random, budgeted share of agent PRs
skip human review, sized and revoked by their own still-reviewed PRs. The timing: since 28 Oct 2026 AI approvals count
toward required reviews, and no approver vendor publishes a post-merge escape rate or runs a random holdout of live
approvals (landscape note 15, §2 and §5).

## 2. The wedge product
**Who installs it.** A platform engineer at an organisation with about 5,000+ agent PRs a quarter. It ships as a
self-hosted container or a read-only GitHub App that reads metadata only, never code or comment text (AUDIT_DIGEST R7).
It sits beside any approver: Copilot, Claude Approvals, Dash0, CodeRabbit, Qodo or a human ruleset.

**What ships in 90 days.**
- An outcome label built inside the buyer's perimeter: non-author failure reports, 30-day reverts and fix-forwards,
  red main after merge (R3).
- Strata from pre-review signals: the approver's verdict, PR size, docs-only and tests-only changes.
- A logged random draw per eligible agent PR inside each stratum. The lane share is s = B / ((1 − π) × U × e), where U
  is the 95% upper bound on the failure rate of that stratum's still-reviewed PRs (E10's rule).
- A per-organisation error budget B, in escapes per 1,000 agent PRs. 10% of lane PRs are reviewed anyway as audits, and
  a deployment's first 20 PRs are always reviewed.
- Auto-revoke when the control group's bound rises, and an evidence pack: sampling rationale, inclusion probabilities,
  lane sizes, audits, revocations.

**Day 1.** It imports 90 days of history and shows, per stratum, the lane a budget of 0.25%, 0.5% or 1% would certify.
Shadow randomization starts: designated PRs are still reviewed, so the merge path is unchanged (R15).

**Day 30.** A shadow report: designated PRs against the reviewed control, implied escapes per 1,000 against the budget,
the approver's verdicts inside the random holdout, and drift alarms.

**Day 90.** The customer can turn the lane on in one stratum. We can show balanced randomization, certified coverage
and label validity on the buyer's data, not the buyer's escape rate: at 10,000 agent PRs a quarter and 3.5% coverage, a
90-day lane holds about 350 PRs and about one expected escape.

## 3. Buyer and budget line
- **Title.** VP Engineering or Head of Developer Platform, who owns the auto-merge policy.
- **Budget.** Developer tooling. Compliance is the permission slip, not the payer: a SOC 2 audit plus a GRC platform
  costs about $30–50k a year in total (note 14, §6).
- **Paid today instead.** AI approvers (CodeRabbit $1–3 a review, Dash0 $0.60 a PR, Copilot bundled), analytics
  (Jellyfish median $35,020 a year), and above all reviewer hours (ECONOMICS.md §5).

## 4. Why now (dated)
- **Feb–Mar 2026:** Codex's failure-report rate roughly doubled across 700+ repositories (L-E4-5).
- **1 Sep 2026:** Copilot approvals in preview. **28 Oct:** GA, counting toward required approvals (note 15).
- **28 Oct:** Octoverse: agents started over 40% of GitHub PRs in September, 110 million (note 15).
- **29 Oct:** AICPA's SOC 2 exposure draft adds AI points of focus; comments close 15 Jan 2027 (note 14).
- **17 Nov:** GitHub's Copilot review outcome metrics ship; they stop at merge (note 15).
- **18 Nov:** Dash0 AutoMerge GA; Qodo Auto Approval. **23 Nov:** Claude Approvals beta. **24 Nov:** Dash0 holds PRs on
  production health, still with no holdout or escape rate (changelog, checked 2026-12-10).
- **Dec 2026:** Jellyfish: 0.9% of merged PRs had no human review at the median company, 12.8% at leading ones
  (note 15).

## 5. Evidence
1. **The agent's word is noise.** A confident "done" predicts hidden tests at within-task AUC 0.50 across 52 systems
   (L-D-1). *Caveat:* benchmark tasks.
2. **Reading-based approval weakens as agents improve.** Blind AI review reaches AUC 0.71–0.74 (L-D5-1). Pre-registered:
   stronger agents' failures are rated 0.069 more likely to pass (p<0.001) and fool the reviewer 40% vs 29% (p=0.008)
   (L-D8-1, L-D8-2). *Caveat:* one reviewer model family; the fooled gap loses significance without that family's
   systems.
3. **Assurances come with more failures.** +1.8pp [+1.3, +2.3] on a 10.3% base (L-E1-1). *Caveat:* observational;
   +0.2 to +0.5pp on third-party reports (L-E1-3).
4. **Records find environments, not safe PRs.** 2.2x random across organisations, 1.2x inside one, chance inside a
   repository (L-E3-1, L-E3-2). *Caveat:* the label is review comments, about 67% genuine.
5. **Left alone, a lane drifts; a per-lane certificate locks out.** 3.37% against a 2.5% target; the controller shut on
   Jan 29 (L-E6-1, L-E6-4). *Caveat:* replay.
6. **An error budget held on the pooled stream.** 1.65 escapes per 1,000 PRs against 2.5, 11.2% fast-tracked; audits
   and probation carried it, not re-certification (L-E6b-2, L-E6b-5; `E6b_verify.md` items 3, 6, 11). *Caveat:* 25% of
   lane PRs audited, not 10%; one quarter, used before.
7. **One organisation cannot certify a risk-selected lane at public volumes.** The certifier needs about 1,460
   failure-free window PRs, about 14,700 once its own lane enters the window; the largest had 4,090. A network lane held
   in only 2 of 13 organisations where it covered 5%+, and inside an organisation did no better than random
   (L-E8-2, L-E8-4, L-E8-5; `E8_verify.md` items 2, 5, 6). *Caveat:* specific to that bound.
8. **A random lane sized by the reviewed PRs opened everywhere.** All 32 large organisations: 6.35% pooled, 3.5% median,
   1.70 escapes per 1,000, within budget in expectation in 30 of 32 (network lane: 22). Lane PRs failed at 0.98–0.99
   times the control rate (L-E10-2, L-E10-4, L-E10-5; `E10_verify.md` items 2, 3, 5, 6). *Caveat:* 6 of 32 over budget in realized escapes;
   exploratory.
9. **Its misses were sudden drift.** One organisation went from 1 failure in 644 window PRs to 10.9%; the 7-day guard
   never moved (L-E10-6; `E10_verify.md` item 7, may-not 7).
10. **AI silence is a weak approval signal.** Before any human spoke it lowered failures by 0.49pp [−0.84, −0.12]; a
    smallest-PRs lane did at least as well (L-E9-3, L-E9-4;
    `E9_verify.md` may-claim 2, may-not 1).

**Coverage economics** (E10 test quarter; L-E10-2, L-E10-8). Coverage is about the budget divided by the failure rate.

| Budget | Pooled coverage | Escapes per 1,000 |
|---|---|---|
| 0.25% | 6.35%; median organisation 3.5%; organisations failing at 15–16% get 1–3% | 1.70 |
| 0.5% | 12.0% | 3.3 |
| 1% | 19.0% | 6.1 |

At a strict budget this skips a few percent of reviews. Bigger lanes need a looser budget the buyer accepts in writing,
or strata that fail less (E11, running, no verified result).

## 6. The frontier asset
1. **A pre-registered failure record of autonomy designs on 361k production agent PRs.** Set-and-forget drifts and
   per-lane certificates lock out (E6). Risk-selected lanes cannot be certified inside one organisation, and network
   thresholds break per-organisation budgets (E8). A randomized lane held in expectation in 30 of 32 (E10). E6b, E8 and
   E10 were re-implemented independently. Incumbents' public material shows dry runs, agreement-with-humans and risk
   scores (note 15), not randomized controls.
2. **D8**: reading-based review misses more as agents improve, a case approver vendors cannot make.
3. **Holdout labels on live AI approvals**, per organisation and approver. They cannot be backfilled and grow only with
   customers.

**How hard to copy.** Items 1–2 give a one-to-two-quarter lead once published; the math is a page. Item 3 is the only
compounding asset, and it does not exist yet.

## 7. Competitive map (checked 2026-12-09/10)

| Company | What it does | What T1 adds | Time to copy |
|---|---|---|---|
| GitHub Copilot approvals | Approval counts toward required reviews; metrics stop at merge | Random holdout, budget, auto-revoke, other approvers | One quarter, free in seats; grades itself |
| Dash0 AutoMerge ($110M B) | Scored approval, dry run, replay, production-health holds, SOC 2 guidance | Randomized control; escape rate | Weeks. Closest threat |
| CodeRabbit Triage | Auto-merges low-risk PRs | Measures what it lets through | One quarter; audits itself |
| Qodo Auto Approval | Approval counts as one review | Same | One quarter |
| Anthropic Claude Approvals | Policy-file approvals, observe-only mode | Same, cross-vendor | One quarter; samples its own approvals in-house (note 14) |
| Cognition Devin Autoapprover | Approves selected PRs without human review | Same | One quarter |
| LinearB gitStream | Rules auto-approve docs, tests, small fixes | Certifies those rules against outcomes | 1–2 quarters |
| MergeShield | Per-agent trust scores, merge rules | A bound; trust scores are risk selection, which failed inside an org (E8) | Fast |
| Jellyfish, Faros, Swarmia | Measure AI-only review, reverts, rework | Decide and enforce the lane | Two quarters |
| DIY (PagerDuty, Rootly, Vercel) | Per-group eligibility, planned sampling | Randomization, sizing, revocation, auditor pack | A sprint |

## 8. What the VCs' portfolios are not doing
- **Evals and judges:** Lightspeed (Judgment Labs, Raindrop, Arena, Patronus); a16z (Arena, Braintrust, Preference
  Model); Felicis and Khosla (Arena); Greylock, ICONIQ, Elad Gil (Braintrust); Benchmark, Sequoia, Amplify (LangChain);
  YC (Raindrop, Laminar, HUD). They grade outputs by reading, which D8 shows weakens. [Superseded: D8 used one reviewer model family
  on benchmark tasks and tested no vendor's product; D9 did not find this pattern at the system level (RESULTS.md D9).]
- **Data and environments:** Kleiner (Applied Compute), Felicis and General Catalyst (Mercor), Radical and Founders Fund
  (Prime Intellect), Index and Accel (Scale). They train agents, not gate them.
- **Safety and assurance:** Menlo (Goodfire), NFDG (AIUC: quarterly vendor audits, no production telemetry).
- **Code review:** Atomico and Smash (CodeRabbit), Qumra (Qodo), Menlo (Greptile), Balderton (Dash0). They sell the
  approval.

**The gap.** None runs randomized controls on live production decisions or states a per-organisation escape rate.
Balderton, Menlo and Atomico are conflicted. Note 12's least-conflicted leads: Redpoint, Accel, Thrive, Spark,
Conviction, NEA, Bessemer, General Catalyst.

## 9. Moat and network effects, honestly
- **DIY is the main competitor.** E10 shows one large organisation can certify its own random lane
  (L-E10-2). The rule fits on a page.
- **The network adds nothing to lane sizing.** Inside an organisation, network records chose no safer PRs (E8) and did
  not help as strata (R-STRAT 5.06% vs 6.35%; L-E10-7).
- **It may add drift detection.** E10's misses were sudden drift, and a recent cross-customer product record saw Codex's
  shift within weeks (L-E4-5). Whether it would have caught E10's two misses is untested (§13).
- **It may add cross-vendor approver ratings**: escape rates inside random holdouts across customers. Not built.
- **Independence rests on design, not evidence of bias.** E9 found no sign of vendor reviewers going easy on their own
  agents, but cannot see gaps under about 10 points (L-E9-7).
- **Defence:** integration across approvers, an evidence pack auditors accept, accumulated holdout labels. A weak moat
  at seed.

## 10. Business model and numbers
From `research/thesis/ECONOMICS.md`; review time, audit cost and prices are assumptions.
- **Value.** A skipped review is worth about $50. With deep audits at $210, net value is about $29 × coverage per agent
  PR: $0.87 at 3%, $1.74 at 6%, $5.80 at 20%. If audits are ordinary reviews, about $45 × coverage.
- **Pricing.** Flat per organisation (R9): a paid 60-day shadow pilot at $10–15k, then $25k a year up to 10,000 agent PRs
  a quarter and $60k up to 40,000.
- **Volume needed.** A $25k fee pays back at about 3,600 agent PRs a quarter at 6% coverage, 7,200 at 3%. A $100k fee
  needs 14,400 at 6% (ECONOMICS §8).
- **ACV.** $25–60k central. About $100k needs 17,000 agent PRs a quarter at 20% coverage.
- **Market.** Serviceable about $26M (2027) and $98M (2029) central; under $4M low, over $1B high (ECONOMICS §6).
- **Verdict.** At strict budgets this is a niche. The venture case needs 0.5–1% budgets or 20%+ stratified coverage,
  plus an independent approver rating priced on top.

## 11. Top 5 risks, each with a kill criterion
1. **Coverage too small.** Narrow to low-failure organisations or stop if E11 does not raise pooled focal coverage by
   ≥25% over E10 in both periods (its H1) and partners' certified coverage at a 0.5% budget is under 8%.
2. **Buyers won't randomize or name a budget.** Kill if fewer than 3 of 20 qualified engineering leaders sign a paid
   shadow pilot within 75 days.
3. **An incumbent ships a holdout.** If GitHub or Dash0 ships a random holdout with an escape report before we have 3
   paying customers, stop the controller and test the independent rating alone.
4. **The label does not hold.** Kill the certification claim if our in-perimeter label has under 70% precision against
   blind expert review of 200 partner PRs.
5. **Drift breaks budgets.** Stop going live if, in replay with a faster detector, more than 2 of 32 organisations stay
   over budget in expectation, or a partner's shadow lane runs over twice its budget for two consecutive 14-day periods.

## 12. 90-day plan ($0)
- **Weeks 0–3, research.** Finish E11 and its independent check. Replay a faster drift detector (CUSUM on the control
  group against the 7-day guard), tuned on dev, scored on E10's test quarter. Compute 30-day reverts and fix-forwards in
  the busiest AIDev repositories to test the label (R3).
- **Weeks 1–6, conversations.** 20 engineering leaders at organisations with 5,000+ agent PRs a quarter. 5 SOC 2
  auditors, starting with Schellman and A-LIGN, asked note 14's question: would they weight an independent random
  re-review over an approver's self-reported holdout?
- **Weeks 4–12, pilots.** 2–3 paid shadow pilots on customers' infrastructure, so we carry no compute cost, each with a
  200-PR blind label check in its first two weeks.
- **What changes the plan.** E11 fails: sell only at 0.5–1% budgets or to low-failure organisations. Auditors accept
  self-reported holdouts: drop the independence pitch. Buyers refuse random designation: stop. Fewer than 5 of 20
  prospects at 5,000+ agent PRs a quarter: wait for volume.

## 13. Needs proof

| Claim we want | Experiment that would settle it |
|---|---|
| Pre-review strata raise coverage without breaking budgets | E11 H1 and H2, independently re-implemented |
| The lane holds a budget run forward | Shadow, then live lanes at 3+ customers for 2 quarters; pooled escapes ≤ B |
| Comment-based escapes track real defects | 30-day reverts, fix-forwards, incidents; 200-PR blind expert check per partner |
| A faster detector catches sudden drift | CUSUM against the 7-day guard on E10's misses, tuned on dev only |
| Cross-customer alarms catch drift sooner | Replay: does a pooled product signal fire before E10's two over-budget organisations break? |
| Approver verdicts make useful strata | Each approver's false-approval rate inside random holdouts at 3+ customers |
| Auditors value an independent holdout | 2+ of 5 auditors would request or weight it in 2027 Type II periods |
| It works in private enterprise repositories | Pilot data; AIDev is public repositories only |
| Behaviour does not change once review is skipped | Live lane against shadow failure rates |

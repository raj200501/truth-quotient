# Red team: the incumbent PM seat (Copilot code review and approvals)

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of anyone at GitHub or of any real person.*

*Written 2026-12-10 from the seat of a senior PM for Copilot code review and approvals at GitHub. Inputs: the
synthesis, judge memos, economics, ledger, RESULTS (E5–E11), the E10 and E11 audits, landscape notes 06, 12, 14, 15,
and free web checks (section 5). E12 and E13 results are not assumed. No money spent.*

## 1. Verdict in five lines

1. **Pass on the controller as a company.** My team could ship a random holdout, a per-repository escape rate and a
   budgeted lane for Copilot approvals in about 20–28 engineer-weeks: one squad, one quarter to public preview.
2. **What slows me is not engineering.** Legal will not let GitHub sign "acceptable escapes", and the product tells
   my best customers to shrink AI-approval lanes. So I would ship a holdout and a metric, and leave the dial to others.
3. **Independence is weaker than the thesis says.** In a randomized holdout the grader is the customer's own reviewer,
   not GitHub. On GitHub I already see every approver's reviews, so I am cross-vendor by construction.
4. **What I cannot credibly do:** sign an auditor-facing attestation about my own approver, publish Copilot-versus-
   CodeRabbit rates across customers, or see production incidents.
5. **Partner, not acquire, not deliberately crush.** But a free holdout setting would commoditize Day 1 and Day 30
   within two to three quarters of strategic customers asking.

## 2. Attacks, ranked by severity

### A1. Serious: I can ship the core in one quarter, on primitives I own

**Argument.** Here is my estimate, assuming one squad of four to five engineers and a part-time data scientist.
- **Holdout of Copilot approvals: 4–6 weeks.** Approval assessments that do not count already exist (preview note,
  1 Sep). The work is a seeded random hold, a label, an audit-log event and enterprise, organisation and repository
  settings.
- **Per-repository escape rate: 6–8 weeks, plus 2 data-science weeks.** It goes in Repository insights and the usage
  metrics API. I already compute `total_merged_no_human_change_request_after_review`. I would add the holdout cohort,
  revert linkage through GitHub's own revert PRs, a 30-day window and an exact interval.
- **Budgeted lane: 4–6 weeks.** This is a setting under which Copilot approvals count only on a random share sized by
  the bound, with automatic shrink and admin alerts. E10's rule fits on a page (`SYNTHESIS.md` §5).
- **Shared work: 4–6 weeks.** GHES parity, docs, privacy and legal review, accessibility.
- **Third-party approvers: +3–4 weeks.** A ruleset rule requiring a human on a random N% of PRs, whoever approved.

Total: 20–28 engineer-weeks. Dash0 is faster: dry run and replay already ship (note 15 §7).

**Evidence.**
- Copilot approvals are off by default. The settings are path globs (up to 15) and on/off toggles at enterprise,
  organisation and repository level. "Approvals... are not available through the API" (docs, fetched 2026-12-10).
- Today's outcome metrics stop at merge (17 Nov changelog).
- MOAT memo §4: T1 copyable by GitHub, Dash0 and CodeRabbit.

**What would answer it.** A reframe: the controller is not the product. Sell what sits on top of any vendor's
holdout, and make K7 the plan, not a kill criterion. Ask Dash0 and GitHub partner teams whether they would expose
holdout assignments through an API.

**$0 test.** None on public data; K7's weekly changelog watch is the free check.

### A2. Serious: independence and cross-vendor coverage mostly vanish for a randomized holdout on GitHub

**Argument.** The thesis says an approver cannot credibly grade itself (`SYNTHESIS.md` §6). But in a holdout the
customer's engineers review the held-out PRs; GitHub only draws and counts, and an auditor can re-perform both from an
exported assignment log and seed.

I also receive every approver App's review events, so a ruleset holdout that ignores who approved is neutral toward
my competitors. Independence stays real in three places only:
- Copilot's own escape rate in an auditor's file;
- comparisons across customers;
- SCMs other than GitHub. GitLab Duo approvals do not count toward required approvals (note 15 §2), so that market is
  thin today.

**Evidence.**
- E9 found no softer same-vendor review and could not see gaps under 10 points (L-E9-7).
- No relying party has asked for independent evidence (ledger §4 item 20).
- Anthropic already samples its own approvals in-house, risk-weighted (note 14, summary 3).

**What would answer it.** K4, asked sharply. Ask five SOC 2 firms: "Is a vendor-run random holdout, with an exportable
assignment log and seed that you can re-perform, sufficient?" If three say yes, the independent tier has no buyer.

**$0 test.** In AIDev (E9's data), count the focal organisations where two or more distinct AI review products each
reviewed 50+ PRs in a quarter. Note 15 §6 counts PRs reviewed by more than one product but gives no organisation-
level figure. If most organisations run a single approver, "cross-vendor" is a slide, not a product.

### A3. Serious: the product shrinks the lanes my customers and I are growing

**Argument.** Certified coverage is 3.5% at the median organisation at B 2.5, 1–3% at high-failure ones (L-E10-2).
Teams that already let AI approve run larger lanes:
- Dash0, 46% of merges;
- Vercel, 58% (unverified);
- Intercom, 19.2%;
- PostHog's StampHog, about 20%;
- Jellyfish's "leading" companies, 12.8% AI-only review.

(note 15 §4, §6). A buyer with a lane hears "cut it by three quarters"; one without
a lane rarely has the volume to pay $25k (`ECONOMICS.md` §8: 3,600 agent PRs a quarter at 6%). I would not co-sell a
product that cuts Copilot approval usage.

**Evidence.** MOAT memo §9 objection 3. E11 removed stratification as a way to grow the lane (`E11_verify.md`
may-claim 2). Coverage grows only with a looser budget (L-E10-8: 12.0% at B 5, 19.0% at B 10).

**What would answer it.** K2, plus one more question for buyers who already run a lane: "Would you sign B 10 to keep
your current lane?" Reframe: "evidence to keep your lane", not "permission to open one".

**$0 test.** For each of E10's 32 focal organisations, compare the share of merged agent PRs that drew no human
feedback with E10's certified share at B 2.5, 5 and 10. This is the de facto unreviewed lane. If most de facto lanes
exceed the B 10 share, the product is a shrink product on public data.

### A4. Serious: a live lane cannot be read-only, and it runs on my enforcement primitives

**Argument.** Day 1 is "a read-only GitHub App" that "never casts an approval" (`SYNTHESIS.md` §3). A live lane must:
- block held-out PRs until a human approves, which takes a required status check and `checks: write`;
- let lane PRs merge on someone's approval. Under required reviews that is the AI approver's approval, or a bypass.

Both rest on things I control. I could change how Copilot approvals interact with third-party checks in any release,
for good product reasons, and my approval settings are not in the API.

**Evidence.** GitHub's approval docs (section 5); note 15 §2.

**What would answer it.** A technical spike, then a written integration contract with each approver vendor.

**$0 test.** Build the holdout as a required check in a free GitHub organisation, with Copilot approvals scoped by
path. Confirm three things:
- a held-out PR cannot merge on Copilot's approval alone;
- a lane PR can;
- new commits do not break the assignment.

### A5. Serious: the evidence measures a different unit from the one I would sell

**Argument.** E10 sizes a lane that skips human review, using human-reviewed PRs as the control. No AI approver
exists in the data, which predate approval features (`SYNTHESIS.md` §4 row 16). The actual product holds out AI
approvals. Its failure rate is the rate humans flag among PRs an approver would pass, and nobody has measured that.
The rate could be much lower than base, giving larger lanes, or path scoping could leave few eligible PRs.

The label is review comments, about 67% genuine at best, with no post-merge outcome (ledger §4 items 1–2). 66 of
150 blind-confirmed defects were CI failures raised inside review (item 4), which a lane that still requires CI
catches anyway. GitHub sees reverts and Dash0 sees production; the startup sees neither without integrations.

**What would answer it.** Pilot per-approver false-approval rates in holdouts at three customers.

**$0 test.**
- The 30-day revert and fix-forward labels on AIDev (plan, week of 21 Dec).
- Re-run E10 without CI-failure reports in the label. If results move a lot, the budget mostly measures CI.

### A6. Minor: if E12 finds a network lead time, it helps me more than the startup

**Argument.** Agents started 110 million GitHub PRs in September (Octoverse). If a cross-organisation signal sees
regressions first, it is best run where every organisation's PRs live. A startup with 3–20 customers has a far
smaller network. The MOAT memo §4 already gives T4 to GitHub.

**What would answer it.** A reframe before E12 reads out: a tighten-only alarm offered with a platform partner, or
nothing.

**$0 test.** E12's pre-registered design already covers this. Add one analysis: how many organisations does the
network need before its lead time appears? If the answer is hundreds, a seed company cannot reach it.

### A7. Minor: approval provenance is a bug I can fix at the source

**Argument.** At one fintech, 71 of 263 gated merges rested on an agent's approval cast through a human's account
(note 15 §6). That is the Day 1 hook. Token-type attribution is an audit-log field for me; a startup can only infer
it.

**What would answer it.** Buyer conversations: do they want detection now, or will they wait for the platform?

**$0 test.** None.

## 3. What the founders would have to show to change my verdict

1. **Auditors.** Two or more of five SOC 2 firms say a vendor-run holdout is not sufficient and that they would
   weight a third party's (K4, asked as in A2).
2. **Multiple approvers.** At least 5 of 20 qualified buyers run two or more AI approvers, or more than one SCM, at
   5,000+ agent PRs a quarter (K3, extended).
3. **Signed budgets.** At least 3 of 20 buyers sign B 5 or looser in writing. At least one of them already runs a
   lane larger than its certified share and keeps it with the product (A3).
4. **Post-merge outcomes.** A pilot links held-out escapes to reverts or incidents, and the comment label agrees at
   70% or better (K5).
5. **A partner commitment.** One approver vendor agrees in writing to expose holdout assignments through an API.

If 1–3 hold, I move to a partner meeting. GitHub still would not acquire.

## 4. A better wedge

**Narrower, not new: approval-enablement evidence for enterprises whose AI approvals are still switched off.** At
enterprise level, "Disabled everywhere" is the default. Turning approvals on is the decision that compliance blocks
(note 14 summary 4–5; Dash0's guidance: auto-merge "is the hardest point to defend in an audit").

Sell the Day 30 shadow report as the evidence for that decision. It needs no live lane, no signed budget and no
enforcement on my primitives (A4). It grows approval usage instead of shrinking it (A3), so every approver vendor, me
included, has a reason to refer customers.

The moat is the auditor relationship and the Running Fix format, not the randomizer. The risk is the $24–49k
compliance budget, so price it as a paid pilot that converts when a lane goes live.

**Test.** In the 20 buyer conversations, count who has AI approvals off or narrowly scoped, and whether a report
would change that within a quarter.

**Most defensible part of the roadmap against me:**
the auditor-facing Running Fix with a CPA partner; the buyer-signed budget, which I will not sign; cross-customer
approver comparisons, if data ever accrues.

**Least defensible:**
the approval ledger and backfill; the holdout randomizer and per-repository rate; the network radar (A6).

**T5 sits in between.** Agent HQ already dispatches to several agents, so randomized dispatch is easy for me, but
telling a customer Copilot lost is awkward. E13 decides whether the effects are detectable at all.

## 5. Sources

Web, checked 2026-12-10:
- GitHub, configure Copilot code review (approval settings; "not available through the API"): https://docs.github.com/en/copilot/how-tos/copilot-on-github/set-up-copilot/configure-code-review
- GitHub, approvals preview, 1 Sep 2026: https://github.blog/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests
- GitHub, Max and approvals GA, 28 Oct 2026: https://github.blog/changelog/2026-10-28-copilot-code-review-merge-with-confidence-with-max-and-approvals
- GitHub, Repository insights outcomes, 17 Nov 2026: https://github.blog/changelog/2026-11-17-track-copilot-code-review-outcomes-in-repository-insights
- GitHub Octoverse, 28 Oct 2026: https://github.blog/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/
- Dash0 AutoMerge GA (dry run, modes, 1 credit per scored PR; no December entry found): https://www.dash0.com/changelog/automerge-is-generally-available
- Dash0 compliance guidance: https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance
- Qodo Auto Approval Workflows: https://qodo.ai/blog/introducing-auto-approval-workflows-and-agent-session-review
- Futurum on Qodo "earned autonomy", 20 Nov 2026. Manual loosening only; no sampling, no post-merge outcomes; the page says it is AI-generated: https://futurumgroup.com/?p=98287
- CodeRabbit Triage auto-merge rule (no post-merge monitoring found): https://docs.coderabbit.ai/triage/guides/merge-low-risk-pull-requests
- LeadDev survey, CodeRabbit note, 22% track escaped defects: https://leaddev.com/wp-content/uploads/2026/11/FINALL-AI-Code-Review-Report-2026.pdf
- LinearB gitStream (rule-based auto-approval; "merge governance" promised): https://linearb.io/platform/gitstream
- Graphite Agent (formerly Diamond) and merge queue; no AI-approval auto-merge found: https://graphite.com/blog/introducing-graphite-agent-and-pricing and https://graphite.dev/features/merge-queue

None describes a random holdout of live approvals, a per-approver post-merge escape rate, or a budget-sized lane.

Repository: `SYNTHESIS.md`; `judging/MOAT_memo.md` §4, §9; `ECONOMICS.md` §8; ledger L-E9-7, L-E10-2, L-E10-8, §4
items 1, 2, 4, 20; `E10_verify.md`; `E11_verify.md`; notes 14 and 15.

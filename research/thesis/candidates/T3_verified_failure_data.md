# T3: Verified failures that fooled the approver, as sealed evals for labs and review vendors

*Candidate thesis, 2026-12-10. Working brand **Merent** (CLEAR in `BRAND_CANDIDATES.md` round 2; needs legal
clearance). Ledger as of 2026-12-10. Economics from `ECONOMICS.md` §7 and landscape note 16 §8; any figure without a
source is an **Assumption**. Replay results are exploratory.*

**Verdict.** On our evidence T3 is a by-product line, not a company. The one form worth testing is a fresh, sealed,
scores-only evaluation of real agent failures that passed an AI reviewer or the agent's own "done", sold to AI-review
vendors and lab eval teams. Do not pitch training-data sales.

## 1. One sentence

AI-review vendors and lab eval teams pay for a monthly, sealed test of how often their reviewer or judge passes real
coding-agent failures that already fooled an approver. Why now: AI approvals count toward merges since 28 Oct 2026,
stale benchmarks flatter reviewers (0.97 vs 0.71), and reviewers miss stronger agents' failures more often (D8).

## 2. The wedge product

**What ships in 90 days: the escape set.**
1. **Mining ($0).** Fresh public agent PRs, opened after current model cut-offs, where the agent asserted tests pass
   or every AI reviewer was silent, and a human then reported a concrete failure that a fix resolved. Keep cases
   whose fix yields a fail-to-pass test.
2. **Validation.** Two founders label each case blind for "knowable from the issue" (round-1 K1) and drop unsolvable
   tasks. No AI annotation on final labels (ledger §4 item 5).
3. **Sealing.** Tasks stay with us. The buyer registers an endpoint for its reviewer or judge and pays its own
   inference. Only scores leave (note 16, form B).
4. **Report.** False-pass rate with an exact 95% interval, split by the authoring agent's capability tier (D8 design)
   and failure family (tests/CI, bug, wrong approach, incomplete; E1).

**Who installs it.** No software install. The buyer's eval lead registers an endpoint. Data partners join only under
an opt-in data-rights addendum.

**Day 1:** the reviewer's false-pass rate on 150+ sealed failures, beside its rate on an equal-size set mined from
free SWE-rebench tasks. **Day 30:** the second monthly refresh, on tasks the buyer cannot have trained on. **Day 90,
proven or not:** at most 20% unknowable on double annotation; the set separates two reviewers by at least 3 points
more than the free set (task-clustered CI above 0, pre-registered, R5); one cash order of $20K or more.

## 3. Buyer and budget line

- **Primary:** head of evaluation at an AI-review or approver vendor (CodeRabbit, Greptile, Qodo, Dash0). Budget:
  model-quality R&D. Today: public benchmarks, in-house sets (DoorDash's DashBench, 105 adjudicated cases; note 16)
  and Martian's open Code Review Bench (note 15). Little outside spend.
- **Secondary:** coding post-training or eval lead at a lab or agent company. Budget: RL environments and evals; one
  lab's outside spend is estimated at "tens of millions annually" (Wing, note 16). Today: Mercor, Surge, Scale,
  Turing, SF Data, free SWE-rebench V2 (32,079+ tasks) and their own production logs.
- **Not the buyer:** the engineering organisation that produced the failures. It owns the data and buys assurance
  (T2), not data sales.

## 4. Why now (dated)

| Date | Event (source) |
|---|---|
| 23 Feb 2026 | OpenAI stops reporting SWE-bench Verified as "increasingly contaminated" (note 16) |
| 10 Mar 2026 | METR: grader pass rate exceeds maintainers' merge rate by 24.2 points (note 16) |
| 8 Jul 2026 | OpenAI: "~30% of SWE-bench Pro tasks are broken"; asks for new developer-built benchmarks (note 16) |
| 21 Aug 2026 | 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them (note 15) |
| 1 Oct 2026 | SF Data: "naïve user approval is not always evidence of correctness" (note 07) |
| 28 Oct 2026 | Copilot approvals GA; they count toward required approvals (note 15) |
| 17 Nov 2026 | GitHub's review outcome metrics stop at "no later human change request" (note 15) |
| 18–23 Nov 2026 | Dash0 AutoMerge GA; Claude Approvals beta (note 15) |
| 19 Nov 2026 | Apollo Research: "Evaluating monitor trust is a nascent research area" (note 17) |

## 5. Evidence

| # | Claim (pitch-safe) | Source | Caveat |
|---|---|---|---|
| 1 | 52 systems' confident "done" predicted hidden tests at chance (AUC 0.50) on 221 fresh tasks. | L-D-1 | Benchmark. |
| 2 | Done, tests claimed and green: hidden tests still failed 44.6% (n=7,809). The agent's tests cannot be the verifier. | L-D-3 | 28.5% with a precise spec (L-D-4): many failures are under-specified tasks. |
| 3 | The same blind reviewer scored 0.97 on 2024 SWE-bench and 0.71–0.74 on fresh tasks, passing about 3 in 10 failures. | L-D5-1, L-D5-3 | One reviewer family; memorization inferred. |
| 4 | Pre-registered, 138 tasks: a strong agent's failure was rated 7 points more likely to pass than a weak agent's on the same task (p<0.001). | L-D8-1 | May be nearer misses; not re-implemented. |
| 5 | The reviewer was fooled by 40% of strong agents' failures vs 29% (exact p=0.008). | L-D8-2 | Not significant without the reviewer's own family. |
| 6 | At least 5.5% of assured production PRs drew feedback directly contradicting the claim. | L-E1-9 | SINGLE-RUN, n=221; 66 of 150 defects are CI failures in review. |
| 7 | "Tests pass" claims came with 1.8 points more human-reported failures (base 10.3%). | L-E1-1, L-E1-3 | Observational; +0.2 to +0.5 on third-party reports. |
| 8 | 1,222 of 18,371 PRs failed after every AI reviewer raised nothing (6.65% vs 7.90% overall). This is the public candidate pool. | L-E9-2 | Mostly after humans engaged; silence is not approval; review comments, not post-merge escapes. |
| 9 | Where an AI reviewed first, its silence was worth half a point (6.89% to 6.40%), less than picking the smallest PRs. | L-E9-3, L-E9-4 | Predates late-2026 approval features. |
| 10 | Public data cannot show vendors' reviewers go easier on their own agents. | L-E9-7 | Blind to gaps under about 10 points. Not a selling point. |
| 11 | A product's record elsewhere predicted a repository's failures at chance (0.50); about a third of variance sits with the repository. | L-E2-2, L-E4-1 | Failures encode local norms; data travels poorly. |
| 12 | Outcome labels added +1.4pp [−2.5, +4.9] over free cross-system agreement (AUC 0.61). | `AUDIT_DIGEST.md` F8; L-D-9 | Audit-computed, benchmark. Labels are not the product. |

Claims 1–6 support demand for fresh failures that fool reviewers. Claims 8–12 say public supply is modest and labels
carry less than the pitch needs.

## 6. The frontier asset

1. **The selection rule.** Each item failed *and* passed an approver. Trace refiners select "sessions worth learning
   from" (SF Data) or failure families (AuraOne); they do not condition on fooling a reviewer.
2. **A denominator.** Supplied from random holdouts of approved work, each failure comes with the approver's escape
   rate. In replay, random lane PRs failed at 0.98 times the reviewed rate (L-E10-5). No trace seller publishes one.
3. **A capability-scaling protocol.** D8's same-task, capability-tiered design with hidden-test truth. Note 17 found
   no study with that design (an absence claim).

**Copyability: high.** Items 1 and 3 are a filter and a protocol. AuraOne already "turns an authorized failed patch
and the fix that followed into a reproducible task" (fetched 2026-12-10). Martian already scores reviewers against
developers' later fixes. Only item 2 is hard: it needs live random holdouts, which only an auditor (T2) or an
approver vendor runs.

## 7. Competitive map (checked 2026-12-09/10)

| Company | What it does | What T3 adds | Copy speed |
|---|---|---|---|
| SF Data | Production traces to RL environments, coding first; "$100M+" run-rate (self-reported) | Approver-conditioned selection; scores with a denominator | Weeks |
| AuraOne | Licenses failure traces; failed patch plus fix becomes a task; "premature completion" family | Same, plus capability-tiered reviewer scores | Weeks; closest match |
| Surge | >$1B revenue (2024); buys defunct companies' archives for RL gyms | Failures from agents it does not own | One quarter |
| Mercor | ~$2B run-rate (self-reported); bought Deeptune | Same | One quarter |
| Scale | Environments from anonymized company histories; private SWE-Bench Pro subset | Fresh monthly coding-review sets | One quarter |
| Turing, micro1 | Buy codebases and trajectories ("$1–2M annually", micro1) | Reviewer-pass conditioning | One quarter |
| Real-SWE | Private evals from licensed codebases | Reviewer false-pass rate, not solve rate | Weeks |
| Martian Code Review Bench | Open reviewer benchmark on public PRs | Sealed, fresh, capability-tiered | Weeks |
| Labs in-house | Cursor real-time RL; GitHub trains on Copilot data; OpenAI evaluates on Codex logs | Rivals' failures, for evals only | Already doing the on-policy part |

**Note 16 is right on the core.** The auditor processes customer data and does not own it ("No: the platform
processes the data for its customers", Origin). Provider terms restrict training on rivals' outputs. Buyers screen
out LLM-written code (Turing) and sets built for sale (Patronus). If anything note 16 is generous: its $0.28M assumes
1,500 audits per customer; `ECONOMICS.md` §7 recomputes $0.08–0.19M.

## 8. What the VCs' portfolios are not doing

From notes 06 and 12: Lightspeed (Judgment Labs, Raindrop, Arena, Patronus, Goodfire); a16z (Arena, Braintrust,
Preference Model, Deeptune→Mercor); Felicis (Arena, Mercor); Khosla (Arena; SF Data unverified); Kleiner (Arena,
Applied Compute, Handshake, Labelbox); General Catalyst (Mercor, Proximal); Sequoia (Trajectory, LangChain, Applied
Compute); Radical and Founders Fund (Prime Intellect); Accel, Thrive, Spark (Scale); Oak HC/FT (Halluminate); YC
(HUD, AfterQuery, Datacurve).

**The gap.** They make agents more capable (Mercor, Scale, SF Data, Applied Compute, Prime Intellect), harden rewards
against gaming (Preference Model, Proximal) or judge traces for the deployer (Judgment, Raindrop, Braintrust). Note 12
counts zero commercial honesty or calibration environments. None sells a fresh, sealed measure of how often a
*reviewer* passes real failures, or how that rate moves with agent strength.

**Limit.** The gap is a column, not a market. AuraOne and Martian sit next to it, and any portfolio company holding
traces can add the filter.

## 9. Moat and network effects, honestly

- **Do-it-yourself is stronger here than in T1 or T2.** E10 shows a large organisation can certify its own random
  lane (L-E10-4). The data parallel: labs and review vendors already mine their own on-policy failures (note 16 §4).
- **What a network adds.** Failures of agents a buyer does not own, passing reviewers it does not own, on the same
  sealed tasks. That helps evaluation. It barely helps training: provider terms block rivals' outputs, and labels
  travel poorly (L-E2-2, L-E4-1).
- **No demand-side network effect.** More buyers do not improve the set. More suppliers do, but consent runs against
  HackerOne, Bugcrowd and AICPA norms (note 16 §6).
- **Independence.** Riding on T2's audits and selling failures to the vendors T2 grades makes T2 their supplier.
  Scores-only limits this; training sales do not.

## 10. Business model and numbers

- **Pricing (Assumption).** Scores-only eval at $20K a quarter (`lab_data__seed.md`), so $80K ACV. Tasks at $1,000
  central ($200–2,000, Epoch). Our role-played lab buyer offered $150–250 a task, first order at most $25K (note 16).
- **Volume a buyer needs.** 150+ fresh tasks a quarter; 50 hide shifts under about 16 points (`lab_data__buyer.md`).
  A false-pass rate to ±5 points needs about 350 failures per stratum (note 17).
- **Audit supply is far too small.** At §7 central rates (5% of audits find a failure, 25% consent, 50% usable), 350
  tasks need about 56,000 deep audits. The 2029 central T2 case runs 20,000 a year.
- **Public supply is plausible, unproven.** 1,222 candidates (L-E9-2) on a label about 67% genuine (L-E1-11). The
  reproducible share is unmeasured.
- **Ceiling (Assumption).** About 45 buyers (10 labs, 15 review or approver vendors, 20 agent companies). At 30%
  conversion and $80K: about $1.1M ARR. Task sales add $0.08–0.28M. Eval contracts of $251K–3.05M exist (2 data
  points).
- **Reading.** $1–2M a year at best, below one micro1 trajectory licence. A side line inside T2, not a venture company.

## 11. Top 5 risks, each with a kill criterion

| Risk | Kill criterion |
|---|---|
| No one pays | No cash order of $20K+ for scores-only evaluation, and no task priced at $1,000+, by day 90 |
| No edge over free data | Fails to separate two reviewers by 3+ points more than an equal-size SWE-rebench-derived set (CI above 0, pre-registered) |
| Thin or invalid supply | Under 150 valid tasks a quarter, or over 20% unknowable on double annotation |
| No consent for private supply | Under 2 of the first 10 data partners sign an addendum without a price concession (note 16 §9) |
| Copied first | AuraOne, SF Data or Martian ships approver-conditioned sets or private reviewer runs before our first paid order |

## 12. 90-day plan ($0)

| Weeks | Work | Conversations | What changes the plan |
|---|---|---|---|
| 1–3 | Mine fresh public PRs; pre-register the edge test | 10 eval leads at review and approver vendors | Under 300 candidates: drop public supply |
| 4–6 | Build fail-to-pass tests on CPU; double-annotate; D8 split on donated endpoints | 5 lab eval or post-training leads; ask for an order, not a pilot | Over 20% unknowable: kill |
| 7–9 | First scores-only reports to 2–3 vendors | 10 agent or approver vendors asked to sign a data addendum | Under 2 sign: drop the private line |
| 10–13 | Run the edge test; publish method and aggregates, not tasks | Close one $20K order | No order: fold into T2 as a side line |

## 13. Needs proof

| Claim | Experiment |
|---|---|
| Approver-passed failures become valid tasks at a usable rate | Build tests for 300 public candidates; target 50%+ reproducible and knowable |
| D8 holds on production failures | Re-run D8's design on the mined set with three reviewer families |
| Fresh sealed sets rank reviewers differently from stale ones | Score 3+ reviewers on both; test for rank changes |
| Training on these failures cuts false "done" more than free tasks | Equal-compute fine-tune of an open coder, 300 escape-set vs 300 SWE-rebench V2 tasks (donated compute) |
| The failures are post-merge escapes, not review comments | Join merged public agent PRs to reverts and fix-forwards within 30 days (R3) |
| Buyers pay more for a random-holdout denominator | Price the same set with and without escape rates in 10 buyer calls |

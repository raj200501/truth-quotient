# Mainprise

*Mainprise tells teams that let AI approve code how many failures get through, measured from a verifiable
random holdout. Claim Check, below, is the free wedge. Research prototype: in two pilots on 60 real agent pull
requests each it reached a verdict on 19 and then 20, too few by its own plan to publish a rate, and blind review
confirmed 3 of the second pilot's 15 top-grade counterexamples; no customers.*

**AI coding agents label their pull requests "refactor" and write "no behavior change". Claim Check runs the old and
the new version of each changed Python function it can call side by side, in a sandbox, and, when it finds a difference, hands the reviewer an
input on which that claim is false, with a one-file script that reproduces it.**

One agent-style pull request from the [demo](docs/claim_check/demo.py), "refactor: modernize helpers (no behavior
change)", which we wrote for the demo, rewrites six helpers with common modernizations. This is the comment Claim Check posts on it
([as text](docs/claim_check/output/comment.md)):

![Claim Check's pull-request comment: the claim is contradicted for 4 of 6 changed functions, each with the call, the old result and the new result](docs/claim_check/comment.png)

It finds a difference in five of the six rewrites, four outright and one only on an edge-case input:

| The rewrite | Input | Old version | New version |
|---|---|---|---|
| `datetime.utcfromtimestamp` → `fromtimestamp` | `to_utc_iso(1.5)` (smallest: `to_utc_iso(0.0)`) | `'1970-01-01T00:00:01.500000'` | `'1969-12-31T20:30:01.500000'` (local time, not UTC) |
| list slicing → `itertools.batched` | `chunk([1], 1)` (smallest: `chunk([-1], 1)`) | `[[1]]` | `[(1,)]` |
| `@functools.lru_cache` added | call `default_headers()`, change the dict it returned, call again | a fresh dict | the dict with the first caller's change |
| `re.sub(r"[^a-z0-9]+", ...)` → `re.split(r"\W+", ...)` | `slugify('ß')` | `''` | `'ß'` |
| `sum(xs) / len(xs)` → `statistics.fmean` | `mean([inf, -inf])` | `nan` | raises `ValueError` (tier B: edge-case input) |

The sixth, a loop turned into `sum()`, is reported as no difference on 400 inputs, with the changed lines those inputs
ran. "No difference" is evidence, not a proof; anything the checker cannot run is listed as not checked, with the
reason. Every row comes with a one-file script that shows it. A script runs the pull request's code with no
sandbox, as whoever runs it, so run one from an untrusted pull request only in a throwaway container or VM. Run
this one yourself (Python 3.10+ on Linux or macOS, standard library only; it exits 1 because the versions
differ):

```sh
python3 docs/claim_check/output/repro/shop_timeutil__to_utc_iso.py
```

**How far to trust it** (the first three on trusted code only: all three re-run at engine commit `901d8c8`, the first again at `7c64735` with the same verdicts, the first two again under the present tier-A rule on 29 Dec 2026, at `2f5df1a` and `f58be1f`, and the first once more on the second pilot's engine, `b8a6252`, with the same verdict on every case; the fourth on real agent pull requests; [details](docs/CLAIM_CHECK.md#validation)):
- **Planted changes in 73 of 80 standard-library functions** (drawn at random, then screened to functions it can run; the other 7 offered no place for one): it caught 242 of 318 (76.1%), 48 of them at tier A (the grade that fails the check by default; it now also needs an input the old version accepted, or rejected by a check of the changed function's own, and every argument of a kind the code declares; 178 were tier A before), and 86.1% of those whose changed line ran in an input it compared. **No false positive** on 289 behavior-preserving rewrites (8 it could not check) or on 160 functions compared with themselves (33 it could not check).
- **340 old/new pairs written to fool it** (11 labels corrected after reading the code: 9 pairs written as behavior-preserving do differ, and 2 written as different do not; earlier misses on them became fixes to the engine, so this is not a held-out test): it found 162 of 164 real differences, 132 of them at tier A (140 before the present tier-A rule). It gave **no tier-A counterexample** on any of the 176 behavior-preserving rewrites; 56 of those got a tier-B flag with its caveat, which the comment folds away.
- **A pre-registered trial with agents' own refactors** ([trial](research/studies/claim_check/refactor_trial/README.md)): one current frontier model refactored 60 standard-library functions 120 times, told to keep behavior and able to run its code. Of the 108 refactors that claimed unchanged behavior, Claim Check contradicted **1** (0.9%; 95% CI 0.2–5.1%), on an input outside what the docstring documents (an object built from how the code uses its parameter, which the present rule grades tier B), and found no difference in the other 107 (in 2 of them only once a checker defect the trial exposed was fixed). Three reading-only AI reviewers of the same model, between them, approved all 108, that one included; their one request for changes, on a refactor that disclosed its change, found a difference Claim Check missed. On careful refactors of small functions, Claim Check almost always found no difference: evidence that the claims held, not proof.
- **On real agent pull requests its reach is low, and its top grade is not yet precise.** Two pilots of 60, the second
  a fresh draw after the engine changed: 19 and then 20 (33.3%) reached a verdict. The plan, written in advance, needed
  24, so no rate of false claims is published. In the second, blind automated review confirmed 3 of its 15 tier-A
  counterexamples (95% CI 4–48%); the others were real differences, but changes the pull request states or inputs that
  do not fit the function's purpose ([result](research/studies/claim_check/README.md#second-pilot)).

```sh
pip install "truth-quotient[claimcheck] @ git+https://github.com/raj200501/truth-quotient"   # Claim Check needs Python 3.12+
python -m tq claim-check --base main --head HEAD --claim "refactor: no behavior change"
```

In CI it is one step, `uses: raj200501/truth-quotient@main`, after a checkout with `fetch-depth: 0` and
`persist-credentials: false` ([workflow](docs/claim_check/claim-check.yml)). On every pull request whose title or description claims unchanged
behavior, it installs the dependencies the base branch declares (and, from wheels and for the sandbox only, widely used
packages the changed code imports without declaring them), keeps one comment up to date, uploads the repro
scripts and fails the check on a tier-A counterexample. The code under test runs in the sandbox with those packages and
never shares a step with the token. The action is tested on simulated pull-request events,
not yet on GitHub's own runners. How it works, its sandbox and its limits: [`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md). Others run checks of this kind on pull
requests (Graphify's hosted check, doppeldiff for JavaScript, RealDiff on existing tests); what Claim Check adds and
lacks is in [the guide](docs/CLAIM_CHECK.md#prior-art-and-similar-tools).

**Why it leads to Mainprise.** The check alone is not a moat. What it opens is a record, kept per pull request, of
whether agents' own claims hold. Teams that let agents merge with no human review would then, we expect (demand is untested),
need the number Mainprise sells: escaped failures per 1,000 AI-approved pull requests, from a verifiable random holdout. Claim Check catches many
of the changes it can exercise, not all (86.1% of the planted standard-library changes whose changed line ran in an
input it compared). What it misses or cannot check (no difference found, not checked) is where the lane's risk lives, and that is what the holdout
measures. Each contradicted claim is also a task with a mechanical check (two versions, an input, a script
that exits 1). We think that could become training and evaluation data for coding agents. That is a hypothesis, and
nothing is built.

**At a glance.**
- **Wedge:** Claim Check, free in CI (no open-source license chosen yet). Built and validated on trusted code; no customer has run it.
- **Latest evidence:** a second 60-PR pilot on real agent pull requests, a fresh draw after the engine changed, failed
  the same reach criterion, written in advance: 20 reached a verdict (the first pilot: 19) and 24 were needed. Blind
  review confirmed 3 of its 15 tier-A counterexamples. Next is precision (inputs that fit the code, changes the pull
  request states), then reach ([result](research/studies/claim_check/README.md#second-pilot)).
- **Distributed code (research):** [`tq converge`](docs/DEBT.md#distributed-code-do-all-replicas-end-up-the-same) checks with TLA+ and Rattle whether copies of data on several machines end up the same.
- **Old code (research):** [`tq debt`](docs/DEBT.md) cleans up old Python functions and writes only the changes that are proved: TLA+
  looks for a difference, then Rattle proves there is none. On 23 published packages it tidied 1,689 functions, and in the 21
  whose tests we could run, no test changed its outcome. On larger code it did the same: 806 functions of Python 3.13's
  standard library (42,206 tests), 969 of SQLAlchemy 2.0 (21,923 tests) and 505 of Django 4.2 (16,338 tests), each
  change proved and every test outcome as before ([the numbers](docs/debt/real.md)). Those are small changes of control flow. It can also rewrite loops and flags, but few real functions fit that.
- **Proof lane (research):** for changes in a proved class, a Lean-checked proof instead of a test. Measured reach is
  small: about 9.5% of the loops agents added in a 49,708-PR sample of AIDev match a proved shape (parse only, under stated assumptions; [below](#b-lean-checked-verification-of-narrow-code-changes-a-separate-research-track)).
- **Checked against itself:** each tool's guarantees were attacked in rounds by separate AI agents in this program;
  the failures they found became refusals or fixes, each with a test that fails without it, or are listed as
  assumed, and CI re-runs the Lean proof tests on each push. Claim Check also examines its own source on each push, with
  plain Python as the judge and sabotaged copies that must fail ([what that shows](docs/CLAIM_CHECK.md#checking-itself)) ([how](research/thesis/PITCH_MEMO.md#what-changed-by-22-dec-2026-and-how-we-pitch-it)).
- **Buyer:** engineering leaders who run an AI approver on 5,000+ agent PRs a quarter.
- **Proposed price:** a paid 60-day shadow pilot at $10–15k, then $25k a year up to 10,000 agent PRs a quarter; the
  buyer's engineers also spend about $5–42k a quarter on the audits (assumptions;
  [pitch memo](research/thesis/PITCH_MEMO.md)).
- **Status:** research prototype on public data. No customer pilots and no revenue.
- **Ask:** introductions to such teams and to SOC 2 audit firms; three paid shadow pilots (fewer than three signed by
  23 Feb 2027 fires kill criterion K1); a seed conversation after our 8 Mar 2027 decision memo, only if no kill
  criterion now open has fired by then ([FINAL_THESIS](research/thesis/FINAL_THESIS.md) §9).
- **Kill criteria already fired** (tests set in advance that stop or change the plan): K9, because none of 32 public organisations could show, with a holdout of 10%
  or less, that a 20% stand-in approver lane stays under 5 escapes per 1,000 agent PRs in label units (so we sell
  estimates, not certificates); and K8's network test (E12), because pooling organisations gave no earlier drift
  warning (so we make no network claims).
- **Team:** two technical founders, GitHub raj200501 and anirudhs1010; backgrounds on request.
- **Name:** the repository keeps the project's first working name, Truth Quotient (`truth-quotient`, package `tq`).

## Mainprise: what an AI-approval lane lets through

Companies now let AI approve agent-written pull requests (PRs) with no human review: at least six have published
shares of 19% to over 60% of their PRs or merges (one post now offline). At the typical company the lane is still
tiny: at the median Jellyfish customer, AI was the only reviewer on 0.9% of merged PRs (12.8% at its "leading" ones;
data through November 2026; [ECONOMICS](research/thesis/ECONOMICS.md) §1). Mainprise measures how many AI-approved
changes turn out to fail. It picks a random share of them, by a draw anyone with the PR list can re-check once the
seed is revealed, has the buyer's own engineers audit them, and reports escaped failures per 1,000 AI-approved PRs
with an interval. It sells no approver or agent and never says a lane meets a budget (a ceiling on escaped failures
per 1,000 PRs, as an SRE team budgets errors). In searches of 9–10 Dec 2026 we found no approver vendor that
publishes such a rate for its own approvals (some lane owners publish revert rates) and no product that runs such a
holdout independently of the lane owner (landscape [note 15][n15] §1, §4, §5; searches cannot prove absence). A
second product, outcome-graded trials of agent products for whoever owns agent spend, would reuse the randomizer; it
is unsized and has not run at any buyer, and by our own arithmetic $100M of annual revenue needs it
([pitch memo](research/thesis/PITCH_MEMO.md)).

## What we found

Numbers come from [`research/RESULTS.md`](research/RESULTS.md), which wins wherever documents differ. The program ran
on 9–10 Dec 2026 (UTC), with AI coding agents doing most of the analysis and writing; each "independent check" is a
re-implementation or audit by a separate AI agent in this program, not an outside party
([Status and limits](#status-and-limits)). Study D is one public benchmark, SWE-rebench (52 coding-agent
configurations, 221 fresh 2026 tasks with hidden tests); Study E is 361k public agent PRs (AIDev), where a "failure" is
one a human reported in a review comment (escapes counted this way are in "label units"). Lane results count escapes per 1,000 of an organisation's agent PRs; Mainprise reports
per 1,000 lane PRs, a larger number for the same lane (for a 20% lane, 5 per 1,000 agent PRs in label units is about
25–28 per 1,000 lane PRs). *Computed once*: not re-checked. *Pre-registered, exploratory*: registered before analysis, on data already
used. *Receipts* (Studies D and E): the agent's own test runs. *Deployment*: one agent product in one repository.

- **A coding agent's "done" carried no signal on benchmark tasks.** A confident "done" predicted hidden tests at chance
  (within-task AUC 0.50 across 52 systems), and runs that said done, claimed tests pass and had green tests still failed
  the hidden tests 44.6% of the time (n = 7,809 runs), or 28.5% where the task spelled out the interface; hidden tests
  can encode intent a task does not state ([D1][d1]; computed once).
- **Agents' own receipts and claims mis-rank agents** (pre-registered, exploratory): in bake-offs of 25–100 tasks,
  picking the better of two systems by their own test receipts was wrong about half the time (hidden tests: 15–19%),
  and by completion claims about 4 times in 10 (hidden tests on the same pairs: 2–3 in 10) ([E13][e13]).
- **An AI judge was not shown to rank agents worse than hidden tests** (pre-registered; [D9][d9]): at 50 tasks a
  frontier AI judge, comparing 14 systems in pairs, picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on
  the same runs. The test could not tell whether that 10.1-point gap is real (95% CI −3.0 to +21.1 points). The judge
  was blind to system, model and outcome, not to harness class.
- **An AI reviewer passed about 3 in 10 failed completions, and stronger agents' failures looked likelier to pass**
  (benchmark tasks; one reviewer model family and prompt; [D5][d5]). Pre-registered: on the same task, the reviewer,
  blind to system, model and outcome, rated a strong agent's failed PR 7 points more likely to pass than a weak agent's
  (0.41 vs 0.34; 95% CI 4.1 to 9.7 points; p < 0.001); stronger agents' failures may be nearer misses. It could see
  harness text, which a post hoc, exploratory check found does not explain the 7 points ([D8][d8]).
- **Outcome records route review mostly by choosing where to look** (pre-registered): the riskiest 20% of agent PRs by
  deployment record hold 2.11x [1.88, 2.34] the human-reported failures of a random 20% across organisations, 1.33x
  inside one organisation [1.21, 1.42] and 1.10x inside one repository [1.01, 1.19] ([E7b][e7b]).
- **A randomized lane can be measured from its control group** (exploratory replay of one public quarter): a random
  fast lane, sized by each organisation's still-reviewed PRs, opened (admitted PRs) in all 32 organisations with 500+
  agent PRs in the quarter, at 1.70 escapes per 1,000 agent PRs in label units (5–95% over draws 1.41–2.04). If the
  label's annotated precision and recall apply, that is about 2.3 per 1,000 agent PRs in defect units counting bugs
  and failing tests, or 3.3 counting any reported defect, respectively under and over a budget of 2.5 set in those units
  ([E14][e14] X2). Against a budget of 2.5 escapes per 1,000 agent PRs in label units, expected escapes stayed under it in 30 of 32; in
  realized escapes, 6 of 32 went over in the median draw (11 on seed 1), about what Poisson noise predicts
  ([E10][e10]). In a live-accounting version of the lane, escapes estimated from the reviewed PRs matched realized
  escapes pooled over 32 organisations (49.3 vs 49.7, label units; [E14 part B][e14b]). Randomization makes that
  estimate unbiased by design, so the match checks the implementation; per organisation, realized escapes exceeded the
  controller's own end-of-period bound in about 11% of organisation-draws, so realized escapes cannot be promised for
  any one organisation.
- **What did not work** (exploratory unless marked): no organisation could show, with a holdout of 10% or less, that a
  stand-in approver lane of 20% of its PRs stays under 5 escapes per 1,000 of its agent PRs in label units (0 of 32;
  [E14][e14]); pooling other organisations' data gave no earlier drift warning (pre-registered, exploratory;
  [E12][e12]); and a strict lane breaks even only if an escape costs under about $500–1,000, a coin flip, not a margin
  ([E14][e14] X6).

## The product

The [`mainprise/`](mainprise/) prototype implements the measurement layer:
- **Verifiable random holdout.** Lane PRs are designated for human audit by commit-reveal HMAC-SHA256 under a published
  configuration hash. The hash covers the period's dates, share, cap, seed commitment, optional public beacon round,
  probation rule and lane definition. After the period, anyone with the lane PR list and the revealed seeds can
  re-derive every designation and diff it.
- **Outcome label** from PR metadata only: a 30-day revert, a fix-forward, or main going red on the merge commit.
- **Running Fix**, the recurring report: escapes per 1,000 lane PRs with exact intervals and an anytime-valid bound,
  always in stated units. Defect units only on request, with the buyer's own validation of the label.
- **Approval ledger**: approvals and sole-approver merges per account, with AI reviewer accounts marked.

What it never does: cast an approval, block a PR, or gate or perform a merge; keep code or comment bodies; say a lane
meets a budget. A vocabulary guard refuses any word starting "certif" and redacts guarantee, safety and "within budget"
wording in user-supplied text. Reports and default ledger exports pool human approvers. Individual ledger or per-PR account exports require
`--include-human-accounts`. Raw input metadata still contains identities; see the [pilot security notes](docs/PILOT_SECURITY.md).

The example report is a replay on public data (unlike `mainprise demo`, which is synthetic): the merged agent PRs of the microsoft organisation in AIDev, Oct–Dec 2025,
treated as if an AI-approval lane had admitted them, with a 10% simulated holdout and fixed public demo seeds. Of 1,368
lane PRs, 131 were designated; a stand-in audit label found 9 escapes, 68.7 per 1,000 lane PRs in audit units (95%
interval 31.9 to 126.4). 85.7% of those 1,368 PRs had a human approval, and Copilot's reviewer approved none of the
679 it reviewed, so this is not an approver's escape rate. No organisation has run Mainprise.

**Try it offline.** `python -m pip install -e ".[mainprise]"`, then `mainprise demo` writes a folder with a Running Fix
report, the selection files and an `index.html`, built by the real holdout, estimator, ledger and report code without
GitHub credentials, downloads or Lean. Its integrity checks reject a flipped designation or a missing lane PR. Every PR,
approval and verdict in it is synthetic. For a prospective customer: the [pilot brief](docs/PILOT_START.md) and the
[pilot security notes](docs/PILOT_SECURITY.md).

Read [`mainprise/README.md`](mainprise/README.md) and the example report,
[`mainprise/examples/running_fix_example.md`](mainprise/examples/running_fix_example.md).

## Read next

- [`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md): Claim Check, how it works, its validation and its limits.
- [`research/thesis/PITCH_MEMO.md`](research/thesis/PITCH_MEMO.md): the short version.
- [`research/thesis/FINAL_THESIS.md`](research/thesis/FINAL_THESIS.md): the thesis, with every source, limit, risk and
  kill criterion.
- [`research/thesis/NEXT_EXPERIMENTS.md`](research/thesis/NEXT_EXPERIMENTS.md): what we test next and what each answer
  changes.
- [`research/RESULTS.md`](research/RESULTS.md): every result, with intervals and limits.

## The evidence ladder

| Evidence about an agent's work | What it is worth (Study D: fresh 2026 benchmark tasks with hidden tests; Study E: public production PRs) | Source |
|---|---|---|
| The agent's own "done" | Within-task AUC 0.50 across 52 coding-agent configurations, i.e. chance. In 145k production PRs that drew human feedback, "tests pass" claims came with 1.8 points more human-reported failures (95% CI +1.3 to +2.3; base 10.3%), not fewer; on third-party reports alone, +0.2 to +0.5 points (base 5.3%), depending on controls. | [D1][d1], [Study E][se] |
| The agent's own green tests and receipts | Runs that said done, claimed tests pass and had green tests still failed the hidden tests 44.6% of the time (n = 7,809; 28.5% where the task spelled out the interface). Picking the better of two systems by their own test receipts was wrong about half the time, against 15–19% for hidden tests (pre-registered, exploratory). | [D1][d1], [E13][e13] |
| A frontier AI reviewer reading the work (blind to outcome, not to harness) | AUC 0.71 (PR view; 0.65 within one harness-text status, 0.52 to 0.77) to 0.74 (with the trace); it passes about 3 in 10 failed completions. Pre-registered: it rates a stronger agent's failure 7 points more likely to pass (p < 0.001); a post hoc, exploratory check found visible harness text does not explain this, but the fooled-rate result (40% vs 29%) is fragile to it. | [D5][d5], [D8][d8] |
| A frontier AI judge ranking whole systems (blind to system, model and outcome, not to harness class) | Pre-registered H1 failed: at 50 tasks it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests, and the test could not separate the two (10.1-point excess, 95% CI −3.0 to +21.1 points); it did not show them equal. It beat the agents' receipts (48.9% vs 23.5% wrong; +25.4 points, 95% CI +4.0 to +40.9), but resampling systems gives −4.2 to +46.2 points, so that depends on the 14 systems. | [D9][d9] |
| An AI reviewer's silence in production | Among PRs an AI reviewed before any human spoke, those it was silent on drew failure reports at 6.40% vs 6.89% (−0.49 points [−0.84, −0.12]), a smaller gain than picking the smallest PRs (observational). The data predate the approval features shipped in late 2026; silence is not an approval. | [E9][e9] |
| Hash-bound (unsigned) receipts binding approved checks to the artifact | Prototype on 16 authored fixtures: receipts approved none of the 8 failing artifacts that naive exit-code acceptance approved, and left 2 unknown. Not measured on agent work and not in RESULTS.md. | [`rare_event_assurance`](research/studies/rare_event_assurance/README.md) (co-founder's note, under the old working name) |
| The deployment's own outcome record | It predicted human-reported failures at AUC 0.72 (0.77 for merge), against 0.50–0.54 for the agent product's record elsewhere. Routing review by it finds 2.11x [1.88, 2.34] random across organisations, 1.33x [1.21, 1.42] inside one and 1.10x [1.01, 1.19] inside one repository (pre-registered): mostly it picks where to look. | [E2][e2], [E7b][e7b] |
| A fast lane set by that record | Offline, the best-recorded 20% of PRs failed 4.2% vs 9.9%, mostly by picking low-failure repositories. Replayed as if live, a lane left alone drifted past its target (3.4% vs 2.5%), a controller re-checking the lane's failure rate against 10% random audits every two weeks locked itself out, and an error budget with probation held 1.65 escapes per 1,000 PRs in label units against 2.5 in one replayed quarter (exploratory). | [E5][e5], [E6][e6], [E6b][e6b] |
| That lane inside one organisation, the buyer's unit | Run on one organisation's PRs, E6b's controller almost never opened; run on the network it broke the budget in most organisations where it took 5% or more of PRs. A random lane, sized by the organisation's still-reviewed PRs, opened in all 32 organisations with 500+ agent PRs in the quarter (6.35% of PRs pooled, 3.5% at the median) at 1.70 escapes per 1,000 PRs in label units; expected escapes stayed under the budget of 2.5 per 1,000 PRs, in label units, in 30 of 32 (exploratory). | [E8][e8], [E10][e10] |
| Signals, networks and live bounds on that lane | Steering the lane with signals known before review lowered coverage in every case (exploratory), and a network of organisations did not see drift first (pre-registered, exploratory). A live always-valid bound bought no coverage beyond a smaller lane, and realized escapes cannot be promised for any one organisation (exploratory). | [E11][e11], [E12][e12], [E14 part B][e14b] |
| Stand-ins for the approval lanes buyers run | No organisation could show, with a holdout of 10% or less, that a 20% stand-in approver lane stays under 5 escapes per 1,000 of its agent PRs in label units (0 of 32; exploratory). The stand-ins rank PRs by signals known before review; they are not real approvers. | [E14][e14] |
| A machine-checked proof (narrow transformations) | Not measured on agent work. Lean checks conditional equivalence and an operation-count minimum for a restricted Python sort/take subset, on hand-written models and an owned Git fixture. | [Lean guide](docs/LEAN_VERIFICATION.md) |

## Tracks in this repository

### Claim Check: mechanical checks of agents' "no behavior change" claims

| What | Where |
|---|---|
| The checker: change detection, slicing, input inference, sandboxed side-by-side runs, repro scripts, CLI | [`tq/claimcheck/`](tq/claimcheck/) |
| Guide, demo, GitHub Actions workflow | [`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md), [`docs/claim_check/`](docs/claim_check/) |
| Validation (standard library, adversarial hunt), the refactor trial, and the two pilots on AIDev agent PRs | [`research/studies/claim_check/`](research/studies/claim_check/README.md) |

### (a) Evidence about agent work: the measurement product

| Study | Data | Code and results |
|---|---|---|
| A. Report fidelity, 2024-era agents (historical) | 51k SWE-agent reports with resolution labels | [`research/studies/A_report_fidelity/`](research/studies/A_report_fidelity/) |
| D. Deployed frontier systems | 27,348 runs of 52 systems on 221 fresh 2026 tasks with hidden tests; outcome-blind AI-reviewer and AI-judge experiments (D5, D8, D9) | [`research/studies/D_deployed_agents/`](research/studies/D_deployed_agents/) |
| E. Agent PRs in production | 361k agent-authored GitHub PRs (AIDev, Dec 2024 to Mar 2026); lane replays E5–E14 | [`research/studies/E_agent_prs_in_the_wild/`](research/studies/E_agent_prs_in_the_wild/) |
| F. Customer-service agents | 18.7k τ²-bench leaderboard conversations, 27 systems | [`research/studies/F_customer_service/`](research/studies/F_customer_service/README.md) |

The [`mainprise/`](mainprise/) prototype is this track's product. Historical market and competitor research is in
[`research/landscape/`](research/landscape/); the thesis cites it where still used.

### (b) Lean-checked verification of narrow code changes (a separate research track)

*Find a checkable condition under which Python operations are correct and provably minimal in an explicit cost model.*
- **What it proves.** For a restricted Python sort/take subset, the pipeline reads real baseline and worktree source,
  generates Lean obligations, and checks two things: that a shortcut (for example `posts[:k]` for
  `sorted(posts, key=rank_key)[:k]`) is equivalent under a stated condition, and that every equivalent expression in a
  small sort/take grammar that returns a fresh list costs at least as much in an explicit unit-cost model (operation
  minimality). Correctness, optimality, workload coverage, measured runtime and unknowns are separate results.
- **Trusted boundary.** In the guide's words: "Lean proves the theorem about the source-derived IR. The AST
  translator and its correspondence with Python's builtin sorting/slicing and abstract costs remain trusted;
  differential execution does not replace a formal Python-semantics proof." The cost model is "a trusted abstract
  interpretation of Python builtins, not a proved CPython cost semantics", and "A conditional certificate does not
  approve the unguarded patch."
- **Demo commands** (Python 3.11+ and Lean 4.19.0, pinned in `lean-toolchain`; a "certificate" here is a Lean-checked
  proof about a code transformation, not a statement about an approval lane):
  ```sh
  tq certify top-k
  tq certify sort-prefix
  tq verify-change --base HEAD --worktree /path/to/checkout --file feed/posts.py --function top_posts --require-optimality
  tq optimize --worktree /path/to/checkout --file feed/posts.py --function top_posts --sliced --apply
  tq scope --worktree /path/to/checkout --upstream origin/main   # local and global scope of each change
  python research/studies/change_verification/run_demo.py --lean "$(command -v lean)"
  python research/studies/operation_optimality/run_demo.py --lean "$(command -v lean)"
  ```
- **Status and measured reach.** Research prototype, built by co-founder anirudhs1010. It has produced no
  proof about a real agent pull request, it is not summarised in RESULTS.md, and the pitch does not lead with it. Measured on real code, it
  reaches little so far:
  - **`tq optimize`** applies a rewrite into a git worktree: a Lean-proved prefix rule, and a heap rule that rests on
    `heapq`'s documented contract and differential tests, not on a proof. Across 22 public repositories, the strict-mode extractor accepted 0 of 191,468 unmodified top-level functions (no sliced-mode scan); hand-adapted copies of real code passed end to end, and the two Lean-proved
    rewrites were slower than the code they replaced ([study](research/studies/optimize_in_the_wild/README.md)).
  - **Loop shapes** (`tq/loop_shapes.py`): generic loop shapes (map, filter, search, fold, dict/set/group builds,
    dedup and others) proved in Lean, plus contracts for common library calls, which are documented behaviour taken as
    assumptions, not proofs. Every match passes one soundness gate (no state carried between items, no read of loop
    state after the loop, no visible aliasing or rebinding), and three reviews by separate agents, with a seeded
    differential test that runs every match against its claim, closed the holes they found. They match 3,963 of the
    41,889 loops agents added in a 49,708-PR sample of AIDev (9.5%; parse only; 5,053 before the gate). Most of the gain over earlier shapes
    comes from accumulators that already hold a value, which are assumed to be built-in containers unless their
    binding is in view. The track is paused ([study](research/studies/loop_shapes/README.md)).
  - **`tq scope`**: for each changed function, what else reads it, which other worktrees of the same clone and one
    upstream ref change it too, and whether the record `tq optimize` wrote for it (`certificate.json` for the prefix rule,
    `check-record.json` for the heap rule) is still current ([guide](docs/SCOPE.md)).
  - An exploratory proof of the top-k boundary in AnTT, and of a small crate for it in Anthropic's research-preview language
    Rattle ([study](research/studies/rattle_port/README.md)).

  The full guide, with the grammar, cost model, artifacts and exit codes, is [`docs/LEAN_VERIFICATION.md`](docs/LEAN_VERIFICATION.md).

### (c) Lean-checked security verification (prototype, same loop)

The same Merkle → functions → Lean → worktree loop, aimed at one vulnerability class: path traversal at `open()`.
`tq security-check` gives each sink one of three results. **Proved** means Lean checks that, under the code's modeled
guards, no input makes `open()` reach a path outside the base directory in a lexical POSIX path model. **Vulnerable**
means running the extracted function found an input that escapes; Lean also checks that this input passes the guards
and escapes in the model, and a guarded fix is proved, in the same model, to keep the path inside the base before it
is offered or applied with `--apply`. **Unknown** means anything else, and never means safe. On an owned
fixture of nine functions it found all 5 known vulnerabilities, proved the 3 safe functions and all 5 fixes, and reported the ninth, a loop, as unknown. A proof also needs the module to keep to a stated subset of Python, with no visible way
to rebind `open` or `os.path` in it; outside that subset the result is unknown. It has not been run on real codebases. The trusted boundary (AST reader, lexical path model,
no symlinks or races) is in [`docs/SECURITY_VERIFICATION.md`](docs/SECURITY_VERIFICATION.md).

## Status and limits

- **Checked inside this program, not by an outside party.** Most Study E results, D9 and E13 have a separate check
  named in their RESULTS.md headings, and the D5/D8 harness-text check has one named in the notes under D5 and D8: a
  re-implementation or audit by a different AI agent in this program, working from the code and data. D1 and the D5
  trace view were computed once. Each research claim's status is in [`EVIDENCE_LEDGER.md`](research/thesis/EVIDENCE_LEDGER.md); Claim Check's numbers are
  checked in its [guide](docs/CLAIM_CHECK.md#validation) instead.
  The answer keys for D5, D8 and D9 and the reviewers' raw outputs are kept outside this repository, and the reviewer
  model family is not named. D9's per-run scores are committed
  (`research/studies/D_deployed_agents/results/judge_ranking.json`); D5's and D8's results
  cannot be recomputed from the repository alone.
- **Pre-registered:** D8, D9, E7, E7b and E9; E12 and E13 were pre-registered on data used before, so RESULTS.md also
  marks them exploratory. **Exploratory:** the lane replays (E6b, E8, E10, E11, E14), registered before code but run
  on data already used, and the post hoc harness-text check
  ([audit](research/studies/D_deployed_agents/audits/harness_cue_verify.md)). Registrations are dated by this
  repository's git history, not a public registry; each was committed before its study's first results. The program
  ran on 9–10 Dec 2026 (UTC), so registrations precede their first results by minutes to hours.
- **Pending.** [E15][e15], whether comment-based failure labels track post-merge reverts and fix-forwards, is
  pre-registered and has not been run. Until it runs, every budget is in comment-label units. Against blind annotation
  of 400 PRs by one AI annotator, without human adjudication, that label has precision 0.59 (0.52–0.67) and recall 0.31
  (0.24–0.40) ([E14][e14] X2). No label in this program has a human reference yet.
- **Replay, public data.** Lane results replay one public quarter, reused across many designs. Private repositories are
  absent. In the public AIDev data for Jan–Mar 2026 only one owner, GitHub itself, reached the 5,000 agent PRs a
  quarter that define the buyer; the 32 organisations in the lane replays had 500 or more. Study D is benchmark
  tasks, not a buyer's production. The approver lanes are stand-ins, not real approvers.
- **No customer pilots, no revenue.** No organisation has run the prototype.
- **The paper draft predates the corrections.** [`research/paper/`](research/paper/) was written on 9 Dec 2026, before
  E6b–E15, D9 and the E4 and E7b corrections. RESULTS.md governs.
- **Selection process.** The red-team seats and judging memos under [`research/thesis/`](research/thesis/README.md) and
  the round-1 audits under [`research/ideation/`](research/ideation/) are role-play by AI agents in this program, not
  interviews with buyers or investors.

## Repository map

| Path | What |
|---|---|
| `mainprise/` | The measurement prototype: holdout, label, estimates, ledger, Running Fix report, read-only fetcher, offline demo (`mainprise demo`) |
| `docs/PILOT_START.md`, `docs/PILOT_SECURITY.md` | Pilot brief for a prospective customer; what a pilot reads, stores and sends |
| `research/RESULTS.md` | All results, with intervals and limits |
| `research/thesis/` | Current thesis, pitch memo, plan, claim ledger, audits; the selection process that led to them |
| [`research/studies/`](research/studies/README.md) | One folder per study: code, results JSON, pre-registrations, independent checks (`audits/`) |
| `research/landscape/` | Historical market, funding, competitor and compliance research (notes 00–17) |
| `research/paper/` | Paper draft (dated 9 Dec 2026; predates later corrections) |
| [`research/ideation/`](research/ideation/) | Round-1 proposals and adversarial audits under the old working name, Truth Quotient, which the repository started as (historical) |
| `tq/claimcheck/` | Claim Check (`python -m tq claim-check --help`) |
| `docs/CLAIM_CHECK.md`, `docs/claim_check/` | Claim Check guide, demo, GitHub Actions workflow |
| `research/studies/claim_check/` | Claim Check validation and the two agent-PR pilots, with the second's blind adjudication |
| `tq/claims.py`, `tq/verify.py`, `tq/score.py`, `tq/lexicon.py`, `tq/schema.py`, `tq/adapters/`, `tq/cli.py` | Say-do measurement reference implementation (`python -m tq --help`; the same command also runs the Lean track's `certify` and `verify-change`) |
| `tq/receipts.py`, `tq/merkle.py` | Receipts that bind test results to the exact artifact; evidence freshness |
| `tq/certify.py`, `tq/verify_change.py`, `tq/optimality.py`, `tq/optimize.py`, `tq/python_subset.py`, `tq/review_context.py`, `tq/lean/`, `lean-toolchain` | Lean verification track |
| `docs/LEAN_VERIFICATION.md` | Full guide to the Lean verification track |
| `tq/scope.py`, `docs/SCOPE.md` | `tq scope`: local and global scope of each change, concurrent worktree and upstream edits, freshness of `tq optimize` records (`certificate.json` and `check-record.json`) per function |
| `tq/loop_shapes.py`, `tq/lean/*Shapes.lean`, `research/studies/loop_shapes/` | Generic loop shapes (map, filter, search, fold, dict, set and group-by builds, deduplication and others) proved in Lean, contracts for common library calls, and their measured reach on real and agent-written loops |
| `research/studies/rattle_port/` | Exploratory: the top-k boundary checked in AnTT, and a small crate for it proved in Anthropic's research-preview language Rattle |
| `tq/security.py`, `tq/lean/PathSafety.lean.inc` | Security track: path-traversal exploits, or Lean proofs in a lexical path model, and fixes proved in that model (`tq security-check`) |
| `docs/SECURITY_VERIFICATION.md` | Guide to the security track |
| `docs/TQ_SPEC.md` | Original say-do specification (historical) |
| `tests/` | Tests for all of the above |
| `SECURITY.md` | How to report a vulnerability, and which parts run code |

## Reproduce

```sh
python -m venv .venv && . .venv/bin/activate
python -m pip install -e ".[mainprise,claimcheck,test]"
python -m pytest -q                          # 1,911 passed, none skipped, in a fresh clone of 5ea70eb on 30 Dec 2026
                                             # (Python 3.13, as root, with TQ_LEAN and TQ_TLA_JAR set); without Lean, TLC or
                                             # root, the tests that need them are skipped, and the root tests need a checkout
                                             # the unprivileged sandbox user can read
                                             # (Claim Check needs Python 3.12+; on 3.11 the five test files that need it are skipped)
TQ_LEAN=/path/to/lean python -m pytest -q    # also runs the Lean tests (Lean 4.19.0)
TQ_TLA_JAR=/path/to/tla2tools.jar python -m pytest -q tests/test_debt.py   # also runs tq debt's TLC tests (TLC 1.7.4, Java)

# the Claim Check demo: builds a small repository with one agent-style PR and checks it
python docs/claim_check/demo.py

# re-derive every designation in the demo holdout from the committed lane PR list and revealed demo seeds
python -m mainprise designate --schedule mainprise/examples/demo/schedule.json \
    --seeds mainprise/examples/demo/seeds.json --verify mainprise/examples/demo/designations.jsonl \
    --prs mainprise/examples/demo/lane_prs.jsonl --published mainprise/examples/demo/published.json
```

Raw data and caches live in `data/raw/` and `data/cache/`, which are gitignored. The study READMEs (A, D, E, F) say
how to download and rebuild them; all sources are public.

[n15]: research/landscape/15-agent-gating-automerge.md
[se]: research/RESULTS.md#study-e-the-say-do-gap-in-production-361k-agent-authored-prs-aidev-2024-12-to-2026-03
[d1]: research/RESULTS.md#d1-is-the-agents-word-informative
[d5]: research/RESULTS.md#d5-frontier-oversight-can-a-blind-ai-reviewer-tell-analyze_oversightpy
[d8]: research/RESULTS.md#d8-pre-registered-on-the-same-task-is-a-stronger-agents-failure-harder-to-catch-analyze_oversight8py
[d9]: research/RESULTS.md#d9-can-a-blind-ai-judge-pick-the-better-agent-pre-registered-judge_rankingpy-pre-registration-d9_preregistrationmd-protocol-note-d9_protocol_notemd-independent-check-auditsd9_verifymd
[e2]: research/RESULTS.md#e2-track-record-vs-claims-in-production-track_recordpy
[e5]: research/RESULTS.md#e5-autonomy-limits-which-agent-prs-can-skip-deep-review-autonomy_limitspy-audits-auditse5_replicationmd-auditse5_skepticmd-label-rerun-robustness_lanespy-independent-check-auditslanes_verifymd
[e6]: research/RESULTS.md#e6-running-the-fast-lane-live-drift-random-audits-and-the-price-of-a-bound-audit-auditse6_skepticmd
[e6b]: research/RESULTS.md#e6b-an-escape-budget-with-probation-for-new-deployments-exploratory-autonomy_controllerpy-and-autonomy_simpy-pre-registration-e6b_preregmd-independent-checks-auditse6b_verifymd-and-auditse6b_sim_verifymd
[e7b]: research/RESULTS.md#e7b-the-within-unit-figures-without-the-online-record-bias-pre-registered-within_unit_biaspy-pre-registration-e7b_preregmd-independent-check-auditswithin_unit_bias_verifymd
[e8]: research/RESULTS.md#e8-can-one-organisation-hold-an-error-budget-on-its-own-agent-prs-exploratory-org_controllerpy-pre-registration-e8_preregmd-independent-check-auditse8_verifymd
[e9]: research/RESULTS.md#e9-is-an-ai-reviewers-silence-an-approval-signal-and-does-a-vendors-reviewer-go-easy-on-its-own-agent-pre-registered-aireview_lanespy-pre-registration-e9_preregmd-independent-check-auditse9_verifymd
[e10]: research/RESULTS.md#e10-a-random-lane-per-organisation-bounded-by-the-prs-that-are-still-reviewed-exploratory-randomized_lanespy-pre-registration-e10_preregmd-independent-check-auditse10_verifymd
[e11]: research/RESULTS.md#e11-can-a-signal-known-before-review-steer-the-random-lane-to-safer-prs-and-buy-coverage-exploratory-signal_lanespy-pre-registration-e11_preregmd-with-amendment-1-independent-check-auditse11_verifymd
[e12]: research/RESULTS.md#e12-does-a-network-see-an-agents-regression-before-one-organisation-does-pre-registered-exploratory-network_radarpy-pre-registration-e12_preregmd-independent-check-auditse12_verifymd
[e13]: research/RESULTS.md#e13-do-two-agents-differ-inside-one-organisation-and-can-a-cheap-grader-pick-the-better-one-pre-registered-exploratory-config_trialspy-and-d_deployed_agentsgrader_rankingpy-pre-registration-researchthesise13_preregmd-independent-check-researchthesisauditse13_verifymd
[e14]: research/RESULTS.md#e14-the-red-teams-checks-on-the-pitch-exploratory-redteam_checkspy-and-live_boundspy-pre-registration-e14_preregmd-independent-checks-auditse14_verify_amd-and-auditse14_verify_bmd
[e14b]: research/RESULTS.md#part-b-live-bounds-x5-and-one-joint-bound-for-e11s-strata-x8
[e15]: research/RESULTS.md#e15-do-comment-based-failure-labels-track-post-merge-reverts-and-fix-forwards-pre-registered-not-run-pre-registration-e15_preregmd

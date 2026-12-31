# Mainprise: pitch memo

*10 December 2026. A short summary of [`FINAL_THESIS.md`](FINAL_THESIS.md), which carries every source and limit.
Sources: [`RESULTS.md`](../RESULTS.md) sections and [`EVIDENCE_LEDGER.md`](EVIDENCE_LEDGER.md) IDs. Public data
only. No customer pilots, no revenue. The red-team seats cited here are internal role-play by AI agents in this
program, not interviews with buyers or investors. AI coding agents did most of the analysis and writing, and each
audit or independent check cited, D9's included, is by a separate AI agent in this program, not an outside party.*

**One line.** Companies now let AI approve agent-written pull requests (PRs). Mainprise sends a verifiable random share
of that approval lane to human audit and reports how often approved changes turn out to fail after merge (escapes), as an estimate with
an interval. The same randomizer could later run neutral, outcome-graded trials of agent products.

## The problem

AI approval is now a product. Since 28 Oct 2026 Copilot's approval counts toward required reviews once an admin turns
it on (it is off by default); Dash0 and Qodo released approval products on 18 Nov 2026. At least six companies have
published how much of their work skips human review: Intercom 19.2% of PRs, PostHog about 20%, Rewind about 40%,
Dash0 46% of merges, Vercel 58% in its largest monorepo (that post now returns 404) and Customer.io "over 60% of all
PRs" (an undated page; note 15). At the typical company the lane is still tiny: at the median Jellyfish customer, AI
was the only reviewer on 0.9% of merged PRs; at its "leading" ones, 12.8% (data through November 2026; ECONOMICS §1).

What gets measured stops at merge. In searches of 9–10 Dec 2026 we found no approver vendor that publishes a
post-merge escape rate for its own approvals; searches cannot prove absence. Auditors test that an approval exists,
not that the code was right.

Measuring a lane without bias needs randomization: the approver picks its lane, and nobody reviews lane PRs. In
replays of one public quarter (exploratory), stand-in lanes that skipped review on 20% of agent PRs let through 10–16
escapes per 1,000 of the organisation's agent PRs, above strict budgets of 2.5–5 (L-E14-3). Here an escape is a failure
reported in a review comment (label units), and the failure rate is taken among lane PRs with human feedback, as
registered; with the failure rate taken over all lane PRs, the lanes let through 4–8 escapes per 1,000 agent PRs, and one
stand-in, at 4.0, is then under 5. The top of each range is a random
lane kept for reference; the others rank PRs by signals known before review and are not any vendor's approver.

## Three findings that make the case

**1. Agents' own evidence does not tell you which agent is better.** Across 52 publicly available coding-agent
configurations (30 models in 6 harnesses) run on one public benchmark of 221 fresh 2026 tasks (27,348 runs), a
confident "done" predicted hidden tests at chance (within-task AUC 0.50; L-D-1). With "done", a tests-pass claim and
green own tests, hidden tests still failed in 44.6% of 7,809 runs (L-D-3); 28.5% where the task spelled out the
interface (L-D-4). Picking the better of two systems by their
own test receipts was wrong in 49–50% of comparisons; hidden tests were wrong in 15–19% (L-E13-5; E13 was
pre-registered on data used before, so it is exploratory). Picking by completion claims was wrong about 4 times in 10, against 2–3 in 10
for hidden tests on the same pairs (L-E13-6). Limit: benchmark tasks, not a buyer's production.

**2. Reading the code is a signal, not a measurement.** A frontier AI reviewer, blind to outcomes, reached AUC
0.71–0.74 and passed 28–30% of failed completions (L-D5-1). Pre-registered (D8, 138 tasks), it rated a strong agent's
failed PR 7 points more likely to pass than a weak agent's failure on the same task (0.41 vs 0.34, p<0.001; L-D8-1).
The reviewer was fooled by 40% of strong agents' failures vs 29% of weak agents' (exact p=0.008). A post hoc,
exploratory check found that result fragile to the harness text the reviewer could see: it would lose p<0.05 if runs
showing that text were scored 5 or more points lower because of it, which D8's data cannot rule out (its interval for
that gap reaches 6.9 points; D9 measured 1.4 to 2.1; L-D8-2, L-D8-6). By the same check, the first result would lose
p<0.05 only at a gap of 8.3 points or more (L-D8-5). Limits: one reviewer model family and one prompt (without that
family's systems the fooled gap was not significant); stronger agents' failures may be nearer misses; in D8 the harness text
tracks tier; in D5, comparing only runs that both showed or both lacked that text, the reviewer picked the passing run
in 65% of pairs (0.52 to 0.77; L-D5-6).

To be fair to judges, in the words of D9's audit: under the pre-registered rule, an AI judge ranked these 14
coding-agent systems about as well as hidden tests: at 50 tasks per bake-off it picked the worse system in 23.5% of
non-tie pairs, against 13.4% for hidden tests on the same runs. The 10.1-point excess is not distinguishable from zero
(task-bootstrap 95% CI −3.0 to +21.1 points). The test could not separate the two; it did not show them equal (L-D9-1).
Caveats: the judge could tell one harness from leftover text (it scored that harness's runs 1.4–2.1 points lower at
equal outcome; without that gap H1 still fails, narrowly), a registered second review round scored about 2 points
higher (no effect on H1), and 388 cases (25%) broke the registered review rule (no effect detectable; any effect would
favour the judge, the direction of the reported verdict).
Scope: 14 python-cohort systems and 110 benchmark tasks with hidden tests, one reviewer model family, one prompt
([`D9_verify.md`](../studies/D_deployed_agents/audits/D9_verify.md)). We do not claim AI judges cannot rank agents.

**3. A random holdout can be re-checked by anyone with the lane's PR list and the revealed seeds, but in public data it could not show that a lane meets a budget.** In an
exploratory replay of one public quarter, a random lane opened in all 32 large organisations (3.5% of PRs at the median;
L-E10-2). In a live-accounting version of the lane (E14 X5(b)), escapes estimated from the still-reviewed PRs matched
realized escapes, pooled over the 32 (49.3 vs 49.7, label units; L-E14-10); randomization makes that estimate
unbiased by design, so the match checks the implementation, not any one organisation. But 0 of 32 organisations could show, with a
holdout of 10% or less, that a 20% stand-in approver lane stays under 5 escapes per 1,000 of their agent PRs in label
units (L-E14-2; our kill criterion K9 fired). So we sell estimates, never certificates. Limits: the random lane ignored
any approver, and no approver's lane has been held out on real outcomes. The "escape" label is a review comment with
precision 0.59 (0.52–0.67) and recall 0.31 (0.24–0.40) against one AI annotator's blind labels of 400 PRs, without human
adjudication (L-E14-4); no label in this program has a human reference yet. Its test against post-merge reverts and
fix-forwards (E15) is pre-registered, not run. One public quarter was reused across 40+ designs. Private repositories
are absent.

**Known and new.** That agents overclaim, that LLM judges err and that evaluators are fooled more by optimised work is
known (Transluce, METR, JudgeBench, Wen et al.; notes 05 and 17), and the sampling statistics are classical. New as far
as our searches found, which cannot prove absence: a ground-truthed census of completion claims across 52 systems (D1)
and a capability-stratified test of an outcome-blind AI reviewer on natural coding-agent failures (D8).

## The wedge: Claim Check (added 13 Dec 2026)

*Added after the rest of this memo was written; it changes none of the memo's numbers.*

AI coding agents label pull requests "refactor" and write "no behavior change". Claim Check, free in CI (no
open-source license chosen yet), runs the old and the new version of each changed Python function side by side in a sandbox. It answers with one
of three things ([`docs/CLAIM_CHECK.md`](../../docs/CLAIM_CHECK.md)):
- a reproduced counterexample;
- "no difference on N inputs", only if those inputs ran at least one changed line of each version that has one
  (the report gives how many);
- "not checked", with the reason.

- **Evidence.** On 80 standard-library functions it caught 242 of 318 planted changes (76.1%; 48 at tier A, the grade that fails a check by default, which now also needs an input the old version accepted, or rejected by a check of the changed function's own, and every argument of a kind the code declares; 178 before), with no false positive on 289 behavior-preserving rewrites. On 340 old/new pairs written to fool it, also used to fix the engine (11 labels corrected after reading the code: 9 pairs written as behavior-preserving do differ, 2 written as different do not), it found 162 of 164 real differences (132 at tier A), and gave no tier-A counterexample on any of the 176 behavior-preserving ones (56 of them got a tier-B flag, which the comment folds away). On real agent pull requests its reach fell
  short of the bar its plan set in advance, twice: two 60-PR pilots reached a verdict on 19 and then 20, and needed
  24, so no rate of contradicted claims is published (below). Blind review of the second pilot's counterexamples
  confirmed 3 of the 15 at tier A (95% CI 4–48%), so the grade that fails a check is not yet precise on real pull
  requests. Whether it is a product of its own or a feature of the holdout was left to a later criterion (KC3 in
  [the study plan](../studies/claim_check/PLAN.md)), which neither pilot reached.
- **A first base rate, from a lab trial** (pre-registered; [trial](../studies/claim_check/refactor_trial/README.md)).
  Agents of one current frontier model refactored 60 small standard-library functions, told to keep behavior and
  able to run their code. Claim Check contradicted the claim in 1 of 108 refactors (0.9%; 95% CI
  0.2–5.1%), on an argument outside what the docstring documents (an object built from how the code uses it, which the present rule grades tier B); it can miss differences, so more claims may be false. Three reading-only AI reviewers, between them, approved all 108. If real agent pull
  requests look like this, the counterexamples KC3 asks for will be rare, and Claim Check becomes a feature of the
  holdout. Real pull requests are larger and less carefully instructed; the AIDev study decides, not this trial.
- **Why it is the wedge.** A developer sees it on their own pull requests on day one, with no sales cycle and no code
  leaving their CI. It starts a per-repository record of whether agents' claims hold. Where those claims go unread,
  in AI-approval lanes, is what Mainprise measures.
- **Not a moat by itself.** Graphify ships a hosted pull-request check of the same kind, with bounded proofs and more
  languages. doppeldiff (JavaScript) and RealDiff (existing tests) are open source. Ours covers Python only. What we
  can show that their pages do not:
  - published false-positive measurements;
  - coverage-gated agreement;
  - one-file repro scripts;
  - claim-level data, if the study runs: how often agents' own claims are false.

  We found no measurement of that by running code (searches of 13 Dec 2026; searches cannot prove absence). Gong
  et al. (MSR 2026) measured divergence between description and diff from text alone: 1.7% of 23,247 AIDev PRs.
- **Data, a hypothesis.** Each contradicted claim in a public repository is a task with a mechanical check. That
  could be training and evaluation data for coding agents; nothing is built. Customer code stays the customer's, as
  below.

## What changed by 22 Dec 2026, and how we pitch it

*Added 22 Dec 2026; it changes none of the numbers above.*

**The proof lane, measured where the product lives.** The co-founder's Lean track grew into four tools: `tq optimize`
(applies a rewrite into a git worktree), generic loop shapes proved in Lean (map, filter, search, fold, dict, set and
group builds, dedup and others) with contracts for common library calls, `tq scope` (what else a change touches, and which other local worktrees are editing it) and `tq security-check`
(path traversal at `open()`: a proof or an exploit). Each was measured on real code, and the numbers are small:
- **Loop shapes:** 3,963 of the 41,889 loops agents added in a 49,708-PR sample of AIDev match a proved shape (9.5%;
  parse only). Every match passes one soundness gate (no state carried between items, no read of loop state after
  the loop, no visible aliasing or rebinding), which refused 1,071 of the 5,053 loops the recognizer matched before
  it; three reviews and a seeded differential test that runs every match against its claim then took it from 3,982
  to 3,963 (refusing some loops and accepting a few others soundly). Library-call contracts are documented behaviour taken as assumptions, not proofs.
- **`tq optimize`:** in strict mode, 0 of 191,468 unmodified top-level functions in 22 repositories qualified (no sliced-mode scan). Its 3.16x speedup on a
  hand-adapted copy of PostHog code comes from a `heapq` rewrite that rests on `heapq`'s documented contract and
  differential tests, not on a Lean proof; it was measured once, on one machine, on a synthetic workload, and the
  real function passes a dict view, which the rewrite's guard rejects, so at the real call site the original code
  would run. The two Lean-proved rewrites that applied were slower than the code they replaced (0.22x and 0.69x).
- **`tq security-check`:** an owned fixture only. Its proofs hold in a lexical path model (no symlinks or races) and
  only for modules that keep to a stated subset of Python (no `exec`, `setattr`, `globals()` or similar, and no visible
  way to rebind `open` or `os.path`); anything else is unknown.

So the proof lane is research. It is not the pitch's lead, and no claim of "verified agent code" rests on it.

**How we keep our own claims honest.** Each tool's guarantees were attacked in rounds by separate AI agents in this
program, and the rounds found real failures on code written to fool the tools: proofs for modules that rebind `open`,
rewrites that changed a result, loop claims that dropped an effect, counterexamples that were not. Each became a
refusal or a fix with a test that fails on the code before it, and what remains is listed as assumed
(`tq security-check` lists the changes after each of its reviews in [its guide](../../docs/SECURITY_VERIFICATION.md);
Claim Check's [hunt](../studies/claim_check/hunt/README.md) is 340 pairs written to fool it; the loop recognizer has a
seeded differential test that runs every match against what its claim says, on 2,600 generated loops with adversarial
variants, and it caught a hole in one of the fixes before that fix was committed). CI runs every test
with Lean on Python 3.12 and 3.13 on each push, re-checking the Lean proofs the tools cite, and a skipped test fails
the build. For a technical buyer that is the pitch in one line: the tool says what it cannot check instead of
guessing, and we publish where it was wrong.

**What we pitch, in this order.**
1. **The primitive: a typed verdict on an agent's claim that its change keeps behavior, for each changed Python
   function the checker can run.** A counterexample with a one-file repro; "no difference on N inputs" with the
   changed lines those inputs ran; or "not checked" with the reason. For changes in a proved class, the research lane
   can add a proof with its assumptions listed. Others' pages (13 Dec) give no false-positive rate; ours are
   published, on trusted code: none on 289 behavior-preserving rewrites, and no tier-A counterexample on 176 rewrites
   written to fool it (56 of them got a tier-B flag, which the comment folds away). On real agent pull requests the
   top grade is not yet precise: blind review confirmed 3 of the second pilot's 15 (below).
2. **The wedge:** Claim Check in CI, free, useful on day one (above).
3. **The business:** the holdout's measurement of what an AI-approval lane lets through (below).
4. **The research option: proof coverage as a measured number.** We report the share of agent-written loops a proof
   reaches on agent PRs, not on chosen examples, and we publish it when it falls: reading accumulators as the code
   builds them took it from 5.3% to 12.1%, and the soundness gate and three reviews took it back to 9.5%. For investors who follow
   formal verification of AI-written code, this is a number to track, not a promise.
5. **Data, still a hypothesis:** each contradicted claim is a task with a mechanical check (two versions, an input,
   a script that exits 1), the kind of verifiable reward RL-environment buyers pay $200–2,000 a task for (ECONOMICS
   §7). Only contradicted claims on public code could be offered: customer code stays the customer's, and licensing
   the failures our audits find would bring about $0.13M a year (below). Nothing is built.

**The evidence on real agent pull requests, and what it says to build next.** A 60-PR pilot ran on 22 Dec 2026, with
kill criteria written in advance ([plan](../studies/claim_check/PLAN.md)). Each repository's declared dependencies
were installed from wheels only, as a user id nothing else uses and with no credentials, and imported only inside the
sandbox. 19 of the 60 reached a verdict (31.7%); the plan needed 24 (KC1), so the study stopped: the funnel is
published and no rate of contradicted claims is ([result](../studies/claim_check/README.md#pilot-result)). The most
common blockers were code that needs a package the sandbox had only a stand-in for (15 pull requests), no changed
function to check (8), an old version that raised on every generated input (6), async functions (3) and changed
signatures (3); the checker's own failures cost at most 2. Those 60 became the development set: the engine learned to
run async functions, to let common packages load in the sandbox, and to install packages a repository uses without
declaring them, and tier A, the grade that fails a check, became stricter after a blind dry run there confirmed 7 of
18. The validations ran again, and a revised plan and a fresh draw were committed before any of the new sample was
fetched.

The second pilot ran on 30 Dec 2026: 20 of 60 reached a verdict (33.3%), against the same bar of 24, so KC1 fired
again ([result](../studies/claim_check/README.md#second-pilot)). Its 24 distinct counterexamples were adjudicated
blind, as the revised plan set before the draw, by two automated reviewers and a third where they differed: 3 of the
15 at tier A were confirmed as contradicted claims (20%; 95% CI 4–48%). The others were real differences, but 5 were
changes the pull request itself states (a "refactor" whose description also announces a fix or a new default), 5
came from inputs that do not fit the function's purpose (no, or borderline), and 2 were both. Two readings follow.
Claim Check does find behavior changes in real agent pull requests (in 12 of these 60), and in 7 of the 15 tier-A
cases the pull request's own description states the change under its "refactor" title. But as a gate it is not ready: the next work is
precision first (arguments built from the types and uses the code shows; reading the description for changes it
states and grading those as disclosed), then reach, where the largest blockers are code that does not run in both
versions on the generated inputs (169 functions) and old versions that raise on every input (90). A person still has
to check a fixed 20% of the reviews, and no counterexample has gone to a maintainer.

## The product and its demo

**Product A, the first paid product** (wedge A in the thesis documents). The measurement product sits beside any approver, holds no write scope and never approves,
blocks or merges. It runs self-hosted inside the buyer's perimeter under the buyer's own read-only token and keeps no
code or comment text.
- Day 1: an approval ledger from review metadata: each approval and the account that cast it. Spotting an agent that
  approves through a human's account is untested, and X11, a no-cost count of how often it happens in public data,
  has not run.
- Day 30: a shadow estimate. A random share of AI-approved PRs goes to human audit by the buyer's engineers, designated
  by commit-reveal HMAC-SHA256 under a published configuration hash. Mainprise or the auditor holds the seed, or the
  designations wait on a public beacon round published after the period, so the buyer cannot know them in advance.
  After the period anyone with read access to the lane's PRs and the revealed seeds can re-derive every designation.
- Each quarter: the Running Fix report: escapes per 1,000 lane PRs with exact and always-valid intervals, units
  stated. Lane-against-control and per-approver figures are descriptive.
- At a buyer's volume (plan arithmetic; NEXT_EXPERIMENTS §2.4): 5,000 agent PRs a quarter, a 20% lane and a 10%
  holdout give about 100 audits. One quarter at 10,000 agent PRs (about 200 audits) tells a lane at 5 escapes per 1,000 lane PRs
  from one at 50, but not from one at 10, whatever counts as an escape. For a 20% lane, a budget of 5 per 1,000 agent
  PRs in label units is about 25–28 per 1,000 lane PRs. So a quarter can flag a lane running several times over a budget; showing that a lane
  meets one needs high volume and a lane far below it. The audits cost the buyer about $5–42k a quarter in engineer
  time, on top of the fee.
- Optional, a separate install with its own security review: "a randomized fast lane sized to an expected escape
  budget, with a live estimate and an always-valid interval" (L-E14-11), plus a CUSUM drift alarm. It needs
  `checks:write` and a feasibility spike that has not run. Realized escapes are never promised.

**The prototype** ([`mainprise/`](../../mainprise/)) implements the measurement layer: read-only GitHub calls, no code
or comment text kept, no word starting "certif", no rate without units; 48 tests pass. It reads one repository per
call, so an organisation-wide backfill is untested. The demo replays public data (the microsoft organisation's merged
agent PRs, Oct–Dec 2025, treated as if an AI-approval lane had admitted them; 10% simulated holdout): 131 of 1,368 lane
PRs designated, 9 escapes on a stand-in audit label, 68.7 per 1,000 lane PRs in audit units (95% interval 31.9–126.4).
85.7% of those PRs had a human approval, and Copilot's reviewer approved none of the 679 it reviewed, so this is not an
approver's escape rate. No organisation has run it.

**Product B, the venture story** (wedge B in the thesis documents). The same randomizer assigns work between agent products, models or effort settings,
graded by outcomes such as cost per merged PR with no revert or follow-up fix. Its budget would be agent spend. Wedge
B is unsized; the only figure for one buyer's agent spend, about $1–1.5M a year, is a guess by a role-played buyer in
our red team, not a real buyer's number, and it is the buyer's spend, not our revenue.
- The case rests on production, where no hidden tests exist (on benchmark tasks, agents' receipts and claims
  mis-ranked them; L-E13-5, L-E13-6), and on independence as a design property: a buyer choosing between vendors
  should not have one vendor's model grade them. Public data cannot show that vendors' reviewers are softer on their
  own agents; our test cannot detect differences under about 10 points (L-E9-7).
- Limits: six public organisations qualify (1,000+ agent PRs in Q1 2026 and 50+ from a second product), three of them
  with only 54–159 PRs from the second. In every one the main product merged 6–33 points less, which fits how teams
  use each agent as well as a quality gap (L-E13-2). A quarter-long 50/50 trial detects about a 5-point merge-rate
  difference (L-E13-4). The product explains about 6% of failure-report variance, the repository about a third
  (L-E4-1).
- Product B is unsized, and its budget owner is usually not product A's. The first trial would run inside a product-A pilot;
  if fewer than 2 of the first 3 pilots have a dispatch hook and an agent-spend owner willing to randomize, it stays a
  story.

## Why the funded field is not doing this

| Space | Examples | What they leave open |
|---|---|---|
| RL environments, data labs | Mercor, Scale, Applied Compute, SF Data | Train agents; do not measure what one ships at a buyer |
| Evals and judges | Arena, Braintrust, Patronus, LangChain | Grade by reading; none of 13 vendor pages publishes judge recall on production coding-agent failures. LangSmith can send a sampled share of traces to human review, but traces are not code approvals (note 17) |
| Safety, assurance | AIUC, Goodfire | Synthetic scenarios and model internals, not a buyer's merged code |
| AI review, gating | GitHub Copilot, Dash0, CodeRabbit, Qodo | Grade their own approvals. In one dataset, mostly from 2024–25, 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them (note 15); our test found no evidence that this review is softer, and cannot see gaps under about 10 points (L-E9-7) |
| Behavior-diff checks on PRs | Graphify, doppeldiff, RealDiff | Check one PR at a time for its author. Their pages (13 Dec 2026) give no false-positive rate and do not measure what a lane lets through |
| Engineering analytics | Jellyfish, Swarmia, Faros, LinearB, DX | Measure AI-only review, reverts and incidents, mostly at company level; no randomized holdout. Adding one would be a feature for them (note 15) |
| In-house designs | PagerDuty, Rootly, Rewind | Sampled checks of their own lanes, planned (PagerDuty), proposed (Rootly) or of bot comments (Rewind), run by the lane owner: a demand signal and a build-it-yourself risk (note 15) |
| Experiments, agent routing (product B) | Faros Time Machine, Statsig, GitHub Agent HQ | AI-graded replay, production experiments, several agents per task (note 15 §3). Not randomized dispatch of coding-agent tasks graded by post-merge outcomes, by a party that sells no agent; GitHub sells Copilot |

In searches of 9–10 Dec 2026 we found no product that runs a randomized holdout of AI-approved PRs graded by
post-merge outcomes, run by someone other than the lane owner; searches cannot prove absence. SF Data's essay, about verifiers for
model training, warns that "naïve user approval is not always evidence of correctness"; for code approvals, an outcome
label on a randomized sample of approved changes puts that to a test. Mainprise stays a processor (no training on customer data, no resale); licensing the failures its
audits find to AI labs would bring about $0.13M a year, too little to justify a data line (ECONOMICS §7).

## The business

Figures are assumptions unless marked measured (prices from SYNTHESIS §8, the rest from [`ECONOMICS.md`](ECONOMICS.md)
unless another source is named).
- **Pricing.** Paid 60-day shadow pilot, $10–15k; then $25k a year up to 10,000 agent PRs a quarter, $60k up to
  40,000. An optional tier where we perform about 300 deep audits a year would cost about $95k with margin, more than a
  typical SOC 2 audit plus GRC budget of $24–49k, so it needs engineering budget or an auditor's prompt (ECONOMICS §8;
  K4). Fees exclude the buyer's own audit time, about $5–42k a quarter.
- **Break-even is a coin flip.** Skipping reviews pays only if an escape costs less than about $500–1,000 for a typical
  organisation. Over the 19 organisations with escapes the median is $536 ($990 smoothed); the registered median over
  all 32, $1,809, rests on 13 organisations with no escapes, whose break-even is infinite. A role-played buyer in our red team put a
  shipped defect at about $870, excluding CI-catchable ones (L-E14-6). The fee must be paid by the measurement and the
  evidence, not by saved review hours.
- **Market.** Measured: 32 of 11,097 public owners had 500+ agent PRs in Jan–Mar 2026; only one, GitHub itself, reached
  the 5,000 a quarter that defines our buyer, and private organisations are invisible (ECONOMICS §1.2). ECONOMICS does not model product A at
  its own prices; our rough check, at $25–60k a year, gives about $16–38M (2027) to $63–150M (2029) serviceable at ECONOMICS's central
  assumptions, none of them sourced (ECONOMICS's low and high cases span about 1,000-fold). Product B is unsized. $100M
  ARR needs product B.
- **Moat, honestly.** The methods are classical: role-played red-team seats estimate GitHub could build this in 20–28
  engineer-weeks, and a buyer could build its own for about $16k. No network effect in this data (L-E8-5, L-E12-3, L-E12-4). What compounds
  is the buyer's own randomized record: a quarter not held out cannot be backfilled. It belongs to the buyer, so it
  gives continuity, not a data asset we own. Also attestation relationships, if auditors want them (K4). What there is
  at seed: neutrality (no approver or agent to sell), the method in public, and speed to the first paid pilots.

## Team

Two technical founders (GitHub: raj200501 and anirudhs1010) ran this research and built the prototype. Backgrounds
are available on request. Gaps: enterprise selling, relationships with SOC 2 audit firms, and a vendor
security posture (no SOC 2 report, pen test or insurance yet). Proposed first hires: an enterprise seller from
developer tooling or GRC, and a security and platform engineer.

## Risks we know

- Buyers' lanes are approver-selected; our evidence is a random lane. So we sell measurement (K9 fired).
- The label is a review comment until E15 and a pilot's 200-PR check, the program's first human reference, test it
  (K5).
- One quarter at buyer volume separates only large gaps, and the audits are the buyer's cost.
- A role-played buyer expects a 6–10 week security review for a vendor without a SOC 2 report; our plan assumes a
  self-hosted, read-only tool clears in 3 weeks.
- Why now is soft: Copilot approvals are off by default and not in the API; if adopted, the AICPA's draft SOC 2
  criteria apply to engagements beginning on or after 31 Dec 2027 (early adoption permitted); Dash0's own guidance
  recommends Auto-approve, "not Auto-merge, for repositories in scope of an audit" (note 14).
- GitHub or Dash0 could ship a holdout first (K7).
- Demand is untested. K1: under 3 of 20 qualified leaders sign a $10k+ paid pilot by 23 Feb 2027. K4: SOC 2 firms do
  not value independent re-review. For product B: nobody owns agent spend, it is under $250k a year, or the first pilots
  lack a dispatch hook.

## The ask

The next 90 days cost $0 in compute and data: E15 and a pilot security packet in December, 20 buyer conversations by
18 Jan 2027, five auditors' answers by 12 Feb, pilot signing deadline 23 Feb, decision memo against every kill
criterion on 8 Mar.

- Introductions to engineering leaders who run an AI approver on 5,000+ agent PRs a quarter, and to whoever owns agent
  spend there; and to SOC 2 audit firms.
- Three paid 60-day shadow pilots at $10–15k (K1 fires if fewer than three sign by 23 Feb 2027).
- A seed conversation after the 8 Mar 2027 decision memo, only if none of the kill criteria now open in
  [FINAL_THESIS](FINAL_THESIS.md) §9 has fired by then. Two have fired already: K9, which is why we sell estimates, not
  certificates, and K8's network test (E12), which is why we make no network claims. No amount before pilot data.

# Mainprise: suggested answers for the YC application

Draft. Nothing has been submitted. These are suggested answers to the questions YC's application usually asks, not
a copy of the portal. The live form decides the questions, their wording, their length limits, the deadline and the
batch: check the live form for each of them. This draft gives no deadline or batch date. The dates it does give are
our own plan's, or a source's.

Before you use it:
- Every number and fact here is in CLAIMS.md, with the repository file and line that supports it.
- The second pilot ran on 30 Dec 2026 on the changed engine, and KC1 fired again. §6 quotes the validations run
  again on that engine (the standard library at `b8a6252`, the hunt at `f58be1f`); the refactor trial ran on the
  engine before those changes. If the engine changes again, quote the validations re-run on it and update CLAIMS.md.
- We have no customers, customer pilots, revenue, waitlist or paid commitments. Do not add any until they exist.
- Placeholders to fill:
  - `{FOUNDER_1_NAME}` (GitHub raj200501) and `{FOUNDER_2_NAME}` (GitHub anirudhs1010);
  - `{FOUNDER_1_BACKGROUND}`, `{FOUNDER_2_BACKGROUND}`, `{FOUNDER_ROLES}`, `{FOUNDER_TIME_WORKED_TOGETHER}` and
    `{FOUNDER_FULL_TIME_STATUS}`. The co-founder's draft for another program says to add backgrounds only once they
    are confirmed, and never to infer a biography from a username;

---

## 1. The company in one line [check the live form]

In 50 characters, if the form asks for that:

> Measures what AI code approval lets through

In one sentence:

> Mainprise tells engineering teams that let AI approve code how often the changes merged that way turn out bad,
> from a random sample anyone can re-check and audits by the team's own engineers. Its free wedge, Claim Check,
> tests the "no behavior change" claims that coding agents write on their pull requests.

## 2. What are you making? [check the live form]

Two products: a free tool for developers, and a paid measurement for the people who run AI approval.

**Claim Check (free, for developers).** Coding agents label pull requests "refactor", "cleanup" or "perf" and
write "no behavior change". Claim Check tests that claim. It runs the old and the new version of each changed Python
function on the same generated inputs, in a sandbox, and gives one of three answers for each function:
- a counterexample: an input on which the claim is contradicted, with a one-file script that reproduces it;
- "no difference found on N inputs", which counts only if those inputs ran the changed lines. It is evidence, not
  proof;
- "unknown", with the reason (async code or a changed signature, for example).

It runs as one step in a GitHub workflow, or from the command line. It keeps one comment on the pull request up to
date, and by default it fails the check only on a counterexample that carries no caveat (tier A). It says "the claim
is contradicted on this input", never that the code is wrong: sometimes the new behavior is the better one.

**The Mainprise holdout (paid, for engineering leaders).** Some teams now let an AI reviewer's approval merge
agent-written pull requests with no human review. Mainprise picks a random share of the pull requests that lane
merged. Anyone with the list of pull requests can re-derive the draw once its seed is revealed. The team's own
engineers audit the pull requests it picked. Mainprise then reports escaped failures per 1,000 lane pull requests,
with an interval and in stated units. It never approves, blocks or merges anything. It runs inside the buyer's
environment under the buyer's read-only token, and keeps metadata, not code or comment text.

**How the first leads to the second.** Claim Check is meant to reach developers on their own pull requests from the
first day, with no sales cycle and no code leaving their CI. It also starts a record, per repository, of whether
agents' claims hold. The answers it cannot settle ("no difference found", "not checked") are where an approval lane's
risk sits, and that is what the holdout measures. We expect teams that watch agents' claims fail in review to want
the lane-wide number. That expectation is untested: no customer has run either product. Our study plan also has a
rule for the case where Claim Check finds too few contradicted claims on real pull requests (KC3): it then becomes a
feature of the holdout, not a product of its own.

## 3. Why did you pick this idea? What do you know that others don't? [check the live form]

We began by measuring whether coding agents' own reports can be trusted. That research ran on public data on 9–10
Dec 2026. AI coding agents did most of the analysis and writing, and its "independent checks" were done by separate
AI agents in the same program, not by outside parties. Three findings led to this company:

1. **An agent's "done" told us little.** We used a public benchmark of fresh 2026 tasks (52 coding-agent
   configurations, 221 tasks). In the runs where the agent said it was done, said its tests pass and really had green
   tests, the hidden tests still failed 44.6% of the time (7,809 runs). These were benchmark tasks, not production
   code, and the number was computed once.
2. **Reading the work helps only partly.** Blind AI reviewers still passed about 3 in 10 failed completions. This was
   on benchmark tasks, with one reviewer model family and one prompt.
3. **A lane can be measured, but not vouched for.** We replayed one public quarter of agent pull requests
   (exploratory). A randomized lane could be measured from its control group. But no organisation could show, from a
   holdout of 10% or less, that a stand-in approval lane stayed under a strict failure budget. So we sell estimates
   with intervals, and never say that a lane is within budget.

What we know that others may not:
- **Where agents' claims stop being checkable.** Our first pilot on real agent pull requests names the blockers:
  packages that will not load in a sandbox, functions with nothing to compare, async code, changed signatures. Claim
  Check's catch rates and false-positive rates are measured and written down, with their scope (section 6).
- **Who grades the approvals.** In one public dataset (1 Jan 2024 to 15 Apr 2026), 208,145 of 248,641 AI-reviewed
  agent pull requests were reviewed by the product that wrote them. We do not claim that this review is softer: our
  test found no evidence of that, and it cannot see a gap under about 10 points. Our point is independence as a
  design property. We sell no approver and no agent.
- **What one quarter can and cannot show.** At 10,000 agent pull requests a quarter, one quarter tells a lane at 5
  escapes per 1,000 lane pull requests from one at 50, but not from one at 10. So the product flags lanes that run far
  over a budget, and does not claim that a lane meets one.

How do we know people need it? We do not know yet. The signals we have:
- at least six companies have published that 19% to over 60% of their pull requests or merges go through with no
  human review;
- at least three engineering teams designed or proposed sampled audits of their own lanes in 2026. That is demand,
  and also build-it-yourself competition;
- in a 2026 survey (n = 377), 22% of respondents tracked escaped defects;
- in a 2026 study, 61.1% of 239 practitioners reported higher evidence requirements for AI-authored pull requests.

No buyer has paid or committed. Our kill criterion K1 tests this: if fewer than 3 of 20 qualified engineering leaders
sign a paid pilot of $10k or more by 23 Feb 2027 (our own date), we stop or change the plan.

## 4. Who are your competitors? What do you understand that they don't? [check the live form]

The facts below come from our landscape notes, compiled on 8–9 Dec 2026 and not re-checked since. Each has a dated
source (see CLAIMS.md).
- **The approval products.** Since 28 Oct 2026, GitHub's AI reviewer's approval can count toward a repository's
  required approvals, once an admin turns it on (it is off by default). Ten other products approve or merge low-risk
  pull requests. What they publish is measured before merge: GitHub's "no later human change request" (17 Nov 2026),
  or an "agreement with humans" rate, where "a decision nobody responds to counts as agreement". Some of these
  products also run tests or app flows in a sandbox on pull requests (one generally available since 16 Oct 2026).
  Those checks run inside the gate vendor, on every pull request, not as a sampled audit.
- **The closest.** An observability company's auto-merge product became generally available on 18 Nov 2026. The
  company announced a $110M Series B at a $1B valuation on 23 Mar 2026. A random-holdout setting would be a small
  addition for it, and GitHub could build the same into its own approvals.
- **Engineering-analytics vendors** report change failures, rework and incidents at company level (pages of
  Feb–Oct 2026).
- **Teams building their own.** At least three engineering teams have designed or proposed sampled audits of their
  own lanes (posts dated Jun–Nov 2026), each run by the team that owns the lane.
- **Proof-based checking of AI-written code is funded.** One company raised $200M (12 Mar 2026), another a $70M seed
  (29 Oct 2026). They work on formal proofs, not on sampling the approvals a team has already merged.
- **For Claim Check:** differential testing is an old method (McKeeman, 1998). The method is not new and is not a
  moat.

What we understand:
1. **The seller of the approval is grading it.** A buyer, or the buyer's auditor, may want the measurement from a
   party with no approver or agent to sell. That is a hypothesis about buyers, and our kill criteria K1 (paid
   pilots) and K4 (audit firms) test it.
2. **A pre-merge measure is not an outcome.** The approver picks its lane, and nobody reviews the pull requests in
   it, so pre-merge measures miss what escapes. We count what was reverted, fixed forward or broke the main branch
   within 30 days, on a random sample, so the estimate is unbiased by design.
3. **The record builds and cannot be backfilled.** The random designations and their audits exist only if the
   holdout ran that quarter. The record belongs to the buyer, so it gives continuity, not a data asset we own.
4. **We could be copied.** The methods are classical. Our advantage has to be independence, the method in public, and
   speed to the first paid pilots.

## 5. How do or will you make money? How much could you make? [check the live form]

Claim Check is free and earns nothing directly. The holdout is the business.

**Price** (assumption, unvalidated: no buyer has seen it):
- a paid 60-day shadow pilot at $10–15k;
- then $25k a year for up to 10,000 agent pull requests a quarter, or $60k a year for up to 40,000.

On top of the fee, the buyer's engineers spend about $5–42k a quarter on the audits (100–200 audits at $50–210 each;
assumption). That cost falls on the buyer, and our pitch to buyers has to account for it.

**Bottom-up** (every input is labelled):

| Step | 2027 | 2029 | Basis |
|---|---|---|---|
| A. Organisations with 5,000+ agent pull requests a quarter | 2,500 | 5,000 | **Assumption**: central case in our economics notes, grown from late-2026 counts; not sourced |
| B. Share of those that run an AI lane that skips review | 25% | 50% | **Assumption**: central case; not sourced |
| C. Possible buyers (A × B) | 625 | 2,500 | Arithmetic |
| D. Price a year | $25–60k | $25–60k | **Assumption** (above) |
| E. Serviceable market (C × D) | about $16–38M | about $63–150M | Arithmetic. Not revenue |
| F. Share we win | | 10–20% | **Assumption** |
| G. Revenue (E × F) | | about $6–30M a year | Arithmetic |

A check against what we can measure: in public data for Jan–Mar 2026, 32 of 11,097 owners had 500 or more agent pull
requests in the quarter, and only one, GitHub itself, reached 5,000. Private organisations do not show up in public
data. So row A is far above anything we can observe. The low and high cases in our economics notes differ about
1,000-fold.

What this means:
- The holdout alone is a niche: about $63–150M serviceable in 2029, before any share is won.
- $100M a year in revenue would need a second product: randomized trials of coding agents, graded by post-merge
  outcomes, for whoever owns agent spend. It would reuse the randomizer. It is unsized and has not run at any buyer.
  Our own test: if fewer than 2 of the first 3 pilots have a dispatch hook and an agent-spend owner willing to
  randomize, it stays a story.
- Near term: three paid pilots would bring $30–45k.
- Each contradicted claim is also a small task with a mechanical check, which might become evaluation data for coding
  agents. That is a hypothesis, and nothing is built. Licensing the failures our audits find would bring about $0.13M
  a year by our estimate, so we do not plan on a data line.

## 6. How far along are you? [check the live form]

We have two working prototypes and a validation of Claim Check on trusted code. Two pilots on real agent pull
requests failed their reach bar (19 and then 20 of 60 reached a verdict; 24 were needed); both are described below. We have no customers, customer pilots or revenue.

**Claim Check, measured on trusted code only** (the Python standard library, code written for the tests, and
refactors that agents wrote for a trial). Here and below, "no difference" means that none was found on the inputs
tried. It is not proof:
- **Planted changes.** We took 80 standard-library functions from 28 modules, drawn at random and then screened to
  functions it can run, and planted 318 single-point changes in them. It gave a reproduced counterexample for 242
  (76.1%), 48 of them at tier A under the present rule (178 under the rule before it). Of the 281 changes whose changed line ran in an input it compared, it caught 242
  (86.1%). Some planted changes cannot change behavior at all, so these are lower bounds. Without input inference it
  caught 191 (60.1%).
- **False positives.** It gave no counterexample on any of 289 rewrites that preserve behavior (8 it could not check),
  or on 160 functions compared with themselves (127 no difference, 33 it could not check).
- **Adversarial hunt.** We wrote 340 old/new pairs to fool it. This is not a held-out test: earlier misses on these
  pairs became fixes to the engine. Reading the code showed 11 of the labels to be wrong, and we corrected them. It
  then found 162 of the 164 real differences (132 at tier A under the present rule; 140 before it). It gave no tier-A counterexample on any of the 176
  pairs that preserve behavior, but 56 of those got a tier-B flag with a caveat, which is why its comment folds tier
  B away. It misses differences outside what it treats as input, such as a renamed environment variable.
- **Refactor trial (pre-registered).** Six agents, all one current model, refactored 60 standard-library functions
  120 times. They were told to keep behavior, and they could run their code. Of the 108 refactors that claimed
  unchanged behavior, Claim Check contradicted 1 (0.9%; 95% CI 0.2–5.1%), on an input outside what the docstring
  documents. It found no difference in the other 107 (2 of them only after we fixed a checker defect the trial
  exposed). Three reading-only AI reviewers of the same model approved all 108, the contradicted one included. Their
  one request for changes found a difference Claim Check missed. On careful refactors of small functions, Claim
  Check almost always found no difference. That is evidence that the claims held, not proof.
- **Engineering.** The repository's whole suite passed in a fresh clone of `0403757` on 30 Dec 2026: 1,903 tests,
  none skipped (Python 3.13, as root, with Lean and TLC), the Claim Check and GitHub Action tests among them. The Action has been
  tested on simulated pull-request events, not yet on GitHub's own runners. Claim Check is meant to be free in CI,
  but no open-source license is chosen yet.

**Real agent pull requests:**
- **First pilot (22 Dec 2026).** We drew 60 pull requests, with a fixed seed and at most one per repository, from
  1,895 agent pull requests in a public dataset (AIDev) that are titled as refactors, cleanups or optimizations. In
  30 of the 60, the description also states outright that behavior is unchanged. 19 of the 60 reached a verdict
  (31.7%). The study plan, set in advance, needed 24 (40%), so its reach criterion, KC1, fired:
  we published the funnel and no rate of contradicted claims. The main blockers were:
  - code that needed a package the sandbox could only stand in for (15);
  - no changed function to check (8);
  - an old version that raised an error on every generated input (6);
  - async functions (3);
  - changed signatures (3).
  The checker's own failures cost at most 2 verdicts.
- **Since then.** Those 60 became our development set, and we changed the engine on them: async functions run, more
  packages load in the sandbox, packages a repository uses without declaring them are installed from wheels, and a
  load failure that both versions share is no longer a counterexample. Tier A, the grade that fails a check, now also
  needs an input the old version accepted, or rejected by a check of the changed function's own, and every argument
  of a kind the code declares, after a blind dry run on the
  development set confirmed only 7 of 18 tier-A counterexamples. The validations ran again on the changed engine, and
  the revised plan (revision 24) and the fresh draw were committed before any of the new sample was fetched.
- **Second pilot (30 Dec 2026).** On a fresh draw of 60, 20 reached a verdict (33.3%), against the same bar of 24,
  set in the revised plan before the draw. KC1 fired again, so we published the funnel and no rate. As the revised
  plan also set before the draw, every counterexample was adjudicated blind: two automated reviewers, and a third
  where they differed, confirmed 3 of the 15 tier-A counterexamples as contradicted claims (20%; 95% CI 4–48%). The
  others were real differences, but changes the pull request itself states (a "refactor" that also announces a fix)
  or inputs that do not fit the function's purpose. So the next work is precision first (inputs that fit the code,
  reading the description for stated changes), then reach. A person still has to check a fixed 20% of those
  reviews.

**The Mainprise holdout:**
- A working prototype: the verifiable holdout, an outcome label from pull-request metadata, estimates with intervals,
  an approval ledger and the recurring report. An offline demo builds a full report from synthetic data.
- A replay on public data. We took one large organisation's merged agent pull requests from Oct–Dec 2025, treated
  them as if an AI lane had admitted them, and held out 10% in simulation. Of 1,368 lane pull requests, 131 were
  designated, and a stand-in audit label found 9 escapes: 68.7 per 1,000 lane pull requests (95% interval
  31.9–126.4). This shows the mechanics. It is not an approver's escape rate: 85.7% of those pull requests had a
  human approval.
- Kill criteria we set in advance have fired four times: KC1 in both pilots above; K9, because no organisation in a public replay
  could show, with a holdout of 10% or less, that a stand-in lane stays under a strict budget (so we sell estimates, not
  assurances); and K8's network test, because pooling organisations' data gave no earlier warning of drift (so we
  make no network claims).
- No organisation has run Mainprise.

**Next** (our own plan; the dates are ours, not YC's): 20 conversations with engineering leaders who run an AI
approver on 5,000+ agent pull requests a quarter, by 18 Jan 2027; answers from five SOC 2 audit firms by 12 Feb;
three paid 60-day shadow pilots, with K1 at 23 Feb; and a decision memo against every kill criterion on 8 Mar 2027.

## 7. How long have you worked on it? [check the live form]

- Work in this repository began on 9 Dec 2026. The research program ran on 9–10 Dec 2026, Claim Check began on 13 Dec
  2026, and its first pilot ran on 22 Dec 2026.
- AI coding agents did most of the analysis and writing in the research program. Its "independent checks" were done
  by separate AI agents in the program, not by outside parties.
- We have worked together {FOUNDER_TIME_WORKED_TOGETHER}. Full-time status: {FOUNDER_FULL_TIME_STATUS}. Roles:
  {FOUNDER_ROLES}.

## 8. The technology [check the live form]

If the form asks which AI models or coding tools you build with, answer there. This draft names none.

**Claim Check** (Python; the command line needs Python 3.12 or later, because it uses sys.monitoring to see which
changed lines ran):
1. **Find what changed:** modified and renamed definitions, plus *affected* ones, meaning unchanged functions that
   read something the change altered (a constant, a class attribute, a decorator).
2. **Slice** each version with the helpers, constants, classes and repository modules it needs. Installed packages
   load for real only where the sandbox's user and network layers are in force. A package that is missing, or cannot
   be imported in the sandbox, becomes a stand-in that refuses to be used, and inputs that need it are set aside.
3. **Build inputs** from type hints, defaults, call sites, how the code uses each parameter, and constants in the
   code.
4. **Run both versions side by side,** plus a second copy of the old version as a control. An input whose old result
   does not repeat is set aside as nondeterministic, never reported.
5. **Search in phases,** with a fixed seed: call-site inputs, a sweep of boundaries, generated inputs (Hypothesis)
   aimed at the changed lines, repeated calls, then edge cases.
6. **Compare what a caller can observe:** the return value, the exception (and whether `except` clauses still catch
   it), printed output, exit status, changes to arguments, the instance and module data, returned functions and
   context managers, and which objects are shared.
7. **Confirm and report.** A difference is shrunk, re-run on three fresh copies of both versions, and written as a
   standalone script that a fresh process runs with a different hash seed. Only differences that reproduce every time
   are reported. Each is graded tier A, or tier B with a caveat (dict order, an edge-case input, a stand-in, and
   others). "No difference" counts only if the compared inputs ran at least one changed line of each version, and
   even then it is not proof.

**Sandbox.** Each run is a separate process. When the checker runs as root, the process switches to the unprivileged
`nobody` user in its own session and network namespace (no network), sets no_new_privs, and runs under limits on CPU
time, memory, file size, open files and processes. Inside it, an audit hook refuses file writes, sockets,
subprocesses and ctypes. The hook alone is not the security boundary; the operating-system layers are. Without root,
the user and network layers are skipped, and the report says which layers were in force. The GitHub Action refuses
to run under `pull_request_target`, and its token goes only to the step that posts the comment, which runs none of
the pull request's code.

**The Mainprise holdout** (Python):
- **Designation:** commit-reveal HMAC-SHA256 under a published configuration hash (the period's dates, share, cap,
  seed commitment, optional public beacon round and lane definition). After the period, anyone with the lane's
  pull-request list and the revealed seeds can re-derive every designation.
- **Outcome label,** from metadata only: a revert within 30 days, a fix-forward, or the main branch going red on the
  merge commit.
- **Estimates:** escapes per 1,000 lane pull requests, with Clopper-Pearson or Fay-Feuer intervals (Hajek weights
  where shares differ) and an anytime-valid upper bound (confidence sequences: Robbins 1970; Howard et al. 2021).
- **Approval ledger:** approvals and sole-approver merges per account, with AI reviewer accounts marked.
- **What it never does:** approve, block or merge; keep code or comment text; say that a lane meets a budget. A
  vocabulary guard keeps assurance words out of its reports.

**The proving half: `tq debt` (research).** anirudhs1010 built it. `tq debt` rewrites old Python and writes a change
only when Rattle proves that the function returns the same for every input the proof covers; `--against` judges a
rewrite that a person or an agent made. On 11 published packages it changed 602 functions, each proved, and about
12,500 tests had the same outcome before and after. On Python 3.13's standard library it proved 806 changed
functions, and 42,206 of Python's own tests had the same outcome. Of 2,981 functions that Ruff's safe fixes changed,
it proved 2,571, and one that it refused was a fix that is wrong. Claim Check looks for a counterexample to "no
behavior change"; `tq debt` proves the claim where the code is within its reach. Its reach is narrow (control-flow
tidying anywhere, deeper rewrites only in small functions of plain values), and we have not yet measured it on
agents' pull requests.

## 9. Why now? [check the live form]

- **AI approval became a product this autumn.** Since 28 Oct 2026, GitHub's AI reviewer's approval can count toward
  required reviews (off by default), and an observability company's auto-merge product became generally available on
  18 Nov 2026.
- **Agent volume is large.** Agents started more than 40% of GitHub pull requests in September 2026: 110 million in
  that month, counting only the agents GitHub can detect.
- **Some teams already run lanes.** At least six companies have published that 19% to over 60% of their pull requests
  or merges skip human review.
- **Evidence expectations are rising.** In a 2026 study, 61.1% of 239 practitioners reported higher evidence
  requirements for AI-authored pull requests. The AICPA's draft SOC 2 criteria add AI points of focus. Comments on the
  draft are open until 15 Jan 2027, and it would apply to engagements beginning on or after 31 Dec 2027.
- **The case against, which we state up front.** At the median customer of one engineering-analytics vendor, AI was
  the only reviewer on 0.9% of merged pull requests (12.8% at its "leading" customers; data through Nov 2026). GitHub's
  approvals are off by default. An approval vendor's own compliance guidance advises auto-approve rather than
  auto-merge for repositories in scope of an audit, and calls auto-merge "the hardest point to defend in an audit". So
  the case for now is soft: it is real for the few teams already running lanes, not yet for most.

## 10. What is hardest? [check the live form]

1. **Precision, then reach, on real code.** On real agent pull requests the pilots reached a verdict on 19 and then
   20 of 60, and blind review confirmed 3 of the second pilot's 15 top-grade counterexamples. The fixes are
   engineering work: arguments built from what the code shows, reading the description for the changes it states,
   then code that does not run in both versions on generated inputs. The sandbox makes the reach work harder, because it has to refuse what untrusted code should not do while still letting
   common packages load.
2. **Demand is untested.** No buyer has paid. In public data, only one owner reached 5,000 agent pull requests a
   quarter in Jan–Mar 2026, and the buyers we target are private organisations that public data cannot show.
3. **The label and the statistics.** Our outcome label (revert, fix-forward, main branch red) has no human reference
   yet; a pilot's 200-PR check would be the first (K5). At buyer volume, one quarter separates only large gaps. The
   buyer also pays in audit time ($5–42k a quarter) on top of the fee.
4. **It can be copied.** Role-played estimates in our internal red team put GitHub at 20–28 engineer-weeks to build
   this, and a buyer at about $16k. What compounds is the buyer's own randomized record, and that record belongs to
   the buyer. Speed to paid pilots matters more than any lead in method.
5. **Security review without a SOC 2 report.** A role-played buyer in our red team expected a 6–10 week review for a
   vendor without a SOC 2 report. Our plan assumes 3 weeks for a self-hosted, read-only tool.

## 11. One-minute founder video: script [check the live form]

About 150 words, two speakers. If you show a demo, say on screen that its data is synthetic.

> **{FOUNDER_1_NAME}:** Hi, I'm {FOUNDER_1_NAME}. {FOUNDER_1_BACKGROUND}
>
> **{FOUNDER_2_NAME}:** And I'm {FOUNDER_2_NAME}. {FOUNDER_2_BACKGROUND} We've worked together
> {FOUNDER_TIME_WORKED_TOGETHER}.
>
> **{FOUNDER_1_NAME}:** Coding agents now start a large share of pull requests, and some teams let an AI approve them
> with no human review. But an approval doesn't tell the engineering lead how many of those changes later fail.
>
> **{FOUNDER_2_NAME}:** Mainprise measures that. It picks a random sample of the AI-approved changes that anyone can
> re-check, the team's engineers audit them, and we report escaped failures per thousand, with an interval.
>
> **{FOUNDER_1_NAME}:** Our free tool, Claim Check, tests a line coding agents write on pull requests: "no behavior
> change". It runs the old and new code side by side and shows an input where they differ, with a script to
> reproduce it.
>
> **{FOUNDER_2_NAME}:** On real agent pull requests, our first pilot reached a verdict on 19 of 60, short of the bar
> we set. The second, on a fresh draw after we changed the engine, reached 20, and blind review confirmed only 3 of
> its 15 top-grade counterexamples. That is what we are fixing first.
>
> **{FOUNDER_1_NAME}:** We have no customers yet. Next: paid pilots with teams that run AI approval.

## Other portal questions [check the live form]

Location, incorporation, equity, other ideas, other programs, and how you heard about YC depend on founder facts that
are not in the repository. Answer them from the live form. The co-founder's draft for another program is not a
submitted application, and it does not commit us to anything.

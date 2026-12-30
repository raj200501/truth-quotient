# Mainprise

**We measure how often changes merged through AI approval lanes turn out bad, from a random sample anyone can
re-check. Our free wedge, Claim Check, tests coding agents' "no behavior change" claims on pull requests.**

*Draft for an investor (delete this line before sending). Every number is in CLAIMS.md with its source. Fill the
placeholders, and keep the second-pilot version that is true.*

**Problem.** Coding agents started more than 40% of GitHub pull requests in September 2026. At least six companies
have published that 19% to over 60% of their pull requests or merges go through with no human review. The measures
approval products publish stop at merge, such as "no later human change request". An approval does not tell the
engineering lead how many of those changes later failed.

**Product.**
- **Claim Check** (free, for developers; no open-source license chosen yet): a GitHub Action and command-line tool.
  When a pull request claims "no behavior change", it runs the old and new version of each changed Python function
  on generated inputs, in a sandbox. It answers with a counterexample and a one-file script that reproduces it; or
  "no difference found on N inputs", which is not proof; or "unknown", with the reason.
- **tq debt** (research): it writes a cleanup of old Python only when Rattle proves the function unchanged. On 11
  published packages it changed 602 functions, each proved, and about 12,500 tests had the same outcome before and after.
- **The Mainprise holdout** (paid, for engineering leaders): it picks a random share of the pull requests an AI lane
  merged, by a draw anyone can re-derive once the seed is revealed. The buyer's engineers audit them, and Mainprise
  reports escaped failures per 1,000 lane pull requests, with an interval. It never approves, blocks or merges, runs
  under the buyer's read-only token, and keeps metadata, not code.

**Evidence.** Claim Check, on trusted code only:
- it caught 242 of 318 changes planted in 80 standard-library functions (76.1%; lower bounds);
- it gave no counterexample on 289 rewrites that preserve behavior (8 it could not check);
- on 340 pairs written to fool it (not a held-out test), it found 162 of 164 real differences; of the 176 that
  behave the same, none got a tier-A counterexample, but 56 got a lower-grade flag with a caveat;
- in a pre-registered trial, it contradicted 1 of 108 agents' "unchanged" refactors (95% CI 0.2–5.1%), which three AI
  reviewers had approved.

On real agent pull requests, the first pilot reached a verdict on 19 of 60. The plan, set in advance, needed 24, so
its reach criterion (KC1) fired and we published no rate. Those 60 became the development set for engine changes.
The second pilot, on a fresh draw under a revised plan committed before the draw, reached 20 of 60 against the same
bar of 24, so KC1 fired again: funnel only, no rate. Blind review of its counterexamples confirmed 3 of 15 at the top
grade (95% CI 4–48%); the rest were changes the pull request states or inputs that do not fit, so precision comes
before reach in what we build next. The holdout prototype works on a public-data replay and a synthetic demo. Kill
criteria we set in advance have fired four times, and we changed our claims each time.

**Wedge to business.** Claim Check is built to reach developers on their own pull requests, with no sales cycle, and
to start a record of whether agents' claims hold. What it cannot settle ("no difference found", "not checked") is
where a lane's risk lies, which the holdout measures. Demand for that step is untested. If Claim Check finds too few
contradicted claims on real pull requests, our plan makes it a feature of the holdout.

**Market (assumptions, labelled).**
- Price (assumption): a $10–15k pilot, then $25–60k a year.
- Buyers (assumption, not sourced): 625 organisations in 2027 and 2,500 in 2029, all with 5,000+ agent pull requests a
  quarter and an AI lane.
- Serviceable (arithmetic): about $16–38M in 2027 and $63–150M in 2029. At a 10–20% share (assumption), that is about
  $6–30M a year in 2029.
- Measured: in public data for Jan–Mar 2026, only one owner reached 5,000 agent pull requests a quarter.
- $100M a year would need a second, unsized product: outcome-graded trials of coding agents.

**Status.** No customers, customer pilots or revenue. No organisation has run Mainprise, and no customer has run Claim
Check.

**What's next.**
- Claim Check: precision first (arguments built from the types and uses the code shows; changes the pull request
  states graded as disclosed), then reach. Measuring again needs a new plan revision, the validations run again and a
  fresh draw.
- Mainprise: 20 conversations with engineering leaders who run AI approvers; five SOC 2 audit firms' answers; three
  paid 60-day shadow pilots; a decision memo against every kill criterion.

**Team.** {FOUNDER_1_NAME} (GitHub raj200501): {FOUNDER_1_BACKGROUND}. {FOUNDER_2_NAME} (GitHub anirudhs1010):
{FOUNDER_2_BACKGROUND}. Two technical founders, who have worked together {FOUNDER_TIME_WORKED_TOGETHER}. Gaps:
enterprise selling, relationships with SOC 2 audit firms, and a vendor security posture.

**The ask.** {ASK}

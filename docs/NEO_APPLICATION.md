# Mainprise: Neo Residency application draft

Prepared against the repository at a3239fc42a6d13639b00d6fba68c862e34942a92 and Neo's public page checked on 10 December 2026; moved here from pull request 2 on 22 December 2026, with only the CI row and one link updated. Neo's page was not checked again. These are suggested answers, not a transcription of the portal's fields.

## What Neo actually publishes

[Neo's current Residency page](https://neo.com/residency) names Winter 2027, accepts a cohort of up to 20 startups and student teams, and describes three months working together in San Francisco plus a two-week Texas bootcamp. It describes different funding for startups and students.

The page we could read did not expose an application form, a current deadline, a required traction threshold, or the answers to selection FAQs. Search-indexed portal text still contains summer dates, so do not use those as this cohort's schedule. Confirm the live application route and dates with Neo before arranging travel or submitting. Revenue, incorporation and a general-purpose verifier are not established requirements from the page we inspected.

The assessment below is our judgment about making this project understandable and credible to a reviewer, not Neo's published scoring rubric.

## The gaps, in order

| Gap | Evidence in this repo | Work completed here | Remaining evidence |
|---|---|---|---|
| A reviewer cannot try the complete product quickly | Existing replay generation needs gitignored research data; the CLI workflow spans several commands | Offline `mainprise demo` runs the actual selection, estimator and report code; outputs HTML and inspectable inputs | Watch an unfamiliar engineer try it; record a short walkthrough |
| The application story is buried in research and future products | Root README and thesis cover measurement, agent comparisons, trust scores and a separate Lean track | This draft focuses on one customer, one workflow and one decision | Founders confirm that this is the company they want to build |
| No evidence of demand | README explicitly says no customer pilots and no revenue; quoted prices are assumptions | [Pilot brief and interview guide](PILOT_START.md), with concrete evidence to collect | Conversations, a named buyer, access to a real lane and willingness to pay |
| Production outcomes have no human reference yet | Public replay uses a comment-based stand-in; metadata label is unvalidated | Demo labels cannot be confused with observed outcomes; pilot brief specifies human adjudication | A prospective audit with documented coverage, disagreement and uncertainty |
| Human identities remain in derived ledger exports | Reports pool humans, but the previous ledger JSON listed and ranked individual logins | Default ledger pooling; opt-in required for individual ledger/per-PR exports; [security packet](PILOT_SECURITY.md) | Source inputs still contain identities; pilot access and retention controls remain operator duties |
| Founder fit and commitment are hard to assess | Team is two GitHub handles; the Lean contribution is attributed to anirudhs1010 | Team answer below identifies documented contributions and leaves unknowns explicit | Co-founder's name/background, roles, working history, track and SF availability |
| Repeatability needs an independent entry point | No workflow existed in the inspected tree; earlier test counts are historical results | Python CI with Lean, onboarding tests and a wheel-installed demo smoke test | 22 December run at 18d0a95: 880 passed, none skipped, on each of Python 3.12 and 3.13; the wheel demo passed on 3.11. Confirm the latest run before sharing. |

## One sentence

Mainprise helps engineering teams measure how often AI-approved pull requests turn out to fail, using a verifiable random sample and human audits.

## What are you building?

We are building an independent measurement layer for teams that let AI approve code without human review. Mainprise selects a random sample of the changes those lanes merge, records audit outcomes, and reports escaped failures per 1,000 lane PRs with uncertainty. A reviewer can reproduce the sample from the committed configuration and revealed seed. It runs beside the existing approver and does not approve or merge code. We have a working research prototype and public-data replays. The next milestone is a prospective pilot on a real approval lane, with engineers validating the outcomes.

## Who needs it, and what decision does it improve?

Our initial customer hypothesis is an engineering leader whose team already merges substantial volumes of agent-written code through an AI approval lane. The existing thesis targets teams with 5,000 or more agent PRs a quarter; that threshold is a prospecting hypothesis, not validated demand. The leader needs to decide whether to expand, restrict or investigate that lane. A count of approvals does not measure what escaped. Mainprise adds an audit trail and an estimate with uncertainty; at modest volumes it can expose large problems, not resolve tiny differences or promise that a lane meets an error budget.

## What have you built and learned?

The prototype has a GitHub metadata fetcher, approval ledger, commit-reveal holdout, outcome-label pipeline and recurring Markdown report. The new offline demo also produces a browser-readable result, an unfilled audit queue, raw inputs and reproducible tampering failures. It runs without GitHub credentials or private research caches.

Our existing public-data replay used 1,368 merged agent PRs, designated 131 and found nine stand-in audit escapes: 68.7 per 1,000 lane PRs, with a 95% interval of 31.9–126.4. That was a simulated lane, not a customer's AI approver, and its verdicts were not human audits. The replay demonstrates mechanics, not a production escape rate.

Earlier benchmark research found that runs claiming completion and passing their own tests still failed hidden tests 44.6% of the time across 7,809 runs on one benchmark. This motivates checking outcomes independently; it is not a production failure estimate or evidence that Mainprise improves quality. Sources and limitations are in [RESULTS](../research/RESULTS.md) and the [root README](../README.md).

We also learned what not to claim: our public replays did not support tight error-budget assurances at small holdout shares, and pooling organisations did not give earlier drift warnings. We therefore propose selling measurement with uncertainty, not assurances or a network advantage.

## Why this team?

The repository documents two technical founders, GitHub `raj200501` and `anirudhs1010`, who built the research and prototype. It attributes the source-derived Lean verification track to `anirudhs1010` (Anirudh). That work shows experience making machine-checkable claims and exposing a system's trust boundary. It is a separate research track, not proof that Mainprise verifies arbitrary code or knows a production defect rate.

Before submitting, replace the handles with names and add each founder's specific contribution to the Mainprise product, strongest relevant achievement, how long you have worked together and why you want to build this company. Anirudh's UIUC Mathematics and Computer Science background can be included once current enrollment or graduation status is confirmed. Do not infer the co-founder's biography from their username.

## What is different?

We propose to remain independent of the code generator and approver. The auditable sample and post-merge outcomes are the core product. The statistical methods are established; the potential advantage is execution, customer trust and integration into a recurring review decision. We have not established an exclusive technical moat. Existing vendors or a buyer's own engineers can build sampling. We need to show that teams prefer our measurement and will pay for it.

Keep competitor assertions tied to dated primary sources in the [landscape research](../research/landscape/). Do not claim that nobody else does this or that a vendor's reviewer favors its own agent; the repo does not establish either.

## Traction and business model

We have no customers, customer pilots or revenue. The working prototype and research results are technical progress, not commercial traction. Our proposed 60-day paid pilot is $10,000–15,000, followed by a subscription; pricing and purchase intent are unvalidated. The buyer supplies engineering audit time, which must be measured and included in the economics. No waitlist, partner, deployment or paid commitment should be added until it exists.

## What would you do during the residency?

1. First month: speak with qualified engineering leaders; observe their existing approval workflow; secure one real lane and a named audit owner; freeze a prospective protocol and install read-only inside the buyer's environment.
2. Second month: execute the audit, document label disagreement and missing outcomes, and deliver a report whose sample can be independently re-derived. Measure engineer time and whether the result changes an actual review decision.
3. Third month: test a paid continuation and repeat the workflow with another team. Decide whether the volume, cost and demand justify continuing. Broader agent-comparison experiments remain later work until this first workflow earns demand.

These are proposed milestones, not customer commitments. Existing research kill criteria and deadlines remain in [FINAL_THESIS](../research/thesis/FINAL_THESIS.md); this draft does not revise them.

## Why Neo?

We want to use three months of working alongside technical founders and mentors to turn a working measurement system into a product that engineering teams use repeatedly. Our most useful introductions would be leaders operating real AI approval lanes and founders who have sold developer tools. The residency would help us test the buyer, install and recurring decision together; additional benchmark studies alone would not answer those questions.

## 60-second demo script

“Teams are starting to let AI approve code without a human. But an approval does not tell the engineering leader how many bad changes got through. Mainprise measures that gap. This is our synthetic demo, so these numbers are not customer results. We take PR review metadata, identify the approval lane, and select a reproducible random sample for audit. The report shows escaped failures per thousand lane PRs and an interval, rather than a single reassuring score. Here are the inputs and revealed seed. The intact sample verifies; changing a designation or dropping a PR fails the check. We have built the measurement workflow. The next test is whether a real team can run these audits at a reasonable cost and use the result to make a better review decision.”

## Before submitting

- Confirm startup versus student-team eligibility, current application route and exact residency dates.
- Confirm both founders' names, roles, track, availability in SF, other commitments and current company/funding status.
- Resolve the funding plan explicitly: the existing thesis defers a seed discussion until the March decision memo. Preparing a residency application does not waive that plan or accept Neo's terms.
- Run the demo and CI; record a walkthrough that retains the synthetic-data disclosure.
- Decide how a reviewer will access the demo. The repository is private; a GitHub link alone will not work for an uninvited reviewer. Share only selected material with appropriate access.
- Use actual customer evidence if it arrives; otherwise keep the explicit zero-traction statement.
- Adapt these answers to the live form's wording and limits. No application has been submitted.

Apply with an honest early-stage project once the form and founder facts are confirmed. Customer traction would strengthen it; do not represent our suggested milestones as Neo's prerequisites.

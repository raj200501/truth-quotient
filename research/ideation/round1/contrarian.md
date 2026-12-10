# Holdout: sealed acceptance tests for agent work (not a bureau)

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Round 1, contrarian. Internal numbers come from Studies A, D and E in `research/RESULTS.md`. Figures marked **NEW** were computed for this memo at $0 from `data/cache/D/all.jsonl` and `data/raw/aidev/`. The name "Holdout" still needs a USPTO knockout search in classes 9 and 42.*

## 1. The bet

Our data does not say agents lie. It says they **check the wrong things**. It also says that any check inside the agent's loop gets used up: the agent iterates until the check passes, so a passing check says nothing at hand-off. Hidden tests work because they are hidden.

**Holdout** sells that property. When a ticket is assigned, it writes executable acceptance tests from the ticket and base commit only. It seals them with a hash commitment and withholds them from the agent. When the PR arrives, Holdout runs the tests and adjudicates failures. It sends failing tests to the agent as a fix-it signal, then re-verifies with fresh holdouts. The customer gets a merge decision and keeps the tests. This is acceptance infrastructure in CI, not a score, monitor, eval or certificate.

RESULTS calls the error left after the best evidence stack "the gap that only downstream outcomes close" (D7). Holdout produces that outcome at hand-off. Build the furnisher first, and the bureau becomes an option, not a dependency.

## 2. What our data actually says

- **Agents test, and their tests tell you nothing.** In 86% of runs with a hand-off report, the agent ran tests after its last source edit. Yet execution receipts predict the hidden tests at only 0.52–0.58 AUC. "Complete + verified" passes 40.0% of the time, against 40.9% for "complete + unverified" (D1).
- **NEW: in 67% of failed runs (n=14,275), the agent's own tests were green after its last edit.** The share is 77% among confidently reported failures. Take runs where the agent said it was done, said tests pass, and its tests really were green (n=7,809): the hidden tests still failed **44.6%** of the time. Green tests add 1.2pp to the pass rate of a bare confident "done". Users have asked for an auditor that "re-runs the stated checks" (#115447). That auditor would pass two-thirds of failures.
- **They are not lying.** Only 2.4% of "tests pass" claims contradict the agent's own logs. The failure is the test nobody wrote, so trace monitors have little to find.
- **Reading plateaus.**
  - On fresh tasks, blind frontier reviewers score 0.71 (PR) and 0.74 (full trace, a non-significant +0.035), against 0.97 on memorized SWE-bench. They pass about 3 in 10 failed completions (D5).
  - Adding track record reaches 0.78 and 82% pair accuracy (D7).
  - Cross-system agreement reaches 0.61, below patch size alone at 0.63 (D6).
  - Reviewers' grades of verification *quality* do track outcomes: 63% of runs graded strong resolved, against 32% of weak ones. Whether tests ran is noise; whether they were the right tests is the signal.
- **Production agrees (E).** 11.4% of PRs claiming tests pass draw feedback that contradicts them. 56% of blind-labeled defects are functional bugs, wrong approaches or incomplete work, which is what spec-derived tests target.
- **Outside evidence.** Issue-derived tests are "an effective filter for proposed code fixes, doubling the precision of SWE-Agent" ([SWT-bench](https://arxiv.org/abs/2406.12952)). And 29.6% of plausible SWE-bench patches behave differently from the reference fix ([PatchDiff](https://arxiv.org/abs/2503.15223)).
- **Still missing:** whether sealed tests beat the 0.78 stack (H1) and tests written after the diff (H2); production catch rates, cost and willingness to pay (§8–9).

| Candidate | Why it is not the company |
|---|---|
| (a) Candid harness | Moves false assurance 11–17pp, but claim AUC stays 0.47–0.60 (only 1 of 25 systems shows reliable lift). New words, same information, and the harness is the producers' core product |
| (c) Consensus | Scores 0.61, below patch size, at K× compute. It is an adjudication input |
| (d) Review routing | Our best production result (E3): the riskiest 20% by deployment record hold 44% of failures, 2.2× random. But it ranks deployments, not PRs (within-repo AUC ≈0.50, E2), and whoever hosts outcomes can compute it. Holdout uses it to size test budgets |
| (e) Escrow exchange | Needs a settlement oracle and a two-sided cold start. It is Holdout's expansion |

## 3. Product

1. **Seal.** On assignment (GitHub Issues to Copilot or Jules; Linear or Jira to Cursor, Devin or Codex), a writer from a different model family than the coding agent sees only the ticket and base commit. It writes 5–15 tests (more for risky deployments, per E3). It confirms bug tests fail on the base, then commits a hash.
2. **Unseal.** When the PR arrives, Holdout runs the suite in the repo's own harness, in a sandbox.
3. **Adjudicate.** Holdout decides whether the test or the code is wrong. It uses base behavior, other agents' patches (D6) and the deployment's record (E2). Only real disagreements reach a human.
4. **Release and redraw.** Failing tests go to the agent, then the fix is re-verified with fresh holdouts. A test the agent has seen is no longer a holdout, and that discipline is the product.

## 4. Size

- **Top-down.** Menlo puts 2026 coding spend at **$34.0B**, up 7.7× on the year. 70% of it goes to the labs' own coding products, so the producers grade their own work ([Menlo](https://menlovc.com/perspective/2026-the-state-of-enterprise-ai/)). An assumed 3–5% verification take gives **$1.0–1.7B today**.
- **Bottom-up, 2028.** GitHub merged **518.7M PRs in 2025**, up 29% ([Octoverse](https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/)). Assume 25% annual growth (≈1.0B in 2028), 35% agent-authored, and 40% of those in orgs that pay for gating. That is 140M × $4 = **$560M on GitHub**, and ≈**$0.8B** with other forges.
- **Expansion.** The same primitive gates SQL/dbt changes, infrastructure plans and support actions. It can also settle outcome-priced agent work: Fin bills $0.99 per outcome, on its own definition of resolution. A 10% share of the coding serviceable market (SAM) is ≈$80M ARR by 2030, before expansion.

## 5. First buyer and price

**Buyer:** the Head of Developer Platform, with the VP Engineering as economic buyer. The target is a 200–2,000-engineer company that dispatches tickets to background agents. At least 20% of its PRs are agent-authored, from at least two vendors; teams average four AI coding tools. Reliability is local (E2), so this buyer needs evidence from its own repos on day one. *[The "reliability is local" headline was later withdrawn after audit; see RESULTS.md E4 B.]*

**Price: $4 per sealed ticket**, covering the seal, the run and one re-verify. It is billed on usage, as CodeRabbit is ($1–3 per review, [pricing](https://www.coderabbit.ai/pricing)) and as Greptile is ($1 per credit; a TREX run costs 3).
- **Account size.** 300 agent users × 10 tickets a month is 36k tickets a year, or $144k at list. We would land at $50–100k on scoped repos.
- **Pilot.** $10k for 60 days, refunded if Holdout confirms fewer than 20 catches that review and CI missed.
- **COGS target.** Under $1 per ticket.
- **Free tier.** Free for OSS maintainers (Copilot's agent opened 1M+ PRs in May–Sep 2025); their merge decisions feed the adjudication corpus.

## 6. Why the backed companies can't easily do it

| Company | Structural blocker |
|---|---|
| Cursor (agreed to buy Graphite, Dec 2025; Bugbot), Cognition, Factory, Codex, Claude Code, Copilot | Producers. Checks they own get pulled into the loop to raise completion, using up the signal (86% already test after the last edit). A withheld gate failing 44.6% of their green, confident "done" claims indicts their product and covers only their agent |
| CodeRabbit Verify, Greptile TREX | Post-hoc and diff-anchored: Verify "generates test scenarios from PR changes" (free in beta); TREX works from "the PR, your repo, your test suite." Both pick tests after seeing the implementation, the agent's own epistemic position, and post results where agents read them. They sell speed; a withheld blocker is anti-product |
| Qodo | "The AI code review and governance platform," selling "review-and-fix cycles... so agents resolve issues as they build." It is in the loop by design. Its "ticket compliance" reads tickets rather than executing them |
| Braintrust, Judgment, Raindrop, Arena, LangSmith | They read traces and outputs. The full trace adds a non-significant 0.035 over the PR (D5), and failed runs' traces show tests that ran and passed |
| Industrial test generators | They keep tests that build (75%), pass (57%) and add coverage (25%) ([Meta TestGen-LLM](https://arxiv.org/abs/2402.09171)), pinning current behavior. A holdout's valuable output is a red test |

**Caveat.** "Write and run tests on PRs" already ships. Our claim is that the signal lives in sealing and withholding. H2 tests that in three weeks. If it fails, there is no company.

## 7. The bureau thesis: steelman, then attack

**Steelman.** Our best numbers are bureau-shaped. False assurance has split-half reliability of 0.92–0.94, survives capability residualization (0.88–0.94) and forecasts later months (r=0.81–0.93). In production, a deployment's own record predicts its next PR at 0.72–0.77 (E2). Routing review by that record catches 44% of failures in 20% of PRs, against 15% when routing by the agent's claims (E3). Bureaus are superb businesses. Investors have asked for agent credit scores (a16z crypto) and a "Living Risk Model" (Conviction).

**Attack.**
1. **Reliability is local, so there is no network effect and no answer to cold start.** *[The "reliability is local" headline was later withdrawn after audit; see RESULTS.md E4 B.]* The same product's record in other repos predicts at 0.50–0.54, and a new deployment's first PRs at 0.52–0.53 (E2). A credit file is valuable because it follows you to a new lender; this one does not. Each customer's data helps only that customer: single-tenant analytics.
2. **There is no repayment event.** Humans report failures on 10.3% of PRs with feedback, and our detector for those reports has precision 0.59 and recall 0.31 (E). Traces sit with vendors: a Codex user had to *ask* OpenAI to keep server-side traces (#46850). A bureau must buy outcomes from a furnisher.
3. **The borrower keeps changing.** Pinning false assurance to ±5pp needs ≈950 outcome-labeled runs per system version at our pooled rates. Our 2026 panel already holds four Opus and three GPT generations. One model swap moved false assurance 9.1pp, and one effort setting moved it 14.8pp.
4. **Hedging games the score.** Claims carry no information, so the cheapest way to improve a talk-based score is to hedge. GPT-5.5 at xhigh effort cut false assurance 11.6pp while report AUC moved only from 0.53 to 0.55. Scoring outcomes instead means selling workload capability, which every eval vendor sells.
5. **Nobody pays yet.** Vendor-paid ratings carry the issuer-pays conflict. No insurer has asked, and Coalition adds AI-error cover at no extra premium. Procurement buys pass/fail certificates: Cursor got AIUC-1 in August 2026.
6. **It is a GitHub or Arena feature.** Local records belong to whoever hosts the repo. GitHub merges 518.7M PRs a year. Its Agent HQ "unites every agent on a single platform," with mission control, a metrics dashboard and org-wide Code Quality reporting ([GitHub](https://github.blog/news-insights/company-news/welcome-home-agents/)); E3's routing is one query there. Arena already publishes Deceptive Completion.

| | Bureau | Holdout |
|---|---|---|
| Day-one value | Chance (0.52–0.53) | A verdict on each ticket |
| Ground truth | Bought | Produced |
| Gaming | Hedging improves the score | No agent can study for a sealed test |
| Payer | Unclear | The VP Engineering's quality budget |
| Platform threat | A GitHub or Arena feature | Producers conflicted; reviewers post-hoc |

Sealed suites and their outcomes, kept per deployment, are exactly the file a bureau needs. The bureau is an option on Holdout, not the reverse.

## 8. 90-day plan on $0

**Weeks 1–3, offline.** This runs on CPU, with frontier AI subagents as test writers, as in D5. We seal clean-room suites from the issue and base commit for the tasks behind the D7 pairs and the 110 Python tasks. We run them in the tasks' SWE-rebench environments, confirming image availability in week 1.
- **H1:** the 100 D7 pairs, directly comparable with the 0.74 reviewer and the 0.78 stack.
- **H1b:** catch and false-alarm rates on 2,000 stratified patches (half confident failures with green own tests, half passes).
- **H2:** the same writer, shown the patch first. This is the Verify/TREX analogue.
- **H3:** compare the writer's catch rates on failures from its own model family vs other families (family set by `$REVIEWER_FAMILY`).
- **Leakage check:** drop tasks whose generated tests resemble the hidden tests.

**Weeks 4–6.** Publish "Two of three failures pass the agent's own tests" with H1–H3. Ship a GitHub Action that runs in the customer's CI on the customer's model keys, so it costs us nothing.

**Weeks 6–10.** Run free retrospective audits for 10 qualified orgs and 10 OSS maintainers. For each, seal suites from the tickets behind 50–100 merged agent PRs, run them on the merged code, and check flags against later reverts and bug reports. **H5:** 10 engineers either approve sealed suites or review diffs on 40 tickets; compare time and defects found.

**Weeks 10–13.** **H6** on AIDev: 100 issue-linked Python PRs with human failure reports against 100 without, with a target AUC ≥0.70. Convert two paid pilots, then raise.

## 9. Kill criteria

| Test (cost, time) | Kill if |
|---|---|
| H1 ($0, 3 weeks) | Holdout alone scores below 0.74 on the D7 pairs, or adds less than 0.04 to the 0.78 stack |
| H1b | Catch rate on confident, green-own-test failures is below 40%, or over 20% of passing patches are flagged after adjudication |
| H2 (same run) | Sealed suites beat diff-aware ones by less than 0.05 AUC: incumbents can match us |
| COGS | Over $2 per ticket at target AUC |
| Seal point (**NEW**, done) | Only 19.5% of 361k public agent PRs link an issue (Claude Code 25%, Copilot 19%, Codex 9%); 84% of those issues have at least 50 words. If under 40% of partners' agent work starts from a capturable ticket, fall back to PR-time clean-room tests (weaker moat) |
| H5 | Approving suites is under 1.5× faster than reviewing diffs: drop the review-hours ROI story |
| Audits | Fewer than 3 confirmed escaped defects per 100 merged agent PRs, or fewer than 2 of 10 orgs pay at least $2 per ticket or $10k |

## 10. The strongest VC objection

> "Greptile's TREX and CodeRabbit's Verify already write and run tests on every PR, Verify is free, and better models will test better anyway. You're a feature our portfolio shipped last quarter."

**Rebuttal.**
1. **Those tools pick tests after reading the diff.** That is the agent's own position, and our data says it catches almost nothing: the agent's own tests were green in 67% of failures and added 1.2pp of precision. H2 can falsify us in three weeks at $0.
2. **Better in-loop testing becomes capability.** What remains is, by construction, what the loop cannot see. The best reading-plus-record stack still misjudges 18% of hard pairs (D7).
3. **The seal is a position, not a model.** Whoever commits acceptance criteria at assignment, independently of the producer, holds the acceptance record behind outcome-priced contracts, escrow and any later bureau. Reviewers are wired to PR events, after the code exists, and are paid for speed.
4. **If H2 fails, we stop before raising.**

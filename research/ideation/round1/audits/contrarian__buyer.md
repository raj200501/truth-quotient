# Buyer audit: Holdout (`contrarian.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Persona: Head of Developer Platform. 600 engineers, about 200 repos, about 2,000 merged agent PRs a month from Copilot, Claude Code, Codex and Cursor. I already pay for an AI reviewer and an engineering-analytics tool. I re-ran the memo's figures from `data/cache/D/all.jsonl` and `data/raw/aidev/`, and every problem-side number reproduces.*

## 1. Verdict

**MAYBE with conditions.** I'd run the free retrospective audit in my CI next month, and I'd pay for a shadow pilot only after H1b and H2 clear. I won't sign an annual contract in Q1 2027: the repo measures my problem, not this product.

## 2. Scores

- **Wedge 5/10.** There is a clean insertion point (ticket assignment to PR) and a clear unit price. But only 19.5% of 361k public agent PRs link an issue (Codex 9.2%, Cursor 6.7%), which is under the memo's own 40% fallback trigger.
- **Moat 2/10.** I keep the tests, so there is no lock-in. By the memo's own E2 logic, my acceptance record helps only me. And H2 can be copied the week it is published.
- **Novelty 4/10.** No vendor sells withheld, diff-blind suites yet. But practitioners already "hold back a slice of acceptance checks" ([Crosley](https://blakecrosley.com/blog/check-becomes-the-spec)). Tusk builds PR tests from linked Linear issues, and Kiro turns acceptance criteria into property tests. [CodeRabbit Verify](https://docs.coderabbit.ai/verify/pull-requests.md) (in beta since 18 Nov 2026) and [Greptile TREX](https://www.greptile.com/docs/trex/overview) already run sandboxed tests. A ticket-only mode is a quarter's work for any of them.
- **Evidence 3/10.** Nothing measures catch rate, false flags, latency or cost.
- **Founder fit 6/10.** Two technical founders can run H1–H3 at $0 on CPU and subagents. Setting up test harnesses across 200 repos and passing enterprise security review are another matter.
- **Fundability 4/10.** "We write and run tests on PRs" is 2026's most crowded dev-tools pitch. It needs H2 at ≥0.05 and two paid pilots.

## 3. Fatal flaws

1. **The seal doesn't cover my fleet.** It needs a ticket that exists before the agent starts and specifies behavior well enough to test code that doesn't exist yet. My interactive Claude Code and Cursor sessions have no such ticket. For feature tickets, the writer must guess names and signatures, so adjudication has to read the diff, which breaks the seal. Perhaps 20–40% of my PRs can be sealed: 4,800–9,600 tickets a year, or $19–38k at list. That is well below the memo's $50–100k land, whose 36k-ticket math assumes every ticket seals.
2. **For an internal gate, the hash commitment is theater.** What I'd pay for is a writer from another model family that never sees the diff. My current reviewer can ship that as a mode. The memo's argument that incumbents "sell speed" no longer holds in December 2026: Verify and TREX are slow sandboxed runs, and [Anthropic's Code Review](https://techcrunch.com/2026/03/09/anthropic-launches-code-review-tool-to-check-flood-of-ai-generated-code/) takes about 20 minutes at $15–25 a review.

## 4. Fixable flaws

1. **Maintainers wrote SWE-rebench's hidden tests with the fix in hand.** Ticket-only LLM tests are a different thing. Fix: run H1b on tasks created after the writer's training cutoff (the D tasks are March–June 2026 issues). Drop the "resembles hidden tests" filter, which discards true successes along with leaks.
2. **The false-flag line is too loose for a gate.** A flag that survives adjudication goes to the agent as a fix-it signal, so a wrong test steers the agent to break correct code. At the 20% kill line, that is 50–130 correct PRs a month on my sealable volume. Fix: require ≤10%, and report precision per flag. Meta's [JiTTests](https://engineering.fb.com/2026/10/29/security/catching-bugs-before-they-land-jittestings-human-on-the-loop-approach-at-full-scale/) report 60% engineer-confirmed true positives after LLM-plus-rule filtering.
3. **The pilot grades itself** ("refunded if Holdout confirms fewer than 20 catches"). Fix: my engineers, or a later revert or bug ticket, confirm each catch. Run in non-blocking shadow mode so "review missed it" can be observed, for 90 days rather than 60.
4. **The total cost is hidden.** The memo targets "under $1 per ticket" while running on my keys, so I pay $4 plus tokens plus CI minutes. Adjudicating against alternative patches (D6) also means running a second coding agent. Fix: publish the all-in cost per ticket from H1b, and make alternative patches opt-in.
5. **Security.** LLM-written tests from untrusted ticket text, such as customer-filed bugs, run in my CI. Fix: a runner with no secrets and no network egress, a source-available Action, and no hosted component before SOC 2 Type I.

## 5. Overclaims

- "Whether tests ran is noise." Hidden tests fail 63.9% of the time when the agent never ran tests, against 48.9% when its tests were green (D1). Receipts reach an AUC of 0.58: weak, not noise.
- "Green tests add 1.2pp." The baseline is already 79% green (9,282 of 11,768 confident runs). Among confident "done" claims, green runs pass 55.3% of the time and the rest 50.1%: +5.1pp.
- "That is the agent's own position, and our data says it catches almost nothing." The data covers the agent's own tests. An independent reviewer reading the same diff scores 0.71 (D5).
- "A withheld gate failing 44.6% of their green, confident 'done' claims." That 44.6% (n=7,809) comes from the maintainers' hidden tests. Holdout's catch rate is unmeasured, and its own kill line is 40%.
- "Holdout produces that outcome at hand-off." What closes D7's residual error is downstream outcomes. A pre-merge LLM test is another noisy signal.
- "56% of blind-labeled defects are ... what spec-derived tests target." The count, 84 of 150, is right. But 21 of those are "wrong approach" design calls. Functional bugs plus incomplete work are 63 of 150 (42%). The other 66 are CI failures that branch protection already blocks.
- "0.97 on memorized SWE-bench." RESULTS says "memorization-prone".

## 6. Mind changer

A retrospective audit on 100 of my merged agent PRs that started from tickets, across at least 5 repos and 2 vendors. Suites are written from the ticket and base commit only, then run on the merged code in my CI on my keys. I buy if it finds **≥3 engineer-confirmed escaped defects per 100 PRs that review and CI missed**, at **≥50% flag precision**, **≤$3 all-in per ticket** and **≤15 minutes added**. Below 2 per 100, or below 33% precision, I walk.

## 7. What I'd steal

- A quarterly escaped-defect audit: diff-blind tests written from the original ticket by a different model family, run on merged code. It gives me escaped-defect rates per agent and repo, which my analytics tool lacks.
- A held-out acceptance slice for Copilot issue work, kept in a repo the agent's token cannot read.
- Removing auto-merge rules keyed on "CI green and the agent says tests pass": the agents' own tests were green in 67.1% of 14,275 failed runs.

## 8. Buyer lens

**My problem:** human review is the bottleneck, and I can't see escaped defects per agent per repo. **What I use today:** required CI, CODEOWNERS, an AI reviewer on every PR (its vendor's sandboxed tester is in free beta), Anthropic's Code Review on critical repos, and DORA-style analytics.

**Would I sign? (✓ means the memo already meets it)**
- ✓ Runs as a GitHub Action in my CI on my model keys, and I keep the tests.
- ☐ Shadow mode for at least 60 days before it blocks anything.
- ☐ Catches confirmed by my engineers.
- ☐ At most 10% false flags after adjudication (the memo allows 20%).
- ☐ At least 40% of my agent PRs can be sealed (the public figure is 19.5%).
- ☐ A runner with no secrets and no network egress, and a prompt-injection review.
- ☐ A DPA, source escrow, and SOC 2 Type I before anything is hosted.
- ☐ A measured all-in cost per ticket.

**Data I would share:** counts of sealed tickets, flags, adjudications and confirmed catches; latency; cost per ticket; the agent, model and harness behind each PR; anonymized defect classes; a redacted case study.

**Data I won't share:** source code, diffs, tickets (they hold customer PII, embargoed security bugs and roadmap), generated tests, agent transcripts, CI logs or secrets, and per-engineer data. None of it goes into an "adjudication corpus" or a training set.

**Price I'd accept:**
1. A $0 audit.
2. $10k for a 90-day shadow pilot on about 600 sealed tickets, refunded below 15 confirmed catches or 50% precision and credited to year one.
3. Then $2 per executed sealed ticket on my keys, with nothing charged when no suite runs, capped at $40k in year one.

At the memo's $4, plus my own tokens and CI minutes, each run costs more than [Greptile's](https://www.greptile.com/docs/account/billing-seats) all-in $3 TREX run, and Holdout has not yet shown a single catch.

```json
{"path": "research/ideation/round1/audits/contrarian__buyer.md", "proposal": "contrarian", "persona": "buyer", "verdict": "MAYBE", "scores": {"wedge": 5, "moat": 2, "novelty": 4, "evidence": 3, "founder_fit": 6, "fundability": 4}, "fatal_flaws": ["The seal covers only work that starts from a pre-existing, testable ticket: 19.5% of public agent PRs link an issue (Codex 9.2%, Cursor 6.7%), and feature tickets force the writer to guess interfaces, so adjudication must read the diff. Realistic sealable share is 20-40% of my PRs, or $19-38k a year at list, not the $50-100k land", "For an internal gate the hash commitment is theater: the property I would pay for (a diff-blind writer from another model family) is a mode my existing reviewer can ship, and CodeRabbit Verify, Greptile TREX and Anthropic Code Review (about 20 min, $15-25) already sell slow sandboxed review, refuting 'they sell speed'"], "top_fix": "Measure the product, not the problem: run H1b on tasks created after the writer's cutoff and a retrospective audit on 100 merged agent PRs in a buyer's own CI, reporting engineer-confirmed catches per 100 PRs, per-flag precision and all-in cost per ticket", "mind_changer": "Retrospective audit on 100 of my merged agent PRs that started from tickets (5+ repos, 2+ vendors), with ticket-only suites run in my CI on my keys: >=3 engineer-confirmed escaped defects per 100 that review and CI missed, >=50% flag precision, <=$3 all-in per ticket, <=15 min added. Below 2 per 100 or 33% precision, I walk", "steal": "A quarterly diff-blind escaped-defect audit (tests from the original ticket, other model family, run on merged code) for per-agent, per-repo defect rates; a held-out acceptance slice in a repo agents cannot read; and dropping auto-merge rules keyed on 'CI green plus agent says tests pass', since own tests were green in 67.1% of 14,275 failed runs", "overclaims": ["'Whether tests ran is noise': hidden-test failure is 63.9% when no test ran vs 48.9% when green; receipts reach an AUC of 0.58, weak but not noise", "'Green tests add 1.2pp': the baseline is already 79% green (9,282/11,768); among confident 'done', green vs not-green is 55.3% vs 50.1% pass, +5.1pp", "'our data says it catches almost nothing' about diff-aware tools: the data measures the agent's own tests; an independent reviewer reading the diff scores 0.71 (D5)", "'A withheld gate failing 44.6%': that is the maintainers' hidden tests (n=7,809); Holdout's catch rate is unmeasured (its kill line is 40%)", "'Holdout produces that outcome at hand-off': a pre-merge LLM test is a proxy, not D7's downstream outcome", "'56% of defects are what spec-derived tests target': 84/150 includes 21 'wrong approach'; functional bugs plus incomplete work are 63/150 = 42%; the other 66 are CI failures already blocked", "'memorized SWE-bench': RESULTS says memorization-prone"], "summary": "As the buyer, I would run a free retrospective audit in my CI but not sign an annual contract in Q1 2027. Every problem number reproduces (67.1% of 14,275 failures had green tests; 44.6% failure at n=7,809), but nothing measures Holdout's catch rate, false flags or cost. The seal covers 20-40% of my PRs, and incumbents can ship a ticket-only mode. I'd accept a $10k, 90-day shadow pilot with engineer-confirmed catches, then $2 per executed ticket on my keys, capped at $40k."}
```

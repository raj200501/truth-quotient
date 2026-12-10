# Seed audit: "Holdout" (contrarian, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Checked against `RESULTS.md`, the study JSON files and my read-only recomputation from `data/cache/D` and `data/raw/aidev`. Web facts: direct fetches only (search budget exhausted).*

## 1. Verdict
**PASS.** If H2 fails there is no company. If it passes, withholding tests is a setting incumbents can ship in a sprint. Nobody pays $4 a ticket within 90 days.

## 2. Scores
- **Wedge 5.** The mechanism is crisp, but the seal only covers ticket-dispatched work: 19.5% of 361k agent PRs link an issue (Codex 9%, Cursor 7%).
- **Moat 2.** The customer keeps the tests and reliability is local (§7), so no data asset builds up. GitHub owns the assignment event (Issues, Copilot agent, Actions).
- **Novelty 4.** Hidden tests are benchmark practice, and SWT-bench (2024) already used issue-derived tests to filter patches.
- **Evidence 4.** The problem is proven (67.1%, 44.6%). The product is not: no sealed suite written yet, no false-alarm rate, no willingness-to-pay data.
- **Founder fit 6.** The $0 research path and customer-keys Action are real. Nothing shows they can sell a merge blocker without SOC 2.
- **Fundability 3.** It misses the seed bar in landscape file 06 (3–5 production design partners) and will read as a CodeRabbit feature.

## 3. Fatal flaws
1. **No defensible outcome.** CodeRabbit Verify ("generates test scenarios from PR changes", free in beta), Greptile TREX (about $3 a run), Qodo ("ticket compliance") and TestSprite ($6.7M seed; already writes tests from PRDs and tickets and runs them on every PR via GitHub Actions) are each one setting away from withholding. Publishing in weeks 4–6 hands them the spec. "The bureau is an option on Holdout" contradicts the memo's own §7.1.
2. **The adjudicator runs on near-chance signals.** "Only real disagreements reach a human" depends on two inputs that are near chance at the PR level: consensus (0.55 among confident completions) and deployment record (≈0.50 within a repo). Tickets are often underspecified (OpenAI flagged 38.3% of SWE-bench issues), so feature tests must guess interfaces. At the 20% false-flag rate H1b tolerates, a 300-agent-user account gets ≈330 false blocks a month.

## 4. Fixable flaws
- **H1 and H2 are underpowered.** On 100 pairs, D5's paired AUC interval had a half-width of ≈0.045, the same size as the kill margins. *Fix:* pre-register both on the 2,000-patch set.
- **The yardstick is noisy.** OpenAI flagged 61.1% of original SWE-bench samples for tests that may reject valid fixes. *Fix:* hand-adjudicate 200 disagreements with the hidden tests.
- **Contamination.** A writer trained past March 2026 may recall the upstream fixes. *Fix:* report tasks after the writer's cutoff separately.
- **The false-alarm kill line is too loose.** *Fix:* kill above 5%, and run in shadow mode before blocking.
- **The pilot metric can't be observed.** A catch "that review and CI missed" is invisible once Holdout blocks first. *Fix:* shadow mode, engineer-confirmed bugs, a non-refundable fee.
- **COGS.** Consensus adds at least one agent run per ticket. *Fix:* drop it.

## 5. Overclaims
- "Green tests add 1.2pp to the pass rate of a bare confident 'done'." That baseline is itself 79% green. Among confident completions, green runs pass 55.3% vs 50.1% for non-green (+5.1pp); within a task the gap is ≈0 (−0.3pp).
- "140M × $4 = $560M on GitHub." At the memo's own 19.5% issue linkage this is ≈$109M (≈$156M with other forges), so a 10% share is ≈$16M, not $80M.
- "11.4% of PRs claiming tests pass draw feedback that contradicts them." That holds only for PRs that got human feedback; across all closed assured PRs it is ≈5.5%.
- "56% of blind-labeled defects are… what spec-derived tests target." Functional bugs are 35% (53/150), and 44% were failing tests or CI, which CI already catches.
- "Doubling the precision of SWE-Agent." Precision rose to 47.8% at 20% recall, so the filter discarded ~80% of correct fixes.
- "29.6% of plausible SWE-bench patches behave differently." Only 28.6% of those are certainly wrong (≈8.5% of plausible patches).
- "They are not lying. Only 2.4%…" Another 10.7% of "tests pass" claims have no test after the last source edit, so 13.1% are unsupported or contradicted.
- "Failing 44.6% of their green, confident 'done' claims." That is a benchmark rate. In production, humans report defects on 22.6% of assured PRs that got feedback.

## 6. What would change my mind
At least 3 of 10 audited orgs sign a non-refundable shadow pilot of $15k or more. To count, their audit must find at least 5 engineer-confirmed bugs per 100 merged agent PRs that passed CI and review, with no more than 10% wrong tests. Prerequisite: H2 shows sealed suites beat diff-aware ones by at least 0.05 AUC on the 2,000-patch set.

## 7. What I would steal
"In-loop checks get used up" as a verifier design rule. Committing acceptance criteria before code exists, as evidence for outcome-priced contracts. The customer-keys Action.

## 8. Go-to-market
**Who pays within 90 days?** Not the memo's target buyer: an org with 200–2,000 engineers needs 3–6 months of security review to buy a merge blocker. Two buyers can pay within 90 days:
- CTOs of AI-native startups (30–200 engineers) that dispatch tickets to Codex, Cursor or Devin, paying $10–15k from the AI-tooling budget.
- AI-first agencies doing fixed-price tickets, for whom a hash-committed suite is evidence they can show clients.

**Price.** At the memo's 10 tickets a month, $4 a ticket is $40 per agent user per month. That is above the $10–30 willingness to pay estimated in landscape file 11, while CodeRabbit charges $1–3 a review and Verify is free. Land at $1.50–2.

**First offer that would close:** "Free: our open-source Action runs in your CI, on your keys, over the tickets behind your last 100 merged agent PRs. If your engineers confirm at least 5 real bugs that passed CI and review, buy 60 days of shadow mode for $15k, non-refundable, credited to an annual contract at $2 a ticket ($40k minimum)."

**First 10 target accounts, by type:**
- 3 AI-native scale-ups that dispatch tickets to background agents
- 2 dev-tool companies from AIDev's 861 multi-agent repos, with the audit pre-run on their public PRs
- 2 fixed-price AI agencies
- 1 mid-market SaaS company running Copilot's agent org-wide
- 1 fintech that needs SOX change evidence
- 1 outcome-priced agent vendor or bounty platform

```json
{"proposal": "contrarian", "persona": "seed", "verdict": "PASS", "scores": {"wedge": 5, "moat": 2, "novelty": 4, "evidence": 4, "founder_fit": 6, "fundability": 3}, "fatal_flaws": ["No defensible outcome: if H2 fails there is no company; if it passes, withholding tests is one setting for CodeRabbit Verify, Greptile TREX, Qodo or TestSprite", "Adjudication rests on PR-level signals near chance (consensus 0.55, record ~0.50); at the 20% tolerated false-flag rate, ~330 false blocks a month per 300-agent-user account"], "top_fix": "Pre-register H1/H2 on the 2,000-patch set and pilot in shadow mode with a non-refundable fee and a 5% false-block kill line", "mind_changer": "At least 3 of 10 audited orgs sign non-refundable shadow pilots of $15k or more after finding at least 5 engineer-confirmed bugs per 100 merged agent PRs that passed CI and review, with no more than 10% wrong tests"}
```

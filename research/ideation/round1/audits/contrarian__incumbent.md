# Incumbent audit: Holdout (`contrarian.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09. D/E numbers recomputed from repo data; competitor facts from vendor pages and changelogs.*

## 1. Verdict
**PASS.** A positive H2 only hands incumbents a spec:
- CodeRabbit already covers both ends. Issue Planner writes pre-code success criteria from Linear, Jira, GitHub and GitLab tickets. Verify runs sandboxed PR tests (free in beta). A pre-merge check gates PRs on linked-issue requirements.
- GitHub already validates Claude and Codex PRs by default.
- The plan omits the one role nobody can copy: settling outcome-priced work.

## 2. Scores
- **Wedge 4.** The unit and buyer are clear. But the differentiator is a setting, and only 17.4% of public agent PRs link an issue that existed before the PR (my recount).
- **Moat 2.** It runs on customer keys, and the customer keeps the tests.
- **Novelty 3.** SWT-bench, Google's BRT Agent, Kiro's spec-derived tests and lab RL hidden tests all exist. Withholding is a flag.
- **Evidence 4.** The problem numbers reproduce exactly (67.1%, 44.6%, 86.3%, 19.5%). The mechanism itself has never run.
- **Founder fit 5.** H1/H2 cost $0. Sandboxing customers' CI and enterprise sales do not.
- **Fundability 3.** "That's a CodeRabbit feature" ends the meeting.

## 3. Fatal flaws
1. **Writing tests without the diff is a configuration, not a position.** At PR time, any reviewer can write tests from the ticket and base commit without opening the diff. That is the seal's exact input, as the memo's fallback concedes. The hash adds only third-party verifiability, which no buyer in the plan pays for.
2. **Producers and ticket hosts own the seal point.**
   - About 83% of public agent PRs link no pre-existing issue. Their task is typically a prompt that only the producer sees.
   - Where tickets exist, the hosts now dispatch agents themselves: Linear's own coding agent, Rovo Dev from Jira, and Copilot's assignment snapshot.

## 4. Fixable flaws
- **H2 is a strawman.** Add three arms: Verify as shipped, a diff-blind writer at PR time, and the producer's own clean-room tests (as in SWT-bench). If sealing doesn't beat all three, drop the moat claim.
- **The ground truth encodes the fix's interfaces.**
  - Green, confident runs fail 51.6% of the time without an interface spec and 28.5% with one.
  - OpenAI's audit found at least 59.4% of hard SWE-bench Verified problems had tests that rejected correct work.
  - Fix: strip the specs, report the catch rate at no more than 10% false blocks, and validate on reverts.
- **Price competes with free.** Verify is free in beta, and a TREX run costs $3. Charge per adjudicated catch.
- **The TAM ignores the memo's own ticket rate.** 140M × 17.4% × $4 ≈ $97M, not $560M.

## 5. Overclaims
- "11.4% of PRs claiming tests pass draw feedback that contradicts them" → It is 11.4% of assured PRs that drew feedback, and at least 5.5% of all assured PRs.
- "doubling the precision of SWE-Agent" → SWE-Agent wrote those tests itself, and precision reached 47.8% at only 20% recall.
- "29.6%… behave differently" → Only 28.6% of those patches were certainly wrong, about 8.5% of plausible patches.
- "Whether tests ran is noise" → Never-run runs fail 63.9% of the time vs 48.9% for green runs (AUC 0.58).
- "They are not lying" → Beyond the 2.4% contradicted, another 10.7% of "tests pass" claims have no test run after the last edit.
- "56%… what spec-derived tests target" → Only 42% is testable: "wrong approach" isn't, and 44% are CI failures that CI already gates.
- "Hidden tests work because they are hidden" → The hidden tests were written with the reference fix, not blind.

## 6. Mind-changer
A 60-day shadow pilot at 10 orgs already running an AI reviewer:
- at least 2 escapes per 100 merged agent PRs that the reviewer and CI passed, confirmed by a revert or bug report;
- no more than 5% of clean PRs blocked;
- at least 3 orgs signing $25k or more a year.

## 7. Steal
**Release and redraw.** A test shown to the agent is spent. Keep a reserve of tests per ticket and size it by the deployment's record (E3). I'd ship it inside Verify or Copilot validation.

## 8. Copy plans

| Incumbent | Copy or blunt (6–12 months) | Trivial for them | Hard for them | Startup must |
|---|---|---|---|---|
| GitHub | Add an acceptance tool to agent validation, which already runs tests, CodeQL and review, and security checks on Claude and Codex PRs. Put the tests in a ref the agent can't read, require the check, bundle it free | Assignment, Actions, rulesets, distribution | Copilot is a producer; Jira and GitLab work is out of reach | Publish per-vendor escape rates that GitHub won't |
| Frontier lab | Verifier subagent that sees only the ticket (1–3 months), then RL until green-but-wrong shrinks | Test writers; owning the prompt | Self-grading (Claude Code + Codex: 70% of $34.0B coding spend); one vendor only | Sell neutrality across vendors; never sell suites as RL data |
| CodeRabbit / Greptile / Qodo / Cursor | Join Planner, Verify and the pre-merge check (one quarter). Qodo adds tests to ticket compliance and auto-approval | Installed apps, sandboxes, billing | They post findings where agents read them; false-block complaints; Cursor is a producer | Beat their shipped products publicly in H2 |
| Faros / LinearB / Jellyfish / DX | Per-agent, per-repo scorecards and autonomy rules. Atlassian owns Jira, Rovo Dev and DX | Outcome data; VP Eng budget | No execution, no gate | Supply them data |
| Braintrust / Arize / Judgment | Narrative only: "evals for coding agents" | Scorers | No repo or CI position; reading the trace adds only +0.035 (D5) | Never pitch as evals |

**Best defense: make the seal a contract term.** Be the escrowed acceptance oracle that both an outcome-billing agent vendor and its buyer accept before work starts. Sourcegraph has billed per merged changeset since September 2026. GitHub sells Copilot, reviewers are paid by the buyer, and labs are the counterparty, so none of them can credibly hold it.

```json
{"path": "research/ideation/round1/audits/contrarian__incumbent.md", "verdict": "PASS",
 "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 5, "fundability": 3},
 "fatal_flaws": ["Diff-blind ticket tests are a setting any reviewer ships at PR time; CodeRabbit already has Planner, Verify and a linked-issue gate", "Producers and ticket hosts own the seal point; about 83% of agent PRs have no prior issue"],
 "top_fix": "Run H2 against Verify as shipped, a PR-time diff-blind writer and the producer's clean-room tests",
 "mind_changer": "Shadow pilot at 10 orgs with an AI reviewer: at least 2 confirmed escapes per 100 merged PRs, at most 5% false blocks, at least 3 orgs paying $25k+",
 "steal": "Release and redraw; per-ticket reserves sized by deployment record",
 "overclaims": ["11.4% is of PRs that drew feedback (≥5.5% overall)", "SWT-bench doubling: self-written tests, 20% recall", "PatchDiff: ~8.5% wrong, not 29.6%", "Tests ran: 63.9% vs 48.9% failure", "+10.7% unsupported claims", "Testable share 42%, not 56%", "Hidden tests written with the fix"],
 "summary": "Real problem; sealing is a setting incumbents ship within two quarters; only a settlement-oracle role is defensible."}
```

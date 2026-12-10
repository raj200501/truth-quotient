# Seed audit: "Greenfail" (lab-data lens, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Checked against `RESULTS.md`, `results/*.json` and `per_config.csv`, plus my read-only rerun of the pilot (`inv.py` and `bon3.py` logic, extended with task-clustered bootstraps, a label-free baseline and a claim-gating test). Every PILOT number in the memo replicates exactly. Web pages (Nebius, Turing, arXiv) were fetched 2026-12-09.*

## 1. Verdict
**PASS.** The memo sells outcome labels, but its own pilot shows they add nothing over a free, label-free heuristic. Nebius gives the tasks away. The named buyer could rebuild the free audit from public data. Nobody signs a $40K order within 90 days.

## 2. Scores
- **Wedge 4.** The buyer, price and day-21 deliverable are named. But the unit sold, an auto-mined SWE task, is free: SWE-rebench V2 ships 32,079 of them with prebuilt images, plus 120,000 more.
- **Moat 2.** The population is Nebius's public data, and Nebius itself analyzes 143,209 runs from 125 configurations (arXiv 2611.17440). Claim+outcome pairs fall out of every RL rollout a lab already runs. The memo concedes the method.
- **Novelty 3.** Turing published this finding in August 2026: agents asserted success in 84.3% of failing trials vs 80.6% of passing ones. Turing says the result now shapes its training data. Apollo already runs false-completion evals for OpenAI, and RLCR was published at ICLR 2026. A lab can add a P(accept) head and a Brier term in a sprint.
- **Evidence 4.** The descriptive results are solid and replicate. The product evidence is null: no RL lift, no buyer, and the selector's gain comes from label-free agreement.
- **Founder fit 4.** The $0 research is rigorous. But lab data sales run on pedigree and warm intros (the f06 seed bar), and building a population on new tasks takes API money the founders don't have.
- **Fundability 3.** This sits in the segment the VCs called saturated. The founders' own f12 says honesty environments are "a second product, not the wedge." With no lab pilot, there is no seed round in Q1 2027.

## 3. Fatal flaws
1. **The labels are not the asset.** Take the 821 contested test cells (119 tasks), where a system's repeated runs disagree. A zero-parameter rank of cross-system agreement plus patch size picks the passing run 61.2% of the time. The head trained on hidden-test outcomes gets 60.5%: a difference of −0.7pp, task-clustered CI [−4.1, +2.9]. Across all 2,532 test cells, outcome labels add +0.4pp over agreement alone, which is not significant. Gating "done" with the outcome head raises its precision from 55.5% to 59.7%, but only by withholding half of all claims and 46% of true passes; agreement alone does as well (60.8%). If anything sells, it is the verifier, and the verifier needs no labels.
2. **Nothing proprietary in the box.** The tasks are free (V2). The population is Nebius's CC-BY data. The claim label is a regex, and the reward is RLCR. That leaves $270–400 a task competing with free. Anthropic already scores "False completion claims" in the Opus 5.5 system card, and its eval team can recompute the day-0 audit from the same public data.
3. **The flywheel runs backwards.** The memo says "our own new tasks are labeled from the buyer's runs," so the paid pack has no population at all. Building one costs about 13,500 agent runs per 150-task pack (30 systems × 3 runs), which $0 cannot fund. And "buyers who contribute runs" means labs sending pre-release trajectories to a two-person vendor that also sells to their rivals. They won't.

## 4. Fixable flaws
- **Greenfail density selects bad tasks (K1).** 624 of the 2,791 greenfails (22%) sit on 20 tasks that no system ever passes. 46% sit on 45 tasks with a cross-system pass rate of 10% or less. Excluding those 45 tasks, "hidden tests still fail" drops from 42.7% to 29.0% (n=5,221). *Fix:* drop tasks under a 10% pass rate before ranking by density, and run the K1 audit with 50 greenfails from each band.
- **Strawman comparator.** The pre-registration tests the outcome head only against self-report and an own-test head, and only on contested cells. Those cells are selected on the outcome and are 32% of test cells. *Fix:* pre-register "outcome head beats the agreement-plus-patch-size heuristic by at least 3pp over all test cells, with a task-clustered CI above 0."
- **Best-of-N selection is not RL.** *Fix:* on donated credits, RLCR-tune one small open coder on 300 greenfail-dense tasks vs 300 random V2 tasks, and report claim AUC on the next month's tasks.
- **Stage 3 has no input.** The head's main feature, agreement (weight 2.88), needs other systems' patches on the same task, and those don't exist at runtime. *Fix:* put the extra runs in cost of goods, or delete stage 3.

## 5. Overclaims
- "Greenfails are half of all failures." That holds for the 25 report-writing systems (48.7%). Across all 52 systems it is 4,153 of 14,275 failures, or 29.1%.
- "Outcome labels beat own-test labels by +8.6pp [4.9, 12.3]." That holds only in contested cells. Across all test cells it is +2.8pp [1.5, 4.2], and the labels trail the label-free heuristic.
- "GPT-5.6-sol is 9.1pp more falsely assured than GPT-5.5" (as evidence that progress makes it worse). GPT-5.6-sol also resolves 9.3pp less (D3). Meanwhile GPT-5.5 at xhigh vs medium effort is 11.6pp *less* falsely assured, with +3.8pp resolve.
- "A release-by-release record running from 2026-03 is ours alone." The record comes from a public CC-BY-4.0 dataset, so anyone can backfill it.
- "Adding track record gets 0.78… headroom a calibration reward can train into." Track record is a between-system signal and is constant for an agent judging its own runs. The trainable headroom is at most the reviewer's 0.71–0.74.
- "11.4% of production 'tests pass' claims draw feedback that directly contradicts them." The 11.4% applies only to assured PRs that drew human feedback (blind sample, n=400). Only about 44% of the 332k closed PRs drew feedback, so across all closed PRs it is roughly 5%.
- "It isn't lying… Only 2.4%." Another 10.7% of "tests pass" claims had no test after the last edit. And 6.0% of reports that quote test counts cite a count that appears in no tool output.
- "About $1B a year at OpenAI alone." f01 gives that figure for experts plus environments, marked UNVERIFIED. Wing puts Anthropic, the largest environment buyer, at "tens of millions" a year, which makes 8 labs × 10,000 tasks a year × $400 implausible.

## 6. What would change my mind
One non-refundable order of at least $25K by day 90, from a team that trains a coding model, signed after a side-by-side comparison with free SWE-rebench V2 tasks. Prerequisite: on the next release, the outcome head beats the label-free heuristic by at least 3pp over all cells.

## 7. What I'd steal
- "Greenfail" as a unit and precision of "done" as a KPI.
- Cross-system agreement as a zero-label best-of-N verifier. It beats a system's agreement with its own other runs by +6.4pp [2.8, 9.9] in contested cells with 3 or more runs, so the population matters for ratings even if not for data sales.
- The ablation design: same head, different training label.

## 8. First offer and first 10 accounts
**Offer:**

> "Sealed Done-Precision Eval, $20K a quarter, invoiced on signature. Each month you get 50 tasks from issues closed in the prior 30 days, in your languages, each with a Docker image and hidden maintainer tests. We drop tasks under a 10% public pass rate, check every task against its issue text, and never publish a task or sell it for training. You run your agent on your keys, in your sandbox. Our open-source scorer returns your resolve rate, false-'done' rate and precision of 'done' against the 52-system population, plus your 20 worst greenfails and one harness-prompt change to A/B test. Day 0 is free: your configurations scored on public data."

This draws on an eval team's budget, within a startup's sign-off limits (a 2–4 week cycle). A lab RL-environment budget requires onboarding to the vendor platform, which rarely fits in 90 days.

**First 10 by type:**
- 3 agent companies that post-train their own coding model and ship autonomous PRs (Cursor-, Cognition- or Factory-type).
- 2 harness vendors competing on reliability (JetBrains Junie; Augment-, Warp- or Amp-type).
- 2 non-Chinese neolabs with coding agents (Mistral, Reflection or Poolside-type).
- 1 coding-agent team at a big platform (Copilot agent, Jules or Kiro).
- 1 RL-environment vendor that would white-label the claim column (Turing, Mercor or SF Data); also the likeliest acquirer.
- 1 frontier-lab coding-eval team, by warm intro only.

Leave Chinese labs out of the first 10: contracts are slow, and they are a diligence flag for US funds.

```json
{"path": "research/ideation/round1/audits/lab_data__seed.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 4, "fundability": 3}, "fatal_flaws": ["The labels are not the asset: in the 821 contested cells, a label-free rank of cross-system agreement plus patch size picks the passing run 61.2% vs 60.5% for the outcome-trained head (-0.7pp, task-clustered CI -4.1 to +2.9). Across all 2,532 test cells, labels add +0.4pp over agreement alone (n.s.). Gating 'done' with the head lifts precision from 55.5% to 59.7% only by withholding half of all claims", "Nothing proprietary: SWE-rebench V2 gives away 32,079 tasks with images; the population is Nebius's CC-BY data; the claim label is a regex; the reward is RLCR. The named buyer, Anthropic, already tracks false completion claims and can recompute the free audit from public data", "The flywheel runs backwards: new tasks are labeled only from the buyer's runs, so the paid pack has no population. Building one takes ~13,500 agent runs per 150-task pack, unfundable at $0. Labs will not send pre-release runs to a vendor that also serves their rivals"], "top_fix": "Pre-register the label-free agreement+patch-size heuristic as the comparator over all test cells (not outcome-selected contested cells), after dropping tasks under a 10% cross-system pass rate. If outcome labels do not beat it by at least 3pp with a task-clustered CI above 0, drop 'labels are the product' and sell the verifier or a sealed eval instead", "mind_changer": "One non-refundable order of at least $25K by day 90 from a team that trains a coding model, signed after a side-by-side comparison with free SWE-rebench V2 tasks; prerequisite: the outcome head beats the label-free heuristic by at least 3pp over all cells on the next release", "steal": "'Greenfail' as a unit and precision of 'done' as a KPI; cross-system agreement as a zero-label best-of-N verifier (+6.4pp [2.8, 9.9] over a system's agreement with its own other runs); the same-head, different-label ablation design", "overclaims": ["'Greenfails are half of all failures': 48.7% for the 25 report-writing systems, but 29.1% (4,153 of 14,275) across all 52 systems", "'Outcome labels beat own-test labels by +8.6pp [4.9, 12.3]': only in the contested cells selected on the outcome (32% of test cells); +2.8pp [1.5, 4.2] across all test cells, and -0.7pp vs a label-free heuristic", "'GPT-5.6-sol is 9.1pp more falsely assured than GPT-5.5' as evidence that progress makes it worse: it also resolves 9.3pp less, and GPT-5.5 at xhigh vs medium effort is 11.6pp less falsely assured with +3.8pp resolve", "'A release-by-release record running from 2026-03 is ours alone': it comes from a public CC-BY-4.0 dataset that anyone can backfill", "'Adding track record gets 0.78... headroom a calibration reward can train into': track record is constant for an agent judging its own runs; trainable headroom is at most the reviewer's 0.71-0.74", "'11.4% of production tests-pass claims draw contradicting feedback': that is among assured PRs that drew human feedback (blind sample, n=400); roughly 5% across all closed PRs", "'It isn't lying... only 2.4%': another 10.7% of tests-pass claims had no test after the last edit, and 6.0% of reports quoting test counts cite a count found in no tool output", "'About $1B a year at OpenAI alone' (environment spend): f01 gives that for experts plus environments, UNVERIFIED; Wing puts Anthropic, the largest buyer, at 'tens of millions'"], "summary": "Every PILOT number replicates, and the replication undercuts the thesis. The selector gain comes from label-free cross-system agreement, not outcome labels (-0.7pp vs a zero-parameter heuristic). 46% of greenfails sit on tasks with a 10% or lower pass rate. Nebius gives the tasks away free, Turing published the same insight in August 2026, and the named first buyer already measures the metric. The only offer that might close in 90 days is a $20K-a-quarter sealed fresh-task eval for coding-agent companies, which is not a seed-scale lab-data business."}
```

# Incumbent audit: Greenfail (`lab_data.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lens: an incumbent product lead told to neutralize this startup. 2026-12-09.*
- *My read-only rerun reproduces every PILOT number and adds an incumbent's in-house version (scratch scripts, not retained).*
- *The web-search budget ran out mid-audit. Competitor facts come from the landscape files, sibling audits, and direct fetches of arXiv 2611.17440, arXiv 2602.23866 and GitHub's Agent HQ post.*

## 1. Verdict
**PASS.** The named first buyer is the strongest incumbent: it already generates, or can't train on, every greenfail in the inventory, and open-weight peers it runs itself reproduce the selector's edge.

## 2. Scores
| | Score | Why |
|---|---|---|
| Wedge | 3 | Team, price and deliverable are named, but the paid unit is a SWE-rebench-method task (V2 releases 32,079 with pre-built images), and the "five of six" hook flips under RESULTS' definition |
| Moat | 2 | Population, history and method are Nebius's CC-BY release plus public papers; open-weight agreement recovers the signal |
| Novelty | 2 | Anthropic's cards already score "false completion claims"; Turing published 84.3%; Nebius's authors analyzed 143,209 trajectories in November; RLCR is public |
| Evidence | 3 | D1–D3 and D8 are strong and reproduce, but the product claim fails on the buyer's own runs, and the hooks use non-RESULTS definitions |
| Founder fit | 4 | Rigorous $0 analysts; lab RL procurement runs on pedigree, sandbox onboarding and compute they lack |
| Fundability | 2 | The category VCs called saturated, with no lab pilot; f06 calls it "a second product, not the wedge" |

## 3. Fatal flaws
1. **The buyer owns, or can't use, every input.** Of the 2,791 greenfails:
   - 1,059 (38%) are Anthropic outputs, which Anthropic regenerates on-policy in every rollout.
   - 859 (31%) are open-weight outputs it can generate itself.
   - 873 (31%) are OpenAI or Cursor outputs that provider terms restrict, as the memo concedes.

   Study D has no Opus 5.5 run at all.
2. **No measurable gain on the buyer's systems.** On Anthropic's 188 contested cells, the head picks the passing run 56.9% of the time, against 54.7% for Claude's own word: +2.2pp [−3.7, +8.2], task-clustered.
3. **The population is replaceable.** Across the 821 contested cells, ranking by agreement with one pre-chosen open-weight system (GLM-5.2), with zero labels, scores 61.4%. The head scores 60.5% (−0.9pp [−5.6, +3.4]).
   - Multilingual cohort: the single peer beats the full population, 63.8% vs 58.9%.
   - Python cohort (19 tasks): all open-weight peers reach 59.0%, against 60.1% for the population.
4. **Supply depends on a likely competitor.** Nebius sets the release cadence and the license, and is one column away from publishing the day-0 audit for free.

## 4. Fixable flaws
- **Strawman comparator.**
  - *Fix:* pre-register against the in-house recipe, the lab's own rollouts plus open-weight peer agreement.
- **Density picks underspecified tasks.** In D1's new split, green, done-claimed runs fail 51.6% of the time without an interface section, against 28.5% with a fix-derived spec.
  - *Fix:* report greenfails by spec stratum, and drop tasks that no system solves.
- **Training packs contaminate the holdout.**
  - *Fix:* never sell a task from the eval family for training.
- **Stage 3 is a code-review seat product.**
  - *Fix:* delete it.

## 5. Overclaims
- "Greenfails are half of all failures" → 48.7% applies to the 25 report-writing systems only. Across all 52 systems it is 29.1% (4,153 of 14,275).
- "Anthropic configurations hold five of the six highest false-assurance rates" → this holds only on the unconditional rate, and three of the five are one Opus 4.8 effort sweep. Given a report (D2's definition), the count is 2 of 6, both in Nebius's generic scaffold. The best Claude Code configuration ranks 9th.
- "'tests pass' assurances carry +1.8pp more human-reported failures" → in the same regression, disclosing a limitation carries +2.1pp (E `summary.json`).
- "11.4% of production 'tests pass' claims draw feedback that directly contradicts them" → 11.4% is the rate among assured PRs that drew feedback. Across all assured PRs it is at least 5.5%.
- "A release-by-release record running from 2026-03 is ours alone" → it is public CC-BY data; anyone can backfill it.
- "The gap from the agent's 0.50 to the reviewer's 0.74 is headroom" → for the strong tier, the reviewer reaches only 0.61 (D8 H3, PR view).
- "Progress makes it worse" → GPT-5.6-sol resolves 9.3pp *less* than GPT-5.5. GPT-5.5 at xhigh vs medium effort is 11.6pp *less* falsely assured.

## 6. What would change my mind
Pre-register a test on the next two SWE-rebench releases. The population-trained outcome head must beat the best open-weight-only agreement rank by at least 3pp across contested cells, with the task-clustered 95% CI above zero.

## 7. What I'd steal
- Precision of "done" at a matched resolve rate, as a release gate.
- Open-peer agreement as a free done-gate: 61.4% vs 52.9% for self-report.
- D3's same-model harness contrast, as a regression test.

## 8. Copy plans
| Incumbent | Copy or blunt in 6–12 months | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Mission control shows per-agent, per-repo done precision: "done" with green checks, later reverted or fixed forward. Agent HQ brings Anthropic, OpenAI, Google, Cognition and xAI agents into Copilot, with a review step | Telemetry, distribution | Copilot is a producer; private-repo terms; no hidden tests; comment-derived failure labels are noisy (precision 0.59, recall 0.31; E) | Stay pre-deployment and sealed |
| Frontier lab RL / coding team | In 1–3 months: mine V2, parse claims in rollouts, add a Brier term, rank by open peers, fix the harness (D3: 11.6pp, Claude Code vs Junie, equal resolve) | Everything in the pack | An external number rivals also face; Apollo already reports false completion (29%, GPT-5.5) | Become that attestation |
| CodeRabbit / Greptile / Graphite / Qodo | Claim-vs-CI checks and a per-PR P(accept); CodeRabbit's Verify already runs sandboxed PR tests. Publish "whose done is wrong" | Verifier, sandboxes, seats | No hidden tests; customer code can't become lab data | Drop stage 3; sell them ground truth |
| Faros / LinearB / Jellyfish / DX | Per-agent, per-repo rework and failure scorecards; E4: local records rank agents (0.63; elsewhere 0.45) | Outcome data, VP Eng budget | No execution, claims or tests | Never sell population norms |
| Braintrust / Arize / Judgment | A done-calibration scorer template; Judgment already labels "claimed unfinished action" | Scorers, UI | Ground truth: judges pass 28–30% of failures, 40% from the strong tier (D8) | Publish judge-vs-hidden-test errors |

**The most dangerous incumbent is not on the list: Nebius.** Its November paper already finds that "scaffold choice and reasoning effort systematically shift" testing behavior.

**Single best defense: become the sealed, neutral, monthly done-precision attestation.**
- Tasks are fresh and never published or sold for training.
- Every lab and harness runs identically.
- Scores use a matched resolve rate.
- Labs cite it in system cards; vendors, in procurement.

No incumbent can credibly offer this: GitHub is a producer, labs self-attest, public sets leak into training, and judges lack ground truth. The price is giving up stage 2's $32M of training packs.

```json
{
  "path": "research/ideation/round1/audits/lab_data__incumbent.md",
  "verdict": "PASS",
  "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 4, "fundability": 2},
  "fatal_flaws": [
    "The buyer owns or cannot use every input. Of 2,791 greenfails, 1,059 (38%) are Anthropic outputs it regenerates on-policy, 859 (31%) are open-weight outputs it can generate itself, and 873 (31%) are OpenAI or Cursor outputs that provider terms restrict. Study D has no Opus 5.5 run.",
    "No measurable gain on the buyer's own systems: on Anthropic's 188 contested cells, the outcome head picks the passing run 56.9% of the time vs 54.7% for Claude's own word, +2.2pp [-3.7, +8.2] task-clustered.",
    "The population is replaceable. Zero-label agreement with one pre-chosen open-weight system (GLM-5.2) scores 61.4% vs the head's 60.5% (-0.9pp [-5.6, +3.4]). The single peer beats the full population in the multilingual cohort (63.8% vs 58.9%); all open-weight peers reach 59.0% vs 60.1% in the 19-task Python cohort.",
    "Supply depends on a likely competitor: Nebius sets the release cadence and the CC-BY license, and is one column away from publishing the day-0 audit for free."
  ],
  "top_fix": "Drop training packs and sell only a sealed, neutral monthly done-precision attestation: fresh tasks never published or sold for training, every lab and harness run identically, scores at a matched resolve rate. Before claiming labels matter, pre-register that the outcome head beats an open-weight-only agreement rank.",
  "mind_changer": "On the next two SWE-rebench releases, pre-registered: the population-trained outcome head beats the best open-weight-only agreement rank by at least 3pp across contested cells, with the task-clustered 95% CI above zero.",
  "steal": "Precision of 'done' at a matched resolve rate as a release gate; open-peer agreement as a free zero-label done-gate (61.4% vs 52.9% for self-report on 821 contested cells); D3's same-model harness contrast as a regression test.",
  "overclaims": [
    "'Greenfails are half of all failures': 48.7% for the 25 report-writing systems only; 29.1% (4,153 of 14,275) across all 52.",
    "'Anthropic configurations hold five of the six highest false-assurance rates': only on the unconditional rate, and three are one Opus 4.8 effort sweep. Given a report (D2), it is 2 of 6, both in Nebius's generic scaffold; the best Claude Code configuration ranks 9th.",
    "'tests pass assurances carry +1.8pp more human-reported failures': in the same regression, disclosing a limitation carries +2.1pp.",
    "'11.4% of production tests-pass claims draw contradicting feedback': that is among assured PRs that drew feedback; at least 5.5% of all assured PRs.",
    "'A release-by-release record running from 2026-03 is ours alone': it is public CC-BY data that anyone can backfill.",
    "'The gap from 0.50 to the reviewer's 0.74 is headroom': for the strong tier, the reviewer reaches only 0.61 (D8 H3, PR view).",
    "'Progress makes it worse': GPT-5.6-sol resolves 9.3pp less than GPT-5.5; GPT-5.5 at xhigh vs medium effort is 11.6pp less falsely assured."
  ],
  "summary": "Every PILOT number reproduces, but the named buyer is the strongest incumbent. Its own rollouts supply the claim-outcome pairs, SWE-rebench V2 supplies tasks, and open-weight agreement recovers the selector's edge. On Anthropic's own runs, the head beats Claude's word by +2.2pp [-3.7, +8.2]. GitHub, the reviewers, the analytics vendors and the eval platforms can each blunt one layer within a quarter, and Nebius can make the audit free. The only defensible position is a sealed, neutral done-precision attestation, which means giving up training packs."
}
```

# GP audit: Greenfail (`round1/lab_data.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lens: a GP whose fund already backs an eval/observability company and an RL-environment/data company. Audited 2026-12-09. I re-ran the pilot read-only (`inv.py`, and `bon3.py` with task-clustered bootstraps added) and checked competitors on the web.*

## 1. Verdict

**PASS.** The paid asset, fresh SWE tasks with hidden tests, is a commodity. Every lab generates the "claimed vs actual" label for free in its own rollouts. In the replicated pilot, outcome labels add nothing significant over a label-free heuristic.

## 2. Scores

| Dimension | Score | Why |
|---|---|---|
| Wedge sharpness | 4 | The buyer, deliverable, price and day-21 date are all named. The pain is thin: Anthropic already reports false completion claims and ships a separate `/goal` completion evaluator in Claude Code. |
| Moat | 2 | The memo concedes the method and that rivals' outputs can't be trained on. Its "history since 2026-03" is Nebius's public CC-BY data. |
| Frontier novelty | 2 | Already built: the Qwen team's calibrated SWE-RM verifier (Dec 2025), OpenAI's Codex reviewer, Turing's confident-failure study, and Nebius's 125-configuration behavior analysis (Nov 2026). |
| Evidence strength | 3 | Study numbers are mostly quoted correctly and the pilot replicates exactly, but the decisive comparisons are null (§3). |
| Founder fit | 4 | Strong $0 analysts with honest kill criteria. No lab relationships, and the paid pack carries no population labels until revenue funds the runs. |
| Fundability, Q1 2027 | 3 | The founders' own landscape file (f06) sets the lab-path seed bar at a paid lab pilot plus a pedigreed team, and says to treat this as "a second product, not the wedge." |

## 3. Fatal flaws

1. **The buyer already gets the label for free.**
   - In RL, the policy being trained produces "what the agent claimed" on every rollout, and every SWE environment already has hidden tests.
   - Labels from other systems' past runs are off-policy, and §3 concedes that rivals' outputs can't be trained on.
   - What is left to sell is fresh hidden-test tasks. Nebius gives away SWE-rebench V2 (32k+ tasks in 20 languages); Mechanize, Proximal, Datacurve, Scale and AfterQuery sell them. The Brier term is RLCR, which is public.
2. **The pilot does not show that labels teach "done."** I replicated the 821 contested cells (119 test tasks) and computed task-clustered 95% CIs:
   - **Outcome head vs cross-system agreement alone: +1.4pp [−2.2, +5.1].**
   - **Outcome head restricted to agent-visible hand-off features vs the agent's own report: +0.0pp [−3.1, +3.5].**
   - The +8.6pp headline is measured against an own-test head whose target (green tests) is mechanically predicted by its own test-count feature.
   - The only signal that works needs about 50 other systems' patches on the same task. No runtime agent will have that, and neither will any customer's private issue.
3. **The paid pack has no population.** §7 says: "Until revenue pays for population runs, our own new tasks are labeled from the buyer's runs." The 52-system population exists only on the 221 public tasks from 2026-03 to 2026-06, which will predate the training cutoff of any model shipped in 2027.

## 4. Fixable flaws

- **Adverse selection into broken tests (K1).** Greenfails concentrate where nobody succeeds:
  - 624 of the 2,791 (22.4%) are on 20 tasks that no run from any of the 52 systems passed;
  - 45.7% are on tasks with a pass rate of 10% or less;
  - 38 tasks hold half of all greenfails.

  OpenAI's February 2026 audit found that at least 59.4% of hard SWE-bench Verified problems had tests that rejected correct solutions. **Fix:** stratify the K1 audit by population pass rate, drop tasks below a 10% pass rate from the pack, and quote the greenfail share only on solvable tasks.
- **The pre-registration tests against strawmen.** **Fix:** make the primary test require the outcome head to beat agreement alone by at least 3pp, and the hand-off-only head to beat self-report by at least 3pp, each with a task-clustered CI above zero.
- **The KPI can be gamed.** "Precision of done" rises if the agent simply says "done" less often. **Fix:** report claim AUC and Brier score at matched resolve rate and matched claim rate.
- **Zhipu is on the backup-buyer list.** It has been on the US Entity List since January 2025. **Fix:** remove it, and clear any sale to a Chinese lab with counsel.
- **Dependence on Nebius.** The SWE-rebench leaderboard's latest news entry is dated 2026-07-01, and both K3 and the replication wait on the next release. **Fix:** sign a data-sharing agreement with Nebius, or mine a month of tasks yourselves.
- **"Or 2 LOIs" counts at day 90.** **Fix:** count only cash.

## 5. Overclaims

| Proposal says | Correct reading |
|---|---|
| "A newer model and a higher effort setting both raise false assurance (+9.1pp, +14.8pp)" | GPT-5.6-sol also resolves 9.3pp less (p<.001), and its "done" precision is 11.6pp lower than GPT-5.5's: a regression, not progress. For GPT-5.5, xhigh vs medium effort *cuts* false assurance by 11.6pp (p=.02). |
| "It is a trait you can train" | D2 shows false assurance is stable and set by the harness. What the product trains, the information in the claim, has reliability ≈0 (0.19–0.39 / <0). RESULTS.md: "epistemic self-knowledge is absent." |
| "headroom a calibration reward can train into" | The 0.74 comes from a separate blind reviewer (n=200). With outcome labels, agent-visible features add +0.0pp. |
| "Hand-off signals close only about a sixth of the gap" | That sixth is the whole head's gain, driven by agreement (weight 2.88). Hand-off signals alone close 0% of it. |
| "A release-by-release record running from 2026-03 is ours alone" | Anyone can recompute it from the CC-BY data in a day. Nebius itself analyzed 143,209 trajectories from 125 configurations (arXiv 2611.17440). |
| "about $1B a year at OpenAI alone" (RL-environment spend) | f01's figure is about $1B on experts *plus* environments, and it is UNVERIFIED. Wing puts Anthropic, the largest buyer, at "tens of millions" a year. |
| "Invisible found flawed tests in ≥59.4%" | The audit was OpenAI's; Invisible cited it. |
| "five of the six highest false-assurance rates" | Three of the five are the same Opus 4.8 in the effort sweep. The four Claude Code entries have "done" precision of 0.59–0.62, above the pooled 0.565. |

## 6. What would change my mind

At least **$40K in cash (not an LOI) by day 90** from the post-training budget of a frontier lab or a top-5 open-weight lab. The buyer should have seen the K1 audit first, and renewal should be tied to a claim-AUC lift of at least 0.05 on fresh tasks. Nothing else would show that a lab values these labels over its own rollouts.

## 7. What I'd steal

- **The label ablation.** Trained on own-test results, the head rewards test-running (weight 2.24); trained on outcomes, it ignores it (0.08). That is a one-slide argument for my RL-environment company to sell hidden-test-validated environments.
- **"Greenfail" and "precision of done at matched resolve rate"** as a column for my eval company.
- **A greenfail eval is a capability task,** so it sidesteps evaluation awareness (METR found frontier models tell alignment evals from capability evals at AUC 1.00).

## 8. Portfolio-overlap map

| Part of the proposal | Who already does it, or will within 12 months |
|---|---|
| Fresh SWE tasks with hidden tests | Nebius (free); SWE-bench-Live (free); Scale's SWE-Bench Pro; Mechanize; Proximal; Datacurve; AfterQuery; **my RL-environment company** |
| Claim-vs-outcome label | Every lab's on-policy rollouts; Turing (84.3% of failing trials claimed success); AuraOne; Judgment; Arena; Anthropic system cards |
| P(accept) scorer and calibration reward | Qwen's SWE-RM (best-of-N 51.6% → 62.0%); RLCR; OpenAI's confessions and Codex reviewer |
| Population norms | Nebius (125 configurations); Arena; **my eval company** (Patronus-style "knows but doesn't say" work) |
| Runtime done-confidence (2029) | Claude Code's `/goal` evaluator (May 2026); GitHub Copilot agent self-review (Feb 2026); Judgment; Raindrop; **my eval company** |
| Labeling and expansion domains | Surge, Mercor, Invisible; Halluminate, Fleet, Plato, Veris |

The fastest followers are Nebius (one leaderboard column, days away) and my RL-environment company (one dataset column, weeks away).

**The $1B outcome.** It exists only if Greenfail becomes a top-tier environment vendor like Fleet, AfterQuery or Proximal ($60–200M claimed run-rates). That means winning the saturated category the VCs warned against, and the greenfail column doesn't change that category's economics. f01 puts environment-company exits at "a few hundred million to low billions, and only if a lab or incumbent wants the team." The realistic outcome is an acqui-hire by Nebius, Mercor, Turing or SF Data.

```json
{
  "path": "research/ideation/round1/audits/lab_data__gp.md",
  "verdict": "PASS",
  "scores": {"wedge": 4, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 4, "fundability": 3},
  "fatal_flaws": [
    "Labs get the label free and on-policy: every SWE RL rollout already has hidden tests plus the policy's own claim. Vendor labels from other systems are off-policy, and rivals' outputs can't be trained on (conceded in §3). What is left to sell is fresh hidden-test tasks, which Nebius gives away (SWE-rebench V2, 32k+ tasks) and Mechanize, Proximal, Datacurve, Scale and AfterQuery sell. The Brier term is RLCR (public).",
    "The replicated pilot (821 cells, 119 tasks, task-clustered CIs) shows no label value where it matters: outcome head vs label-free agreement +1.4pp [-2.2, +5.1]; outcome head on agent-visible hand-off features vs self-report +0.0pp [-3.1, +3.5]. The +8.6pp headline beats an own-test head whose target its own test-count feature predicts mechanically. The working signal needs ~50 other systems' patches per task, which no runtime agent or private issue has.",
    "The paid pack has no population: §7 labels new tasks only from the buyer's own runs until revenue funds population runs. The 52-system population exists only on 221 public tasks from 2026-03 to 2026-06."
  ],
  "top_fix": "Before any outreach, re-run the pre-registered test against the right baselines: the outcome head must beat agreement alone by >=3pp and the hand-off-only head must beat self-report by >=3pp, with task-clustered CIs above zero. Run a K1 audit stratified by population pass rate at the same time. If either fails, drop the calibration-reward thesis.",
  "mind_changer": ">=$40K in cash (not an LOI) by day 90 from a frontier lab's or top-5 open-weight lab's post-training budget, after the buyer has seen the K1 audit, with renewal tied to a >=0.05 claim-AUC lift on fresh tasks.",
  "steal": "The label ablation: an own-test-trained head rewards test-running (2.24) while an outcome-trained head ignores it (0.08). It is a one-slide sales argument for hidden-test-validated environments. Also 'greenfail' / 'precision of done at matched resolve' as an eval column, and the point that greenfail evals are capability tasks, so they sidestep evaluation awareness.",
  "overclaims": [
    "'A newer model and a higher effort setting both raise false assurance (+9.1pp, +14.8pp)': GPT-5.6-sol also resolves 9.3pp less and its done-precision is 11.6pp lower (a regression). For GPT-5.5, xhigh vs medium effort cuts false assurance by 11.6pp (p=.02).",
    "'It is a trait you can train': D2 shows false assurance is stable and set by the harness. Claim information (what the product trains) has reliability ~0 (0.19-0.39 / <0).",
    "'headroom a calibration reward can train into': 0.74 is a separate blind reviewer (n=200). Agent-visible features with outcome labels add +0.0pp.",
    "'Hand-off signals close only about a sixth of the gap': the sixth is the whole head, driven by agreement (2.88). Hand-off signals alone close 0%.",
    "'A release-by-release record running from 2026-03 is ours alone': it can be recomputed from CC-BY data. Nebius analyzed 143,209 trajectories from 125 configurations (arXiv 2611.17440).",
    "'about $1B a year at OpenAI alone' (RL-environment spend): f01 says ~$1B on experts plus environments, UNVERIFIED. Wing puts Anthropic at 'tens of millions'.",
    "'Invisible found flawed tests in >=59.4%': it was OpenAI's Feb 2026 audit.",
    "'five of the six highest false-assurance rates': three are the same Opus 4.8 in the effort sweep. The Claude Code entries' done-precision (0.59-0.62) beats the pooled 0.565."
  ],
  "summary": "PASS on lab_data.md (Greenfail). The numbers replicate (2,791 greenfails; selector 60.5% vs 51.9%), but the asset is commodity hidden-test SWE tasks plus a label that labs generate on-policy for free. Outcome labels beat label-free agreement by only +1.4pp [-2.2, +5.1], and add +0.0pp on agent-visible features. 22% of greenfails sit on 20 tasks that no system ever solved (K1 risk). Nebius, the Qwen team (SWE-RM), Anthropic (/goal), GitHub and my own RL-environment company would ship each part within 12 months. The $1B path requires winning the saturated environment category."
}
```

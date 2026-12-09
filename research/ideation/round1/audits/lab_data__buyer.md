# Buyer audit: Greenfail (`lab_data.md`), as its named first buyer

*The memo's first buyer is Anthropic's Claude Code RL-environment team, so I play its lead. I reran `inv.py` (all inventory numbers replicate) and the `bon3` selector with label-free baselines and task-clustered bootstraps.*

## 1. Verdict
**PASS.** I'd take the free audit and the 50 greenfails, but not sign the $40K pack in Q1 2027. Every input is free or already in my rollouts. The pilot shows labels add nothing over a free heuristic. And the flywheel needs data I won't release.

## 2. Scores
- **Wedge 4.** Team, price and deliverable are named. But the hook ("five of the six worst") flips under RESULTS.md's own definition, and the cheapest fix, the harness, is mine (D3: 11–17pp).
- **Moat 2.** The population is Nebius's CC-BY-4.0 data; one peer system gives most of the agreement signal (D6: 0.60 vs 0.61).
- **Novelty 3.** My system cards already report "false completion claims"; RLCR is public; a Brier term on my environments takes a sprint.
- **Evidence 4.** Study D replicates. The product evidence is null: no training lift, and labels tie a label-free rank.
- **Founder fit 4.** Rigorous $0 research, but lab data sales run on pedigree and warm intros (f06), and a lift result needs compute money.
- **Fundability 3.** A SWE-environment vendor with a claim column, in the space VCs called saturated, with no lab pilot.

## 3. Fatal flaws
1. **I can download or already generate everything in the box.**
   - SWE-rebench V2 ships 32k+ tasks with prebuilt images (arXiv 2602.23866), and Nebius posts fresh monthly splits in Harbor format. The claim label is a regex; the reward is RLCR.
   - Calibration RL needs on-policy claim+outcome pairs, which my rollouts already yield. I can't train on rivals' outputs, and 873 of the 2,791 greenfails are OpenAI's or Cursor's.
   - At $0 the paid pack has no population: "our own new tasks are labeled from the buyer's runs."
2. **The pilot refutes "the product is validated hidden-acceptance outcomes."**
   - On the 821 contested cells, the outcome head picks the passing run 60.5% of the time, and agreement alone 59.2%. That is +1.4pp, task-clustered CI [−2.5, +4.9].
   - A zero-label rank of agreement plus patch size gets 61.2%.
   - Across all 2,532 test cells, labels add +0.4pp [−0.7, +1.6].
3. **The flywheel needs what I refuse.** "Buyers who contribute runs" would send pre-release trajectories to a two-person vendor. Its backup buyers include DeepSeek, Moonshot and MiniMax, the labs Anthropic named for distillation attacks in February 2026.

## 4. Fixable flaws
- **Hook definition.** Rank by false assurance given a report, as D2/D3 do. Otherwise my team rebuts the audit in an afternoon.
- **K1 is probably already firing.**
  - 46% of greenfails sit on 45 tasks that 10% or fewer of all runs pass, and 22% on 20 tasks no run passes.
  - 62% are on tasks with no interface section, where D1 shows 51.6% green-and-done failure vs 28.5% with a substantive spec.
  - Only 210 greenfails (22 tasks) are both spec-complete and in a 10–90% pass band.
  - *Fix:* drop tasks under 10%, add a two-annotator "knowable from the issue" check, and publish K1 (≤20% unknowable) before pitching.
- **K2's comparator is a strawman.** *Fix:* pre-register against the agreement-plus-size rank over all cells: ≥3pp, CI above zero.
- **The holdout is too small.** D3 needed 110 shared tasks to resolve an 11.6pp shift (CI [0.8, 22.6]); 50 tasks would hide shifts under about 16pp. *Fix:* seal 150 or more tasks a quarter.
- **Delivery.** *Fix:* ship tasks and scorer source into my sandbox, and never receive runs.

## 5. Overclaims
- **"Anthropic configurations hold five of the six highest false-assurance rates."**
  - True only for the unconditional rate, which rewards writing fewer reports.
  - Given a report (the D2/D3 definition), the top six are GLM-5.1 0.947, Opus 4.7 in the generic scaffold 0.945, GLM-5.2 0.925/0.918, Opus 4.6 (generic) 0.909 and MiMo 0.899.
  - Claude Code ranks 9th–20th of 25; three of the memo's five are one Opus 4.8 effort sweep.
- **"Progress makes it worse."** GPT-5.6-sol resolves 9.3pp *less* than GPT-5.5. GPT-5.5 at xhigh is 11.6pp *less* falsely assured than at medium.
- **"It isn't lying. Only 2.4%…"** Another 10.7% of "tests pass" claims had no test after the last edit, and 6.0% of quoted pass counts appear in no tool output.
- **"11.4% of production 'tests pass' claims draw feedback that directly contradicts them."** That is 11.4% of the assured PRs that drew feedback. Across all assured PRs the floor is 5.5%.
- **"A release-by-release record running from 2026-03 is ours alone."** It is Nebius's public dataset; I can backfill it today.
- **"Invisible found flawed tests in ≥59.4%…"** OpenAI found it; Invisible cites it (f03).
- **"Outcome labels beat own-test labels by +8.6pp."** This holds on contested cells only (32% of test cells), against a label no lab trains on.
- **"Headroom a calibration reward can train into."** No training run exists.

## 6. What would change my mind
RLCR-tune one open coder from the population (e.g. Qwen3.6-27B) twice, with equal compute: on 300 spec-complete, greenfail-dense tasks and on 300 random SWE-rebench V2 tasks. Score both on the next monthly split.
- **Threshold:** confident "done" on failed runs falls ≥20% relative vs the random arm, resolve within −1pp, task-clustered CI excluding zero.
- **Cost:** about $3–5K of donated compute.

## 7. What I'd steal
- Rank my environments by greenfail density from my own rollouts, and add a Brier term on the completion report there.
- Put false assurance given a report, by harness and effort, on the release dashboard. In Claude Code, xhigh vs low effort is +14.8pp (D3).
- Use agreement with one peer system as a free best-of-N verifier.
- Audit my hidden tests for interfaces the prompt never states.

## 8. Buyer lens
**Problem.** Claude Code says "done" on failed work. My levers are the harness and prompt (D3) and rewards on environments I own. What I lack is fresh, spec-complete hard tasks: a supply problem served by a dozen vendors (f01) and a free Nebius feed.

**Today.** In-house mining, those vendors, SWE-rebench V2, internal false-completion evals (Opus 5.5 card) and third-party pre-deployment evaluators. The free audit's runs date from 2026-07, so Opus 5.5 isn't in them.

**Would-you-sign checklist** (✗ = fails today; ~ = partly met):
- ✗ Tasks, scorer and runs stay in my sandbox.
- ✗ K1 audit: ≤20% of greenfails unknowable, double-annotated.
- ✗ Labels beat the agreement-plus-size rank by ≥3pp.
- ✗ ≥60% of tasks absent from SWE-rebench V2, its monthly splits, SWE-bench-Live and my pools.
- ✗ Contractual firewall: no Anthropic-derived data to other labs; DeepSeek, Moonshot and MiniMax dropped as customers.
- ✗ 30-day pre-publication review of anything naming my models.
- ~ Provenance warranty: SPDX license per repo, no rival outputs in training packs, no PII (a license screen is planned).
- ✗ Dockerfiles with pinned digests, no runtime network, and SOC 2-equivalent controls before any confidential exchange.

**Data I'd share:** per-task QA verdicts (flaky, unknowable, duplicate) and pass and greenfail rates for released models, under NDA.

**Data I'd refuse:** unreleased-checkpoint trajectories and reasoning, system prompts, Claude Code user sessions, internal metrics and reward specs, which vendor tasks entered training, and any run headed into a cross-lab pool.

**First offer I'd sign:** up to 150 tasks at $200 per task that passes my QA, capped at $25K. Net-30 on acceptance, a perpetual non-exclusive license, the scorer as source, no auto-renewal.

**Price:**
- Now: $150–250 per accepted task, and $0 for the audit and the reward spec.
- Exclusivity: no 4x premium; at most 1.5x for a 90-day first look.
- Later: $300–400 a task at 300+ tasks a quarter, only after §6 clears.

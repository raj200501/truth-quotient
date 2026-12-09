# DD audit: co-founder track, "evidence budgets for agent release claims"

**Lens:** technical due diligence. **Sources:** the `rare_event_assurance/` and `merkle_uncertainty/` studies, `tq/receipts.py`, `tq/merkle.py`, landscape file 13, and `RESULTS.md` including E6. Every README number matches its JSON. My recomputations were read-only, with scripts in `/tmp/claude-0/s/069309310786/scratchpad/`.

## 1. Verdict
**PASS.**
- Every shipped part already exists in CI, build caches, test selection or agent approval tools.
- The statistics only pay off with a stipulated detector at AUC 0.9999.
- The one idea with real-data support, random sentinel audits, worked in E6, but it certified only 6.4% of PRs.

## 2. Scores
- **Wedge 3/10.** Buyers don't purchase "deciding where the next check is worth spending". The concrete job is safe auto-approval, and teams already do it in-house:
  - [Vercel](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review) auto-merges 58% of PRs in its largest monorepo;
  - [Intercom](https://intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe) fully auto-approves 19.2%;
  - [PostHog](https://posthog.com/blog/10k-prs-a-month)'s StampHog approves about 20% for about $300/month in tokens.
- **Moat 2/10.**
  - Failure risk doesn't transfer across repos or owners (E4: 0.45 [0.39, 0.57]; warm start 0.51), so outcome pairs don't compound across customers.
  - `protocol.json` concedes that a digest cache gives "equivalent identity guarantees".
- **Frontier novelty 3/10.** Each part already ships:
  - receipts: [ThruLine](https://thrulinehq.com/research/done-claims-benchmark) ($15/month), [claimproof](https://pypi.org/project/claimproof/), and Codex's "verifiable evidence… citations of terminal logs" ([system card](https://cdn.openai.com/pdf/8df7697b-c1b2-4222-be00-1fd3298f351d/codex_system_card.pdf));
  - signed provenance: [GitHub Artifact Attestations](https://github.blog/changelog/2024-06-25-artifact-attestations-is-generally-available/) (GA 2024);
  - test selection: [Launchable/CloudBees](https://www.cloudbees.com/newsroom/cloudbees-acquires-launchable-to-boost-genai-efforts-across-devsecops);
  - risk-thresholded approval: [Cursor PR Routing & Approval](https://cursor.com/docs/approval-agents).
  - Sentinel sampling would take any of them a quarter to add.
- **Evidence 3/10.**
  - The discovery and gate results use synthetic Beta(8,2) vs Beta(1,10) scores, which separate at AUC 0.99988.
  - Replay correctness is enforced by `assert decision==truth`.
  - The pilot is 362 traces from 2024-era Llama agents.
  - E6 is the only real-data support.
- **Founder fit 5/10.** The statistical rigor and kill criteria are exceptional. What's missing is hermetic-execution security work and a sales motion.
- **Fundability 2/10.** It reads as a CI feature in a category VCs call saturated, with no customers. Its honest output tells buyers to automate *less*.

**What E4–E6 change.**
- E5 makes the fast lane the money question.
- E6 shows sentinels stop drift: 2.35% vs 3.37% in-lane failure, and 1.4 vs 12.2 escapes per 1,000 PRs. But it fast-tracked 6.4% of PRs against 29.9% in hindsight, and the lane stayed shut through February and March. It ran on 188,704 pooled PRs and used none of `receipts.py`, `merkle.py` or the gate.
- Net: E6 strengthens the sentinel idea and weakens this product.

## 3. Fatal flaws
1. **No defensible core, and the README's own kill criterion is met.**
   - Replay-all, which is CI on the current artifact, is right on all 14 known fixtures by construction. Receipts saved 3 replays, about 0.14 s in total.
   - What a receipt certifies (green tests after the last edit) has within-task AUC 0.49–0.50 inside Claude Code, Codex and Cursor (D1 `predictability.json`).
2. **The statistics have no deployable regime.**
   - Measured detectors run AUC 0.66–0.78. The gate's contract (precision ≥90%, escape ≤0.1%) is infeasible at a 1% prior for any binormal scorer at AUC ≤0.95, even with infinite labels.
   - Real base rates are 4.8% (E6), 9.9% (E5) and 44.6% (D1).
   - In the AIDev test window, the median deployment had 2 PRs in 182 days. Only 1 of 23,697 deployments reached the 5,337 negatives needed at a 1% prior, and none reached 53,868.

## 4. Fixable flaws
1. **Receipts are forgeable from the workspace.**
   - `run_contract` runs `-m unittest` with cwd and PYTHONPATH set to the agent's workspace, and hashes only declared paths.
   - A 4-line `unittest.py` or `sitecustomize.py` returned `status=pass, tests_run=8, receipt_matches=True` for a failing `app.py`. Both attacks I tried worked.
   - Fix: run `python -I` in a fresh container from a full-worktree snapshot, or delegate to hosted CI plus attestations. Keep both attacks as regression tests.
2. **Synthetic detectors.** Refit `run_budgeted_audit.py` and `risk_gate()` to the E5 and D5 score distributions. Replace top-k plus uniform sampling with probability-proportional sampling.
3. **Wrong buyer.** A platform team won't pay to auto-approve 6% when it already auto-approves 20–58%. Sell sentinel streams as change-management audit evidence to the SOC 2/SOX control owner. Intercom had Schellman validate exactly this evidence.
4. **Wrong outcome.**
   - Buyers track reverts (PostHog 0.2%; Intercom 0.22–0.53% for AI-authored code), and that is the truly rare tier.
   - The repo has no revert labels. Mine revert commits for the AIDev repositories.

## 5. Overclaims
- **"500 targeted + 500 random find 79.58."** That needs the AUC-0.9999 detector. At AUC 0.72–0.78 the same budget finds 4.7–7.4. On real AIDev PRs with E5's score, a 1% budget finds 273.6 vs 124.7, a 2.19× lift rather than 76×.
- **"RMSE is 0.05751 percentage points, versus 0.10630 for random auditing."** This reverses with realistic detectors: 0.135–0.144 vs 0.097pp in simulation, and 1.19 vs 0.84pp on real data.
- **"A simultaneous-bound gate deploys in 149/200 trials."** That is an artifact of the synthetic scorer. E5's best real lane runs at 3.6%, which is 36× the 0.1% escape contract.
- **"Receipts/replay approve none."** That result is asserted in code and forgeable (§4.1).
- **"The live controller held its target in every test month, at every target and audit rate"** (E6).
  - It judges the controller's success month by month but set-and-forget's failures by two-week period ("5 of 7").
  - At two-week granularity, the τ=2% controller ran at 2.7–2.9% against a bound of 1.68% in 1 of its 2 open periods.
  - The design selected for testing also broke its target in 1 of its 2 open dev periods.
  - RESULTS attributes the dev failures (72 of 94 open periods) to "the more permissive designs", but the count spans all 18 dev designs.
- **"Informative after 3–5 PRs."** Failure AUC there is 0.635, and the repo's all-agent record reaches 0.648. That is repo signal, not agent signal.
- **"Trace features help in this pilot."** The paired p is 0.049 over 5 folds. Pooled AUROC is 0.556, or 0.454 after temperature scaling.

## 6. What would change my mind
- **Signal:** a team auto-approving ≥1,000 agent PRs a month pays ≥$2K/month for a 60-day pilot.
- **Threshold:** a 10% random re-review of its existing auto-approved lane finds escapes at ≥2× that lane's revert rate.
- **Kill:** escapes below 1× the revert rate, or no signature within 90 days.

## 7. Steal
The E6 control loop:
- sentinels with logged inclusion probabilities and 1/π weights;
- re-certification every 14 days with abstention;
- the right-censoring lag (failing PRs close later: a median of 1.2 vs 0.4 days);
- the zero-FP sizing formula, used as a sales calculator ("certifying τ costs N audits").

## 8. Three weakest numbers or inferences, and their fixes
1. **79.58 found, and the HT RMSE advantage.**
   - I ran the $0 fix: on real AIDev data it gives a 2.19× lift, with HT 42% worse than uniform sampling.
   - Next: publish the break-even AUC and sample with π_i ∝ √risk.
2. **"Approve none" (14/14).**
   - Fix: ≥50 author-blind fixtures that include environment attacks (shadow modules, sitecustomize, conftest.py, PATH), run with `python -I` in a fresh container.
   - Threshold: 0 unsafe accepts.
3. **E6 "held its target".**
   - Fix: rolling-origin replays, with test windows starting monthly from 2025-06 to 2026-01, reporting bound violations over ≥20 open periods. Threshold: ≤10%.
   - Also run unpooled, per-owner replays for the 17 owners with ≥1,000 PRs in the test window, and count how many can open any lane.

```json
{"path": "/home/user/truth-quotient/research/ideation/round1/audits/friend_evidence_budget__dd.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["No defensible core and the README's own kill criterion is met: replay-all (CI on the current artifact) is correct on all 14 known fixtures by construction; receipts saved 3 replays (~0.14 s); the receipted signal (green after last edit) has within-task AUC 0.49-0.50 in Claude Code, Codex and Cursor (D1); receipts, attestations, test selection and risk-thresholded approval already ship (ThruLine, claimproof, Codex, GitHub, Launchable/CloudBees, Cursor) and Vercel/Intercom/PostHog built fast lanes in-house", "Statistics have no deployable regime: synthetic detectors are AUC 0.9999 vs measured 0.66-0.78; the gate contract (precision >=90%, escape <=0.1%) is infeasible at a 1% prior for any binormal AUC <=0.95; base rates are 4.8-44.6%, not 0.1%; median AIDev deployment has 2 PRs in 182 days, 1 of 23,697 reaches 5,337 negatives and none 53,868"], "top_fix": "Re-scope to the E6 sentinel control loop sold as change-management audit evidence for AI-approved PRs; delegate receipts to hosted CI plus attestations (python -I, full-worktree hashing); validate with unpooled per-owner and rolling-origin replays", "mind_changer": "A team auto-approving >=1,000 agent PRs/month pays >=$2K/month for a 60-day pilot in which 10% random re-review of its auto-approved lane finds escapes at >=2x its revert rate; kill at <1x or no signature in 90 days", "steal": "E6 loop: sentinels with logged inclusion probabilities and 1/pi weights, 14-day re-certification with abstention, right-censoring lag (failing PRs close later, 1.2 vs 0.4 days), zero-FP audit-sizing formula as a sales calculator", "overclaims": ["'500 targeted + 500 random find 79.58': needs AUC 0.9999; at AUC 0.72-0.78 it finds 4.7-7.4; on real AIDev data with E5's score, 2.19x lift (273.6 vs 124.7)", "'RMSE 0.05751pp vs 0.10630 for random': reverses under realistic detectors, 0.135-0.144 vs 0.097pp simulated and 1.19 vs 0.84pp real", "'gate deploys in 149/200 trials': artifact of the synthetic scorer; E5's best real lane runs 3.6%, 36x the 0.1% escape contract", "'receipts/replay approve none': asserted in code (assert decision==truth) and forgeable with a 4-line unittest.py or sitecustomize.py", "'live controller held its target in every test month' (E6): the tau=2% controller ran 2.7-2.9% vs a 1.68% bound in 1 of 2 open two-week periods; the selected design broke target in 1 of 2 open dev periods; 72/94 is all 18 dev designs, not only the permissive ones", "'informative after 3-5 PRs': failure AUC 0.635 vs 0.648 for the repo's all-agent record, so this is repo signal", "'Trace features help in this pilot': paired p=0.049 over 5 folds; pooled AUROC 0.556 (0.454 after scaling)"], "summary": "PASS. The README is numerically exact, but receipts, freshness checks, budgeted checks and thresholded approval are incumbent features, and receipts are forgeable from the workspace. The audit and gate results depend on an AUC-0.9999 synthetic detector: real data gives a 2.19x lift with worse HT error. E6 shows sentinels prevent drift (2.35% vs 3.37%) but certify only 6.4% of PRs, using none of this track's code. Steal the E6 control loop; don't fund evidence budgets."}
```

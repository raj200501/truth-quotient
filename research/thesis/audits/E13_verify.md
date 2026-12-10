# E13 independent verification

Verifier's re-implementation, written before reading `config_trials.py` or `grader_ranking.py`. Date: 2026-12-10.
Pre-registration md5 `cc4074953bf183c5056f55443abaf2e2` matches the one recorded in both result JSONs.
Every E13 result is exploratory: AIDev and Study D were both analysed before.

## Verdict
Every headline number reproduces. My own code gives the same Part A estimates to the last digit. In Part B it matches
within Monte Carlo error (per-pair correlation 0.99 or higher). I found no leak, no overlap between bake-off runs and
truth runs, and no pair chosen on outcome. All four hypotheses hold by their pre-registered rules.

Three results are weaker than the summary reads:
- H2 holds only because the failure rate is counted per closed PR. Counted per PR with human feedback, as T5's own
  arithmetic does, the median MDE is 4.97 points and H2 fails.
- H1's failure-report leg is 2 of 6 owners, and both vanish under the author-aware label. The merge-rate leg (6 of 6)
  carries H1.
- H3's task-bootstrap CI (+6.3 to +24.4) does not exclude a gap below 10 points. A system-level bootstrap (not
  pre-registered) includes 0.

H4 is robust.

## Recomputed vs claimed
My scripts were run from a local scratch folder and are not in the repository (see Reproduction). "Match" means equal at the reported precision.

**Part A (test quarter, PRs opened 2026-01-01 to 2026-03-31, closed PRs)**

| Quantity | Builder | Verifier | Status |
|---|---|---|---|
| Eligible owners | 6 (dotnet, gastownhall, github, microsoft, nodetool-ai, openclaw) | same 6 | match |
| Pairs without a within-repository estimate | 0 | 0 | match |
| fail: DL tau / mu (points) | 4.6 / −2.4 | 4.61 / −2.43 | match |
| fail: Q-profile 95% CI for tau | 5.2–32.5 | 5.17–32.46 | match |
| fail: owners with \|shrunk D\| ≥ 4 / posterior P ≥ 0.5 | 2/6, 2/6 | 2/6, 2/6 (gastownhall, openclaw) | match |
| merged: tau / mu | 3.1 / −10.7 | 3.13 / −10.69 | match |
| merged: CI for tau | 0–21.8 | 0–21.77 | match |
| merged: shares | 6/6, 6/6 | 6/6, 6/6 | match |
| Union of fail and merged | 6/6 | 6/6 | match |
| Union with mu fixed at 0 | 4/6 | 4/6 (fail: gastownhall, openclaw; merged: github, nodetool-ai, openclaw) | match |
| Repository × month: fail, merged | 2/6, 6/6 | 2/6, 6/6 | match |
| fail_other: tau, share | 1.0, 0/6 | 0.98, 0/6 | match |
| Median MDE, fail | 2.78 | 2.775 | match |
| Volume bands (1000–1999 / 2000–4999 / ≥5000) | 2 / 3 / 1 | 2 / 3 / 1 | match |
| Median MDE, merged | 5.13 | 5.125 | match |
| Median MDE, fail among feedback PRs | 4.97 | 4.967 | match |
| Secondary (Aug–Dec 2025): eligible, k, union, MDE | 2, 1, 1/2, 2.24 | 2, 1, 1/2, 2.245 | match |

Per-owner D, SE, shrunk D and posterior P all agree to 4 decimals (variance uses (x+0.5)/(n+1) in both).
The first-run JSON (`config_trials_run1.json`, kept in the local scratch folder) equals the final one, except for the fields that
changes_after_test says were added. The hypotheses block is identical.

**Part B (Study D, 750 within-cohort pairs, 174 report-writing pairs)**

| Grader, pair set | N | Builder | Verifier |
|---|---|---|---|
| G-claim, report pairs | 25 / 50 / 100 | 0.404 / 0.406 / 0.418 | 0.417 / 0.404 / 0.419 |
| G-hidden, report pairs | 25 / 50 / 100 | 0.289 / 0.242 / 0.216 | 0.299 / 0.239 / 0.224 |
| G-receipt, all pairs | 25 / 50 / 100 | 0.485 / 0.498 / 0.503 | 0.490 / 0.495 / 0.503 |
| G-hidden, all pairs | 25 / 50 / 100 | 0.185 / 0.160 / 0.147 | 0.189 / 0.162 / 0.147 |
| Pairs with ≥ 1 non-tie repetition, all pairs | 25 / 50 / 100 | 692 / 713 / 738 | 692 / 715 / 737 |

- **H3 gap at N = 50.** The builder has +16.3 points, CI +6.3 to +24.4. I get +16.5 and +16.6 in two runs. My task
  bootstrap (200 replicates × 300 repetitions, lighter than the builder's 1,000 × 1,000) gives +9.4 to +25.7.
- **H4 gap at N = 50.** The builder has +33.9 points, CI +27.6 to +38.8. I get +33.3 and +33.9. My bootstrap gives
  +28.2 to +38.8.
- **Pair-level sensitivity at N = 50, with full-data truth.**

  | Grader, pair set | Builder | Verifier |
  |---|---|---|
  | G-hidden, all pairs | 0.067 | 0.066 |
  | G-receipt, all pairs | 0.496 | 0.494 |
  | G-claim, report pairs | 0.379 | 0.383 |
  | G-hidden, report pairs | 0.100 | 0.098 |

- **Per-pair agreement at N = 50 (750 pairs).** My full-data truths equal the builder's exactly. The correlations of
  per-pair wrong-pick rates are 0.998 for G-hidden, 0.992 for G-receipt and 0.998 for G-claim. The mean absolute
  differences are 0.008, 0.018 and 0.012.
- **Same-model contrasts.** My pick shares are within 0.03 of the builder's for G-claim, G-receipt and G-hidden in all
  11 contrasts.
- **Leakage.** I shuffled resolved within each task (60 pairs, 200 repetitions, N = 50). The G-claim and G-receipt
  winners were identical, and 54% of G-hidden winners changed. This matches the builder's result.
- **AI reviewer.** D8, 18 systems, 457 runs: Spearman rho 0.252 (p = 0.312). This matches. Both answer-key md5s match
  the local answer-key files.
- **Not recomputed by me:** G-consensus, its leakage check, and the D5 PR-view figure of 0.53.

## Deviations, ranked
1. **H2 depends on a logged denominator choice, and it flips under T5's own denominator.** The primary fail rate is
   per closed PR, so base rates are low (2.0% at github and 2.2% at nodetool-ai). That shrinks the MDE in points.
   - Per PR with human feedback (T5 §10's arithmetic), the median MDE is 4.97 points and H2 fails.
   - Relative to the base rate, the primary MDEs are 20–116% (median about 33%).
   - The pre-registration did not fix the denominator. The builder logged the choice and disclosed it (caveat 2).
     This is not a protocol breach, but it is the most consequential choice in E13.
2. **The same-model contrast table ignores the pre-registered 3-point tie rule.** Four of the 11 contrasts differ by
   less than 3 points in full-data resolve:
   - Opus 4.8 Claude Code high vs Junie (1.5 points);
   - GPT-5.5 Codex CLI vs SWE-agent-style (1.5);
   - effort low vs medium (2.3);
   - effort medium vs high (2.7).

   Under the pre-registration these are ties and no pick there is "wrong". So the summary's "both pick medium wrongly
   against high" is not a wrong pick by the study's own definition.
3. **Several modal picks are close to a coin flip but are reported as definite right or wrong.**
   - Receipts: medium vs xhigh 0.509 vs 0.491; high vs xhigh 0.547.
   - Claims: high vs xhigh 0.594.
   - 4-way pick: claims choose medium in 45% of repetitions and xhigh in 33%; receipts choose medium in 38% and
     xhigh in 35%.
4. **H3's CI does not exclude a gap below the 10-point margin.** The lower bound is +6.3. The rule (point ≥ 10 and CI
   excludes 0) is met. A system-level bootstrap I added (resampling the 25 report-writing systems; not
   pre-registered) gives −1.4 to +33.9. H4's system-level CI is +24.1 to +42.7.
5. **The fail leg of H1 is fragile.** It is exactly 2 of 6 owners, the minimum for 25%.
   - Dropping gastownhall or openclaw leaves 1/5.
   - The pre-registered sensitivity fail_other gives 0/6.
   - Not a breach: the pre-registration made fail primary.
6. **The DL tau lies below its own Q-profile CI.** This is an estimator mismatch at k = 6, not a bug. The
   Paule–Mandel tau (11.35 points, inside the CI) raises the fail share to 3/6, so DL is the conservative choice here.
7. **The answer keys live outside the repository, for blinding.** They match the recorded md5s today. If they are
   lost, the reviewer block cannot be rerun.
8. **Minor, logged:**
   - G-consensus keeps empty-patch runs, unlike consensus.py's evaluation.
   - Common random numbers are shared across pairs.
   - The secondary period scales thresholds by 5/3 but not the 10-PR cell minimum.

## Pre-registration fidelity
- **Part A eligibility.** ≥ 1,000 PRs and ≥ 2 products with ≥ 50 PRs, with periods by opening time. This is as
  pre-registered and as E10 does.
- **Within-repository estimate.** Cells need ≥ 10 PRs per product, with inverse-variance weights. The owner's
  estimate is its largest-volume estimable pair. As pre-registered.
- **Tau and shrinkage.** DerSimonian–Laird tau, normal-normal EB shrinkage with mu plugged in, and posterior
  P(\|D\| ≥ 4). As pre-registered.
  - The union over fail OR merged is the reading of "in fail or merged".
  - T5 §11.2 itself says "in merge or rework", so including merged matches T5.
- **MDE.** (z.975 + z.8)·sqrt(2p(1−p)/(V/2)) at the owner's own base rate and quarterly volume. Correct formula.
  T5's pooled variant gives a median of 2.52.
- **Repository × month check and secondary period.** Done as pre-registered.
- **Part B tasks.** N tasks are drawn without replacement from the pair's common tasks. Every system ran every task
  of its cohort, so the pairs are the 750 within-cohort pairs.
- **Bake-off and truth runs are disjoint.** One bake-off run is drawn per system per task. Truth for a bake-off task
  uses that system's other n−1 runs; truth for other tasks uses all runs. I confirmed this in the code
  (`held = (tm·n − r)/(n−1)`) and in my own implementation.
- **Ties, exclusion and wrong picks.** Grader ties are broken at random. Repetitions with \|truth\| < 3 points are
  excluded. A wrong pick is a winner with negative truth. 1,000 repetitions. Bands 3–5, 5–10 and ≥ 10. All as
  pre-registered.
- **Bootstrap.** Tasks are resampled within cohort with replacement, and the whole N = 50 simulation is rerun. As
  pre-registered.
- **Graders.**
  - G-claim and G-receipt import `analyze.load()`'s assure_nd and trace_pass verbatim.
  - The report-writing set is report rate ≥ 0.5, which gives 25 systems, as in D5 and D8.
  - G-consensus is D6's all_other_systems score.
- **Same-model contrasts.** The harness rows come from tq_psychometrics' Q5 list, and the effort sweep is Opus 4.8
  low, medium, high and xhigh. As pre-registered, except that the tie rule is not applied (Deviation 2).
- **changes_after_test.**
  - Part A: two reporting-only additions, verified against the first-run JSON.
  - Part B: a profile run that printed H3 and H4. Its implementation choices are identical to the final run's, and
    its design is the same apart from the reduced repetition counts.

## Leaks
- **No grader reads resolved.** The leakage test is mechanical, because every draw is value-independent and the
  graders come from columns that do not include resolved. It passes in the builder's run and in mine.
- **No overlap between truth runs and bake-off runs.** The truth runs are the held-out runs. Truth is negatively
  coupled to the draw because the data are fixed. This inflates G-hidden's error most, so H3 and H4 are conservative
  on this point. Under full-data truth, which favours G-hidden, both still hold.
- **No pair is selected on outcome.** All within-cohort pairs enter. Exclusion happens per repetition on held-out
  truth, as pre-registered.
- **One-product dominance in Part A.** The minority product is small in most owners:
  - dotnet has 54 Claude Code PRs against 1,612 Copilot PRs, and its only qualifying cell has 12 Copilot PRs;
  - gastownhall has 77 Codex PRs;
  - github has 142 Claude Code PRs in its cells.

  Within-repository estimates rest on 1–4 repositories per owner, and for dotnet and microsoft on under 10% of their
  PRs.
- **What drives the 4-point share.**
  - **fail:** one large, precise owner (openclaw: −5.1 ± 1.2 points) and one owner whose minority arm is 77 PRs
    (gastownhall: −25.3 ± 5.6).
  - **merged:** the shrunk values of dotnet (shrink factor 0.05) and gastownhall (0.23) are mostly the prior mean of
    −10.7, not their own data. All six raw merged \|D\| are nonetheless ≥ 4.

## Simpler explanations
**Part A.**
- **Task mix.** Repository × month leaves both shares unchanged (fail 2/6, merged 6/6), but assignment inside a
  repository is still not random.
- **The fail differences are operator comments.** The fail label counts comments by the PR's own account. With the
  author-aware label fail_other, both owners drop to 0: gastownhall's shrunk D becomes +0.8 and openclaw's +1.6. The
  fail leg reflects how operators talk to each product, not failures reported by others.
- **The merged differences share one sign.** In all six owners the owner's main product is merged 6–33 points less
  than its secondary product (mu −10.7). That fits a workflow pattern (the main product is used for drafts and
  experiments) as well as an agent-quality gap. This data cannot separate the two.
- **Prior sensitivity.** Union shares stay between 4/6 and 6/6 under every variant I tried:
  - DL, Paule–Mandel, or alphabetical orientation (tau_merged 10.6, mu +0.7): fail 2–3/6, merged 6/6;
  - mu = 0: fail 2/6, merged 3/6;
  - no shrinkage: fail 3/6, merged 6/6.

  Leave-one-owner-out keeps the union at 5/5. H1 survives every variant. Its fail-only version does not survive the
  loss of either of its two owners.

**Part B.**
- **Near ties.**
  - G-hidden's errors concentrate in near ties: 0.37 in the 3–5 point band vs 0.11 at ≥ 10 points (N = 50, all
    pairs).
  - G-claim's errors concentrate partly: 0.50 / 0.37 / 0.31 across the three bands.
  - G-receipt's do not: 0.52 / 0.53 / 0.49.
  - In the 395 pairs with a full-data gap of ≥ 10 points, receipts pick wrong 47% of the time and hidden tests 1%.
- **Reports, not claims, carry G-claim's signal (exploratory).**
  - Restricting to systems with a report rate ≥ 0.5 does not fully remove the effect. Among the 25 systems, resolve
    rate correlates more with report rate (Spearman 0.41) than with claim rate (0.32).
  - If G-claim is recomputed as the confident-claim rate among runs that have a report, it picks wrong 65% of the
    time at N = 50, worse than a coin.
  - So G-claim's above-chance accuracy comes from whether a run ends with a report at all, not from what the report
    says.
- **Receipts carry no between-system signal (exploratory).** Spearman of system resolve rate vs trace_pass rate is
  −0.09 over all 52 systems, −0.37 over the 25 report writers and −0.38 in the multilang cohort.
- **Variance.**
  - No grader beats G-hidden on average at any N, in any band or pair set.
  - The cheap graders are near-deterministic within a pair. G-claim is wrong in > 90% of repetitions in 38 of 161
    report pairs and right in > 90% in 69. G-receipt is wrong in > 90% of repetitions in 116 of 713 pairs.
  - In 42% of report pairs, G-claim has a lower per-pair wrong-pick rate than G-hidden, because it is low-variance.
    A buyer cannot tell which pairs those are.
  - The real finding is bias, not noise. Proxy error does not fall with bake-off size (claim 0.404 → 0.418, receipt
    0.485 → 0.503 from N = 25 to 100), while hidden-test error falls (report pairs 0.289 → 0.216).

## What may and may not be claimed
**May claim (all exploratory):**
1. Six AIDev owners meet the eligibility rule in Q1 2026. In all six, the within-repository merge-rate difference
   between their two largest products is at least 4 points (raw and shrunk). T5's own kill criterion ("merge or
   rework") does not fire.
2. In 2 of 6 owners, failure reports per closed PR differ by ≥ 4 points. Both vanish when the PR's own account's
   comments are excluded.
3. At each eligible owner's Q1 volume, a 50/50 trial can detect a 2.8-point difference in failure reports per closed
   PR (median) and a 5.1-point difference in merge rate. Counted per PR with feedback, the detectable fail difference
   is 5.0 points.
4. In Study D bake-offs of 25–100 tasks, picking the better of two systems by their own test receipts was wrong about
   half the time (0.49–0.50), vs 0.15–0.19 for a hidden-test bake-off of the same size. Receipts did no better than a
   coin, even when systems differed by ≥ 10 points.
5. Among report-writing systems, picking by confident completion claims was wrong 0.40–0.42 of the time, vs
   0.22–0.29 for hidden tests. The gap grows with bake-off size, because claim errors are systematic and do not
   shrink with N.
6. In the three same-model harness contrasts with a gap of ≥ 3 points, receipts picked the worse harness in all
   three. Claims were right in 1 of 2 applicable.
7. Re-implemented independently, every headline number reproduces. No leak was found.

**May not claim:**
1. That configuration differences in AIDev are causal agent effects. Products are not randomized, and the merge-rate
   pattern has a workflow explanation.
2. That H2 shows trials are powered "at buyer volume" in general. It holds only per closed PR, and it fails per
   feedback PR (T5's arithmetic). It also assumes the owner randomizes all its PRs into two arms.
3. That the failure-report differences show agents fail differently inside organisations. They are operator
   comments.
4. That claims mis-rank by at least 10 points with confidence. The CI lower bound is 6.3, and across systems the gap
   is not distinguishable from 0.
5. That E13 shows AI-graded replay (Faros-style) mis-ranks. No AI grader was tested in the bake-off. The reviewer
   correlation (rho 0.25, 18 systems, outcome-sampled cases) is descriptive.
6. "Claims pick medium wrongly against high", or the Claude Code vs Junie and Codex CLI vs SWE-agent-style verdicts.
   These are ties under the 3-point rule.
7. Any generalisation beyond 6 owners, one quarter, and 52 systems on 221 tasks.

## What this means for T5 in a pitch
T5 survives its own kill test, but narrowly and mostly on merge rate.
- Every large AIDev organisation with two agents shows a merge-rate gap of at least 4 points between them, inside the
  same repositories. That means trials have something to find.
- There are only six such organisations. The gap may reflect how teams use each agent rather than the agent itself.
- Failure-report gaps disappear once you drop the operator's own comments.
- At these organisations' volumes, one quarter detects a 5-point merge-rate gap, not a 3-point one.

The anti-proxy half is the stronger result. On 52 real systems with hidden tests, a bake-off graded by the agents'
own test receipts picked the better system no more often than a coin, even when the systems were 10 points apart.
Making the bake-off bigger did not help. Grading by completion claims was wrong 4 times in 10, against 2 in 10 with
hidden tests.

Pitch line: "Your agents' self-reports cannot rank your agents. Outcomes can." Do not claim that AI-graded replay
fails. E13 did not test it.

## Reproduction
The verifier's scripts were run from a local scratch folder; they are not in the repository. Run each from the repository root with `nice -n 10 python <script>`.
- `partA.py`: my own Part A, written before reading the builder's code. It covers eligibility, within-repository and
  repository × month estimates, DerSimonian–Laird, the Q-profile CI, EB shrinkage, MDE, the feedback-denominator MDE
  and the secondary period. Runtime 5 s.
- `partA2.py`: Paule–Mandel tau, alphabetical orientation, leave-one-owner-out and no-shrinkage variants, read from
  the builder's per-owner D and SE (which my partA.py reproduces exactly).
- `partB.py [seed]`: my own bake-off for all 750 pairs at N = 25, 50 and 100 with 1,000 repetitions. It writes
  `partB_pairs.csv`. Runtime 12 s.
- `partB2.py`: per-system correlations, the 11 same-model contrasts, and a leakage shuffle on 60 pairs.
- `partB3.py [B]`: full-data-truth sensitivity, claim among reports, and the task bootstrap (B = 200 × 300
  repetitions). Runtime 4 min.
- The system-level bootstrap was an inline command over the builder's `per_pair_N50` table. It resamples systems
  within cohort, with 2,000 replicates for H3 and 1,000 for H4.

The builder's runs are `research/studies/E_agent_prs_in_the_wild/config_trials.py` (3 s) and
`research/studies/D_deployed_agents/grader_ranking.py` (250 s). The reviewer block needs the D5 and D8 answer keys, which
are kept outside the repository for blinding. Their md5s are 4020fc85… (D8) and 15ba4f7e… (D5).

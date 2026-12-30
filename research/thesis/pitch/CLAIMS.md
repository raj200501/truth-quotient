# CLAIMS: sources for every number and fact in the pitch drafts

This file covers YC_APPLICATION.md, ONE_PAGER.md and THREAD.md. Each claim is listed once, with where it is used and
the repository file and lines that support it.

**Which version of the repository.** Rows D4, D11, E10 and section F were updated on 30 Dec 2026 and cite `main` at
that date. The other rows cite line numbers at commit `7eb0439` (23 Dec 2026, 05:53 UTC), read with
`git show 7eb0439:<path>`. The branch `cand` (commit `26fe5bd`) has since been merged into `main`, and its engine
changes were validated again (E10).

**Abbreviations.**
- Drafts: **YC** = YC_APPLICATION.md, with its section number (§1–§11; "hdr" is the notes at the top). **1P** =
  ONE_PAGER.md, with its heading. **TH** = THREAD.md, with its post number ("hdr" is the notes at the top).
- Repository paths: **CC** = docs/CLAIM_CHECK.md. **PLAN** = research/studies/claim_check/PLAN.md. **STUDY** =
  research/studies/claim_check/README.md. **HUNT** = research/studies/claim_check/hunt/README.md. **TRIAL** =
  research/studies/claim_check/refactor_trial/README.md. **PILOTJ** =
  research/studies/claim_check/results/pilot_summary.json. **MEMO** = research/thesis/PITCH_MEMO.md. **THESIS** =
  research/thesis/FINAL_THESIS.md. **ECON** = research/thesis/ECONOMICS.md. **N15** =
  research/landscape/15-agent-gating-automerge.md. **N14** = research/landscape/14-compliance-audit-evidence.md.
  **NEO** = docs/NEO_APPLICATION.md. **MP** = mainprise/README.md. **README** = README.md (the repository root).
- **Derived** means arithmetic on cited numbers, shown in the row.

## A. Status: what does not exist yet

| # | Claim | Used in | Source |
|---|---|---|---|
| A1 | No customers, no customer pilots, no revenue | YC hdr, §6; 1P Status | NEO:61; README:81; README:321 |
| A2 | No waitlist, partner or paid commitment | YC hdr | NEO:61 |
| A3 | No organisation has run Mainprise | YC §6; 1P Status | README:178; README:321 |
| A4 | No customer has run Claim Check ("no customer has run either product") | YC §2; 1P Status | README:68 (Claim Check); README:321 (Mainprise) |
| A5 | Withdrawn (30 Dec 2026): the drafts no longer say whether the repository is private, since the founders are making it public; TH hdr asks to check that readers can install it before posting | — | — |
| A6 | Claim Check is free in CI, and no open-source license is chosen yet | YC §5, §6; 1P Product | README:68; MEMO:90-91 |
| A7 | Demand is untested | YC §2, §3, §10; 1P Wedge | README:59; MEMO:305 |
| A8 | Price and purchase intent are unvalidated | YC §5 | NEO:61; docs/PILOT_START.md:7 |
| A9 | Founder backgrounds go in only once confirmed; never infer a biography from a username | YC hdr | NEO:51 |
| A10 | The draft for another program has not been submitted, and preparing it accepts no terms | YC "Other portal questions" | NEO:83; NEO:87 |

## B. Claim Check: what it does

| # | Claim | Used in | Source |
|---|---|---|---|
| B1 | Coding agents label pull requests "refactor", "cleanup" or "perf" and write "no behavior change" ("no functional changes") | YC §1, §2, §11; 1P top line; TH 1 | CC:3-4; README:7 |
| B2 | It runs the old and the new version of each changed Python function on the same generated inputs, in a sandbox | YC §2; 1P Product; TH 1 | CC:3-6 |
| B3 | Three answers: a counterexample with a one-file repro script; "no difference on N inputs", which counts only if the inputs ran a changed line and is "not a proof"; "unknown" with the reason (async code, a changed signature, …) | YC §2; 1P Product; TH 2 | CC:8-14; README:27-29 |
| B4 | It says the claim is "contradicted on this input", never that the code is wrong; sometimes the new behavior is the better one | YC §2; TH 2 | CC:16-17 |
| B5 | It runs as one step in a GitHub workflow, or from the command line | YC §2; 1P Product | README:44-49; CC:344-361; CC:380 |
| B6 | The Action keeps one comment up to date, uploads the repro scripts, and fails the check on a tier-A counterexample (by default; `fail-on` changes it) | YC §2 | CC:363-367; README:49-53 |
| B7 | Tier A is the grade that fails the check by default. Tier B carries a caveat (a difference `==` does not see, such as dict order; an edge-case input; a stand-in; others) and is listed apart and folded in the comment | YC §2, §6, §8; TH 8 | README:37; CC:12; CC:403-404 |
| B8 | It checks modified and renamed definitions, plus *affected* ones: unchanged functions that read something the change altered (a constant, a class attribute, a decorator) | YC §8 | CC:86-90 |
| B9 | Slicing; installed packages load for real only where the sandbox's user and network layers are in force; a missing or unimportable package becomes a stand-in that refuses to be used; inputs that need it are set aside | YC §8 | CC:91-99; CC:213-216 |
| B10 | Inputs come from type hints, defaults, call sites, how the code uses each parameter, and constants in the code | YC §8; TH 4 | CC:100-103 |
| B11 | A second copy of the old version runs as a control; an input whose old result does not repeat is set aside, never reported | YC §8; TH 4 | CC:104-108 |
| B12 | Search phases: call-site inputs, a boundary sweep, generated inputs (Hypothesis) aimed at the changed lines, repeated calls, then edge cases; the seed is fixed | YC §8; TH 4 | CC:109-118; CC:169-171 |
| B13 | It compares the return value, the exception and whether `except` clauses still catch it, changes to arguments, the instance and module data, printed output, exit status, returned functions and context managers, and which objects are shared | YC §8; TH 5 | CC:172-178 |
| B14 | A difference is shrunk, re-run on three fresh copies of both versions, and written as a standalone script that a fresh process runs with a different hash seed; only differences that reproduce every time are reported | YC §8; TH 5 | CC:188-191 |
| B15 | "No difference" counts only if the compared inputs ran at least one changed line of each version | YC §2, §8; TH 5 | CC:13; CC:199-200 |
| B16 | The command line needs Python 3.12 or later, because of sys.monitoring, which shows which changed lines ran | YC §8 | CC:380 |
| B17 | Sandbox: as root, each run switches to the unprivileged `nobody` user in its own session and network namespace (no network), sets no_new_privs, and runs under limits on CPU time, memory, file size, open files and processes. An audit hook refuses file writes, sockets, fork, exec, subprocesses and ctypes. The hook alone is not a security boundary; the operating-system layers are. Without root, the user and network layers are skipped, and the result says which layers were in force | YC §8; TH 6 | CC:204-210 |
| B18 | The Action refuses to run under `pull_request_target`; its token goes only to the step that comments, which runs none of the pull request's code | YC §8 | CC:371-375 |
| B19 | The Action is tested on simulated pull-request events, not yet on GitHub's own runners | YC §6; TH 12, hdr | CC:376-378; README:53-54 |
| B20 | Limits: Python only; generated inputs can miss a rare input ("no difference" is evidence, not a proof); environment variables, files and the network are not inputs | YC §6; TH 12 | CC:275-279 |
| B21 | Differential testing is an old method (McKeeman, 1998); the check alone is not a moat | YC §4 | CC:408; README:58; MEMO:111 |
| B22 | Claim Check is a research prototype; "two working prototypes" means Claim Check and the Mainprise prototype | YC §6 | README:4; README:159 |
| B23 | 295 Claim Check tests and 22 tests for the Action; all pass on Python 3.12 and 3.13 from a clean checkout | YC §6 | CC:269-271 |
| B24 | The whole suite: 1,189 passed and 22 skipped in a fresh clone on 23 Dec 2026 (Python 3.12) | YC §6 | README:361 |

## C. The demo (THREAD post 3)

| # | Claim | Used in | Source |
|---|---|---|---|
| C1 | The demo pull request was written by us; it rewrites six helpers and claims no behavior change | TH 3 | README:11-12 |
| C2 | It finds a difference in five of the six, four outright and one only on an edge-case input | TH 3 | README:17 |
| C3 | `utcfromtimestamp` → `fromtimestamp`: local time instead of UTC | TH 3 | README:21; CC:55-57 |
| C4 | Slicing → `itertools.batched`: `[(-1,)]` instead of `[[-1]]` (tuples instead of lists) | TH 3 | README:22 |
| C5 | An added `lru_cache`: the dict one caller changed is returned to the next caller | TH 3 | README:23; CC:54 |
| C6 | `\W` keeps "ß", which `[^a-z0-9]` dropped | TH 3 | README:24; CC:55 |
| C7 | `fmean` raises `ValueError` on `[inf, -inf]` where `sum/len` gave nan (tier B: edge-case input) | TH 3 | README:25 |
| C8 | The loop turned into `sum()`: no difference on 400 inputs | TH 3 | README:27 |

## D. Validation on trusted code

| # | Claim | Used in | Source |
|---|---|---|---|
| D1 | All three validations use trusted code only: the standard library, code written for the tests, and refactors agents wrote for the trial | YC §6; 1P Evidence; TH 7 | CC:230-231; README:36 |
| D2 | The validations quoted were run again on the changed engine: the standard library at `2f5df1a` and again at `b8a6252`, the second pilot's engine, with every case the same; the hunt at `f58be1f`; the refactor trial was not run again | TH hdr | PLAN:501-507; PLAN:550-553; results/stdlib_validation.json |
| D3 | 80 standard-library functions from 28 modules, drawn at random, then screened to functions it can run | YC §6; 1P Evidence; TH 7 | CC:236; README:37 |
| D4 | 318 planted single-point changes; a reproduced counterexample for 242 (76.1%), 48 of them at tier A under the present rule (178 under the rule before it), last run at `b8a6252` | YC §6; 1P Evidence; TH 7 | README:40; CC:650; results/stdlib_validation.json |
| D5 | 242 of the 281 whose changed line ran in an input it compared (86.1%) | YC §6; TH 7 | CC:236 |
| D6 | Some planted changes cannot change behavior, so these are lower bounds | YC §6; 1P Evidence; TH 7 | CC:236 |
| D7 | Without input inference: 191 (60.1%) | YC §6 | CC:236 |
| D8 | No counterexample on any of 289 behavior-preserving rewrites (8 unknown), or on 160 functions compared with themselves (127 no difference, 33 unknown) | YC §6; 1P Evidence; TH 7 | CC:236; README:37 |
| D9 | Hunt: 340 old/new pairs written to fool it; not a held-out test, because earlier misses became engine fixes | YC §6; 1P Evidence; TH 8 | CC:237-239; README:38 |
| D10 | 11 labels corrected after reading the code | YC §6; TH 8 | CC:242-245; README:38 |
| D11 | 162 of 164 real differences found, 132 at tier A under the present rule (140 before it) | YC §6; 1P Evidence; TH 8 | README:41; PLAN:501-502 |
| D12 | No tier-A counterexample on any of the 176 behavior-preserving pairs; 56 of them got a tier-B counterexample with its caveat | YC §6; TH 8 | CC:247-248; HUNT:45 |
| D13 | Because tier B is this common on rewrites that are fine, the comment folds tier B away | YC §6; TH 8 | HUNT:49; HUNT:57-59 |
| D14 | Still missed: a renamed environment variable, and a `queue.SimpleQueue`'s contents | YC §6; TH 8 | HUNT:112-118; CC:278-282 |
| D15 | The refactor trial was pre-registered (its PREREG committed before any refactor existed) | YC §6; 1P Evidence; TH 9 | TRIAL:6; CC:256-257 |
| D16 | Six agents, all instances of one current model, refactored 60 standard-library functions in 120 tasks; they were told to keep behavior and could run their code; the functions are small (median 8 lines) | YC §6; TH 9 | TRIAL:90-91; TRIAL:93-94; TRIAL:130; CC:257-259; MEMO:103 |
| D17 | Of the 108 refactors that claimed unchanged behavior, Claim Check contradicted 1 (0.9%, 95% CI 0.2–5.1%), on an input outside what the docstring documents | YC §6; 1P Evidence; TH 9 | TRIAL:22; TRIAL:25-26; TRIAL:45-49; CC:259-260; README:39 |
| D18 | No difference in the other 107, 2 of them only after a checker defect the trial exposed was fixed | YC §6 | TRIAL:27-29; TRIAL:76-78; README:39 |
| D19 | Three reading-only AI reviewers of the same model approved all 108, the contradicted one included | YC §6; 1P Evidence; TH 9 | TRIAL:53-54; CC:263-264 |
| D20 | Their one request for changes found a difference Claim Check missed; with one case each, the trial cannot rank them | YC §6; TH 9 | TRIAL:55-59; CC:264-265 |
| D21 | On careful refactors of small functions, Claim Check almost always found no difference: evidence that the claims held, not proof | YC §6 | README:39; TRIAL:12 |

## E. The study on real agent pull requests

| # | Claim | Used in | Source |
|---|---|---|---|
| E1 | The first pilot ran on 22 Dec 2026 | YC §6, §7 | STUDY:3; STUDY:17 |
| E2 | Frame: 1,895 agent pull requests in AIDev with a refactor, cleanup, simplify or optimise title (the drafts say "refactors, cleanups or optimizations") | YC §6; TH 10 | PLAN:450-454 |
| E3 | The pilot drew 60 with a fixed seed, at most one per repository: 30 whose description states outright that behavior is preserved (tier A), 30 with a refactor-type title only (tier B) | YC §6; TH 10 | PLAN:457-462 |
| E4 | 19 of 60 reached a verdict (31.7%); the plan needed 24 (40%); KC1 fired; the funnel was published and no rate of contradicted claims | YC §6, §10, §11; 1P Evidence; TH 10 | PLAN:413-415; STUDY:3-5; PILOTJ:12-18; README:40-42 |
| E5 | KC1 was "set in advance": its exact rule was written before any pilot pull request was run. The plan was never frozen, so these drafts never call KC1 "pre-registered" | YC §6; 1P Evidence; TH 10 | PLAN:3-7; PLAN:385-393; PLAN:626-629 |
| E6 | What counts as a verdict: a counterexample of either tier, or no difference on 200+ compared inputs that ran 60%+ of the changed lines | (behind E4) | PLAN:387-390 |
| E7 | Main blockers, a breakdown made after the run: a stand-in for a missing package (15), no changed function to check (8), the old version raised on every generated input (6), async functions (3), the signature or kind of method changed (3) | YC §6; TH 10 | STUDY:32-41 |
| E8 | The checker's own failures cost at most 2 verdicts | YC §6 | STUDY:46-47 |
| E9 | The 60 are now the development set; the next measurement needs the validations run again, a revised plan and a fresh draw | YC §6; TH 11 | MEMO:191-192; PLAN:431-433; STUDY:62-63 |
| E10 | Engine work on the development set: running async functions; letting common packages load in the sandbox; installing packages a repository uses without declaring them; a load failure both versions share is no longer a counterexample; tier A also needs an input the old version accepted, or rejected by a check of the changed function's own, and every argument of a kind the code declares. **Merged and validated again** (hunt, standard library, self-check) before the second pilot's draw | YC §6; TH hdr (post 6 note) | PLAN:441-536 (revision 24, with each validation's commit); branch `cand` (tip `26fe5bd`) is merged into `main` |
| E11 | KC3: with fewer than 8 adjudicated counterexamples in merged tier-A pull requests (or if review bots had flagged half of them), Claim Check is presented as a feature of the holdout, not a product of its own | YC §2; 1P Wedge | PLAN:633-635; MEMO:100-101; MEMO:106-107 |
| E12 | If KC1 passes, the main sample runs next; every counterexample is adjudicated blind before any rate is published | YC §6; 1P Evidence, Next | PLAN:615-622; PLAN:626-629; PLAN:636-637 |
| E13 | Counterexamples go to maintainers as "the claim is contradicted on this input", with the repro script, never as a fault in the code, and never publicly before the maintainer can answer | TH 11 (version A), hdr | PLAN:638-640 |
| E14 | If KC1 fires, the funnel is published and no rate | YC §6; 1P Evidence; TH 11 | PLAN:626-629 |
| E15 | Part of the blocker is the sandbox itself: it refuses things some common packages do while they are imported (loading native libraries through ctypes, a writable temporary folder, changing environment variables) | YC §10 | STUDY:48-57; MEMO:188-190 |

## F. The second pilot (30 Dec 2026)

| # | Claim | Used in | Source |
|---|---|---|---|
| F1 | A fresh draw of 60 (none from a repository of the development set or the first pilot), under plan revision 24, committed before the draw; the draw was committed before any of its pull requests was fetched | YC §6; 1P Evidence; TH 11 | STUDY:69-78; PLAN:441 (revision 24) |
| F2 | 20 of 60 reached a verdict (33.3%), against the same bar of 24; KC1 fired again: funnel published, no rate | YC §6, §11; 1P Evidence; TH 11 | STUDY:80-94; results/pilot2_summary.json |
| F3 | Blind adjudication, set before the draw: two automated reviewers per distinct counterexample and a third where they differed; 3 of 15 tier-A counterexamples confirmed (20%; 95% CI 4.3–48.1%) | YC §6, §11; 1P Evidence; TH 11 | STUDY:103-115; results/pilot2_adjudication.json |
| F4 | The other 12 at tier A: 5 changes the pull request states, 5 inputs that do not fit the function's purpose (no or borderline), 2 both | YC §6; 1P Evidence; TH 11 | STUDY:117-122; results/pilot2_adjudication.json (`not_confirmed_why`) |
| F5 | The person check of a fixed 20% subset is still to do, and no counterexample has gone to a maintainer | YC §6 | STUDY:123-125 |
| F6 | Next: precision first (inputs that fit, stated changes), then reach; none of it started | YC §6; 1P Evidence; TH 11 | STUDY:129-135 |

The validations run again on the changed engine are in plan revision 24 (PLAN:501-512) and, for the standard library,
in revision 25. The drafts call the revised plan "committed before the draw", not "frozen" or "pre-registered": it
never became `PREREG.md`.

## G. The Mainprise holdout

| # | Claim | Used in | Source |
|---|---|---|---|
| G1 | Designation by commit-reveal HMAC-SHA256 under a published configuration hash (dates, share, cap, seed commitment, optional public beacon round, lane definition); after the period, anyone with the lane PR list and the revealed seeds can re-derive every designation | YC §1, §2, §8; 1P top line, Product | README:160-163; MP:13-21 |
| G2 | The buyer's own engineers do the audits | YC §1, §2; 1P Product | MEMO:202; NEO:61 |
| G3 | It reports escaped failures per 1,000 lane PRs with intervals, in stated units | YC §2, §8; 1P Product | README:165-166; MP:8-10 |
| G4 | Estimators: Hajek weights; Clopper-Pearson and Fay-Feuer intervals; an anytime-valid upper bound (confidence sequences, Robbins 1970; Howard et al. 2021) | YC §8 | MP:37-42 |
| G5 | Outcome label from metadata only: a revert within 30 days, a fix-forward, or main going red on the merge commit | YC §4, §8, §10 | README:164; MP:25-31 |
| G6 | Approval ledger: approvals and sole-approver merges per account, AI reviewer accounts marked | YC §6, §8 | README:167; MP:55-59 |
| G7 | It never approves, blocks or merges; keeps no code or comment bodies; never says a lane meets a budget | YC §2, §8; 1P Product | README:169-170; MP:69-81 |
| G8 | Self-hosted inside the buyer's perimeter, under the buyer's own read-only token | YC §2; 1P Product | MEMO:196-198 |
| G9 | A vocabulary guard keeps assurance words out of reports | YC §8 | README:170-171; MP:86-89 |
| G10 | Some teams let an AI reviewer's approval merge agent PRs with no human review | YC §2, §11 | MP:5-6; README:94-95 |
| G11 | Offline demo: a full report from synthetic data | YC §6; 1P Evidence | README:180-183; MP:100-101 |
| G12 | Replay: one large organisation's merged agent PRs in AIDev, Oct–Dec 2025, treated as an AI lane with a 10% simulated holdout; 131 of 1,368 designated; 9 escapes on a stand-in audit label; 68.7 per 1,000 lane PRs (95% interval 31.9–126.4); 85.7% had a human approval; not an approver's escape rate | YC §6; 1P Evidence | README:174-178; NEO:41 |
| G13 | K9 fired: no organisation (0 of 32) could show, with a holdout of 10% or less, that a 20% stand-in lane stays under 5 escapes per 1,000 agent PRs (label units); so estimates, not assurances | YC §3, §6; 1P Evidence | README:85-87; README:151-153; THESIS:382-383; NEO:45 |
| G14 | K8's network test (E12) fired: pooling organisations gave no earlier drift warning; so no network claims | YC §6; 1P Evidence | README:87-88; THESIS:381 |
| G15 | Kill criteria fired four times (KC1 in both pilots, K9, K8's network test), and each changed what we claim | YC §6; 1P Evidence | KC1: PLAN:413-415; K9, K8: README:85-88 |
| G16 | A randomized lane could be measured from its control group (exploratory replay of one public quarter) | YC §3 | README:139 |
| G17 | At 10,000 agent PRs a quarter, one quarter tells a lane at 5 escapes per 1,000 lane PRs from one at 50, not from one at 10; so a quarter can flag a lane running far over a budget, but showing that a lane meets one needs high volume and a lane far below it | YC §3, §10 | THESIS:178-180; THESIS:187-190; MEMO:208-212 |
| G18 | The approver picks its lane and nobody reviews lane PRs, so pre-merge proxies miss their escapes | YC §4 | THESIS:45-46 |
| G19 | Randomization makes the estimate unbiased by design | YC §4 | README:147-148 |
| G20 | A quarter not held out cannot be backfilled; the record belongs to the buyer (continuity, not a data asset we own) | YC §4, §10 | THESIS:305-308; MEMO:281-283 |
| G21 | The outcome label has no human reference yet; a pilot's 200-PR check (K5) would be the first | YC §10 | README:316; THESIS:374-377 |

## H. The research behind the idea

| # | Claim | Used in | Source |
|---|---|---|---|
| H1 | The research program ran on public data on 9–10 Dec 2026; AI coding agents did most of the analysis and writing; "independent checks" were by separate AI agents in the program, not outside parties | YC §3, §7 | README:110-112 |
| H2 | It began as a measurement of whether agents' own reports hold (the say-do measurement) | YC §3 | README:110-118; README:343 |
| H3 | Benchmark: 52 coding-agent configurations, 221 fresh 2026 tasks | YC §3 | README:113-114; research/RESULTS.md:11-12; research/RESULTS.md:170 |
| H4 | Runs that said done, claimed tests pass and had green tests failed the hidden tests 44.6% of the time (n = 7,809); computed once | YC §3 | README:120-123; research/RESULTS.md:191-192 |
| H5 | Blind AI reviewers passed about 3 in 10 failed completions (benchmark tasks; one reviewer model family and prompt) | YC §3 | README:131-132; research/RESULTS.md:29 |

## I. Price, market and money

| # | Claim | Used in | Source |
|---|---|---|---|
| I1 | Price (assumption): a 60-day shadow pilot at $10–15k; then $25k a year up to 10,000 agent PRs a quarter, $60k up to 40,000 | YC §5; 1P Market | MEMO:266-267; THESIS:323-324 |
| I2 | The buyer's audit time: about $5–42k a quarter on top of the fee (100–200 audits at $50–210 each; assumption) | YC §5, §10 | THESIS:191-192; THESIS:328-330 |
| I3 | The buyer's audit time must be counted in the economics | YC §5 | NEO:61 |
| I4 | Row A (assumption): 2,500 organisations at 5,000+ agent PRs a quarter in 2027, 5,000 in 2029; central case, grown from late-2026 counts | YC §5 | ECON:449 |
| I5 | Row B (assumption): 25% (2027) and 50% (2029) run a review-skipping lane | YC §5 | ECON:451 |
| I6 | Row C: 625 (2027) and 2,500 (2029) possible buyers | YC §5; 1P Market | THESIS:344-346; ECON:471 (2,500 × 25% = 625) |
| I7 | Row E: about $16–38M (2027) and $63–150M (2029) serviceable; none of the assumptions is sourced | YC §5; 1P Market | THESIS:344-347; MEMO:276-278. Derived check: 625 × $25k = $15.6M, 625 × $60k = $37.5M; 2,500 × $25k = $62.5M, 2,500 × $60k = $150M |
| I8 | Row F (assumption): a 10–20% share | YC §5; 1P Market | ECON:476-477, which uses 10–20% for another product's central case. Applying it here is our assumption |
| I9 | Row G: about $6–30M a year in 2029 | YC §5; 1P Market | **Derived**: 10% × $62.5M = $6.25M; 20% × $150M = $30M. Not in the repository |
| I10 | Measured: in public data for Jan–Mar 2026, 32 of 11,097 owners had 500+ agent PRs in the quarter; only one, GitHub itself, reached 5,000; private organisations are invisible | YC §5, §10; 1P Market | THESIS:340-341; MEMO:275-276; README:317-319 |
| I11 | The low and high cases in ECONOMICS differ about 1,000-fold | YC §5 | THESIS:347; MEMO:278 |
| I12 | The holdout alone is a niche; $100M ARR needs the second product (outcome-graded trials of coding agents for whoever owns agent spend, reusing the randomizer), which is unsized and has not run at any buyer | YC §5; 1P Market | THESIS:348-351; MEMO:226-229; MEMO:278-279; README:103-106 |
| I13 | The second product's test: if fewer than 2 of the first 3 pilots have a dispatch hook and an agent-spend owner willing to randomize, it stays a story | YC §5 | MEMO:239-241; THESIS:356-357 |
| I14 | Three paid pilots would bring $30–45k | YC §5 | **Derived**: 3 × $10–15k (MEMO:317) |
| I15 | Contradicted claims might become evaluation data for coding agents: a hypothesis, nothing built | YC §5 | README:63-65 |
| I16 | Licensing the failures audits find: about $0.13M a year | YC §5 | MEMO:259-260; ECON:541 |

## J. Competitors and the landscape

All of these come from landscape notes compiled on 8–9 Dec 2026 and not re-checked since (research/landscape/README.md:3
and :8; N15:3). The drafts name no AI company or product. Where a source names one, the drafts describe it instead.

| # | Claim | Used in | Source (dated in the note) |
|---|---|---|---|
| J1 | Since 28 Oct 2026, GitHub's AI reviewer's approval counts toward a repository's required approvals once an admin turns it on; off by default | YC §4, §9 | N15:7 |
| J2 | Ten other products approve or merge low-risk PRs | YC §4 | N15:7 (ten are listed) |
| J3 | Vendors publish pre-merge measures: GitHub's "no later human change request" (17 Nov 2026); an "agreement with humans" rate in which "a decision nobody responds to counts as agreement" | YC §4; 1P Problem | N15:9; N15:42 |
| J4 | Some AI review products run targeted tests and app flows in a sandbox (one generally available 16 Oct 2026); such checks run inside the gate vendor, on every PR, not as a sampled audit | YC §4 | N15:40; N15:96 |
| J5 | The closest: an observability company's auto-merge product, generally available 18 Nov 2026; the company announced a $110M Series B at $1B on 23 Mar 2026; a random-holdout setting would be a small addition, and GitHub could build the same | YC §4, §9 | N15:15; N15:42; N15:129 ("as an observability vendor") |
| J6 | Engineering-analytics vendors report change failures, rework and incidents at company level (pages of Feb–Oct 2026) | YC §4 | N15:58-59 |
| J7 | At least three engineering teams designed or proposed sampled audits of their own lanes (posts of 1 Jun, 8 Jul and 17 Nov 2026), each run by the lane owner: demand and build-it-yourself competition | YC §3, §4 | N15:75; N15:80-81; N15:84; N15:115 |
| J8 | Proof-based verification of AI code is funded: one company raised $200M (12 Mar 2026), another a $70M seed (29 Oct 2026); formal proofs, not sampling of production approvals | YC §4 | N15:101 |
| J9 | 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them (paper of 21 Aug 2026; data 1 Jan 2024–15 Apr 2026) | YC §3 | N15:14; N15:111 |
| J10 | Our test found no evidence that this review is softer, and cannot see a gap under about 10 points | YC §3 | MEMO:232-233; MEMO:250 |
| J11 | The methods are classical; role-played red-team estimates: GitHub 20–28 engineer-weeks, a buyer about $16k | YC §4, §10 | THESIS:295-297 |
| J12 | What there is at seed: neutrality (no approver or agent to sell), the method in public, speed to the first paid pilots | YC §4, §10 | THESIS:316-317; MEMO:283-284 |

## K. Why now, and demand signals

| # | Claim | Used in | Source |
|---|---|---|---|
| K1 | Agents started more than 40% of GitHub PRs in September 2026, 110 million in that month, counting only agents GitHub can detect | YC §9, §11; 1P Problem | N15:12; N15:116; ECON:99 |
| K2 | At least six companies have published that 19% to over 60% of their PRs or merges skip human review (one post now offline) | YC §3, §9; 1P Problem | README:94-95; THESIS:33-36 |
| K3 | A 2026 survey (n = 377, fielded Sep–Oct 2026): 22% track escaped defects | YC §3 | N15:13; N15:120 |
| K4 | A 2026 study (15 Oct 2026): 61.1% of 239 practitioners report higher evidence requirements for AI-authored PRs | YC §3, §9 | N15:113 |
| K5 | The AICPA's draft SOC 2 criteria add AI points of focus; comments until 15 Jan 2027; would apply to engagements beginning on or after 31 Dec 2027 | YC §9 | N15:106 |
| K6 | At the median customer of an engineering-analytics vendor, AI was the only reviewer on 0.9% of merged PRs (12.8% at its "leading" customers; data through Nov 2026) | YC §9 | README:96-97; N15:12; N15:119 |
| K7 | An approval vendor's compliance guidance (3 Dec 2026) recommends auto-approve, "not Auto-merge, for repositories in scope of an audit", and calls auto-merge "the hardest point to defend in an audit" | YC §9 | N14:117; N15:104 |
| K8 | The case for now is soft | YC §9 | MEMO:301-303; THESIS:285-291 |
| K9 | An approval does not tell the engineering lead how many changes got through | YC §11; 1P Problem | NEO:77; README:3 |

## L. Plan, kill criteria, team and history

| # | Claim | Used in | Source |
|---|---|---|---|
| L1 | K1: fewer than 3 of 20 qualified leaders sign a $10k+ paid pilot by 23 Feb 2027; kill criteria are tests set in advance that stop or change the plan | YC §3, §6 | THESIS:369; MEMO:305; README:85 |
| L2 | K4: SOC 2 firms' view of independent re-review | YC §4 | THESIS:372-373 |
| L3 | Our plan: 20 conversations with leaders who run an AI approver on 5,000+ agent PRs a quarter by 18 Jan 2027; five SOC 2 firms' answers by 12 Feb; three paid 60-day shadow pilots, signing deadline 23 Feb; a decision memo against every kill criterion on 8 Mar 2027 | YC §6; 1P Next | THESIS:409-421; MEMO:311-317 |
| L4 | A role-played buyer expects a 6–10 week security review for a vendor without a SOC 2 report; the plan assumes 3 weeks for a self-hosted, read-only tool | YC §10 | MEMO:299-300; THESIS:395-397; THESIS:411-412 |
| L5 | Two technical founders, GitHub raj200501 and anirudhs1010 | YC hdr; 1P Team | README:89; MEMO:288 |
| L6 | Gaps: enterprise selling, relationships with SOC 2 audit firms, a vendor security posture | 1P Team | MEMO:289-290; THESIS:394-397 |
| L7 | anirudhs1010 built `tq debt`, which writes a change only when Rattle proves it: 602 functions on 11 packages (about 12,500 tests, same outcomes), 806 on Python 3.13's standard library (42,206 tests, same outcomes), 2,571 of 2,981 functions changed by Ruff's safe fixes (one refusal was a wrong fix); not yet measured on agents' pull requests | YC §8; 1P Product | docs/DEBT.md; docs/debt/real.md |
| L8 | Work in the repository began on 9 Dec 2026 | YC §7 | First commit on `origin/main`: `fe92591`, 2026-12-09 01:33 UTC (`git log --reverse origin/main`); README:110-111 |
| L9 | Claim Check began on 13 Dec 2026 | YC §7 | PLAN:3; MEMO:86 |

## M. How the wedge leads to the business

| # | Claim | Used in | Source |
|---|---|---|---|
| M1 | Claim Check is the free wedge; the holdout is what a buyer pays for | YC §1, §2, §5; 1P top line, Product | README:3-5; MEMO:86-110; MEMO:196 ("the first paid product") |
| M2 | A developer sees it on their own pull requests from the first day, with no sales cycle and no code leaving their CI; it starts a per-repository record of whether agents' claims hold (a design intent: no customer has run it yet, README:68) | YC §2; 1P Wedge | MEMO:108-110; README:58-59 |
| M3 | What it misses or cannot check ("no difference found", "not checked") is where the lane's risk lies, and that is what the holdout measures | YC §2; 1P Wedge | README:60-63; MEMO:109-110 |
| M4 | We expect teams that let agents merge without review to need the holdout's number; that demand is untested | YC §2; 1P Wedge | README:58-60 |

## Claims left out because the repository does not support them

- **Named tools that run behavior-diff checks on pull requests.** The README, CC and MEMO name some (README:54-56;
  CC:414-427; MEMO:111-112; MEMO:251), but no landscape note covers them with a dated source. The drafts say only that
  differential testing is old and is not a moat.
- **"Pre-registered" for KC1.** The study plan was never frozen (PLAN:3-4). The drafts say "set in advance". The
  refactor trial was pre-registered, and the drafts call it that.
- **That nobody else offers an independent holdout.** N15:10 and N15:88 report finding none as of 9 Dec 2026, and
  README:101-103 repeats this, adding that searches cannot show absence. But NEO:57 and
  research/landscape/13-evidence-budget-competitive-update.md:27 and :35 advise against absence or uniqueness claims
  in a pitch, so the drafts leave this out.
- **That vendors' reviewers favour their own agents.** Not established (NEO:57; MEMO:232-233). The drafts say so.
- **Any developer adoption, demand or conversion from Claim Check to the holdout.** Nothing in the repository shows
  this. The drafts call it an expectation and say it is untested (README:59).
- **That anyone outside can install Claim Check today**, until the install line has been tried from a machine that
  is not ours.
- **Founder names, backgrounds, roles, time worked together and full-time status.** Left as placeholders.
- **The pilot's counterexample counts** (PILOTJ:47-48). None are adjudicated, and STUDY:58-60 says they must not be
  quoted as a rate, so the drafts do not quote them.

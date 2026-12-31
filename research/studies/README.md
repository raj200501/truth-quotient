# Studies

Code, results JSON and READMEs, one folder per study. [`research/RESULTS.md`](../RESULTS.md) is the source of truth
for every number; where a study README differs, RESULTS.md governs. Raw data and caches live in the gitignored
`data/` folder and are not in the repository; the study READMEs (A, D, E, F) say how to rebuild them.

| Folder | Written | Status |
|---|---|---|
| [`A_report_fidelity/`](A_report_fidelity/) | 2026-12-09 | Historical: 2024-era Llama-3.1 SWE-agent runs. Frontier agents differ (RESULTS.md D1). RESULTS.md "Study A". |
| [`D_deployed_agents/`](D_deployed_agents/) | 2026-12-09 to 12-10 | Current: RESULTS.md D1–D9 and E13. D9 (`D9_PREREGISTRATION.md`, `D9_PROTOCOL_NOTE.md`) is reported in RESULTS.md; its independent check is in `D_deployed_agents/audits/`. |
| [`E_agent_prs_in_the_wild/`](E_agent_prs_in_the_wild/) | 2026-12-09 to 12-10 | Current: RESULTS.md E1–E14. `audits/` holds the independent checks. E15 (`E15_PREREG.md`) is pre-registered and not yet reported. |
| [`F_customer_service/`](F_customer_service/) | 2026-12-09 | Current: RESULTS.md "Study F". |
| [`rare_event_assurance/`](rare_event_assurance/), [`merkle_uncertainty/`](merkle_uncertainty/) | 2026-12-08 (US Central; 9 Dec UTC) | anirudhs1010's evidence-budget and receipt-freshness work, under the old working name. Not summarised in RESULTS.md. |
| [`shortcut_certification/`](shortcut_certification/), [`change_verification/`](change_verification/), [`operation_optimality/`](operation_optimality/) | 2026-12 | anirudhs1010's Lean verification work (code in `tq/certify.py`, `tq/verify_change.py`, `tq/lean/`). Not summarised in RESULTS.md. |
| [`sliced_extraction/`](sliced_extraction/README.md) | 2026-12-12 | Lean track: how much real code the sliced extractor reaches (10 open-source repositories, parsed only). Not summarised in RESULTS.md. |
| [`optimize_in_the_wild/`](optimize_in_the_wild/README.md) | 2026-12-12 to 12-15 | Lean track: `tq optimize` on real codebases (22 repositories scanned, three hand-adapted top-k sites run in local clones). Exploratory. Not summarised in RESULTS.md. |
| [`security_verification/`](security_verification/) | 2026-12-12 | Security track prototype: path traversal on an owned fixture (code in `tq/security.py`, `tq/lean/PathSafety.lean.inc`). Not summarised in RESULTS.md. |
| [`claim_check/`](claim_check/README.md) | 2026-12-13 to 12-30 | Claim Check engine validation: planted changes in the standard library, a 340-pair adversarial hunt, and a pre-registered refactor trial in which AI agents refactor held-out standard-library functions (trusted code only; 1 of 108 claims contradicted, all 108 approved by AI reviewers). The study on AIDev agent pull requests stopped at its second pilot: 19, then 20, of 60 reached a verdict, and `PLAN.md` needed 24; blind review confirmed 3 of the second pilot's 15 tier-A counterexamples. Not in RESULTS.md. |
| [`loop_shapes/`](loop_shapes/README.md) | 2026-12-22 | Lean track: what real loops compute, eight generic loop shapes proved in Lean, and how many loops in 10 repositories and in a sample of AIDev agent pull requests they reach (about 3%). Exploratory. Not summarised in RESULTS.md. |
| [`rattle_port/`](rattle_port/README.md) | 2026-12-22 | Exploratory: the top-k exact boundary checked in AnTT, the proof checker of Anthropic's research-preview language Rattle; two small Rattle crates for it, over numbers and over posts, proved by Rattle (compiler bootstrapped to stage 2 only), the first also model-checked in TLA+. Not cited elsewhere. |

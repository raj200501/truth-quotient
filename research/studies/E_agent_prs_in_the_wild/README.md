# Study E: the say-do gap in production, 361k agent-authored pull requests

*Status (2026-12-10): current. `research/RESULTS.md`, Study E (E1–E14), is the source of truth; where this README differs, RESULTS.md governs.*

**Data:** AIDev (`hao-li/AIDev`, public). Raw tables are downloaded to the gitignored `data/raw/aidev/`, and `extract.py`
builds the gitignored `data/cache/E/` (including `e4_features.parquet`). Neither is in the repository.
- 361,296 pull requests opened by coding agents on GitHub between 2024-12 and 2026-03.
- Agents: Claude Code 173k, Copilot coding agent 98k, Codex 63k, Cursor 13k, Devin 11k, Jules 3k.
- Includes reviews, comments, inline review comments and timeline events.

**Question:** do agents' claims in PR descriptions ("all tests pass", "verified") predict what humans later find? And
what does predict it?

## Results (details in `research/RESULTS.md`, Study E)
| Question | Answer | Script → output |
|---|---|---|
| Do "tests pass / verified" assurances predict fewer human-reported failures? | No: **+1.8pp more** (95% CI +1.3 to +2.3; base 10.3%), LPM with repository fixed effects, n=145k closed PRs with human feedback. On the most precise label +2.1pp (base 8.4%); on third-party reports alone +0.2 to +0.5pp (base 5.3%); see RESULTS.md Study E | `extract.py`, `analyze.py` → `summary.json` |
| Does disclosure carry information? | Yes: −3.5pp merge rate (CI −4.7 to −2.3) | `analyze.py` |
| Do blind labels agree? | Among PRs with human feedback: defects reported on 22.6% of assured PRs vs 14.2% of unassured (population-weighted, n=400) | `make_annotation_batches.py`, `validate_annotations.py` → `annotation_validation.json` |
| How often is an assurance directly contradicted by a human? | 11.4% of assured PRs that drew human feedback, i.e. at least 5.5% of all assured PRs (Copilot 22%, Claude Code 6%) | `validate_annotations.py` → `annotation_per_agent.csv` |
| Track record vs claims, out of sample in time | Deployment track record AUC 0.72–0.77 vs claims 0.56–0.61; claims add ~0.01 | `track_record.py` → `track_record.json` |
| Does an agent's record elsewhere transfer to a new repo? | Barely: 0.50–0.54, cold start 0.52–0.53. **By the pre-registered rule, what a record captures is mostly the environment, but the data do not settle it:** routing review by it catches 2.2x as many failures as random across organisations, 1.3x inside one (interval up to 1.42x, past the 1.4x threshold), and 1.1x inside one repository (E3, E4; within-unit figures re-estimated in E7b) | `track_record.py` |
| Do the within-unit figures survive removing the online-record bias? | No: the original within-unit figures were biased toward chance or against the record. Re-estimated: inside one organisation 1.33x random [1.21, 1.42], inside one repository 1.10x, across organisations 2.11x (the 2.2x stands). Within a repository, lane PRs fail 1.25pp less than the rest, reversing E5's "no safer". On third-party reports that gap is not significant (E7b, pre-registered). Code areas add no record of their own (E7) | `within_unit_bias.py` → `within_unit_bias.json`; `code_areas.py` |
| Can some agent PRs skip review under an error budget? | In replay, a network-wide lane with 10% random audits and probation held 1.65 escapes per 1,000 PRs against a budget of 2.5 while fast-tracking 11% (E6b, exploratory). In a calibrated simulation it held at 0.97–1.04, but the synthetic world was easier than the data and its drifts barely reached the lane | `autonomy_controller.py` → `autonomy_controller.json`; `autonomy_sim.py` → `autonomy_sim.json` |
| Does it hold inside one organisation? | Not as a risk-selected lane: certified on one organisation's PRs it almost never opens, and the network lane breaks most material organisations' budgets (E8). A random lane sized by the organisation's still-reviewed PRs opens in all 32 large organisations at 6.4% pooled coverage and holds the budget in expectation in 30 of 32 in label units (about 2.3–3.3 per 1,000 in defect units if the annotated sample's precision and recall apply to lane PRs, E14); its misses are sudden drift (E10, exploratory) | `org_controller.py`, `randomized_lanes.py` |
| Is an AI reviewer's silence an approval signal? | Weakly: before humans engage, silence lowers failure from 6.9% to 6.4%, less than picking the smallest PRs; no detectable same-vendor leniency (E9) | `aireview_lanes.py` → `aireview_lanes.json` |
| Do signals known before review buy a larger certified lane? | No: stratifying by size, file kind, AI silence, record or product lowered coverage in every case (best: −6.9% on test). Size and file kind make the lane safer at its size (E11, exploratory) | `signal_lanes.py` → `signal_lanes.json` |
| Does a network see an agent's regression before one organisation does? | No: other organisations' failures on the same product do not predict an organisation's next failures (p = 0.45 on test), and a network guard does no better than shrinking the lane. The drifts that broke budgets were local; a faster local guard helps (E12, pre-registered) | `network_radar.py` → `network_radar.json` |
| Do two agent products differ inside one organisation, and can a quarter detect it? | In all 6 AIDev organisations with at least 1,000 agent PRs in Q1 2026 and at least 50 from a second product, merge rates differ by at least 4 points inside the same repositories. Failure reports differ in only 2 of the 6, and both gaps vanish without operators' own comments. Not causal: products are not randomized. At these organisations' volumes, a quarter-long trial that splits all PRs 50/50 between two products would detect about a 5-point merge-rate gap (E13, pre-registered, exploratory) | `config_trials.py` → `config_trials.json` |
| Can a holdout show that the AI-approval lanes buyers already run stay under a budget? | No: at 20% of PRs, 0 of 32 organisations could show a stand-in approver lane under a budget of 5 with a 10% holdout; the stand-in lanes had median escapes of 10–16 per 1,000 of the organisation's agent PRs with the lane's failure rate taken among its PRs with feedback (the registered unit), or 4–8 with it taken over all lane PRs. The stand-ins are not real approvers, so these are not approver escape rates. Break-even cost per escape is about $500–1,000, a coin flip against a role-played buyer's $870 (red team, not a customer interview). Two independent AI reviewers per organisation: 0 of 32 (E14 part A, exploratory) | `redteam_checks.py` → `redteam_checks.json` |

## Definitions
- **Claims** (regex over the agent-written PR description):
  - `c_tests_pass`: asserts tests pass (including Codex's ✅/backtick test lines).
  - `c_verified`: asserts verification.
  - `c_disclose`: discloses a limitation (e.g. "⚠️", "*(fails", human-review checklists).
  - `c_assure` = (tests_pass or verified) and not disclose.
- **Human-reported failure** (`human_fail_report`): a non-bot reviewer, commenter or inline commenter reports failing
  tests or CI, a bug, a regression or "doesn't work". This original label also counts comments from the PR's own
  account, which are mostly automated (RESULTS.md Study E, blind check). `other` (`fail_other`) drops those and keeps
  comments addressed to the agent; the third-party label (`third`) keeps only other people's comments. E7 onwards use
  these labels.
- **Deployment:** agent product × repository. A PR's track-record features use only that deployment's PRs that closed
  before the PR was opened.

## Validity
Blind LLM annotation of 400 PRs, stratified by regex flags and re-weighted to the population:
- assurance regex: precision 0.84, recall 0.79;
- disclosure regex: precision 0.64, recall 0.24;
- failure-report regex: precision 0.59, recall 0.31.

The failure outcome is noisy, so the LLM-only replication is reported alongside the regex results.

## Limitations
- Observational: assurance is not randomized. Repository fixed effects and controls reduce, but do not remove, confounding
  (for example by task difficulty or PR size).
- "Human-reported failure" only exists where humans comment, so the analysis population is PRs with human feedback.
- Copilot's self-reported failure events are confounded by multi-session PRs and are exploratory only.

## Reproduce
```bash
python research/studies/E_agent_prs_in_the_wild/extract.py
python research/studies/E_agent_prs_in_the_wild/analyze.py
python research/studies/E_agent_prs_in_the_wild/track_record.py
python research/studies/E_agent_prs_in_the_wild/validate_annotations.py   # needs annotation outputs + key
```

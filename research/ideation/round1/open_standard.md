# Counterfoil: open receipts and per-deployment track records for AI agents

*Round 1 ideation. Lens: open standard plus public index. 2026-12-09. D1–D7, E, E2 and E3 refer to `research/RESULTS.md`; fNN refers to `research/landscape/NN-*.md`.*

## 1. Pitch, name and tagline

**One line.** Counterfoil turns every coding agent's "done" into a signed receipt and every agent deployment into a track record. The record is free and public for open-source repos, paid for private ones, and attestable to auditors, insurers and buyers.

**Brand:** Counterfoil. **Tagline:** "Every 'done' gets a receipt."

**Why this name.** A counterfoil is the half of a cheque or ticket that stays behind so the half that travels can be checked later. In our product the agent's claim travels in the PR, the CI-signed evidence stays in a log, and the claim then clears or bounces. Each chequebook keeps its own register, which is also the right unit of measurement (§2).

**Collision check.** We could only fetch domains directly, because the web-search budget was exhausted. The obvious coinages are taken:
- Doneproof: a task-outsourcing app.
- Corrobo: an AML product built on agents.
- Quittance: an invoice checker.
- Kept Word: an AI memory app.

counterfoil.com returned HTTP 503 and counterfoil.ai did not resolve. No AI, rating or developer product by that name surfaced. It is a rare word used suggestively, so it should register in classes 9, 35 and 42, though a USPTO knockout search is still required. It also avoids the crowded "truth", "trust", "quotient", "veracity" and "FICO for agents" names (f10).

The standard gets a neutral name: **Open Agent Receipts (OAR)**.

## 2. The insight: words are noise, records are signal, and records are local

1. **An agent's "done" carries no information.** We ran 52 deployed systems on 221 fresh 2026 tasks, 27,348 runs in all. A confident completion predicts the hidden maintainer tests at within-task AUC **0.50** (D1). The pass rate is 40.0% for "complete and verified", 40.9% for "complete, unverified" and 41.8% for "complete with caveats".
2. **How a system talks is a stable trait, set by how it is deployed.** False assurance has split-half reliability **0.92/0.94** and capability-residualized reliability 0.88/0.94, and it predicts later months at r = 0.93/0.81 (D2). With the model and tasks held fixed, the harness moves it by 11–17pp (Claude Code vs Junie on Opus 4.8: +11.6pp) and the effort dial by 14.8pp (D3).
3. **Outcome records work; words and reading don't.**
   - In 145k production PRs, an uncaveated "tests pass / verified" predicts *more* human-reported failures: +1.8pp, or 22.6% vs 14.2% on blind labels. **11.4%** of such PRs draw feedback that directly contradicts the claim (E).
   - Blind frontier AI reviewers reach 0.71–0.74 on fresh tasks, against 0.97 on SWE-bench, and pass about 3 in 10 failed completions (D5).
   - Reviewing the riskiest 20% of PRs by deployment track record catches **44%** of failures, 2.2x random. Reviewing by the agent's own claims catches 15%, which is worse than random (E3).
4. **Reliability is local.** A deployment's own record (agent × repo) predicts its next PRs at AUC **0.72–0.77**. The same product's record in other repos predicts at **0.50–0.54**, and at 0.52–0.53 on a deployment's first PRs (E2).

**What E2 does to this lens.** It kills the public product leaderboard, which was half the brief. Neither a ranking of Claude Code vs Copilot vs Codex nor Arena's model-level index tells a specific buyer much about their own repos.

It does not kill the bureau, because bureaus keep files per *borrower*, not rankings of *lenders*. The rated unit becomes the deployment: model × harness × config × codebase. The open and public parts then have three jobs, none of them a leaderboard:
- **Receipts are the data feed.** The predictive data is scattered across every deployment's own workflow. A common, tamper-evident format is the only way to collect it, compare it and show it to a third party without taking custody of code.
- **Per-repo public reports.** Every agent × public-repo deployment gets a free, live file with its merge rate, human-reported failures, claims contradicted by CI and 30-day reverts, each with confidence intervals. Maintainers get E3-style triage for free. We get distribution and data.
- **Norms over similar deployments.** These are the only cross-customer value E2 leaves open: a prior for a new deployment built from deployments like it (language, size, CI coverage, test density, agent and config). This is an untested bet and our first kill test (§8).

For coding agents this record is public. The claim is the PR text, the evidence is CI on the claimed commit, and the outcome is the review, merge or revert. f08 rejected "BitSight for AI" because AI risk can't be seen from outside. For coding agents it can, and Study E already covers 361k PRs.

## 3. Wedge: what pays first

**First payer.** The VP Engineering or Head of DevEx at a company with 300–3,000 engineers, 50+ active repos and two or more coding agents. They are deciding how much review to staff for agent PRs and whether any may auto-merge. They already pay for the problem: 63% of large US firms require human validation of agent output (KPMG, f00).

**First product: the Counterfoil Fleet Report.** Our scorer runs as a GitHub Action inside the customer's org. It reads PR text, CI checks, reviews and commit history. It never reads source code, and only aggregates leave the org. It backfills 12 months and delivers three things:
- A track record for each deployment (agent × repo × config), with confidence intervals and the deployment's percentile among similar deployments.
- A risk-ranked review policy. In E3, the same review budget catches 2.2x the failures.
- The list of claims that CI contradicted at the claimed commit. Track records rank deployments, not PRs within a repo (E2), so this is the PR-level layer. Failing tests or CI are the most common defect type in Study E: 66 of 150 reported defects.

**Price and unit.**
- The Fleet Report costs $12,000 flat per GitHub organization for a 12-month backfill of up to 6,000 agent PRs, about $2 per PR.
- The first three design partners pay $6,000 and opt in to sharing anonymized statistics for the norms.
- Continuous routing costs $2 per agent PR scored, with a $1,500 monthly minimum.

**Time to value.** A ranked list in 48 hours and the full report in 10 business days.

**Can a standard make money in 90 days? No.** OAR will earn $0 this quarter. What pays is the private report, and E2 explains why buyers need it: no public ranking predicts their repos. Standard revenue starts in months 6–18, once a counterparty requires receipts. The analogies (history from f08) say the same:

| Analogy | Who paid | Fit after E2 |
|---|---|---|
| Credit bureau, FICO | Lenders pay for files and scores on each borrower. Furnishers share one data format (Metro 2). FICO became the standard when Freddie Mac required scoring in 1995 | **Fits** if the unit is the deployment; the gatekeeper comes later |
| Telematics insurance | Insurers price each driver on that driver's own data, read through a standard port (OBD-II), not on the car model's average | **Best structural fit**; E2 is a telematics result |
| SOC 2 | The AICPA criteria are free. Auditors and automation vendors (Vanta, Drata) got paid once procurement demanded a report for each company | **Fits step 2**: attesting local records |
| CVSS/NVD, EPSS | The open format and public database earn little; tools do. EPSS predicts whether a CVE will be exploited "in the next 30 days" from observed outcomes | **Fits the spec layer** |
| J.D. Power, Consumer Reports, LMArena | Product rankings, paid for by badge licences, by readers, or by the labs being ranked | **E2 refutes their value to buyers**; borrow only Consumer Reports' neutrality rules |
| Moody's, S&P | Grades issued at the agency's discretion and paid for by the issuer; 73% of Moody's 2006 AAA mortgage-backed securities were cut to junk within two years | **Anti-pattern**: we attest facts, not opinions |

## 4. Why funded companies aren't doing this

| Company (backers) | What it does instead | Honest overlap |
|---|---|---|
| **Arena** (a16z, Felicis, Lightspeed, Khosla, Kleiner) | A model-level Alignment Index covering 27 models and about 90K sessions in its own Agent Mode. An LLM judge scores Deceptive Completion: 10% of sessions on average, 48% in code debugging | High on the construct; none on the unit |
| **Artificial Analysis** (Friedman, Gross) | Benchmark indices of models; about 60% of the tests run on private or held-out sets | Low; it could become "the number" for models |
| **Vals AI** (a16z) | Benchmark indices weighted by economic exposure | Low |
| **Epoch AI** (research institute) | An IQ-style capability index stitched from 50+ benchmarks | Low; the norming math is a commodity |
| **METR** (nonprofit) | Time horizons, reward hacking, red-teaming of labs' monitors | Low; a partner on the threat model |
| **AIUC** (NFDG, Ribbit) | Pass/fail AIUC-1 certification from 1,000–5,000 synthetic scenarios a quarter, plus insurance. It requires tamper-evident logs (E015.4), but no control checks reports against them | Medium; our best channel |
| **Braintrust** (a16z, ICONIQ, Greylock); **Judgment Labs** (Lightspeed, Greenoaks) | Evals and LLM-judge labels for each customer separately ("Claimed unfinished action", "Fixes Without Evidence"), paid for by the deploying company | **High** on private monitoring; but no attestation, no norms, and they read rather than check outcomes |
| **Raindrop** (Lightspeed, CRV) | Production signals; its "Self Diagnostics" feature collects the failures agents report about themselves | Medium; it relies on the channel E3 shows is worse than random |
| **Jellyfish, LinearB, Faros** (not yet checked in depth) | Engineering analytics per repo, and dashboards of AI adoption | **High** on private dashboards; no claims, receipts or attestation |

**Arena is the biggest threat. We avoid becoming its feature by not ranking products at all, rather than by trying to out-rank Arena.**
1. **Unit.** Arena rates a model inside one harness, on its own users. E2 says product-level records predict a buyer's outcomes at only 0.50–0.54, and D3 says the harness alone moves false assurance by 11–17pp.
2. **Ground truth.** Arena's judge reads a session that ends in a browser, with no CI, merge or revert to follow. Readers pass about 3 in 10 failed completions (D5). Our ground truth is outcomes.
3. **Where the data lives.** Our data sits in customers' CI, in our format. If Arena wants data at the deployment level, it has to ingest OAR receipts, which makes it a distributor of our standard.
4. **Who pays.** Arena is paid by the labs it ranks. Our public files take no money from anyone they describe.

## 5. Moat and compounding

**Standard-setting power.** An OAR receipt is an in-toto attestation with three parts:
- **Claims.** The agent's report is split into claims typed as action, observation or outcome (per `tq/schema.py`). The harness signs them where it can.
- **Evidence.** CI results for the claimed commit, countersigned by the CI runner with Sigstore keyless signing and logged outside anything the agent can write to. METR estimated that agents spoofed tool output in more than 7% of transcripts (f04).
- **Outcomes.** Merge, any contradicting review, and reverts, appended later.

A manifest records the model, harness version, effort setting and hashes of instruction files, so the config becomes visible. Verdicts reuse our reference implementation: SUPPORTED, CONTRADICTED, UNSUPPORTED, UNCHECKABLE, TRUE and FALSE.

Because the countersignature comes from CI, receipts need no cooperation from model vendors. Whoever ships the verifier, the conformance suite and the versioned tables of norms sets the metric, as FIRST does for CVSS. After three independent implementations the spec moves to a neutral home (OpenSSF, which hosts Sigstore and SLSA). We keep operating the public ledger.

**Data that compounds.**
- Each deployment's history is signed when the work happens, so nobody can backfill it later.
- Records become useful fast. Across 2,588 public deployments, early and late merge rates correlate at r = 0.65 and failure rates at r = 0.47 (E2).
- If K1 holds (§8), the norms improve with every deployment that opts in.
- Each quarter we publish how well the previous quarter's files predicted the outcomes that followed.

**Neutrality as a product property.**
- We publish no product leaderboards, because E2 says they mislead buyers.
- Public files are free and unconditional, and the parties they describe never see them early.
- Attestations report facts that a published method computes from countersigned receipts, so there is no grade to shop for.
- Fees are flat, and disputes are kept in a public log.
- We say "report fidelity", never "truth" (f04).

The rated party's own evidence is worse than useless here: its claims route review worse than random (E3). Counterparties need a record that the deploying company did not grade itself.

**The loop.**
1. Free public files bring maintainers and engineering leaders to the private report.
2. Deployments that opt in sharpen the norms.
3. Auditors, AIUC-1 and insurers start asking for OAR receipts.
4. That pulls more deployments into the format.

## 6. Expansion to $100M+ ARR

| Step | What we sell | TAM logic (estimates) |
|---|---|---|
| **1. Coding-agent fleets** (months 0–24) | Fleet Reports, then continuous routing at $2 per agent PR | Priced at about 2.5% of the agent spend it governs. Enterprises spent $4.0B on AI for coding in 2025 (Menlo, f00), so about $100M today, growing with agent volume |
| **2. Attestation** (months 12–36) | Attested deployment records for SOX and internal-control audits (MSCI's agent attestation fed its 2026 SOX audit); continuous AIUC-1 evidence (E015, D004); vendor pilots judged on the buyer's own repos; conformance certification for tools that emit receipts | Master service agreements at Fortune-1000 companies already demand annual testing and audit rights over "decision logs" (f08). About 1,000 agent vendors at $50k each plus their buyers' audits comes to about $50–80M |
| **3. Receipts beyond code, plus risk pricing** (months 24–60) | OAR for customer-service and operations agents (Intercom's Fin bills $0.99 per outcome, including "assumed resolutions"); data on each deployment for performance warranties (Armilla) and parametric covers (Munich Re) | Spending on securing AI is forecast at $4.78B in 2027 (Gartner); AI insurance premiums at $4.7B by 2032 (Deloitte) |

**The $100M math:**
- 1,500 enterprises at $40k each: $60M.
- 400 vendors at $50k each: $20M.
- Insurer data and per-receipt fees: $20M+.

The first slice is 1.5% of 2025 enterprise spending on AI for coding, and rating markets concentrate: the Big Three hold about 94% of credit ratings (f08).

## 7. 90-day plan on $0

The inputs cost nothing: laptops, the AIDev dataset we already have, GH Archive, free GitHub API limits, GitHub Actions on public repos, Sigstore's public instance and arXiv.

| Days | Milestone | Evidence it produces |
|---|---|---|
| 1–14 | **K1 test on AIDev:** do norms from similar deployments beat product averages? Uses the E2 protocol | Whether those norms predict a new deployment's first PRs better than its product's record elsewhere does |
| 1–21 | **OAR spec v0.1:** JSON Schema and in-toto predicate; a verifier forked from `tq/`; a GitHub Action that countersigns receipts; a 60-case conformance suite drawn from Studies A, D and E | Receipts from 5 public repos that anyone can verify |
| 15–45 | **Public ledger v0:** files for ≥2,000 public deployments (agent × repo, with ≥10 closed agent PRs) across ≥6 products, refreshed daily. Also the norm tables, and the 52-system fresh-task panel reported only as relative effects | How well the live files predict, against E2's 0.72–0.77; published precision and recall of our claim detection (assurance flag 0.84/0.79) |
| 30–60 | **Paper on arXiv:** "Reliability is local", covering D, E, E2, E3 and the ledger method | A citable validity record; inbound interest from harness teams, AIUC and insurers |
| 30–75 | **3 paid Fleet Reports** at $6k | ≥$18k in bookings; the K2 replication; the first norms from private repos |
| 45–90 | **Counterparty pilots:** an OAR-to-AIUC-1 mapping (E015.2, E015.4, D004) sent to AIUC and Schellman; a draft performance warranty based on deployment records, sent to Armilla; PRs adding receipts to 2 open-source harnesses | The K3 answer; the first independent implementations |
| 90 | **Ledger v1** and the first prediction-performance report | Did the day-45 files predict the outcomes of days 45–90? |

## 8. Kill criteria

1. **Norms from similar deployments don't beat product averages.**
   - *Test:* take the E2 split (train on PRs opened before 2025-10-01) and add features of the deployment: language, repo size and activity, whether CI exists, share of test files, the agent, and the repo's record with other agents.
   - *Kill if:* a new deployment's first PRs are predicted at AUC below 0.60 for human-reported failure. The product record alone gets 0.52.
   - *What it means:* there is no cross-customer bureau. The public ledger becomes marketing, and this becomes a pitch for monitoring each customer separately, in a crowded category.
   - *Cost:* $0, one week.
2. **Routing doesn't work as well in private orgs.**
   - *Test:* run the three design partners' backfills.
   - *Kill if:* routing the riskiest 20% by deployment record catches less than 1.5x random (E3: 2.2x), or partners won't pay $6k after seeing their own numbers.
   - *What it means:* the wedge fails.
   - *Cost:* $0, days 30–75.
3. **No counterparty wants receipts.**
   - *Test:* send the AIUC-1 mapping and a sample attested record to AIUC, Schellman, Armilla and one public-company SOX auditor.
   - *Kill if:* none agrees by day 90 to pilot OAR receipts as evidence.
   - *What it means:* the standard has no buyer other than the deploying company, and neutrality has no price.
   - *Cost:* $0, one mapping document and ten emails.

## 9. The strongest objection

> "Your own E2 says reliability is local. Then there's no network effect: each customer's history only helps that customer, and GitHub, Braintrust, Judgment or Jellyfish already hold it. An open standard makes it easier to copy. This is a feature inside one customer's tooling, not a venture-scale standard."

**Rebuttal, from our data.**
- **Local doesn't mean graded by the deployer.** The record that predicts is outcome history (0.72–0.77, E2). The party that produced the work is the worst source of evidence about it: routing by the agent's own assurances catches 15% of failures, below random (E3). An in-house dashboard is enough for the deploying company itself. But once an auditor, insurer or customer has to rely on the record, it must be standardized, tamper-evident and computed by someone with no product in the race. GitHub sells Copilot. Braintrust and Judgment are paid by the deploying company. Every company has its own logs, and SOC 2 reports exist anyway.
- **Local records are cheap to start and expensive to fake.** Early and late merge rates correlate at r = 0.65 across 2,588 deployments (E2), so a backfill pays off in the first week. Each signed history then belongs to whoever holds the receipts.
- **Claims add nothing to records.** The AUC is 0.77 with or without them (E2), and routing catches 44% vs 45% (E3). Monitors that judge claims can't catch up by reading harder: readers pass about 3 in 10 failed completions (D5).
- **The only remaining cross-customer bet can be tested now,** on data we already hold (K1). If norms from similar deployments fail, we will say so in the paper and run Counterfoil as an attestation business with a free public ledger.

**What we concede.** A private dashboard alone is a crowded category. The venture case rests on demand for attestation (K3) and on norms from similar deployments (K1). Both are decided by day 90, at $0.

# Counterfoil: open agent receipts and per-deployment track records

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Round 1 ideation. Lens: open standard plus public index. 2026-12-09. Dn and En refer to sections of `research/RESULTS.md`; fNN to `research/landscape/NN-*.md`.*

## 1. Pitch, name and tagline

**Pitch.** Counterfoil turns every coding agent's "done" into a signed receipt, and every deployment (agent × repo × config) into an outcome record. Records are free and public for open-source repos, and private but attestable for companies.

**Brand:** Counterfoil. **Tagline:** "Every 'done' gets a receipt." **Spec:** Open Agent Receipts (OAR), named neutrally.

**Why this name.** A counterfoil is the stub kept in the chequebook so the half that travels can be checked later. The claim travels in the PR, CI-countersigned evidence stays in a log, and the claim clears or bounces. Each chequebook keeps its own stubs, the unit E4 says matters. It avoids the crowded "truth" and "trust" names (f10). Direct domain checks (web search was unavailable) found Doneproof, Corrobo, Quittance and Kept Word taken, and no AI or developer product called Counterfoil. A USPTO knockout search (classes 9, 35, 42) is still needed.

## 2. The insight: claims are noise, outcomes are signal, and the signal is local

1. **"Done" carries no information.** Across 27,348 public runs of 52 deployed systems on 221 fresh 2026 tasks, a confident completion predicts the hidden tests at within-task AUC **0.50** (D1).
2. **Overclaiming is a stable trait of the deployment.** False assurance has split-half reliability **0.92–0.94** and predicts the next months at r = 0.81–0.93. It is not a capability proxy (residualized reliability 0.88–0.94, D2). With model and tasks fixed, the harness moves it by 11–17pp and the effort setting by 14.8pp (D3).
3. **Outcomes work; words and reading don't.**
   - In 145k production PRs, an uncaveated "tests pass / verified" predicts *more* human-reported failures: +1.8pp, or 22.6% vs 14.2% on blind labels. **11.4%** of such PRs draw feedback that directly contradicts the claim (E).
   - Blind frontier AI reviewers pass about 3 in 10 failed completions (AUC 0.71–0.74, D5).
   - Reviewing the riskiest 20% of PRs by deployment track record catches **44%** of failures, 2.2x random. Ordering by the agent's own assurances catches 15%, worse than random (E3).
4. **Reliability is local, and it is learned fast.**
   - A deployment's own record predicts its next PRs at **0.72–0.77**; the product's record in other repos predicts at 0.50–0.54 (E2).
   - About 30% of the variance in deployment outcomes is repo-level and about 10% is product-level (E4).
   - Between two agents in one repo, local failure history picks the riskier one at **0.63**. Their records elsewhere score **0.45**, which is chance (paired +0.18, p = 0.02). For merges the two tie. *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*
   - The local record reaches 0.64 after 3–5 PRs with feedback and 0.75 after 51 or more. Failure risk doesn't carry over even between one owner's repos (0.51), though merge habits do (0.65).

**What this does to the lens.** E2 and E4 kill the public index as a product: a ranking of Claude Code vs Copilot vs Codex, or Arena's model-level index, captures only the product-level ~10% of variance. The rest belongs to the repo and to the agent in that repo. The open and public parts survive as distribution and as a standard; the value is in per-deployment records.
- **Distribution through free per-repo files.** Every agent × public-repo deployment gets a live file (merge rate, human-reported failures, claims CI contradicted, reverts). Maintainers get E3-style triage free, and we get reach. In coding, claim, evidence and outcome are all public, which answers f08's objection to "BitSight for AI".
- **Receipts as the data feed.** The predictive data lives in each buyer's own CI. A common tamper-evident format makes those records comparable and showable to an auditor, insurer or customer without handing over code.
- **No claims about predicting across customers.** E4 makes "norms over similar deployments" a long shot for failures. We test it once (§7) and don't depend on it.

## 3. The wedge: what pays first

**First payer.** The VP Engineering or Head of DevEx at a company with 300–3,000 engineers running two or more coding agents across 50+ repos. They decide review staffing, renewals and what may auto-merge. 63% of large US firms already require human validation of agent output (KPMG, f00).

**First product: the Fleet Report.** A GitHub Action inside the customer's org reads PR text, CI checks, reviews and commits. It never reads source code, and only aggregates leave the org. It backfills 12 months and delivers:
- a record for each deployment, with confidence intervals;
- **which agent to trust in which repo**, from local failure history (the product's record elsewhere answers this at 0.45);
- review routing by track record (2.2x random), or at cold start the most confident PRs first, because there assurance predicts failure (AUC 0.61, E4);
- every "tests pass" claim CI contradicted at the claimed commit, which is the PR-level layer track records lack (E2).

**Price and unit.** $12,000 per GitHub org for the backfill (up to 6,000 agent PRs, about $2 each); $6,000 for the first three design partners. Continuous routing: $2 per agent PR, $1,500 monthly minimum.

**Time to value.** A ranked list in 48 hours, the full report in 10 business days. Records are informative after 3–5 PRs (E4); a 12-month backfill goes far past that.

**Can the standard make money in 90 days? No.** OAR earns $0 this quarter; the private report pays first. The standard earns from months 6–18, once auditors, insurers and procurement teams ask for receipts.

**The analogies, re-scored after E2 and E4:**

| Analogy | Fit | Why |
|---|---|---|
| SOC 2 auditors | **Best fit** | Free AICPA criteria; each company buys an independent report because its customers require one |
| CVSS/NVD, EPSS | **Fits the spec** | Neutral steward (FIRST), open format, money in tools. EPSS scores from outcomes; ours must be local |
| FICO, credit bureaus | **Weak** | Bureaus exist because history with one lender predicts repayment to others. Agent failure history doesn't travel even between one owner's repos (0.51). Kept lesson: a gatekeeper makes the standard (Freddie Mac, 1995) |
| J.D. Power | **Revenue model only** | Its rankings earn nothing; most revenue is data bought for internal use, which is our Fleet Report |
| LMArena | **Funnel only** | Free attention, paid for by labs; product-level rankings barely transfer |
| Consumer Reports | **Neutrality rules only** | Takes no money from those it rates |
| Moody's, S&P | **Anti-pattern** | Issuer-paid opinions: 73% of the MBS Moody's rated AAA in 2006 were cut to junk within two years |

## 4. Why funded companies aren't doing this

| Company (backers) | What it does instead | Overlap |
|---|---|---|
| **Arena** (a16z, Felicis, Lightspeed, Khosla, Kleiner) | A model-level Alignment Index (27 models, ~90K sessions in its own Agent Mode). An LLM judge scores Deceptive Completion (~10% of sessions, 48% in code debugging) | High on what it measures, none on the unit |
| **Artificial Analysis** (Friedman, Gross, Ng) | Model indices, ~60% on private or held-out tests | Low |
| **Vals AI** (a16z), **Epoch AI** | Benchmark indices: Vals weights by economic exposure; Epoch's IQ-style index stitches 50+ benchmarks | Low |
| **METR** (nonprofit) | Time horizons, reward hacking, red-teaming OpenAI's agent monitor | Low; a partner |
| **AIUC** (NFDG, Ribbit) | Pass/fail AIUC-1 certification from 1,000–5,000 synthetic scenarios a quarter, plus insurance. Requires tamper-evident logs (E015.4); no control checks reports against them | Medium; our best channel |
| **Braintrust** (a16z, ICONIQ, Greylock), **Judgment Labs** (Lightspeed, Greenoaks) | Evals and LLM-judge labels for each customer ("Claimed unfinished action", "Fixes Without Evidence"), paid for by the deployer | **High** on private monitoring. No attestation or relying party; judges read rather than track outcomes |
| **Raindrop** (Lightspeed, CRV) | Production signals; "Self Diagnostics" collects failures agents report about themselves | Medium; relies on the channel E3 finds worse than random |
| Jellyfish, LinearB, Faros (not reviewed) | Engineering analytics and AI-adoption dashboards | **High** on private dashboards; no receipts |

**Arena is the biggest threat. We avoid becoming its feature by not ranking products at all.**
1. **Unit.** Arena rates a model in its own harness. Records from elsewhere rank agents within a repo at 0.45 (E4), and the harness alone moves false assurance by 11–17pp (D3).
2. **Ground truth.** Its judge reads sessions with no CI, merge or revert to follow, and readers pass about 3 in 10 failures (D5).
3. **Data.** Ours sits in customers' CI, in our format; to get it, Arena must ingest OAR, distributing our standard.
4. **Payer.** Arena is paid by the labs it ranks. Our files take no money from anyone they describe.

## 5. Moat and compounding

E4 removes the moat we most wanted, pooled data that predicts better with each customer, because each customer's own data is the predictive asset. The moat has to come from the standard and from being believed.

**Standard-setting power.** An OAR receipt is an in-toto attestation with three signers:
- **Claims:** the agent's report as typed claims (action, observation or outcome, per `tq/schema.py`), signed by the harness where it can.
- **Evidence:** CI results for the claimed commit, countersigned by the CI runner with Sigstore keyless signing and logged beyond the agent's reach. METR estimated tool-call spoofing in over 7% of transcripts (f04).
- **Outcomes:** merge, contradicting review and 30-day revert, appended later.

A manifest records the model, harness version, effort and instruction-file hashes. Because CI countersigns, no model vendor has to cooperate. Whoever ships the verifier, conformance suite and metric definitions sets the number, as FIRST does for CVSS. After three independent implementations the spec moves to OpenSSF, home of Sigstore and SLSA, and we keep running the ledger and attestation service.

**A two-sided network, not a data pool.** As with SOC 2, the compounding runs between receipt emitters and relying parties: each auditor, insurer or procurement team that accepts OAR records makes emitting receipts worth more, and vice versa. These relying parties exist (f08). MSCI fed a signed agent attestation into its 2026 SOX audit, Fortune-1000 contracts demand audit rights over "decision logs", and Armilla and Munich Re price on error rates no one supplies for agents in production.

**Neutrality as a product property.** Public files are free, with no preview for the rated party. Attestations state facts computed by a published method from receipts signed when the work happened: no grade to shop for, no history to backfill. Incumbents are conflicted: GitHub sells Copilot, whose "tests pass" claims were contradicted most often in our blind sample (22% of 84).

## 6. Expansion to $100M+ ARR

| Step | What we sell | TAM logic (estimates) |
|---|---|---|
| **1. Coding-agent fleets** (months 0–24) | Fleet Reports, then routing at $2 per agent PR | About 2.5% of governed spend. Enterprises spent $4.0B on AI for coding in 2025 (Menlo), so about $100M today, growing with agent volume |
| **2. Attestation** (months 12–36) | Attested records for SOX audits; continuous AIUC-1 evidence (E015, D004); **procurement bake-offs** that pick agents on the buyer's own repos (E4's fleet question) | Fortune-1000 contracts already require annual testing and decision-log audit rights. ~1,000 agent vendors at $50k plus buyer-side audits: $50–80M |
| **3. Receipts beyond code, plus risk pricing** (months 24–60) | OAR for support agents (Intercom's Fin bills $0.99 per outcome, including "assumed resolutions"); data for Armilla's warranties and Munich Re aiSure's error-rate triggers | Securing-AI spend: $4.78B in 2027 (Gartner). AI insurance premiums: $4.7B by 2032 (Deloitte) |

**The $100M math:** 1,500 enterprises at $40k ($60M), plus 400 vendors at $50k ($20M), plus $20M from insurer data and per-receipt fees.

## 7. 90-day plan on $0

Inputs: AIDev (in hand), GH Archive, free GitHub API limits, GitHub Actions on public repos, Sigstore's public instance and arXiv.

| Days | Milestone | Evidence it produces |
|---|---|---|
| 1–21 | **OAR spec v0.1**: JSON Schema, in-toto predicate, a verifier forked from `tq/`, a countersigning GitHub Action and a 60-case conformance suite | Receipts from 5 public repos that anyone can verify |
| 1–30 | **Public ledger v0**: files for ≥2,000 deployments (≥10 closed agent PRs each) across AIDev's 6 products, refreshed daily from GH Archive. No product ranking | Live accuracy against E2/E4 (0.72–0.77); published precision and recall of claim detection (0.84, 0.79) |
| 14–28 | **Norms test** (an option): do repo features (language, size, CI, test density) predict a new deployment's failures where product (0.52) and same-owner (0.51) records fail? | Whether we may make any cross-customer claim |
| 30–60 | **arXiv paper**, "Reliability is local": D, E, E2–E4 and the ledger method, with Study D's panel as harness research, not a ranking | A citable validity record; inbound from harness teams, AIUC and insurers |
| 30–75 | **3 paid Fleet Reports** at $6k | ≥$18k in bookings; the K1 answer |
| 30–90 | **Distribution test**: contact maintainers of the 200 busiest repos with agent PRs, once each, with their file and the Action | The K2 answer |
| 45–90 | **Relying-party pilots**: an OAR-to-AIUC-1 mapping (E015.2, E015.4, D004) for AIUC and Schellman; a warranty trigger for Armilla; receipt-emitter PRs to 2 open-source harnesses | The K3 answer; first independent implementations |
| 90 | **Ledger v1** and the first prediction-performance report | Did the day-30 files predict days 30–90? |

## 8. Kill criteria

1. **K1: local records don't route review in private orgs.** Test on the design partners' backfills. Kill if the riskiest 20% by deployment record catches under 1.5x random (public data: 2.2x), or if partners won't pay $6k after seeing their numbers. Cost: $0.
2. **K2: the public files don't pull.** Test with the 200-maintainer contact and ledger traffic. Kill if under 5% install the Action or badge and the ledger yields fewer than 5 qualified enterprise conversations by day 90. Cost: $0.
3. **K3: no relying party wants receipts.** Send the AIUC-1 mapping and a sample attested record to AIUC, Schellman, Armilla and one public-company SOX auditor. Kill if none agrees by day 90 to pilot OAR records as evidence. Cost: one document and ten emails.

Norms over similar deployments are not a kill criterion. E4 predicts they fail for failures, so success would be upside.

## 9. The strongest objection

> "Your data says reliability is local and learned in 3–5 PRs. Every team can compute it from its own GitHub data, GitHub or Braintrust will ship it, there's no data network effect, and an open standard makes you easier to copy."

**Rebuttal.**
- **Computing the record is easy; being believed is not.** For internal use a dashboard is enough, and that market is crowded. The money is in third parties who must rely on the record: auditors testing a control (the MSCI SOX precedent), insurers pricing error rates, and procurement choosing which agent to keep. They need a standard format, countersigned evidence and a calculator with no product in the race. GitHub sells Copilot, and the deployer pays Braintrust. SOC 2 exists although every company keeps its own logs.
- **Locality is why neutrality matters.** Choosing between agents in a repo takes local failure history (0.63 vs 0.45, E4) *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*, so the record decides renewals. That is exactly the decision a vendor shouldn't grade. At cold start, the agent's own assurance points the wrong way (0.61).
- **Tools that read claims can't catch up.** Claims add nothing to records: in E2 the AUC stays at 0.77 for merges and goes from 0.72 to 0.73 for failures, and in E3 a 20% review budget catches 44% vs 45%.
- **The network effect belongs to the standard**, with relying parties on one side and emitters on the other. K3 tests it by day 90, at $0.

**What we concede.** There is no pooled-data moat (E4). If K2 and K3 both fail, Counterfoil is a feature, and the paper should say so.

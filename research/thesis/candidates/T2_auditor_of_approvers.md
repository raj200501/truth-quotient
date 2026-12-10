# T2: The independent auditor of AI approvers

*Candidate thesis, 2026-12-10. Working brand **Assize** (CAUTION in `BRAND_CANDIDATES.md`; needs clearance); report
name **Running Fix**. Replay results are exploratory. The ledger is still dated 2026-12-09, so E8–E10 claims come
from the audit files. Economics are `ECONOMICS.md` assumptions.*

## 1. One sentence

Companies that let AI approve code changes buy from us an independent, randomly sampled and deep-verified escape rate
for each AI approver, packaged as management's monitoring control for their SOC 2 auditor. The timing: Copilot
approvals went GA on 28 Oct 2026, and no approver vendor publishes a post-merge escape rate.

## 2. The wedge product

**What ships in 90 days.** A read-only GitHub App plus a sampler that runs inside the customer's perimeter (R7). It
has no write scope and is advisory only (R15).
1. **Approval ledger.** It records every AI approval (Copilot, Claude Approvals, CodeRabbit, Qodo, Dash0, Devin
   Autoapprover) and the account that cast it. One fintech had 27% of gated merges resting on an agent's approval cast
   through a human's account (note 15).
2. **Random holdout.** It draws a random sample of merged AI-approved PRs and logs each inclusion probability.
3. **Deep verification.** Each sampled PR is built and run in a sandbox. Acceptance tests are written from the linked
   issue, AI reviewers from other vendors read it, and an expert decides every failing or disputed case. Thirty-day
   reverts, fix-forwards and linked incidents are joined in (R3).
4. **Report.** Each approver gets a monthly escape rate with an exact 95% bound. A COSO-mapped control narrative and
   the evidence objects go into Vanta or Drata (R10).

**Who installs it.** The platform-engineering lead, with sign-off from the owner of the change-management control.

**Day 1.** A 90-day backfill: AI-approved share, approver identity, lane size and the sample a bound needs. The first
random draw comes from already-merged history.

**Day 30.** An escape estimate from 60–120 deep-verified PRs, set beside the vendor's own metric ("agreement with
humans", "no later change request") and beside reverts. Every verified escape comes with its evidence.

**Day 90.** Proven or not: whether deep verification finds escapes that reverts and vendor proxies miss; the cost of
one audit; whether the customer's auditor accepts the control memo. Large lanes also get an exact upper bound.

## 3. Buyer and budget line

- **Buyer:** the owner of the SOC 2 change-management control (CC8.1): head of GRC or CISO. The VP of Engineering
  co-signs, because the AI lane is theirs.
- **Budget:** security compliance. Whole budgets are about $30–50k a year: a SOC 2 Type 2 audit costs $12–29K and a
  GRC platform $12–20K (note 14 §6).
- **What they pay for today instead:** nothing for correctness. Auditors sample 25–60 changes for whether an
  approval existed, not whether it was right (note 14 §4.1). Teams track reverts in-house.
- **Second buyer (untested):** an approver vendor that wants an independent rating for procurement.

## 4. Why now (dated)

| Date | Event (source note) |
|---|---|
| Feb 2026 | COSO's GenAI guidance asks for a "clear sampling rationale" and names "third-party validation" and drift monitoring when management relies on AI outputs (14) |
| 21 Aug 2026 | 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them (15) |
| 19 Oct 2026 | 27% of gated merges at one fintech rested on an agent approval cast through a human's account (15) |
| 28 Oct 2026 | Copilot approvals GA: they count toward required approvals (15). Same day: AICPA's SOC 2 exposure draft adds AI points of focus, with comments due 15 Jan 2027 (14) |
| 28 Oct 2026 | Agents started over 40% of GitHub PRs in September, 110M in that month (15) |
| 17 Nov 2026 | GitHub's Copilot review outcome metrics stop at "no later human change request" (15) |
| 18–23 Nov 2026 | Dash0 AutoMerge GA, Qodo Auto Approval, Claude Approvals beta (15) |
| Nov 2026 | LeadDev survey: 22% of teams track escaped defects (15) |
| 3 Dec 2026 | Dash0's compliance guidance calls auto-merge "the hardest point to defend in an audit" (15) |
| Dec 2026 | Jellyfish: 0.9% of merged PRs at the median company had no human review, 12.8% at leading ones (15) |

## 5. Evidence

| # | Claim | Source | Honest caveat |
|---|---|---|---|
| 1 | An agent's confident "done" predicts hidden-test outcomes at chance (within-task AUC 0.50, 52 systems, fresh 2026 tasks). | L-D-1 | Benchmark tasks, not production. |
| 2 | Blind AI reviewers reach AUC 0.71–0.74 on fresh tasks and pass about 3 in 10 failed completions. | L-D5-1 | Single run. One reviewer family and one prompt. No repository context, no execution. Hard matched pairs. |
| 3 | The same reviewer scores 0.97 on 2024 SWE-bench, so accuracy measured on benchmarks overstates oversight. | L-D5-3 | Memorization is inferred. |
| 4 | Pre-registered: the reviewer rates a stronger agent's failure 7 points more likely to pass (p<0.001). It is fooled 40% vs 29% (exact p=0.008). | L-D8-1, L-D8-2 | The failures may be near misses. H2 loses significance without the reviewer's own family. Reading-only reviewer. |
| 5 | In production, an AI reviewer's silence before any human engaged lowered failures by 0.49pp. A lane of the smallest PRs does at least as well. | `E9_verify.md` may-claim 1–2, may-not 1 | Silence is not approval. The data predate the approval features. |
| 6 | No evidence that a vendor's reviewer goes easier on its own agent. The test cannot see differences under about 10pp. | `E9_verify.md` may-claim 5, may-not 4 | The independence case rests on design, not on measured bias. |
| 7 | A random lane is balanced by construction: lane PRs fail at 0.98–0.99 times the rate of reviewed PRs from the same organisation. | `E10_verify.md` may-claim 6 | Exploratory replay. |
| 8 | A random lane sized by the organisation's own reviewed PRs opened in all 32 large organisations. It held the budget in expectation in 30 of 32 (1.70 escapes per 1,000). | `E10_verify.md` may-claim 2, 5 | Realized, 6 of 32 were over (may-not 1). The drift guard missed sudden shifts (may-not 7). |
| 9 | Risk-selected certification fails inside one organisation. It needs about 1,460–14,700 window PRs, and no organisation has more than 4,090. Inside an organisation the network lane is no better than a random one. | `E8_verify.md` may-claim 2, 6 | Specific to this bound's constants (may-not 3). |
| 10 | Lanes left alone drift. Random audits, not re-certification, held the budget. | L-E6-1, L-E6b-5 | One quarter, already analysed, replay only. |
| 11 | A product's cumulative record from other repositories predicts failures in a given repository at chance. A recent cross-customer record caught one product's regression. | L-E2-2, L-E4-5 | This cuts against cross-customer ratings. The regression is a single episode. |

The labels are human failure comments flagged by regex. No revert or incident outcome has been measured (ledger §4).

## 6. The frontier asset

- **Owned today.**
  - A pre-registered result that AI review weakens as agents strengthen (D8). No vendor publishes its judge's recall
    against agent strength (note 17).
  - Replay infrastructure showing which audit designs hold an error budget inside one organisation (E8, E10).
  - Both are copyable within a quarter. Neither is a moat.
- **Built by the business.** Deep-verified labels on random samples of AI-approved production PRs, across vendors
  and customers. Approver vendors cannot produce this about themselves credibly. Audit firms lack the execution
  stack. GRC platforms lack verification.
- **Why it is hard to copy.** Position, not technique: the statistics are textbook. The hard part is having no
  product in the approval path, and earning auditors' acceptance.
- **Not a moat.** Selling the labels as training data (note 16: about $0.1–0.3M a year; it would damage independence).

## 7. Competitive map (checked December 2026)

| Company | What it does | What T2 does that it does not | Copy speed |
|---|---|---|---|
| GitHub Copilot approvals | Approvals count toward required reviews. Outcome metrics stop at merge | Random post-merge deep verification; grading other vendors | A holdout setting takes weeks. Independence never |
| Dash0 AutoMerge ($110M, Balderton) | Self-graded "agreement with humans"; replays configs on saved samples; SOC 2 guidance | A random holdout, a post-merge bound, independence | Weeks. The closest product |
| CodeRabbit ($143M) | Auto-merges low-risk PRs; Verify runs tests; sponsored the report urging escape tracking | It sells the review it would grade | One quarter for a self-reported dashboard |
| Greptile ($50M, Menlo) | Auto-approve beta; TREX sandbox runs; calls itself "independent" | It is an approver, not an auditor | One quarter |
| Qodo ($120M) | Auto Approval Workflows; no outcome metric | Same as above | One quarter |
| Anthropic Claude Approvals | Approvals under a repo policy; humans review a risk-weighted sample of its own approvals in-house | Random (not risk-weighted) sampling; disclosed rate; independence | Already practises self-sampling |
| Martian Code Review Bench | Independent tool-level benchmark on public repos | The customer's own lane, post-merge outcomes, per-organisation certificates | One quarter for private runs; no sign it plans them |
| Schellman, A-LIGN | SOC 2 / AIUC-1 attestation; test that approvals exist | Execution-backed re-performance at PR scale | 6–12 months to add procedures; more likely partners |
| AIUC ($55M) | Quarterly certification of agent vendors | Customer-side, continuous, per-lane escape rates | Months |

Searches on 2026-12-10 found no approver publishing post-merge accuracy and no SOC 2 firm guidance on re-performing
AI-approved PRs. Absence from public pages is not proof (note 13).

## 8. What the VCs' portfolios are not doing

- **Approvers:** Dash0 (Balderton), CodeRabbit (Atomico, Smash), Greptile (Menlo), Macroscope (Lightspeed), Qodo
  (Qumra).
- **Judges on 100% of traffic:** Braintrust (a16z, ICONIQ, Greylock, Elad Gil), Judgment Labs and Raindrop
  (Lightspeed), LangChain (Benchmark, Sequoia, Amplify).
- **Model-level scores.** Lightspeed, Khosla, a16z, Felicis and Kleiner Perkins: Arena.
- **Vendor-level certification.** NFDG and Ribbit: AIUC.
- **The gap.** Every one of these either approves code or grades it with a judge it controls. None measures, on a
  random production sample, how often an approver's passes later fail, independent of the approver.
- **Least-conflicted leads (note 12):** Redpoint, Conviction, Accel, Thrive, NEA, Bessemer, Basis Set.

## 9. Moat and network effects, honestly

- **Do-it-yourself is a real threat.** E10 shows one large organisation can randomize its own lane and certify it from
  its control group. A 5% random human re-review is "a sprint" (note 14), and Anthropic already samples its own
  approvals.
- **What remains against DIY.** The expert-and-execution stack, and independence.
- **Independence has no buyer yet.** No auditor has said it prefers independent sampling to vendor self-reports.
  E9 found no evidence that same-vendor review is softer, so we cannot sell bias, only that an approver should not
  grade itself.
- **What a network adds.**
  1. **Drift warning.** A recent cross-customer record caught one product's regression (L-E4-5). E10's misses were
     sudden drift that a per-organisation guard missed. Whether a network signal would have caught them is untested.
  2. **Amortized tooling.** Lower cost per audit.
  3. **An escape index across approvers.** Its value to any one buyer may be small: outcome rates are mostly
     environmental (L-E2-2), and network records added nothing inside an organisation (`E10_verify.md` may-claim 8).
- **Likely truth.** The network adds drift warnings and comparability, not better certificates. Any moat is auditor
  acceptance plus independence.

## 10. Business model and numbers

- **Pricing (R9, flat).** A $15K 60-day shadow pilot, paid and non-refundable (R1). Then $40–60K a year per
  organisation, up to 300 deep audits, all approvers. Ratings for vendors later; no price anchor exists.
- **Unit cost (assumption).** $210 per deep audit at the central case, with a range of $55–620. At $200 per audit the
  margin is zero, so audit cost must fall below about $90 through execution tooling and mid-rate experts.
- **Volume a customer needs.** 119 clean audits bound a 2.5% escape rate at 95%, and about 750 estimate a 2% rate to
  ±1 point (note 14; `ECONOMICS.md` §6). At a 5–10% holdout, a quarterly certificate needs an AI-approved lane of
  about 1,200–2,400 PRs a quarter.
  At the "leading" 12.8% AI-only share that is about 10,000–19,000 merged PRs a quarter; at the median 0.9%,
  130,000 or more. Below that the product is an annual estimate, not a certificate.
- **Market (`ECONOMICS.md` §6, assumptions).** Serviceable: central $32M (2027) and $140M (2029); low $0.7M; high
  $0.95B. $100M ARR needs about 1,700 customers at $60K, a third of the 2029 central pool. The central case is a
  niche; F16 applies.

## 11. Top 5 risks and kill criteria

| Risk | Kill criterion |
|---|---|
| No one pays | Fewer than 2 customers pay at least $15K cash by day 90 |
| No relying party | Fewer than 2 of 5 SOC 2 firms (start with Schellman and A-LIGN) say they would request or weight independent re-performance in 2027 Type II periods, or more than half say a vendor's self-reported holdout suffices |
| An incumbent ships a holdout | GitHub, Dash0 or CodeRabbit ships a random holdout with a post-merge rate, and 2 of 3 design partners call it sufficient |
| The lane is too small | Fewer than 5 of 30 qualified targets have at least 1,200 AI-approved PRs a quarter |
| Deep verification adds nothing, or costs too much | In the first 300 random audits, verified escapes exceed 30-day reverts and fix-forwards by less than 1 per 100 PRs, or the median audit costs over $150 |

## 12. 90-day plan

**Experiments ($0, public data).** (1) 30-day revert and fix-forward labels for merged AIDev agent PRs (R3), to test
how much reverts miss. (2) A simulated random holdout of E9's AI-reviewed PRs, for per-approver sample sizes. (3)
E11's result. (4) E10 replayed with a cross-organisation drift signal.

**Conversations.** 5 SOC 2 auditors (the kill question); 15 platform leads at public AI-approval adopters (Intercom,
Rewind, PostHog, Customer.io, Tessl, Dash0 and Qodo users); Vanta and Drata on the evidence channel; 2 approver
vendors on paying for a rating.

**Pilots, days 30–90.** Two paid shadow pilots: a random sample of merged AI-approved PRs, deep-verified and compared
with reverts and the vendor's metric, with the memo reviewed by the customer's auditor.

**What changes the plan.** Auditors accept self-reports: sell to engineering as a lane controller. Vendors want
ratings more than buyers want audits: sell certification to vendors. No excess escapes found: stop.

## 13. Needs proof

| Claim we would like to make | Experiment that would settle it |
|---|---|
| Deep verification finds escapes that reverts and vendor metrics miss | 300 random AI-approved merged PRs at 2 customers, verified blind and compared with 30-day reverts and fix-forwards |
| Production AI approvers, including ones that execute code (TREX, Verify, Copilot Max), miss failures at rates like D5 | The same holdout, stratified by approver |
| Approvers weaken as agents strengthen in production | Escape rate by agent capability tier inside the holdout; and D8 repeated with execution-capable reviewers |
| Same-vendor approval is softer | Pooled holdouts with enough disagreement pairs to detect 5pp (E9 could see only about 10pp) |
| Cross-customer approver ratings inform a single buyer | An organisation × approver variance split across at least 10 customers |
| A network drift signal beats per-organisation guards | E10 replay with a cross-organisation signal; then live |
| Auditors weight independent sampling over self-reports | 5 auditor interviews, then one Type II period with the memo |
| A deep audit can cost under $90 | Time-and-cost log over the pilots |

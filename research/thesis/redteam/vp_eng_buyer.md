# Red team: the VP of Engineering who is being sold Mainprise

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Seat: VP of Engineering, 600 engineers, about 12,000 agent PRs a quarter from Copilot coding agent, Claude Code and
Codex; an AI approver just turned on for some repositories. Written 2026-12-10. E12 and E13 are not assumed. Four free
web searches; $0 spent. "My estimate" marks a buyer's assumption, with its basis.*

## 1. Verdict in five lines

1. I would not buy the controller as pitched. It throttles the AI approval lane I already run, and the evidence covers a random lane I don't have.
2. At my volume a 2.5 budget saves about 190 reviewer-hours a quarter (0.36 of an engineer). That is worth about $49k a year before defects.
3. At the median organisation, break-even is about $400–680 per escape. My estimate of a shipped reviewer-catchable defect is about $1,550. So the lane loses money for me at every budget on the menu.
4. My platform team can build the holdout in a sprint. I would buy only what I can't build: approval provenance across vendors, and an independent attestation if my auditor asks for one.
5. I would take a $10k, 30-day shadow backfill of my existing approver lane. That is a partner meeting, not a purchase.

## 2. Attacks, ranked by severity

### A1 (fatal to the pitch as written). It is the wrong lane for a buyer who already runs an AI approver

**Argument.** Under required reviews, a PR can skip human review only if something approves it or it is on a bypass list. Mainprise "never casts an approval" (SYNTHESIS §3), and my security team will not put a vendor on the bypass list. So in practice the lane means "merge on the AI's approval". For me the product is a cap on the AI-approved share I already run. At a strict budget it would cut that share to 3.5–12%. Teams that publish their numbers run AI-only lanes of 19–58%: Intercom 19.2%, PostHog about 20%, Rewind about 40%, Dash0 46%, Vercel 58% (unverified) (note 15 §4). I would be signing a rollback.

Second, E10's guarantee holds because lane PRs are random, so reviewed PRs are their control group (L-E10-5). My approver's lane is not random, so E10 says nothing about it. The approver's live verdict is untested (SYNTHESIS §13); its proxy, AI silence, bought nothing where AI review is common (`E11_verify.md` may-claim 6).

**Illustration (my arithmetic, assumed inputs).** Suppose the approver passes 30% of agent PRs and those fail at 3% (half a 6% base). Then I already ship about 9 reviewer-catchable failures per 1,000 agent PRs. Only the "10" budget would leave my lane intact.

**What would answer it.** A reframe: lead with measuring the lane the buyer already runs. And a target change: K3 picks buyers already running AI approval on 5,000+ PRs, the buyers this pitch shrinks; a buyer who has not turned approval on would see the lane as an on-ramp.

**$0 test.** On E9's data, treat AI-silent PRs as a stand-in approver lane at 20%, 40% and 60% of each organisation's PRs, and report escapes per 1,000 total PRs. Above 5 at 20% means "sign 2.5" asks approver users to roll back. Silence is not approval (`E9_verify.md` may-not 1). Also ask the 20 K-series buyers their AI-approved share.

### A2 (serious). Break-even at the median organisation is under my cost of a defect

**Argument.** `ECONOMICS.md` §4.3 puts break-even at $740–1,100 per escape. That figure uses pooled coverage of 6.35%, and three low-failure organisations hold half the lane (L-E10-2). At my volume and the median organisation's coverage (my arithmetic: $29 × coverage × 12,000, divided by escapes at E10's pooled rates):

| Budget | Median coverage | Net value a quarter | Expected escapes | Break-even per escape | At full budget |
|---|---|---|---|---|---|
| 2.5 | 3.5% | $12,180 | 20 | $597 | $406 |
| 5 | 7.3% | $25,404 | 40 | $636 | $423 |
| 10 | 14.2% | $49,416 | 73 | $677 | $412 |

The median organisation's escape rate is not reported; I assume the pooled rate, since the lane is sized to spend the budget.

**My estimate of a shipped reviewer-catchable defect: about $1,550 (range $600–4,000).**
- 60% are caught within a week and fixed by a follow-up PR, at about 2.5 engineer-hours: $250.
- 30% reach users: a ticket, triage, a fix, QA and a deploy, about 15 hours across three people: $1,500.
- 9% become Sev3 or Sev2 incidents, with on-call, rollback and a postmortem: $5,000.
- 1% become Sev1, with customer credits: $50,000.

Basis: $100 an hour (`ECONOMICS.md` §2.2); one vendor's P1 example is $900 of engineering time alone (Pinpoint); Honeycomb's incidents grew with change volume (note 15 §4).

The label may count CI failures that required checks still catch: 66 of 150 confirmed defects (ledger §4 item 4). Even if I drop those, about $870 per labelled escape is still above $680.

**What would answer it.** A pilot that prices fix-forwards and incidents in my repositories. **$0 test:** compute break-even per organisation from `results/randomized_lanes.json` (net value ÷ realized escapes); report the median and the share under $1,000, and put the median on the economics slide.

### A3 (serious). The budget is written in a unit nobody at my company tracks

**Argument.** An "escape" is a review comment flagged by a regex, with precision 0.59 and recall 0.31 (L-E1-10). Silent defects count as successes (ledger §4 item 3), and many flags are CI failures. The unit can be off by about 2x in either direction. Per skipped PR, the rate is about 27 escapes per 1,000 lane PRs (`E11_verify.md` may-claim 4). My staff engineers will hear that as "1 in 37 skipped PRs ships a problem a reviewer flagged", not "2.5 per 1,000". Only 22% of teams track escaped defects (LeadDev, note 15).

**What would answer it.** A budget in units my SRE reports (30-day reverts and fix-forwards, Sev2+ incidents linked to a PR), and the 200-PR blind check (K5) judged by my staff engineers. **$0 test:** run R3 before buyer calls: on AIDev, map E10's lane-PR escapes to 30-day reverts and fix-forwards.

### A4 (serious). Who refuses to sign, and the repositories I would sign for are too small

**Would I sign?** At 12,000 PRs a quarter:
- **2.5** allows 30 escapes. I would sign it for internal tools, docs and test code.
- **5** allows 60. I would sign it only for internal tools.
- **10** allows 120. I would never sign it in writing.

**Who refuses, and why:**
- **CISO or head of GRC.** A written defect tolerance on the change-management control. Dash0's own guidance calls auto-merge "the hardest point to defend in an audit". A-LIGN is secondhand-reported as "not seeing fully AI-only code review (no human) accepted as standard" (note 15 §5).
- **General counsel.** After an incident, a signed "we accept 30 defects a quarter" is discoverable.
- **Code owners for payments, auth and data.** Their paths stay CODEOWNERS-only.
- **SRE leads.** The lane has no link to their incident data.

**The trap.** The repository groups I would sign for open well under 800 agent PRs a quarter, and E10 supports no claim below about 800 (`E10_verify.md` may-not 8).

**What would answer it.** Present the budget as a trade ("up to $X of rework a quarter for Y reviewer-hours, revoked automatically"), and hold K2 calls with the CISO and counsel present. **$0 test:** in the 32 focal organisations, count agent PRs a quarter in docs, tests, tools or internal directories. If few exceed 800, the signable lane cannot be certified.

### A5 (serious). I can build most of it in a sprint

**What my platform team would build** (my estimate: two engineers for two weeks, about $16k, then 0.1 of an engineer): a ruleset that sends a random 5–10% of AI-approved PRs to a human with inclusion probabilities logged; a weekly query of holdout PRs where the human requested changes; reverts from the analytics tool we already pay for; and E10's sizing rule, which fits on a page (MOAT §3.1).

**Buying costs** a $10–15k pilot, $25k a year and a 6–10 week security review of a vendor with no SOC 2 report, pen test or insurance. At a 2.5 budget that buys 0.36 of an engineer.

**What I can't easily build:** detection of approvals an agent cast through a human's account (71 of 263 gated merges at one fintech, note 15 §6), cross-vendor false-approval comparisons, and an attestation independent of me.

**What would answer it.** Open-source the controller; sell provenance and independence. **$0 test:** build the approval-ledger prototype on the public GitHub API (week of 28 Dec). If the share of approvals with an ambiguous actor is near zero, provenance cannot be shown before a pilot.

### A6 (serious). Vendor releases are exactly the drift the controller misses

**Argument.** Three vendors change models and harnesses every few weeks. E10's overruns were sudden jumps the 7-day guard missed (L-E10-6); Codex's failure rate doubled in Feb–Mar 2026 (RESULTS item 7); CUSUM is untested (K6); E12 has no result. At a 3.5% lane I get about 42 audits a quarter and about 1–2 expected audit failures. The check on whether behaviour changes once review is skipped (ledger §4 item 6) is nearly blind at my volume.

**What would answer it.** K6, or a rule I would accept today: close the lane for 14 days after any agent or model version change. **$0 test:** replay that rule on E10's test quarter using product release dates. Report the coverage lost and whether nodetool-ai and vm0-ai come within budget.

### A7 (minor). My default is to wait a quarter

**Argument.** My searches found no holdout setting in Copilot approvals or Dash0 AutoMerge as of 2026-12-10. Copilot already limits approval by path; Dash0 starts in dry run and lets reviewers mark each decision right or wrong. A free holdout is weeks of work for either. Also, the data hold no private repositories (ledger §4 item 13).

**What would answer it.** K7, my auditor's written view on a vendor's own holdout, and the pilot.

## 3. What the founders would have to show to change my verdict

1. **A 30-day shadow pilot at my company that delivers:**
   - by day 7, a 90-day approval ledger with each approver's AI-only share by repository group, plus 20 hand-checkable cases of approvals cast through a human's account (or proof that there are none);
   - by day 30, my approver lane's implied escapes per 1,000 with an interval, and the random lane by repository group at budgets of 2.5, 5 and 10, each with its break-even cost per escape;
   - a 200-PR label check judged by my staff engineers, at 70% precision or better, with at least half of the escapes mapping to reverts, fix-forwards or incidents.
2. **Security.** Self-hosted, metadata only, no write scope, never on the bypass list. Security review done in 3 weeks or less.
3. **Auditor.** A written statement from our SOC 2 firm that the evidence pack counts as monitoring of the AI-approval control, and that a self-run holdout counts for less (K4). Without that, I build.
4. **Price and budget.** $10k for the pilot from platform tooling, under my assumed $25k signing limit. Then $20–30k a year from the developer-productivity budget if it replaces my build. $50k+ only if GRC co-funds after an auditor asks, or if it decides agent spend (my estimate: $1–1.5M a year across three tools; E13 is pending).
5. **What would make me buy anyway:** an auditor's request or finding on AI approvals (strongest); a Sev1 traced to an AI-approved PR, after which the board wants a rate within a week; an insurer questionnaire on AI-approved code; or review queues as the bottleneck (agentic PRs wait 1,055 minutes at P75, per LinearB), with a signed budget as cover to expand AI approval.

## 4. A better wedge

**I found no materially different wedge in this evidence. I found a better order.** Sell "measure and certify the AI approval lane you already run" first:
- the holdout of approved PRs;
- the per-approver false-approval rate;
- approval provenance;
- a revoke trigger.

The random skip lane becomes an option for cautious buyers.

**Why this order is better:** it matches the lane that exists (19–58% at published adopters, against 3.5%); it asks me to measure a risk already taken, not sign a new one; and it serves this quarter's decision, whether to expand AI approval or pull it back.

**Why it is not new:** it is T2 grafted onto T1, just as copyable by an approver vendor, and thin on power: 30% approval with a 5% holdout gives about 180 reviewed PRs a quarter, a bound several points wide. My bigger budget is agent spend (T5), and E13 must first show configurations differ detectably at my volume.

## 5. Sources

Repository, under `research/`: `thesis/SYNTHESIS.md`; `thesis/ECONOMICS.md` §2.2, §4.3; `thesis/EVIDENCE_LEDGER.md`; `studies/E_agent_prs_in_the_wild/audits/E10_verify.md`, `E11_verify.md`; `RESULTS.md`; `landscape/14-compliance-audit-evidence.md`, `15-agent-gating-automerge.md`; `thesis/judging/MOAT_memo.md`; `ideation/round1/audits/friend_evidence_budget__buyer.md`.

Looked up 2026-12-10 (search summaries unless stated):
- GitHub, Copilot approvals preview: https://github.blog/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests
- GitHub, approvals GA: https://github.blog/changelog/2026-10-28-copilot-code-review-merge-with-confidence-with-max-and-approvals
- Dash0 AutoMerge: https://www.dash0.com/automerge and https://www.dash0.com/changelog/automerge-is-generally-available
- Dash0 compliance guidance (note 15): https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance
- Vercel (returned 404 on fetch; search summary only): https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review
- Pinpoint, cost of production bugs (vendor blog; no authoritative figure found): https://www.testwithpinpoint.com/blog/real-cost-production-bugs
- LeadDev survey (note 15): https://leaddev.com/wp-content/uploads/2026/11/FINALL-AI-Code-Review-Report-2026.pdf

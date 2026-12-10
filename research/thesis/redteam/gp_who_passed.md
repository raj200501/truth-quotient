# Pass memo (role-play): Mainprise, then framed as certified autonomy for coding agents

*Role-play: an AI agent in this program wrote this memo as a GP whose fund backs evals, RL-environment, data-lab and AI code review companies. No investor took a meeting or wrote it.*

*Internal, 2026-12-10, from the seat of a GP who took a first meeting. Our fund backs evals, RL-environment, data-lab and AI
code review companies; attack 8 discloses the conflict. Inputs are listed in section 5. E12 and E13 have no results,
and I assume none.*

## 1. Verdict in five lines

1. **Pass.** A rigorous team, but the evidence supports a different product from the one pitched.
2. E10 tested a random lane that ignores the AI approver; the pitch sells a controller on AI approvals. Early
   adopters auto-approve 19–46% of PRs; the certified lane is 3.5% at the median organisation.
3. At strict budgets the buyer's net value is about $41k a year at 10,000 agent PRs a quarter, before shipped
   defects. A $25k fee leaves little, and no buyer has priced a shipped defect.
4. The rule fits on a page, no auditor, insurer or regulator asks for independent evidence, and the natural
   acquirers would destroy its only moat. It is a feature.
5. I reverse if three paid pilots at 10,000+ agent PRs a quarter sign a written budget of 5+ per 1,000, and two SOC 2
   firms say in writing that they would rely on an independent holdout (section 3).

## 2. Attacks, ranked by severity

### Attack 1 (fatal). The evidence tests a random lane, not a controller on AI approvals

**Argument.** E10's lane is a random draw from all eligible agent PRs, controlled by the reviewed majority. That
works because the draw is random (L-E10-5: 0.98 times the control rate), so lane PRs fail at the base rate: about 27
escapes per 1,000 lane PRs (`E11_verify.md`). The approver adds nothing to that lane. The pitch's second design, a
random holdout that grades each approver, is untested: the public data predate approval features (ledger §4 item
32). Holdouts are also small. At 400 holdout PRs a year per approver, a test to tell a 2% from a 4%
false-approval rate has about 38% power (my arithmetic, two-sided 5%). Certifying an approver-selected lane from its
holdout alone is close to E8's isolated certifier, which opened once in a quarter (L-E8-2). That result is specific to
its bound (`E8_verify.md` may-not 3), but it is the nearest evidence.

Adopters are already past 3.5%. Intercom auto-approves over 19% of PRs and Rewind classifies about 40% for
auto-approval (Rootly, 17 Nov 2026); Dash0's monorepo auto-approves 46% (note 15 §2). For them a certified 3.5% lane
says "cut autonomy". The MOAT memo (§6) flagged this; the synthesis did not answer it.

**What would answer it.** A reframe plus a $0 test. Pick one product: (a) a random lane that ignores the approver, or
(b) a holdout that grades the approver's own lane. Then show that the chosen one opens at a buyer's volume.

**$0 test.** On E9's data, treat "AI reviewer silent before any human engaged" as the approver's verdict. Certify
that lane only from a 5–10% random holdout of it, per organisation, with E10's bound. Count how many of the 32 focal
organisations open, and at what coverage. If few open, product (b) certifies nothing in a quarter.

### Attack 2 (serious). Value per buyer is small, may be negative, and the price has no anchor

**Argument.** A median organisation at 10,000 agent PRs a quarter skips about 1,400 reviews a year at 3.5%: about
$41k net value at `ECONOMICS.md`'s assumed $29 per skip. If lane PRs fail at E10's 2.7% and 90% go unaudited, it
ships about 34 reviewer-caught failures a year (my arithmetic). At $500 each, the buyer loses about $1k after a $25k
fee. Break-even is about $900–1,100 per shipped defect, and no source prices one (§4.3). The price itself is $0.63
per agent PR for a 3.5% lane; Dash0 charges $0.60 per PR for the whole approval decision (§5). The simulated buyer
offered $40k, about all of its net value.

**What would answer it.** Pilot measurement: the cost of a shipped, reviewer-catchable defect at 3 pilots.

**$0 test.** Add 30-day reverts and fix-forwards to AIDev's merged agent PRs and report what share of E10's lane
escapes became one. Low means escapes are cheap; high means the lane destroys value at any fee.

### Attack 3 (serious). The market is unmeasured, and the measured part is tiny

**Argument.** Central serviceable market: $26M (2027) to $98M (2029), with a 1,000x low-to-high spread. Every
multiplier except coverage is an unsourced Assumption (`ECONOMICS.md` §6). Only 32 of 11,097 public owners had 500+
agent PRs in a quarter; none outside GitHub reached 5,000 (§1.2). AI-only review is 0.9% of merged PRs at the median
company (note 15 §6). $100M ARR needs 15,000+ agent PRs per customer, budgets of 5–10, a $50k+ independent tier and
T5, all at once (`SYNTHESIS.md` §8). E11 removed stratification (`E11_verify.md` may-claim 2).

**What would answer it.** K3, against a named list of 40 organisations with volume estimates.

**$0 test.** Partial: count organisations that publish agent-PR volumes (PostHog, Vercel, Intercom, Rootly).

### Attack 4 (serious). The buyer is split, and the paying half is told to keep humans in the loop

**Argument.** Engineering wants more autonomy, and every vendor sells it. Compliance wants evidence, and its whole
budget is $24–49k (`ECONOMICS.md` summary). The compliance channel advises against skipping review. Dash0's
compliance guidance (updated 3 Dec 2026) recommends Auto-approve over Auto-merge and says branch protection must
enforce human approval. A-LIGN, quoted secondhand on Vanta's forum, is "not seeing fully AI-only code review (no
human) accepted as standard". The organisations that need a SOC 2 evidence pack are the ones least able to turn the
lane on. Mainprise asks one person to sign "we accept 2.5–5 shipped failures per 1,000 agent PRs". In the LeadDev
survey, only 22% track escaped defects at all (note 15 §6).

**What would answer it.** K2, with the signature in writing.

**$0 test.** None. Read the AICPA exposure draft itself before 15 Jan 2027; the team has quoted only news coverage
(note 15, item 7).

### Attack 5 (serious). Feature, not company

**Argument.** The method is CSP-1, Clopper–Pearson and Horvitz–Thompson (MOAT memo §3.1). Dash0 ships monthly: production
health on 24 Nov, SOC 2 sampling guidance on 3 Dec. A holdout is "weeks of work" for it (note 15 §7). Rootly proposes
monthly human sampling in-house; Anthropic samples its own approvals (note 14 §3). Independence is the claimed moat,
but E9 found no softer same-vendor review and cannot see gaps under 10 points (L-E9-7), and no relying party exists
(ledger §4 item 20). A-LIGN accepts AI review "provided control activities exist around the AI tool"; a vendor's own
holdout may meet that.

**What would answer it.** K4: 2 of 5 SOC 2 firms say a vendor's self-reported holdout is not enough.

**$0 test.** None for copying. For independence: re-run E9's same-vendor test on newer public PRs, if they can see a
5-point gap. If not, keep independence as a design note, not a selling point.

### Attack 6 (serious). Why now is a window for incumbents, not for a startup

**Argument.** Copilot approvals are off by default (28 Oct 2026). The AICPA draft applies from engagements beginning
31 Dec 2027, and none of its AI points of focus covers AI-approved code (note 14). The founders are early on demand
and late on technique: by the time auditors ask, GitHub and Dash0 can ship a holdout free (K7).

**What would answer it.** A named prospect whose auditor, insurer or bank customer asks for outcome evidence on AI
approvals within 12 months.

**$0 test.** Count requests for correctness evidence, not approval records, in Vanta and Drata community threads and
auditors' public guidance to 15 Jan 2027.

### Attack 7 (serious). The certification metric is a proxy

**Argument.** An "escape" is a regex-flagged review comment: precision 50–67%, recall 0.31 (ledger §4 item 2). 66
of 150 blind-confirmed defects were CI failures raised inside review (§4 item 4), which CI may still catch when review
is skipped. Escapes may be overstated or understated; nobody knows which. Nothing is post-merge, the test quarter was
reused, and behaviour may change once review is really skipped (§4 items 1, 6, 7). A CPA cannot rely on this label.

**What would answer it.** K5 at a pilot: a 200-PR blind check, plus revert and incident linkage.

**$0 test.** The revert and fix-forward labels from attack 2. Also re-run E10 with CI-only failure reports dropped,
and report how coverage and escapes move.

### Attack 8 (minor for the company, real for us). The exit and our conflict

**Argument.** The GP memo's likely outcome is a $20–60M acquisition. The natural buyers are gate vendors (Dash0,
CodeRabbit, GitHub), analytics vendors (Jellyfish, LinearB, Faros) and GRC platforms (Vanta, Drata). A gate vendor
that buys it ends its independence, which is the only part incumbents cannot copy. AI-safety tooling exits have been
weak: Virtue AI went to Fortinet at an "immaterial" price (note 06, A11). Our own conflict: the pitch says our
approver companies cannot grade themselves. That is a reason for the founders to pitch funds that hold no approver
vendor. It is not a flaw in the company.

**What would answer it.** A reframe: one exploratory conversation with an acquirer whose value rises with
independence (a GRC platform, an audit firm, an insurer). **$0 test.** None.

### Attack 9 (minor). No network effect yet

Network records added nothing inside an organisation (L-E8-5, L-E10-7). Labels accrue only with customers, and
none exist. Answer: E12 as pre-registered; if it fails, say so. **$0 test.** E12 itself.

## 3. What would make me reverse

All by 8 Mar 2027, the founders' own decision date:

1. **Three paid shadow pilots** at $15k+, at 10,000+ agent PRs a quarter (K1, K3 at a higher bar).
2. **Signed budgets.** 3+ buyers sign 5+ escapes per 1,000 for a named repository group, with the yearly count of
   shipped failures on the page (K2).
3. **One product, shown to open.** Attack 1's $0 test shows that the approver-holdout design certifies a lane at
   pilot volume, or the founders drop "AI approvals" from the headline and sell the random lane alone.
4. **A priced defect.** At least one pilot prices a shipped, reviewer-catchable failure below $1,000, and the revert
   labels show comment escapes are real (K5 at 70%+).
5. **A relying party.** Two of five SOC 2 firms say in writing that they would rely on an independent holdout and
   that a vendor's own holdout would not suffice (K4).
6. **An expansion with data.** Either E12 shows lead time or E13 shows detectable configuration differences. Without
   one of them, the ceiling is the $20–60M outcome.

Items 1, 2 and 5 together move me to a partner meeting. Adding item 3 or 4 moves me to a term sheet.

## 4. The pitch I would back

**The neutral randomized-trial layer for coding-agent spend.** It is not a review-skipping lane. It answers "which
agents, models and effort settings should we pay for?" by randomizing dispatch across eligible work. It scores each
configuration on cost per merged PR with no revert or follow-up fix, outcomes Rootly already tells teams to track.
It never uses AI grades. The approval ledger is the free way in, and the skip-review lane
is a later feature.

**Why it is stronger than T1 on this evidence:**
- **Bigger budget line:** agent spend, not review savings or the $24–49k compliance budget (GP memo §3).
- **Neutrality has a concrete reason:** the buyer is choosing between vendors. In T1 it is a design argument (L-E9-7).
- **No signed escapes:** nobody accepts a count of shipped failures.
- **It reuses what worked:** randomization was balanced in replay (L-E10-5).
- **The door-opener meets a control already in force:** at one fintech 71 of 263 gated merges (27%) rested on an
  agent's approval cast through a human's account (note 15 §6), and auditors already sample who approved each change.

**Why it may still fail.** Product explains about 6% of variance in failure reports, repository about a third
(L-E4-1), so differences may be undetectable at a buyer's volume. Faros, LaunchDarkly and OpenAI-owned Statsig crowd
it (GP memo §3). E13 decides; it has no result. If under 25% of eligible owners show a 4-point within-repository
difference (K8), I see no better wedge here. The honest company is then the approval ledger plus evidence pack, sold
as a feature to GRC platforms, with an acquisition as the plan.

## 5. Sources

Repository: `SYNTHESIS.md`; GP, MOAT and DD memos; `ECONOMICS.md`; `EVIDENCE_LEDGER.md`; `E10_verify.md`;
`E11_verify.md`; `RESULTS.md`; landscape notes 06, 12, 14, 15; `E13_PREREG.md`.

Web, accessed 2026-12-10 (fetched unless marked):
- [Dash0 AutoMerge compliance guidance, updated 3 Dec 2026](https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance)
- [Dash0 changelog: AutoMerge reads your production health, 24 Nov 2026](https://www.dash0.com/changelog/automerge-reads-your-production-health)
- [Dash0 AutoMerge GA, 18 Nov 2026](https://www.dash0.com/changelog/automerge-is-generally-available) (via note 15)
- [Rootly: When should AI be allowed to approve a pull request?, 17 Nov 2026](https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request)
- [Vanta community: AI-only code reviews and SOC 2 change management, 3 Jun 2026](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e)
- [GitHub changelog: Copilot approvals GA, 28 Oct 2026](https://github.blog/changelog/2026-10-28-copilot-code-review-merge-with-confidence-with-max-and-approvals)
- [GitHub changelog: Copilot code review API management, 6 Nov 2026](https://github.blog/changelog/2026-11-06-copilot-code-review-api-management-and-review-overview-updates) (search summary)

Searches found no December GitHub entry and no vendor offering a random holdout or post-merge escape rate. Absence on
public pages is not proof.

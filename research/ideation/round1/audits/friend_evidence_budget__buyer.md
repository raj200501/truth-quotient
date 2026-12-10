# Buyer audit: evidence budgets for agent release claims (`friend_evidence_budget.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

Lens: Head of Developer Platform. 600 engineers, ~200 repos, Copilot, Claude Code and Codex/Cursor agents. About 2,000 merged agent PRs a month (~2,700 opened). I already pay for an AI reviewer and an analytics tool. Decision due Q1 2027. "My rerun" = my own in-memory computation.

## 1. Verdict
**MAYBE, with conditions.** I would take a $15k, 60-day, self-hosted shadow pilot of one component: random sentinel audits and drift reports on the agent PRs my AI reviewer auto-approves. I would not buy the proposal as written. Its receipts and freshness checks duplicate controls I own, and its certification math does not close at my volume.

## 2. Scores
- **Wedge 3:** five features and no named pain. The sharp piece, controlling an AI auto-approve lane, is buried.
- **Moat 2:** I won't release the outcome pairs. Other repos' failure records predict mine at AUC 0.45–0.52 (E2, E4), so pooling gives me nothing.
- **Novelty 3:** CodeRabbit ([merge low-risk](https://docs.coderabbit.ai/triage/guides/merge-low-risk-pull-requests)) and Cursor ([PR Routing & Approval](https://cursor.com/docs/approval-agents)) already auto-approve. Adding a 5% sample is a sprint for them.
- **Evidence 3:** simulations, 2024 Llama traces and 16 authored fixtures, with no prospective test. E4–E6 make sentinels necessary but put the value in the founder's autonomy lane.
- **Founder fit 5:** rigorous and able to build it, but without the compliance or security credentials this sale needs.
- **Fundability 3:** zero design partners against a seed bar of 3–5. It reads as a reviewer feature.

## 3. Fatal flaws (as written)
1. **It re-sells controls I own.** Freshness comes from required checks on the head SHA plus the merge queue. The receipts are unsigned digests, weaker than the Sigstore-signed [artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) I already have. The fixture "replay" re-runs the approved suite on the current artifact, which is a required CI check. Against my baseline it rejects 0 more failing artifacts; its only gain is 3 cache hits out of 16. The README's first kill criterion is met in my stack.
2. **Certification is volume-starved at one buyer.** My rerun froze the E6 controller (τ=2.5%, π=10%) and replayed it on 20 deployment subsamples of ~2,700 PRs/month:
   - it stayed closed all quarter in 13 of 20 (median coverage 0%, mean 2.0%);
   - the five largest real AIDev owners got 0%;
   - on the full data it reproduces 6.44% coverage.

   The README's gate deploys in 149 of 200 trials only at 30,000 fully labeled claims. I produce about 15k labeled PRs a year, and pooling contradicts E2 and E4.
3. **It notarizes a weak signal.** Green tests after the last edit predict hidden-test pass at within-task AUC 0.58 (D1; 0.53 in D7). 44.6% of runs that said done, claimed tests pass and were really green (n=7,809) still failed.

## 4. Fixable flaws
- **Pitch.** Fix: sell the control loop for AI auto-approval: sentinels with logged inclusion probabilities, Horvitz–Thompson escape rates, drift alarms, two-weekly re-certification of the vendor's threshold, and a SOC 2 evidence pack.
- **Signing and languages.** Receipts are bare hashes, and they parse Python `unittest` output only. Fix: emit Sigstore-signed in-toto attestations and support TypeScript, Go and Java.
- **Baseline.** Fix: rerun the 16 fixtures against required checks, CODEOWNERS on tests and the merge queue, not against the agent's exit code.
- **Labels.** Fix: use reverts within 14 days, linked incidents and hotfix PRs. The regex failure flag has precision 0.59 and recall 0.31.

## 5. Overclaims
- *"Random audits find 1.05 failures on average; 500 targeted + 500 random find 79.58."* This comes from a stipulated detector, overall AUROC ≈0.90 in my rerun. At the measured AUROC of 0.70–0.77, the same 1,000 checks find ≈3.8–6.7 (my binormal rerun): 4–7× random, not 76×.
- *"Naive last-exit-code acceptance wrongly accepts 8 failing artifacts."* The count is right; the baseline is wrong. A required check also accepts 0 of the 8.
- RESULTS E6: *"The live controller held its target in every test month, at every target and audit rate."* At τ=2%, its second open two-week period ran at 2.71–2.94% while covering 1.25–1.32% of PRs. It was open only in January.
- RESULTS E4: *"A customer gets a usable signal within 5–10 PRs, i.e. weeks, not quarters."* Those are PRs with feedback (~48% of PRs). The median deployment opened 2 PRs in the test quarter (p90 17; my count). For most deployments, it takes quarters.

## 6. What would change my mind
Rerun E6 at single-org volume with any pre-registered design (within-org pooling, longer windows, lower confidence). The threshold is median certified coverage of at least 15% across 20 org-sized subsamples, with the lane at or below τ in at least 90% of open periods. Today the median is 0%.

## 7. What I'd steal
Keep random sentinels separate from targeted review, log the inclusion probabilities, and never certify on targeted labels. Re-check the auto-approve threshold every two weeks: set and left alone, the E6 lane drifted to 3.37% against a 2.5% target. I can configure 5% random human review of AI-approved PRs in a sprint. It also measures my reviewer's miss rate, which D5 puts near 30%.

## 8. Buyer lens
**My actual problem.** SOC 2 change management wants an approval on every change. I want low-risk agent PRs auto-approved, as [Vercel](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review) (58% in its largest monorepo) and [Intercom](https://intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe) (19%, with its auditor engaged) do. Auto-approved PRs produce no review labels, so I have no unbiased escape rate. A secondhand report in a [Vanta community thread](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e) (June 2026) says auditor A-LIGN wants "drift and hallucination monitoring" around the AI. Reviewer hours are scarce; CI minutes are not.

**Would-you-sign checklist**
- [x] Fills a gap: none of my vendors' auto-approve docs describes random audits
- [ ] Self-hosted, with no egress of code or transcripts
- [ ] Read-only GitHub App, never on the bypass list
- [ ] Signed, polyglot evidence
- [ ] SOC 2 report or pen test, insurance, and escrow
- [ ] A number my VP Eng accepts (today: median 0 reviews skipped)
- [ ] Our auditor accepts the evidence pack in writing

**Data.** I would share PR metadata, agent and harness tags, check results, review states, merges and reverts, incident IDs, sentinel verdicts and digests, to a self-hosted instance. I would refuse to send code, diffs, transcripts, review text, CI logs, engineer identities or postmortems off our premises. No pooling or training.

**Blockers.** Two founders and $0 means no SOC 2, pen test or insurance. Any write scope puts TQ inside my audited control, so Q1 is shadow-only. The collector "is not sandboxed and supplies no signature", so it fails security review.

**First offer and price.** I would sign a $15k fixed, 60-day shadow pilot. TQ makes no merge decisions and delivers per-deployment outcome records, a 5% sentinel plan my reviewers execute, two-weekly drift reports and an auditor evidence pack. After that I would pay $40k/yr flat for up to 3,000 agent PRs a month (~$1.10–1.70 per PR), with an exit if the auditor withdraws acceptance. I won't pay per seat: f11's $10–30 per developer per month means $72–216k. Value check: E6's 5.8% of reviews skipped is worth ~$110k/yr (30 minutes at $120/hr); my rerun's median is $0.

```json
{
  "path": "research/ideation/round1/audits/friend_evidence_budget__buyer.md",
  "verdict": "MAYBE",
  "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 5, "fundability": 3},
  "fatal_flaws": [
    "Re-sells controls the buyer owns: freshness is required checks on the head SHA plus the merge queue; receipts are unsigned digests weaker than Sigstore/in-toto attestations; the fixture replay arm is a required CI check, so against a real baseline it rejects 0 additional failing artifacts (its only gain is 3 cache hits of 16). The README's first kill criterion is met.",
    "Certification is volume-starved: the frozen E6 controller rerun on 20 deployment subsamples at ~2,700 PRs/month stayed closed all quarter in 13 of 20 (median coverage 0%, mean 2.0%) and certified 0% for the five largest real AIDev owners. The README's gate needs 30,000 fully labeled claims (149/200 trials); the buyer has ~15k labeled PRs a year, and pooling contradicts E2/E4.",
    "It notarizes a weak signal: green tests after the last edit predict hidden-test pass at within-task AUC 0.58 (0.53 in D7), and 44.6% of runs that said done, claimed tests pass and were green (n=7,809) still fail."
  ],
  "top_fix": "Re-scope to the independent control loop for AI auto-approval that CodeRabbit, Cursor and Vercel lack: random sentinel sampling with logged inclusion probabilities, Horvitz-Thompson escape rates, drift alarms, two-weekly re-certification of the vendor's threshold, and a SOC 2 change-management evidence pack. Self-hosted, metadata-only; drop receipts and Merkle from the pitch.",
  "mind_changer": "Rerun E6 at single-org volume (20 subsamples at ~2,700 PRs/month plus the largest real owners) with a pre-registered design. Threshold: median certified coverage at least 15% with the lane at or below tau in at least 90% of open two-week periods. Today the median is 0%.",
  "steal": "Keep a random sentinel stream separate from targeted review, log inclusion probabilities, never certify on targeted labels, and re-certify the auto-approve threshold every two weeks (set-and-forget drifted to 3.37% vs 2.5%). Implement 5% random human review of AI-approved PRs in-house; it also measures the AI reviewer's ~30% miss rate (D5).",
  "overclaims": [
    "'500 targeted + 500 random find 79.58' comes from a stipulated AUROC-0.90 detector; at the measured AUROC 0.70-0.77 the same budget finds ~3.8-6.7 (4-7x random, not 76x).",
    "'Naive last-exit-code acceptance wrongly accepts 8 failing artifacts': the count is right but the baseline is a strawman; a required CI check also accepts 0 of 8.",
    "RESULTS E6 'held its target in every test month, at every target': at tau=2% the second open period ran at 2.71-2.94% with 1.25-1.32% coverage; it was open only in January.",
    "RESULTS E4 'usable signal within 5-10 PRs, i.e. weeks, not quarters': those are PRs with feedback (~48% of PRs); the median deployment opened 2 PRs per quarter (p90 17)."
  ],
  "summary": "As a 600-engineer platform buyer I would not buy receipts or freshness: GitHub required checks, the merge queue and signed attestations already cover them. Rerun at my volume, the certification controller is closed most of the time. I would pay $15k for a self-hosted shadow pilot of sentinel audits, drift monitoring and SOC 2 evidence around my AI reviewer's auto-approve lane, and $40k/yr only if my auditor accepts the evidence pack."
}
```

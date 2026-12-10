# Technical due diligence: Afterproof (`outcome_verification.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Numbers were re-checked against `RESULTS.md` and the study JSONs. "Recomputed" means read-only scripts over `data/cache/F/`. Study F is INTERIM.*

## 1. Verdict
**PASS as evidenced.** The pain is real and the buyer-side seat is empty. But the research doesn't support this product, the only customer-service data (Study F) contradicts the lead argument, and the "held" test can't see the failure that data says dominates.

## 2. Scores
- **Wedge sharpness, 6.** Named buyer, guaranteed fixed-fee audit, renewal trigger. But at 100k outcomes a month, 2% is $1,980, the floor; $60k per buyer needs about 250k a month.
- **Moat, 2.** By the proposal's own account, records don't compound. Contract position needs vendors to accept a two-person referee, and Zendesk owns the helpdesk data.
- **Frontier novelty, 4.** The seat is new; the method isn't. Zendesk AutoQA and Intercom Monitors already score every AI conversation.
- **Evidence strength, 2.** Every number comes from coding agents. F shows the headline doesn't transfer, and nothing measures a downstream CX outcome.
- **Founder fit, 3.** The research edge goes unused; the work is identity resolution across helpdesk, telephony, refund and subscription exports, sold to strangers.
- **Fundability now, 3.** A $15k audit with an admitted weak moat reads as a recovery-audit consultancy, and the biggest CX-AI investors back Sierra and Decagon.

## 3. Fatal flaws
1. **The research doesn't transfer, and F says so.**
   - §9 opens with "the agent's word is at chance (0.50)". In τ² customer service the closing claim's within-task AUC is 0.65 [0.62, 0.68], and 0.71 [0.68, 0.74] on action tasks.
   - All 8 systems are individually informative; in coding, 2 of 25 are.
   - Confirmed phantom actions: 0 of 4,197 and 18 of 3,002.
   - The proposal pre-registered "claim AUC ≤ 0.65". It passes by 0.003 overall and fails on actions, and the reader arm never ran.
   - And no vendor bills on the agent's word: Fin bills customer exit; Zendesk, inactivity plus LLM verification.
2. **"Held" can't see the dominant failure.**
   - Of the 890 Fin-style billable failures in τ² 3-domain (customer ended, no handoff; recomputed), 595 (66.9%) left a successful state change in the system of record, including 414 wrong and 67 unwarranted writes.
   - The action test ("the change is in the system of record; no chargeback or reversal within 60 days") certifies them unless the customer complains. Over-refunds don't draw complaints.
   - Catching them means reading the action against policy, which is the reading §9 says tops out at 0.71–0.74.
   - K1's fallback, "narrow to action outcomes", narrows into exactly this blind spot.
3. **The prize may sit under its own kill line.**
   - 14.1% of billable conversations fail (890 of 6,321; telecom 2.7%).
   - F's audit of 10 confident failures blamed 5 on the simulator or ambiguous gold; only 3 were clear agent errors.
   - At that mix, genuine failures are 4–7% before subtracting a human baseline. K2 kills below 5%.

## 4. Fixable flaws
- **Biased baseline.** Within an intent, human-resolved tickets are the AI's escalations. Fix: hold out a random 5% of AI-eligible contacts for humans (E6's sentinel design), or run a pre/post-rollout difference-in-differences by intent.
- **One-sided error.** D5's reviewer also rejects 33–36% of good work. Fix: also report held outcomes the vendor didn't bill. That buys neutrality and gives vendors a reason to co-sign.
- **Enforceability tested last.** Fix: read the audit and dispute clauses in 20 prospects' contracts in weeks 1–2. Build adapters only if at least 5 allow one.
- **"No security review beyond a DPA"** isn't credible for code that reads refunds and chargebacks. Fix: give the buyer SQL templates to run, and take only aggregates and flagged IDs.
- **Omitted vendor facts.** Zendesk's 2–72-hour inactivity window and its May 2026 move to billing only AI-verified resolutions (TechRadar) both shrink the gap.

## 5. Overclaims
- "The agent's word is at chance (0.50)": coding only (D1: 0.502). CX is 0.65, and 0.71 on actions.
- "ranking review by it catches fewer failures than random (15% vs 20%)": 15% is the order that trusts the claim. Used as a risk signal, the same claims catch 30.4% at a 20% budget (`triage_value.json`), so they are informative with the sign inverted.
- "11.4% directly contradicted": of assured PRs that drew feedback (n=221); at least 5.5% of all assured PRs.
- "only local failure history ranks them: 0.63, vs 0.45 ... (paired +0.18, p=0.02)": the PR's own claims rank at 0.58, and the difference's CI is [0.00, 0.25]. Merges tie (0.59 vs 0.59).
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures": measured on code. At D5's operating point and τ²'s 82% success, it would bill about 58–60% of conversations, an under-bill.
- "Pass rate 40.0% / 40.9% / 41.8%" in a row headed "27,348 runs": from 1,010 annotated reports (n=668/127/67).
- "(40% vs 25%; p≈0.09, powered test running)": stale. D8 gives 39.9% vs 29.0%, p=0.008.
- "only downstream outcomes, held in the buyer's systems, close the rest": untested. τ²'s customer "never checks its account the next day."

## 6. What would change my mind
Among the first three paid audits, one vendor credit or written definition change worth at least $25k within 90 days. The buyer's blind QA must confirm at least 90% of 100 sampled flags, and net excess unheld must be at least 5% of billed outcomes against a randomized or pre-rollout baseline.

## 7. What I would steal
- "The seller grades its own invoice."
- The 4A's/IAB controlling-measurement clause as a deliverable.
- A fee forfeited below 5% and gated by a buyer-run blind precision check, with no contingency fees.
- The $0 Fin-rule replay on τ², published as a "billed but failed" rate per system.

## 8. Three weakest numbers or inferences
1. **Carrying "the agent's word is noise" over to CX.** Fix ($0): use F's numbers instead. Blind-label 100 random billable failures, not 10, for simulator and gold artefacts. Continue only if genuine failures are ≥10% of billable conversations in retail and airline.
2. **"Downstream outcomes close the rest."** Fix ($0): build on τ² the check the product would ship. It applies policy rules to the final database state (refund ≤ amount paid, eligibility windows, fare rules), with no transcript. Require ≥50% recall at ≥90% precision on the 481 wrong and unwarranted billable writes.
3. **"Track records work where claims don't" and "failure risk is learned locally" (E4).**
   - In τ² this reverses. On billable 3-domain conversations the claim scores a within-task AUC of 0.68 [0.64, 0.72], against 0.58 [0.55, 0.62] for the system's record (recomputed). Banking flips back: 0.49 vs 0.77.
   - E4's deployment record mostly measures the environment. The repo's all-agent record matches it at every history level: failure AUC 0.648 vs 0.635 at 3–5 PRs, and 0.749 vs 0.752 at 51–100.
   - The product ICC rests on 6 products, with no CI.
   - In τ² 3-domain, tasks explain 27% of outcome variance and systems 2%.
   - So unheld rates will track the buyer's intent mix, which is the vendor's dispute defence.
   - Fix ($0): estimate vendor effects within task or intent only, and in audits compare vendors on matched intents with randomized routing.

```json
{
  "path": "research/ideation/round1/audits/outcome_verification__dd.md",
  "verdict": "PASS",
  "scores": {"wedge": 6, "moat": 2, "novelty": 4, "evidence": 2, "founder_fit": 3, "fundability": 3},
  "fatal_flaws": [
    "The coding evidence doesn't transfer. In τ² customer service the closing claim's within-task AUC is 0.65 [0.62, 0.68] (0.71 on action tasks; 8 of 8 systems informative), not 0.50. Confirmed phantoms: 0/4,197 and 18/3,002. The reader arm never ran, and no vendor bills on the agent's word.",
    "'Held' is blind to the dominant CX failure. 595 of 890 Fin-style billable failures (66.9%) left a successful state change in the system of record, including 414 wrong and 67 unwarranted writes. The action test certifies them, and customer-favourable errors draw no complaint.",
    "The prize may sit under kill line K2. 14.1% of billable conversations fail (telecom 2.7%), but F's audit blames 5 of 10 confident failures on the simulator or ambiguous gold. Genuine failures are about 4-7% before subtracting a human baseline."
  ],
  "top_fix": "Redefine 'held' for actions as policy-conformant, not merely recorded. Before any sales call, show on τ² that a buyer-side rules check over the final database state, with no transcript, catches at least 50% of the 481 wrong or unwarranted billable writes at 90% precision or better.",
  "mind_changer": "Among the first three paid audits, one vendor credit or written definition change worth at least $25k within 90 days. The buyer's blind QA must confirm at least 90% of 100 flags, and net excess unheld must be at least 5% of billed outcomes against a randomized or pre-rollout baseline.",
  "steal": "'The seller grades its own invoice'; the 4A's/IAB controlling-measurement clause as a deliverable; a guaranteed fee gated by a buyer-run blind precision check, with no contingency fees; and the $0 Fin-rule replay on τ² as a public 'billed but failed' rate per system.",
  "overclaims": [
    "'The agent's word is at chance (0.50)': coding only (D1 0.502). CX is 0.65, and 0.71 on actions.",
    "'catches fewer failures than random (15% vs 20%)': a claims-ranked risk score catches 30.4% at a 20% budget (triage_value.json).",
    "'11.4% directly contradicted': of assured PRs that drew feedback (n=221); at least 5.5% of all assured PRs.",
    "'only local failure history ranks them: 0.63 vs 0.45 (+0.18, p=0.02)': claims rank at 0.58; CI [0.00, 0.25]; merges tie at 0.59.",
    "'A frontier reader ... passes 3 in 10 failures': measured on code. The same reviewer rejects 33-36% of good work, so it would bill about 58-60% at 82% true success, an under-bill.",
    "'Pass rate 40.0/40.9/41.8%' under '27,348 runs': from 1,010 annotated reports (n=668/127/67).",
    "'40% vs 25%; p≈0.09': stale; D8 gives 39.9% vs 29.0%, p=0.008.",
    "'only downstream outcomes ... close the rest': untested; τ²'s simulated customer never returns."
  ],
  "summary": "Real buyer pain and an empty buyer-side seat, but the evidence is coding-only. F shows CX claims carry information (0.65-0.71) and phantom actions are near zero. The 'held' test misses 66.9% of billable failures, genuine failures may be 4-7% against a 5% kill line, and the moat is admittedly weak. PASS until a paid audit yields a vendor credit."
}
```

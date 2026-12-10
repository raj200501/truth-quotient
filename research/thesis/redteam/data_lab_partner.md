# Red team: the RL-environment and data-lab partner

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Written 2026-12-10 from the seat of a partner who led 2025–2026 investments on "production traces become environments". E12 and
E13 have no results and none are assumed. Five free web lookups; no money spent.*

## 1. Verdict in five lines

1. **Pass for my fund.** Mainprise is a change-management control sold to a VP of Engineering at $25–60k a year. My
   partners file that under dev tooling and GRC, next to Jellyfish and Vanta, not under frontier-AI infrastructure.
2. **The data exhaust is not a lab asset.** The product's own design (metadata only, never code, R7) forbids it. The
   randomized slice yields tens of usable tasks a year, not thousands.
3. **The randomization is the right tool for the buyer and the wrong one for a lab.** An unbiased escape rate matters
   to an auditor. A lab training a model wants selected hard failures, and the approver vendors already hold those at
   far higher volume.
4. **The one result my world would pay attention to is D8:** an AI verifier gets weaker as the policy it grades gets
   stronger. The deck uses it only on slide 2.
5. **I would take a partner meeting on a different wedge:** sealed, outcome-graded stress tests of code verifiers,
   sold to lab post-training teams. Only if one lab pays for a pilot and D8 replicates across reviewer families.

## 2. Attacks, ranked by severity

### A1. Category: this is dev tooling, not frontier infrastructure (fatal for this fund, not for the company)

**Argument.** My LPs bought the 2026 thesis that labs and neolabs spend on data, environments and evaluation:
contracts "often six to seven figures per quarter" (Epoch, via note 16 §3). Mainprise sells to whoever owns the
change-management control. Its price sits beside the budget lines of SOC 2 plus GRC ($24–49k) and Jellyfish (median
about $35k) (SYNTHESIS §8). Its serviceable market is about $26M in 2027 and $98M in 2029, and every multiplier
except coverage is an assumption (ECONOMICS §6). Its likely exit is a $20–60M acquisition (GP memo §6). The founders
escaped the saturated space by leaving my world. That is legitimate, but it makes the VCs who called it saturated
the wrong leads.

**Evidence.** SYNTHESIS §8; ECONOMICS §6; GP memo §1 line 5 ("No thesis shows a believable path to $100M ARR on the
repository's own central numbers").

**What would answer it.** A buyer-backed reframe: an agent vendor (Cognition, Factory) pays for independent escape
certification as a sales asset, or T5 lands agent-spend budget. Ask agent vendors, not only VPs of Engineering.

**$0 test.** None on data. Send the one-pager to two devtools and two AI-infrastructure partners; see who calls.

### A2. The training or eval asset does not exist at useful volume, and the product design forbids it (fatal for any data story)

**Argument.** Here is what is actually randomized. Take 30 customers at 10,000 agent PRs a quarter (SYNTHESIS §3's
example): 1.2M PRs a year. The lane is 3.5% at the median and 6.35% pooled (L-E10-2), so 42,000–76,200 lane PRs.
10% are audited, giving 4,200–7,620. Lane PRs fail about 3.0% of the time (E11 table, S0). That gives **126–229
audit-caught escapes a year across all 30 customers.** Apply note 16 §8's central consent (25%) and usability (50%):
**16–29 tasks a year, about $16–29k at $1,000 each.** ECONOMICS §7's central case for the wider audit line is
$0.13M. Note 16's is $0.28M. One micro1 trajectory licence is advertised at $1–2M a year. The roughly 2,040
unaudited escapes a year (1.70 per 1,000; L-E10-2) are unlabeled until a post-merge outcome exists, and none has
been measured (ledger §4 item 1).

Ownership kills the rest:
- Mainprise "reads metadata, never code or comment text" (R7). A lab task needs repository, issue and verifier.
- A processor cannot license its customers' traces (Origin, note 16 §6).
- Auditor-style confidentiality requires specific consent, and redaction does not remove that requirement (Journal
  of Accountancy, note 16 §6).
- Business tiers default to no training (GitHub, Anthropic; note 16 §6).
- Every escape is AI-written code. Turing's screen rejects that, and Patronus refuses task sets built for sale.
- The label is a review comment that is at best about 67% genuine (ledger §4 item 2), with no failing test attached.
  Building the verifier is the $210+ deep audit (ECONOMICS §4).

**Evidence.** L-E10-2; E11 table; ECONOMICS §7; note 16 §5, §6, §8; HackerOne's and Bugcrowd's refusals to train on
customer data (note 16 summary item 6).

**What would answer it.** Note 16 §9's tests, run with the first customers: 3 of 10 sign a data-rights addendum with
no price concession, and a buyer pays at least $1,000 for each screened task. I expect both to fail. The founders
should then say plainly: "no data line; processor only."

**$0 test.** On AIDev, take E9's AI-silent failing PRs (18,371 × 6.65% ≈ 1,222). Count those followed within 30 days
by a merged commit that adds or changes a test. That is the share convertible into a verifier-backed task. If it is
under 20%, the yield above drops at least fivefold.

### A3. The parties that own the approval signal already harvest it at far higher volume (serious)

**Argument.** The non-randomized version of the asset is "AI approved, human later flagged". It is common, and it
belongs to the approvers:
- 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them (note 15 item 8).
- More than 12,000 organisations run Copilot review on every PR (ECONOMICS §1).
- Cursor trains on production responses; OpenAI evaluates on Codex production logs (note 16 §2).
- Martian's Code Review Bench tracks whether developers act on review comments across more than 200,000 public PRs
  and updates daily (Kilo, March 2026). GitHub has its own review benchmark.

What Mainprise adds is unbiasedness and a denominator. Those are estimation properties. They matter for the escape
rate an auditor relies on, and they matter little for training. SYNTHESIS §5 says that only randomized labels
compound. They compound for the buyer's measurement, not for anyone in my world.

**Evidence.** Note 15 item 8; note 16 §2, §4; Kilo on Martian (sources).

**What would answer it.** A lab or review-vendor buyer who says the denominator is what it lacks, and who pays for
per-approver escape rates. Ask the two least-conflicted approver vendors and one lab verifier team.

**$0 test.** On AIDev, rank the AI-reviewer products in E9 two ways: by how often developers act on their comments
(Martian's online proxy) and by the failure label among PRs they left silent. Spearman ρ ≥ 0.8 would mean the free
proxy already ranks reviewers, and outcome-graded rates add little for a vendor buyer.

### A4. D8, the only frontier-grade result, rests on one reviewer family and is unused by the product (serious)

**Argument.** D8 is the finding my partners would care about: a blind verifier rates a strong agent's failure 0.069
more likely to pass (p<0.001, L-D8-1). It is reward-model degradation as the policy improves, which is the problem
RL teams worry about most. But the evidence is narrow:
- The fooled gap loses significance without the reviewer's own model family (43% vs 33%, p=0.055; L-D8-2).
- The AUC gap crosses zero in that subset (L-D8-3).
- Strong-tier failures may be near misses.
- Reviewing was reading only, with one prompt. Nothing has been re-implemented independently.

Comparators exist: Martian's bench, GitHub's, CR-Bench, and Dam Secure's private CVE set (one model fell from 100% on
an older set to 61% on fresh bugs). None we found stratifies verifier error by the capability of the policy graded.

**Evidence.** Ledger L-D8-1 to L-D8-4 and §4 item 5; D5's 0.97 vs 0.71 gap between memorization-prone and fresh
tasks (L-D5-3); [IT Brief, 30 Nov 2026](https://itbrief.com.au/story/your-ai-code-reviewer-may-have-already-seen-the-answers).

**What would answer it.** Run D8 again with at least 3 reviewer families, including one verifier that can execute
tests, plus a near-miss control.

**$0 test.** If Study D's logs hold per-test results, regress the reviewer's p(pass) on a failed run against the
share of hidden tests that run passed, with task fixed effects. If the tier effect survives, the near-miss reading
weakens. A second, slower check: score the 457 cases with a small open-weights reviewer on CPU.

### A5. No cross-customer asset, so no data network effect (serious)

**Argument.** A venture case in my world needs data that gets better as customers join. The repository's own tests
say it does not:
- Network records chose no safer PRs inside an organisation (L-E8-5, L-E10-7).
- Labels travel poorly. A product's record in other repositories predicts at AUC 0.50–0.54 (E2), and product
  explains about 6% of variance (L-E4-1).
- A per-approver rating across customers would hit the same locality.

E12 is the only open test, and it has no result.

**Evidence.** L-E8-5; L-E10-7; L-E4-1; MOAT memo ("weak moat at seed").

**What would answer it.** A positive E12, then a pilot alarm that fires before a customer's own guard.

**$0 test.** Repeat L-E4-1's variance split for AI-reviewer products. Take the AI-silent failure rate on AIDev and
measure the share of variance that the reviewer product carries across repositories. If it is under 10%,
cross-customer approver ratings are not an asset.

### A6. The say-do gap across 52 systems is already priced in my world (minor)

**Argument.** Arena's Deceptive Completion index, Judgment Labs' "Fixes Without Evidence" judge, Turing's 84.3% vs
80.6% and AuraOne's "premature completion" traces already cover it (notes 06, 12, 16). L-D-1 is a good slide and a
weak company.

**What would answer it.** Keep it as evidence, not as a product.

**$0 test.** None.

### A7. Any later data line breaks the independence the thesis sells (minor now, fatal if pursued)

**Argument.** Google and Microsoft pulled back from Scale after Meta's stake (note 16 §6). An approver auditor that
sells escape sets becomes the labs' supplier. Keep the memos' scores-only rule, even if a data-lab investor pushes.

**What would answer it.** Put "processor only, no training, no resale" in the pilot contract now.

**$0 test.** None.

## 3. What the founders would have to show to change my verdict

1. **A lab or agent-vendor buyer pays.** A signed pilot of $50k or more from a post-training, verifier or oversight
   team for outcome-graded verifier scores, delivered scores only.
2. **D8 replicates.** With 3 or more reviewer families, at least one verifier that runs tests, and the near-miss
   control, H1 holds at p<0.05 on tasks from a later month than D8's.
3. **The gradient is stable.** Run on two monthly task batches, the verifier's miss-rate slope against policy
   capability keeps its sign and stays within a factor of 2.
4. **For the controller itself.** E12 shows positive lead time, and 2 of 5 approver vendors say they would pay for
   independent per-approver escape rates. Without these, Mainprise stays a devtools deal that I would refer on.

## 4. A better wedge for this fund: outcome-graded verifier stress tests

**What it is.** A sealed, refreshed evaluation of code verifiers: AI reviewers, generative reward models and LLM
judges. Each is graded against hidden maintainer tests on fresh tasks, with the headline metric being how fast its
miss rate rises with the capability of the policy it grades (D8's design).

**Who pays and for what.**
- Lab post-training teams choosing or training verifiers. Their question is whether the reward gets easier to game
  as the policy improves. That is D8's H1 measured as a curve.
- AI-review vendors who want a contamination-resistant number. D5 shows 0.97 on memorization-prone tasks against
  0.71 on fresh ones (L-D5-3).

**Price anchors.** Evaluation contracts of $251K–3.05M (2 data points; note 16 §3); private sets at Real-SWE and Scale.

**Why it is better here.**
- It sells to the budget my LPs underwrite, on the repository's one pre-registered frontier result.
- It needs no customer code, so A2's consent problem disappears; Study D's supply is public CC-BY trajectories.

**Why it may still fail.**
- Evaluation is the saturated space the VCs named. Martian, GitHub, Scale and Arena could add capability
  stratification within weeks.
- Labs build evaluations in house (note 06 §0 item 4).
- The trajectory set stops at tasks from June 2026, and fresh agent runs cost compute the founders do not have.
- D8 is one reviewer family (A4).

**My call.** It is a better wedge for my fund, not yet a better company. Run attack A4's tests first. If a lab pilot
follows, Mainprise's production holdouts become the later, harder-to-copy version: verifier escapes with a
denominator, which no benchmark can backfill.

## 5. Sources

Internal: SYNTHESIS §3, §5, §7, §8; ECONOMICS §1, §4, §6, §7; the ledger rows cited above; RESULTS D8, E9–E11;
`E10_verify.md`, `E11_verify.md`; GP and MOAT memos; landscape notes 06, 12, 15, 16.

Looked up on 2026-12-10:
- Kilo on Martian's Code Review Bench (5 Mar 2026): https://blog.kilo.ai/p/martians-independent-benchmark-tested
- The New Stack, GitHub's own review benchmark versus Martian's (headline only): https://thenewstack.io/github-reviewbench-code-review/
- IT Brief, Dam Secure's private CVE review benchmark (30 Nov 2026): https://itbrief.com.au/story/your-ai-code-reviewer-may-have-already-seen-the-answers
- Nutanix CR-Bench (arXiv 2603.11078): https://arxiv.org/abs/2603.11078
- SWE-RM, execution-free reward model for software engineering agents: https://arxiv.org/abs/2512.21919
- Themis-CodeRewardBench: https://arxiv.org/abs/2605.00754
- SWE-rebench leaderboard trajectories dataset card: https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories

Via note 16, not re-read: Epoch, aidata.broker, micro1, Origin, Journal of Accountancy, The Register.

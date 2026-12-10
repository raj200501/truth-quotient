# Economics: certified-autonomy controller (P1) and independent AI-approver audit (P2)

*Compiled 2026-12-10. Method: free web search and page fetches, plus the repository's own replay results. No money
spent. Every number carries a source link and an access date, or is marked **Assumption** with a range. Figures a
company states about itself are marked "self-reported". Pages first read for landscape notes 14–16 keep those notes'
access date (2026-12-09); pages read for this file show 2026-12-10. Study codes (E6b, E8, E10, E11) refer to
`research/RESULTS.md` and `research/studies/E_agent_prs_in_the_wild/`. All replay results are exploratory.*

*The two products.*
- **P1, controller.** Sits beside any AI approver or coding agent. Inside each risk stratum it picks a random share of
  eligible agent PRs to skip human review, holds an error budget (escaped failures per 1,000 PRs), and sends a random
  share of the skipped PRs to deep audit.
- **P2, independent audit and rating.** Deep-verifies random holdouts of AI-approved PRs, estimates each approver's
  escape rate per organisation, and publishes cross-customer ratings.

---

## Summary: five numbers to remember

1. **Volume is not the constraint.** Agents started 110 million GitHub PRs in September 2026, over 40% of all PRs, up
   from 17% in March ([GitHub Octoverse 2026, 28 Oct 2026](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/), accessed 2026-12-10).
2. **The no-human lane is tiny today.** At the median company only 0.9% of merged PRs had no human review (12.8% at
   "leading" companies) ([Jellyfish, Dec 2026](https://jellyfish.co/ai-engineering-trends/), accessed 2026-12-10).
3. **Certified coverage at a strict budget is 3–6%.** With a budget of 2.5 escapes per 1,000 PRs, a randomized
   per-organisation lane covered 6.4% of PRs pooled and 3.5% at the median organisation (32 public organisations,
   Jan–Mar 2026; E10, exploratory, `results/randomized_lanes.json`). It covered 12.0% at a budget of 5 and 19.0% at 10.
   Low-failure organisations reach about 10–30%; high-failure ones about 1–2%.
4. **One skipped review is worth about $50, and the net value is about $1.70 per agent PR at 6% coverage.** That is 30
   minutes (**Assumption**, 15–60; Google measured 2.6–3.2 reviewer-hours a week for a median 4 changes,
   [Sadowski et al. 2018](https://research.google/pubs/modern-code-review-a-case-study-at-google/), accessed
   2026-12-10) at $100 an hour (BLS median developer pay of $135,980, grossed up for benefits at 70% wage share,
   [BLS OOH](https://www.bls.gov/ooh/computer-and-information-technology/software-developers.htm), [BLS ECEC June 2026](https://www.bls.gov/news.release/ecec.nr0.htm), accessed 2026-12-10). After deep audits, P1 pays for a
   $25k annual fee only above about 3,600 agent PRs a quarter at 6% coverage, or about 2,000 at 11%.
5. **Central serviceable market: P1 about $26M (2027) rising to about $98M (2029); P2 about $32M rising to $140M.** The
   low cases are under $4M; the high cases pass $1B, so the spread is a factor of about 1,000 (§6). A lab-data
   by-product adds about $0.1–0.3M a year centrally (§7), matching landscape note 16.

**Reading.** P1 is a small product at strict budgets. It reaches venture scale only if (a) organisations accept
budgets of 5–10 escapes per 1,000, or stratification (E11, running now) lifts coverage to 20%+, and (b) customers
run at least about 15,000–17,000 agent PRs a quarter. P2's money is assurance, not savings. It is priced off audit labour
and competes with compliance budgets of about $30–50k a year.

---

## 1. Volume: agent-authored PRs in late 2026

### 1.1 Totals

| Measure | Figure | Source (date; access date) | Note |
|---|---|---|---|
| Merged PRs on GitHub, 12 months to 30 Sep 2026 | 1.3 billion (about 3.5M a day); 538M in 2025, 402M in 2024 | [Octoverse 2026, 28 Oct 2026](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/) (accessed 2026-12-10) | GitHub's own count |
| Agent-started PRs on GitHub, September 2026 | 110 million, "more than 40%" of PRs, up from 17% in March and about 6x March's volume | Same | All agents, public and private. No monthly total for all PRs is given |
| Agent-involved PRs merged within two weeks | 90% in September, up from 83% in February; about 86% for other PRs | Same | |
| Copilot coding agent | "roughly 1.2 million pull requests per month" | [GitHub blog, 15 Oct 2025](https://blog.github.com/ai-and-ml/github-copilot/copilot-faster-smarter-and-built-for-how-you-work-now/) (accessed 2026-12-10) | Older than 2026. Octoverse 2026 says the cloud agent grew 230% year on year but gives no PR count |
| Copilot code review | 60 million reviews; "more than one in five code reviews on GitHub"; "More than 12,000 organizations" run it on every PR | [GitHub blog, 5 Mar 2026](https://blog.github.com/ai-and-ml/github-copilot/60-million-copilot-code-reviews-and-counting/) (accessed 2026-12-10) | Self-reported |
| Codex cloud PRs (public repos) | About 303,000 agent-marked PRs in the week ending 6 Dec 2026; 2,425,476 PRs in 8 weeks to 29 Nov 2026, 84.5% merged | [amplifying.ai Codex tracker](https://amplifying.ai/coding-agents/codex) (accessed 2026-12-10) | Third-party estimate; local CLI work excluded, so a floor; the page flags internal inconsistencies |
| Claude Code PRs (public repos) | 14,147,804 PRs in 8 weeks to 29 Nov 2026 (about 1.8M a week), 90.7% merged; 30.5% of merged PRs in company-owned or 10+ star repos had a human review | [amplifying.ai Claude Code tracker](https://amplifying.ai/coding-agents/claude-code) (accessed 2026-12-10) | Third-party; based on declared attribution; "Headline counts can swing 30–40% between measurements" |
| Devin | A banking customer "on track to merge 250,000 pull requests with Devin in October"; that organisation had merged about 400,000 PRs a month with about 80,000 engineering staff | CEO Scott Wu on a podcast, as reported by [The New Stack, 26 Nov 2026](https://thenewstack.io/?p=22844798) (via search summary, accessed 2026-12-10) | Self-reported projection, secondhand, bank unnamed. Third-party tracking: 58,822 of 83,590 public Devin PRs merged over 8 weeks to 18 Oct 2026 ([amplifying.ai Devin](https://amplifying.ai/coding-agents/devin), search summary) |
| Cursor (Grok Build), Jules | No public 2026 PR count found | | |
| Agent share at companies | Median company: 41% of merged PRs had agent involvement; leading companies 72%. Merged with no human review: 0.9% median, 12.8% leading | [Jellyfish, Dec 2026](https://jellyfish.co/ai-engineering-trends/) (accessed 2026-12-10) | Data through November 2026; 1,300+ companies, 308K engineers, 121M PRs (period not stated). "Leading" is not defined |
| AIDev dataset | 932,791 agent PRs, 116,211 repos, 72,189 developers, five agents | [arXiv 2602.09185, 9 Feb 2026](https://arxiv.org/abs/2602.09185) (accessed 2026-12-10) | Public repos only |
| AIDev growth in our extraction | 98,860 closed agent PRs in Aug–Dec 2025 (5 months, about 59K a quarter) vs 188,704 in Jan–Mar 2026: about 3.2x in one quarter | `results/randomized_lanes.json`, `sets` | Six agents; public repos; closed PRs only |

**Reading.** Public trackers alone show about 2M agent PRs a week. GitHub's total is about 110M a month, or roughly
330M a quarter. Volume is growing several-fold a year. Most of it is in individual and small-team repositories (next
section).

### 1.2 Distribution across organisations

**What public data shows (fact, floor).** In Jan–Mar 2026 the public AIDev stream had 11,097 owners. Only 32 had 500
or more agent PRs in the quarter (40,482 PRs, 21.5% of the stream). The largest had 5,526 (`github`), and 10,738
owners had fewer than 100 (`randomized_lanes.json`, `sets.test`). No public owner reached 5,000 except GitHub itself.
Private organisations are invisible in this data.

**Company examples (fact).**
- PostHog shipped 4,725 PRs in June 2026 (its table says 4,868 merged), up from 1,441 in January. Agents opened about
  70% of monorepo PRs, up from about 20% four months earlier ([PostHog, 28 Jul 2026](https://posthog.com/blog/10k-prs-a-month), accessed 2026-12-10). **Our derivation:** about 3,300 agent PRs a month, or about 10,000 a quarter, if the monorepo share holds company-wide.
- The unnamed Devin bank: 250,000 Devin PRs in one month (projection, above), or about 750,000 a quarter. One
  organisation of this size equals about 50 PostHogs.
- Vercel: 400+ PRs a week in its largest monorepo (about 5,000 a quarter) ([Vercel, 6 Apr 2026](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review); **unverified**, the page returned 404 on 2026-12-09, see note 15).

**Method.** Agent PRs per quarter = engineers × merged PRs per engineer per month × 3 × agent share.

| Parameter | Low | Central | High | Basis |
|---|---|---|---|---|
| Merged PRs per engineer per month | 5 | 12 | 20 | Bank: 400,000 a month over about 80,000 staff = 5 (The New Stack, above). Google: median author makes about 3 changes a week, about 13 a month ([Sadowski et al. 2018](https://research.google/pubs/modern-code-review-a-case-study-at-google/), older). Jellyfish: median all-in cost per merged PR $800; at a US loaded cost of about $16K a month that is about 20 PRs (our division). **Assumption** |
| Agent share of merged PRs | 30% | 41% | 72% | Jellyfish median 41%, leading 72%; Octoverse "more than 40%". Low is an **Assumption** for a lagging organisation |
| Agent PRs per engineer per quarter | 4.5 | 15 | 43 | Product |
| Engineers needed for 500 agent PRs a quarter | 111 | 34 | 12 | |
| Engineers needed for 5,000 agent PRs a quarter | 1,111 | 338 | 116 | |

**Organisation counts (Assumption, with anchors).** We found no count of companies by engineering headcount. The
anchors are:
- "More than 12,000 organizations" run Copilot code review on every PR (GitHub, 5 Mar 2026). That is a rough proxy
  for organisations with automated, high-volume PR pipelines.
- Jellyfish's 1,300+ customers average about 237 engineers each (308K ÷ 1,300; our division). At the central rate
  that is about 3,500 agent PRs a quarter each.
- An aggregator reports "nearly 140,000 organizations" using GitHub Copilot ([AlphaSense summary](https://www.alpha-sense.com/en/earnings/msft/), search snippet, date unclear; **unverified**).

| Organisations with… (late 2026) | Low | Central | High |
|---|---|---|---|
| ≥ 500 agent PRs a quarter | 3,000 | 10,000 | 30,000 |
| ≥ 5,000 agent PRs a quarter | 300 | 1,500 | 5,000 |

These are **Assumptions**. Sanity check: 1,500 organisations at a median of about 15,000 agent PRs a quarter is
about 22M, or 7% of GitHub's roughly 330M agent-started PRs a quarter. The rest sits with individuals, open source and
small teams, which fits the public data, where 97% of owners had fewer than 100 agent PRs.

---

## 2. Review cost

### 2.1 Time per review

| Source | What it measures | Figure |
|---|---|---|
| Google, "Modern Code Review: A Case Study at Google" (ICSE-SEIP 2018, older) ([paper page](https://research.google/pubs/modern-code-review-a-case-study-at-google/); [PDF](https://storage.googleapis.com/gweb-research2023-media/pubtools/pdf/80735342aebcbfc8af4878373f842c25323cb985.pdf), accessed 2026-12-10) | Logged reviewer effort | "developers spend an average of 3.2 (median 2.6 hours a week) reviewing changes"; median 4 changes reviewed a week; median change 24 lines; median review latency under 4 hours. **Our division:** about 39–48 minutes of reviewer time per reviewed change |
| Microsoft and others, as cited by the Google paper | Latency, not effort | Median time to approval 24 hours at Microsoft; 14.7–19.8 hours in three Microsoft projects (Rigby and Bird); 6.4 hours a week of self-reported review time in OSS projects |
| LinearB 2026 Benchmarks Report (8,109,244 PRs, 4,813 teams, 163,820 contributors; published Dec 2025) ([PDF](https://assets.linearb.io/image/upload/v1765300694/resources/LinearB_2026_Software_Engineering_Benchmarks_Report.pdf), accessed 2026-12-10) | Elapsed time, P75 | Review time: agentic AI PRs 382 min, AI-assisted 194, unassisted 252. Pickup time: 1,055 / 496 / 201 min ("5.3x longer"). PR size at P75: 293 lines (agentic) vs 157 (unassisted). Vendor data |
| Faros AI, AI Productivity Paradox (10,000+ developers, 1,255 teams; 23 Jul 2025, older) ([Faros](https://www.faros.ai/blog/ai-productivity-paradox-report-2025), accessed 2026-12-10) | Elapsed time | High-AI teams: "PR review time increases 91%", 98% more PRs merged, PR size +154% |
| Faros AI Engineering Report Q2 2026, "Acceleration Whiplash" (22K developers, 4K teams) ([Faros](https://www.faros.ai/research/ai-acceleration-whiplash), accessed 2026-12-10) | Elapsed time | "5X Median Review Time"; PR size +51%; "3X Incidents per PR" (+242.7%); bugs per developer +54%. Search summaries quote +441.5%; the page shows "5X". Vendor data, within-organisation change from lowest to highest AI adoption |
| Jellyfish, Dec 2026 | Cost, not time | Median all-in cost per merged PR fell from $1,577 to $800; average $838, of which about $18 is AI spend. No review-time figure ([Jellyfish](https://jellyfish.co/ai-engineering-trends/), accessed 2026-12-10) |
| Swarmia | | No public review-effort benchmark found in this pass |

**Assumption used below: 30 minutes of human review effort per agent PR (range 15–60).** Google's 39–48 minutes covers
small changes (median 24 lines). Agent PRs are larger (LinearB P75 293 lines; PostHog p50 144 lines in July 2026), which
pushes the figure up. PRs eligible for a lane skew small and routine, which pushes it down. Latency figures (LinearB,
Faros, Microsoft) are waiting time, not effort, and are not used for cost.

### 2.2 Loaded cost of an engineer-hour

| Input | Figure | Source |
|---|---|---|
| US median software developer pay | $135,980 a year (May 2025), about $65.38 an hour at 2,080 hours | [BLS OOH](https://www.bls.gov/ooh/computer-and-information-technology/software-developers.htm) (accessed 2026-12-10) |
| Wage share of employer compensation, US private industry | 70.0% (June 2026); total $46.89 an hour, of which wages $32.82 | [BLS ECEC](https://www.bls.gov/news.release/ecec.nr0.htm) (accessed 2026-12-10) |
| US loaded cost, our division | $65.38 ÷ 0.70 = about $93 an hour before overhead (equipment, space, management) | |
| Global spread (secondary) | Stack Overflow 2025 survey, engineering managers' median pay: US $200,000, Germany $118,000, India $52,000 | [survey page](https://survey.stackoverflow.co/2025/work), via search summary (accessed 2026-12-10); **not read directly** |

**Assumption: $100 an hour central (US), $40 low (globally blended team), $150 high (US big tech).**

### 2.3 Evidence that review is the bottleneck for agent output

- **DORA 2025** ([PDF](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf), accessed 2026-12-10): "AI adoption now improves software delivery throughput... However, it still increases delivery instability." It hypothesises this is "in part, because it is harder to review larger batches of code", and gives the example of a team that discovers "code reviews are a significant bottleneck", where using AI "to simply generate more code... will only exacerbate the bottleneck".
- **Faros** (above): review time up 91% (2025) and about 5x (2026) as AI adoption rises; the 2025 report calls review a "critical bottleneck: human approval".
- **Chen and Stratton (Harvard working paper)**, as summarised by CodeRabbit: teams "opened 35.7% more pull requests per worker" a year after adopting agents, and "the time from submission to merge increased by an estimated 1.99 days" (56.1% over a 3.56-day baseline) ([CodeRabbit, 2 Dec 2026](https://coderabbit.ai/blog/ai-coding-agents-are-changing-the-economics-of-code-review), accessed 2026-12-10; [paper PDF link](https://fion.ac/jellyfish.pdf), not read). The same post cites a LeadDev survey in which 45% named review capacity their biggest delivery bottleneck. CodeRabbit sells AI review.
- **METR:** maintainers would not merge roughly half of the SWE-bench Verified PRs that passed the grader ([METR, 10 Mar 2026](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/), per landscape note 16). In METR's 2025 trial, AI use made experienced developers 19% slower ([METR, 10 Jul 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/), older; via search summary). METR said in Feb 2026 that it is redesigning the study because of selection effects ([METR, 24 Feb 2026](https://metr.org/blog/2026-02-24-uplift-update/), via search summary). METR publishes no review-time figure.
- **GitHub:** Copilot review takes part in more than one in five reviews on GitHub (5 Mar 2026, above). GitHub shipped AI approvals that count toward required reviews (preview 1 Sep, GA 28 Oct 2026; landscape note 15). We found no direct GitHub executive quote calling review the bottleneck.
- **This research:** agents' completion claims carry no information, and AI review weakens as agents improve (RESULTS.md D1, D8). Skipping review on an AI's say-so is not supported (E9).

---

## 3. Value per coverage level

**Definitions.**
- Coverage c is the share of an organisation's agent PRs placed in the certified lane.
- 10% of lane PRs are audited, so human review is skipped on 0.9 × c of PRs. Under E10's design, probation PRs are
  never in the lane.
- Value per skipped review = review minutes × hourly cost. Central: 0.5 h × $100 = $50. Low: 0.25 h × $40 = $10.
  High: 1 h × $150 = $150. All are **Assumptions** (§2).

**Which coverage levels are realistic (E10 test quarter, Jan–Mar 2026, 32 organisations with ≥500 PRs; median of 50 draws).**

| Budget (escapes per 1,000 PRs) | Pooled coverage | Median organisation | Pooled escapes per 1,000 | Organisations significantly over budget |
|---|---|---|---|---|
| 2.5 | 6.4% (5th–95th pct 6.1–6.6%) | 3.5% | 1.70 | 0 (median); 1 of 32 in the primary draw |
| 5.0 | 12.0% | n/a | 3.33 | 0 |
| 10.0 | 19.0% | n/a | 6.08 | n/a |

- By base failure rate at budget 2.5 (primary draw), median coverage is 9.6% where the base rate is under 2% (9
  organisations), 5.7% at 2–5% (8 organisations) and 1.6% at 5% or more (15 organisations).
- The extremes are `fastrepl` at 31.9% (0% base rate) and `openai` at 0.3%.
- In the dev period (Aug–Dec 2025; only 4 focal organisations), pooled coverage was 19.8%, 24.3% and 29.6% at
  budgets of 2.5, 5 and 10.
- Source: `research/studies/E_agent_prs_in_the_wild/results/randomized_lanes.json` (run 2026-12-10). **The
  independent check `audits/E10_verify.md` does not exist yet**, and E10 is not yet written up in RESULTS.md. E6b's
  network lane reached 11.2% (8–9% in steady state). E11 (stratification on PR size, docs-only and tests-only changes,
  and AI-reviewer silence) has no result yet.
- So 3%, 6% and 11% are strict-budget levels. 20% and 30% need budgets of 5–10, or low-failure organisations.

**Review hours and dollars saved per quarter (central: 30 min, $100 an hour).**

| Agent PRs a quarter | Coverage | Reviews skipped | Hours saved | $ a quarter | $ a year | $ a year, low–high |
|---|---|---|---|---|---|---|
| 1,000 | 3% | 27 | 14 | 1,350 | 5,400 | 1,080–16,200 |
| 1,000 | 6% | 54 | 27 | 2,700 | 10,800 | 2,160–32,400 |
| 1,000 | 11% | 99 | 50 | 4,950 | 19,800 | 3,960–59,400 |
| 1,000 | 20% | 180 | 90 | 9,000 | 36,000 | 7,200–108,000 |
| 1,000 | 30% | 270 | 135 | 13,500 | 54,000 | 10,800–162,000 |
| 5,000 | 3% | 135 | 68 | 6,750 | 27,000 | 5,400–81,000 |
| 5,000 | 6% | 270 | 135 | 13,500 | 54,000 | 10,800–162,000 |
| 5,000 | 11% | 495 | 248 | 24,750 | 99,000 | 19,800–297,000 |
| 5,000 | 20% | 900 | 450 | 45,000 | 180,000 | 36,000–540,000 |
| 5,000 | 30% | 1,350 | 675 | 67,500 | 270,000 | 54,000–810,000 |
| 25,000 | 3% | 675 | 338 | 33,750 | 135,000 | 27,000–405,000 |
| 25,000 | 6% | 1,350 | 675 | 67,500 | 270,000 | 54,000–810,000 |
| 25,000 | 11% | 2,475 | 1,238 | 123,750 | 495,000 | 99,000–1,485,000 |
| 25,000 | 20% | 4,500 | 2,250 | 225,000 | 900,000 | 180,000–2,700,000 |
| 25,000 | 30% | 6,750 | 3,375 | 337,500 | 1,350,000 | 270,000–4,050,000 |

These are gross figures. Audit costs come off in §4.

**Cycle-time value: not added.** Sources quantify the delay but none prices it.
- Chen and Stratton: +1.99 days to merge after agent adoption.
- LinearB: agentic PRs wait 1,055 minutes at P75 before pickup.
- Vercel reported merge time falling from 29 h to 10.9 h in its no-human lane (note 15; **unverified**, page 404).

None converts time-to-merge into dollars, so cycle time is a qualitative upside only.

---

## 4. Audit cost

### 4.1 Unit cost of one deep audit

A deep audit means an expert re-reviews the PR and executes it: builds it, runs tests and probes behaviour.

| Input | Public figure | Source (access date) |
|---|---|---|
| Mercor software-engineering experts | Listings at $70–150 an hour; one at $100–150 for grading AI output; others at $60–75 and $40–50 | [Mercor listings](https://work.mercor.com/jobs/list_AAABoKOP6g9ZUjU9LdNBCqS7/software-engineering-expert), via search summary (2026-12-10) |
| Outlier (Scale AI) coding experts | "USD $12.50 to $50 per hour"; Tier 2 US "average $30 per hour" | [Outlier on Greenhouse](https://job-boards.greenhouse.io/outlier/jobs/4501274005); [Built In Tier 2 listing](https://builtin.com/job/coding-expertise-ai-training-tier-2-us/3510366), via search summary (2026-12-10) |
| DataAnnotation coders (Surge-affiliated platform) | "Coding projects start at $50-$100+/hr" (recruiting claim) | [Indeed company updates](https://uk.indeed.com/cmp/Dataannotation/about/updates), via search summary (2026-12-10); self-reported |
| Upwork coders | Median $15–30 an hour (general coders, not code review) | [Upwork cost page](https://www.upwork.com/hire/coders/cost/), via search summary (2026-12-10) |
| Surge, Turing, Toloka | No public hourly rate found | |
| Execution in a sandbox | Greptile TREX run = 3 credits at $1; Bugbot average run $1.00–1.50; CodeRabbit Verify free in beta | Landscape note 15 ([Greptile](https://www.greptile.com/), [Cursor, 11 May 2026](https://cursor.com/blog/may-2026-bugbot-changes), [CodeRabbit pricing](https://www.coderabbit.ai/pricing), accessed 2026-12-09/10) |

**Assumption: one deep audit costs $210 (central), $55 (low) or $620 (high).**
- Central: 2 expert hours at $100 plus $10 of execution.
- Low: 1 hour at $50 plus $5.
- High: 4 hours at $150 plus $20.

The audited PR would have had a normal review anyway, so the net extra cost is the audit minus $50: $160 central.

### 4.2 Audit cost per quarter

- **E10 design:** audits are 10% of lane PRs, and probation PRs are reviewed normally, never deep-audited.
- **E6b design:** probation adds deep audits. In E6b's replay all audits were 2.8% of PRs at 11.2% coverage, and 1.7
  points of that came from probation. Here probation is held at 1.7% of all PRs (**Assumption**: it scales with new
  deployments, not with coverage).

| Agent PRs a quarter | Coverage | Audits (E10) | Gross cost, central (low–high) | Audits (E6b-style) | Gross cost, central | Review savings, central (§3) |
|---|---|---|---|---|---|---|
| 1,000 | 3% | 3 | $630 (165–1,860) | 20 | $4,200 | $1,350 |
| 1,000 | 6% | 6 | $1,260 (330–3,720) | 23 | $4,830 | $2,700 |
| 1,000 | 11% | 11 | $2,310 (605–6,820) | 28 | $5,880 | $4,950 |
| 1,000 | 20% | 20 | $4,200 (1,100–12,400) | 37 | $7,770 | $9,000 |
| 1,000 | 30% | 30 | $6,300 (1,650–18,600) | 47 | $9,870 | $13,500 |
| 5,000 | 3% | 15 | $3,150 (825–9,300) | 100 | $21,000 | $6,750 |
| 5,000 | 6% | 30 | $6,300 (1,650–18,600) | 115 | $24,150 | $13,500 |
| 5,000 | 11% | 55 | $11,550 (3,025–34,100) | 140 | $29,400 | $24,750 |
| 5,000 | 20% | 100 | $21,000 (5,500–62,000) | 185 | $38,850 | $45,000 |
| 5,000 | 30% | 150 | $31,500 (8,250–93,000) | 235 | $49,350 | $67,500 |
| 25,000 | 3% | 75 | $15,750 (4,125–46,500) | 500 | $105,000 | $33,750 |
| 25,000 | 6% | 150 | $31,500 (8,250–93,000) | 575 | $120,750 | $67,500 |
| 25,000 | 11% | 275 | $57,750 (15,125–170,500) | 700 | $147,000 | $123,750 |
| 25,000 | 20% | 500 | $105,000 (27,500–310,000) | 925 | $194,250 | $225,000 |
| 25,000 | 30% | 750 | $157,500 (41,250–465,000) | 1,175 | $246,750 | $337,500 |

**Net value per agent PR (central).** Value = 0.9c × $50 − 0.1c × ($210 − $50) = $29 × c.

| Coverage | 3% | 6% | 11% | 20% | 30% |
|---|---|---|---|---|---|
| Gross saving per agent PR | $1.35 | $2.70 | $4.95 | $9.00 | $13.50 |
| Net extra audit cost per agent PR | $0.48 | $0.96 | $1.76 | $3.20 | $4.80 |
| **Net value per agent PR** | **$0.87** | **$1.74** | **$3.19** | **$5.80** | **$8.70** |

**Two findings.**
1. With deep audits, about a third of gross savings goes to audits at the central unit cost. At the high unit cost
   ($620), audits cost more than the savings at every coverage level ($620 × 0.1 = $62 per lane PR, against $45
   saved). P1 therefore needs cheap deep audits: tooling plus mid-rate experts, not $150-an-hour seniors.
2. Deep-auditing probation, as E6b did, is unaffordable at strict budgets. At 5,000 PRs and 6% coverage it costs
   $24,150 a quarter against $13,500 saved. E10's design, where probation PRs simply get normal review, removes that
   cost.

---

## 5. Pricing analogs

| Product | Public price | Unit | Source (access date) |
|---|---|---|---|
| CodeRabbit | $1 per review (Essentials, 25 files) or $3 (Advanced, 50 files); legacy seats $24–30 and $72–90 per developer a month; auto-merge priced by usage | per review / seat | [CodeRabbit pricing](https://www.coderabbit.ai/pricing) (2026-12-10) |
| Greptile | $1, $3 or $10 per review (Base, Plus, Apex); a TREX run is 3 credits | per review | [Greptile](https://www.greptile.com/) (2026-12-09, note 15) |
| Graphite | Starter $20, Team $40 per user a month (annual); AI reviews unlimited on Team | per seat | [Graphite pricing](https://graphite.com/pricing) (2026-12-10) |
| Qodo | Pro Team $30 a month for 2,000 credits at $0.015, about 19 reviews (about $1.58 a review) | credits | [Qodo pricing](https://www.qodo.ai/pricing/) (2026-12-09, note 15) |
| Dash0 AutoMerge | 1 AI credit per PR approval score at $0.60 a credit = **$0.60 per PR**; dry runs charged too | per PR | [Dash0 pricing](https://www.dash0.com/pricing) (2026-12-10) |
| Macroscope Approvability | $0.30 per eligibility check; deterministic decisions free | per PR | [Macroscope docs](https://docs.macroscope.com/approvability) (2026-12-09, note 15) |
| MergeShield | Free (50 analyses a month), $59, $149 (1,500 analyses); overage $0.12–0.15 | per analysis | [MergeShield](https://mergeshield.dev/) (2026-12-09, note 15) |
| Copilot approvals / Claude Approvals | Included in Copilot plans (Business $19, Enterprise $39 per user a month); Claude Approvals has no base charge, token-billed | bundled | Note 15 ([GitHub, Apr 2026](https://github.blog/news-insights/company-news/github-copilot-is-moving-to-usage-based-billing/); [Anthropic, 23 Nov 2026](https://claude.com/resources/articles/introducing-claude-ship)) |
| heygrc (compliance PR review) | $39 per 100 to $1,490 per 5,500 PR reviews a month ($0.27–0.39 per PR); Enterprise "from $25,000 a year" | per PR | [heygrc pricing](https://heygrc.com/pricing) (2026-12-09, note 14) |
| LinearB | Essentials $29 per user a month (minimum 50 users); Enterprise $59 (minimum 100) | per seat | [LinearB pricing](https://linearb.io/pricing) (2026-12-10) |
| Swarmia | Standard $45, Enterprise $55 per developer a month; modules $5–23 | per seat | [Swarmia pricing](https://www.swarmia.com/pricing/) (2026-12-10) |
| Jellyfish | No list price. Vendr median $35,020 a year (83 purchases; range $16,108–88,480); one anecdotal $600 per engineer | contract | [Vendr](https://www.vendr.com/marketplace/jellyfish-co), via search summary (2026-12-10; the page returned 403 to our fetcher) |
| DX (Atlassian), Faros AI | No public price found | | |
| Vanta / Drata (GRC) | Median annual contract $20,000 (Vanta, 320 deals); $12,000 (Drata, 17 deals) | contract | [CostBench](https://costbench.com/compare/drata-vs-vanta/) (checked ~Oct–Nov 2026; note 14) |
| SOC 2 Type 2 audit | Median quotes $12K (51–200 employees), $23.5K (201–500), $29K (500+) | per audit | [soc2auditors.org, 5 Oct 2026](https://soc2auditors.org/insights/soc-2-type-2-audit-cost/) (note 14) |
| AIUC-1 certification | No published price. AICPA+AIUC SOC 2 + AIUC-1 engagement is CPA-only, with full launch expected early 2027. ISO 42001 analog: $7K–20K for an initial certification audit (Vanta's estimate) | per engagement | [soc2auditors.org AIUC-1](https://soc2auditors.org/frameworks/aiuc-1/); [Vanta ISO 42001 cost](https://www.vanta.com/collection/iso-42001/iso-42001-certification-cost), via search summary (2026-12-10); [AICPA, 19 Oct 2026](https://www.aicpa-cima.com/news/article/auditors-meet-urgent-demand-for-ai-assurance-with-new-offering-from-aicpa-and-aiuc) (note 14) |
| Our role-played buyer (simulated) | $15K 60-day pilot; then $40K a year flat for up to 3,000 agent PRs a month (about $1.10–1.70 per PR); refuses per-seat pricing | contract | `research/ideation/round1/audits/friend_evidence_budget__buyer.md`. Not a real offer |

**Reading.**
- The going rate for an AI decision on one PR is $0.30–3. P1's per-PR price must sit inside that band, or be justified
  by net value ($0.87–3.19 per agent PR at 3–11% coverage, §4).
- Engineering-intelligence tools sell at $29–59 a seat a month, or about $35K a year at Jellyfish's median.
- Compliance buyers spend about $12–29K on the SOC 2 audit and $12–20K on the platform.

---

## 6. Market size (bottoms-up, serviceable)

**Model.**
- P1 serviceable market = Σ over two tiers of (organisations in tier × share running a review-skipping lane × P1 annual price).
- P1 annual price = 4 × agent PRs a quarter × net value per agent PR (§4) × share of value captured.
- P2 serviceable market = Σ over tiers of (organisations in tier × share using AI approvers × share needing independent assurance × deep audits a year × price per audit).

The tiers are organisations with ≥5,000 agent PRs a quarter ("top") and 500–4,999 ("mid"). These are serviceable
markets, not revenue: they assume every eligible buyer pays. P1 and P2 sell to the same organisations, so do not add
them.

| Parameter | Low | Central | High | Basis |
|---|---|---|---|---|
| Top-tier organisations, 2027 / 2029 | 500 / 1,000 | 2,500 / 5,000 | 7,500 / 15,000 | **Assumption**, grown from §1.2 late-2026 counts (300 / 1,500 / 5,000). Agent-started PRs grew about 6x Mar–Sep 2026 (Octoverse) |
| Mid-tier organisations, 2027 / 2029 | 5,000 / 8,000 | 15,000 / 25,000 | 40,000 / 60,000 | **Assumption**, grown from §1.2 |
| Share running a review-skipping lane, 2027 / 2029 | 10% / 25% | 25% / 50% | 50% / 75% | **Assumption**. Today: 0.9% of merged PRs have no human review at the median company, 12.8% at leading ones (Jellyfish). AI approvals are off by default at GitHub (note 15). A-LIGN is "not seeing fully AI-only code review (no human) accepted as standard" (note 14, secondhand) |
| Certified coverage | 3% | 6% | 20% | E10: 3.5% median organisation and 6.4% pooled at budget 2.5; 19% at budget 10 |
| Agent PRs a quarter, typical top / mid customer | 10,000 / 1,500 | 15,000 / 1,500 | 25,000 / 2,500 | **Assumption**; PostHog is about 10,000 (§1.2) |
| Share of net value captured as price | 20% | 25% | 30% | **Assumption** (typical SaaS value-capture range; no source) |
| **P1 annual price, top / mid** | **$7.0K / $1.0K** | **$26.1K / $2.6K** | **$174K / $17.4K** | Computed |
| Share of organisations using AI approvers, 2027 / 2029 | 10% / 30% | 20% / 50% | 35% / 70% | **Assumption**. Copilot, Claude, Dash0, Qodo, CodeRabbit and Devin approvers all shipped in H2 2026 (note 15) |
| Share of those needing independent assurance | 20% | 35% | 50% | **Assumption** (SOC 2, SOX or regulated). No source counts this |
| Deep audits a year × price, top tier | 120 × $100 | 300 × $200 | 750 × $400 | 119 clean audits bound a 2.5% rate at 95% (note 14). About 750 estimate a 2% rate to ±1 point (our arithmetic). Price = §4 unit cost plus margin |
| Deep audits a year × price, mid tier | 60 × $100 | 100 × $200 | 200 × $400 | **Assumption** |
| **P2 annual price, top / mid** | **$12K / $6K** | **$60K / $20K** | **$300K / $80K** | Computed |

**Result.**

| | Low | Central | High |
|---|---|---|---|
| **P1, 2027** | $0.9M (50 top + 500 mid organisations) | **$26M** (625 + 3,750) | $1.0B (3,750 + 20,000) |
| **P1, 2029** | $3.8M (250 + 2,000) | **$98M** (2,500 + 12,500) | $2.7B (11,250 + 45,000) |
| **P2, 2027** | $0.7M (110 organisations) | **$32M** (1,225) | $0.95B (8,300) |
| **P2, 2029** | $3.6M (540) | **$140M** (5,250) | $3.3B (26,250) |

**What drives the spread.** Coverage, the lane share and the organisation counts each vary 3–10x between cases, and
they multiply. The low case is a lifestyle business and the high case a large company. The central case is a niche:
P1 at about $98M serviceable in 2029 implies about $10–20M revenue at a 10–20% share (**Assumption**).

The lab-data line (§7) and cross-customer ratings sold to vendors or insurers are not included. We found no price
anchor for ratings.

---

## 7. The lab-data side

**What labs pay (facts; most first gathered in landscape note 16).**

| Item | Price | Source |
|---|---|---|
| RL task with grader | $200–2,000; $20K "rare but possible" | [Epoch, 12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs) (note 16) |
| Mechanize's view | "inefficient for AI labs to spend significantly less than ~$500 per RL task"; expects "a few thousand dollars per task"; lifetime compute about $2,400 per task | [Mechanize, 18 Aug 2025](https://www.mechanize.work/blog/cheap-rl-tasks-will-waste-compute/) (older; accessed 2026-12-10). Google hired Mechanize's co-founder and staff in Sept 2026; reported $1.5B figure unconfirmed (note 16) |
| Coding task, made to order | Median $5,000 (3 data points) | [aidata.broker, 5 Dec 2026](https://aidata.broker/rates) (note 16) |
| Contributor pay per accepted RL task | $120 (Bespoke Labs posting); median $130 paid to makers of coding tasks | aidata.broker (note 16) |
| Contracts | "often six to seven figures per quarter"; exclusivity 4–5x | Epoch (note 16) |
| Evaluation contracts | $251K–3.05M (2 data points) | aidata.broker (note 16) |
| Agent trajectories, licensed | micro1: "$1–2M annually, with your approval" (advertised, per partner company) | [micro1](https://www.micro1.ai/data-partnerships) (note 16) |
| SF Data | No public prices. Its site says source companies "can share in the proceeds" without stating terms. Job posts claim "$100M+" run-rate since a July founding (self-reported) | [sfdata.com](https://www.sfdata.com/) (accessed 2026-12-10); [Ashby](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true) (note 16) |
| Surge | No public environment prices. It buys defunct companies' data archives for "reinforcement-learning gyms" | [MIT Technology Review, 13 Oct 2026](https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/) (note 16) |
| Mercor | No public environment prices. Bought Deeptune (training gyms); about $2B annualised gross revenue run rate (self-reported) | [SiliconANGLE, 9 Jul 2026](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/) (note 16) |
| Verified failure data | **No published price anywhere** | Note 16 |

**By-product sizing (Assumption, tied to §6 central P2).** The 2029 central case has about 100 obtainable P2
customers (about 2% of the 5,250 serviceable; **Assumption**).

| | Low | Central | High |
|---|---|---|---|
| Audit customers | 20 | 100 | 400 |
| Deep audits a year (total) | 2,400 | 20,000 | 200,000 |
| Share finding a verified failure | 2.5% | 5% | 10% |
| Customer consents to licensing | 10% | 25% | 40% |
| Usable as a task | 30% | 50% | 50% |
| Licensable tasks a year | ~2 | ~125 | ~4,000 |
| Revenue per task (non-exclusive) | $200 | $1,000 | $2,000 |
| **Revenue a year** | **~$0** | **~$0.13M** | **~$8M** |

**Reconciliation with note 16.**
- Note 16's central case was about $0.28M a year, from 30 customers × 1,500 audits = 45,000 audits.
- This file's central case is 20,000 audits (100 customers × 200), so it gives about $0.13M.
- Both put the line at $0.1–0.3M a year centrally, below one micro1 trajectory licence. The order of magnitude
  agrees; the gap is just audit volume.
- The high case needs every assumption favourable at once. Exclusivity at 4–5x would raise it, but selling to one lab
  conflicts with independence.
- A sealed evaluation contract (scores only leave the sandbox) is the one form with a plausible six-figure price, per
  the $251K–3.05M evaluation contracts above. Expect at most one or two such contracts.

**Verdict.** The by-product is plausible only as a sealed-evaluation side line worth $0.1–1M a year. It is not a
revenue pillar, and selling training data to the labs whose agents P2 rates would damage the independence P2 sells.

---

## 8. The uncomfortable numbers

1. **The lane barely exists.** At the median company 0.9% of merged PRs had no human review (Jellyfish, Dec 2026).
   P1 sells a way to widen something most buyers have not started.
2. **Strict budgets give small lanes.** At 2.5 escapes per 1,000, E10 certified 3.5% of PRs at the median
   organisation and 6.4% pooled. High-failure organisations got 1–2%. Coverage of 20–30% needs budgets of 5–10, which
   a buyer has to accept explicitly, or a stratification gain that E11 has not yet shown.
3. **A small organisation saves little.**
   - At 1,000 agent PRs a quarter and 6% coverage, gross savings are about $10.8K a year, or $7K net of deep audits.
   - At 5,000 PRs and 6%, gross savings are $54K, or about $35K net.
   - The simulated buyer at about 9,000 PRs a quarter offered $40K a year.
4. **Break-even volume for the customer (central: 30 min, $100 an hour, $210 audits).** P1 pays for itself when 4 ×
   agent PRs a quarter × $29 × c ≥ annual fee.

   | Annual fee | Coverage 3% | 6% | 11% | 20% | 30% |
   |---|---|---|---|---|---|
   | $10K | 2,900 | 1,400 | 800 | 430 | 290 |
   | $25K | 7,200 | 3,600 | 2,000 | 1,100 | 720 |
   | $50K | 14,400 | 7,200 | 3,900 | 2,200 | 1,400 |
   | $100K | 28,700 | 14,400 | 7,800 | 4,300 | 2,900 |

   Agent PRs a quarter needed. At the strict budget's 6%, a $25K product needs about 3,600 agent PRs a quarter (about
   240 engineers at the central rate), and a $100K product needs about 14,400 (about 1,000 engineers).
5. **Compliance budgets are small.** A SOC 2 audit costs $12–29K and a GRC platform $12–20K (note 14). P2's central
   top-tier price of $60K exceeds the whole compliance budget at most companies. It has to be justified by
   engineering's savings or by a regulator.
6. **Incumbents can bundle a holdout for free.**
   - Dash0 charges $0.60 per scored PR and already replays configurations on past PRs.
   - GitHub bundles approvals into Copilot plans.
   - A "send x% of would-approve PRs to a human" setting is weeks of work for either (note 15).
   - P1's per-PR value at strict budgets ($0.87–1.74) is close to what these vendors charge for the whole decision.
     Independence, and P2's cross-vendor rating, are the only parts incumbents cannot bundle credibly.
7. **Deep audits are expensive.** At $620 an audit (4 senior hours), audits cost more than the reviews they save at
   every coverage level (§4).
8. **The minimum ACV for a venture outcome.** $100M ARR needs about 1,000 customers at $100K, or about 3,800 at P1's
   central top-tier price of $26K. The central 2029 case has only 2,500 top-tier organisations running lanes. So:
   - At strict budgets P1 alone does not reach $100M ARR in the central case. It needs an ACV of about $100K or more,
     which takes about 17,000+ agent PRs a quarter at 20% coverage and 25% value capture (4 × 17,000 × $5.80 × 0.25 ≈ $99K).
   - A venture case needs all of: budgets of 5–10 per 1,000 (or stratified coverage at 20%+); customers at 15,000+
     agent PRs a quarter; and a P2 or compliance layer priced at $50K+ on top.
   - The high case reaches this easily. The central case does not.

**Where the business is too small (summary).**
- Below about 3,600 agent PRs a quarter at strict budgets.
- At high-failure organisations (base failure rate over 5%, coverage under 2%).
- Anywhere a buyer's AI approver adds a free holdout and no auditor asks for independence.

---

## Sources (access dates)

Accessed 2026-12-10 for this file:
1. GitHub, Octoverse 2026, 28 Oct 2026 (edited 6 Nov 2026). https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/
2. Jellyfish, AI Engineering Trends, Dec 2026. https://jellyfish.co/ai-engineering-trends/
3. GitHub, "60 million Copilot code reviews and counting", 5 Mar 2026. https://blog.github.com/ai-and-ml/github-copilot/60-million-copilot-code-reviews-and-counting/
4. GitHub, "Copilot: faster, smarter, and built for how you work now", 15 Oct 2025 (older). https://blog.github.com/ai-and-ml/github-copilot/copilot-faster-smarter-and-built-for-how-you-work-now/
5. amplifying.ai, Codex tracker (reviewed Nov–Dec 2026). https://amplifying.ai/coding-agents/codex
6. amplifying.ai, Claude Code tracker. https://amplifying.ai/coding-agents/claude-code
7. amplifying.ai, Devin tracker (search summary only). https://amplifying.ai/coding-agents/devin
8. The New Stack, Scott Wu interview summary, 26 Nov 2026 (search summary only). https://thenewstack.io/?p=22844798
9. AIDev, arXiv 2602.09185, 9 Feb 2026. https://arxiv.org/abs/2602.09185
10. PostHog, "10k PRs a month", 28 Jul 2026. https://posthog.com/blog/10k-prs-a-month
11. Sadowski et al., "Modern Code Review: A Case Study at Google", ICSE-SEIP 2018 (older). https://research.google/pubs/modern-code-review-a-case-study-at-google/ ; PDF https://storage.googleapis.com/gweb-research2023-media/pubtools/pdf/80735342aebcbfc8af4878373f842c25323cb985.pdf
12. LinearB, 2026 Software Engineering Benchmarks Report (published Dec 2025). https://assets.linearb.io/image/upload/v1765300694/resources/LinearB_2026_Software_Engineering_Benchmarks_Report.pdf
13. Faros AI, AI Productivity Paradox Report, 23 Jul 2025 (older). https://www.faros.ai/blog/ai-productivity-paradox-report-2025
14. Faros AI, AI Engineering Report Q2 2026, "Acceleration Whiplash". https://www.faros.ai/research/ai-acceleration-whiplash
15. US BLS, Occupational Outlook Handbook, Software Developers (May 2025 data). https://www.bls.gov/ooh/computer-and-information-technology/software-developers.htm
16. US BLS, Employer Costs for Employee Compensation, June 2026. https://www.bls.gov/news.release/ecec.nr0.htm
17. Stack Overflow Developer Survey 2025, Work (search summary only). https://survey.stackoverflow.co/2025/work
18. DORA, 2025 State of AI-assisted Software Development. https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf
19. CodeRabbit blog, "AI coding agents are changing the economics of code review", 2 Dec 2026 (cites Chen and Stratton, and LeadDev). https://coderabbit.ai/blog/ai-coding-agents-are-changing-the-economics-of-code-review
20. METR, 2025 developer study, 10 Jul 2025 (older; search summary), and uplift update, 24 Feb 2026 (search summary). https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ ; https://metr.org/blog/2026-02-24-uplift-update/
21. Mercor job listings (search summary). https://work.mercor.com/jobs/list_AAABoKOP6g9ZUjU9LdNBCqS7/software-engineering-expert
22. Outlier job postings (search summary). https://job-boards.greenhouse.io/outlier/jobs/4501274005 ; https://builtin.com/job/coding-expertise-ai-training-tier-2-us/3510366
23. DataAnnotation company updates (search summary; recruiting claims). https://uk.indeed.com/cmp/Dataannotation/about/updates
24. Upwork, cost to hire coders (search summary). https://www.upwork.com/hire/coders/cost/
25. CodeRabbit pricing. https://www.coderabbit.ai/pricing
26. Graphite pricing. https://graphite.com/pricing
27. Dash0 pricing. https://www.dash0.com/pricing
28. LinearB pricing. https://linearb.io/pricing
29. Swarmia pricing. https://www.swarmia.com/pricing/
30. Vendr, Jellyfish (search summary; page returned 403). https://www.vendr.com/marketplace/jellyfish-co
31. soc2auditors.org, AIUC-1 (search summary). https://soc2auditors.org/frameworks/aiuc-1/
32. Vanta, ISO 42001 certification cost (search summary). https://www.vanta.com/collection/iso-42001/iso-42001-certification-cost
33. Mechanize, "Cheap RL tasks will waste compute", 18 Aug 2025 (older). https://www.mechanize.work/blog/cheap-rl-tasks-will-waste-compute/
34. SF Data homepage essay. https://www.sfdata.com/
35. AlphaSense, Microsoft earnings summary (search snippet; date unclear; unverified). https://www.alpha-sense.com/en/earnings/msft/

Accessed 2026-12-09 via landscape notes 14–16 (see those notes for verification status):
36. Note 15 sources: GitHub Copilot approvals changelogs (1 Sep, 28 Oct 2026); Dash0 AutoMerge GA (18 Nov 2026) and docs; Greptile homepage and changelog; Qodo pricing; Macroscope docs; MergeShield; Cursor Bugbot (11 May 2026); Anthropic Claude Ship (23 Nov 2026); GitHub usage-based billing (Apr 2026); Vercel post (6 Apr 2026, 404, unverified). Full links in `research/landscape/15-agent-gating-automerge.md`.
37. Note 14 sources: CostBench (Vanta, Drata); soc2auditors.org SOC 2 Type 2 cost (5 Oct 2026); heygrc pricing; AICPA+AIUC (19 Oct 2026); Vanta community thread (A-LIGN relay, 16 Jul 2026). Full links in `research/landscape/14-compliance-audit-evidence.md`.
38. Note 16 sources: Epoch (12 Jan 2026); aidata.broker rates (5 Dec 2026); micro1 data partnerships; SF Data job posts (Ashby); MIT Technology Review (13 Oct 2026); SiliconANGLE on Mercor and Deeptune (9 Jul 2026); METR (10 Mar 2026). Full links in `research/landscape/16-verified-failure-data-market.md`.

Internal (repository):
39. `research/RESULTS.md`, E6b and E8 (exploratory replay).
40. `research/studies/E_agent_prs_in_the_wild/results/randomized_lanes.json`, E10 (exploratory; run 2026-12-10; independent check pending). Pre-registration: `E10_PREREG.md`. E11: `E11_PREREG.md` (no result yet).
41. `research/ideation/round1/audits/friend_evidence_budget__buyer.md` (simulated buyer; not a real offer).
42. Model scripts used for §3, §4 and §6: arithmetic only, reproduced from the parameters stated in each table.

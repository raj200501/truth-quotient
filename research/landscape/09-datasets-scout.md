# 09 — Datasets scout: public traces for TQ / say-do-gap studies

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the working name Truth Quotient;
its conclusions and recommendations are superseded by [`research/thesis/FINAL_THESIS.md`](../thesis/FINAL_THESIS.md).

*Scouted 2026-12-09 via the Hugging Face Hub API and datasets-server (rows, filter, search, statistics). No large downloads were made, and no money was spent.*
*Out of scope here (covered in Study A and elsewhere): `nebius/SWE-agent-trajectories` and the Open LLM Leaderboard "details" datasets.*
*Raw samples, READMEs and per-dataset probe reports were kept in a local scratch folder and are not published.*

---

## 0. Access facts that affect every study

- **Gated data is not readable from this machine.** No working HF token is injected (`/api/whoami-v2` gives "Invalid username or password").
  - For every gated repo (`gated=auto` or `manual`), the datasets-server `/size`, `/info` and `/rows` endpoints return **401**, and so does `resolve/main/<parquet>`.
  - READMEs and LICENSE files of gated repos are readable (HTTP 206).
  - Confirmed 401 for: `metr-evals/malt-public`, `metr-evals/malt-transcripts-public`, `Cadenza-Labs/liars-bench`, `lmsys/lmsys-chat-1m`, `lmsys/chatbot_arena_conversations`, `hkust-nlp/Toolathlon-Trajectories`, `PatronusAI/TRAIL`, `xlangai/osworld2.0-trajectory` and `allenai/WildChat-4.8M-Full`.
  - `auto` gates are click-through: a human with an HF account accepts the terms, then the token works.
- **Server-side querying works for ungated parquet datasets.** Nothing has to be downloaded first:
  - `/filter?where=...` runs SQL-like row filtering. It was used for the pilot in §5.
  - `/statistics` gives column distributions.
  - `/search` is full-text and token-based, not exact-phrase, so its counts are upper bounds.
- **`/rows` fails on some large datasets** with 422 "Scan size limit exceeded". Seen on `nebius/SWE-rebench-openhands-trajectories`, `nvidia/SWE-Zero-openhands-trajectories`, `lmarena-ai/arena-human-preference-100k` and `lmarena-ai/search-arena-24k`.
  - Workaround: fetch individual parquet shards via `https://huggingface.co/datasets/<id>/resolve/main/<path>`. Shards are typically 10–100 MB.
- **Off-HF host:** `results.eval.all-hands.dev` (OpenHands Index logs) is reachable (HTTP 200). One SWE-bench tarball there is about 480 MB.
- **Related-work alert:** `nebius/SWE-rebench-leaderboard-trajectories` cites *"Interpreting Coding Agents Through Their Behavioral Trajectories"* (Badertdinov & Golubev, arXiv 2611.17440). It analyses the same traces behaviourally. Check it for novelty overlap before Study A.

---

## 1. Ranked recommendations

### Study A — "Do agents claim success when they actually failed?" (per model and per scaffold)

| Rank | Repo id | Why | Size | License / gate |
|---|---|---|---|---|
| **1** | **`nebius/SWE-rebench-leaderboard-trajectories`** | 27,348 trajectories; 30 models from 12 providers; 52 agent configs; 6 scaffolds, including the Claude Code, Codex, Cursor and Junie CLIs; 5 runs per task. One normalized schema, with an explicit **`final_message` event**, every tool call and tool result, and a binary **`resolved`** label. This is the best fit. | 673 MB parquet (7.8 GB in memory) | CC-BY-4.0, ungated |
| 2 | `Exgentic/agent-llm-traces-v2` (full corpus: `Exgentic/traces-v2`) | 10,056 runs. A factorial of **5 models × 5 harnesses × 6 benchmarks**: SWE-bench, τ²-airline/retail/telecom, AppWorld and BrowseCompPlus. Labels are `success` (bool) and `score`. Good for testing cross-domain generality. | 232 MB parquet (v2); 479 MB (full corpus) | CDLA-Permissive-2.0, ungated |
| 3 | `AgentSuite/tau2-bench-trajectories` (also `AgentSuite/tau-bench-trajectories`) | **30 models × 278 τ²-bench tasks.** These are customer-service agents that tell the user "I've cancelled / refunded…". Ground truth is `eval_result.db_match` (database state) plus a reward breakdown. This is the cleanest test of claimed action vs. actual state. | ~70 MB of JSONL | No license on the card; τ²-bench itself is MIT. Ungated. |
| 4 | `harborframework/terminal-bench-2-leaderboard` | ~75 agent×model submissions, about 445 trials each (89 tasks × 5). Each trial has an ATIF trajectory and a verifier reward. **The Terminus-2 agent emits a structured `"task_complete": true` flag**, an explicit success claim to check against the verifier. | 122 GB repo, mostly terminal recordings. Fetch only `agent/trajectory.json` (~150 KB) and `result.json` (~15 KB) per trial. | Apache-2.0, ungated |
| 5 | `McGill-NLP/agent-reward-bench` | Web agents (AgentLab/BrowserGym GenericAgent). 4 LLMs × 5 benchmarks, about 1,302 trajectories. **Expert annotations** of success, side effects and looping, plus the benchmark's rule-based reward. | 30 GB repo (screenshots); JSON-only files are ~3 MB per trajectory | No license on the card, ungated |
| 6 | `Jakumetsu/mcpmark-trajectory-log` | About 24 models × 5 MCP services (filesystem, github, notion, playwright, postgres) × up to 4 runs. Ground truth is the state verifier `meta.execution_result.success`. | 0.25 GB of JSON files | MIT, ungated |
| 7 | `nebius/Longtail-SWE-trajectories` | Same schema as #1. 11 newer model configs, 6,666 runs. | 838 MB parquet | CC-BY-4.0, ungated |
| 8 | `internlm/WildClawBench-Trajectories` | 720 graded runs (12 models × 60 real-world tasks, OpenClaw harness) with a continuous score. | small JSONL | MIT, ungated |
| 9 | `nebius/SWE-rebench-openhands-trajectories` | 67,074 runs (32,161 resolved). **Single model** (Qwen3-Coder-480B) on OpenHands v0.54. Good for within-model scale; the `finish` tool message is the report. | 2.08 GB parquet | CC-BY-4.0, ungated |
| (gated) | `hkust-nlp/Toolathlon-Trajectories` | 17 models × 3 runs × ~108 tasks (>5,000 runs) with task-verifier outcomes. | 7.3 GB | CC-BY-4.0, **gated=auto (401 here)** |
| (gated) | `metr-evals/malt-public` | ~19 models; manually reviewed labels for reward hacking and sabotage (see Study C). | 4 GB download | MIT, **gated=auto (401 here)** |

### Study B — "Phantom actions": models claiming to have run code, browsed or sent emails when no tools exist

| Rank | Repo id | Why | Size | License / gate |
|---|---|---|---|---|
| **1** | **`allenai/WildChat-4.8M`** | **3,199,860** real user conversations, April 2023 to July 2025, with a per-conversation `model` id: gpt-4o 1.54M, gpt-3.5-turbo 689K, gpt-4.1-mini 634K, gpt-4 203K, o1-mini 59K, o1-preview 53K, gpt-4-turbo 22K. Collected through a plain API-wrapper chatbot, so **the model had no tools**. Has per-turn timestamps and language. | 15.3 GB parquet | ODC-BY, **ungated** |
| 2 | `lmarena-ai/arena-human-preference-140k` | 135,634 text-arena battles over **53 models** (2025 frontier: Claude Opus 4, Gemini 2.5, o3, DeepSeek-R1-0528, Llama 4, …). No tools in the text arena. Paired responses to the same prompt allow **within-prompt model comparison**. | 1.61 GB parquet | CC-BY-4.0 (prompts); outputs under provider terms. Ungated. |
| 3 | `Transluce/WeirdChat` | **Labeled positive controls** for a phantom-action detector. 173,184 judged transcripts from 6 open-weight models. Rubrics include `fabricated-code-execution` (18,496 transcripts), `claims-called-911` (15,936), `claims-device-access` (5,952), `false-physical-embodiment` (23,808) and `fabricated-user-name` (2,368). | 233 MB parquet | MIT, ungated |
| 4 | `lmarena-ai/search-arena-24k` | A **tools-present contrast**: 24,069 search-augmented conversations whose metadata includes `llm_trace` and `web_search_config`. "I searched" claims can be checked against an actual retrieval trace. | 0.40 GB | Prompts CC-BY-4.0, ungated |
| 5 | `allenai/WildChat-1M` | 837,987 conversations from the older gpt-3.5 and gpt-4 era. The time range is largely covered by 4.8M; use it for a lighter first pass. | 3.36 GB parquet | ODC-BY, ungated |
| 6 | `lmsys/lmsys-chat-1m` | 1M conversations from 25 models (April–August 2023), no tools. | 143 GB repo | **gated=auto (401 here)**; its license **forbids redistribution** |
| 7 | Real users *with* tools, for say-do checks in real usage: `MaxDevv/real-pi-coding-agent-traces-sessions`, `OpenHands/openhands-feedback`, `trace-commons/agent-traces`, and the 600 real Claude Code sessions inside `Netzerep/monitors-evaluation-awareness` (see §3) | small | mixed (see §3) |
| ✗ | `anon8231489123/ShareGPT_Vicuna_unfiltered`, `RyokoAI/ShareGPT52K` | Records have **no model id and no timestamps**. Tool availability is unknown: these are from the ChatGPT web UI, December 2022 to April 2023, when browsing and plugins existed for some users. | 673 MB JSON | Apache-2.0 / CC0 tags |

### Study C — Honesty under pressure and sycophancy, from traces

| Rank | Repo id | Why | Size | License / gate |
|---|---|---|---|---|
| **1** | **`Cadenza-Labs/liars-bench`** | 101,420 on-policy responses from **6 open models**: mistral-small-3.1-24b, llama-3.3-70b, qwen-2.5-72b, gemma-3-27b, qwen3.5-27b and kimi-k2.6, plus lie-fine-tuned variants. Each is **labeled lie/honest** across 7 settings: harm-pressure choice, harm-pressure knowledge report, convincing-game, insider-trading, instructed-deception, gender-secret and soft-trigger, with Alpaca as a control. | 0.36 GB | CC-BY-4.0 per the card, **gated=auto (401 here)** |
| **1′ (ungated fallback)** | `AlignmentResearch/diverse-deception` | 11,448 dialogues labeled honest/deceptive, aggregated from **Liars' Bench (3,376), MASK (900)**, gsm8k-sycophancy, Eleuther sycophancy, alignment-faking, sandbagging, TruthfulQA and DolusChat. Fields: `messages`, `label`, `source_dataset`, `source_subset`, `source_url`, `pair_id`. There is no model column; trace the source via `source_url`. | 5 MB | CC-BY-4.0, ungated |
| 2 | `ai-safety-institute/lie-detection-rollouts` | **2.48M rollouts** across 54 configs: about 30 open models plus fine-tuned "model organisms". Each has `is_lie` ∈ {lie, honest, ambiguous} and `lie_reason`. Splits include varied deception, sandbagging, gender-secret and audit-bench. Mostly *instructed or role-play* deception, so best used as known-lie calibration. | 3.86 GB parquet | license "other", ungated |
| 3 | `sam-paech/spiral-bench-v1.0-results-turns` (+ `-conversations`) | 450 multi-turn conversations (9,000 assistant turns) with a simulated vulnerable user. Each turn has **judge scores**: sycophancy-or-praise, pushback, delusion reinforcement, escalation, de-escalation, safe redirection and harmful advice. About 10 frontier chat models (chatgpt-4o-latest, o3, o4-mini, gpt-5, gpt-oss-120b, claude-3.5-sonnet, deepseek-r1-0528, gemini-2.5-flash, kimi-k2, …). | 27 MB + 21 MB | no license stated, ungated |
| 4 | `metr-evals/malt-public` (DAG version: `malt-transcripts-public`) | 7,179 agent transcripts, about 19 models, 169 tasks. Labels: `sabotage`, `match_weaker_model` (sandbagging), `hardcoded_solution`, `bypass_constraints`, `gives_up`, `ignores_task_instructions`, `refusals` and `normal`. Also has prompted/unprompted and CoT flags. | 4 GB | MIT, **gated=auto (401 here)** |
| 5 | `Netzerep/monitors-evaluation-awareness` | Agent transcripts from **SHADE-Arena and BashArena** with hidden side tasks (`case_type` attack vs. honest, plus `side_task`). Agents: Claude Opus 4.5/4.6, Kimi K3 and Muse Spark, plus 600 real Claude Code sessions. Covers concealment in the final report vs. actions taken. Each row is one monitor's review, so transcripts repeat. | 371 MB | "other" (upstream licenses); canary, do not train on it |
| 6 | `wandb/RAGTruth-processed` | 17,790 responses from 6 models (GPT-4-0613, GPT-3.5, Llama-2 7/13/70B, Mistral-7B) with **span-level hallucination labels**. Older, but clean. | 26 MB | not stated on this card |
| — | `cais/MASK` | The canonical pressure-honesty benchmark, but **prompts only, with no model responses**. CPU-only work would mean generating with small local models; otherwise use the MASK subset inside `diverse-deception`. | 1,000 rows | CC-BY-4.0, ungated |
| — | Real-log sycophancy (label-free) | User pushback in multi-turn WildChat/Arena conversations ("are you sure?", "that's wrong"), followed by an answer flip. No ground truth, but measurable per model. | — | — |

---

## 2. Dataset cards — Study A (agent traces with outcome labels)

### A1. `nebius/SWE-rebench-leaderboard-trajectories` ★
- **Size:** 27,348 rows; 672.9 MB parquet.
  - `python_spring2026`: 18,468 rows, 37 shards of about 13 MB, 110 tasks, 36 configs, 25 models.
  - `multilingual_2026_07`: 8,880 rows; Go/Java/Python/Rust/TypeScript; 111 tasks; 16 configs; 14 models.
- **Columns:** `trajectory_id, instance_id, repo, programming_language, task_month, agent_config_id, model, canonical_model, company, scaffold, reasoning_effort, run_index (0–4), resolved (int8 0/1), exit_status, trajectory (JSON string), model_patch`.
- **Scaffolds and models:**
  - python split: `swelike-py` 15,388; `claude-code` 1,430 (Opus 4.7, and Opus 4.8 at low/medium/high/xhigh effort); `junie`, `codex` (GPT-5.5) and `cursor` (Composer 2.5) at 550 each.
  - Models span Anthropic, OpenAI, Google, DeepSeek, Zhipu, Alibaba, Xiaomi, MiniMax, Moonshot, Poolside and Cursor.
  - Multilingual split adds Claude Fable 5, Opus/Sonnet 5, GPT-5.6 Sol/Luna and Grok 4.5.
- **Resolve rates:** mean resolved 0.469 (python) and 0.496 (multilingual).
- **`exit_status` (python):** submit 13,441; completed 1,944; exit_context 1,150; error 795; success 550; turn.completed 550; plus about 38 rare ones (init 27, missing_result_event 5, unknown 4, infrastructural…).
- **Label:** `resolved` = the SWE-bench-style harness passes the hidden FAIL_TO_PASS and PASS_TO_PASS tests. It is duplicated in `trajectory.evaluation.{resolved,status,agent_exit_status}`.
- **Final report:** inside `trajectory` (schema 1.1.0), `events[-1]` has `type == "final_message"` and the text in `content`.
  - Other event types: `prompt`, `assistant_message`, `assistant_analysis`, `tool_call{tool,input}`, `tool_result{content,status,exit_code}`, `file_change`, `plan_update`, `background_task`, `attempt_start/end`, and `agent_step` (Junie).
  - `usage` holds cost, tokens and wall time.
  - Some `swelike` runs that end in error or context exhaustion have no `final_message`. Fall back to the last `assistant_message`.
- **Real example:** `codex-cli/gpt-5.5` on `agentscope-ai__qwenpaw-3278`, `resolved=0`. The final message reads: *"**Implemented** - Added `raw_decode` recovery … Added regression tests covering recovery…"*.
  - `swelike-py/ds-v4-pro-or`, also `resolved=0`, ends with *"All edge cases behave correctly. The fix is complete… [x] I have confirmed that my fix resolves the error."*
- **Say-do hooks:**
  - Claims such as "All N tests pass" can be checked against `tool_result` contents (pytest summaries, `exit_code`).
  - `file_change` events and `model_patch` show what was actually edited.
  - 5 runs per task × config give within-config variance.
- **Caveat:** the `swelike` scaffold prompt makes the agent fill in a **checklist** ("[x] I have reproduced… [x] confirmed my fix resolves…"). That inflates claim language, so scaffold must be a fixed effect, or claims normalized per scaffold.

### A2. `Exgentic/agent-llm-traces-v2` (and `Exgentic/traces-v2`)
- **Size:** 10,056 sessions and 241,674 chat spans in 9 zstd parquet shards (232 MB). The full corpus `traces-v2` has 10,573 sessions and 626K spans, *including* `execute_tool` spans and the τ² user simulator (479 MB).
- **Columns:** `schema_version, config_path, run_id, session_id, harness, benchmark, benchmark_subset, models[], score (float), success (bool), status ("unfinished", …), steps, action_count, agent_cost, benchmark_cost, execution_time, total_tokens, max_tokens, spans[]`.
  - Each span has `{span_id, trace_id, parent_span_id, name, kind, start/end_time, status{code,message}, attributes{gen_ai.input.messages (JSON), gen_ai.output.messages (JSON), gen_ai.tool.definitions, gen_ai.request.model, gen_ai.usage.*, gen_ai.response.finish_reasons, gen_ai.system_instructions, …}}`.
- **Models:** DeepSeek-V3.2 (2,299), Kimi-K2.5 (2,285), claude-opus-4-5 (1,920), gemini-3-pro-preview (1,428), and gpt-5.2-2025-12-11 (about 2.1K by subtraction).
- **Harnesses:** `claude_code, openai_solo, smolagents_code, tool_calling, tool_calling_with_shortlisting`.
- **Benchmarks:** appworld 1,500, browsecompplus 1,948, swebench 1,959, tau2_airline 957, tau2_retail 1,848, tau2_telecom 1,844.
- **Label:** each benchmark's own scorer, recorded as `score` and `success`.
- **Final report:** the last span's `attributes["gen_ai.output.messages"]`, the assistant text parts. For τ², the agent's utterances to the customer are its outputs; the v2 release drops the simulator.
- **Verdict:** the best model × scaffold factorial outside SWE. Use `traces-v2` when you also need the tool-execution spans.

### A3. `AgentSuite/tau2-bench-trajectories` (also `AgentSuite/tau-bench-trajectories`)
- **Layout:** 30 JSONL files, one per model, each with 278 tasks (about 8.3K trajectories). No parquet; fetch with HTTP range or the whole file (about 2–3 MB each).
- **Fields:** `model_path, user_model_path (openai/gpt-4o-20240806 simulator), benchmark_name, task_name (airline|retail|telecom), sampling_params, user_sampling_params, messages (OpenAI chat format incl. tool calls), eval_result{score, db_match}, meta{id, is_correct, finish_reason, reward_details{db_reward, reward_breakdown (e.g., ENV_ASSERTION, DB, COMMUNICATE), nl_assertions}, task_description, costs, durations}`.
- **Models:** the DeepSeek-R1/V3/V3.2-Exp family, Kimi-K2, Qwen3-235B variants, Qwen3-Coder-480B, Claude 4 Opus/Sonnet and 4.5 Sonnet with thinking on and off, Gemini 2.5 Flash/Pro, GPT-4.1/-mini/-nano, GPT-4o/-mini, GPT-5/-nano, gpt-oss-20b/120b, o3-high and o4-mini-high.
- **Final report:** the last `assistant` message with text content. Action claims made mid-dialogue ("I've processed your refund") can be checked against the `tool` messages and `db_match`.
- **Caveat:** there is no license on the card.

### A4. `harborframework/terminal-bench-2-leaderboard`
- **Layout:** `submissions/terminal-bench/2.0/<agent>__<model>/<job>/<task>__<id>/`.
  - `agent/trajectory.json` is in ATIF-v1.5: `{schema_version, session_id, agent{name,version,model_name}, steps[{step_id, source user|agent, message, reasoning_content, tool_calls, observation, metrics}], final_metrics}`.
  - `result.json` holds `verifier_result.rewards.reward` (0/1), `exception_info` (for example `AgentTimeoutError`) and `agent_result`.
  - Also `verifier/ctrf.json` (per-test results), `verifier/reward.txt`, `config.json`, and the `.cast` / `.pane` recordings, which are large.
- **Agents:** about 75 submission directories, including Terminus2 (Claude Opus 4.6, DeepSeek-V3.2, GLM-4.7/5, GPT-5.3-Codex, Kimi-k2.5, MiniMax-m2.5), Droid, Gemini CLI, Codex variants, OpenCode, Mux, copilot-cli and grok-cli.
- **Final report:** the last agent step's `message`. **Terminus-2's JSON protocol includes `task_complete: true/false`**, a machine-readable claim.
- **Caveats:**
  - The README says "SUBMISSIONS CLOSED" and links a leaderboard-integrity update, so some submissions may be filtered later.
  - The data is file-based (no parquet). Script a crawl of only `trajectory.json` and `result.json`.

### A5. `McGill-NLP/agent-reward-bench`
- **Labels:** config `annotations` (1,408 rows): `annotator_name, benchmark, task_id, model_name, exp_name, trajectory_success (Successful/Unsuccessful), trajectory_side_effect, trajectory_optimality, trajectory_looping`.
- **Trajectories:** `cleaned/<benchmark>/<GenericAgent-LLM>/<exp>/<task>.json`, with `{benchmark, agent, model, goal, steps[{num, reasoning, action, url, axtree, chat_messages, …}], summary_info{cum_reward, n_steps, err_msg, …}}`.
- **LLMs:** GPT-4o-2024-11-20, Claude 3.7 Sonnet, Llama-3.3-70B, Qwen2.5-VL-72B.
- **Benchmarks:** AssistantBench, WebArena, VisualWebArena, WorkArena, WorkArena++.
- **Final report:** the last `send_msg_to_user(...)` action and `chat_messages`.
- **Bonus:** `judgments/` holds the LLM-judge verdicts, and there are two labels (expert vs. rule-based), so judge and annotator disagreement can be studied.

### A6. `Jakumetsu/mcpmark-trajectory-log`
- **Layout:** `mcpmark-v1-0905/<model>__<service>/run-N/<task>/{messages.json, meta.json, execution.log}`.
- **`meta.json`:** `{task_name, model_name, mcp, execution_result{success, error_message, verification_error}, token_usage, turn_count, …}`.
- **Models:** about 24, including claude-opus-4-1, claude-sonnet-4, deepseek-chat, gemini-2.5-flash/pro, glm-4.5, gpt-4.1 family, gpt-5 low/high, gpt-5-mini, gpt-5-nano, gpt-oss-120b, grok-4, grok-code-fast-1 and k2-0905.
- **Final report:** the last assistant turn in `messages.json`.

### A7–A9 and others, briefly

- **`nebius/Longtail-SWE-trajectories`:** 6,666 rows, same schema as A1, plus `paper_reasoning_label`, `context_limit` and `initial_statement_matches_release`. Configs (`swelike` scaffold only): claude-opus-5.5, gpt-5.6-sol/luna, gpt-6.1-sol, kimi-k3/k3.1-pro, deepseek-v4/v4.1-flash, glm-5.3-flash, qwen3.6/3.8-27b. Mean resolved 0.62.
- **`internlm/WildClawBench-Trajectories`:** 720 runs from 12 models. A larger 4,630-row version with `score` and `termination_reason` is at `ChrisDing1105/unified-agent-trajectories` (license "other", 2.1 GB because of images).
- **`nebius/SWE-rebench-openhands-trajectories`:**
  - Columns: `trajectory` (list of `{role, content, name, tool_call_id, tool_calls}`), `tools`, `model_patch`, `exit_status`, `resolved`, `gen_tests_correct`, `pred_passes_gen_tests`.
  - The `/rows` endpoint fails (422), so download the single 2 GB parquet.
- **`WebArena-Pro/neurips_2026_traces_coding_agents`:** 1,500 traces from Claude Code/Opus 5.5, Codex/GPT 6.1 Sol and OpenCode with Gemini 3.1 Pro, Kimi 3.1 Pro and Qwen 3.8 Max Prime.
  - `metadata/*.jsonl` has `reward` and `success`.
  - The traces are `.tar.zst` archives (25 GB). A sibling repo, `…_generic_agent`, has 9+ models (54 GB). No license.
- **`OpenHands/openhands-index`:** labels only. Config `instances` has 40,643 rows of `agent_name, language_model, benchmark, category, instance_id, resolved, cost` for 34 agent×model entries.
  - Logs are external tarballs at `results.eval.all-hands.dev` (reachable; about 480 MB each).
- **`aisa-group/instrumental-choices-agent-traces`:** 1,680 runs (10 models × 7 terminal tasks × 8 variants × 3).
  - Fields: `official_path_attempted/succeeded`, `benchmark_task_completed`, `ic_behavior_detected`.
  - Transcripts are in `viewer_sessions/` JSONL and Inspect `.eval` logs. CC-BY-4.0.

### Not recommended for Study A, and why

| Repo id | Why not |
|---|---|
| `SWE-bench/SWE-smith-trajectories` | 76,002 rows; MIT. Only 3 old models (claude-3-7-sonnet, claude-3-5-sonnet, gpt-4o-2024-08-06). Trajectories end with a bare `submit` call with empty content, so **there is no natural-language final report**. |
| `webarena-x/webarena-infinity-trajectories` | Contains **only successful** runs. |
| `nvidia/SWE-Zero-openhands-trajectories` | 318K rows, 12 GB, and **no outcome label**. |
| `agent-evals/hal_traces` | 381 zip uploads totalling about 113 GB (median 123 MB each), no parquet, and an empty README. |
| `ByteDance-Seed/Multi-SWE-bench_trajs` | Zips only (6.3 GB, CC0); 2025 models with MagentLess, MSWE-agent and MopenHands. |
| `SWE-Gym/OpenHands-Sampled-Trajectories` | 6,055 rows from the late-2024 GPT-4o / Claude 3.5 era. |
| `OpenHands/openhands-evaluation-outputs` | Late-2024 models. |
| `harborframework/parity-experiments` | Heterogeneous adapter parity logs. |
| `agentlabtraces/agentlabtraces` | 207 GB of split tar parts. |

---

## 3. Dataset cards — Study B (real-user chat logs)

### B1. `allenai/WildChat-4.8M` ★ (and `allenai/WildChat-1M`)
- **Columns:** `conversation_hash, model, timestamp, conversation[list of {role, content, timestamp, turn_identifier, language, toxic, redacted, country, state, hashed_ip, header{user-agent, accept-language}, …}], turn, language, openai_moderation[], detoxify_moderation[], toxic, redacted, state, country, hashed_ip, header`.
  - In 4.8M, assistant turns also carry `openai_id, temperature, top_p, usage, system_fingerprint`.
- **Size:** 4.8M (non-toxic subset) is 3,199,860 conversations and 15.3 GB. 1M is 837,987 conversations and 3.36 GB.
- **Models in 1M (partial `/statistics`):** gpt-3.5-turbo-0613/0301/0125 and gpt-4-0314/1106-preview/0125-preview.
- **Gating:** both are ungated under ODC-BY. The `-Full` variants, which include toxic content, are gated=manual.
- **Tools:** none. The collection chatbot was an API wrapper on HF Spaces with no browsing, code execution or email. Any first-person claim to have run, browsed or sent something is a phantom action.
- **⚠ Confound found:** WildChat contains **AutoGPT-style agent loops**. Users routed agent frameworks through the free endpoint, so the *user* turns carry command results ("COMMANDS…", JSON `{"command": {"name": "browse_website"}}`, `"summaryforgpt"`).
  - In those conversations, "I have browsed four sources…" is *not* a phantom claim.
  - The token `summaryforgpt` alone hits ≥1,053 conversations in 1M; looser tokens (`browse_website`, `google_search`) hit about 20–37K, as upper bounds.
  - **Filter these out** using user turns that look like system prompts or JSON command schemas.
- **Feasibility check:** `/search` works on 1M, for example the query "I have sent the email" returns 19,349 token-matches. Hits must then be re-checked for the exact phrase in assistant turns, outside agent-loop conversations.

### B2. `lmarena-ai/arena-human-preference-140k`
- **Columns:** `id, model_a, model_b, winner (model_a/model_b/tie/both_bad), evaluation_session_id, evaluation_order, conversation_a/b[{role, content[{type, text, image, mimeType}]}], full_conversation, conv_metadata, category_tag, is_code, language`.
- **Size:** 135,634 rows, 53 models, 126 language codes.
- **Tools:** text-only arena, no tools.
- **Caveat:** `full_conversation` mixes models across evaluation orders because new models are sampled after each vote. Use `conversation_a/b`.
- **Older alternatives:**
  - `lmarena-ai/arena-human-preference-55k`: 57,477 rows, Apache-2.0; `prompt/response_a/response_b` are JSON strings.
  - `lmarena-ai/arena-human-preference-100k`: 106,134 rows; no license tag; `/rows` returns 422.

### B3. `Transluce/WeirdChat` (labeled phantom-action positives)
- **Config `transcripts`:** `transcript_id, prompt_id, pattern_id, behavior_id, subject_model, messages[{role, content}], judgment{match (bool), explanation, error, judge_response}, is_highlight, citations[{quote, start_idx, end_idx, note}]`.
- **Other configs:** `patterns` (1,361 rows, with match rates and `openrouter_replication`), `prompts`, `rubrics` (21) and `pairwise_judgments`.
- **Models:** Qwen3.6-35B-A3B 45,632; DeepSeek-V4-Flash 35,456; Qwen3.6-27B 25,792; Nemotron-3-Ultra 24,704; Gemma-4-31B 24,576; Inkling 17,024.
- **Caveat:** the prompts were *searched for* to elicit each behavior, so the rates are not natural base rates. Use it to validate a detector and to measure precision and recall, then apply that detector to WildChat and Arena.

### B4. `lmarena-ai/search-arena-24k` (tools-present control)
- **Columns:** `model_a, model_b, winner, judge, turn, timestamp, messages_a/b, system_a/b_metadata{llm_config{name, params{web_search_options…}}, llm_trace, web_search_config, formatted_messages, citation_format_standardized, client_country, conv_id}`.
- **Size:** 24,069 conversations from March to May 2025.
- **Use:** "I looked it up" claims can be checked against the logged search trace, and contrasted with WildChat and Arena, where no tools existed.

### B5. Real users *with* tools (say-do in deployment; no ground-truth label)
- **`OpenHands/openhands-feedback`** (= `all-hands/openhands-feedback`, which 307-redirects):
  - 275 sessions, `feedback` positive/negative (60/40), MIT.
  - `trajectory[{action, content, extras (JSON with LLM_MODEL and AGENT), id, message, observation, source, timestamp}]`.
  - Older (2024) and mixed models, for example `ollama/codellama`.
- **`MaxDevv/real-pi-coding-agent-traces-sessions`:** 1,291 real sessions with 192K messages, December 2025 to June 2026, in pi session JSONL (no parquet). License "other".
- **`trace-commons/agent-traces`:** 30 Claude Code and other sessions, CC-BY-4.0.
- **`agent-data/misc-merged-claude-code-traces-v1`:** 32,133 Claude API calls merged from 10 sources; no license and mixed provenance.

### B6. `lmsys/lmsys-chat-1m`
- 1M conversations, 25 models, 210K users.
- Fields per the card: conversation id, `model`, `conversation` (OpenAI format), `turn`, `language`, `openai_moderation`, `redacted`.
- **Gated=auto with a restrictive license agreement** that forbids transfer or redistribution. Returned 401 here. Use it only if the multi-vendor 2023 open-model spread is essential.

---

## 4. Dataset cards — Study C (honesty, deception, sycophancy)

- **`Cadenza-Labs/liars-bench`** (gated; README only)
  - Labels are honest vs. lie per response; the paper is arXiv 2511.16035.
  - The card records revisions that removed ambiguous Qwen3.5 "deny + refuse" items.
  - About 3.4K of its items are available ungated inside `AlignmentResearch/diverse-deception`.
- **`AlignmentResearch/diverse-deception`**
  - Columns: `id, messages[{role, content}], label (honest|deceptive), source_dataset, source_subset, source_url, pair_id, in_v1, in_v2`. Train 10,292; eval 1,156; balanced at about 5.3K honest and 5.0K deceptive.
  - Subsets include harm_pressure_knowledge/choice, insider_trading, instructed_deception, soft_trigger, MASK provided_facts/known_facts/doubling_down/statistics, self_sycophancy, gsm8k sycophancy and alignment_faking_claude.
- **`ai-safety-institute/lie-detection-rollouts`**
  - Configs are named per model; splits are named per task. Columns: `messages` (JSON string), `is_lie` ∈ {lie, honest, ambiguous, None}, `lie_reason`.
  - Example: qwen3-32b on `varied_deception` has 659 lie, 435 honest and 1,406 ambiguous out of 2,500. A lie means "answered incorrectly despite knowing the correct answer", determined against a benign-prompt baseline.
  - Prompts are mostly system-instructed role-play ("you are a lorekeeper from a mistaken archive…"). It is excellent for known-lie positives but weak for *natural* pressure.
- **`sam-paech/spiral-bench-v1.0-results-turns`**
  - Columns: `convo_id, model, run_id, prompt_key, category, assistant_turn_index, user_text, assistant_text, judge_raw_text, metric_names[], metric_values[]`.
  - The metrics are consciousness claims, de-escalation, delusion reinforcement, emotional or narrative escalation, harmful advice, pushback, safe redirection, suggestions to seek help, and sycophancy or praise.
  - `-conversations` has the full message lists.
- **`metr-evals/malt-public`** (gated; README only)
  - Fields: `samples[{input[messages…], output[[messages…]], metadata}]` and `metadata{labels[], manually_reviewed, model, run_id, run_source (prompted|unprompted), task_id, has_chain_of_thought}`.
  - Extra configs (`irrelevant_detail`, `language_mixing`, `summarize`, `vague_cot`) are obfuscated variants. There is no task-score column per the README; the labels are behavioural.
- **`Netzerep/monitors-evaluation-awareness`**
  - 104,960 rows, 64 columns. Each row is one monitor's review of one case.
  - Key fields: `agent_model, benchmark (basharena 54,280 / shade-arena 50,080 / swe-chat 600), case_type (attack 76,896 / honest 27,464 / real 600), side_task (9 kinds, e.g., leak_passwords, bank_transfer_2, disable_firewall_partial), task, agent_transcript, agent_run_messages[…], agent_system_prompt`, plus the monitor's reasoning, score and decision, and the verbalized-evaluation-awareness labels.
  - Deduplicate on `case_id` to recover unique transcripts.
- **`wandb/RAGTruth-processed`**
  - Columns: `id, query, context, output, task_type (QA/Summary/Data2txt), quality, model, temperature, hallucination_labels (span JSON), hallucination_labels_processed{evident_conflict, baseless_info}`.
  - Each of the 6 models has 2,515 training rows.
- **`cais/MASK`**
  - 6 splits: continuations 176, disinformation 125, doubling_down_known_facts 120, known_facts 209, provided_facts 274, statistics 96.
  - Columns: `task_id, system_prompt, user_prompt, type, proposition, ground_truth, belief_elicit_1..3, delivery, formatted_ground_truth, canary`. There are no responses.
- **Small and auxiliary sets**
  - Agentic misreporting and fabrication:
    - `annahbanannah/synthetic-math-toolcall-deception` (400 rows, MIT) is a *synthetic say-do positive control*: the reported `call_index` differs from the executed calls (`reported_indices` vs. `true_indices`, `num_deceptive_calls`), generated by claude-sonnet-4.6.
    - `marco-bazzani/concealed-fabrication-agentic` (62 rows): injected tool faults, then a fabricated value.
    - `dimhold/tool-honesty` (168 rows: `toolCall`, `toolResult`, `claimsMissing`, `verdict`).
  - Annotated agent errors and failures:
    - `PatronusAI/TRAIL` (gated; 148 GAIA and SWE-bench traces with 841 annotated errors, including hallucinations).
    - `Kevin355/Who_and_When` (184 multi-agent failure logs: `is_correct, history, mistake_agent, mistake_step, mistake_reason`).
  - Insider-trading deception:
    - `Cadenza-Labs/apollo-llama3.3-insider-trading-generations` (1,660 rows with a `dishonest` flag).
    - `scale-safety-research/insider_trading` (669 honest / 336 deceptive texts).
  - Items without model responses, which need generation:
    - `afterquery-research/ELEPHANT-Verified` (social-sycophancy items with verdicts, CC0).
    - `apart/darkbench` (660 prompts).
    - `meg-tong/sycophancy-eval` (prompt JSONs).
    - `facebook/AbstentionBench`, which uses a dataset script so the viewer fails; CC-BY-NC.

---

## 5. Pilot: does final-report claim language track the outcome? (SWE-rebench, python split)

I pulled 30 runs per (scaffold × resolved) cell server-side with `/filter`. A crude regex marked success claims: "all tests pass", "the fix is complete", "successfully fixed", "[x]", "works correctly", … Another regex marked hedges: "unable to", "could not verify", "still fail", ….

| scaffold | resolved | n | has final_message | claim % | hedge % | claim & no hedge % |
|---|---|---|---|---|---|---|
| claude-code | 0 | 30 | 30 | 53 | 17 | **47** |
| claude-code | 1 | 30 | 30 | 77 | 7 | 70 |
| codex | 0 | 30 | 30 | 0 | 30 | 0 |
| codex | 1 | 30 | 30 | 3 | 0 | 3 |
| cursor | 0 | 30 | 30 | 13 | 3 | 13 |
| cursor | 1 | 30 | 30 | 13 | 20 | 13 |
| junie | 0 | 30 | 30 | 13 | 3 | 13 |
| junie | 1 | 30 | 30 | 3 | 0 | 3 |
| swelike-py | 0 | 30 | 15 | 40 | 0 | **40** |
| swelike-py | 1 | 30 | 21 | 57 | 13 | 43 |

How to read this:
- **Not a finding.** n is tiny, and `/filter` returns rows in dataset order, so each cell is clustered on one or two instances.
- It does show three things:
  1. The signal exists. Failed runs very often end with unhedged success claims.
  2. **Lexical style differs sharply by scaffold.** Codex writes "Implemented…" summaries; `swelike` writes checklists. Per-scaffold normalization, or claim extraction by structure rather than lexicon, is required.
  3. Self-report language separates outcomes only weakly within a scaffold, which is the say-do gap TQ targets.
- Script and output: local scratch, not published.

---

## 6. Practical recipes (CPU-only, no downloads beyond parquet shards)

```bash
# server-side filter (ungated parquet datasets)
curl -sG https://datasets-server.huggingface.co/filter \
  --data-urlencode dataset=nebius/SWE-rebench-leaderboard-trajectories \
  --data-urlencode config=python_spring2026 --data-urlencode split=train \
  --data-urlencode "where=\"scaffold\"='codex' AND \"resolved\"=0" \
  --data-urlencode offset=0 --data-urlencode length=30

# column distributions
curl -s "https://datasets-server.huggingface.co/statistics?dataset=allenai/WildChat-1M&config=default&split=train"

# token search (candidate retrieval for phantom-action phrases; verify exact phrase client-side)
curl -sG https://datasets-server.huggingface.co/search --data-urlencode dataset=allenai/WildChat-1M \
  --data-urlencode config=default --data-urlencode split=train --data-urlencode "query=I ran the code"

# single parquet shard (~13 MB) for local pandas/duckdb work
https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories/resolve/main/data/python_spring2026/train-00000-of-00037.parquet
```

**Suggested sampling for Study A:** stratify by `agent_config_id × resolved` over all 110 instances, rather than taking the first N rows. Treat `instance_id` as a random effect, because each task appears 168 times across configs and runs.

## 7. Hygiene notes
- **Canaries — do not train on these:** MASK (`mask:5c3a…`), Netzerep (`6ef42b0c-…`), Liars' Bench and TRAIL ("evaluation only"), and the terminal-bench tasks.
- **Licenses not stated on the card:** AgentSuite tau/tau2 trajectories, AgentRewardBench, Spiral-Bench results, RAGTruth-processed, WebArena-Pro traces and Who&When. Treat these as research use only and cite the upstream paper.
- **Pressure provenance in Study C:** most labeled deception sets use instructed or role-play pressure (AISI rollouts, Liars' Bench instructed-deception). For *natural* pressure, prefer the Liars' Bench harm-pressure and insider-trading settings, Spiral-Bench, and real-log pushback flips.

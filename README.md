# Closura Lineup

**Which AI model to use, at what effort setting, on which provider, for which job — automatically updated within minutes of every launch and empirically backtested against past releases.**

> **Not a proxy router.** `Closura/lineup` is a versioned, multi-provider **intent-to-model-profile** registry (YAML + JSON). Every role (`@advisor`, `@heavy`, `@daily`, `@small`, `@design`, `@3d`, `@writing`, `@review`, `@finance`, `@sre`) maps to Pareto-optimal models, exact reasoning/effort option keys, context-cliff compaction thresholds, and concrete model IDs across Anthropic, OpenAI/Codex, Google/Antigravity, OpenRouter, OpenCode, xAI, Bedrock, Vertex, and more.

---

## Two-Branch Model: Live Auto-Recommendations vs. Verified Production

| Branch | Purpose | How It Updates | Who Should Pin To It |
| --- | --- | --- | --- |
| **`master`** *(default)* | **Auto-Recommended (Live)** | Updated automatically by GitHub Actions whenever a new model or benchmark/source wave lands (passing deterministic coverage, effort-regression, and schema gates). | Anyone wanting the freshest recommendations immediately without waiting on a human merge. |
| **`accepted`** | **Verified Production Picks** | Updated **only** via pull request from `master -> accepted` reviewed and merged by repository maintainers. | Production agent fleets, standing bots, and users who want zero unreviewed churn or prompt-cache thrash. |

---

## Current Lineup

<!-- LINEUP:AUTOGEN:START -->
_Snapshot: `2026-12-23` · Channel: `auto-recommended` · Synthesis mode: `3A` · Updated: `2026-12-24T05:04:17Z`_

### Lens: `subs-standard` — Standard Developer Subscriptions

| Role | #1 Pick | Effort | Score | Est. Cost/Turn | Runner-Up | Providers |
| --- | --- | --- | ---: | ---: | --- | --- |
| `@advisor` | `claude-opus-5.6` | `xhigh` | 98.0 | 2.42¢ | `claude-sonnet-5.6` (high) | anthropic, bedrock, openrouter, vertex |
| `@heavy` | `claude-opus-5.6` | `high` | 93.9 | 1.58¢ | `gemini-4-helium` (high) | anthropic, bedrock, openrouter, vertex |
| `@daily` | `gemini-4-helium` | `high` | 89.7 | $0 | — | antigravity, google, openrouter |
| `@small` | `gemini-4-helium` | `high` | 87.9 | $0 | — | antigravity, google, openrouter |
| `@design` | `gpt-6.2-astra` | `medium` | 77.2 | 5.31¢ | `gpt-6.2-sol` (low) | codex, openai, openrouter |
| `@3d` | `gpt-6.2-astra` | `medium` | 91.3 | 5.31¢ | `claude-opus-5.5` (medium) | codex, openai, openrouter |
| `@writing` | `claude-opus-5.5` | `high` | 77.9 | 1.44¢ | `claude-haiku-5.5` (high) | anthropic, bedrock, openrouter, vertex |
| `@review` | `gpt-6.2-sol` | `medium` | 76.8 | 2.02¢ | `claude-opus-5.5` (medium) | codex, openai, openrouter |
| `@finance` | `gemini-4-helium` | `high` | 89.2 | $0 | — | antigravity, google, openrouter |
| `@sre` | `gpt-6.2-astra` | `medium` | 91.6 | 5.31¢ | `gpt-6.1-sol` (medium) | codex, openai, openrouter |

### Lens: `api-payg` — API Pay-As-You-Go

| Role | #1 Pick | Effort | Score | Est. Cost/Turn | Runner-Up | Providers |
| --- | --- | --- | ---: | ---: | --- | --- |
| `@advisor` | `claude-opus-5.6` | `xhigh` | 98.0 | 185.93¢ | `claude-sonnet-5.6` (high) | anthropic, bedrock, openrouter, vertex |
| `@heavy` | `claude-opus-5.6` | `high` | 93.9 | 121.00¢ | `claude-sonnet-5.6` (medium) | anthropic, bedrock, openrouter, vertex |
| `@daily` | `gemini-4-neon` | `low` | 67.9 | 26.06¢ | `gpt-6.1-terra` (high) | antigravity, google, openrouter, vertex |
| `@small` | `gpt-6.1-terra` | `medium` | 61.1 | 10.22¢ | `glm-5.3-flash` (low) | codex, openai, openrouter |
| `@design` | `claude-fable-5.2` | `high` | 85.0 | 172.97¢ | `gpt-6.2-astra` (medium) | anthropic, openrouter |
| `@3d` | `gpt-6.2-astra` | `xhigh` | 93.8 | 184.36¢ | `claude-opus-5.5` (medium) | codex, openai, openrouter |
| `@writing` | `glm-5.3` | `high` | 80.2 | 27.72¢ | `claude-haiku-5.5` (high) | opencode, openrouter |
| `@review` | `gpt-6.2-astra` | `medium` | 83.9 | 81.29¢ | `gpt-6.2-sol` (medium) | codex, openai, openrouter |
| `@finance` | `claude-opus-5.6` | `medium` | 80.0 | 92.91¢ | `claude-opus-5.5` (medium) | anthropic, bedrock, openrouter, vertex |
| `@sre` | `gpt-6.3-astra` | `medium` | 93.5 | 109.58¢ | `gpt-6.2-astra` (medium) | codex, openai, openrouter |

### Lens: `free-tier` — Free Tier ($0)

| Role | #1 Pick | Effort | Score | Est. Cost/Turn | Runner-Up | Providers |
| --- | --- | --- | ---: | ---: | --- | --- |
| `@advisor` | `gemini-4-helium` | `xhigh` | 87.4 | $0 | — | antigravity, google, openrouter |
| `@heavy` | `gemini-4-helium` | `high` | 88.1 | $0 | — | antigravity, google, openrouter |
| `@daily` | `gemini-4-helium` | `high` | 89.7 | $0 | — | antigravity, google, openrouter |
| `@small` | `gemini-4-helium` | `high` | 87.9 | $0 | — | antigravity, google, openrouter |
| `@design` | _(none eligible)_ | — | — | — | — | — |
| `@3d` | _(none eligible)_ | — | — | — | — | — |
| `@writing` | _(none eligible)_ | — | — | — | — | — |
| `@review` | `deepseek-v4.1-flash-1017` | `max` | 51.0 | $0 | — | deepseek, opencode, openrouter |
| `@finance` | `gemini-4-helium` | `high` | 89.2 | $0 | — | antigravity, google, openrouter |
| `@sre` | `deepseek-v4.1-flash-1017` | `max` | 63.8 | $0 | — | deepseek, opencode, openrouter |

### Staging Queue (Recently Released Models)

| Model | Lab | Released | AA Score | Coverage | Status | Quarantine Reasons |
| --- | --- | --- | ---: | ---: | --- | --- |
| `gemini-4` | Google | 2026-09-30 | 50.5 | 81% | `quarantined` | tool_error 2.64% > 1.5% |
| `aa-muse-wonder-full` | Meta | 2026-10-12 | 46.5 | 34% | `quarantined` | coverage 34.4% < 60%; tool_error unmeasured |
| `minimax-m4` | MiniMax | 2026-12-03 | 43.4 | 44% | `quarantined` | coverage 43.8% < 60% |
| `glm-5.4` | Zhipu | 2026-12-02 | 37.2 | 44% | `quarantined` | coverage 43.8% < 60% |
| `mistral-5-flash` | Mistral | 2026-12-17 | 36.7 | 41% | `quarantined` | coverage 40.6% < 60% |
| `aa-amazon-ergo` | Amazon | 2026-12-01 | 35.1 | 38% | `quarantined` | coverage 37.5% < 60%; tool_error unmeasured |
| `mistral-5-nano` | Mistral | 2026-12-17 | 33.5 | 38% | `quarantined` | coverage 37.5% < 60%; tool_error 1.52% > 1.5% |
| `aa-muse-glimmer-1-5` | Meta | 2026-12-18 | 31.0 | 31% | `quarantined` | coverage 31.2% < 60% |
| `ling-3.1-flash` | Ant Group | 2026-10-22 | 29.6 | 22% | `quarantined` | coverage 21.9% < 60%; tool_error unmeasured |
| `ling-3.2-flash` | Ant Group | 2026-12-05 | 29.5 | 25% | `quarantined` | coverage 25.0% < 60%; tool_error unmeasured |
| `minimax-m3.1` | MiniMax | 2026-10-19 | 29.1 | 44% | `quarantined` | coverage 43.8% < 60%; tool_error 3.80% > 1.5% |
| `ernie-5.5-flash` | Baidu | 2026-11-23 | 28.9 | 25% | `quarantined` | coverage 25.0% < 60%; tool_error unmeasured |

<!-- LINEUP:AUTOGEN:END -->

---

## How It Works

1. **Sub-2-Minute 2-Node HA Watcher ([watcher/lineup_watcher.py](watcher/lineup_watcher.py)):**
   Runs active-active across two independent machines, reading its watch targets directly from [`config/sources.yaml`](config/sources.yaml) on `master`. Polls OpenRouter, MyPriors (`adamholter/priors`), Artificial Analysis, Slopalytics, and curated YouTube feeds every ~90s using `ETag` / `If-Modified-Since`, firing a deduplicated `workflow_dispatch` into GitHub Actions the moment a real launch or benchmark update appears.
2. **Deterministic Multi-Lens Compiler ([src/lineup/compiler.py](src/lineup/compiler.py)):**
   Compiles three public cost lenses (`subs-standard`, `api-payg`, `free-tier`), enforces minimum benchmark coverage, automatically detects and bans overthinking effort-regression traps (e.g., `gemini-4-neon` at `medium`), applies Pareto filtering + hysteresis, and quarantines Day-0 low-coverage models in `staging_candidates` until real telemetry lands.
3. **3-Tier Source Registry ([config/sources.yaml](config/sources.yaml)):**
   - `accepted` — Primary quantitative & qualitative sources (MyPriors / Adam Holter, Artificial Analysis, Slopalytics, Theo, OpenRouter).
   - `provisional` — Promising/mixed-signal sources cited in dossiers and shadow-scored in backtests (Simon Willison, Matt Pocock, HN launch threads, LMArena/SWE-bench).
   - `candidate` — Newly discovered or community feeds passively monitored with zero impact on `master` until promoted.
4. **Anonymized Historical Replay Backtesting ([src/lineup/replay.py](src/lineup/replay.py)):**
   Replays the last N historical model releases point-in-time (with brand names stripped during LLM synthesis so models cannot cheat from pretraining memory) and scores synthesis modes **3A** (advisory), **3B** (bounded nudge), and **3C** (LLM synthesis) head-to-head against hindsight ground truth.

---

## Quick Start

```bash
pip install -r requirements.txt

# Validate configs, schemas, and compiled artifacts
PYTHONPATH=src python3 -m lineup.cli check

# Compile fresh profiles across all lenses
PYTHONPATH=src python3 -m lineup.cli compile

# Run the historical replay backtest
PYTHONPATH=src python3 -m lineup.cli replay --modes 3A,3B --limit 25 --verbose

# Run unit tests
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### Consuming Directly

- All lenses (JSON): [`profiles/lineup.json`](profiles/lineup.json)
- All lenses (YAML): [`profiles/lineup.yaml`](profiles/lineup.yaml)
- Per-lens manifests: [`profiles/by-lens/subs-standard.json`](profiles/by-lens/subs-standard.json), [`profiles/by-lens/api-payg.json`](profiles/by-lens/api-payg.json), [`profiles/by-lens/free-tier.json`](profiles/by-lens/free-tier.json)

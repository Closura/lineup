# Closura Lineup

**Which AI model to use, at what effort setting, on which provider, for which job — automatically updated within minutes of every launch and empirically backtested against past releases.**

> **Not a proxy router.** `Closura/lineup` is a versioned, multi-provider **intent-to-model-profile** registry (YAML + JSON). Every role (`@advisor`, `@heavy`, `@daily`, `@small`, `@design`, `@3d`, `@writing`, `@review`, `@finance`, `@sre`) maps to Pareto-optimal models, exact reasoning/effort option keys, context-cliff compaction thresholds, and concrete model IDs across Anthropic, OpenAI/Codex, Google/Antigravity, OpenRouter, OpenCode, xAI, Bedrock, Vertex, and more.

---

## Two-Branch Model: Live Auto-Recommendations vs. Verified Production

| Branch | Purpose | How It Updates | Who Should Pin To It |
| --- | --- | --- | --- |
| **`master`** *(default)* | **Auto-Recommended (Live)** | Updated automatically by GitHub Actions whenever a new model or benchmark/source wave lands (passing deterministic coverage, effort-regression, and schema gates). | Anyone wanting the freshest recommendations immediately without waiting on a human merge. |
| **`accepted`** | **Verified Production Picks** | Updated **only** via pull request from `master -> accepted` reviewed and merged by Kameron. | Production agent fleets, standing bots, and users who want zero unreviewed churn or prompt-cache thrash. |

---

## Current Lineup

<!-- LINEUP:AUTOGEN:START -->
_Initial bootstrap commit. Promote from `master` to populate verified picks._
<!-- LINEUP:AUTOGEN:END -->

---

## How It Works

1. **Sub-2-Minute 2-Node HA Watcher ([watcher/lineup_watcher.py](watcher/lineup_watcher.py)):**
   Runs active-active across two independent machines, reading its watch targets directly from [`config/sources.yaml`](config/sources.yaml) on `master`. Polls OpenRouter, MyPriors (`adamholter/priors`), Artificial Analysis, Slopalytics, and curated YouTube RSS feeds every ~90s using `ETag` / `If-Modified-Since`, firing a deduplicated `repository_dispatch` into GitHub Actions the moment a real launch or benchmark update appears.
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

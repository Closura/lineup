<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/header-light.svg" />
  <img alt="Closura Lineup" src="assets/header-light.svg" width="100%" />
</picture>

<p align="center">
  <a href="#current-lineup"><img alt="Channels: master live / accepted verified" src="https://img.shields.io/badge/channels-master%20%7C%20accepted-2f4fb0?style=flat-square" /></a>
  <a href="profiles/lineup.json"><img alt="Lenses: 3" src="https://img.shields.io/badge/lenses-subs%20%7C%20api%20%7C%20free-1a1a1a?style=flat-square" /></a>
  <a href="data/replay-benchmark-2026-12-23.json"><img alt="Replay F1: 0.923" src="https://img.shields.io/badge/replay%203A%20F1-0.923-2e7a3c?style=flat-square" /></a>
  <a href="site/index.html"><img alt="Web Explorer" src="https://img.shields.io/badge/web%20explorer-site%2Findex.html-4a4a46?style=flat-square" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-8a8a80?style=flat-square" /></a>
</p>

**Which AI model to use, at what effort setting, on which provider, for which job.** Updated automatically within minutes of every model launch and empirically backtested against past releases.

`Closura/lineup` is **not a proxy router**. It is a versioned, multi-provider **intent-to-model-profile** registry (JSON + YAML + static explorer). Each role (`@advisor`, `@heavy`, `@daily`, `@small`, `@design`, `@3d`, `@writing`, `@review`, `@finance`, `@sre`) resolves to Pareto-optimal models, exact reasoning/effort keys, context-cliff compaction thresholds, and concrete model IDs across Anthropic, OpenAI/Codex, Google/Antigravity, OpenRouter, OpenCode, xAI, Bedrock, and Vertex.

---

## Two-Branch Contract

| Branch | Channel | Update Mechanism | Recommended Consumer |
| :--- | :--- | :--- | :--- |
| **`master`** *(default)* | **Auto-Recommended (Live)** | Updated automatically by GitHub Actions after deterministic coverage, effort-regression, and schema checks pass. | Anyone wanting the newest picks immediately without waiting on a manual merge. |
| **`accepted`** | **Verified Production** | Updated exclusively via reviewed `master -> accepted` promotion PRs. | Production agent fleets, standing bots, and teams avoiding unreviewed churn or prompt-cache thrash. |

---

## Current Lineup

<!-- LINEUP:AUTOGEN:START -->
> Snapshot `2026-12-23` · Channel `auto-recommended` · Synthesis `3A` · 10 roles · 29 dossiers · Updated `2026-12-24T05:04:17Z`

### Standard Developer Subscriptions (`subs-standard`)

| Role | #1 Pick | Effort | Score | Est. Cost | Time | Caution | Runner-Up | Providers |
| :--- | :--- | :---: | ---: | ---: | ---: | :---: | :--- | :--- |
| `@advisor` | **`claude-opus-5.6`** | `xhigh` | **98.0** | 2.42c | 8.7m | 15 flags | `claude-sonnet-5.6` `high` | anthropic, bedrock, openrouter +1 |
| `@heavy` | **`claude-opus-5.6`** | `high` | **93.9** | 1.58c | 6.0m | 15 flags | `gemini-4-helium` `high` | anthropic, bedrock, openrouter +1 |
| `@daily` | **`gemini-4-helium`** | `high` | **89.7** | $0 | - | clean | - | antigravity, google, openrouter |
| `@small` | **`gemini-4-helium`** | `high` | **87.9** | $0 | - | clean | - | antigravity, google, openrouter |
| `@design` | **`gpt-6.2-astra`** | `medium` | **77.2** | 5.31c | 2.9m | 7 flags | `gpt-6.2-sol` `low` | codex, openai, openrouter |
| `@3d` | **`gpt-6.2-astra`** | `medium` | **91.3** | 5.31c | 2.9m | 7 flags | `claude-opus-5.5` `medium` | codex, openai, openrouter |
| `@writing` | **`claude-opus-5.5`** | `high` | **77.9** | 1.44c | 4.8m | 9 flags | `claude-haiku-5.5` `high` | anthropic, bedrock, openrouter +1 |
| `@review` | **`gpt-6.2-sol`** | `medium` | **76.8** | 2.02c | 3.8m | 2 flags | `claude-opus-5.5` `medium` | codex, openai, openrouter |
| `@finance` | **`gemini-4-helium`** | `high` | **89.2** | $0 | - | clean | - | antigravity, google, openrouter |
| `@sre` | **`gpt-6.2-astra`** | `medium` | **91.6** | 5.31c | 2.9m | 7 flags | `gpt-6.1-sol` `medium` | codex, openai, openrouter |

<details>
<summary><strong>API Pay-As-You-Go</strong> (<code>api-payg</code>)</summary>

| Role | #1 Pick | Effort | Score | Est. Cost | Time | Caution | Runner-Up | Providers |
| :--- | :--- | :---: | ---: | ---: | ---: | :---: | :--- | :--- |
| `@advisor` | **`claude-opus-5.6`** | `xhigh` | **98.0** | $1.86 | 8.7m | 15 flags | `claude-sonnet-5.6` `high` | anthropic, bedrock, openrouter +1 |
| `@heavy` | **`claude-opus-5.6`** | `high` | **93.9** | $1.21 | 6.0m | 15 flags | `claude-sonnet-5.6` `medium` | anthropic, bedrock, openrouter +1 |
| `@daily` | **`gemini-4-neon`** | `low` | **67.9** | 26.06c | 1.5m | 8 flags | `gpt-6.1-terra` `high` | antigravity, google, openrouter +1 |
| `@small` | **`gpt-6.1-terra`** | `medium` | **61.1** | 10.22c | 2.0m | 4 flags | `glm-5.3-flash` `low` | codex, openai, openrouter |
| `@design` | **`claude-fable-5.2`** | `high` | **85.0** | $1.73 | 5.2m | 3 flags | `gpt-6.2-astra` `medium` | anthropic, openrouter |
| `@3d` | **`gpt-6.2-astra`** | `xhigh` | **93.8** | $1.84 | 7.9m | 7 flags | `claude-opus-5.5` `medium` | codex, openai, openrouter |
| `@writing` | **`glm-5.3`** | `high` | **80.2** | 27.72c | 2.1m | clean | `claude-haiku-5.5` `high` | opencode, openrouter |
| `@review` | **`gpt-6.2-astra`** | `medium` | **83.9** | 81.29c | 2.9m | 7 flags | `gpt-6.2-sol` `medium` | codex, openai, openrouter |
| `@finance` | **`claude-opus-5.6`** | `medium` | **80.0** | 92.91c | 4.8m | 15 flags | `claude-opus-5.5` `medium` | anthropic, bedrock, openrouter +1 |
| `@sre` | **`gpt-6.3-astra`** | `medium` | **93.5** | $1.10 | 3.7m | 9 flags | `gpt-6.2-astra` `medium` | codex, openai, openrouter |

</details>

<details>
<summary><strong>Free Tier ($0)</strong> (<code>free-tier</code>)</summary>

| Role | #1 Pick | Effort | Score | Est. Cost | Time | Caution | Runner-Up | Providers |
| :--- | :--- | :---: | ---: | ---: | ---: | :---: | :--- | :--- |
| `@advisor` | **`gemini-4-helium`** | `xhigh` | **87.4** | $0 | - | clean | - | antigravity, google, openrouter |
| `@heavy` | **`gemini-4-helium`** | `high` | **88.1** | $0 | - | clean | - | antigravity, google, openrouter |
| `@daily` | **`gemini-4-helium`** | `high` | **89.7** | $0 | - | clean | - | antigravity, google, openrouter |
| `@small` | **`gemini-4-helium`** | `high` | **87.9** | $0 | - | clean | - | antigravity, google, openrouter |
| `@design` | *(none eligible)* | - | - | - | - | - | - | - |
| `@3d` | *(none eligible)* | - | - | - | - | - | - | - |
| `@writing` | *(none eligible)* | - | - | - | - | - | - | - |
| `@review` | **`deepseek-v4.1-flash-1017`** | `max` | **51.0** | $0 | - | 5 flags | - | deepseek, opencode, openrouter |
| `@finance` | **`gemini-4-helium`** | `high` | **89.2** | $0 | - | clean | - | antigravity, google, openrouter |
| `@sre` | **`deepseek-v4.1-flash-1017`** | `max` | **63.8** | $0 | - | 5 flags | - | deepseek, opencode, openrouter |

</details>

<details>
<summary><strong>Staging Queue</strong> (14 recent releases waiting on benchmark coverage or tool-error gates)</summary>

| Model | Lab | Released | AA Score | Coverage | Status | Gate Notes |
| :--- | :--- | :---: | ---: | ---: | :---: | :--- |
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

</details>

<details>
<summary><strong>Historical Replay Scorecard</strong> (25 point-in-time releases, 20 with cited dossiers, lens <code>subs-standard</code>)</summary>

| Synthesis Mode | F1 | Precision | Recall | TP | FP | TN | FN |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `3A` Deterministic + cited flags | **0.923** | 0.857 | 1.000 | 6 | 1 | 18 | 0 |
| `3B` Bounded +/-3pt nudge + hysteresis | **0.857** | 0.750 | 1.000 | 6 | 2 | 17 | 0 |
| `3C` Blind LLM synthesis | **0.769** | 0.714 | 0.833 | 5 | 2 | 17 | 1 |

</details>

<!-- LINEUP:AUTOGEN:END -->

---

## Architecture

```text
  OpenRouter · MyPriors · Theo (YouTube) · Artificial Analysis · Slopalytics
                                    |
                                    v
              2-Node HA Watcher (ETag / ~45s effective latency)
                                    |
                          workflow_dispatch
                                    v
       GitHub Actions (compile · effort-regression ban · schema check)
              |                                           |
              v                                           v
   master (Auto-Recommended Live)              Static Web Explorer (site/)
              |                                  · Role Lineup & Inspector
        rolling PR                               · Cost / Time Pareto Frontier
              v                                  · 29 Cited Dossiers
   accepted (Verified Production)                · 25-Release Replay Backtest
```

### Design Principles

- **Deterministic Gates First:** Every release must clear minimum benchmark coverage, tool-error ceilings, cost caps per lens, and Pareto filtering. Day-0 launches with thin telemetry land in `staging_candidates` until measured data arrives.
- **Effort-Regression Ban:** Automatically detects and bans overthinking traps where a higher effort tier scores worse than a lower tier (for example, `gemini-4-neon` at `medium`).
- **3-Tier Source Registry ([`config/sources.yaml`](config/sources.yaml)):**
  - `accepted` (weight `1.0`): MyPriors (Adam Holter), OpenRouter catalog, Artificial Analysis, Slopalytics, Theo (`t3.gg`).
  - `provisional` (weight `0.4` to `0.5`): Simon Willison, Matt Pocock, Hacker News launch consensus, SWE-bench, LMArena.
  - `candidate` (weight `0.0`): Community feeds passively monitored with zero influence on `master` until backtest-promoted.
- **Anonymized Historical Replay ([`src/lineup/replay.py`](src/lineup/replay.py)):** Replays past launches point-in-time with brand names stripped during LLM synthesis to score modes `3A`, `3B`, and `3C` against hindsight ground truth.

---

## Web Explorer

The static site in [`site/`](site/) mirrors the dense editorial data aesthetic of [Priors](https://mypriors.com) and [Slopalytics](https://slopalytics.com), built with zero runtime dependencies and light/dark polarity:

- **Lineup:** Interactive role score bars, full matrix, channel switcher (`master` vs `accepted`), lens switcher (`Subs` / `API` / `Free`), and a right-hand role inspector with benchmark weights, context cliffs, and copyable provider IDs.
- **Frontier:** Interactive Cost-vs-Score and Time-vs-Score Pareto scatter plots with log/linear scale, Pareto frontier overlay, effort curves, and live model filters.
- **Dossiers:** Searchable qualitative evidence from Theo, Simon Willison, and Hacker News with sentiment meters and caution flags.
- **Replay & Staging:** Live 25-release backtest breakdown (`3A` vs `3B` vs `3C`) plus the Day-0 quarantine queue and 3-tier source registry.

Run locally with zero build step:

```bash
PYTHONPATH=src python3 -m lineup.cli build-site
python3 -m http.server 8080 -d site
```

---

## Quick Start & Direct Consumption

### Consume the Registry Directly

| Artifact | Live (`master`) | Verified (`accepted`) |
| :--- | :--- | :--- |
| Full multi-lens JSON | [`profiles/lineup.json`](profiles/lineup.json) | `raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.json` |
| Full multi-lens YAML | [`profiles/lineup.yaml`](profiles/lineup.yaml) | `raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.yaml` |
| Subscriptions lens | [`profiles/by-lens/subs-standard.json`](profiles/by-lens/subs-standard.json) | `.../accepted/profiles/by-lens/subs-standard.json` |
| API Pay-As-You-Go lens | [`profiles/by-lens/api-payg.json`](profiles/by-lens/api-payg.json) | `.../accepted/profiles/by-lens/api-payg.json` |
| Free Tier ($0) lens | [`profiles/by-lens/free-tier.json`](profiles/by-lens/free-tier.json) | `.../accepted/profiles/by-lens/free-tier.json` |

### Local CLI

```bash
pip install -r requirements.txt

# Validate configs, JSON schemas, and compiled artifacts
PYTHONPATH=src python3 -m lineup.cli check

# Compile fresh profiles, update README tables, and rebuild site data bundle
PYTHONPATH=src python3 -m lineup.cli compile

# Rebuild only the static site data bundle
PYTHONPATH=src python3 -m lineup.cli build-site

# Run the point-in-time historical replay backtest
PYTHONPATH=src python3 -m lineup.cli replay --modes 3A,3B --limit 25 --verbose

# Run the unit and regression test suite
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

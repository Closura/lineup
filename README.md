<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/wordmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/wordmark-light.svg" />
    <img alt="Lineup by Closura" src="assets/wordmark-light.svg" width="230" />
  </picture>
</p>

<p align="center">
  <strong>The right AI model, effort setting, and provider for every job.</strong><br />
  Auto-updated within minutes of every launch. Empirically backtested. Not a proxy router.
</p>

<p align="center">
  <a href="#current-lineup">Live Lineup</a> &middot;
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#two-branch-contract">Two-Branch Model</a> &middot;
  <a href="#web-explorer">Web Explorer</a> &middot;
  <a href="#architecture">Architecture</a>
</p>

<p align="center">
  <a href="#two-branch-contract"><img alt="Channels: master | accepted" src="https://img.shields.io/badge/channels-master%20%7C%20accepted-2546a8?style=flat-square" /></a>
  <a href="data/replay-benchmark-2026-12-23.json"><img alt="Replay 3A F1: 0.923" src="https://img.shields.io/badge/replay%203A%20F1-0.923-1f6b33?style=flat-square" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-52524c?style=flat-square" /></a>
</p>

<br />

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/preview-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="assets/preview-light.png" />
    <img alt="Closura Lineup web explorer preview" src="assets/preview-light.png" width="100%" />
  </picture>
</p>

<p align="center">
  <sub>Static explorer (<code>site/index.html</code>) &middot; Role frontier scores, Pareto scatter, cited dossiers, and <code>master</code> / <code>accepted</code> diffs.</sub>
</p>

---

## Quick Start

Resolve any role (`@advisor`, `@heavy`, `@orchestrator`, `@daily`, `@small`, `@design`, `@3d`, `@writing`, `@review`, `@finance`, `@sre`) directly from git with zero SDK lock-in:

```bash
# Verified production picks (accepted branch) or live auto-recommended (master branch)
BASE=https://raw.githubusercontent.com/Closura/lineup/accepted
curl -s "$BASE/profiles/by-lens/subs-standard.json" \
  | jq '.roles.heavy.candidates[0] | {model_id, effort, role_score, providers}'
```

```json
{
  "model_id": "claude-opus-5.6",
  "effort": "high",
  "role_score": 93.9,
  "providers": {
    "anthropic": { "model": "claude-opus-5-6", "effort_key": "effort" },
    "bedrock": { "model": "anthropic.claude-opus-5-6-v1:0", "effort_key": "effort" },
    "openrouter": { "model": "anthropic/claude-opus-5.6", "effort_key": "reasoning.effort" },
    "vertex": { "model": "claude-opus-5-6", "effort_key": "effort" }
  }
}
```

## Why Lineup?

- **Intent profiles, not hardcoded model strings.** Map agent roles (`@heavy`, `@review`, `@design`, `@small`) to concrete IDs, exact reasoning/effort keys, and context-cliff compaction thresholds across Anthropic, OpenAI/Codex, Google/Antigravity, OpenRouter, OpenCode, Bedrock, and Vertex.
- **Minutes-not-weeks freshness.** A 2-node HA external watcher polls OpenRouter, MyPriors, and accepted qualitative feeds with ETag (~45s effective latency) and triggers GitHub Actions only when real catalog or benchmark data changes.
- **Two-branch safety (`master` vs `accepted`).** Everyone gets instant Day-0 recommendations on `master`, while production fleets pin `accepted` and only take changes through reviewed `master -> accepted` promotion PRs.
- **Anti-overthinking & Day-0 quarantine gates.** Effort tiers that regress below lower effort settings (such as `gemini-4-neon` at `medium`) are automatically banned. Thin Day-0 releases wait in Staging until benchmark coverage passes 60% and tool errors stay `<= 1.5%`.
- **Failure-mode triage (`intrinsic` vs `mitigable`).** Every benchmark or dossier failure mode in [`config/failure-modes.yaml`](config/failure-modes.yaml) records root cause, whether it is intrinsic (`switch_model`) or mitigable in harness/prompt/routing, concrete guardrails, and whether mitigating is worth the cost.
- **Empirically backtested via blind historical replay.** Past launches are replayed point-in-time with model brand names stripped during LLM synthesis (`3A` deterministic + cited flags leads at **0.923 F1** across 25 releases).

---

## Current Lineup

<!-- LINEUP:AUTOGEN:START -->
> Snapshot `2026-12-24` · Channel `auto-recommended` · Synthesis `3A` · 11 roles · 29 dossiers

### Standard Developer Subscriptions (`subs-standard`)

| Role | #1 Pick | Effort | Score | Cost / Time | Runner-Up |
| :--- | :--- | :---: | ---: | ---: | :--- |
| `@advisor` | **`claude-opus-5.6`** | `xhigh` | **98.1** | 3.10c · 8.4m | `gpt-6.2-astra` `xhigh` |
| `@heavy` | **`claude-opus-5.6`** | `high` | **93.7** | 2.07c · 6.0m | `gemini-4-neon` `high` |
| `@orchestrator` | **`gemini-4-neon`** | `xhigh` | **85.8** | 5.31c · 7.4m | `opus-5.6` `high` |
| `@daily` | **`gemini-4-helium`** | `high` | **89.7** | 0.76c · 3.2m | `gemini-4-neon` `low` |
| `@small` | **`glm-5.3`** | `high` | **55.3** | $0 · 2.1m | `haiku-5.5` `high` |
| `@design` | **`gpt-6.3-astra`** | `medium` | **96.1** | 2.06c · 3.6m | `opus-5.5` `medium` |
| `@3d` | **`gpt-6.3-astra`** | `medium` | **95.6** | 2.06c · 3.6m | `gpt-6.2-sol` `low` |
| `@writing` | **`gemini-4-helium`** | `xhigh` | **90.5** | 1.10c · 4.1m | `gpt-6.3-astra` `medium` |
| `@review` | **`gpt-6.2-astra`** | `medium` | **84.6** | 4.26c · 2.9m | `gpt-6.2-sol` `medium` |
| `@finance` | **`gemini-4-neon`** | `high` | **95.7** | 2.40c · 5.2m | `gemini-4-helium` `xhigh` |
| `@sre` | **`gpt-6.3-astra`** | `medium` | **95.3** | 2.06c · 3.6m | `gpt-6.1-sol` `medium` |

<details>
<summary><strong>API Pay-As-You-Go</strong> (<code>api-payg</code>)</summary>

| Role | #1 Pick | Effort | Score | Cost / Time | Runner-Up |
| :--- | :--- | :---: | ---: | ---: | :--- |
| `@advisor` | **`claude-opus-5.6`** | `xhigh` | **98.1** | $1.78 · 8.4m | `gpt-6.2-astra` `xhigh` |
| `@heavy` | **`claude-opus-5.6`** | `high` | **93.7** | $1.19 · 6.0m | `gemini-4-neon` `high` |
| `@orchestrator` | **`claude-opus-5.6`** | `high` | **85.2** | $1.19 · 6.0m | `gpt-6.3-astra` `high` |
| `@daily` | **`gemini-4-helium`** | `high` | **89.7** | 39.50c · 3.2m | `gemini-4-neon` `low` |
| `@small` | **`gpt-6.1-terra`** | `medium` | **61.1** | 10.25c · 2.0m | `glm-5.3-flash` `low` |
| `@design` | **`gpt-6.3-astra`** | `medium` | **96.1** | $1.08 · 3.6m | `fable-5.2` `high` |
| `@3d` | **`gpt-6.3-astra`** | `medium` | **95.6** | $1.08 · 3.6m | `gpt-6.2-astra` `medium` |
| `@writing` | **`gemini-4-helium`** | `xhigh` | **90.5** | 57.20c · 4.1m | `gpt-6.3-astra` `medium` |
| `@review` | **`gpt-6.2-astra`** | `medium` | **84.6** | 75.42c · 2.9m | `gpt-6.2-sol` `medium` |
| `@finance` | **`gemini-4-neon`** | `high` | **95.7** | $1.25 · 5.2m | `gemini-4-helium` `xhigh` |
| `@sre` | **`gpt-6.3-astra`** | `medium` | **95.3** | $1.08 · 3.6m | `gpt-6.2-astra` `medium` |

</details>

<details>
<summary><strong>Free Tier ($0)</strong> (<code>free-tier</code>)</summary>

| Role | #1 Pick | Effort | Score | Cost / Time | Runner-Up |
| :--- | :--- | :---: | ---: | ---: | :--- |
| `@advisor` | **`gemini-4-helium`** | `xhigh` | **87.4** | $0 · 4.1m | `kimi-k3.2-flash` `max` |
| `@heavy` | **`gemini-4-helium`** | `xhigh` | **90.8** | $0 · 4.1m | `kimi-k3.2-flash` `max` |
| `@orchestrator` | **`glm-5.3`** | `low` | **37.5** | $0 · 4.1m | `glm-5.3` `medium` |
| `@daily` | **`gemini-4-helium`** | `high` | **89.7** | $0 · 3.2m | `kimi-k3.2-flash` `max` |
| `@small` | **`gemini-4-helium`** | `high` | **87.9** | $0 · 3.2m | `kimi-k3.2-flash` `max` |
| `@design` | **`glm-5.3`** | `low` | **52.8** | $0 · 4.1m | `glm-5.3` `medium` |
| `@3d` | *(none eligible)* | - | - | - | - |
| `@writing` | **`gemini-4-helium`** | `xhigh` | **90.5** | $0 · 4.1m | `glm-5.3` `high` |
| `@review` | **`glm-5.3`** | `high` | **54.0** | $0 · 2.1m | - |
| `@finance` | **`gemini-4-helium`** | `xhigh` | **91.5** | $0 · 4.1m | `kimi-k3.2-flash` `max` |
| `@sre` | **`glm-5.3`** | `low` | **51.4** | $0 · 4.1m | - |

</details>

<details>
<summary><strong>Staging Queue</strong> (14 recent releases held below 60% coverage or tool-error gate)</summary>

| Model | Lab | Coverage | Status | Gate Notes |
| :--- | :--- | ---: | :---: | :--- |
| `gemini-4` | Google | 78% | `quarantined` | tool_error 2.60% > 1.5% |
| `aa-muse-wonder-full` | Meta | 35% | `quarantined` | coverage 35.1% < 60%; tool_error unmeasured |
| `minimax-m4` | MiniMax | 43% | `quarantined` | coverage 43.2% < 60% |
| `glm-5.4` | Zhipu | 51% | `quarantined` | coverage 51.4% < 60% |
| `mistral-5-flash` | Mistral | 40% | `quarantined` | coverage 40.5% < 60% |
| `aa-amazon-ergo` | Amazon | 46% | `quarantined` | coverage 45.9% < 60%; tool_error unmeasured |
| `mistral-5-nano` | Mistral | 35% | `quarantined` | coverage 35.1% < 60%; tool_error 1.51% > 1.5% |
| `aa-muse-glimmer-1-5` | Meta | 30% | `quarantined` | coverage 29.7% < 60% |
| `ling-3.1-flash` | Ant Group | 22% | `quarantined` | coverage 21.6% < 60%; tool_error unmeasured |
| `ling-3.2-flash` | Ant Group | 24% | `quarantined` | coverage 24.3% < 60%; tool_error unmeasured |
| `minimax-m3.1` | MiniMax | 49% | `quarantined` | coverage 48.6% < 60%; tool_error 3.80% > 1.5% |
| `ernie-5.5-flash` | Baidu | 24% | `quarantined` | coverage 24.3% < 60%; tool_error unmeasured |

</details>

<details>
<summary><strong>Historical Replay Scorecard</strong> (25 point-in-time releases, 20 with cited dossiers, lens <code>subs-standard</code>)</summary>

| Synthesis Mode | F1 | Precision | Recall | TP / FP | TN / FN |
| :--- | ---: | ---: | ---: | :---: | :---: |
| `3A` Deterministic + cited flags | **0.923** | 0.857 | 1.000 | 6 / 1 | 18 / 0 |
| `3B` Bounded +/-3pt nudge + hysteresis | **0.857** | 0.750 | 1.000 | 6 / 2 | 17 / 0 |
| `3C` Blind LLM synthesis | **0.769** | 0.714 | 0.833 | 5 / 2 | 17 / 1 |

</details>

<!-- LINEUP:AUTOGEN:END -->

---

## Two-Branch Contract

| Branch | Channel | Guarantee |
| :--- | :--- | :--- |
| **`master`** *(default)* | **Auto-Recommended (Live)** | Auto-updated by GitHub Actions after coverage, effort-regression, and schema checks pass. Instant visibility without waiting on a manual merge. |
| **`accepted`** | **Verified Production** | Updated exclusively via reviewed `master -> accepted` promotion PRs. Pin this in production fleets to avoid unreviewed churn or prompt-cache thrash. |

---

## Architecture

```mermaid
flowchart LR
  S["Sources<br/>OpenRouter · MyPriors · AA<br/>Slopalytics · Theo (t3.gg)"]
  W["2-Node HA Watcher<br/>Staggered ETag (~45s)"]
  G["GitHub Actions<br/>Compile · Effort Guard<br/>60% Coverage · Schema Check"]
  M["master<br/>Auto-Recommended Live"]
  E["Web Explorer (site/)<br/>Lineup · Frontier · Dossiers · Replay"]
  A["accepted<br/>Verified Production"]

  S --> W -->|repository_dispatch| G
  G --> M
  G --> E
  M -->|rolling promotion PR| A
```

### 3-Tier Source Registry ([`config/sources.yaml`](config/sources.yaml))

- **`accepted` (`1.0x`, triggers dispatch):** MyPriors (Adam Holter), OpenRouter catalog, Artificial Analysis, Slopalytics, Theo (`t3.gg`).
- **`provisional` (`0.4x - 0.5x`, cited only):** Simon Willison, Matt Pocock, Hacker News launch consensus, SWE-bench, LMArena.
- **`candidate` (`0.0x`, passive watch):** Community feeds monitored with zero influence on `master` until backtest-promoted.

---

## Web Explorer

The static web explorer in [`site/`](site/) combines the warm editorial data craft of [MyPriors](https://mypriors.com) and the matte dark Pareto scatter analysis of [Slopalytics](https://slopalytics.com), with zero runtime dependencies and instant light/dark polarity:

- **Lineup Studio:** Interactive role frontier chart, candidate ladder, channel diff switcher (`master` vs `accepted`), lens switcher (`Subs` / `API` / `Free`), and a sticky role inspector with provider maps, JSON copy, context-cliff meters, and benchmark weights.
- **Frontier:** Cost-vs-score and time-vs-score Pareto scatter plots with a dedicated `$0 free` gutter break, live hover crosshairs, hover isolation, and effort filters.
- **Dossiers, Replay & Staging:** Searchable reviews across 29 models, the 25-release blind replay scorecard (`3A` vs `3B` vs `3C`), and live 60% coverage gate progress bars.

Run locally with zero build step:

```bash
PYTHONPATH=src python3 -m lineup.cli build-site
python3 -m http.server 8080 -d site
```

---

## Direct Consumption & CLI

### Versioned Registry Files

| Artifact | Live (`master`) | Verified (`accepted`) |
| :--- | :--- | :--- |
| Full multi-lens manifest | [JSON](profiles/lineup.json) · [YAML](profiles/lineup.yaml) | [accepted JSON](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.json) · [YAML](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.yaml) |
| Standard Subscriptions (`subs-standard`) | [subs-standard.json](profiles/by-lens/subs-standard.json) | [accepted subs-standard.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json) |
| API Pay-As-You-Go (`api-payg`) | [api-payg.json](profiles/by-lens/api-payg.json) | [accepted api-payg.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/api-payg.json) |
| Free Tier (`free-tier`) | [free-tier.json](profiles/by-lens/free-tier.json) | [accepted free-tier.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/free-tier.json) |

### Local CLI

```bash
pip install -r requirements.txt

# Validate configs, schemas, and compiled artifacts
PYTHONPATH=src python3 -m lineup.cli check

# Recompile profiles, README tables, and static site data
PYTHONPATH=src python3 -m lineup.cli compile

# Rebuild only the static site data bundle
PYTHONPATH=src python3 -m lineup.cli build-site

# Run point-in-time historical replay backtest
PYTHONPATH=src python3 -m lineup.cli replay --modes 3A,3B --limit 25

# Estimate token/USD budget or run Day-1 Fixed-Worker Orchestration Eval
PYTHONPATH=src python3 -m lineup.cli eval-orch --estimate
PYTHONPATH=src python3 -m lineup.cli eval-orch --dry-run

# Run the unit and regression test suite
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

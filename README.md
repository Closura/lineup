<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/wordmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/wordmark-light.svg" />
    <img alt="Lineup by Closura" src="assets/wordmark-light.svg" width="230" />
  </picture>
</p>

<p align="center">
  Compare AI models by role, budget and speed. Get the provider ID and reasoning setting for each pick.
</p>

<p align="center">
  <a href="https://closura.github.io/lineup/">Explore roles</a> &middot;
  <a href="#quick-start">Quick start</a> &middot;
  <a href="profiles/lineup.json">JSON</a> &middot;
  <a href="profiles/lineup.yaml">YAML</a> &middot;
  <a href="#how-it-works">Scoring</a>
</p>

## Current Lineup

<!-- LINEUP:AUTOGEN:START -->
> Snapshot `2026-12-29` · Channel `auto-recommended` · 22 roles · 5 lenses · 29 dossiers

**Core** `@advisor`, `@heavy`, `@orchestrator`, `@daily`, `@small`

**Specialists** `@lawyer`, `@physicist`, `@mathematician`, `@design`, `@design-creative`, `@design-web`, `@design-product`, `@design-reproduction`, `@design-motion`, `@design-slides`, `@design-vector`, `@3d`, `@writing`, `@review`, `@finance`, `@sre`, `@vision`

### Standard Developer Subscriptions (`subs-standard`)

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-subs-standard-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-subs-standard-light.svg" />
    <img alt="Standard Developer Subscriptions Lineup Leaderboard" src="assets/table-subs-standard-light.svg" width="100%" />
  </picture>
</p>
<p align="right"><sub><a href="profiles/by-lens/subs-standard.json">Raw JSON (master)</a> &middot; <a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json">Pinned JSON (accepted)</a> &middot; <a href="profiles/lineup.yaml">Full YAML</a></sub></p>

<details>
<summary><strong>Unlimited (Cost & Time Blind)</strong> (<code>unlimited</code>)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-unlimited-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-unlimited-light.svg" />
    <img alt="Unlimited (Cost &amp; Time Blind) Lineup Leaderboard" src="assets/table-unlimited-light.svg" width="100%" />
  </picture>
</p>
<p align="right"><sub><a href="profiles/by-lens/unlimited.json">Raw JSON (master)</a> &middot; <a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/unlimited.json">Pinned JSON (accepted)</a> &middot; <a href="profiles/lineup.yaml">Full YAML</a></sub></p>

</details>

<details>
<summary><strong>Fast (Low Latency)</strong> (<code>fast</code>)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-fast-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-fast-light.svg" />
    <img alt="Fast (Low Latency) Lineup Leaderboard" src="assets/table-fast-light.svg" width="100%" />
  </picture>
</p>
<p align="right"><sub><a href="profiles/by-lens/fast.json">Raw JSON (master)</a> &middot; <a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/fast.json">Pinned JSON (accepted)</a> &middot; <a href="profiles/lineup.yaml">Full YAML</a></sub></p>

</details>

<details>
<summary><strong>API Pay-As-You-Go</strong> (<code>api-payg</code>)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-api-payg-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-api-payg-light.svg" />
    <img alt="API Pay-As-You-Go Lineup Leaderboard" src="assets/table-api-payg-light.svg" width="100%" />
  </picture>
</p>
<p align="right"><sub><a href="profiles/by-lens/api-payg.json">Raw JSON (master)</a> &middot; <a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/api-payg.json">Pinned JSON (accepted)</a> &middot; <a href="profiles/lineup.yaml">Full YAML</a></sub></p>

</details>

<details>
<summary><strong>Free Tier ($0)</strong> (<code>free-tier</code>)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-free-tier-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-free-tier-light.svg" />
    <img alt="Free Tier ($0) Lineup Leaderboard" src="assets/table-free-tier-light.svg" width="100%" />
  </picture>
</p>
<p align="right"><sub><a href="profiles/by-lens/free-tier.json">Raw JSON (master)</a> &middot; <a href="https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/free-tier.json">Pinned JSON (accepted)</a> &middot; <a href="profiles/lineup.yaml">Full YAML</a></sub></p>

</details>

<details>
<summary><strong>Analyst Notes</strong> (why #1 won, practical catches, and when to switch)</summary>

- **`@advisor`:** Run claude-opus-5.6@xhigh if you want the strongest advisor pass for hard reasoning and architecture without paying gpt-6.2-astra@xhigh money. You get better benchmark headroom at 2.79c per turn, but watch refusals and long-context decay.
- **`@heavy`:** Run claude-opus-5.6@high if you want the strongest heavy coding loop and can tolerate occasional bad refusals. It costs 1.92c per turn, beats gemini-4-neon@high on core coding ranks, and is close enough on speed.
- **`@orchestrator`:** Run claude-opus-5.6@high if you want the best orchestrator balance for delegation, memory, and steerability at 1.92c/turn. You get faster turns than gemini-4-neon@xhigh and much lower cost than the other named options, but you will feel the refusal quirks.
- **`@daily`:** Run gemini-4-helium@high if you want the least babysitting in daily coding and tool loops; you pay 0.83c per turn for much stronger hallucination control than claude-sonnet-5.6@low at 0.59c or gemini-4-neon@low at 0.51c.
- **`@design`:** Run gpt-6.3-astra@medium if design quality is the job, not token thrift. It is meaningfully ahead on clutter cleanup and still fast enough, but you pay 2.20c per turn versus 1.37c for claude-opus-5.5@medium and 0.84c for gpt-6.2-sol@low.
- **`@vision`:** Run gpt-6.3-astra@high if image-heavy QA, PDFs, and charts are the job; it wins by a real margin there, but you pay 4.70c/turn and live with weaker coherence checks than claude-opus-5.6@high.

</details>

<details>
<summary><strong>Staging Queue</strong> (16 recent releases held below 60% coverage or tool-error gate)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/table-staging-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/table-staging-light.svg" />
    <img alt="Staging Queue Quarantine Table" src="assets/table-staging-light.svg" width="100%" />
  </picture>
</p>

</details>

<details>
<summary><strong>Historical Replay Scorecard</strong> (25 release-date slices, 20 with cited dossiers, lens <code>subs-standard</code>)</summary>

| Synthesis Mode | F1 | Precision | Recall | TP / FP | TN / FN |
| :--- | ---: | ---: | ---: | :---: | :---: |
| `3A` Deterministic + cited flags | **0.923** | 0.857 | 1.000 | 6 / 1 | 18 / 0 |
| `3B` Bounded +/-3pt nudge + hysteresis | **0.857** | 0.750 | 1.000 | 6 / 2 | 17 / 0 |
| `3C` Blind LLM synthesis | **0.769** | 0.714 | 0.833 | 5 / 2 | 17 / 1 |

</details>

<!-- LINEUP:AUTOGEN:END -->

---

## Quick Start

Pick a lens for your subscription, API budget or time limit. Use `master` for automatic updates and `accepted` for reviewed picks. A new role can be missing on `accepted` until the next promotion. An empty `candidates` list means there is no pick for that lens.

For example, read the top legal research model from the local checkout. Substitute `physicist` for simulations or `mathematician` for proof work.

```bash
jq '.roles.lawyer.candidates[0] | if . then {model_id, effort, coverage_pct} else null end' profiles/by-lens/subs-standard.json
```

Lineup ranks models for specific tasks. Have a lawyer check legal citations and conclusions before relying on them.

### TypeScript / JavaScript

```ts
const url =
  "https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json";

const { roles, models } = await fetch(url).then((r) => r.json());
const pick = roles.physicist?.candidates[0];
if (pick) {
  console.log(pick.providers, pick.effort, models[pick.model_id].context.auto_compact_at);
}
```

### Python

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json"
data = json.load(urllib.request.urlopen(url))

picks = data["roles"].get("lawyer", {}).get("candidates", [])
if picks:
    print(picks[0]["providers"], picks[0]["effort"])
```

### Coding Agents (`CLAUDE.md` / `AGENTS.md`)

```markdown
Fetch https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json
Look up roles.<name> without the @ prefix. If the role or its first candidate
is missing, stop. Otherwise use candidates[0].
Use providers.<provider>.model + effort_key, and compact context
before models[model_id].context.auto_compact_at.
```

## How It Works

[Role weights](config/roles.yaml) determine which benchmarks count. The compiler checks tool errors, effort regressions and the [limits for each lens](config/lenses.yaml). A **held** pick kept first place because the challenger fell short of the score or cost improvement required to switch. The gap compares the pick's score with the runner-up's.

**Direct** results measure the listed effort. **Inferred** results come from another effort or a benchmark that omitted effort. For example, a Mathematician pick with 0% direct and 65% inferred coverage has no measurements at the listed effort. Those percentages describe benchmark weight. A percentile rank of 100 means the variant placed first.

In the profiles, `coverage_pct` combines `direct_coverage_pct` and `inferred_coverage_pct`. `inferred_from` lists the source effort for each borrowed benchmark, or `unknown` when the board omitted it. Role eligibility requires 50% combined coverage. New-model staging has a separate 60% threshold.

`@lawyer` uses legal research, document tasks, legal reasoning and factual recall. `@physicist` uses FrontierPhysics, CritPt v2 and scientific computing tasks. `@mathematician` uses ProofBench and FrontierMath. These tests affect the role rankings only. They do not change the general coverage threshold for new models.

GitHub Actions updates `master`. Maintainers review a promotion pull request before `accepted` changes. The [failure notes](config/failure-modes.yaml) distinguish model limitations from issues you can address in a prompt or harness.

### 3-Tier Source Registry ([`config/sources.yaml`](config/sources.yaml))

- **`accepted` (`1.0x`):** MyPriors (Adam Holter), OpenRouter catalog, Artificial Analysis, Slopalytics, Theo (`t3.gg`).
- **`provisional` (`0.4x - 0.5x`, cited only):** Simon Willison, Matt Pocock, Hacker News launch consensus, SWE-bench, LMArena.
- **`candidate` (`0.0x`, passive watch):** Community feeds and experimental boards carry zero ranking weight until backtest promotion.

### Design profiles

Use `design` for general work. The specialist roles are `design-creative`, `design-web`,
`design-product`, `design-reproduction`, `design-motion`, `design-slides` and `design-vector`.
Check for an empty `candidates` array before routing. SVG remains in replay while its source
awaits validation. Each role inherits the general design cost, latency and tool-error limits.

`design_workflow` gives optional landing-page guidance for general, creative and web picks.
An empty `recommended_skills` list means use the brief and assets without an extra skill.
Missing guidance means the exact model lacks a recommendation. WhichAI samples count
renders across workflows for one brief. Labels were visible and attempts can be correlated.
The workflow's effort may differ from the lens pick. Unreported settings are null and
unversioned skills have no verified revision. `configuration_coverage_pct` counts only
direct weight whose scored observation explicitly records the matching `configuration.harness`
and `configuration.skills` (including version pins or an explicit empty list) at the workflow
effort. Zero means no verified match. Null means no workflow applies.

Run `lineup design-replay` for a read-only sensitivity check. Repeat `--snapshot PATH`
to compare dated Priors archives. [Candidate inputs](config/design-replay.yaml) are
partial, dated extracts from the [source registry](config/sources.yaml). Arena WebDev
and DesignArena are separate boards. Replay ranks only mapped versions, keeps unknown
effort inferred and skips snapshots predating the extracts. Kimi K3.1 Pro remains
separate from Kimi K3.1. Its exploratory workflow was frontend-design at high in
OpenCode across a 15-render comparison. The replay reports shared model counts and
correlations between percentile ranks. Repeated snapshots using the same extract cannot
establish independent predictive lift.

Use the [offline blind evaluation](docs/design-eval.md) for matched comparisons across
ten briefs and four workflows. Keep all study inputs, keys, ballots and reports outside
this checkout.

---

## Web Explorer

Open [the explorer](https://closura.github.io/lineup/) or open `site/index.html` directly. Filter by role or model, then select a row to see scores, coverage, provider IDs and code examples. Use Frontier to compare cost and speed. Dossiers link to reviews, Replay shows past release decisions and Staging lists models under evaluation.

Rebuild the site data from local profiles with `PYTHONPATH=src python3 -m lineup.cli build-site`.

## Direct Consumption & CLI

### Versioned Registry Files

| Artifact | Live (`master`) | Verified (`accepted`) |
| :--- | :--- | :--- |
| Full multi-lens manifest | [JSON](profiles/lineup.json) · [YAML](profiles/lineup.yaml) | [accepted JSON](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.json) · [YAML](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/lineup.yaml) |
| Standard Subscriptions (`subs-standard`) | [subs-standard.json](profiles/by-lens/subs-standard.json) | [accepted subs-standard.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/subs-standard.json) |
| Unlimited Cost & Time Blind (`unlimited`) | [unlimited.json](profiles/by-lens/unlimited.json) | [accepted unlimited.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/unlimited.json) |
| Fast Low-Latency (`fast`) | [fast.json](profiles/by-lens/fast.json) | [accepted fast.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/fast.json) |
| API Pay-As-You-Go (`api-payg`) | [api-payg.json](profiles/by-lens/api-payg.json) | [accepted api-payg.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/api-payg.json) |
| Free Tier (`free-tier`) | [free-tier.json](profiles/by-lens/free-tier.json) | [accepted free-tier.json](https://raw.githubusercontent.com/Closura/lineup/accepted/profiles/by-lens/free-tier.json) |

### Local CLI

```bash
pip install -r requirements.txt

# Validate configs, schemas, and compiled artifacts
PYTHONPATH=src python3 -m lineup.cli check

# Recompile profiles, SVG tables, README, and static site data
PYTHONPATH=src python3 -m lineup.cli compile

# Refresh uncached LLM analyst notes (requires LINEUP_LLM_BASE_URL + LINEUP_LLM_MODEL)
PYTHONPATH=src python3 -m lineup.cli compile --llm-interpret

# Run point-in-time historical replay backtest
PYTHONPATH=src python3 -m lineup.cli replay --modes 3A,3B --limit 25

# Run unit and regression tests
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

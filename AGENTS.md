# AGENTS.md: Closura/lineup

## Repository Purpose

`Closura/lineup` is the canonical, multi-provider **intent-to-model-profile** registry: which AI models (and exact effort/reasoning settings, context-cliff budgets, failure-mode triage, grounded interpretations, and provider model IDs) to use for each role (`advisor`, `heavy`, `orchestrator`, `daily`, `small`, `design`, `3d`, `writing`, `review`, `finance`, `sre`, `vision`) across five public lenses (`subs-standard`, `unlimited`, `fast`, `api-payg`, `free-tier`).

It is **not** a proxy router or gateway. Downstream harnesses, editors, and private overlays consume compiled YAML/JSON manifests from this repository.

## Branch Contract

- **`master` (default branch, Auto-Recommended Live):** Updated automatically by the trusted `update-lineup.yml` workflow whenever the external HA watcher detects a new model release or material benchmark/source update. Automated bot commits may touch only `profiles/`, `dossiers/`, `site/data/`, `assets/`, and generated blocks in `README.md`.
- **`accepted` (Verified Production Picks):** Updated **only** via PR from `master` -> `accepted` reviewed and merged by repository maintainers. Never commit divergent manual edits directly to `accepted`; keep `accepted` a clean fast-forward promotion branch so promotion PRs never conflict. Any public pins/bans belong in `config/overrides.yaml` on `master`.

## Security & Public-Repo Boundaries

- Never commit internal infrastructure URLs, private account emails, internal subscription seat counts, API keys, or private customer evals here. Private downstream overlays belong in separate private repositories.
- Public PR checks (`ci.yml`) MUST run on GitHub-hosted `ubuntu-latest`, never on self-hosted runners.
- Only trusted events (`workflow_dispatch`, `repository_dispatch`, `schedule`, protected-branch push) may write to `master` or open promotion PRs.

## Verification Commands

```bash
PYTHONPATH=src python3 -m lineup.cli check
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m lineup.cli compile --dry-run
```

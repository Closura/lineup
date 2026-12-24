## Summary

<!-- Briefly describe what changed and why. -->

## Type of Change

- [ ] Role mix or benchmark weight update (`config/roles.yaml`)
- [ ] Model registry / provider mapping update (`config/models.yaml`)
- [ ] Source nomination or promotion (`config/sources.yaml`)
- [ ] Failure-mode triage update (`config/failure-modes.yaml`)
- [ ] Compiler / eval / site / watcher change (`src/`, `site/`, `watcher/`)
- [ ] Promotion PR (`master` -> `accepted`)

## Verification

- [ ] `PYTHONPATH=src python3 -m lineup.cli check` passes
- [ ] `PYTHONPATH=src python3 -m unittest discover -s tests -v` passes
- [ ] No private URLs, API keys, hostnames, or internal emails included
- [ ] If UI changed: verified `site/index.html` in light & dark mode with zero console errors

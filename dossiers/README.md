# Qualitative Intelligence Dossiers

Each `<model_id>.yaml` file stores cited, timestamped qualitative observations gathered from [`config/sources.yaml`](../config/sources.yaml) (`accepted` and `provisional` tiers — `candidate` sources are logged for shadow backtesting only and receive `0.0` weight).

```yaml
model_id: example-model-1
evidence:
  - source_id: theo-t3gg
    tier: accepted
    published_at: "2026-12-20"
    url: "https://www.youtube.com/watch?v=..."
    sentiment: 0.6
    summary: "Strong frontend taste and clean refactors; occasional verbosity on trivial edits."
    caution_flags: []
```

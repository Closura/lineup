# Blind design review

`lineup eval-design` organizes finished work for human review. It runs offline,
makes no model calls and never feeds scores into compilation, the site or
generated profiles. Keep the entire study in a private directory outside the
checkout, including source files, skills, ballots, keys and reports. Commands
below assume an installed `lineup`. From a checkout, substitute
`PYTHONPATH=src python3 -m lineup.cli` for `lineup`.

## 1. Choose the comparisons

```sh
study="$HOME/design-study"
mkdir -m 700 "$study"
lineup eval-design catalog
```

The catalog prints ten briefs, the four workflows and the scoring questions.
Pick the briefs before collecting results. For a full study, run every
configuration on each brief at least twice. For a pilot, use a smaller matched
set. Keep the reference assets, copy, pilot data, tool budget, revision count,
capture sizes and export format fixed across candidates. Supply the same
checkout and screenshot references separately to reviewers for the redesign
and screenshot-to-code briefs.

Run the chosen harness independently. Record its version and the exact model
and effort settings. Use a clean session for each attempt. Record actual
wall-clock seconds and USD cost, including retries. Use zero for a known zero
marginal cost. The CLI cannot verify how the harness used a skill or measure
missing costs.

| Workflow | Run inputs |
| --- | --- |
| `plain` | Shared brief and assets. Omit both skill fields. |
| `frontend-design` | Set `skill` to the local Anthropic frontend-design skill file. |
| `taste` | Set `skill` to the local Taste file and `skill_sha256` to the lowercase SHA-256 recorded before generation. |
| `private` | Set `skill` to the private local skill file. |

Use `sha256sum "$study/skills/taste/SKILL.md"` to record a Taste pin. Other
skills also accept a pin. Packing verifies supplied pins and records the
file digest in the private key. If a skill uses companion files, freeze those
separately or supply a single archive covering the revision. The CLI never
executes a skill or copies it into the review folder.

## 2. Prepare the pack

Create `$study/runs.json` with one row per completed run. The following
illustrative rows require your own artifacts, settings and measurements.
Paths in the JSON are absolute or relative to the runs file.

```json
[
  {
    "brief": "dashboard", "model": "example-model", "effort": "high",
    "harness": "editor-1.0", "workflow": "plain",
    "artifact": "renders/first.png", "cost_usd": 0.08, "latency_s": 41
  },
  {
    "brief": "dashboard", "model": "example-model", "effort": "high",
    "harness": "editor-1.0", "workflow": "private",
    "skill": "skills/local/SKILL.md", "artifact": "renders/second.png",
    "cost_usd": 0.09, "latency_s": 46
  }
]
```

Use one rendered file per run. For multiple screens use a contact sheet,
multipage PDF or recording. Supported exports are PNG, JPEG, WebP, GIF, PDF,
MP4 and WebM. Inspect exports for author metadata, links, watermarks, visible
model names and private information **before packing**. The CLI checks file
signatures and copies bytes unchanged. It cannot sanitize or validate the
rendering. Review only trusted files. Check source code and live interaction
separately when a render cannot establish functionality.

```sh
lineup eval-design pack --runs "$study/runs.json" --out "$study/round-1"
```

The output directory must be new and its parent must exist. Each pack uses
a fresh shuffle and random IDs. Inspect and distribute only `round-1/review/`
to authorized reviewers. It contains the exports, `instructions.json` mapping
IDs to briefs and filenames, and a blank `ballot.json`. Keep `round-1/key.json`
private. It maps IDs to configurations, measurements and file checksums.

## 3. Collect independent ballots and score

Each reviewer fills a separate copy of `ballot.json` with a unique `reviewer`
label and one integer from 1 to 5 for every rubric item on every submission.
Under `preferred`, enter one anonymous ID for each brief or leave `null` to
abstain. Return completed ballots privately. Use the same pack for all
reviewers in a round. Freeze ballots before revealing the key.

```sh
lineup eval-design report --pack "$study/round-1" \
  --ballots "$study/reviewer-a.json" "$study/reviewer-b.json"
```

The command checks packed file hashes and ballots, then writes a private
`round-1/report.json`. It refuses to overwrite an existing report. Archive
that file first if correcting ballots.

Results group by model, effort, harness, workflow and skill digest. Check
`balanced` and `brief_counts` before comparing configurations. A false flag
means some configurations have different coverage or repeat counts.

- `mean_score` weights rubric items and briefs equally. Each rubric mean
  averages reviewer scores and runs within a brief before averaging briefs.
- `repeat_sd` averages within-brief population standard deviations of run
  scores across repeated briefs. Lower means more consistent. A `null` value
  means no brief was repeated for this configuration.
- `cost_usd_total`, `cost_usd_mean` and `latency_s_mean` count each run once.
- `preferences` lists each reviewer's winning briefs for this configuration.
  `preference_count` counts those votes. Abstentions add no votes.

Treat results as evidence for these briefs and reviewers. Inspect individual
submissions and disagreements before making a recommendation.

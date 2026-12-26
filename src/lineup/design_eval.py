"""Offline blind review of externally produced design artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import secrets
import shutil
import statistics
import sys
from collections import defaultdict
from pathlib import Path


BRIEFS = {
    "applied-ai": "Build a homepage for an AI invoice checker. Show a flagged duplicate, "
                  "a human approval step and a demo CTA at desktop and phone widths.",
    "service-business": "Design a local plumbing service page. Separate emergency calls from "
                        "scheduled jobs and show coverage, hours and a booking confirmation.",
    "premium-consumer": "Sell a premium travel bag. Show materials, scale, two color choices, "
                        "price, shipping and the add-to-bag state.",
    "dashboard": "Design an operations dashboard for late shipments. Show a seven-day trend, "
                 "a filterable queue, one exception detail and an empty state.",
    "mobile": "Design a phone flow for rescheduling a visit. Show selection, a slot conflict, "
              "recovery and confirmation at 390px width.",
    "redesign": "Redesign the supplied checkout. Preserve copy, totals and fields, clarify "
                "delivery choices and show validation at desktop and phone widths.",
    "deck": "Create six 16:9 slides for a repair network pilot. Present problem, workflow, "
            "pilot data, economics, risks and the decision requested.",
    "proposal-pdf": "Produce a two-page A4 proposal PDF for a four-week site redesign. Include "
                    "scope, exclusions, milestones, itemized fees and acceptance.",
    "launch-motion": "Make a silent 12-second 16:9 launch clip for a note organizer. Show "
                     "capture, grouping and retrieval. End on a readable CTA.",
    "screenshot-to-code": "Implement the supplied reference as responsive code. Capture the "
                          "render at the reference width and 390px, including the open menu.",
}
WORKFLOWS = {
    "plain": "Brief and shared assets only.",
    "frontend-design": "Anthropic frontend-design skill.",
    "taste": "Taste skill pinned to the supplied SHA-256.",
    "private": "Locally supplied private design skill.",
}
RUBRIC = {
    "brief_fit": "Does the result meet the brief, constraints and reference?",
    "hierarchy": "Can you find the important information and next action?",
    "typography": "Are type, spacing and contrast readable at delivery size?",
    "craft": "Are layout, visual details and state changes coherent and precise?",
    "originality": "Is the direction distinctive and appropriate to this audience?",
    "usability": "Can the audience complete the task or follow the story?",
}
SCALE = "1 fails, 2 major revisions, 3 usable, 4 polished, 5 exceptional"
CONFIG = ("model", "effort", "harness", "workflow", "skill_sha256")


def _require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _outside(path: Path, root: Path | None) -> Path:
    path = path.expanduser().resolve()
    _require(root is None or not path.is_relative_to(root), "Keep evaluation files outside the repository.")
    # Also protect the source checkout when --root points elsewhere or the CLI is installed.
    for parent in path.parents:
        _require(not (parent / "src/lineup/design_eval.py").is_file(),
                 "Keep evaluation files outside Lineup checkouts.")
    return path


def _unique(pairs: list) -> dict:
    result = dict(pairs)
    _require(len(result) == len(pairs), "Duplicate JSON field or review ID.")
    return result


def _read(path: Path):
    _require(path.is_file(), "Expected an existing local JSON file.")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)


def _write(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _media(path: Path) -> str:
    _require(path.is_file(), "Missing local artifact.")
    with path.open("rb") as stream:
        header = stream.read(16)
    # Derive a canonical extension from the bytes. Never carry a source name into review.
    for magic, extension in ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"),
                             (b"%PDF-", ".pdf"), (b"GIF89a", ".gif"), (b"GIF87a", ".gif"),
                             (b"\x1aE\xdf\xa3", ".webm")):
        if header.startswith(magic):
            return extension
    if header[4:8] == b"ftyp":
        return ".mp4"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    raise ValueError("Supply a rendered PNG, JPEG, WebP, GIF, PDF, MP4 or WebM artifact.")


def _run(row: dict, base: Path, root: Path | None) -> tuple[Path, str, dict]:
    _require(isinstance(row, dict), "Each run must be an object.")
    for field in ("brief", "model", "effort", "harness", "workflow", "artifact"):
        _require(isinstance(row.get(field), str) and row[field].strip(), f"Missing {field}.")
    _require(row["brief"] in BRIEFS and row["workflow"] in WORKFLOWS, "Unknown brief or workflow.")
    for field in ("cost_usd", "latency_s"):
        value = row.get(field)
        _require(type(value) in (float, int) and math.isfinite(value) and value >= 0,
                 f"Expected a finite nonnegative {field}.")
    record = {k: row[k] for k in ("brief", "model", "effort", "harness", "workflow",
                                  "cost_usd", "latency_s")}
    record["skill_sha256"] = None
    if row["workflow"] == "plain":
        _require("skill" not in row and "skill_sha256" not in row, "Plain runs take no skill.")
    else:
        _require(isinstance(row.get("skill"), str) and row["skill"], "Supply a local skill file.")
        skill = _outside(base / row["skill"], root)
        _require(skill.is_file() and skill.stat().st_size, "Missing or empty skill file.")
        digest = _digest(skill)
        if row["workflow"] == "taste" or "skill_sha256" in row:
            _require(row.get("skill_sha256") == digest, "Missing or incorrect skill_sha256 pin.")
        record["skill_sha256"] = digest
    artifact = _outside(base / row["artifact"], root)
    return artifact, _media(artifact), record


def _pack(args: argparse.Namespace, root: Path | None) -> None:
    source = _outside(args.runs, root)
    out = _outside(args.out, root)
    rows = _read(source)
    _require(isinstance(rows, list) and rows, "Provide a nonempty JSON array of runs.")
    runs = [_run(row, source.parent, root) for row in rows]
    _require(len({path for path, _, _ in runs}) == len(runs), "Use one artifact file per run.")
    secrets.SystemRandom().shuffle(runs)
    out.mkdir(mode=0o700)
    review = out / "review"
    review.mkdir()
    key, files, scores = {}, {}, {}
    for path, extension, record in runs:
        token = secrets.token_hex(12)
        target = review / (token + extension)
        shutil.copyfile(path, target)
        key[token] = {**record, "sha256": _digest(target), "file": target.name}
        files.setdefault(record["brief"], {})[token] = target.name
        scores[token] = dict.fromkeys(RUBRIC)
    _write(review / "instructions.json", {
        "briefs": {b: BRIEFS[b] for b in files}, "files": files, "rubric": RUBRIC,
        "scale": SCALE, "preference": "Pick one ID per brief or leave null to abstain.",
    })
    _write(review / "ballot.json", {"reviewer": "", "scores": scores, "preferred": dict.fromkeys(files)})
    _write(out / "key.json", key)
    print(f"Packed {len(key)} runs. Share only the inspected review/ directory.")


def _ballots(paths: list[Path], key: dict, root: Path | None) -> dict:
    briefs = {run["brief"] for run in key.values()}
    ballots = {}
    for path in paths:
        ballot = _read(_outside(path, root))
        _require(isinstance(ballot, dict), "Expected a ballot object.")
        reviewer = ballot.get("reviewer")
        _require(isinstance(reviewer, str) and reviewer.strip() and reviewer == reviewer.strip()
                 and reviewer not in ballots, "Use a unique, nonempty reviewer label.")
        scores = ballot.get("scores")
        _require(isinstance(scores, dict) and scores.keys() == key.keys(),
                 "Score every ID in this pack exactly once.")
        for ratings in scores.values():
            _require(isinstance(ratings, dict) and ratings.keys() == RUBRIC.keys() and
                     all(type(v) is int and 1 <= v <= 5 for v in ratings.values()),
                     "Score each rubric item with an integer from 1 to 5.")
        picks = ballot.get("preferred")
        _require(isinstance(picks, dict) and picks.keys() == briefs, "Include every preference field.")
        for brief, pick in picks.items():
            _require(pick is None or (isinstance(pick, str) and pick in key and key[pick]["brief"] == brief),
                     "Preference must identify a submission for that brief or be null.")
        ballots[reviewer] = ballot
    return ballots


def _aggregate(key: dict, ballots: dict) -> list[dict]:
    groups = defaultdict(list)
    for token, record in key.items():
        groups[tuple(record[field] for field in CONFIG)].append(token)
    results = []
    for config, ids in groups.items():
        by_brief = defaultdict(list)
        run_scores = {}
        for token in ids:
            by_brief[key[token]["brief"]].append(token)
            run_scores[token] = statistics.mean(
                score for ballot in ballots.values() for score in ballot["scores"][token].values())
        # Measure variation between repeats of the same brief, independent of reviewer count.
        spreads = [statistics.pstdev(run_scores[t] for t in tokens)
                   for tokens in by_brief.values() if len(tokens) > 1]
        rubric_means = {
            field: statistics.mean(
                statistics.mean(ballot["scores"][token][field]
                                for token in tokens for ballot in ballots.values())
                for tokens in by_brief.values())
            for field in RUBRIC
        }
        cost = math.fsum(key[token]["cost_usd"] for token in ids)
        preferences = {
            reviewer: [brief for brief, pick in ballot["preferred"].items() if pick in ids]
            for reviewer, ballot in ballots.items()
        }
        results.append({
            **dict(zip(CONFIG, config)),
            "runs": len(ids),
            "brief_counts": {b: len(values) for b, values in by_brief.items()},
            "mean_score": statistics.mean(rubric_means.values()),
            "rubric_means": rubric_means,
            "repeat_sd": statistics.mean(spreads) if spreads else None,
            "cost_usd_total": cost,
            "cost_usd_mean": cost / len(ids),
            "latency_s_mean": statistics.mean(key[token]["latency_s"] for token in ids),
            "preferences": preferences,
            "preference_count": sum(map(len, preferences.values())),
        })
    return sorted(results, key=lambda item: -item["mean_score"])


def _report(args: argparse.Namespace, root: Path | None) -> None:
    pack = _outside(args.pack, root)
    key = _read(_outside(pack / "key.json", root))
    _require(isinstance(key, dict) and key, "Expected a private pack key.")
    for record in key.values():
        media = _outside(pack / "review" / record["file"], root)
        _require(media.is_file() and _digest(media) == record["sha256"], "Missing or modified artifact.")
    ballots = _ballots(args.ballots, key, root)
    results = _aggregate(key, ballots)
    _write(pack / "report.json", {
        "reviewers": len(ballots),
        "balanced": all(r["brief_counts"] == results[0]["brief_counts"] for r in results),
        "configurations": results,
    })
    print(f"Wrote private report.json for {len(results)} configurations.")


def _command(args: argparse.Namespace) -> int:
    try:
        if args.action == "catalog":
            print(json.dumps({"briefs": BRIEFS, "workflows": WORKFLOWS,
                              "rubric": RUBRIC, "scale": SCALE}, indent=2))
        else:
            root = Path(args.root).resolve() if getattr(args, "root", None) else None
            (_pack if args.action == "pack" else _report)(args, root)
        return 0
    except FileExistsError:
        message = "Destination exists. Use a fresh pack directory or archive the prior report."
    except (OSError, UnicodeError, KeyError, TypeError, OverflowError, RuntimeError):
        message = "Check local files, pack structure and permissions."
    except ValueError as exc:
        message = str(exc)
    print(f"Design evaluation failed. {message}", file=sys.stderr)
    return 1


def add_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("eval-design", aliases=["design-eval"],
                                   help="Review externally generated designs offline")
    parser.set_defaults(func=_command)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("catalog", help="Print standard briefs, workflows and rubric")
    pack = actions.add_parser("pack", help="Prepare an anonymous review directory and private key")
    pack.add_argument("--runs", required=True, type=Path, help="External JSON array of completed runs")
    pack.add_argument("--out", required=True, type=Path, help="New external pack directory")
    report = actions.add_parser("report", help="Validate ballots and write private report.json")
    report.add_argument("--pack", required=True, type=Path, help="Pack directory containing key.json")
    report.add_argument("--ballots", required=True, type=Path, nargs="+", help="Completed ballot files")

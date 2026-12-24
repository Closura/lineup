"""Qualitative synthesis layer supporting modes 3A, 3B, and 3C.

- 3A (Advisory): Quantitative ranking is untouched; cited qualitative flags are attached.
- 3B (Bounded Nudge): Applies a bounded score adjustment (default +/-3.0 pts) from
  `accepted` and `provisional` qualitative signals (0 weight for `candidate` tier)
  while preserving incumbent hysteresis unless the nudged score clears the swap threshold.
- 3C (LLM Synthesis): Calls a configured LLM endpoint (with strict brand anonymization
  for honest historical replay) to synthesize final rankings from quantitative + qualitative
  evidence, while enforcing an incumbent hysteresis guard when no decisive qualitative
  evidence justifies overriding a quantitative hold.
"""
from __future__ import annotations

import copy
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

from lineup.compiler import should_displace_incumbent

# Minimum qualitative signal strength (in bounded-nudge points) required for 3C to override
# a quantitative hysteresis hold without quantitative displacement.
HYSTERESIS_OVERRIDE_QUAL_THRESHOLD = 0.75


def compute_qualitative_signal(
    dossier: Dict[str, Any],
    source_weights: Dict[str, float],
    max_nudge_pts: float = 3.0,
) -> Tuple[float, List[str]]:
    """Compute bounded score nudge and caution flags from a model's cited qualitative dossier."""
    items = dossier.get("evidence") or []
    if not items:
        return 0.0, []

    weighted_sum = 0.0
    weight_total = 0.0
    flags: List[str] = []

    for ev in items:
        src_id = ev.get("source_id", "")
        tier = ev.get("tier", "candidate")
        if tier == "candidate":
            continue
        w = float(source_weights.get(src_id, 0.5 if tier == "provisional" else 1.0))
        if w <= 0:
            continue
        sentiment = float(ev.get("sentiment", 0.0))  # expected in [-1.0, +1.0]
        sentiment = max(-1.0, min(1.0, sentiment))
        weighted_sum += sentiment * w
        weight_total += w
        for fl in ev.get("caution_flags") or []:
            tag = f"{src_id}: {fl}"
            if tag not in flags:
                flags.append(tag)

    if weight_total <= 0:
        return 0.0, flags

    raw_avg = weighted_sum / weight_total  # in [-1.0, +1.0]
    nudge = round(raw_avg * max_nudge_pts, 2)
    return nudge, flags


def anonymize_candidates(
    candidates: List[Dict[str, Any]],
    dossiers: Dict[str, Dict[str, Any]],
    *,
    source_weights: Optional[Dict[str, float]] = None,
    hysteresis_hold: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Tuple[str, str]]]:
    """Strip brand/model/lab strings so 3C LLM backtests cannot leak pretraining memory."""
    alias_to_real: Dict[str, Tuple[str, str]] = {}
    real_to_alias: Dict[Tuple[str, str], str] = {}
    brand_tokens: set[str] = set()
    weights = source_weights or {}

    for idx, cand in enumerate(candidates, start=1):
        mid = cand["model_id"]
        eff = cand["effort"]
        key = (mid, eff)
        if key not in real_to_alias:
            alias = f"candidate_{idx:02d}"
            real_to_alias[key] = alias
            alias_to_real[alias] = key
        for tok in re.split(r"[^a-zA-Z0-9]+", mid):
            if len(tok) >= 3 and not tok.isdigit():
                brand_tokens.add(tok.lower())
        fam = cand.get("family", "")
        if len(fam) >= 3:
            brand_tokens.add(fam.lower())

    brand_tokens.update(
        {
            "claude",
            "anthropic",
            "opus",
            "sonnet",
            "haiku",
            "fable",
            "openai",
            "chatgpt",
            "codex",
            "gpt",
            "astra",
            "gemini",
            "google",
            "neon",
            "carbon",
            "helium",
            "hydrogen",
            "grok",
            "xai",
            "deepseek",
            "qwen",
            "alibaba",
            "kimi",
            "moonshot",
            "glm",
            "zhipu",
            "mistral",
            "llama",
            "meta",
            "amazon",
            "ergo",
            "nova",
            "minimax",
            "xiaomi",
            "mimo",
            "nvidia",
            "nemotron",
            "cohere",
            "bytedance",
            "doubao",
            "seed",
            "baidu",
            "ernie",
            "stepfun",
            "mercury",
            "inception",
        }
    )
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(t) for t in sorted(brand_tokens, key=len, reverse=True)) + r")\b",
        re.I,
    )

    def scrub(text: str) -> str:
        return pattern.sub("[REDACTED_MODEL]", text)

    anon_rows: List[Dict[str, Any]] = []
    for idx, cand in enumerate(candidates):
        mid = cand["model_id"]
        eff = cand["effort"]
        alias = real_to_alias[(mid, eff)]
        d = dossiers.get(mid) or {}
        anon_ev = []
        for ev in d.get("evidence") or []:
            tier = ev.get("tier") or "candidate"
            src_id = ev.get("source_id", "")
            if tier == "candidate":
                continue
            w = float(weights.get(src_id, 0.5 if tier == "provisional" else 1.0))
            if w <= 0:
                continue
            anon_ev.append(
                {
                    "tier": tier,
                    "sentiment": ev.get("sentiment"),
                    "summary": scrub(str(ev.get("summary") or "")),
                    "caution_flags": [scrub(str(f)) for f in (ev.get("caution_flags") or [])],
                }
            )
        anon_rows.append(
            {
                "alias": alias,
                "is_current_incumbent": idx == 0 and hysteresis_hold,
                "effort": eff,
                "role_score": cand["role_score"],
                "coverage_pct": cand["coverage_pct"],
                "effective_cents_per_turn": cand.get("effective_cents_per_turn"),
                "minutes_per_turn": cand.get("minutes_per_turn"),
                "tool_error_pct": cand.get("tool_error_pct"),
                "qualitative_evidence": anon_ev,
            }
        )
    return anon_rows, alias_to_real


def default_openai_compat_llm(prompt: str, *, model: Optional[str] = None, timeout: float = 45.0) -> str:
    """Call an OpenAI-compatible chat completions endpoint configured via env vars."""
    base_url = os.environ.get("LINEUP_LLM_BASE_URL", "").rstrip("/")
    api_key = os.environ.get("LINEUP_LLM_API_KEY", "")
    mdl = model or os.environ.get("LINEUP_LLM_MODEL", "")
    if not base_url or not mdl:
        raise RuntimeError(
            "3C LLM synthesis requires LINEUP_LLM_BASE_URL and LINEUP_LLM_MODEL environment variables"
        )
    payload = {
        "model": mdl,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an objective AI model evaluation judge. Use ONLY the provided "
                    "quantitative metrics and cited qualitative evidence. When hysteresis_hold "
                    "is true, keep the current incumbent at #1 unless a challenger has strong "
                    "positive qualitative evidence justifying an override OR the incumbent has "
                    "serious cited caution flags. Return strict JSON."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Content-Type": "application/json", "User-Agent": "closura-lineup/0.1"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    max_attempts = int(os.environ.get("LINEUP_LLM_RETRIES", "5"))
    min_delay = float(os.environ.get("LINEUP_LLM_PACING_SECONDS", "0.0"))
    if min_delay > 0:
        time.sleep(min_delay)
    last_exc: Optional[Exception] = None
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                body = json.loads(resp.read().decode("utf-8"))
            content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            m = re.search(r"\{.*\}", str(content), re.S)
            return m.group(0) if m else str(content)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in {429, 500, 502, 503, 504} and attempt + 1 < max_attempts:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait = (
                    float(retry_after)
                    if (retry_after and retry_after.isdigit())
                    else min(20.0, 2.0 * (attempt + 1))
                )
                time.sleep(wait)
                continue
            raise
        except (TimeoutError, urllib.error.URLError, ConnectionError, OSError) as exc:
            last_exc = exc
            if attempt + 1 < max_attempts:
                time.sleep(min(20.0, 2.0 * (attempt + 1)))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def apply_synthesis_mode(
    lineup: Dict[str, Any],
    dossiers: Dict[str, Dict[str, Any]],
    source_weights: Dict[str, float],
    *,
    mode: str = "3A",
    max_nudge_pts: float = 3.0,
    min_score_gain: float = 2.0,
    min_cost_reduction_pct: float = 20.0,
    llm_caller: Optional[Callable[[str], str]] = None,
    anonymize_for_llm: bool = True,
    only_lens: Optional[str] = None,
    only_roles_containing: Optional[str] = None,
) -> Dict[str, Any]:
    """Apply synthesis mode 3A, 3B, or 3C to a compiled lineup copy."""
    if mode not in {"3A", "3B", "3C"}:
        raise ValueError(f"Unsupported synthesis mode: {mode!r}")

    out = copy.deepcopy(lineup)
    out["synthesis_mode"] = mode

    for lens_name, lens_data in (out.get("lenses") or {}).items():
        if only_lens and lens_name != only_lens:
            continue
        for role_name, rdata in (lens_data.get("roles") or {}).items():
            cands = rdata.get("candidates") or []
            if not cands:
                continue
            if only_roles_containing and not any(c["model_id"] == only_roles_containing for c in cands):
                continue

            # Protect returning incumbent whenever it was held OR already led quantitatively.
            incumbent_protected = bool(rdata.get("hysteresis_hold") or rdata.get("incumbent_present"))
            incumbent_ref = cands[0]

            # Step 1: compute qualitative signal & attach caution flags (all modes).
            any_nudge = False
            nudge_by_key: Dict[Tuple[str, str], float] = {}
            flags_by_key: Dict[Tuple[str, str], List[str]] = {}
            for c in cands:
                d = dossiers.get(c["model_id"]) or {}
                nudge, flags = compute_qualitative_signal(d, source_weights, max_nudge_pts=max_nudge_pts)
                key = (c["model_id"], c["effort"])
                nudge_by_key[key] = nudge
                flags_by_key[key] = flags
                c["caution_flags"] = flags
                if mode == "3B":
                    c["qual_adjustment"] = nudge
                    if nudge != 0.0:
                        any_nudge = True
                        c["role_score"] = round(c["role_score"] + nudge, 2)
                else:
                    c["qual_adjustment"] = 0.0

            if mode == "3B" and any_nudge:
                cands.sort(
                    key=lambda r: (
                        r["role_score"],
                        -(r["effective_cents_per_turn"] if r["effective_cents_per_turn"] is not None else 9999.0),
                    ),
                    reverse=True,
                )
                # Respect hysteresis after bounded nudge unless top challenger clears swap threshold.
                if incumbent_protected and cands[0] is not incumbent_ref:
                    if not should_displace_incumbent(incumbent_ref, cands[0], min_score_gain, min_cost_reduction_pct):
                        cands = [incumbent_ref] + [c for c in cands if c is not incumbent_ref]
                        rdata["candidates"] = cands
            elif mode == "3C" and len(cands) > 1:
                caller = llm_caller or default_openai_compat_llm
                anon_rows, alias_to_real = anonymize_candidates(
                    cands,
                    dossiers,
                    source_weights=source_weights,
                    hysteresis_hold=incumbent_protected,
                )
                prompt = json.dumps(
                    {
                        "role": role_name,
                        "role_summary": rdata.get("summary", ""),
                        "lens": lens_name,
                        "hysteresis_hold": incumbent_protected,
                        "min_score_gain_to_swap": min_score_gain,
                        "instructions": (
                            'Return strict JSON: {"ordered_aliases": ["candidate_01", ...], "rationale": "..."}. '
                            "If hysteresis_hold is true, preserve is_current_incumbent at #1 unless strong "
                            "qualitative_evidence supports swapping or flags serious issues with the incumbent."
                        ),
                        "candidates": anon_rows if anonymize_for_llm else cands,
                    },
                    indent=2,
                )
                raw = caller(prompt)
                try:
                    parsed = json.loads(raw)
                except (TypeError, json.JSONDecodeError):
                    parsed = {}
                raw_aliases = parsed.get("ordered_aliases") if isinstance(parsed, dict) else []
                ordered_aliases = [a for a in raw_aliases if isinstance(a, str)] if isinstance(raw_aliases, list) else []
                by_key = {(c["model_id"], c["effort"]): c for c in cands}

                reordered: List[Dict[str, Any]] = []
                seen: set[Tuple[str, str]] = set()
                for alias in ordered_aliases:
                    mapped = alias_to_real.get(alias)
                    if mapped is not None and mapped in by_key and mapped not in seen:
                        reordered.append(by_key[mapped])
                        seen.add(mapped)
                        continue
                    for c in cands:
                        k = (c["model_id"], c["effort"])
                        if c["model_id"] == alias and k not in seen:
                            reordered.append(by_key[k])
                            seen.add(k)
                            break
                for c in cands:
                    k = (c["model_id"], c["effort"])
                    if k not in seen:
                        reordered.append(c)
                        seen.add(k)

                # Deterministic 3C Hysteresis Guard: prevent ungrounded swaps when an incumbent is present.
                if incumbent_protected and reordered and reordered[0] is not incumbent_ref:
                    proposed = reordered[0]
                    inc_key = (incumbent_ref["model_id"], incumbent_ref["effort"])
                    prop_key = (proposed["model_id"], proposed["effort"])
                    inc_nudge = nudge_by_key.get(inc_key, 0.0)
                    prop_nudge = nudge_by_key.get(prop_key, 0.0)
                    inc_flags = flags_by_key.get(inc_key, [])
                    quant_cleared = should_displace_incumbent(
                        incumbent_ref, proposed, min_score_gain, min_cost_reduction_pct
                    )
                    qual_justifies_swap = (
                        prop_nudge >= HYSTERESIS_OVERRIDE_QUAL_THRESHOLD
                        or inc_nudge <= -HYSTERESIS_OVERRIDE_QUAL_THRESHOLD
                        or (len(inc_flags) > 0 and (prop_nudge - inc_nudge) >= 0.5)
                    )
                    if not quant_cleared and not qual_justifies_swap:
                        reordered = [incumbent_ref] + [c for c in reordered if c is not incumbent_ref]

                rdata["candidates"] = reordered

    return out

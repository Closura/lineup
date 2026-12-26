(function () {
  "use strict";

  const LAB_COLORS = {
    claude: "var(--lab-claude)",
    anthropic: "var(--lab-claude)",
    openai: "var(--lab-openai)",
    gemini: "var(--lab-gemini)",
    google: "var(--lab-gemini)",
    meta: "var(--lab-meta)",
    deepseek: "var(--lab-deepseek)",
    glm: "var(--lab-glm)",
    zhipu: "var(--lab-glm)",
    kimi: "var(--lab-kimi)",
    moonshot: "var(--lab-kimi)",
    mistral: "var(--lab-mistral)",
    grok: "var(--lab-grok)",
    xai: "var(--lab-grok)",
    minimax: "var(--lab-minimax)",
    amazon: "var(--lab-amazon)",
    ant: "var(--lab-ant)",
    baidu: "var(--lab-baidu)",
  };

  const LAB_LABELS = {
    claude: "Anthropic",
    anthropic: "Anthropic",
    openai: "OpenAI",
    gemini: "Google",
    google: "Google",
    meta: "Meta",
    deepseek: "DeepSeek",
    glm: "Zhipu",
    zhipu: "Zhipu",
    kimi: "Moonshot",
    moonshot: "Moonshot",
    mistral: "Mistral",
    grok: "xAI",
    xai: "xAI",
    minimax: "MiniMax",
    amazon: "Amazon",
    ant: "Ant Group",
    baidu: "Baidu",
  };

  const ROLE_ORDER = [
    "advisor",
    "heavy",
    "orchestrator",
    "daily",
    "small",
    "design",
    "design-creative",
    "design-web",
    "design-product",
    "design-reproduction",
    "design-motion",
    "design-slides",
    "design-vector",
    "3d",
    "writing",
    "review",
    "finance",
    "sre",
    "vision",
  ];

  const ROLE_SUBTITLES = {
    advisor: "Architecture & hard bugs",
    heavy: "Multi-file engineering",
    orchestrator: "Multi-agent delegation",
    daily: "Everyday coding & Q&A",
    small: "High-volume & triage",
    design: "Frontend UI & layout",
    "design-creative": "Art direction & concepts",
    "design-web": "HTML & React websites",
    "design-product": "Application interfaces",
    "design-reproduction": "Screenshot to code",
    "design-motion": "Code to video",
    "design-slides": "Presentation design",
    "design-vector": "SVG illustration",
    "3d": "WebGL, CAD & spatial",
    writing: "Long-form editorial",
    review: "Adversarial code audit",
    finance: "Models & spreadsheets",
    sre: "Infra, ops & security",
    vision: "Screenshots, PDFs & QA",
  };

  const EFFORT_ORDER = ["minimal", "low", "medium", "high", "xhigh", "max"];
  const VIEW_ORDER = ["lineup", "frontier", "dossiers", "replay", "staging"];

  const state = {
    bundle: null,
    view: "lineup",
    channel: "master",
    lens: "subs-standard",
    selectedRole: "advisor",
    selectedCandidateIdx: 0,
    barMode: "roles", // "roles" | "candidates"
    consumeMode: "humans", // "humans" | "agents" | "json"
    consumeLang: "curl", // "curl" | "ts" | "py"
    inspectorTab: "providers", // "providers" | "json"
    flagsExpanded: false,
    search: "",
    // Frontier view state
    frontierRole: "all",
    frontierMetric: "cost", // "cost" | "time"
    frontierScale: "log", // "log" | "linear"
    frontierPreset: "all", // "all" | "pareto" | "free" | "fast"
    frontierPareto: true,
    frontierHiddenModels: new Set(),
    frontierEfforts: new Set(EFFORT_ORDER),
    frontierSearch: "",
    frontierHoverModel: null,
    frontierPinned: null,
    // Dossier view state
    dossierFilter: "all",
    dossierSearch: "",
    // Replay view state
    replayFilter: "all",
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function labColor(family) {
    return LAB_COLORS[String(family || "").toLowerCase()] || "var(--lab-default)";
  }

  function modelColor(family, modelId) {
    const f = String(family || "").toLowerCase();
    const m = String(modelId || "").toLowerCase();
    if ((f.includes("gemini") || f.includes("google")) && (m.includes("helium") || m.includes("flash") || m.includes("hydrogen"))) {
      return "var(--lab-gemini-helium)";
    }
    return labColor(family);
  }

  function labLabel(family) {
    const k = String(family || "").toLowerCase();
    return LAB_LABELS[k] || (family ? String(family) : "Other");
  }

  function labSvg(family) {
    const raw = String(family || "").toLowerCase();
    let key = raw;
    if (raw.includes("claude") || raw.includes("anthropic")) key = "claude";
    else if (raw.includes("openai") || raw.includes("gpt")) key = "openai";
    else if (raw.includes("gemini") || raw.includes("google")) key = "gemini";
    else if (raw.includes("deepseek")) key = "deepseek";
    else if (raw.includes("mistral")) key = "mistral";
    else if (raw.includes("meta") || raw.includes("muse") || raw.includes("llama")) key = "meta";
    else if (raw.includes("grok") || raw.includes("xai")) key = "grok";
    else if (raw.includes("glm") || raw.includes("zhipu")) key = "glm";
    else if (raw.includes("kimi") || raw.includes("moonshot")) key = "kimi";
    else if (raw.includes("minimax")) key = "minimax";
    else if (raw.includes("amazon")) key = "amazon";
    else if (raw.includes("ant")) key = "ant";
    else if (raw.includes("baidu")) key = "baidu";

    const color = labColor(key);
    if (key === "claude") {
      return `<span class="lab-mark" style="color:var(--ink)" aria-hidden="true"><svg viewBox="0 0 16 16" fill="currentColor"><path d="M5.0 2.1h2.05l3.75 11.8H8.75l-.8-2.75H4.15l-.8 2.75H1.35L5.0 2.1ZM7.35 9.25L6.05 4.75 4.75 9.25h2.6ZM10.45 2.1h2.05l2.65 11.8h-2.05L10.45 2.1Z"/></svg></span>`;
    }
    if (key === "openai") {
      return `<span class="lab-mark" style="color:var(--ink)" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.1a2.7 2.7 0 0 1 2.55 1.85 2.7 2.7 0 0 1 3.05 1.4 2.7 2.7 0 0 1-.2 3.15 2.7 2.7 0 0 1-1.35 3.05 2.7 2.7 0 0 1-3.15.2A2.7 2.7 0 0 1 5.45 12.05a2.7 2.7 0 0 1-3.05-1.4 2.7 2.7 0 0 1 .2-3.15A2.7 2.7 0 0 1 3.95 4.45a2.7 2.7 0 0 1 3.15-.2A2.7 2.7 0 0 1 8 2.1Z"/><circle cx="8" cy="8" r="2.1"/><path d="M8 2.4v3.5M12.8 5.2L9.8 6.9M12.8 10.8L9.8 9.1M8 13.6v-3.5M3.2 10.8L6.2 9.1M3.2 5.2L6.2 6.9"/></svg></span>`;
    }
    if (key === "gemini") {
      return `<span class="lab-mark" aria-hidden="true"><svg viewBox="0 0 16 16"><path fill="#4285F4" d="M14.4 8.15c0-.46-.04-.92-.12-1.35H8v2.6h3.6a3.1 3.1 0 0 1-1.34 2.02v1.68h2.16c1.27-1.17 1.98-2.9 1.98-4.95Z"/><path fill="#34A853" d="M8 14.65c1.8 0 3.31-.6 4.42-1.62l-2.16-1.68c-.6.4-1.36.64-2.26.64-1.74 0-3.22-1.17-3.75-2.75H2.02v1.73A6.65 6.65 0 0 0 8 14.65Z"/><path fill="#FBBC05" d="M4.25 9.24a3.98 3.98 0 0 1 0-2.54V4.97H2.02a6.65 6.65 0 0 0 0 6.0l2.23-1.73Z"/><path fill="#EA4335" d="M8 3.95c.98 0 1.86.34 2.55 1.0l1.91-1.91C11.3 1.97 9.8 1.3 8 1.3a6.65 6.65 0 0 0-5.98 3.67L4.25 6.7C4.78 5.12 6.26 3.95 8 3.95Z"/></svg></span>`;
    }
    if (key === "deepseek") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round"><path d="M2.0 10.4c1.6-4.8 6.4-6.4 10.3-3.3 1.2 1.0 1.6 2.5.8 3.6-.9 1.2-3.0 1.5-5.3.9-2.2-.5-3.8.2-5.8-1.2Z"/><circle cx="10.4" cy="8.1" r="1.0" fill="currentColor" stroke="none"/></svg></span>`;
    }
    if (key === "mistral") {
      return `<span class="lab-mark" aria-hidden="true"><svg viewBox="0 0 16 16"><rect x="1.8" y="2.8" width="2.4" height="2.4" fill="#facc15"/><rect x="11.8" y="2.8" width="2.4" height="2.4" fill="#facc15"/><rect x="1.8" y="5.6" width="4.8" height="2.4" fill="#fb923c"/><rect x="9.4" y="5.6" width="4.8" height="2.4" fill="#fb923c"/><rect x="1.8" y="8.4" width="12.4" height="2.2" fill="#f97316"/><rect x="1.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/><rect x="6.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/><rect x="11.8" y="11.0" width="2.4" height="2.4" fill="#ea580c"/></svg></span>`;
    }
    if (key === "meta") {
      return `<span class="lab-mark" style="color:#1877f2" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.65"><path d="M2.0 9.6c0-2.6 1.5-4.4 3.1-4.4 1.4 0 2.6 1.8 2.9 3.2.3 1.4 1.5 3.2 2.9 3.2 1.6 0 3.1-1.8 3.1-4.4 0-2.6-1.5-4.4-3.1-4.4-1.4 0-2.6 1.8-2.9 3.2-.3 1.4-1.5 3.2-2.9 3.2-1.6 0-3.1-1.8-3.1-4.4Z" transform="translate(0 1.2)"/></svg></span>`;
    }
    if (key === "grok") {
      return `<span class="lab-mark" style="color:var(--ink)" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor"><circle cx="8" cy="8" r="5.3" stroke-width="1.5"/><path stroke-width="1.8" stroke-linecap="round" d="M4.2 12.6L12.4 2.8"/></svg></span>`;
    }
    if (key === "glm") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3.0 3.3h10.0L3.0 12.7h10.0"/></svg></span>`;
    }
    if (key === "kimi") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="currentColor"><path d="M3.0 2.6h2.2v10.8H3.0V2.6Zm2.5 5.4 4.8-5.4h2.7L8.1 8l5.1 5.4h-2.8L5.5 8Z"/><circle cx="13.2" cy="3.6" r="1.4" fill="#38bdf8"/></svg></span>`;
    }
    if (key === "minimax") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="currentColor"><rect x="2.2" y="5.5" width="2.2" height="5.5" rx="1"/><rect x="5.4" y="3.0" width="2.2" height="10.0" rx="1"/><rect x="8.6" y="4.5" width="2.2" height="7.5" rx="1"/><rect x="11.8" y="6.2" width="2.2" height="4.2" rx="1"/></svg></span>`;
    }
    if (key === "amazon") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M2.5 9.8c3.3 2.5 7.7 2.5 11.0 0"/><path d="M11.0 8.5l2.6 1.2-1.2 2.4"/><circle cx="8" cy="5.4" r="2.2" fill="currentColor" stroke="none"/></svg></span>`;
    }
    const mono = (key || "?").slice(0, 2).toUpperCase();
    return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16"><rect x="1.5" y="1.5" width="13" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="1.2"/><text x="8" y="11" text-anchor="middle" font-size="7.5" font-family="IBM Plex Mono, monospace" fill="currentColor">${esc(mono)}</text></svg></span>`;
  }

  function fmtCost(cents) {
    if (cents === 0) return "$0";
    if (cents == null || Number.isNaN(Number(cents))) return "n/a";
    const v = Number(cents);
    if (v >= 100) return "$" + (v / 100).toFixed(2);
    if (v >= 10) return v.toFixed(1) + "c";
    return v.toFixed(2) + "c";
  }

  function fmtTime(mins) {
    if (mins == null || Number.isNaN(Number(mins))) return "-";
    const v = Number(mins);
    if (v < 1) return Math.round(v * 60) + "s";
    return v.toFixed(1) + "m";
  }

  function fmtPct(val, digits) {
    if (val == null || Number.isNaN(Number(val))) return "-";
    return Number(val).toFixed(digits == null ? 1 : digits) + "%";
  }

  function fmtTokens(n) {
    if (n == null) return "none";
    const v = Number(n);
    if (v >= 1000000) return (v / 1000000).toFixed(v % 1000000 === 0 ? 0 : 2) + "M";
    return Math.round(v / 1000) + "k";
  }

  function humanizeFlag(flag) {
    const raw = String(flag || "");
    const parts = raw.split(":");
    const label = (parts.length > 1 ? parts.slice(1).join(":") : raw).trim();
    return label.replace(/_/g, " ");
  }

  function dedupeHumanFlags(flags) {
    const out = [];
    const seen = new Set();
    for (const f of flags || []) {
      const h = humanizeFlag(f);
      if (h && !seen.has(h)) {
        seen.add(h);
        out.push(h);
      }
    }
    return out;
  }

  function prettyModelName(modelId) {
    return String(modelId || "")
      .replace(/^claude-/, "")
      .replace(/^gpt-/, "GPT-")
      .replace(/^gemini-/, "Gemini ")
      .replace(/^deepseek-/, "DeepSeek ")
      .replace(/^glm-/, "GLM ")
      .replace(/^kimi-/, "Kimi ")
      .replace(/^grok-/, "Grok ")
      .replace(/^mistral-/, "Mistral ")
      .replace(/^aa-/, "")
      .replace(/-/g, " ")
      .replace(/^GPT /, "GPT-")
      .replace(/\b([a-z])/g, (m) => m.toUpperCase());
  }

  function activeLineup() {
    const channels = state.bundle.channels || {};
    if (state.channel === "accepted" && channels.accepted) return channels.accepted;
    return channels.master;
  }

  function activeLensData() {
    const lu = activeLineup();
    return (lu.lenses && lu.lenses[state.lens]) || Object.values(lu.lenses || {})[0];
  }

  function orderedRoles(rolesMap) {
    return Object.keys(rolesMap || {}).sort((a, b) => {
      const ia = ROLE_ORDER.indexOf(a);
      const ib = ROLE_ORDER.indexOf(b);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });
  }

  function copyText(text, btn) {
    const done = () => {
      if (!btn) return;
      const prev = btn.textContent;
      btn.textContent = "Copied";
      setTimeout(() => {
        btn.textContent = prev;
      }, 1300);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, cb) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
    } catch (_) {}
    document.body.removeChild(ta);
    if (cb) cb();
  }

  function showTooltip(evt, html) {
    const tt = document.getElementById("chart-tooltip");
    if (!tt) return;
    tt.innerHTML = html;
    tt.hidden = false;
    const pad = 14;
    const rect = tt.getBoundingClientRect();
    let x = evt.clientX + pad;
    let y = evt.clientY - rect.height - pad;
    if (x + rect.width > window.innerWidth - 10) x = evt.clientX - rect.width - pad;
    if (y < 10) y = evt.clientY + pad;
    tt.style.left = Math.max(8, x) + "px";
    tt.style.top = Math.max(8, y) + "px";
  }

  function hideTooltip() {
    const tt = document.getElementById("chart-tooltip");
    if (tt) tt.hidden = true;
  }

  function syncHeaderControls() {
    document.querySelectorAll(".nav-tab").forEach((el) => {
      el.classList.toggle("active", el.dataset.view === state.view);
    });
    const hasAccepted = Boolean(state.bundle && state.bundle.channels && state.bundle.channels.accepted);
    document.querySelectorAll("#channel-control .seg-btn").forEach((el) => {
      const ch = el.dataset.channel;
      if (ch === "accepted") {
        el.disabled = !hasAccepted;
        el.title = hasAccepted ? "Verified production picks (accepted branch)" : "accepted branch not bundled";
      }
      el.classList.toggle("active", ch === state.channel);
    });
    document.querySelectorAll("#lens-control .seg-btn").forEach((el) => {
      el.classList.toggle("active", el.dataset.lens === state.lens);
    });
  }

  function render() {
    if (!state.bundle) return;
    hideTooltip();
    syncHeaderControls();
    const root = document.getElementById("app-root");
    if (state.view === "lineup") {
      root.innerHTML = renderLineupView();
      bindLineupEvents();
    } else if (state.view === "frontier") {
      root.innerHTML = renderFrontierView();
      bindFrontierEvents();
    } else if (state.view === "dossiers") {
      root.innerHTML = renderDossiersView();
      bindDossierEvents();
    } else if (state.view === "replay") {
      root.innerHTML = renderReplayView();
      bindReplayEvents();
    } else if (state.view === "staging") {
      root.innerHTML = renderStagingView();
    }

    const lu = activeLineup();
    const diffs = state.bundle.channel_diffs || [];
    const leftMeta = document.getElementById("footer-meta-left");
    if (leftMeta) {
      leftMeta.textContent =
        `Closura Lineup · Snapshot ${lu.snapshot_date} · Branch ${state.channel} · Synthesis ${lu.synthesis_mode}` +
        (diffs.length ? ` · ${diffs.length} pending master \u2192 accepted ${diffs.length === 1 ? "diff" : "diffs"}` : " · master and accepted in sync");
    }
  }

  /* ======================== CONSUME SNIPPET GENERATOR ======================== */

  function buildConsumePayload(roleName, cand, modelMeta, shadowOnly) {
    const empty = shadowOnly ? "awaiting_validation" : "none_eligible";
    const rawUrl = `https://raw.githubusercontent.com/Closura/lineup/${state.channel}/profiles/by-lens/${state.lens}.json`;
    if (state.consumeMode === "json") {
      const obj = cand
        ? {
            role: "@" + roleName,
            channel: state.channel,
            lens: state.lens,
            model_id: cand.model_id,
            effort: cand.effort,
            ...candidateEvidence(cand),
            role_score: cand.role_score,
            auto_compact_at: modelMeta && modelMeta.context ? modelMeta.context.auto_compact_at : null,
            providers: cand.providers || {},
          }
        : { role: "@" + roleName, status: empty };
      const raw = JSON.stringify(obj, null, 2);
      const html = esc(raw)
        .replace(/(&quot;[^&]+&quot;)(\s*:)/g, '<span class="tok-k">$1</span>$2')
        .replace(/:\s*(&quot;[^&]*&quot;)/g, ': <span class="tok-s">$1</span>')
        .replace(/:\s*(\d+(?:\.\d+)?)/g, ': <span class="tok-n">$1</span>');
      return { raw, html };
    }

    if (state.consumeMode === "agents") {
      const raw = [
        `# Add to CLAUDE.md, AGENTS.md, or your orchestrator:`,
        `Fetch ${rawUrl}`,
        `Resolve role "@${roleName}". Stop if candidates is empty, otherwise use the first pick.`,
        `Use providers.<your_provider>.model + effort_key.`,
        `Compact context at models[model_id].context.auto_compact_at.`,
      ].join("\n");
      const html = [
        `<span class="tok-c"># Add to CLAUDE.md, AGENTS.md, or your orchestrator:</span>`,
        `<span class="tok-k">Fetch</span> <span class="tok-s">${esc(rawUrl)}</span>`,
        `Resolve role <span class="tok-s">"@${esc(roleName)}"</span>. Stop if candidates is empty, otherwise use the first pick.`,
        `Use <span class="tok-k">providers.&lt;your_provider&gt;.model</span> + <span class="tok-k">effort_key</span>.`,
        `Compact context at <span class="tok-k">context.auto_compact_at</span>.`,
      ].join("\n");
      return { raw, html };
    }

    // For humans: curl / ts / py
    const firstProv = cand && cand.providers ? Object.entries(cand.providers)[0] : null;
    const provSample = firstProv ? `${firstProv[0]}: "${firstProv[1].model}"` : `model: "none"`;
    const compactAt = modelMeta && modelMeta.context && modelMeta.context.auto_compact_at ? fmtTokens(modelMeta.context.auto_compact_at) : "none";

    if (state.consumeLang === "ts") {
      const raw = [
        `const BASE = "https://raw.githubusercontent.com/Closura/lineup";`,
        `const url = \`\${BASE}/${state.channel}/profiles/by-lens/${state.lens}.json\`;`,
        `const { roles } = await fetch(url).then(r => r.json());`,
        `const pick = roles["${roleName}"]?.candidates?.[0] ?? null;`,
        ``,
        `// Resolved @${roleName} (${state.channel} / ${state.lens}):`,
        `// ${cand ? cand.model_id + " · effort=" + cand.effort + " · score=" + cand.role_score.toFixed(1) : empty}`,
        `// ${provSample} · compact_at=${compactAt}`,
      ].join("\n");
      const html = [
        `<span class="tok-k">const</span> BASE = <span class="tok-s">"https://raw.githubusercontent.com/Closura/lineup"</span>;`,
        `<span class="tok-k">const</span> url = <span class="tok-s">\`\${BASE}/${esc(state.channel)}/profiles/by-lens/${esc(state.lens)}.json\`</span>;`,
        `<span class="tok-k">const</span> { roles } = <span class="tok-k">await</span> fetch(url).then(r =&gt; r.json());`,
        `<span class="tok-k">const</span> pick = roles[<span class="tok-s">"${esc(roleName)}"</span>]?.candidates?.[<span class="tok-n">0</span>] ?? null;`,
        ``,
        `<span class="tok-c">// Resolved @${esc(roleName)} (${esc(state.channel)} / ${esc(state.lens)}):</span>`,
        `<span class="tok-c">// ${esc(cand ? cand.model_id + " · effort=" + cand.effort + " · score=" + cand.role_score.toFixed(1) : empty)}</span>`,
        `<span class="tok-c">// ${esc(provSample)} · compact_at=${esc(compactAt)}</span>`,
      ].join("\n");
      return { raw, html };
    }

    if (state.consumeLang === "py") {
      const raw = [
        `import json, urllib.request`,
        `url = (`,
        `  "https://raw.githubusercontent.com/Closura/lineup/"`,
        `  "${state.channel}/profiles/by-lens/${state.lens}.json"`,
        `)`,
        `role = json.load(urllib.request.urlopen(url))["roles"].get("${roleName}", {})`,
        `pick = next(iter(role.get("candidates", [])), None)`,
        `# -> ${cand ? cand.model_id + " (" + cand.effort + ", " + cand.role_score.toFixed(1) + ")" : empty}`,
      ].join("\n");
      const html = [
        `<span class="tok-k">import</span> json, urllib.request`,
        `url = (`,
        `  <span class="tok-s">"https://raw.githubusercontent.com/Closura/lineup/"</span>`,
        `  <span class="tok-s">"${esc(state.channel)}/profiles/by-lens/${esc(state.lens)}.json"</span>`,
        `)`,
        `role = json.load(urllib.request.urlopen(url))[<span class="tok-s">"roles"</span>].get(<span class="tok-s">"${esc(roleName)}"</span>, {})`,
        `pick = next(iter(role.get(<span class="tok-s">"candidates"</span>, [])), None)`,
        `<span class="tok-c"># -&gt; ${esc(cand ? cand.model_id + " (" + cand.effort + ", " + cand.role_score.toFixed(1) + ")" : empty)}</span>`,
      ].join("\n");
      return { raw, html };
    }

    // Default curl (cleanly broken across short lines + live output preview)
    const raw = [
      `BASE=https://raw.githubusercontent.com/Closura/lineup/${state.channel}`,
      `curl -s "$BASE/profiles/by-lens/${state.lens}.json" \\`,
      `  | jq '.roles["${roleName}"].candidates[0] | if . then {model_id, effort, providers} else null end'`,
      ``,
      `# Live resolution for @${roleName}:`,
      `# model_id:   ${cand ? cand.model_id : empty}`,
      `# effort:     ${cand ? cand.effort : "-"}  (score ${cand ? cand.role_score.toFixed(1) : "-"})`,
      `# provider:   ${provSample} · compact_at ${compactAt}`,
    ].join("\n");
    const html = [
      `BASE=<span class="tok-s">https://raw.githubusercontent.com/Closura/lineup/${esc(state.channel)}</span>`,
      `<span class="tok-k">curl</span> -s <span class="tok-s">"$BASE/profiles/by-lens/${esc(state.lens)}.json"</span> \\`,
      `  | <span class="tok-k">jq</span> <span class="tok-s">'.roles["${esc(roleName)}"].candidates[0] | if . then {model_id, effort, providers} else null end'</span>`,
      ``,
      `<span class="tok-c"># Live resolution for @${esc(roleName)}:</span>`,
      `<span class="tok-c"># model_id:   </span><span class="tok-s">${esc(cand ? cand.model_id : empty)}</span>`,
      `<span class="tok-c"># effort:     </span><span class="tok-n">${esc(cand ? cand.effort : "-")}</span><span class="tok-c">  (score ${esc(cand ? cand.role_score.toFixed(1) : "-")})</span>`,
      `<span class="tok-c"># provider:   ${esc(provSample)} · compact_at ${esc(compactAt)}</span>`,
    ].join("\n");
    return { raw, html };
  }

  /* ======================== VIEW 1: LINEUP ======================== */

  function renderLineupView() {
    const lu = activeLineup();
    const ldata = activeLensData();
    const rolesMap = (ldata && ldata.roles) || {};
    const roles = orderedRoles(rolesMap);
    if (!rolesMap[state.selectedRole] && roles.length) {
      state.selectedRole = roles[0];
      state.selectedCandidateIdx = 0;
    }

    const allDiffs = state.bundle.channel_diffs || [];
    const lensDiffs = allDiffs.filter((d) => d.lens === state.lens);
    const diffRoles = new Set(lensDiffs.map((d) => d.role));
    const dossierCount = Object.keys(state.bundle.dossiers || {}).length;
    const stagingCount = (lu.staging_candidates || []).length;
    const replaySummary = (state.bundle.replay && state.bundle.replay.summary) || {};
    const f1Active = replaySummary["3A"] ? replaySummary["3A"].f1.toFixed(3) : "0.923";

    const selRoleData = rolesMap[state.selectedRole] || { candidates: [] };
    const selCands = selRoleData.candidates || [];
    if (state.selectedCandidateIdx >= selCands.length) state.selectedCandidateIdx = 0;
    const activeCand = selCands[state.selectedCandidateIdx] || null;
    const activeModelMeta = activeCand && lu.models ? lu.models[activeCand.model_id] : null;
    const consume = buildConsumePayload(state.selectedRole, activeCand, activeModelMeta, selRoleData.shadow_only);

    // Hero diff badge
    const diffBadgeHtml = allDiffs.length
      ? `<button type="button" class="diff-pill" id="jump-first-diff" title="Inspect pending change between master and accepted">
          <span>${allDiffs.length} pending master &rarr; accepted ${allDiffs.length === 1 ? "diff" : "diffs"}</span>
        </button>`
      : `<span class="sync-pill">master = accepted</span>`;

    // Bar chart items
    const barItems = [];
    const legendFamilies = [];
    if (state.barMode === "roles") {
      for (const r of roles) {
        const top = (rolesMap[r].candidates || [])[0];
        if (!top) {
          barItems.push({ key: r, label: "@" + r, model: "None", effort: "-", score: 0, family: "default", cand: null, selected: r === state.selectedRole });
          continue;
        }
        if (!legendFamilies.includes(top.family)) legendFamilies.push(top.family);
        barItems.push({
          key: r,
          label: "@" + r,
          model: prettyModelName(top.model_id),
          effort: top.effort,
          score: Number(top.role_score || 0),
          family: top.family,
          cand: top,
          selected: r === state.selectedRole,
        });
      }
    } else {
      for (let i = 0; i < selCands.length; i++) {
        const c = selCands[i];
        if (!legendFamilies.includes(c.family)) legendFamilies.push(c.family);
        barItems.push({
          key: String(i),
          label: "#" + (i + 1),
          model: prettyModelName(c.model_id),
          effort: c.effort,
          score: Number(c.role_score || 0),
          family: c.family,
          cand: c,
          selected: i === state.selectedCandidateIdx,
        });
      }
    }

    const legendHtml = legendFamilies
      .slice(0, 5)
      .map(
        (fam) =>
          `<span class="lab-legend-item"><span class="lab-swatch" style="background:${labColor(fam)}"></span>${esc(labLabel(fam))}</span>`
      )
      .join("");

    const barsHtml = barItems
      .map((item) => {
        const h = item.score > 0 ? Math.max(8, Math.round((item.score / 100) * 160)) : 4;
        const fill = item.score > 0 ? labColor(item.family) : "var(--hair)";
        return `
          <button
            type="button"
            class="bar-col${item.selected ? " selected" : ""}"
            data-bar-key="${esc(item.key)}"
            data-bar-mode="${esc(state.barMode)}"
            data-tt-title="${esc(item.label + " · " + item.model)}"
            data-tt-meta="${esc(item.cand ? "Score " + item.score.toFixed(1) + " · Effort " + item.effort + " · Cost " + fmtCost(item.cand.effective_cents_per_turn) + " · Time " + fmtTime(item.cand.minutes_per_turn) : "No eligible model in this lens")}"
          >
            <div class="bar-plot-area">
              <span class="bar-score num">${item.score > 0 ? item.score.toFixed(1) : "-"}</span>
              <span class="bar-rect" style="height:${h}px;background:${fill}"></span>
            </div>
            <div class="bar-meta">
              <span class="bar-role">${esc(item.label)}</span>
              ${item.cand ? labSvg(item.family) : ""}
              <span class="bar-model">${esc(item.model)}</span>
              <span class="bar-effort">${esc(item.effort)}</span>
              <span class="bar-mobile-bar" style="display:none"><span class="bar-mobile-fill" style="width:${Math.max(4, Math.min(100, Math.round(item.score)))}%;background:${fill}"></span></span>
            </div>
          </button>`;
      })
      .join("");

    // Filtered matrix rows
    const q = state.search.trim().toLowerCase();
    const filteredRoles = roles.filter((r) => {
      if (!q) return true;
      const rd = rolesMap[r];
      const top = (rd.candidates || [])[0];
      const hay = [r, rd.summary, top && top.model_id, top && top.family, top && top.effort].filter(Boolean).join(" ").toLowerCase();
      return hay.includes(q);
    });

    const buildLensMarkdown = () => {
      const isSpeed = ldata && ldata.mode === "speed_first";
      const hdr = isSpeed ? "Time / Speed" : "Cost / Time";
      const lines = [
        `### ${(ldata && ldata.label) || state.lens} (${state.channel} · ${lu.snapshot_date})`,
        "",
        `| Role | #1 Pick | Effort | Score | ${hdr} | Runner-Up |`,
        `| :--- | :--- | :---: | ---: | ---: | :--- |`,
      ];
      for (const r of filteredRoles) {
        const rd = rolesMap[r];
        const cands = (rd && rd.candidates) || [];
        const top = cands[0];
        if (!top) {
          lines.push(`| \`@${r}\` | *(none eligible)* | - | - | - | - |`);
          continue;
        }
        const alt = cands.slice(1).find((c) => c.model_id !== top.model_id) || cands[1] || null;
        const mTxt = isSpeed
          ? fmtTime(top.minutes_per_turn) + (top.output_tok_s != null ? " · " + Math.round(top.output_tok_s) + " t/s" : "")
          : fmtCost(top.effective_cents_per_turn) + (top.minutes_per_turn != null ? " · " + fmtTime(top.minutes_per_turn) : "");
        const altTxt = alt ? `\`${alt.model_id}\` \`${alt.effort}\`` : "-";
        lines.push(`| \`@${r}\` | **\`${top.model_id}\`** | \`${top.effort}\` | **${top.role_score.toFixed(1)}** | ${mTxt} | ${altTxt} |`);
      }
      return lines.join("\n");
    };

    const buildLensJson = () => {
      const out = { channel: state.channel, lens: state.lens, snapshot_date: lu.snapshot_date, roles: {} };
      for (const r of filteredRoles) {
        const top = ((rolesMap[r] && rolesMap[r].candidates) || [])[0];
        out.roles[r] = top
          ? { ...candidateEvidence(top), model_id: top.model_id, effort: top.effort, role_score: top.role_score, providers: top.providers || {} }
          : null;
      }
      return JSON.stringify(out, null, 2);
    };

    const matrixMdCopy = buildLensMarkdown();
    const matrixJsonCopy = buildLensJson();

    let lastLayer = null;
    const rowsHtml = filteredRoles
      .map((r) => {
        const rd = rolesMap[r];
        const cands = rd.candidates || [];
        const top = cands[0];
        const alt = cands.slice(1).find((c) => c.model_id !== (top && top.model_id)) || cands[1] || null;
        const isSel = r === state.selectedRole;
        const hasDiff = diffRoles.has(r);
        const subLabel = ROLE_SUBTITLES[r] || (rd.layer === "A" ? "Core" : "Specialist");
        let sectionRow = "";
        if (!q && rd.layer !== lastLayer) {
          lastLayer = rd.layer;
          sectionRow = `<tr class="matrix-section-row"><td colspan="8">${rd.layer === "A" ? "Core Engineering" : "Specialists"}</td></tr>`;
        }
        if (!top) {
          return (
            sectionRow +
            `
            <tr class="${isSel ? "selected" : ""}" data-role="${esc(r)}">
              <td><div class="role-cell"><span class="role-handle">@${esc(r)}</span><span class="role-layer">${esc(subLabel)}</span></div></td>
              <td colspan="6" class="mono-muted">${rd.shadow_only ? "Awaiting benchmark validation" : `No model eligible under ${esc(state.lens)} constraints`}</td>
              <td class="r"><span class="row-arrow">&rarr;</span></td>
            </tr>`
          );
        }
        const flags = dedupeHumanFlags(top.caution_flags);
        const cautionHtml = flags.length
          ? `<span class="caution-badge ${flags.length >= 10 ? "warn" : "note"}" title="Cited qualitative watchouts from community dossiers">${flags.length} note${flags.length === 1 ? "" : "s"}</span>`
          : `<span class="caution-badge clean">clean</span>`;
        const fillW = Math.max(6, Math.min(100, Math.round(((Number(top.role_score || 0) - 35) / 65) * 100)));
        const mcol = modelColor(top.family, top.model_id);
        const delta = alt ? Math.round((top.role_score - alt.role_score) * 10) / 10 : null;
        const deltaHtml =
          delta == null
            ? ""
            : `<span class="score-delta ${delta < 2 ? "tight" : "clear"}">${delta < 0.2 ? "tie" : "+" + delta.toFixed(1)}</span>`;
        const isSpeedLens = ldata && ldata.mode === "speed_first";
        const metricText = isSpeedLens
          ? fmtTime(top.minutes_per_turn) + (top.output_tok_s != null ? " · " + Math.round(top.output_tok_s) + " t/s" : "")
          : fmtCost(top.effective_cents_per_turn) + (top.minutes_per_turn != null ? " · " + fmtTime(top.minutes_per_turn) : "");
        return (
          sectionRow +
          `
          <tr class="${isSel ? "selected" : ""}" data-role="${esc(r)}" style="--row-lab:${mcol}">
            <td class="row-lab-cell">
              <div class="role-cell">
                <span class="role-handle">@${esc(r)}${hasDiff ? '<span class="diff-dot" title="Differs from accepted"></span>' : ""}</span>
                <span class="role-layer">${esc(subLabel)}</span>
              </div>
            </td>
            <td>
              <div class="model-cell">
                <span class="model-line">${labSvg(top.family)}<span style="color:${mcol}">${esc(prettyModelName(top.model_id))}</span><span class="mobile-effort-inline" style="display:none">${esc(top.effort)}</span></span>
                <div class="score-bar-track"><div class="score-bar-fill" style="width:${fillW}%;background:${mcol}"></div></div>
              </div>
            </td>
            <td class="c col-effort-sm"><span class="effort-chip">${esc(top.effort)}</span></td>
            <td class="r"><div class="score-cell-stack"><span class="score-num num">${top.role_score.toFixed(1)}</span>${deltaHtml}</div></td>
            <td class="r mono-muted num cost-time-cell">${esc(metricText)}</td>
            <td class="c col-hide-sm">${cautionHtml}</td>
            <td class="runner-cell col-hide-sm">${alt ? `<div class="runner-stack" title="${esc(prettyModelName(alt.model_id) + " · " + alt.effort + " (" + alt.role_score.toFixed(1) + ")")}">${labSvg(alt.family)}<div class="runner-meta"><span class="runner-name">${esc(prettyModelName(alt.model_id))}</span><span class="runner-sub">${esc(alt.effort)} · ${alt.role_score.toFixed(1)}</span></div></div>` : "-"}</td>
            <td class="r col-arrow-sm"><span class="row-arrow">&rarr;</span></td>
          </tr>`
        );
      })
      .join("");

    return `
      <section class="hero-band">
        <div class="hero-left">
          <div class="hero-kicker-row">
            <span class="live-pill">
              <span class="status-dot live"></span>
              <span>LIVE · ${esc(lu.snapshot_date)} · SYNTHESIS ${esc(lu.synthesis_mode)}</span>
            </span>
            ${diffBadgeHtml}
          </div>

          <div>
            <h1 class="hero-headline">The right <i>model</i> for every job.</h1>
            <p class="hero-lead">
              Versioned intent-to-model profiles across Anthropic, OpenAI, Google, DeepSeek, and OpenRouter.
              Auto-updated on <code>master</code> within minutes of launch; verified production picks on <code>accepted</code>. Not a proxy router.
            </p>
          </div>

          <div class="hero-actions">
            <a href="#role-studio" class="btn-primary">Explore ${roles.length} Roles &darr;</a>
            <button type="button" class="btn-secondary" id="hero-open-frontier">Cost / Time Frontier &rarr;</button>
            <button type="button" class="btn-secondary" id="hero-open-replay">Replay Backtest (${esc(f1Active)} F1)</button>
          </div>
        </div>

        <div class="consume-card" aria-label="Quick consume code snippet">
          <div class="consume-header">
            <div class="consume-tabs" role="tablist">
              <button type="button" class="consume-tab${state.consumeMode === "humans" ? " active" : ""}" data-consume="humans">For Humans</button>
              <button type="button" class="consume-tab${state.consumeMode === "agents" ? " active" : ""}" data-consume="agents">For Agents</button>
              <button type="button" class="consume-tab${state.consumeMode === "json" ? " active" : ""}" data-consume="json">Live JSON</button>
            </div>
            <div class="consume-header-right">
              ${
                state.consumeMode === "humans"
                  ? `<div class="consume-subtabs">
                      <button type="button" class="consume-subtab${state.consumeLang === "curl" ? " active" : ""}" data-lang="curl">curl</button>
                      <button type="button" class="consume-subtab${state.consumeLang === "ts" ? " active" : ""}" data-lang="ts">TS</button>
                      <button type="button" class="consume-subtab${state.consumeLang === "py" ? " active" : ""}" data-lang="py">Python</button>
                    </div>`
                  : `<span class="sec-note">@${esc(state.selectedRole)}</span>`
              }
              <button type="button" class="consume-copy" id="copy-consume-btn" data-copy-raw="${esc(consume.raw)}">Copy</button>
            </div>
          </div>
          <div class="consume-body">
            <pre><code>${consume.html}</code></pre>
          </div>
          <div class="consume-footer">
            <span>Branch: <strong>${esc(state.channel)}</strong> · Lens: <strong>${esc(state.lens)}</strong></span>
            <span>Zero runtime SDK · MIT</span>
          </div>
        </div>
      </section>

      <section class="proof-strip" aria-label="Registry telemetry summary">
        <a href="#role-studio" class="proof-cell is-link">
          <div class="proof-top"><span class="proof-value num">${roles.length}</span><span class="proof-arrow">&darr;</span></div>
          <span class="proof-label">Intent Roles</span>
          <span class="proof-sub">Core + Specialist across ${Object.keys(lu.lenses || {}).length} lenses</span>
        </a>
        <button type="button" class="proof-cell is-link" data-nav-view="replay">
          <div class="proof-top"><span class="proof-value num">${esc(f1Active)}</span><span class="proof-arrow">&rarr;</span></div>
          <span class="proof-label">Replay Backtest F1</span>
          <span class="proof-sub">25 release-date slices</span>
        </button>
        <button type="button" class="proof-cell is-link" data-nav-view="dossiers">
          <div class="proof-top"><span class="proof-value num">${dossierCount}</span><span class="proof-arrow">&rarr;</span></div>
          <span class="proof-label">Cited Dossiers</span>
          <span class="proof-sub">Theo, Simon Willison, HN, MyPriors</span>
        </button>
        <button type="button" class="proof-cell is-link" data-nav-view="staging">
          <div class="proof-top"><span class="proof-value num">${stagingCount}</span><span class="proof-arrow">&rarr;</span></div>
          <span class="proof-label">Staged &amp; Guarded</span>
          <span class="proof-sub">60% coverage gate + effort ban</span>
        </button>
      </section>

      <section class="surface-panel chart-panel">
        <div class="panel-head">
          <div class="panel-title-group">
            <span class="panel-eyebrow">${esc(ldata ? ldata.label : state.lens)} · ${esc(state.channel === "master" ? "AUTO-RECOMMENDED LIVE" : "VERIFIED PRODUCTION")}</span>
            <h2 class="panel-title">${state.barMode === "roles" ? "Role Frontier Scores" : "@" + esc(state.selectedRole) + " Candidate Ladder"}</h2>
          </div>
          <div class="panel-head-right">
            <div class="lab-legend">${legendHtml}</div>
            <div class="mode-switch">
              <button type="button" class="mode-tab${state.barMode === "roles" ? " active" : ""}" data-barmode="roles">All ${roles.length} Roles</button>
              <button type="button" class="mode-tab${state.barMode === "candidates" ? " active" : ""}" data-barmode="candidates">@${esc(state.selectedRole)} Ladder</button>
            </div>
          </div>
        </div>
        <div class="bar-chart-wrap">
          <div class="bar-chart-scroll">
            <div class="bar-chart-stage">
              <div class="bar-grid-lines">
                <div class="bar-grid-line" style="top:0%"><span>100</span></div>
                <div class="bar-grid-line" style="top:25%"><span>75</span></div>
                <div class="bar-grid-line" style="top:50%"><span>50</span></div>
              </div>
              <div class="bar-grid" style="--bar-count:${Math.max(1, barItems.length)}">
                ${barsHtml}
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="workspace-grid" id="role-studio">
        <div class="surface-panel matrix-panel">
          <div class="matrix-toolbar">
            <div class="matrix-heading">
              <h3 class="matrix-title">Role Matrix</h3>
              <span class="matrix-sub">Click any role to inspect candidates, analyst notes, provider IDs, and context cliffs.</span>
            </div>
            <div class="matrix-actions">
              <button type="button" class="mini-btn" id="copy-matrix-md" data-copy-raw="${esc(matrixMdCopy)}" title="Copy this table as Markdown">Copy MD</button>
              <button type="button" class="mini-btn" id="copy-matrix-json" data-copy-raw="${esc(matrixJsonCopy)}" title="Copy this lens lineup as JSON">Copy JSON</button>
              <div class="search-box">
                <input
                  type="search"
                  class="search-input"
                  id="lineup-search"
                  placeholder="Filter roles or models..."
                  value="${esc(state.search)}"
                />
                <kbd class="search-kbd">/</kbd>
              </div>
            </div>
          </div>

          <div class="mobile-inspect-bar">
            <span>Selected: <strong>@${esc(state.selectedRole)}</strong></span>
            <a href="#role-inspector" class="link-btn">Inspect role &darr;</a>
          </div>

          <div class="data-table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Role</th>
                  <th>#1 Pick</th>
                  <th class="c col-effort-sm">Effort</th>
                  <th class="r">Score</th>
                  <th class="r">${ldata && ldata.mode === "speed_first" ? "Time / Speed" : "Cost / Time"}</th>
                  <th class="c col-hide-sm">Watchouts</th>
                  <th class="col-hide-sm">Runner-Up</th>
                  <th class="col-arrow-sm"></th>
                </tr>
              </thead>
              <tbody>
                ${rowsHtml || '<tr><td colspan="8" class="mono-muted" style="padding:24px;text-align:center;">No roles match your filter.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>

        <aside class="surface-panel inspector-panel" id="role-inspector">
          ${renderInspector(state.selectedRole, selRoleData, activeCand, lu)}
        </aside>
      </section>
    `;
  }

  function candidateEvidence(c) {
    const { coverage_pct, direct_coverage_pct, inferred_coverage_pct, configuration_coverage_pct,
            inferred_from, design_workflow } = c;
    return { coverage_pct, direct_coverage_pct, inferred_coverage_pct, configuration_coverage_pct,
             inferred_from, design_workflow };
  }

  function renderEvidence(c) {
    if (c.direct_coverage_pct == null) return "";
    const w = c.design_workflow;
    const borrowed = Object.entries(c.inferred_from || {});
    return `<div class="evidence-detail">
      <div class="sec-label">Benchmark weight covered</div>
      <strong>${esc(c.direct_coverage_pct)}% direct</strong> at ${esc(c.effort)}
      &middot; ${esc(c.inferred_coverage_pct)}% inferred
      ${borrowed.length ? `<details><summary>Source efforts</summary>${borrowed.map(
        ([id, effort]) => `<div>${esc(id)} &middot; ${esc(effort)}</div>`).join("")}</details>` : ""}
      ${w ? `<div class="sec-label">Landing page workflow &middot; exploratory</div>
        <strong>${esc(w.recommended_skills.join(", ") || "No added skill")}</strong>
        <div>${esc(w.harness || "Harness unreported")} &middot; ${esc(w.effort || "Effort unreported")}</div>
        <div>Alternatives &middot; ${esc(w.alternative_skills.join(", "))}</div>
        <div><a href="https://www.whichai.dev/">WhichAI</a> &middot; ${esc(w.samples)} renders across workflows on one brief</div>
        <div>${esc(c.configuration_coverage_pct)}% of benchmark weight verifies this setup at the selected effort.</div>` : ""}
    </div>`;
  }

  function renderInspector(roleName, roleData, activeCand, lu) {
    const roleMeta = ((state.bundle.roles_meta || {}).roles || {})[roleName] || {};
    const cands = roleData.candidates || [];
    const ldata = activeLensData() || {};
    const isCostBlind = ldata.mode === "cost_blind";
    const isSpeedFirst = ldata.mode === "speed_first";
    const cap = isCostBlind || isSpeedFirst ? null : (roleMeta.max_effective_cents_per_turn || {})[state.lens];
    const maxTime = isCostBlind
      ? null
      : isSpeedFirst
      ? (roleMeta.fast_max_minutes_per_turn != null ? roleMeta.fast_max_minutes_per_turn : Math.min(Number(roleMeta.max_minutes_per_turn || 4.0), 4.0))
      : roleMeta.max_minutes_per_turn;
    const maxErr = roleMeta.max_tool_error_pct;

    const interp = roleData.interpretation || null;
    const interpAuthor = interp && interp.author && interp.author.startsWith("llm:") ? interp.author.slice(4) : "snapshot";
    const interpHtml = interp
      ? `<div class="interp-card">
          <div class="interp-head">
            <span class="sec-label">Analyst Take</span>
            <span class="sec-note">${esc(interpAuthor)}</span>
          </div>
          <p class="interp-summary">${esc(interp.summary || "")}</p>
          <div class="interp-rows">
            ${interp.why_won ? `<div class="interp-row"><span class="interp-k">Why #1</span><span class="interp-v">${esc(interp.why_won)}</span></div>` : ""}
            ${interp.catch ? `<div class="interp-row"><span class="interp-k">Catch</span><span class="interp-v">${esc(interp.catch)}</span></div>` : ""}
            ${interp.when_to_switch ? `<div class="interp-row"><span class="interp-k">Switch</span><span class="interp-v">${esc(interp.when_to_switch)}</span></div>` : ""}
          </div>
        </div>`
      : "";

    const diff = (state.bundle.channel_diffs || []).find((d) => d.lens === state.lens && d.role === roleName);
    const diffHtml = diff
      ? `<div class="diff-callout">
          <strong>Channel diff:</strong>
          <code>master</code> picks <code>${esc(diff.master.model_id)} (${esc(diff.master.effort)})</code>
          vs <code>accepted</code> <code>${esc(diff.accepted.model_id)} (${esc(diff.accepted.effort)})</code>.
        </div>`
      : "";

    const candListHtml = cands.length
      ? cands
          .map(
            (c, idx) => `
          <button type="button" class="cand-row${idx === state.selectedCandidateIdx ? " active" : ""}" data-cand-idx="${idx}">
            <span class="cand-rank">#${idx + 1}</span>
            <span class="cand-main">
              ${labSvg(c.family)}
              <span class="cand-name">${esc(c.model_id)}</span>
              <span class="cand-eff">${esc(c.effort)}</span>
            </span>
            <span class="cand-score num">${c.role_score.toFixed(1)}</span>
            <span class="cand-cost num">${esc(fmtCost(c.effective_cents_per_turn))}</span>
          </button>`
          )
          .join("")
      : `<div class="mono-muted" style="padding:12px;">No eligible candidates in this lens.</div>`;

    let providerBlockHtml = "";
    let cliffHtml = "";
    let flagsHtml = "";
    let triageHtml = "";

    if (activeCand) {
      const provEntries = Object.entries(activeCand.providers || {}).sort((a, b) => a[0].localeCompare(b[0]));
      const modelMeta = (lu.models || {})[activeCand.model_id] || {};
      const ctx = modelMeta.context || {};
      const jsonObj = {
        role: "@" + roleName,
        channel: state.channel,
        lens: state.lens,
        model_id: activeCand.model_id,
        effort: activeCand.effort,
        ...candidateEvidence(activeCand),
        role_score: activeCand.role_score,
        context: ctx,
        providers: activeCand.providers || {},
      };
      const jsonStr = JSON.stringify(jsonObj, null, 2);

      providerBlockHtml = `
        ${renderEvidence(activeCand)}
        <div>
          <div class="sec-head">
            <span class="sec-label">Providers · ${esc(activeCand.model_id)} (${esc(activeCand.effort)})</span>
            <div style="display:flex;gap:5px;">
              <button type="button" class="mini-btn${state.inspectorTab === "providers" ? " active" : ""}" data-insp-tab="providers">Map</button>
              <button type="button" class="mini-btn${state.inspectorTab === "json" ? " active" : ""}" data-insp-tab="json">JSON</button>
              <button type="button" class="mini-btn" id="copy-inspector-json" data-copy-raw="${esc(jsonStr)}">Copy</button>
            </div>
          </div>
          ${
            state.inspectorTab === "json"
              ? `<pre class="inspector-json"><code>${esc(jsonStr)}</code></pre>`
              : `<div class="provider-list">
                  ${provEntries
                    .map(
                      ([pname, pval]) => `
                    <div class="provider-row">
                      <div class="provider-top">
                        <span class="provider-name">${esc(pname)}</span>
                        <span class="provider-effort">${esc((pval.effort_key || "effort") + "=" + activeCand.effort)}</span>
                      </div>
                      <div class="provider-bottom">
                        <span class="provider-id">${esc(pval.model)}</span>
                        <button type="button" class="mini-btn copy-inline" data-copy-raw="${esc(pval.model)}">Copy</button>
                      </div>
                    </div>`
                    )
                    .join("")}
                </div>`
          }
        </div>`;

      if (ctx && (ctx.max_context || ctx.auto_compact_at)) {
        const maxC = Number(ctx.max_context || 200000);
        const compC = Number(ctx.auto_compact_at || maxC * 0.8);
        const cliffC = Number(ctx.cliff_tokens || maxC);
        const safePct = Math.min(100, Math.max(4, Math.round((compC / maxC) * 100)));
        const warnPct = Math.min(100 - safePct, Math.max(0, Math.round(((cliffC - compC) / maxC) * 100)));
        cliffHtml = `
          <div class="cliff-card">
            <div class="cliff-stats">
              <div><span class="constraint-k">Max Context</span><span class="constraint-v num">${esc(fmtTokens(ctx.max_context))}</span></div>
              <div><span class="constraint-k">Compact At</span><span class="constraint-v num">${esc(fmtTokens(ctx.auto_compact_at))}</span></div>
              <div><span class="constraint-k">Price Cliff</span><span class="constraint-v num">${esc(fmtTokens(ctx.cliff_tokens))}</span></div>
            </div>
            <div class="cliff-bar" title="Safe zone vs compaction buffer vs max context">
              <div class="cliff-safe" style="width:${safePct}%"></div>
              <div class="cliff-warn" style="left:${safePct}%;width:${warnPct}%"></div>
            </div>
            ${ctx.cliff_note ? `<p class="cliff-note">${esc(ctx.cliff_note)}</p>` : ""}
          </div>`;
      }

      const flags = dedupeHumanFlags(activeCand.caution_flags);
      const visibleFlags = state.flagsExpanded ? flags : flags.slice(0, 4);
      const hiddenCount = flags.length - visibleFlags.length;
      const hasDossier = Boolean((state.bundle.dossiers || {})[activeCand.model_id]);
      flagsHtml = `
        <div>
          <div class="sec-head">
            <span class="sec-label">Qualitative Signals</span>
            ${hasDossier ? `<button type="button" class="link-btn" data-open-dossier="${esc(activeCand.model_id)}">Open full dossier &rarr;</button>` : ""}
          </div>
          ${
            flags.length
              ? `<div class="flag-chips">
                  ${visibleFlags.map((f) => `<span class="flag-chip">${esc(f)}</span>`).join("")}
                  ${hiddenCount > 0 ? `<button type="button" class="flag-chip more-btn" id="toggle-flags">+${hiddenCount} more</button>` : ""}
                  ${state.flagsExpanded && flags.length > 4 ? `<button type="button" class="flag-chip more-btn" id="toggle-flags">Show less</button>` : ""}
                </div>`
              : `<span class="caution-badge clean">Clean · no caution flags</span>`
          }
        </div>`;

      const triageItems = activeCand.failure_triage || [];
      if (triageItems.length) {
        const fmLookup = Object.fromEntries((state.bundle.failure_modes || []).map((x) => [x.id, x]));
        triageHtml = `
          <div>
            <div class="sec-head">
              <span class="sec-label">Failure-Mode Triage (${triageItems.length})</span>
              <span class="sec-note">intrinsic vs mitigable</span>
            </div>
            <div class="triage-list">
              ${triageItems
                .map((t) => {
                  const full = fmLookup[t.id] || {};
                  const clsLabel = String(t.classification || "").replace(/_/g, " ");
                  const verdictLabel = String(t.verdict || "").replace(/_/g, " ");
                  const tone = t.classification === "intrinsic" ? "intrinsic" : "mitigable";
                  return `
                    <div class="triage-card ${tone}">
                      <div class="triage-top">
                        <span class="triage-title">${esc(t.title)}</span>
                        <span class="triage-pill ${tone}">${esc(clsLabel)}</span>
                      </div>
                      <div class="triage-meta">
                        <span>Action: <strong>${esc(verdictLabel)}</strong></span>
                        <span>Worth mitigating: <strong>${esc(t.worth_mitigating)}</strong></span>
                      </div>
                      ${full.mitigation ? `<p class="triage-note">${esc(full.mitigation)}</p>` : ""}
                    </div>`;
                })
                .join("")}
            </div>
          </div>`;
      }
    }

    const weights = Object.entries(roleMeta.weights || {}).sort((a, b) => b[1] - a[1]);
    const maxW = weights.length ? weights[0][1] : 20;
    const weightsHtml = weights.length
      ? `
        <div>
          <div class="sec-head">
            <span class="sec-label">Benchmark Weights</span>
            <span class="sec-note">${weights.length} evals</span>
          </div>
          <div class="weight-list">
            ${weights
              .map(
                ([k, v]) => `
              <div class="weight-row">
                <span class="weight-name">${esc(k)}</span>
                <span class="weight-track"><span class="weight-fill" style="width:${Math.round((v / maxW) * 100)}%"></span></span>
                <span class="weight-pct num">${v}%</span>
              </div>`
              )
              .join("")}
          </div>
        </div>`
      : "";

    return `
      <div class="inspector-head">
        <div>
          <h3 class="inspector-role">@${esc(roleName)}</h3>
          <p class="inspector-summary">${esc(roleData.summary || roleMeta.summary || "")}</p>
        </div>
        <span class="layer-tag">${roleData.layer === "A" ? "Core · Layer A" : "Specialist · Layer B"}</span>
      </div>

      ${diffHtml}

      <div class="constraints-row">
        <div class="constraint-box">
          <span class="constraint-k">Cost Cap</span>
          <span class="constraint-v num">${esc(cap != null ? fmtCost(cap) : "none")}</span>
        </div>
        <div class="constraint-box">
          <span class="constraint-k">Max Time</span>
          <span class="constraint-v num">${esc(maxTime != null ? maxTime + "m" : "none")}</span>
        </div>
        <div class="constraint-box">
          <span class="constraint-k">Speed</span>
          <span class="constraint-v num">${esc(activeCand && activeCand.output_tok_s != null ? Math.round(activeCand.output_tok_s) + " t/s" : (maxErr != null ? "<=" + maxErr + "% err" : "none"))}</span>
        </div>
      </div>

      ${interpHtml}

      <div>
        <div class="sec-head">
          <span class="sec-label">Ranked Candidates (${cands.length})</span>
          <span class="sec-note">${roleData.rejected_count || 0} filtered</span>
        </div>
        <div class="candidate-list">${candListHtml}</div>
      </div>

      ${providerBlockHtml}
      ${cliffHtml}
      ${flagsHtml}
      ${triageHtml}
      ${weightsHtml}
    `;
  }

  function bindLineupEvents() {
    const jumpDiff = document.getElementById("jump-first-diff");
    if (jumpDiff) {
      jumpDiff.addEventListener("click", () => {
        const first = (state.bundle.channel_diffs || [])[0];
        if (!first) return;
        state.lens = first.lens;
        state.selectedRole = first.role;
        state.selectedCandidateIdx = 0;
        render();
        const studio = document.getElementById("role-studio");
        if (studio) studio.scrollIntoView({ behavior: "smooth" });
      });
    }

    const openFrontier = document.getElementById("hero-open-frontier");
    if (openFrontier) {
      openFrontier.addEventListener("click", () => {
        state.view = "frontier";
        render();
      });
    }
    const openReplay = document.getElementById("hero-open-replay");
    if (openReplay) {
      openReplay.addEventListener("click", () => {
        state.view = "replay";
        render();
      });
    }

    document.querySelectorAll("[data-nav-view]").forEach((el) => {
      el.addEventListener("click", () => {
        state.view = el.dataset.navView;
        render();
      });
    });

    document.querySelectorAll("[data-consume]").forEach((el) => {
      el.addEventListener("click", () => {
        state.consumeMode = el.dataset.consume;
        render();
      });
    });

    document.querySelectorAll("[data-lang]").forEach((el) => {
      el.addEventListener("click", () => {
        state.consumeLang = el.dataset.lang;
        render();
      });
    });

    document.querySelectorAll("[data-copy-raw]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        copyText(btn.dataset.copyRaw, btn);
      });
    });

    document.querySelectorAll("[data-barmode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.barMode = btn.dataset.barmode;
        render();
      });
    });

    document.querySelectorAll(".bar-col").forEach((bar) => {
      bar.addEventListener("click", () => {
        if (bar.dataset.barMode === "roles") {
          state.selectedRole = bar.dataset.barKey;
          state.selectedCandidateIdx = 0;
          state.flagsExpanded = false;
        } else {
          state.selectedCandidateIdx = Number(bar.dataset.barKey) || 0;
          state.flagsExpanded = false;
        }
        render();
      });
      bar.addEventListener("mousemove", (e) => {
        showTooltip(e, `<div class="tt-title">${esc(bar.dataset.ttTitle)}</div><div class="tt-mono">${esc(bar.dataset.ttMeta)}</div>`);
      });
      bar.addEventListener("mouseleave", hideTooltip);
    });

    document.querySelectorAll(".data-table tbody tr[data-role]").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.selectedRole = tr.dataset.role;
        state.selectedCandidateIdx = 0;
        state.flagsExpanded = false;
        render();
      });
    });

    document.querySelectorAll(".cand-row[data-cand-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedCandidateIdx = Number(btn.dataset.candIdx) || 0;
        state.flagsExpanded = false;
        render();
      });
    });

    document.querySelectorAll("[data-insp-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.inspectorTab = btn.dataset.inspTab;
        render();
      });
    });

    const toggleFlags = document.getElementById("toggle-flags");
    if (toggleFlags) {
      toggleFlags.addEventListener("click", () => {
        state.flagsExpanded = !state.flagsExpanded;
        render();
      });
    }

    document.querySelectorAll("[data-open-dossier]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.dossierSearch = btn.dataset.openDossier;
        state.dossierFilter = "all";
        state.view = "dossiers";
        render();
      });
    });

    const searchEl = document.getElementById("lineup-search");
    if (searchEl) {
      searchEl.addEventListener("input", () => {
        state.search = searchEl.value;
        const pos = searchEl.selectionStart;
        render();
        const next = document.getElementById("lineup-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      });
    }
  }

  /* ======================== VIEW 2: FRONTIER (SLOPALYTICS) ======================== */

  function collectFrontierPoints() {
    const ldata = activeLensData();
    const rolesMap = (ldata && ldata.roles) || {};
    const byKey = new Map();
    const roles = state.frontierRole === "all" ? orderedRoles(rolesMap) : [state.frontierRole];
    for (const r of roles) {
      const rd = rolesMap[r];
      if (!rd) continue;
      for (const c of rd.candidates || []) {
        const key = `${c.model_id}::${c.effort}`;
        const cur = byKey.get(key);
        if (!cur || c.role_score > cur.role_score) {
          byKey.set(key, {
            model_id: c.model_id,
            family: c.family,
            effort: c.effort,
            role: r,
            role_score: Number(c.role_score || 0),
            cost: c.effective_cents_per_turn != null ? Number(c.effective_cents_per_turn) : null,
            time: c.minutes_per_turn != null ? Number(c.minutes_per_turn) : null,
            tool_error_pct: c.tool_error_pct,
          });
        }
      }
    }
    return Array.from(byKey.values());
  }

  function computeParetoIds(points, metric) {
    const valid = points.filter((p) => p[metric] != null);
    valid.sort((a, b) => a[metric] - b[metric] || b.role_score - a.role_score);
    const frontier = [];
    let bestY = -Infinity;
    for (const p of valid) {
      if (p.role_score > bestY + 0.01) {
        frontier.push(p);
        bestY = p.role_score;
      }
    }
    return frontier;
  }

  function renderFrontierView() {
    const ldata = activeLensData();
    const roles = orderedRoles((ldata && ldata.roles) || {});
    const rawPoints = collectFrontierPoints();
    const metric = state.frontierMetric;

    const allModels = Array.from(
      new Map(rawPoints.map((p) => [p.model_id, { model_id: p.model_id, family: p.family }])).values()
    ).sort((a, b) => a.model_id.localeCompare(b.model_id));

    const paretoAll = computeParetoIds(rawPoints, metric);
    const paretoKeySet = new Set(paretoAll.map((p) => `${p.model_id}::${p.effort}`));

    const filtered = rawPoints.filter((p) => {
      if (p[metric] == null) return false;
      if (state.frontierHiddenModels.has(p.model_id)) return false;
      if (!state.frontierEfforts.has(p.effort)) return false;
      if (state.frontierPreset === "pareto" && !paretoKeySet.has(`${p.model_id}::${p.effort}`)) return false;
      if (state.frontierPreset === "free" && p.cost !== 0) return false;
      if (state.frontierPreset === "fast" && (p.time == null || p.time > 3.0)) return false;
      return true;
    });

    const W = 900;
    const H = 500;
    const padL = 62;
    const padR = 96;
    const padT = 32;
    const padB = 56;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const ys = filtered.map((p) => p.role_score);
    const minY = Math.max(0, Math.floor((Math.min(...ys, 40) - 6) / 10) * 10);
    const maxY = Math.min(100, Math.ceil((Math.max(...ys, 98) + 2) / 10) * 10);
    const yScale = (y) => padT + plotH - ((y - minY) / Math.max(1, maxY - minY)) * plotH;

    const hasZero = metric === "cost" && filtered.some((p) => p.cost === 0);
    const posVals = filtered.map((p) => p[metric]).filter((v) => v > 0);
    const minPos = posVals.length ? Math.min(...posVals) : 0.05;
    const maxPos = posVals.length ? Math.max(...posVals) : 10;

    const gutterW = hasZero ? 66 : 0;
    const xStart = padL + gutterW;
    const xSpan = plotW - gutterW;

    const xScale = (val) => {
      if (hasZero && val === 0) return padL + 22;
      if (state.frontierScale === "log") {
        const lo = Math.log10(Math.max(0.01, minPos * 0.72));
        const hi = Math.log10(Math.max(maxPos * 1.25, minPos * 2));
        const t = (Math.log10(Math.max(0.01, val)) - lo) / Math.max(0.001, hi - lo);
        return xStart + Math.max(0, Math.min(1, t)) * xSpan;
      }
      const lo = hasZero ? 0 : Math.max(0, minPos * 0.85);
      const hi = Math.max(maxPos * 1.12, lo + 1);
      return xStart + ((val - lo) / (hi - lo)) * xSpan;
    };

    // Grid Y
    const yTicks = [];
    for (let y = minY; y <= maxY; y += 10) yTicks.push(y);
    const yGridSvg = yTicks
      .map(
        (y) => `
        <line x1="${padL}" y1="${yScale(y).toFixed(1)}" x2="${W - padR}" y2="${yScale(y).toFixed(1)}" stroke="var(--hair-2)" stroke-width="1"/>
        <text x="${padL - 10}" y="${(yScale(y) + 4).toFixed(1)}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="11" fill="var(--muted)">${y}</text>`
      )
      .join("");

    // Grid X
    let xTicks = [];
    if (metric === "cost") {
      const candidates = [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 25, 50, 100, 200, 400];
      xTicks = candidates.filter((v) => v >= minPos * 0.65 && v <= maxPos * 1.3);
      if (xTicks.length < 3 && posVals.length) xTicks = [minPos, (minPos + maxPos) / 2, maxPos];
    } else {
      const candidates = [0.5, 1, 2, 3, 5, 8, 10, 15];
      xTicks = candidates.filter((v) => v >= minPos * 0.6 && v <= maxPos * 1.3);
      if (xTicks.length < 3 && posVals.length) xTicks = [minPos, (minPos + maxPos) / 2, maxPos];
    }

    const xGridSvg = [
      hasZero
        ? `<line x1="${(padL + 48).toFixed(1)}" y1="${padT}" x2="${(padL + 48).toFixed(1)}" y2="${H - padB}" stroke="var(--hair)" stroke-width="1" stroke-dasharray="3 3"/>
           <text x="${padL + 22}" y="${H - padB + 20}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="11" fill="var(--ink-2)">$0 free</text>`
        : "",
      ...xTicks.map((v) => {
        const xp = xScale(v);
        const lbl = metric === "cost" ? fmtCost(v) : fmtTime(v);
        return `
          <line x1="${xp.toFixed(1)}" y1="${padT}" x2="${xp.toFixed(1)}" y2="${H - padB}" stroke="var(--hair-2)" stroke-width="1"/>
          <text x="${xp.toFixed(1)}" y="${H - padB + 20}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="11" fill="var(--muted)">${esc(lbl)}</text>`;
      }),
    ].join("");

    // Pareto frontier polyline (drawn behind curves)
    const activePareto = computeParetoIds(filtered, metric);
    const paretoSvg =
      state.frontierPareto && activePareto.length > 1
        ? `<polyline fill="none" stroke="var(--accent)" stroke-width="1.4" stroke-dasharray="4 4" opacity="0.65" points="${activePareto
            .map((p) => `${xScale(p[metric]).toFixed(1)},${yScale(p.role_score).toFixed(1)}`)
            .join(" ")}" />`
        : "";

    // Group trajectories by model
    const byModel = new Map();
    for (const p of filtered) {
      if (!byModel.has(p.model_id)) byModel.set(p.model_id, []);
      byModel.get(p.model_id).push(p);
    }

    // Collision-avoided right-edge labels
    const labelPlacements = [];
    const modelEntries = Array.from(byModel.entries());
    for (const [mid, arr] of modelEntries) {
      arr.sort((a, b) => a[metric] - b[metric] || EFFORT_ORDER.indexOf(a.effort) - EFFORT_ORDER.indexOf(b.effort));
      const anchor = arr[arr.length - 1];
      labelPlacements.push({
        model_id: mid,
        family: anchor.family,
        x: xScale(anchor[metric]) + 9,
        y: yScale(anchor.role_score) + 4,
      });
    }
    labelPlacements.sort((a, b) => a.y - b.y);
    for (let i = 1; i < labelPlacements.length; i++) {
      const prev = labelPlacements[i - 1];
      const cur = labelPlacements[i];
      if (Math.abs(cur.x - prev.x) < 120 && cur.y - prev.y < 14) {
        cur.y = prev.y + 14;
      }
    }
    const labelMap = new Map(labelPlacements.map((l) => [l.model_id, l]));

    const curvesSvg = modelEntries
      .map(([mid, arr]) => {
        const col = labColor(arr[0].family);
        const dimmed = state.frontierHoverModel && state.frontierHoverModel !== mid;
        const line =
          arr.length > 1
            ? `<polyline fill="none" stroke="${col}" stroke-width="1.8" opacity="0.88" points="${arr
                .map((p) => `${xScale(p[metric]).toFixed(1)},${yScale(p.role_score).toFixed(1)}`)
                .join(" ")}" />`
            : "";
        const dots = arr
          .map((p) => {
            const cx = xScale(p[metric]).toFixed(1);
            const cy = yScale(p.role_score).toFixed(1);
            const isPinned = state.frontierPinned && state.frontierPinned.model_id === p.model_id && state.frontierPinned.effort === p.effort;
            return `<circle
              class="scatter-point"
              cx="${cx}" cy="${cy}" r="${isPinned ? 6.5 : 4.5}"
              fill="${col}" stroke="var(--surface)" stroke-width="1.6"
              data-model="${esc(p.model_id)}"
              data-effort="${esc(p.effort)}"
              data-role="${esc(p.role)}"
              data-score="${p.role_score.toFixed(1)}"
              data-cost="${esc(fmtCost(p.cost))}"
              data-time="${esc(fmtTime(p.time))}"
              data-err="${esc(p.tool_error_pct != null ? fmtPct(p.tool_error_pct, 2) : "-")}"
              data-cx="${cx}" data-cy="${cy}"
            />`;
          })
          .join("");
        const lp = labelMap.get(mid);
        const label = lp
          ? `<text x="${lp.x.toFixed(1)}" y="${lp.y.toFixed(1)}" font-family="DM Sans, sans-serif" font-size="11.5" font-weight="500" fill="var(--ink)">${esc(prettyModelName(mid))}</text>`
          : "";
        return `<g class="scatter-curve${dimmed ? " dimmed" : ""}" data-curve-model="${esc(mid)}">${line}${dots}${label}</g>`;
      })
      .join("");

    const pinned = state.frontierPinned || activePareto[activePareto.length - 1] || filtered[0] || null;
    const pinBarHtml = pinned
      ? `<div class="scatter-pin-bar">
          <div class="pin-left">
            ${labSvg(pinned.family)}
            <strong>${esc(pinned.model_id)}</strong>
            <span class="effort-chip">${esc(pinned.effort)}</span>
            <span class="mono-muted">Best in @${esc(pinned.role)}</span>
          </div>
          <div class="pin-metrics">
            <span>Score <strong>${Number(pinned.role_score).toFixed(1)}</strong></span>
            <span>Cost <strong>${esc(fmtCost(pinned.cost))}</strong></span>
            <span>Time <strong>${esc(fmtTime(pinned.time))}</strong></span>
            <button type="button" class="link-btn" id="pin-inspect-role" data-role="${esc(pinned.role)}">Inspect @${esc(pinned.role)} &rarr;</button>
          </div>
        </div>`
      : "";

    const rq = state.frontierSearch.trim().toLowerCase();
    const visibleRailModels = allModels.filter((m) => !rq || m.model_id.toLowerCase().includes(rq));

    return `
      <div class="view-header">
        <div>
          <h1 class="view-title">${metric === "cost" ? "Cost vs <i>role score</i>" : "Time vs <i>role score</i>"}</h1>
          <p class="view-subtitle">
            ${state.frontierRole === "all" ? "All " + roles.length + " roles (peak role score per model &amp; effort)" : "Role @" + esc(state.frontierRole)}
            · ${esc(ldata ? ldata.label : state.lens)} · ${filtered.length} of ${rawPoints.length} candidates plotted
          </p>
        </div>
        <div class="view-controls">
          <div class="seg-group">
            <button type="button" class="seg-btn${metric === "cost" ? " active" : ""}" data-fmetric="cost">Cost vs score</button>
            <button type="button" class="seg-btn${metric === "time" ? " active" : ""}" data-fmetric="time">Time vs score</button>
          </div>
          <div class="seg-group">
            <button type="button" class="seg-btn${state.frontierScale === "linear" ? " active" : ""}" data-fscale="linear">Linear</button>
            <button type="button" class="seg-btn${state.frontierScale === "log" ? " active" : ""}" data-fscale="log">Log</button>
          </div>
        </div>
      </div>

      <div class="frontier-bar">
        <div class="role-pills">
          <button type="button" class="role-pill${state.frontierRole === "all" ? " active" : ""}" data-frole="all">All roles</button>
          ${roles.map((r) => `<button type="button" class="role-pill${state.frontierRole === r ? " active" : ""}" data-frole="${esc(r)}">@${esc(r)}</button>`).join("")}
        </div>
        <div class="preset-row">
          <button type="button" class="preset-chip${state.frontierPreset === "all" ? " active" : ""}" data-fpreset="all">All</button>
          <button type="button" class="preset-chip${state.frontierPreset === "pareto" ? " active" : ""}" data-fpreset="pareto">Pareto Only</button>
          <button type="button" class="preset-chip${state.frontierPreset === "free" ? " active" : ""}" data-fpreset="free">Free ($0)</button>
          <button type="button" class="preset-chip${state.frontierPreset === "fast" ? " active" : ""}" data-fpreset="fast">Fast (&le;3m)</button>
          <button type="button" class="custom-check${state.frontierPareto ? " checked" : ""}" id="toggle-pareto" style="margin-left:8px;">
            <span class="custom-check-box">${state.frontierPareto ? "&#10003;" : ""}</span>
            <span>Pareto line</span>
          </button>
        </div>
      </div>

      <div class="frontier-layout">
        <div class="surface-panel scatter-card">
          <svg class="scatter-svg" id="frontier-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Pareto frontier scatter plot">
            <text x="${padL}" y="16" font-family="IBM Plex Mono, monospace" font-size="11" fill="var(--muted)">Role score</text>
            ${yGridSvg}
            ${xGridSvg}
            <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="var(--ink)" stroke-width="1"/>
            <line id="xhair-x" x1="${padL}" y1="0" x2="${W - padR}" y2="0" stroke="var(--accent)" stroke-width="1" stroke-dasharray="2 3" opacity="0"/>
            <line id="xhair-y" x1="0" y1="${padT}" x2="0" y2="${H - padB}" stroke="var(--accent)" stroke-width="1" stroke-dasharray="2 3" opacity="0"/>
            ${paretoSvg}
            ${curvesSvg}
            <text x="${padL + plotW / 2}" y="${H - 12}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="11" fill="var(--muted)">
              ${metric === "cost" ? "Effective cost per turn (" + state.frontierScale + " scale)" : "Inference time per turn (" + state.frontierScale + " scale)"}
            </text>
          </svg>
          ${pinBarHtml}
        </div>

        <aside class="surface-panel frontier-rail">
          <div class="rail-head">
            <span class="rail-title">Models (${allModels.length})</span>
            <button type="button" class="mini-btn" id="frontier-reset">Reset</button>
          </div>
          <input type="search" class="rail-search" id="frontier-search" placeholder="Find models..." value="${esc(state.frontierSearch)}" />

          <div>
            <span class="sec-label" style="display:block;margin-bottom:7px;">Reasoning Effort</span>
            <div class="effort-toggles">
              ${EFFORT_ORDER.map(
                (eff) =>
                  `<button type="button" class="effort-toggle${state.frontierEfforts.has(eff) ? " active" : ""}" data-feffort="${eff}">${eff}</button>`
              ).join("")}
            </div>
          </div>

          <div class="model-checklist">
            ${visibleRailModels
              .map((m) => {
                const isHidden = state.frontierHiddenModels.has(m.model_id);
                return `<button type="button" class="model-check-row${isHidden ? " hidden-model" : ""}" data-fmodel="${esc(m.model_id)}">
                  <span class="model-check-left">${labSvg(m.family)}<span>${esc(m.model_id)}</span></span>
                  <span class="model-dot" style="background:${labColor(m.family)}"></span>
                </button>`;
              })
              .join("")}
          </div>
        </aside>
      </div>
    `;
  }

  function bindFrontierEvents() {
    document.querySelectorAll("[data-fmetric]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.frontierMetric = btn.dataset.fmetric;
        state.frontierPinned = null;
        render();
      })
    );
    document.querySelectorAll("[data-fscale]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.frontierScale = btn.dataset.fscale;
        render();
      })
    );
    document.querySelectorAll("[data-frole]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.frontierRole = btn.dataset.frole;
        state.frontierPinned = null;
        render();
      })
    );
    document.querySelectorAll("[data-fpreset]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.frontierPreset = btn.dataset.fpreset;
        render();
      })
    );
    const togglePareto = document.getElementById("toggle-pareto");
    if (togglePareto) {
      togglePareto.addEventListener("click", () => {
        state.frontierPareto = !state.frontierPareto;
        render();
      });
    }
    const resetBtn = document.getElementById("frontier-reset");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        state.frontierHiddenModels.clear();
        state.frontierEfforts = new Set(EFFORT_ORDER);
        state.frontierPreset = "all";
        state.frontierSearch = "";
        state.frontierRole = "all";
        state.frontierPinned = null;
        render();
      });
    }
    document.querySelectorAll("[data-feffort]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const eff = btn.dataset.feffort;
        if (state.frontierEfforts.has(eff)) state.frontierEfforts.delete(eff);
        else state.frontierEfforts.add(eff);
        render();
      })
    );

    const setHoverModel = (mid) => {
      document.querySelectorAll(".scatter-curve").forEach((g) => {
        g.classList.toggle("dimmed", Boolean(mid) && g.dataset.curveModel !== mid);
      });
    };

    document.querySelectorAll("[data-fmodel]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = btn.dataset.fmodel;
        if (state.frontierHiddenModels.has(m)) state.frontierHiddenModels.delete(m);
        else state.frontierHiddenModels.add(m);
        render();
      });
      btn.addEventListener("mouseenter", () => setHoverModel(btn.dataset.fmodel));
      btn.addEventListener("mouseleave", () => setHoverModel(null));
    });

    const xhX = document.getElementById("xhair-x");
    const xhY = document.getElementById("xhair-y");

    document.querySelectorAll(".scatter-point").forEach((pt) => {
      pt.addEventListener("mouseenter", (e) => {
        setHoverModel(pt.dataset.model);
        if (xhX && xhY) {
          xhX.setAttribute("y1", pt.dataset.cy);
          xhX.setAttribute("y2", pt.dataset.cy);
          xhX.setAttribute("opacity", "0.5");
          xhY.setAttribute("x1", pt.dataset.cx);
          xhY.setAttribute("x2", pt.dataset.cx);
          xhY.setAttribute("opacity", "0.5");
        }
        showTooltip(
          e,
          `<div class="tt-title">${esc(pt.dataset.model)} (${esc(pt.dataset.effort)})</div>
           <div class="tt-mono">Role @${esc(pt.dataset.role)} · Score ${esc(pt.dataset.score)}<br/>Cost ${esc(pt.dataset.cost)} · Time ${esc(pt.dataset.time)} · Err ${esc(pt.dataset.err)}</div>`
        );
      });
      pt.addEventListener("mousemove", (e) => {
        showTooltip(
          e,
          `<div class="tt-title">${esc(pt.dataset.model)} (${esc(pt.dataset.effort)})</div>
           <div class="tt-mono">Role @${esc(pt.dataset.role)} · Score ${esc(pt.dataset.score)}<br/>Cost ${esc(pt.dataset.cost)} · Time ${esc(pt.dataset.time)} · Err ${esc(pt.dataset.err)}</div>`
        );
      });
      pt.addEventListener("mouseleave", () => {
        setHoverModel(null);
        if (xhX && xhY) {
          xhX.setAttribute("opacity", "0");
          xhY.setAttribute("opacity", "0");
        }
        hideTooltip();
      });
      pt.addEventListener("click", () => {
        const all = collectFrontierPoints();
        state.frontierPinned = all.find((p) => p.model_id === pt.dataset.model && p.effort === pt.dataset.effort) || null;
        render();
      });
    });

    const pinBtn = document.getElementById("pin-inspect-role");
    if (pinBtn) {
      pinBtn.addEventListener("click", () => {
        state.selectedRole = pinBtn.dataset.role;
        state.selectedCandidateIdx = 0;
        state.view = "lineup";
        render();
      });
    }

    const fSearch = document.getElementById("frontier-search");
    if (fSearch) {
      fSearch.addEventListener("input", () => {
        state.frontierSearch = fSearch.value;
        const pos = fSearch.selectionStart;
        render();
        const next = document.getElementById("frontier-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      });
    }
  }

  /* ======================== VIEW 3: DOSSIERS ======================== */

  function renderDossiersView() {
    const dossiers = Object.values(state.bundle.dossiers || {});
    const enriched = dossiers.map((d) => {
      const ev = d.evidence || [];
      const avgSent = ev.length ? ev.reduce((s, e) => s + Number(e.sentiment || 0), 0) / ev.length : 0;
      const flags = dedupeHumanFlags(ev.flatMap((e) => e.caution_flags || []));
      const hasAccepted = ev.some((e) => e.tier === "accepted");
      const fam = (d.model_id || "").split("-")[0];
      return { ...d, ev, avgSent, flags, hasAccepted, fam };
    });

    const q = state.dossierSearch.trim().toLowerCase();
    const filtered = enriched
      .filter((d) => {
        if (state.dossierFilter === "cautions" && !d.flags.length) return false;
        if (state.dossierFilter === "positive" && d.avgSent < 0.35) return false;
        if (state.dossierFilter === "negative" && d.avgSent >= 0.35) return false;
        if (state.dossierFilter === "accepted" && !d.hasAccepted) return false;
        if (q) {
          const hay = [d.model_id, ...d.flags, ...d.ev.map((e) => e.title + " " + e.summary + " " + e.source_id)]
            .join(" ")
            .toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => b.ev.length - a.ev.length || a.model_id.localeCompare(b.model_id));

    const cardsHtml = filtered
      .map((d) => {
        const sentPct = Math.round(((d.avgSent + 1) / 2) * 100);
        const sentColor = d.avgSent >= 0.35 ? "var(--good)" : d.avgSent <= 0 ? "var(--danger)" : "var(--warn)";
        const flagsHtml = d.flags.length
          ? `<div class="flag-chips">${d.flags.slice(0, 6).map((f) => `<span class="flag-chip">${esc(f)}</span>`).join("")}</div>`
          : `<span class="caution-badge clean">Clean · no caution flags</span>`;
        const evHtml = d.ev
          .slice(0, 3)
          .map(
            (e) => `
            <div class="evidence-item">
              <div class="evidence-meta">
                <span><span class="source-badge ${e.tier === "accepted" ? "accepted" : ""}">${esc(e.source_id)}</span> · ${esc(e.published_at || "")}</span>
                <span class="num">${e.sentiment != null ? (e.sentiment >= 0 ? "+" : "") + Number(e.sentiment).toFixed(2) : ""}</span>
              </div>
              ${
                e.url
                  ? `<a class="evidence-title" href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.title || "Source evidence")} &nearr;</a>`
                  : `<span class="evidence-title">${esc(e.title || "Source evidence")}</span>`
              }
              <p class="evidence-summary">${esc(e.summary || "")}</p>
            </div>`
          )
          .join("");
        return `
          <article class="surface-panel dossier-card">
            <div class="dossier-top">
              <div>
                <div class="dossier-model">${labSvg(d.fam)}<span>${esc(d.model_id)}</span></div>
                <div class="dossier-sub">${d.ev.length} cited source${d.ev.length === 1 ? "" : "s"}</div>
              </div>
              <div class="sentiment-box">
                <span class="sentiment-num num" style="color:${sentColor}">${d.avgSent >= 0 ? "+" : ""}${d.avgSent.toFixed(2)}</span>
                <div class="sentiment-meter"><div class="sentiment-fill" style="left:0;width:${sentPct}%;background:${sentColor}"></div></div>
              </div>
            </div>
            ${flagsHtml}
            <div class="evidence-list">${evHtml}</div>
          </article>`;
      })
      .join("");

    return `
      <div class="view-header">
        <div>
          <h1 class="view-title">Qualitative <i>dossiers</i></h1>
          <p class="view-subtitle">Point-in-time reviews, transcripts, and launch threads from Theo (t3.gg), Simon Willison, and Hacker News.</p>
        </div>
        <div class="search-box">
          <input type="search" class="search-input" id="dossier-search" placeholder="Search models or quotes..." value="${esc(state.dossierSearch)}" />
        </div>
      </div>

      <div class="filter-strip">
        <div class="preset-row">
          <button type="button" class="preset-chip${state.dossierFilter === "all" ? " active" : ""}" data-dfilter="all">All (${enriched.length})</button>
          <button type="button" class="preset-chip${state.dossierFilter === "accepted" ? " active" : ""}" data-dfilter="accepted">Accepted Tier</button>
          <button type="button" class="preset-chip${state.dossierFilter === "cautions" ? " active" : ""}" data-dfilter="cautions">With Cautions</button>
          <button type="button" class="preset-chip${state.dossierFilter === "positive" ? " active" : ""}" data-dfilter="positive">Positive (&ge;0.35)</button>
          <button type="button" class="preset-chip${state.dossierFilter === "negative" ? " active" : ""}" data-dfilter="negative">Mixed / Negative</button>
        </div>
        <span class="sec-note">Showing ${filtered.length} models</span>
      </div>

      <div class="dossier-grid">
        ${cardsHtml || '<div class="surface-panel" style="padding:28px;grid-column:1/-1;text-align:center;color:var(--muted);">No dossiers match your current filter.</div>'}
      </div>
    `;
  }

  function bindDossierEvents() {
    document.querySelectorAll("[data-dfilter]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.dossierFilter = btn.dataset.dfilter;
        render();
      })
    );
    const ds = document.getElementById("dossier-search");
    if (ds) {
      ds.addEventListener("input", () => {
        state.dossierSearch = ds.value;
        const pos = ds.selectionStart;
        render();
        const next = document.getElementById("dossier-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      });
    }
  }

  /* ======================== VIEW 4: REPLAY ======================== */

  function renderReplayView() {
    const rep = state.bundle.replay || {};
    const summary = rep.summary || {};
    const records = rep.records || [];

    const modes = [
      { key: "3A", label: "3A · Deterministic + Cited Flags", desc: "Pure benchmark gates, anti-overthinking ban, and cited qualitative caution flags.", active: true },
      { key: "3B", label: "3B · Bounded +/-3pt Nudge", desc: "Deterministic base with bounded +/-3pt qualitative nudge and incumbent hysteresis.", active: false },
      { key: "3C", label: "3C · Blind LLM Synthesis", desc: "Anonymized LLM synthesis weighing benchmark scores and point-in-time dossiers.", active: false },
    ];

    const modeCardsHtml = modes
      .map((m) => {
        const s = summary[m.key];
        if (!s) return "";
        return `
          <div class="surface-panel mode-card${m.active ? " winner" : ""}">
            <div class="mode-card-top">
              <span class="mode-id">${esc(m.label)}</span>
              ${m.active ? '<span class="active-tag">ACTIVE ON MASTER</span>' : ""}
            </div>
            <div class="mode-f1 num">${s.f1.toFixed(3)} <span style="font-family:var(--font-mono);font-size:12px;color:var(--muted);">F1</span></div>
            <p class="mode-desc" style="margin:0;">${esc(m.desc)}</p>
            <div class="metric-bars">
              <div class="metric-bar-row"><span>Precision</span><span class="metric-track"><span class="metric-fill" style="width:${Math.round(s.precision * 100)}%"></span></span><span class="num">${s.precision.toFixed(3)}</span></div>
              <div class="metric-bar-row"><span>Recall</span><span class="metric-track"><span class="metric-fill" style="width:${Math.round(s.recall * 100)}%"></span></span><span class="num">${s.recall.toFixed(3)}</span></div>
            </div>
            <div class="mode-tallies">
              <span>TP <strong>${s.tp}</strong></span>
              <span>FP <strong>${s.fp}</strong></span>
              <span>TN <strong>${s.tn}</strong></span>
              <span>FN <strong>${s.fn}</strong></span>
            </div>
          </div>`;
      })
      .join("");

    const filtered = records.filter((rec) => {
      if (state.replayFilter === "keepers") return rec.hindsight_keeper;
      if (state.replayFilter === "dossiers") return rec.has_pit_dossier;
      if (state.replayFilter === "diff") {
        const d = rec.decisions || {};
        const a = d["3A"] && d["3A"].accepted;
        const b = d["3B"] && d["3B"].accepted;
        const c = d["3C"] && d["3C"].accepted;
        return !(a === b && b === c);
      }
      return true;
    });

    const badgeFor = (rec, modeKey) => {
      const dec = (rec.decisions || {})[modeKey];
      if (!dec) return "-";
      const acc = Boolean(dec.accepted);
      const truth = Boolean(rec.hindsight_keeper);
      const cls = acc && truth ? "tp" : !acc && !truth ? "tn" : acc && !truth ? "fp" : "fn";
      const txt = acc ? (truth ? "ACCEPT" : "FP") : truth ? "FN" : "SKIP";
      return `<span class="verdict-pill ${cls}" title="${esc(dec.reason || "")}">${txt}</span>`;
    };

    const rowsHtml = filtered
      .map(
        (r) => `
        <tr>
          <td class="mono-muted num">${esc(r.release_date || "")}</td>
          <td><span class="model-line">${labSvg(r.lab)}<span style="font-family:var(--font-mono);font-size:12.5px;">${esc(r.model_id)}</span></span></td>
          <td class="c">${r.has_pit_dossier ? `<span class="caution-badge clean">${r.pit_evidence_count || 1} cite${(r.pit_evidence_count || 1) === 1 ? "" : "s"}</span>` : '<span class="mono-muted">none</span>'}</td>
          <td class="c">${r.hindsight_keeper ? '<span class="verdict-pill tp">KEEPER</span>' : '<span class="verdict-pill tn">PASS</span>'}</td>
          <td class="c">${badgeFor(r, "3A")}</td>
          <td class="c">${badgeFor(r, "3B")}</td>
          <td class="c">${badgeFor(r, "3C")}</td>
          <td class="mono-muted col-hide-sm">${esc((r.hindsight_top2_roles || []).map((x) => "@" + x).join(", ") || "-")}</td>
        </tr>`
      )
      .join("");

    return `
      <div class="view-header">
        <div>
          <h1 class="view-title">Historical <i>replay</i> backtest</h1>
          <p class="view-subtitle">
            ${rep.releases_tested || records.length} point-in-time releases (${rep.releases_with_pit_dossiers || 0} with cited dossiers), brand names stripped during LLM synthesis, scored against hindsight ground truth.
          </p>
        </div>
      </div>

      <div class="mode-cards">${modeCardsHtml}</div>

      <div class="surface-panel matrix-panel">
        <div class="matrix-toolbar">
          <div class="matrix-heading">
            <h3 class="matrix-title">Release-by-Release Audit</h3>
            <span class="matrix-sub">Lens: ${esc(rep.lens || "subs-standard")} · Snapshot ${esc(rep.snapshot_date || "")}</span>
          </div>
          <div class="preset-row">
            <button type="button" class="preset-chip${state.replayFilter === "all" ? " active" : ""}" data-rfilter="all">All (${records.length})</button>
            <button type="button" class="preset-chip${state.replayFilter === "keepers" ? " active" : ""}" data-rfilter="keepers">Hindsight Keepers</button>
            <button type="button" class="preset-chip${state.replayFilter === "diff" ? " active" : ""}" data-rfilter="diff">Disagreements</button>
            <button type="button" class="preset-chip${state.replayFilter === "dossiers" ? " active" : ""}" data-rfilter="dossiers">With Dossiers</button>
          </div>
        </div>
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Released</th>
                <th>Model</th>
                <th class="c">PIT Dossier</th>
                <th class="c">Hindsight</th>
                <th class="c">3A</th>
                <th class="c">3B</th>
                <th class="c">3C</th>
                <th class="col-hide-sm">Hindsight Roles</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  function bindReplayEvents() {
    document.querySelectorAll("[data-rfilter]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.replayFilter = btn.dataset.rfilter;
        render();
      })
    );
  }

  /* ======================== VIEW 5: STAGING & PIPELINE ======================== */

  function renderStagingView() {
    const lu = activeLineup();
    const staging = lu.staging_candidates || [];
    const tiers = (state.bundle.sources && state.bundle.sources.tiers) || {};

    const rowsHtml = staging
      .map((s) => {
        const cov = Number(s.coverage_pct || 0);
        const low = cov < 60;
        const reasons = (s.quarantine_reasons || []).join("; ") || "ready";
        const displayName = s.name || s.model_id;
        const showSlug = s.name && s.model_id && s.name.toLowerCase() !== String(s.model_id).toLowerCase();
        return `
          <tr>
            <td><span class="model-line">${labSvg(s.lab)}<span><strong style="font-weight:600;font-size:13px;">${esc(displayName)}</strong>${showSlug ? ` <span class="mono-muted" style="font-size:11px;">(${esc(s.model_id)})</span>` : ""}</span></span></td>
            <td class="mono-muted">${esc(s.lab || "")}</td>
            <td class="mono-muted num">${esc(s.release_date || "")}</td>
            <td class="r mono-muted num">${s.aa_score != null ? Number(s.aa_score).toFixed(1) : "-"}</td>
            <td>
              <div class="cov-cell">
                <div class="cov-track">
                  <div class="cov-fill${low ? " low" : ""}" style="width:${Math.min(100, Math.round(cov))}%"></div>
                  <div class="cov-gate-mark" title="60% promotion floor"></div>
                </div>
                <span class="mono-muted num">${Math.round(cov)}%</span>
              </div>
            </td>
            <td class="c"><span class="caution-badge ${s.status === "ready_for_sort" ? "clean" : "warn"}">${esc(s.status)}</span></td>
            <td class="mono-muted col-hide-sm">${esc(reasons)}</td>
          </tr>`;
      })
      .join("");

    const tierConfigs = [
      { key: "accepted", title: "Accepted Sources", weight: "Weight 1.0x · Triggers dispatch" },
      { key: "provisional", title: "Provisional Sources", weight: "Weight 0.4x - 0.5x · Cited only" },
      { key: "candidate", title: "Candidate Sources", weight: "Weight 0.0x · Passive watch" },
    ];

    const tiersHtml = tierConfigs
      .map((tc) => {
        const td = tiers[tc.key] || {};
        const items = [...(td.quantitative || []), ...(td.qualitative || [])];
        return `
          <div class="surface-panel tier-card">
            <div>
              <span class="sec-label">${esc(tc.weight)}</span>
              <h3 class="matrix-title" style="margin-top:4px;">${esc(tc.title)}</h3>
              <p class="matrix-sub" style="margin:4px 0 0;">${esc(td.description || "")}</p>
            </div>
            <div class="tier-list">
              ${items
                .map(
                  (it) => `
                <div class="tier-row">
                  <span>${esc(it.name || it.id)}</span>
                  <span class="mono-muted num">${it.weight != null ? Number(it.weight).toFixed(1) + "x" : "-"}</span>
                </div>`
                )
                .join("")}
            </div>
          </div>`;
      })
      .join("");

    return `
      <div class="view-header">
        <div>
          <h1 class="view-title">Staging &amp; live <i>pipeline</i></h1>
          <p class="view-subtitle">How Day-0 releases move from launch detection through deterministic gates into <code>master</code> and <code>accepted</code>.</p>
        </div>
      </div>

      <section class="pipeline-strip" aria-label="Update pipeline stages">
        <div class="pipe-step">
          <span class="pipe-num">01 / WATCH</span>
          <span class="pipe-title">2-Node HA Watcher</span>
          <span class="pipe-desc">Staggered ETag polling (~45s effective latency) across OpenRouter, MyPriors, and YouTube.</span>
        </div>
        <div class="pipe-step">
          <span class="pipe-num">02 / DISPATCH</span>
          <span class="pipe-title">GitHub Actions</span>
          <span class="pipe-desc">Triggers only when a real catalog, snapshot, or accepted-source change lands.</span>
        </div>
        <div class="pipe-step">
          <span class="pipe-num">03 / GATE</span>
          <span class="pipe-title">Deterministic Checks</span>
          <span class="pipe-desc">50% combined coverage floor, &le;1.5% tool-error ceiling, cost caps, and effort-regression ban.</span>
        </div>
        <div class="pipe-step">
          <span class="pipe-num">04 / LIVE</span>
          <span class="pipe-title">master Branch</span>
          <span class="pipe-desc">Auto-commits updated JSON, YAML, README, and web explorer immediately.</span>
        </div>
        <div class="pipe-step">
          <span class="pipe-num">05 / VERIFY</span>
          <span class="pipe-title">accepted Branch</span>
          <span class="pipe-desc">Rolling promotion PR merges into production picks only after review.</span>
        </div>
      </section>

      <div class="surface-panel matrix-panel">
        <div class="matrix-toolbar">
          <div class="matrix-heading">
            <h3 class="matrix-title">Day-0 Quarantine Queue (${staging.length})</h3>
            <span class="matrix-sub">Recent frontier models held back until benchmark coverage crosses the 60% vertical gate mark and tool errors stay &le;1.5%.</span>
          </div>
        </div>
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>Lab</th>
                <th>Released</th>
                <th class="r">AA Score</th>
                <th>Coverage (60% gate)</th>
                <th class="c">Status</th>
                <th class="col-hide-sm">Gate Notes</th>
              </tr>
            </thead>
            <tbody>
              ${rowsHtml || '<tr><td colspan="7" class="mono-muted" style="padding:24px;text-align:center;">No models currently quarantined.</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>

      <section class="tiers-grid">${tiersHtml}</section>
    `;
  }

  /* ======================== BOOTSTRAP & GLOBAL EVENTS ======================== */

  function initGlobalEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.view = btn.dataset.view;
        render();
      });
    });

    const brand = document.getElementById("brand-home");
    if (brand) {
      brand.addEventListener("click", (e) => {
        e.preventDefault();
        state.view = "lineup";
        render();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }

    document.querySelectorAll("#channel-control .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        state.channel = btn.dataset.channel;
        state.selectedCandidateIdx = 0;
        render();
      });
    });

    document.querySelectorAll("#lens-control .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.lens = btn.dataset.lens;
        state.selectedCandidateIdx = 0;
        state.frontierPinned = null;
        render();
      });
    });

    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", toggleTheme);
    }

    document.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if (e.key === "Escape") e.target.blur();
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "/") {
        e.preventDefault();
        const inp = document.querySelector("#lineup-search, #frontier-search, #dossier-search");
        if (inp) inp.focus();
      } else if (e.key >= "1" && e.key <= "5") {
        state.view = VIEW_ORDER[Number(e.key) - 1];
        render();
      } else if (e.key === "d") {
        toggleTheme();
      } else if (e.key === "m") {
        const hasAcc = Boolean(state.bundle && state.bundle.channels && state.bundle.channels.accepted);
        if (hasAcc) {
          state.channel = state.channel === "master" ? "accepted" : "master";
          state.selectedCandidateIdx = 0;
          render();
        }
      } else if ((e.key === "j" || e.key === "k") && state.view === "lineup") {
        const roles = orderedRoles((activeLensData() || {}).roles || {});
        const idx = roles.indexOf(state.selectedRole);
        if (idx !== -1 && roles.length) {
          const nextIdx = e.key === "j" ? (idx + 1) % roles.length : (idx - 1 + roles.length) % roles.length;
          state.selectedRole = roles[nextIdx];
          state.selectedCandidateIdx = 0;
          state.flagsExpanded = false;
          render();
        }
      }
    });
  }

  function toggleTheme() {
    const cur = document.documentElement.getAttribute("data-theme") || "light";
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      if (window.localStorage) localStorage.setItem("closura-lineup-theme", next);
    } catch (_) {}
  }

  async function boot() {
    initGlobalEvents();
    if (window.__LINEUP_BUNDLE__) {
      state.bundle = window.__LINEUP_BUNDLE__;
      render();
      return;
    }
    try {
      const res = await fetch("data/lineup-bundle.json");
      state.bundle = await res.json();
      render();
    } catch (err) {
      const root = document.getElementById("app-root");
      if (root) {
        root.innerHTML = `<div class="loading-state">Failed to load lineup bundle: ${esc(err.message)}</div>`;
      }
    }
  }

  boot();
})();

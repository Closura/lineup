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
  };

  const ROLE_ORDER = [
    "advisor",
    "heavy",
    "daily",
    "small",
    "design",
    "3d",
    "writing",
    "review",
    "finance",
    "sre",
  ];

  const EFFORT_ORDER = ["minimal", "low", "medium", "high", "xhigh", "max"];

  const state = {
    bundle: null,
    view: "lineup",
    channel: "master",
    lens: "subs-standard",
    selectedRole: "advisor",
    selectedCandidateIdx: 0,
    barMode: "roles", // "roles" | "candidates"
    search: "",
    // Frontier view state
    frontierRole: "all",
    frontierMetric: "cost", // "cost" | "time"
    frontierScale: "log", // "log" | "linear"
    frontierPareto: true,
    frontierHiddenModels: new Set(),
    frontierEfforts: new Set(EFFORT_ORDER),
    frontierSearch: "",
    // Dossier view state
    dossierFilter: "all", // "all" | "cautions" | "negative" | "positive" | "accepted"
    dossierSearch: "",
    // Replay view state
    replayFilter: "all", // "all" | "keepers" | "diff" | "dossiers"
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
    const key = String(family || "").toLowerCase();
    return LAB_COLORS[key] || "var(--lab-default)";
  }

  function labSvg(family) {
    const key = String(family || "").toLowerCase();
    const color = labColor(key);
    if (key === "claude" || key === "anthropic") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="currentColor"><path d="M5.2 2.5h1.9l3.7 11H8.9l-.8-2.6H4.2l-.8 2.6H1.6l3.6-11Zm2.3 6.8L6.15 4.9 4.8 9.3h2.7ZM10.4 2.5h1.8l2.5 11h-1.8l-2.5-11Z"/></svg></span>`;
    }
    if (key === "openai") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35"><circle cx="8" cy="8" r="5.6"/><path d="M8 2.4v11.2M3.15 5.2l9.7 5.6M12.85 5.2l-9.7 5.6"/></svg></span>`;
    }
    if (key === "gemini" || key === "google") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="currentColor"><path d="M8 1.4c.55 3.65 2.95 6.05 6.6 6.6-3.65.55-6.05 2.95-6.6 6.6-.55-3.65-2.95-6.05-6.6-6.6 3.65-.55 6.05-2.95 6.6-6.6Z"/></svg></span>`;
    }
    if (key === "deepseek") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M2.2 10.2c1.8-4.8 6.4-6.4 10.2-3.2 1.2 1 1.6 2.5.8 3.6-.9 1.2-3.1 1.4-5.4.8-2.1-.5-3.7.1-5.6-1.2Z"/></svg></span>`;
    }
    if (key === "meta") {
      return `<span class="lab-mark" style="color:${color}" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M2.2 9.2c0-2.6 1.5-4.4 3.1-4.4 1.5 0 2.7 1.8 2.7 3.2s1.2 3.2 2.7 3.2c1.6 0 3.1-1.8 3.1-4.4 0-2.6-1.5-4.4-3.1-4.4-1.5 0-2.7 1.8-2.7 3.2S6.8 8.8 5.3 8.8c-1.6 0-3.1-1.8-3.1-4.4Z" transform="translate(0 1.4)"/></svg></span>`;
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
    const keys = Object.keys(rolesMap || {});
    return keys.sort((a, b) => {
      const ia = ROLE_ORDER.indexOf(a);
      const ib = ROLE_ORDER.indexOf(b);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });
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
        `Closura Lineup · Snapshot ${lu.snapshot_date} · Channel ${state.channel} · Mode ${lu.synthesis_mode}` +
        (diffs.length ? ` · ${diffs.length} master/accepted diffs` : " · master and accepted in sync");
    }
  }

  /* ======================== VIEW 1: LINEUP ======================== */

  function renderLineupView() {
    const lu = activeLineup();
    const ldata = activeLensData();
    const rolesMap = (ldata && ldata.roles) || {};
    const roles = orderedRoles(rolesMap);
    if (!rolesMap[state.selectedRole] && roles.length) {
      state.selectedRole = roles[0];
    }

    const diffs = (state.bundle.channel_diffs || []).filter((d) => d.lens === state.lens);
    const diffRoles = new Set(diffs.map((d) => d.role));
    const dossierCount = Object.keys(state.bundle.dossiers || {}).length;
    const stagingCount = (lu.staging_candidates || []).length;

    const q = state.search.trim().toLowerCase();
    const filteredRoles = roles.filter((r) => {
      if (!q) return true;
      const rd = rolesMap[r];
      const top = (rd.candidates || [])[0];
      return (
        r.toLowerCase().includes(q) ||
        String(rd.summary || "").toLowerCase().includes(q) ||
        (top && String(top.model_id || "").toLowerCase().includes(q)) ||
        (top && String(top.family || "").toLowerCase().includes(q))
      );
    });

    const syncPill = state.bundle.channels.accepted
      ? diffs.length
        ? `<span class="inline-pill accent">${diffs.length} pending PR</span>`
        : `<span class="inline-pill good">master = accepted</span>`
      : "";

    return `
      <section class="view-head">
        <div class="view-title-block">
          <h1 class="view-title">${esc(ldata.label)}</h1>
          <div class="view-subtitle">
            <span>Snapshot <code class="num">${esc(lu.snapshot_date)}</code></span>
            <span>Branch <code>${esc(state.channel)}</code></span>
            <span>Synthesis <code>${esc(lu.synthesis_mode)}</code></span>
            <span class="num">${roles.length} roles · ${dossierCount} dossiers · ${stagingCount} staged</span>
            ${syncPill}
          </div>
        </div>
        <div class="view-actions">
          <div class="search-wrap">
            <input
              type="search"
              id="lineup-search"
              class="search-input"
              placeholder="Filter roles or models..."
              value="${esc(state.search)}"
              aria-label="Filter roles or models"
            />
            <span class="search-kbd">/</span>
          </div>
        </div>
      </section>

      <div class="workspace-grid">
        <div class="main-pane">
          ${renderPriorsBarChart(rolesMap, roles)}
          <div class="mobile-inspect-bar">
            <span>Selected: <code>@${esc(state.selectedRole)}</code></span>
            <button type="button" class="mobile-inspect-btn" id="mobile-jump-inspector">Inspect role ↓</button>
          </div>
          ${renderLineupTable(rolesMap, filteredRoles, diffRoles)}
        </div>
        <aside class="inspector-pane" id="role-inspector" aria-label="Role inspector">
          ${renderRoleInspector(rolesMap[state.selectedRole], state.selectedRole, lu)}
        </aside>
      </div>
    `;
  }

  function renderPriorsBarChart(rolesMap, roles) {
    let items = [];
    if (state.barMode === "roles") {
      items = roles.map((rname) => {
        const cands = (rolesMap[rname] && rolesMap[rname].candidates) || [];
        const top = cands[0] || null;
        return {
          key: rname,
          isSelected: rname === state.selectedRole,
          score: top ? Number(top.role_score) : 0,
          family: top ? top.family : "default",
          topLabel: "@" + rname,
          modelLabel: top ? prettyModelName(top.model_id) : "None",
          effortLabel: top ? top.effort : "-",
          dataAttr: `data-bar-role="${esc(rname)}"`,
          empty: !top,
        };
      });
    } else {
      const cands = ((rolesMap[state.selectedRole] && rolesMap[state.selectedRole].candidates) || []).slice(0, 10);
      items = cands.map((c, idx) => ({
        key: `${c.model_id}@${c.effort}`,
        isSelected: idx === state.selectedCandidateIdx,
        score: Number(c.role_score),
        family: c.family,
        topLabel: "#" + (idx + 1),
        modelLabel: prettyModelName(c.model_id),
        effortLabel: `${c.effort} · ${fmtCost(c.effective_cents_per_turn)}`,
        dataAttr: `data-bar-cand="${idx}"`,
        empty: false,
      }));
    }

    const maxScore = Math.max(100, ...items.map((i) => i.score || 0));

    return `
      <div class="bar-section">
        <div class="section-toolbar">
          <div class="section-label">
            <span>${state.barMode === "roles" ? "Role Frontier Scores" : `@${esc(state.selectedRole)} Candidate Ladder`}</span>
            <span class="section-hint">${state.barMode === "roles" ? "Click any bar to inspect role" : "Click any bar to inspect provider IDs"}</span>
          </div>
          <div class="sub-tabs" role="tablist">
            <button type="button" class="sub-tab ${state.barMode === "roles" ? "active" : ""}" data-barmode="roles">All 10 Roles</button>
            <button type="button" class="sub-tab ${state.barMode === "candidates" ? "active" : ""}" data-barmode="candidates">@${esc(state.selectedRole)} Ladder</button>
          </div>
        </div>
        <div class="priors-bars-wrap">
        <div class="priors-bars">
          ${items
            .map((item) => {
              const h = item.empty ? 4 : Math.max(10, Math.round((item.score / maxScore) * 132));
              const color = item.empty ? "var(--hair)" : labColor(item.family);
              return `
                <button type="button" class="bar-col ${item.isSelected ? "selected" : ""}" ${item.dataAttr}>
                  <div class="bar-plot">
                    <span class="bar-score num">${item.empty ? "-" : item.score.toFixed(1)}</span>
                    <div class="bar-fill" style="height:${h}px;background:${color}"></div>
                  </div>
                  <div class="bar-foot">
                    <span class="bar-role">${esc(item.topLabel)}</span>
                    ${item.empty ? "" : labSvg(item.family)}
                    <span class="bar-model" title="${esc(item.modelLabel)}">${esc(item.modelLabel)}</span>
                    <span class="bar-effort">${esc(item.effortLabel)}</span>
                  </div>
                </button>
              `;
            })
            .join("")}
        </div>
        </div>
      </div>
    `;
  }

  function renderLineupTable(rolesMap, filteredRoles, diffRoles) {
    if (!filteredRoles.length) {
      return `<div class="loading-state">No roles match "${esc(state.search)}".</div>`;
    }

    const rows = filteredRoles
      .map((rname) => {
        const rd = rolesMap[rname];
        const cands = rd.candidates || [];
        const top = cands[0];
        const isSel = rname === state.selectedRole;
        const layerLabel = rd.layer === "A" ? "Core" : "Specialist";
        const diffMark = diffRoles.has(rname) ? `<span class="diff-badge">diff</span>` : "";

        if (!top) {
          return `
            <tr class="${isSel ? "selected" : ""}" data-select-role="${esc(rname)}">
              <td><div class="role-cell"><span class="role-tag">@${esc(rname)}</span><span class="role-layer">${layerLabel}</span></div></td>
              <td colspan="7" style="color:var(--muted);font-style:italic">No eligible model clears lens gates</td>
            </tr>
          `;
        }

        const runner = cands.find((c) => c.model_id !== top.model_id) || cands[1] || null;
        const flags = top.caution_flags || [];
        const flagHtml = flags.length
          ? `<span class="flag-chip ${flags.length >= 6 ? "danger" : "warn"}">${flags.length} flags</span>`
          : `<span class="flag-chip clean">clean</span>`;
        const barW = Math.min(100, Math.max(8, Number(top.role_score || 0)));

        return `
          <tr class="${isSel ? "selected" : ""}" data-select-role="${esc(rname)}">
            <td>
              <div class="role-cell">
                <span class="role-tag">@${esc(rname)}</span>
                <span class="role-layer">${layerLabel}</span>
              </div>
            </td>
            <td>
              <div class="model-cell">
                ${labSvg(top.family)}
                <div class="model-name-wrap">
                  <span class="model-name">${esc(top.model_id)}</span>
                  ${diffMark}
                </div>
                <div class="score-underline"><span style="width:${barW}%;background:${labColor(top.family)}"></span></div>
              </div>
            </td>
            <td><span class="effort-tag">${esc(top.effort)}</span></td>
            <td class="num"><strong>${Number(top.role_score).toFixed(1)}</strong></td>
            <td class="num">${esc(fmtCost(top.effective_cents_per_turn))}</td>
            <td class="num col-hide-sm">${esc(fmtTime(top.minutes_per_turn))}</td>
            <td class="num col-hide-sm">${esc(fmtPct(top.tool_error_pct, 2))}</td>
            <td class="col-hide-sm">${flagHtml}</td>
            <td class="runner-up col-hide-sm">${runner ? `${esc(runner.model_id)} <span style="opacity:.7">${esc(runner.effort)}</span>` : "n/a"}</td>
          </tr>
        `;
      })
      .join("");

    return `
      <div class="table-wrap">
        <table class="data-table clickable">
          <thead>
            <tr>
              <th>Role</th>
              <th>#1 Pick</th>
              <th>Effort</th>
              <th class="num">Score</th>
              <th class="num">Cost</th>
              <th class="num col-hide-sm">Time</th>
              <th class="num col-hide-sm">Tool Err</th>
              <th class="col-hide-sm">Caution</th>
              <th class="col-hide-sm">Runner-Up</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
  }

  function renderRoleInspector(rdata, rname, lu) {
    if (!rdata) return `<div class="loading-state">Select a role to inspect.</div>`;
    const meta = ((state.bundle.roles_meta || {}).roles || {})[rname] || {};
    const cands = rdata.candidates || [];
    if (state.selectedCandidateIdx >= cands.length) state.selectedCandidateIdx = 0;
    const cand = cands[state.selectedCandidateIdx] || null;
    const modelMeta = cand ? (lu.models || {})[cand.model_id] || {} : {};
    const ctx = modelMeta.context || {};
    const dossier = cand ? (state.bundle.dossiers || {})[cand.model_id] || null : null;

    const costCap = meta.max_effective_cents_per_turn ? meta.max_effective_cents_per_turn[state.lens] : null;
    const weights = meta.weights || {};
    const totalW = Object.values(weights).reduce((acc, v) => acc + Number(v || 0), 0) || 100;

    return `
      <div class="insp-head">
        <div class="insp-kicker">
          <span class="insp-role-id">@${esc(rname)}</span>
          <span class="inline-pill">${rdata.layer === "A" ? "Core · Layer A" : "Specialist · Layer B"}</span>
        </div>
        <p class="insp-summary">${esc(rdata.summary || meta.summary || "")}</p>
        <div class="gate-strip">
          <div class="gate-kv">
            <span class="gate-k">Cost cap</span>
            <span class="gate-v num">${esc(fmtCost(costCap))}</span>
          </div>
          <div class="gate-kv">
            <span class="gate-k">Max time</span>
            <span class="gate-v num">${meta.max_minutes_per_turn != null ? esc(meta.max_minutes_per_turn + "m") : "-"}</span>
          </div>
          <div class="gate-kv">
            <span class="gate-k">Tool err</span>
            <span class="gate-v num">${meta.max_tool_error_pct != null ? esc("<=" + meta.max_tool_error_pct + "%") : "-"}</span>
          </div>
        </div>
      </div>

      <div class="insp-block">
        <div class="insp-block-head">
          <span class="insp-block-title">Ranked Candidates (${cands.length})</span>
          <span class="section-hint num">${rdata.rejected_count || 0} filtered</span>
        </div>
        ${
          cands.length
            ? `<div class="cand-list">
                ${cands
                  .slice(0, 6)
                  .map(
                    (c, i) => `
                    <button type="button" class="cand-row ${i === state.selectedCandidateIdx ? "active" : ""}" data-insp-cand="${i}">
                      <span class="cand-rank">#${i + 1}</span>
                      <span class="cand-name">
                        ${labSvg(c.family)}
                        <span class="cand-name-text" title="${esc(c.model_id)}">${esc(c.model_id)}</span>
                        <span class="cand-effort">${esc(c.effort)}</span>
                      </span>
                      <span class="cand-score num">${Number(c.role_score).toFixed(1)}</span>
                      <span class="cand-cost num">${esc(fmtCost(c.effective_cents_per_turn))}</span>
                    </button>
                  `
                  )
                  .join("")}
              </div>`
            : `<p class="insp-summary">No candidate meets this lens cost and reliability budget.</p>`
        }
      </div>

      ${
        cand
          ? `
        <div class="insp-block">
          <div class="insp-block-head">
            <span class="insp-block-title">Providers · ${esc(cand.model_id)} (${esc(cand.effort)})</span>
            <button type="button" class="copy-btn" id="copy-profile-btn">Copy JSON</button>
          </div>
          <div class="provider-list">
            ${Object.entries(cand.providers || {})
              .sort(([a], [b]) => a.localeCompare(b))
              .map(
                ([pname, pspec]) => `
                <div class="provider-row">
                  <div class="provider-left">
                    <span class="provider-key">${esc(pname)}</span>
                    <span class="provider-effort-key">${esc(pspec.effort_key)}=${esc(cand.effort)}</span>
                  </div>
                  <span class="provider-val">${esc(pspec.model)}</span>
                </div>
              `
              )
              .join("")}
          </div>
          ${
            ctx.max_context
              ? `
            <div class="context-grid">
              <div class="gate-kv">
                <span class="gate-k">Max ctx</span>
                <span class="gate-v num">${esc(fmtTokens(ctx.max_context))}</span>
              </div>
              <div class="gate-kv">
                <span class="gate-k">Compact at</span>
                <span class="gate-v num">${esc(fmtTokens(ctx.auto_compact_at))}</span>
              </div>
              <div class="gate-kv">
                <span class="gate-k">Price cliff</span>
                <span class="gate-v num">${esc(fmtTokens(ctx.cliff_tokens))}</span>
              </div>
            </div>
            ${ctx.cliff_note ? `<p class="context-note">${esc(ctx.cliff_note)}</p>` : ""}
          `
              : ""
          }
        </div>
      `
          : ""
      }

      ${
        cand && ((cand.caution_flags && cand.caution_flags.length) || (dossier && dossier.evidence && dossier.evidence.length))
          ? `
        <div class="insp-block">
          <div class="insp-block-head">
            <span class="insp-block-title">Qualitative Dossier</span>
            <button type="button" class="copy-btn" data-jump-dossier="${esc(cand.model_id)}">Open full</button>
          </div>
          ${(() => {
            const humanFlags = dedupeHumanFlags(cand.caution_flags);
            if (!humanFlags.length) return "";
            const shown = humanFlags.slice(0, 4);
            const extra = humanFlags.length - shown.length;
            return `<div class="caution-tags">
              ${shown.map((f) => `<span class="caution-tag">${esc(f)}</span>`).join("")}
              ${extra > 0 ? `<button type="button" class="caution-tag" data-jump-dossier="${esc(cand.model_id)}" style="cursor:pointer">+${extra} more</button>` : ""}
            </div>`;
          })()}
          ${
            dossier && dossier.evidence && dossier.evidence.length
              ? `<div class="mini-evidence">
                  ${dossier.evidence
                    .slice(0, 1)
                    .map(
                      (ev) => `
                      <div class="mini-ev-item">
                        <a class="mini-ev-title" href="${esc(ev.url)}" target="_blank" rel="noopener noreferrer">${esc(ev.title)}</a>
                        <div class="mini-ev-meta">
                          <span>${esc(ev.source_id)}</span>
                          <span>${esc(ev.published_at || "")}</span>
                          <span>sentiment ${Number(ev.sentiment || 0) >= 0 ? "+" : ""}${Number(ev.sentiment || 0).toFixed(2)}</span>
                        </div>
                        <p class="mini-ev-summary">${esc(ev.summary || "")}</p>
                      </div>
                    `
                    )
                    .join("")}
                </div>`
              : ""
          }
        </div>
      `
          : ""
      }

      <div class="insp-block">
        <div class="insp-block-head">
          <span class="insp-block-title">Benchmark Weights</span>
          <span class="section-hint">${Object.keys(weights).length} evals</span>
        </div>
        <div class="weight-list">
          ${Object.entries(weights)
            .sort(([, a], [, b]) => Number(b) - Number(a))
            .map(([bname, w]) => {
              const pct = Math.round((Number(w) / totalW) * 100);
              return `
                <div class="weight-item">
                  <div class="weight-row">
                    <span class="weight-name">${esc(bname)}</span>
                    <span class="weight-pct num">${pct}%</span>
                  </div>
                  <div class="weight-bar"><span style="width:${pct}%"></span></div>
                </div>
              `;
            })
            .join("")}
        </div>
      </div>
    `;
  }

  function bindLineupEvents() {
    const search = document.getElementById("lineup-search");
    if (search) {
      search.addEventListener("input", (e) => {
        state.search = e.target.value;
        render();
        const next = document.getElementById("lineup-search");
        if (next) {
          next.focus();
          next.setSelectionRange(next.value.length, next.value.length);
        }
      });
    }

    document.querySelectorAll("[data-select-role]").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedRole = el.dataset.selectRole;
        state.selectedCandidateIdx = 0;
        render();
      });
    });

    document.querySelectorAll("[data-bar-role]").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedRole = el.dataset.barRole;
        state.selectedCandidateIdx = 0;
        render();
      });
    });

    document.querySelectorAll("[data-bar-cand]").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedCandidateIdx = Number(el.dataset.barCand);
        render();
      });
    });

    document.querySelectorAll("[data-barmode]").forEach((el) => {
      el.addEventListener("click", () => {
        state.barMode = el.dataset.barmode;
        render();
      });
    });

    document.querySelectorAll("[data-insp-cand]").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedCandidateIdx = Number(el.dataset.inspCand);
        render();
      });
    });

    const copyBtn = document.getElementById("copy-profile-btn");
    if (copyBtn) {
      copyBtn.addEventListener("click", () => {
        const ldata = activeLensData();
        const rd = ldata.roles[state.selectedRole];
        const cand = rd && rd.candidates && rd.candidates[state.selectedCandidateIdx];
        if (!cand) return;
        const snippet = JSON.stringify(
          {
            role: "@" + state.selectedRole,
            channel: state.channel,
            lens: state.lens,
            model_id: cand.model_id,
            effort: cand.effort,
            role_score: cand.role_score,
            providers: cand.providers,
            context: ((activeLineup().models || {})[cand.model_id] || {}).context || null,
          },
          null,
          2
        );
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(snippet).catch(() => {});
        }
        copyBtn.textContent = "Copied";
        setTimeout(() => {
          copyBtn.textContent = "Copy JSON";
        }, 1200);
      });
    }

    const jumpInsp = document.getElementById("mobile-jump-inspector");
    if (jumpInsp) {
      jumpInsp.addEventListener("click", () => {
        const el = document.getElementById("role-inspector");
        if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    document.querySelectorAll("[data-jump-dossier]").forEach((el) => {
      el.addEventListener("click", () => {
        state.view = "dossiers";
        state.dossierSearch = el.dataset.jumpDossier;
        state.dossierFilter = "all";
        render();
      });
    });
  }

  /* ======================== VIEW 2: FRONTIER (SLOPALYTICS STYLE) ======================== */

  function renderFrontierView() {
    const lu = activeLineup();
    const ldata = activeLensData();
    const rolesMap = (ldata && ldata.roles) || {};
    const roles = orderedRoles(rolesMap);
    if (state.frontierRole !== "all" && !rolesMap[state.frontierRole] && roles.length) {
      state.frontierRole = "all";
    }

    let allCands = [];
    if (state.frontierRole === "all") {
      // Collect every unique (model_id, effort) across all roles using its highest role score + best role tag.
      const bestByPair = new Map();
      for (const rname of roles) {
        const cands = (rolesMap[rname] && rolesMap[rname].candidates) || [];
        for (const c of cands) {
          const key = `${c.model_id}@@${c.effort}`;
          const prev = bestByPair.get(key);
          if (!prev || Number(c.role_score) > Number(prev.role_score)) {
            bestByPair.set(key, { ...c, best_role: rname });
          }
        }
      }
      allCands = Array.from(bestByPair.values()).sort((a, b) => Number(b.role_score) - Number(a.role_score));
    } else {
      const rd = rolesMap[state.frontierRole] || { candidates: [] };
      allCands = (rd.candidates || []).map((c) => ({ ...c, best_role: state.frontierRole }));
    }

    // Unique models in this role
    const modelMap = new Map();
    for (const c of allCands) {
      if (!modelMap.has(c.model_id)) {
        modelMap.set(c.model_id, { model_id: c.model_id, family: c.family, maxScore: c.role_score });
      } else if (c.role_score > modelMap.get(c.model_id).maxScore) {
        modelMap.get(c.model_id).maxScore = c.role_score;
      }
    }
    const uniqueModels = Array.from(modelMap.values()).sort((a, b) => b.maxScore - a.maxScore);
    const mq = state.frontierSearch.trim().toLowerCase();
    const sidebarModels = uniqueModels.filter((m) => !mq || m.model_id.toLowerCase().includes(mq));

    const visibleCands = allCands.filter(
      (c) => !state.frontierHiddenModels.has(c.model_id) && state.frontierEfforts.has(c.effort)
    );

    const xLabel =
      state.frontierMetric === "cost"
        ? `Effective cost per turn (${state.lens === "api-payg" ? "raw API" : "lens adjusted"}, ${state.frontierScale} scale)`
        : `Time per turn (minutes, ${state.frontierScale} scale)`;

    return `
      <section class="view-head">
        <div class="view-title-block">
          <h1 class="view-title">${state.frontierMetric === "cost" ? "Cost vs role score" : "Time vs role score"}</h1>
          <div class="view-subtitle">
            <span>${state.frontierRole === "all" ? "All 10 roles (peak role score per model & effort)" : `Role <code>@${esc(state.frontierRole)}</code>`}</span>
            <span class="meta-sep">/</span>
            <span>${esc(ldata.label)}</span>
            <span class="meta-sep">/</span>
            <span class="num">${visibleCands.length} of ${allCands.length} candidate points plotted</span>
          </div>
        </div>
        <div class="view-actions">
          <div class="seg-group" role="group" aria-label="X axis metric">
            <button type="button" class="seg-btn ${state.frontierMetric === "cost" ? "active" : ""}" data-fmetric="cost">Cost vs score</button>
            <button type="button" class="seg-btn ${state.frontierMetric === "time" ? "active" : ""}" data-fmetric="time">Time vs score</button>
          </div>
          <div class="seg-group" role="group" aria-label="Axis scale">
            <button type="button" class="seg-btn ${state.frontierScale === "linear" ? "active" : ""}" data-fscale="linear">Linear</button>
            <button type="button" class="seg-btn ${state.frontierScale === "log" ? "active" : ""}" data-fscale="log">Log</button>
          </div>
        </div>
      </section>

      <div class="frontier-toolbar">
        <div class="role-strip">
          <button type="button" class="role-strip-btn ${state.frontierRole === "all" ? "active" : ""}" data-frole="all">All roles</button>
          ${roles
            .map(
              (r) =>
                `<button type="button" class="role-strip-btn ${r === state.frontierRole ? "active" : ""}" data-frole="${esc(r)}">@${esc(r)}</button>`
            )
            .join("")}
        </div>
        <div class="frontier-controls">
          <label class="check-label">
            <input type="checkbox" id="pareto-toggle" ${state.frontierPareto ? "checked" : ""} />
            <span>Pareto frontier</span>
          </label>
        </div>
      </div>

      <div class="frontier-layout">
        <div class="scatter-pane">
          ${renderScatterSvg(visibleCands, xLabel, lu)}
        </div>
        <aside class="frontier-sidebar">
          <div class="sidebar-head">
            <div><span class="sidebar-title">Models</span><span class="sidebar-count num">${uniqueModels.length}</span></div>
            <button type="button" class="copy-btn" id="frontier-reset">Reset</button>
          </div>
          <input
            type="search"
            id="frontier-search"
            class="search-input"
            style="width:100%"
            placeholder="Find models..."
            value="${esc(state.frontierSearch)}"
          />
          <div>
            <div class="insp-block-title" style="margin-bottom:6px">Reasoning Effort</div>
            <div class="effort-filter-row">
              ${EFFORT_ORDER.map(
                (ef) =>
                  `<button type="button" class="effort-filter-btn ${state.frontierEfforts.has(ef) ? "active" : ""}" data-feffort="${ef}">${ef}</button>`
              ).join("")}
            </div>
          </div>
          <div class="model-toggle-list">
            ${sidebarModels
              .map((m) => {
                const hidden = state.frontierHiddenModels.has(m.model_id);
                return `
                  <button type="button" class="model-toggle-row ${hidden ? "dimmed" : ""}" data-fmodel="${esc(m.model_id)}">
                    <span class="model-toggle-left">
                      ${labSvg(m.family)}
                      <span title="${esc(m.model_id)}">${esc(m.model_id)}</span>
                    </span>
                    <span class="model-dot" style="background:${hidden ? "transparent" : labColor(m.family)};border:1.5px solid ${labColor(m.family)}"></span>
                  </button>
                `;
              })
              .join("")}
          </div>
        </aside>
      </div>
    `;
  }

  function renderScatterSvg(cands, xLabel, lu) {
    const W = 940;
    const H = 490;
    const pad = { top: 28, right: 110, bottom: 52, left: 56 };
    const plotW = W - pad.left - pad.right;
    const plotH = H - pad.top - pad.bottom;

    const getXVal = (c) => {
      if (state.frontierMetric === "cost") {
        const v = c.effective_cents_per_turn;
        return v == null ? null : Math.max(0, Number(v));
      }
      const t = c.minutes_per_turn;
      return t == null ? null : Math.max(0, Number(t));
    };

    const pts = cands
      .map((c, idx) => ({ c, idx, xVal: getXVal(c), yVal: Number(c.role_score) }))
      .filter((p) => p.xVal != null && Number.isFinite(p.yVal));

    if (!pts.length) {
      return `<div class="loading-state">No plotted candidates for this filter combination.</div>`;
    }

    const useLog = state.frontierScale === "log";
    const hasZeroX = useLog && state.frontierMetric === "cost" && pts.some((p) => p.xVal === 0);
    const gutterW = hasZeroX ? 66 : 0;
    const logStart = pad.left + gutterW;
    const logPlotW = plotW - gutterW;

    const posVals = pts.map((p) => p.xVal).filter((v) => v > 0);
    const minPosX = posVals.length ? Math.min(...posVals) : 0.1;
    const xRawMin = useLog ? Math.max(0.02, minPosX * 0.65) : 0;
    const xRawMax = Math.max(...pts.map((p) => p.xVal), xRawMin + 1) * (useLog ? 1.35 : 1.08);

    const yMin = Math.max(0, Math.floor((Math.min(...pts.map((p) => p.yVal)) - 6) / 10) * 10);
    const yMax = Math.min(100, Math.ceil((Math.max(...pts.map((p) => p.yVal)) + 4) / 10) * 10);

    const mapX = (val) => {
      if (hasZeroX && val <= 0) return pad.left + 22;
      if (useLog) {
        const clamped = Math.max(xRawMin, val);
        const ratio = (Math.log10(clamped) - Math.log10(xRawMin)) / (Math.log10(xRawMax) - Math.log10(xRawMin) || 1);
        return logStart + Math.max(0, Math.min(1, ratio)) * logPlotW;
      }
      const ratio = (val - xRawMin) / (xRawMax - xRawMin || 1);
      return pad.left + Math.max(0, Math.min(1, ratio)) * plotW;
    };

    const mapY = (val) => {
      const ratio = (val - yMin) / (yMax - yMin || 1);
      return pad.top + plotH - Math.max(0, Math.min(1, ratio)) * plotH;
    };

    const yTicks = [];
    for (let y = yMin; y <= yMax; y += 10) yTicks.push(y);

    const xTicks = [];
    if (useLog) {
      const candidates =
        state.frontierMetric === "cost"
          ? [0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 25, 50, 100, 200, 500]
          : [0.2, 0.5, 1, 2, 3, 5, 8, 12];
      for (const tv of candidates) {
        if (tv >= xRawMin * 0.95 && tv <= xRawMax * 1.02) {
          xTicks.push({ x: mapX(tv), label: state.frontierMetric === "cost" ? fmtCost(tv) : fmtTime(tv) });
        }
      }
      if (!xTicks.length) {
        xTicks.push(
          { x: mapX(xRawMin), label: state.frontierMetric === "cost" ? fmtCost(xRawMin) : fmtTime(xRawMin) },
          { x: mapX(xRawMax), label: state.frontierMetric === "cost" ? fmtCost(xRawMax) : fmtTime(xRawMax) }
        );
      }
    } else {
      const steps = 5;
      for (let i = 0; i <= steps; i++) {
        const tv = xRawMin + ((xRawMax - xRawMin) * i) / steps;
        xTicks.push({ x: mapX(tv), label: state.frontierMetric === "cost" ? fmtCost(tv) : fmtTime(tv) });
      }
    }

    // Group points by model_id for effort trajectories
    const byModel = new Map();
    for (const p of pts) {
      if (!byModel.has(p.c.model_id)) byModel.set(p.c.model_id, []);
      byModel.get(p.c.model_id).push(p);
    }

    const linesSvg = [];
    const inlineLabels = [];
    for (const [mid, arr] of byModel.entries()) {
      arr.sort((a, b) => a.xVal - b.xVal || a.yVal - b.yVal);
      const color = labColor(arr[0].c.family);
      if (arr.length > 1) {
        const d = arr.map((p, i) => `${i === 0 ? "M" : "L"}${mapX(p.xVal).toFixed(1)},${mapY(p.yVal).toFixed(1)}`).join(" ");
        linesSvg.push(`<path d="${d}" fill="none" stroke="${color}" stroke-width="1.8" stroke-opacity="0.88" />`);
      }
      // Anchor label next to the rightmost point of this model's trajectory so it never crosses its own line
      const anchor = arr[arr.length - 1];
      const px = mapX(anchor.xVal);
      const py = mapY(anchor.yVal);
      inlineLabels.push({
        model_id: mid,
        text: prettyModelName(mid),
        color,
        px,
        py,
        lx: px + 10,
        ly: py,
      });
    }

    // Local collision avoidance among nearby inline labels (never spanning full chart width)
    inlineLabels.sort((a, b) => a.ly - b.ly);
    for (let i = 0; i < inlineLabels.length; i++) {
      for (let j = 0; j < i; j++) {
        const prev = inlineLabels[j];
        const cur = inlineLabels[i];
        const xOverlap = Math.abs(cur.lx - prev.lx) < 125;
        if (xOverlap && Math.abs(cur.ly - prev.ly) < 16) {
          cur.ly = prev.ly + 16;
        }
      }
    }

    // Pareto frontier polyline (drawn cleanly behind trajectories; only across paid log space when gutter break exists)
    let paretoSvg = "";
    if (state.frontierPareto && pts.length > 1) {
      const paretoPool = hasZeroX ? pts.filter((p) => p.xVal > 0) : pts;
      const sorted = [...paretoPool].sort((a, b) => a.xVal - b.xVal || b.yVal - a.yVal);
      const hull = [];
      let bestY = -Infinity;
      for (const p of sorted) {
        if (p.yVal > bestY + 0.01) {
          hull.push(p);
          bestY = p.yVal;
        }
      }
      if (hull.length > 1) {
        const pd = hull.map((p, i) => `${i === 0 ? "M" : "L"}${mapX(p.xVal).toFixed(1)},${mapY(p.yVal).toFixed(1)}`).join(" ");
        paretoSvg = `<path d="${pd}" fill="none" stroke="var(--accent)" stroke-width="1.25" stroke-dasharray="4 4" stroke-opacity="0.55" />`;
      }
    }

    return `
      <svg class="scatter-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(xLabel)}">
        <!-- Y Gridlines & labels -->
        ${yTicks
          .map((yv) => {
            const py = mapY(yv).toFixed(1);
            return `
              <line class="scatter-gridline" x1="${pad.left}" y1="${py}" x2="${W - pad.right}" y2="${py}" />
              <text x="${pad.left - 10}" y="${Number(py) + 4}" text-anchor="end" font-size="11">${yv}</text>
            `;
          })
          .join("")}

        <!-- $0 free gutter separator when plotting $0 models on log axis -->
        ${
          hasZeroX
            ? `
          <line class="scatter-break" x1="${logStart - 16}" y1="${pad.top}" x2="${logStart - 16}" y2="${pad.top + plotH}" />
          <text x="${pad.left + 22}" y="${pad.top + plotH + 19}" text-anchor="middle" font-size="10.5" style="fill:var(--ink-2);font-weight:500">$0 free</text>
        `
            : ""
        }

        <!-- X Axis & ticks -->
        <line class="scatter-axis" x1="${hasZeroX ? logStart - 16 : pad.left}" y1="${pad.top + plotH}" x2="${W - pad.right}" y2="${pad.top + plotH}" />
        ${
          hasZeroX
            ? `<line class="scatter-axis" x1="${pad.left}" y1="${pad.top + plotH}" x2="${logStart - 24}" y2="${pad.top + plotH}" />`
            : ""
        }
        ${xTicks
          .map((xt) => {
            const px = xt.x.toFixed(1);
            return `
              <line class="scatter-axis" x1="${px}" y1="${pad.top + plotH}" x2="${px}" y2="${pad.top + plotH + 5}" />
              <text x="${px}" y="${pad.top + plotH + 19}" text-anchor="middle" font-size="10.5">${esc(xt.label)}</text>
            `;
          })
          .join("")}

        <text class="scatter-axis-label" x="${pad.left}" y="15">Role score</text>
        <text class="scatter-axis-label" x="${pad.left + plotW / 2}" y="${H - 8}" text-anchor="middle">${esc(xLabel)}</text>

        <!-- Pareto frontier (underneath curves) -->
        ${paretoSvg}

        <!-- Model effort curves -->
        ${linesSvg.join("")}

        <!-- Direct inline collision-avoided labels -->
        ${inlineLabels
          .map((l) => {
            const needsTick = Math.abs(l.ly - l.py) > 4;
            return `
              ${needsTick ? `<line x1="${l.px.toFixed(1)}" y1="${l.py.toFixed(1)}" x2="${(l.lx - 3).toFixed(1)}" y2="${l.ly.toFixed(1)}" stroke="${l.color}" stroke-opacity="0.45" stroke-width="1" />` : ""}
              <text x="${l.lx.toFixed(1)}" y="${(l.ly + 4).toFixed(1)}" font-size="11.5" style="fill:${l.color};font-weight:500">${esc(l.text)}</text>
            `;
          })
          .join("")}

        <!-- Plotted candidate points -->
        ${pts
          .map((p, i) => {
            const cx = mapX(p.xVal).toFixed(1);
            const cy = mapY(p.yVal).toFixed(1);
            const color = labColor(p.c.family);
            const banned = ((lu.models || {})[p.c.model_id] || {}).banned_efforts || [];
            const isWarn = (p.c.caution_flags || []).length > 0;
            return `
              <circle
                class="scatter-pt"
                data-pt-idx="${i}"
                data-model="${esc(p.c.model_id)}"
                data-effort="${esc(p.c.effort)}"
                data-score="${p.c.role_score}"
                data-cost="${esc(fmtCost(p.c.effective_cents_per_turn))}"
                data-time="${esc(fmtTime(p.c.minutes_per_turn))}"
                data-err="${esc(fmtPct(p.c.tool_error_pct, 2))}"
                data-flags="${(p.c.caution_flags || []).length}"
                data-banned="${esc(banned.join(", "))}"
                cx="${cx}"
                cy="${cy}"
                r="${i === 0 ? 5.2 : 4.2}"
                fill="${color}"
                stroke="var(--canvas)"
                stroke-width="${isWarn ? 1.8 : 1.2}"
                style="cursor:pointer"
              />
            `;
          })
          .join("")}
      </svg>
    `;
  }

  function bindFrontierEvents() {
    document.querySelectorAll("[data-frole]").forEach((el) => {
      el.addEventListener("click", () => {
        state.frontierRole = el.dataset.frole;
        render();
      });
    });

    document.querySelectorAll("[data-fmetric]").forEach((el) => {
      el.addEventListener("click", () => {
        state.frontierMetric = el.dataset.fmetric;
        render();
      });
    });

    document.querySelectorAll("[data-fscale]").forEach((el) => {
      el.addEventListener("click", () => {
        state.frontierScale = el.dataset.fscale;
        render();
      });
    });

    const pToggle = document.getElementById("pareto-toggle");
    if (pToggle) {
      pToggle.addEventListener("change", (e) => {
        state.frontierPareto = e.target.checked;
        render();
      });
    }

    const resetBtn = document.getElementById("frontier-reset");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        state.frontierHiddenModels.clear();
        state.frontierEfforts = new Set(EFFORT_ORDER);
        state.frontierSearch = "";
        render();
      });
    }

    const fSearch = document.getElementById("frontier-search");
    if (fSearch) {
      fSearch.addEventListener("input", (e) => {
        state.frontierSearch = e.target.value;
        render();
        const next = document.getElementById("frontier-search");
        if (next) {
          next.focus();
          next.setSelectionRange(next.value.length, next.value.length);
        }
      });
    }

    document.querySelectorAll("[data-feffort]").forEach((el) => {
      el.addEventListener("click", () => {
        const ef = el.dataset.feffort;
        if (state.frontierEfforts.has(ef) && state.frontierEfforts.size > 1) {
          state.frontierEfforts.delete(ef);
        } else {
          state.frontierEfforts.add(ef);
        }
        render();
      });
    });

    document.querySelectorAll("[data-fmodel]").forEach((el) => {
      el.addEventListener("click", () => {
        const mid = el.dataset.fmodel;
        if (state.frontierHiddenModels.has(mid)) {
          state.frontierHiddenModels.delete(mid);
        } else {
          state.frontierHiddenModels.add(mid);
        }
        render();
      });
    });

    const tooltip = document.getElementById("chart-tooltip");
    document.querySelectorAll(".scatter-pt").forEach((pt) => {
      pt.addEventListener("mouseenter", (e) => {
        if (!tooltip) return;
        const d = pt.dataset;
        tooltip.innerHTML = `
          <div class="tt-head">
            <span>${esc(d.model)}</span>
            <span class="effort-tag">${esc(d.effort)}</span>
          </div>
          <div class="tt-grid">
            <span class="tt-k">Role score</span><span class="tt-v">${Number(d.score).toFixed(2)}</span>
            <span class="tt-k">Cost / turn</span><span class="tt-v">${esc(d.cost)}</span>
            <span class="tt-k">Time / turn</span><span class="tt-v">${esc(d.time)}</span>
            <span class="tt-k">Tool error</span><span class="tt-v">${esc(d.err)}</span>
            <span class="tt-k">Caution flags</span><span class="tt-v">${Number(d.flags) > 0 ? d.flags + " flags" : "clean"}</span>
          </div>
        `;
        tooltip.hidden = false;
        positionTooltip(e, tooltip);
      });
      pt.addEventListener("mousemove", (e) => {
        if (tooltip && !tooltip.hidden) positionTooltip(e, tooltip);
      });
      pt.addEventListener("mouseleave", () => {
        if (tooltip) tooltip.hidden = true;
      });
    });
  }

  function positionTooltip(e, tooltip) {
    const pad = 14;
    let left = e.clientX + pad;
    let top = e.clientY + pad;
    const rect = tooltip.getBoundingClientRect();
    if (left + rect.width > window.innerWidth - 10) left = e.clientX - rect.width - pad;
    if (top + rect.height > window.innerHeight - 10) top = e.clientY - rect.height - pad;
    tooltip.style.left = Math.max(8, left) + "px";
    tooltip.style.top = Math.max(8, top) + "px";
  }

  /* ======================== VIEW 3: DOSSIERS ======================== */

  function renderDossiersView() {
    const dossiersObj = state.bundle.dossiers || {};
    const lu = activeLineup();
    const modelsMap = lu.models || {};

    const list = Object.values(dossiersObj).map((d) => {
      const ev = d.evidence || [];
      const avgSent = ev.length ? ev.reduce((s, x) => s + Number(x.sentiment || 0), 0) / ev.length : 0;
      const flags = [];
      for (const item of ev) {
        for (const f of item.caution_flags || []) {
          if (!flags.includes(f)) flags.push(f);
        }
      }
      const hasAccepted = ev.some((x) => x.tier === "accepted");
      const family = (modelsMap[d.model_id] && modelsMap[d.model_id].family) || guessFamily(d.model_id);
      return { ...d, avgSent, flags, hasAccepted, family };
    });

    const q = state.dossierSearch.trim().toLowerCase();
    const filtered = list
      .filter((d) => {
        if (state.dossierFilter === "cautions" && !d.flags.length) return false;
        if (state.dossierFilter === "negative" && d.avgSent >= 0) return false;
        if (state.dossierFilter === "positive" && d.avgSent <= 0.15) return false;
        if (state.dossierFilter === "accepted" && !d.hasAccepted) return false;
        if (!q) return true;
        return (
          d.model_id.toLowerCase().includes(q) ||
          d.flags.some((f) => f.toLowerCase().includes(q)) ||
          (d.evidence || []).some(
            (ev) =>
              String(ev.title || "").toLowerCase().includes(q) ||
              String(ev.summary || "").toLowerCase().includes(q) ||
              String(ev.source_id || "").toLowerCase().includes(q)
          )
        );
      })
      .sort((a, b) => (b.evidence || []).length - (a.evidence || []).length || a.model_id.localeCompare(b.model_id));

    const totalItems = list.reduce((s, d) => s + (d.evidence || []).length, 0);

    return `
      <section class="view-head">
        <div class="view-title-block">
          <h1 class="view-title">Qualitative Dossiers</h1>
          <div class="view-subtitle">
            <span class="num">${list.length} models · ${totalItems} cited primary-source items</span>
            <span class="meta-sep">/</span>
            <span>Theo (t3.gg) · Simon Willison · Hacker News launch threads</span>
          </div>
        </div>
        <div class="view-actions">
          <div class="search-wrap">
            <input
              type="search"
              id="dossier-search"
              class="search-input"
              placeholder="Search models, flags, quotes..."
              value="${esc(state.dossierSearch)}"
            />
          </div>
        </div>
      </section>

      <div class="filter-bar">
        <div class="sub-tabs">
          <button type="button" class="sub-tab ${state.dossierFilter === "all" ? "active" : ""}" data-dfilter="all">All (${list.length})</button>
          <button type="button" class="sub-tab ${state.dossierFilter === "cautions" ? "active" : ""}" data-dfilter="cautions">Has cautions</button>
          <button type="button" class="sub-tab ${state.dossierFilter === "negative" ? "active" : ""}" data-dfilter="negative">Net negative</button>
          <button type="button" class="sub-tab ${state.dossierFilter === "positive" ? "active" : ""}" data-dfilter="positive">Net positive</button>
          <button type="button" class="sub-tab ${state.dossierFilter === "accepted" ? "active" : ""}" data-dfilter="accepted">Accepted tier</button>
        </div>
        <span class="section-hint num">Showing ${filtered.length} models</span>
      </div>

      <div class="dossier-list">
        ${
          filtered.length
            ? filtered
                .map((d) => {
                  const pct = Math.min(50, Math.abs(d.avgSent) * 50);
                  const left = d.avgSent >= 0 ? 50 : 50 - pct;
                  const fillCol = d.avgSent >= 0.1 ? "var(--good)" : d.avgSent <= -0.1 ? "var(--danger)" : "var(--muted)";
                  return `
                    <article class="dossier-section">
                      <div class="dossier-header">
                        <div class="dossier-title-group">
                          ${labSvg(d.family)}
                          <h2 class="dossier-model-title">${esc(d.model_id)}</h2>
                          <span class="inline-pill num">${(d.evidence || []).length} sources</span>
                        </div>
                        <div class="sentiment-meter">
                          <span style="color:var(--muted)">avg sentiment</span>
                          <div class="sentiment-track">
                            <span class="sentiment-mid"></span>
                            <span class="sentiment-fill" style="left:${left}%;width:${pct}%;background:${fillCol}"></span>
                          </div>
                          <span class="num" style="color:${fillCol}">${d.avgSent >= 0 ? "+" : ""}${d.avgSent.toFixed(2)}</span>
                        </div>
                      </div>
                      ${
                        d.flags.length
                          ? `<div class="caution-tags">${d.flags.slice(0, 12).map((f) => `<span class="caution-tag">${esc(f)}</span>`).join("")}</div>`
                          : ""
                      }
                      <div class="evidence-grid">
                        ${(d.evidence || [])
                          .map((ev) => {
                            const s = Number(ev.sentiment || 0);
                            const sCol = s >= 0.15 ? "var(--good)" : s <= -0.15 ? "var(--danger)" : "var(--muted)";
                            return `
                              <div class="evidence-item">
                                <a class="mini-ev-title" href="${esc(ev.url)}" target="_blank" rel="noopener noreferrer">${esc(ev.title)}</a>
                                <div class="mini-ev-meta">
                                  <span>${esc(ev.source_id)} (${esc(ev.tier || "provisional")})</span>
                                  <span>${esc(ev.published_at || "")}</span>
                                  ${ev.points ? `<span>${ev.points} pts</span>` : ""}
                                  <span style="color:${sCol}">${s >= 0 ? "+" : ""}${s.toFixed(2)}</span>
                                </div>
                                <p class="mini-ev-summary">${esc(ev.summary || "")}</p>
                              </div>
                            `;
                          })
                          .join("")}
                      </div>
                    </article>
                  `;
                })
                .join("")
            : `<div class="loading-state">No dossiers match the active filter.</div>`
        }
      </div>
    `;
  }

  function bindDossierEvents() {
    const search = document.getElementById("dossier-search");
    if (search) {
      search.addEventListener("input", (e) => {
        state.dossierSearch = e.target.value;
        render();
        const next = document.getElementById("dossier-search");
        if (next) {
          next.focus();
          next.setSelectionRange(next.value.length, next.value.length);
        }
      });
    }
    document.querySelectorAll("[data-dfilter]").forEach((el) => {
      el.addEventListener("click", () => {
        state.dossierFilter = el.dataset.dfilter;
        render();
      });
    });
  }

  /* ======================== VIEW 4: REPLAY ======================== */

  function renderReplayView() {
    const rep = state.bundle.replay;
    if (!rep) return `<div class="loading-state">No replay benchmark receipt bundled.</div>`;

    const summary = rep.summary || {};
    const activeMode = (state.bundle.channels.master || {}).synthesis_mode || "3A";
    const modeMeta = {
      "3A": {
        name: "3A · Deterministic + Advisory Flags",
        desc: "Pure quantitative Pareto + coverage + hysteresis compiler; qualitative dossiers surface as cited warnings without moving rank.",
      },
      "3B": {
        name: "3B · Bounded +/-3pt Qualitative Nudge",
        desc: "Applies weighted dossier sentiment bounded to +/-3 points on top of deterministic scores with incumbent hysteresis protection.",
      },
      "3C": {
        name: "3C · Blind LLM Synthesis",
        desc: "Anonymized candidate IDs (brand names stripped) judged by an LLM reading quantitative telemetry + point-in-time dossiers.",
      },
    };

    const records = rep.records || [];
    const filtered = records.filter((rec) => {
      if (state.replayFilter === "keepers") return Boolean(rec.hindsight_keeper);
      if (state.replayFilter === "dossiers") return Boolean(rec.has_pit_dossier);
      if (state.replayFilter === "diff") {
        const d = rec.decisions || {};
        const vals = ["3A", "3B", "3C"].map((m) => Boolean(d[m] && d[m].accepted));
        return !(vals[0] === vals[1] && vals[1] === vals[2]);
      }
      return true;
    });

    const renderVerdict = (rec, mode) => {
      const dec = (rec.decisions || {})[mode];
      if (!dec) return "-";
      const acc = Boolean(dec.accepted);
      const keep = Boolean(rec.hindsight_keeper);
      const cls = acc && keep ? "tp" : acc && !keep ? "fp" : !acc && keep ? "fn" : "tn";
      const label = acc ? `ACCEPT (${(dec.top1_roles || []).join(", ")})` : "SKIP";
      return `<span class="verdict-chip ${cls}" title="${esc(dec.reason || "")}">${esc(label)}</span>`;
    };

    return `
      <section class="view-head">
        <div class="view-title-block">
          <h1 class="view-title">Historical Replay Backtest</h1>
          <div class="view-subtitle">
            <span class="num">${rep.releases_tested} launches replayed point-in-time · ${rep.releases_with_pit_dossiers || 0} with point-in-time dossiers</span>
            <span class="meta-sep">/</span>
            <span>Lens <code>${esc(rep.lens)}</code></span>
            <span class="meta-sep">/</span>
            <span>Brand names stripped during LLM synthesis</span>
          </div>
        </div>
      </section>

      <div class="scorecard-grid">
        ${["3A", "3B", "3C"]
          .map((m) => {
            const st = summary[m];
            if (!st) return "";
            const isAct = m === activeMode;
            return `
              <div class="scorecard-col">
                <div class="sc-head">
                  <span class="sc-mode">${esc(modeMeta[m].name)}</span>
                  ${isAct ? `<span class="inline-pill good">Active on master</span>` : ""}
                </div>
                <div class="sc-f1 num">${Number(st.f1).toFixed(3)} <span style="font-size:13px;font-family:var(--font-mono);color:var(--muted)">F1</span></div>
                <div class="sc-bar"><span style="width:${Math.round(Number(st.f1) * 100)}%"></span></div>
                <div class="sc-stats num">
                  <span>P ${Number(st.precision).toFixed(3)}</span>
                  <span>R ${Number(st.recall).toFixed(3)}</span>
                  <span>TP ${st.tp}</span>
                  <span>FP ${st.fp}</span>
                  <span>TN ${st.tn}</span>
                  <span>FN ${st.fn}</span>
                </div>
                <p class="sc-desc">${esc(modeMeta[m].desc)}</p>
              </div>
            `;
          })
          .join("")}
      </div>

      <div class="filter-bar">
        <div class="sub-tabs">
          <button type="button" class="sub-tab ${state.replayFilter === "all" ? "active" : ""}" data-rfilter="all">All (${records.length})</button>
          <button type="button" class="sub-tab ${state.replayFilter === "keepers" ? "active" : ""}" data-rfilter="keepers">Hindsight keepers</button>
          <button type="button" class="sub-tab ${state.replayFilter === "diff" ? "active" : ""}" data-rfilter="diff">Mode disagreements</button>
          <button type="button" class="sub-tab ${state.replayFilter === "dossiers" ? "active" : ""}" data-rfilter="dossiers">Has PIT dossier</button>
        </div>
        <span class="section-hint">Green = TP · Amber = FP · Red = FN</span>
      </div>

      <div class="table-wrap" style="margin-top:12px">
        <table class="data-table">
          <thead>
            <tr>
              <th>Released</th>
              <th>Model</th>
              <th class="num">Dossier</th>
              <th>Hindsight</th>
              <th>Mode 3A</th>
              <th>Mode 3B</th>
              <th>Mode 3C</th>
            </tr>
          </thead>
          <tbody>
            ${filtered
              .map(
                (rec) => `
                <tr>
                  <td class="num" style="font-family:var(--font-mono);font-size:11.5px;color:var(--muted)">${esc(rec.release_date)}</td>
                  <td>
                    <div style="display:flex;align-items:center;gap:7px">
                      ${labSvg(rec.lab)}
                      <strong>${esc(rec.model_id)}</strong>
                    </div>
                  </td>
                  <td class="num" style="font-family:var(--font-mono);color:var(--muted)">${rec.pit_evidence_count || 0}</td>
                  <td>${rec.hindsight_keeper ? `<span class="inline-pill good">keeper</span>` : `<span style="color:var(--muted);font-size:11.5px">no</span>`}</td>
                  <td>${renderVerdict(rec, "3A")}</td>
                  <td>${renderVerdict(rec, "3B")}</td>
                  <td>${renderVerdict(rec, "3C")}</td>
                </tr>
              `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  function bindReplayEvents() {
    document.querySelectorAll("[data-rfilter]").forEach((el) => {
      el.addEventListener("click", () => {
        state.replayFilter = el.dataset.rfilter;
        render();
      });
    });
  }

  /* ======================== VIEW 5: STAGING & SOURCES ======================== */

  function renderStagingView() {
    const lu = activeLineup();
    const staging = lu.staging_candidates || [];
    const tiers = (state.bundle.sources && state.bundle.sources.tiers) || {};
    const watcher = (state.bundle.sources && state.bundle.sources.watcher) || {};

    return `
      <section class="view-head">
        <div class="view-title-block">
          <h1 class="view-title">Staging Queue &amp; Source Registry</h1>
          <div class="view-subtitle">
            <span class="num">${staging.length} recently released models held until coverage >= 60% and tool errors <= 1.5%</span>
            <span class="meta-sep">/</span>
            <span>2-node HA watcher polling every ${watcher.poll_interval_seconds || 90}s</span>
          </div>
        </div>
      </section>

      <div class="table-wrap" style="margin-top:18px">
        <table class="data-table">
          <thead>
            <tr>
              <th>Model</th>
              <th>Lab</th>
              <th>Released</th>
              <th class="num">AA Score</th>
              <th>Coverage (60% gate)</th>
              <th>Status</th>
              <th>Quarantine Reasons</th>
            </tr>
          </thead>
          <tbody>
            ${staging
              .map((s) => {
                const cov = Math.min(100, Math.max(0, Number(s.coverage_pct || 0)));
                const reasons = (s.quarantine_reasons || []).join("; ") || "ready";
                return `
                  <tr>
                    <td><strong>${esc(s.model_id)}</strong></td>
                    <td>${esc(s.lab)}</td>
                    <td style="font-family:var(--font-mono);font-size:11.5px;color:var(--muted)">${esc(s.release_date)}</td>
                    <td class="num">${s.aa_score != null ? Number(s.aa_score).toFixed(1) : "-"}</td>
                    <td>
                      <div class="cov-bar-wrap">
                        <div class="cov-track">
                          <div class="cov-fill" style="width:${cov}%"></div>
                          <span class="cov-gate-mark" title="60% readiness threshold"></span>
                        </div>
                        <span class="num" style="font-family:var(--font-mono);font-size:11px;width:32px;text-align:right">${Math.round(cov)}%</span>
                      </div>
                    </td>
                    <td><span class="inline-pill ${s.status === "ready_for_sort" ? "good" : "warn"}">${esc(s.status)}</span></td>
                    <td style="font-size:12px;color:var(--ink-2)">${esc(reasons)}</td>
                  </tr>
                `;
              })
              .join("")}
          </tbody>
        </table>
      </div>

      <section class="sources-section">
        <div class="section-toolbar">
          <div class="section-label">
            <span>3-Tier Source Registry</span>
            <span class="section-hint">Read directly from config/sources.yaml on master by both HA watcher nodes</span>
          </div>
        </div>

        <div class="tier-grid">
          ${["accepted", "provisional", "candidate"]
            .map((tname) => {
              const tdata = tiers[tname] || {};
              const items = [
                ...(tdata.quantitative || []).map((x) => ({ ...x, bucket: "quant" })),
                ...(tdata.qualitative || []).map((x) => ({ ...x, bucket: "qual" })),
              ];
              const badgeCls = tname === "accepted" ? "good" : tname === "provisional" ? "accent" : "";
              return `
                <div class="tier-col">
                  <div class="tier-title">
                    <span class="tier-name">${esc(tname)}</span>
                    <span class="inline-pill ${badgeCls} num">${items.length} sources</span>
                  </div>
                  <p class="tier-desc">${esc(tdata.description || "")}</p>
                  ${items
                    .map(
                      (src) => `
                      <div class="source-item">
                        <div class="source-item-head">
                          <a class="source-item-name" href="${esc(src.url)}" target="_blank" rel="noopener noreferrer">${esc(src.name)}</a>
                          <span class="source-item-meta num">w=${Number(src.weight || 0).toFixed(1)}</span>
                        </div>
                        <div class="source-item-meta">
                          ${esc(src.bucket)} · ${esc(src.kind)}${src.triggers_dispatch ? " · triggers dispatch" : ""}
                        </div>
                      </div>
                    `
                    )
                    .join("")}
                </div>
              `;
            })
            .join("")}
        </div>
      </section>
    `;
  }

  function guessFamily(modelId) {
    const id = String(modelId || "").toLowerCase();
    if (id.includes("claude")) return "claude";
    if (id.includes("gpt")) return "openai";
    if (id.includes("gemini")) return "gemini";
    if (id.includes("deepseek")) return "deepseek";
    if (id.includes("glm")) return "glm";
    if (id.includes("kimi")) return "kimi";
    if (id.includes("grok")) return "grok";
    if (id.includes("mistral")) return "mistral";
    if (id.includes("minimax")) return "minimax";
    if (id.includes("muse")) return "meta";
    return "default";
  }

  function bindGlobalEvents() {
    document.querySelectorAll(".nav-tab").forEach((el) => {
      el.addEventListener("click", () => {
        state.view = el.dataset.view;
        window.location.hash = state.view;
        render();
      });
    });

    const home = document.getElementById("brand-home");
    if (home) {
      home.addEventListener("click", (e) => {
        e.preventDefault();
        state.view = "lineup";
        window.location.hash = "lineup";
        render();
      });
    }

    document.querySelectorAll("#channel-control .seg-btn").forEach((el) => {
      el.addEventListener("click", () => {
        if (el.disabled) return;
        state.channel = el.dataset.channel;
        state.selectedCandidateIdx = 0;
        render();
      });
    });

    document.querySelectorAll("#lens-control .seg-btn").forEach((el) => {
      el.addEventListener("click", () => {
        state.lens = el.dataset.lens;
        state.selectedCandidateIdx = 0;
        render();
      });
    });

    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", () => {
        const cur = document.documentElement.getAttribute("data-theme") || "light";
        const next = cur === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", next);
        try {
          if (window.localStorage) localStorage.setItem("closura-lineup-theme", next);
        } catch (e) {}
      });
    }

    window.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement && document.activeElement.tagName !== "INPUT") {
        const inp = document.getElementById("lineup-search") || document.getElementById("frontier-search") || document.getElementById("dossier-search");
        if (inp) {
          e.preventDefault();
          inp.focus();
        }
      }
    });
  }

  async function init() {
    const hash = (window.location.hash || "").replace(/^#/, "");
    if (["lineup", "frontier", "dossiers", "replay", "staging"].includes(hash)) {
      state.view = hash;
    }

    bindGlobalEvents();

    if (window.__LINEUP_BUNDLE__) {
      state.bundle = window.__LINEUP_BUNDLE__;
      render();
      return;
    }

    try {
      const resp = await fetch("data/lineup-bundle.json", { cache: "no-store" });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      state.bundle = await resp.json();
      render();
    } catch (err) {
      const root = document.getElementById("app-root");
      if (root) {
        root.innerHTML = `<div class="loading-state">Failed to load site/data/lineup-bundle.json: ${esc(err.message)}</div>`;
      }
    }
  }

  init();
})();

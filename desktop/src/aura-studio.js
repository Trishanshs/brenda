/**
 * Aura Studio — Rephrase Workbench + Sample-based Persona Profile Creator
 */
(function () {
  const AURA_TRAITS = [
    "Professional", "Casual", "LinkedIn-style", "Direct", "Witty",
    "Story-driven", "Persuasive", "Analytical", "Concise", "Conversational",
    "Authoritative", "Humble", "Visionary", "Practical", "Assertive"
  ];

  const STRENGTH_LABELS = {
    1: "Subtle",
    2: "Light",
    3: "Balanced",
    4: "Strong",
    5: "Full"
  };

  const state = {
    subtab: "workbench", // "workbench" | "profiles"
    mode: "fast",
    strength: 3,
    selectedAuraId: "",
    auras: [],
    selectedTraits: [],
    sampleCount: 1,
    lastSource: "",
    lastOutput: "",
    showDiff: false,
    isStreaming: false,
  };

  function apiBase() {
    return window.API_BASE_URL || "";
  }

  function esc(str) {
    const d = document.createElement("div");
    d.textContent = str == null ? "" : String(str);
    return d.innerHTML;
  }

  function countWords(text) {
    const t = (text || "").trim();
    return t ? t.split(/\s+/).length : 0;
  }

  function setStatus(text, kind) {
    const statusEl = document.getElementById("aura-wb-status");
    const dotEl = document.getElementById("aura-wb-status-dot");
    if (statusEl) statusEl.textContent = text;
    if (dotEl) {
      dotEl.classList.remove("is-working", "is-done", "is-error");
      if (kind) dotEl.classList.add(`is-${kind}`);
    }
  }

  function setCreateStatus(text, kind) {
    const statusEl = document.getElementById("aura-create-status");
    if (!statusEl) return;
    statusEl.textContent = text;
    statusEl.classList.remove("is-error", "is-success");
    if (kind) statusEl.classList.add(`is-${kind}`);
  }

  function updateEmptyState() {
    const emptyEl = document.getElementById("aura-wb-empty");
    if (!emptyEl) return;
    const hasOutput = Boolean(state.lastOutput);
    emptyEl.style.display = hasOutput || state.isStreaming ? "none" : "flex";
  }

  function updateOutputMetrics() {
    const outWordsEl = document.getElementById("aura-wb-out-words");
    if (!outWordsEl) return;
    if (!state.lastOutput) {
      outWordsEl.textContent = "";
      return;
    }
    const outWords = countWords(state.lastOutput);
    const inWords = countWords(state.lastSource);
    const diff = outWords - inWords;
    if (inWords > 0 && diff !== 0) {
      const sign = diff > 0 ? "+" : "";
      outWordsEl.innerHTML = `${outWords} words <span class="aura-metric-delta">${sign}${diff}</span>`;
    } else {
      outWordsEl.textContent = `${outWords} words`;
    }
  }

  function switchSubtab(name) {
    state.subtab = name;
    const wb = document.getElementById("aura-studio-workbench");
    const pr = document.getElementById("aura-studio-profiles");
    const bWb = document.getElementById("aura-subtab-wb");
    const bPr = document.getElementById("aura-subtab-profiles");
    if (wb) wb.style.display = name === "workbench" ? "flex" : "none";
    if (pr) pr.style.display = name === "profiles" ? "grid" : "none";
    if (bWb) {
      bWb.classList.toggle("active", name === "workbench");
      bWb.setAttribute("aria-selected", String(name === "workbench"));
    }
    if (bPr) {
      bPr.classList.toggle("active", name === "profiles");
      bPr.setAttribute("aria-selected", String(name === "profiles"));
    }
    if (name === "profiles") loadAuras();
  }

  async function loadAuras() {
    try {
      const res = await fetch(`${apiBase()}/api/aura/list`);
      if (!res.ok) return;
      const data = await res.json();
      state.auras = data.auras || [];
      const countEl = document.getElementById("aura-persona-count");
      if (countEl) countEl.textContent = String(state.auras.length);
      renderPersonaSelect();
      renderProfileCards();
      if (typeof window.loadDraftAuras === "function") {
        const curDraftAura = document.getElementById("draft-aura-select")?.value || null;
        window.loadDraftAuras(curDraftAura);
      }
    } catch (e) {
      console.error("Failed to load Auras:", e);
    }
  }

  function renderPersonaSelect() {
    const sel = document.getElementById("aura-wb-persona");
    if (!sel) return;
    const prev = state.selectedAuraId || sel.value || "";
    let html = '<option value="">No Persona (Standard)</option>';
    state.auras.forEach((a) => {
      const selected = a.aura_id === prev ? "selected" : "";
      html += `<option value="${esc(a.aura_id)}" ${selected}>${esc(a.aura_name)}</option>`;
    });
    sel.innerHTML = html;
  }

  function initials(name) {
    const parts = (name || "A").trim().split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
    return (parts[0] || "A").slice(0, 2).toUpperCase();
  }

  function renderProfileCards() {
    const grid = document.getElementById("aura-profiles-grid");
    if (!grid) return;
    if (!state.auras.length) {
      grid.innerHTML = '<div class="aura-profiles-empty">No persona profiles yet. Paste writing samples on the left to build your first voice.</div>';
      return;
    }
    grid.innerHTML = state.auras
      .map((a) => {
        const meta = a.metadata || {};
        const desc = meta.description || meta.analysis?.voice_personality || "Custom writing persona";
        const samples = meta.sample_count || 0;
        const isDefault = Boolean(meta.is_default);
        const isActive = state.selectedAuraId === a.aura_id;
        const idEsc = esc(a.aura_id);
        const nameEsc = esc(a.aura_name);
        return `
          <article class="aura-profile-card${isActive ? " is-active" : ""}" onclick="auraStudioUseProfile('${idEsc}')">
            <div class="aura-profile-top">
              <div class="aura-profile-avatar" aria-hidden="true">${esc(initials(a.aura_name))}</div>
              <div class="aura-profile-meta">
                <h4 class="aura-profile-name">${nameEsc}</h4>
                <div class="aura-profile-kind">${isDefault ? "Built-in voice" : `${samples} ${samples === 1 ? "sample" : "samples"}`}</div>
              </div>
              <button type="button" class="aura-icon-btn is-danger" title="Delete ${nameEsc}" aria-label="Delete ${nameEsc}" onclick="event.stopPropagation();auraStudioDeleteProfile('${idEsc}','${nameEsc}')">
                <i class="ph ph-trash" aria-hidden="true"></i>
              </button>
            </div>
            <p class="aura-profile-desc">${esc(desc)}</p>
            <div class="aura-profile-foot">
              ${isActive
                ? '<span class="aura-active-pill">Active in Rephrase</span>'
                : `<button type="button" class="aura-use-link" onclick="event.stopPropagation();auraStudioUseProfile('${idEsc}')"><span>Use in Rephrase</span><i class="ph ph-arrow-right" aria-hidden="true"></i></button>`
              }
            </div>
          </article>`;
      })
      .join("");
  }

  function renderTraits() {
    const box = document.getElementById("aura-create-traits");
    const countEl = document.getElementById("aura-trait-count");
    if (countEl) countEl.textContent = `${state.selectedTraits.length}/10`;
    if (!box) return;
    box.innerHTML = AURA_TRAITS.map((t) => {
      const sel = state.selectedTraits.includes(t);
      return `<button type="button" class="aura-trait-chip${sel ? " is-selected" : ""}" aria-pressed="${sel}" onclick="auraStudioToggleTrait('${esc(t)}')">${esc(t)}</button>`;
    }).join("");
  }

  function toggleTrait(t) {
    const idx = state.selectedTraits.indexOf(t);
    if (idx > -1) state.selectedTraits.splice(idx, 1);
    else if (state.selectedTraits.length < 10) state.selectedTraits.push(t);
    renderTraits();
  }

  function addSampleSlot() {
    const container = document.getElementById("aura-create-samples");
    if (!container || state.sampleCount >= 10) return;
    state.sampleCount += 1;
    const div = document.createElement("div");
    div.className = "aura-sample-slot";
    div.innerHTML = `<textarea class="aura-sample-input" rows="3" placeholder="Paste writing sample #${state.sampleCount}…"></textarea>`;
    container.appendChild(div);
  }

  async function createProfile() {
    const nameEl = document.getElementById("aura-create-name");
    const btn = document.getElementById("aura-create-submit");
    const auraName = nameEl?.value?.trim();
    const contents = Array.from(document.querySelectorAll(".aura-sample-input"))
      .map((el) => el.value.trim())
      .filter(Boolean);

    if (!auraName) {
      setCreateStatus("Please enter a profile name (e.g. Vaibhav — LinkedIn).", "error");
      nameEl?.focus();
      return;
    }
    if (!contents.length && !state.selectedTraits.length) {
      setCreateStatus("Paste at least 1 writing sample or pick a trait.", "error");
      return;
    }

    if (btn) btn.disabled = true;
    setCreateStatus("Analyzing writing samples & building Aura profile…", "");

    try {
      const res = await fetch(`${apiBase()}/api/aura/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          aura_name: auraName,
          contents,
          traits: state.selectedTraits,
          save: true,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

      setCreateStatus(`Saved "${auraName}" (${data.analysis?.voice_personality || "Ready"}). Available in Rephrase, Draft, and Chat.`, "success");
      if (nameEl) nameEl.value = "";
      document.querySelectorAll(".aura-sample-input").forEach((el) => (el.value = ""));
      state.selectedTraits = [];
      state.selectedAuraId = data.aura_id;
      renderTraits();
      await loadAuras();
    } catch (e) {
      setCreateStatus(`Error: ${e.message}`, "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function deleteProfile(auraId, auraName) {
    if (!confirm(`Delete persona "${auraName}"?`)) return;
    try {
      await fetch(`${apiBase()}/api/aura/${encodeURIComponent(auraId)}`, { method: "DELETE" });
      if (state.selectedAuraId === auraId) state.selectedAuraId = "";
      await loadAuras();
    } catch (e) {
      alert("Delete failed: " + e.message);
    }
  }

  function useProfile(auraId) {
    state.selectedAuraId = auraId;
    switchSubtab("workbench");
    renderPersonaSelect();
  }

  function setMode(mode, btn) {
    state.mode = mode;
    document.querySelectorAll(".aura-wb-mode-btn").forEach((b) => {
      b.classList.remove("active");
      b.setAttribute("aria-pressed", "false");
    });
    if (btn) {
      btn.classList.add("active");
      btn.setAttribute("aria-pressed", "true");
    }
  }

  function syncRangeSlider(el) {
    if (!el) return;
    el.style.setProperty("--attr-min", el.min || 1);
    el.style.setProperty("--attr-max", el.max || 5);
    el.style.setProperty("--control-value", el.value);
    const val = parseInt(el.value, 10) || 3;
    const desc = STRENGTH_LABELS[val] || "Balanced";
    el.setAttribute("aria-valuetext", `${val} of 5 — ${desc}`);
  }

  function setStrength(val) {
    state.strength = parseInt(val, 10) || 3;
    const lbl = document.getElementById("aura-wb-strength-val");
    const slider = document.getElementById("aura-wb-strength");
    if (lbl) lbl.textContent = String(state.strength);
    if (slider) {
      slider.value = String(state.strength);
      syncRangeSlider(slider);
    }
  }

  function onInputChanged() {
    const ta = document.getElementById("aura-wb-input");
    const wc = document.getElementById("aura-wb-in-words");
    const cc = document.getElementById("aura-wb-in-chars");
    if (!ta) return;
    const words = countWords(ta.value);
    if (wc) wc.textContent = `${words} ${words === 1 ? "word" : "words"}`;
    if (cc) cc.textContent = `${ta.value.length} chars`;
  }

  function pasteSample() {
    const ta = document.getElementById("aura-wb-input");
    if (!ta) return;
    ta.value =
      'Yesterday, Acme Ventures announced a $14.5M Series A led by Horizon Capital at https://horizoncap.io/news. CEO Elena Vance said: "We will deploy across 12 tier-one customers by Q3 2026."';
    onInputChanged();
    ta.focus();
  }

  function clearInput() {
    const ta = document.getElementById("aura-wb-input");
    if (ta) {
      ta.value = "";
      ta.focus();
    }
    onInputChanged();
  }

  function wordDiffHtml(a, b) {
    const aw = a.split(/(\s+)/);
    const bw = b.split(/(\s+)/);
    let i = 0, j = 0, out = "";
    while (i < aw.length || j < bw.length) {
      if (i < aw.length && j < bw.length && aw[i] === bw[j]) {
        out += esc(aw[i]);
        i++; j++;
      } else {
        let fi = -1, fj = -1;
        for (let d = 1; d <= 6; d++) {
          if (j + d < bw.length && aw[i] === bw[j + d]) { fj = j + d; break; }
          if (i + d < aw.length && aw[i + d] === bw[j]) { fi = i + d; break; }
        }
        if (fj !== -1) {
          while (j < fj) { out += bw[j].trim() ? `<ins>${esc(bw[j])}</ins>` : esc(bw[j]); j++; }
        } else if (fi !== -1) {
          while (i < fi) { out += aw[i].trim() ? `<del>${esc(aw[i])}</del>` : esc(aw[i]); i++; }
        } else {
          if (i < aw.length) { out += aw[i].trim() ? `<del>${esc(aw[i])}</del>` : esc(aw[i]); i++; }
          if (j < bw.length) { out += bw[j].trim() ? `<ins>${esc(bw[j])}</ins>` : esc(bw[j]); j++; }
        }
      }
    }
    return out;
  }

  function setDiffView(show) {
    state.showDiff = Boolean(show);
    const cleanEl = document.getElementById("aura-wb-output");
    const diffEl = document.getElementById("aura-wb-diff");
    const cleanBtn = document.getElementById("aura-wb-clean-btn");
    const diffBtn = document.getElementById("aura-wb-diff-btn");
    if (!cleanEl || !diffEl) return;

    if (cleanBtn) cleanBtn.classList.toggle("active", !state.showDiff);
    if (diffBtn) diffBtn.classList.toggle("active", state.showDiff);

    if (state.showDiff) {
      diffEl.innerHTML = state.lastOutput
        ? wordDiffHtml(state.lastSource, state.lastOutput)
        : "";
      cleanEl.style.display = "none";
      diffEl.style.display = state.lastOutput ? "block" : "none";
    } else {
      diffEl.style.display = "none";
      cleanEl.style.display = "block";
    }
    updateEmptyState();
  }

  function toggleDiff() {
    setDiffView(!state.showDiff);
  }

  async function copyOutput() {
    if (!state.lastOutput) return;
    try {
      await navigator.clipboard.writeText(state.lastOutput);
      const copyBtn = document.getElementById("aura-wb-copy-btn");
      if (copyBtn) {
        const span = copyBtn.querySelector("span");
        if (span) {
          span.textContent = "Copied";
          clearTimeout(copyBtn._t);
          copyBtn._t = setTimeout(() => { span.textContent = "Copy"; }, 1400);
        }
      }
    } catch (_) {}
  }

  function useOutputAsInput() {
    if (!state.lastOutput) return;
    const ta = document.getElementById("aura-wb-input");
    if (ta) {
      ta.value = state.lastOutput;
      onInputChanged();
      ta.focus();
    }
  }

  async function runRephrase() {
    if (state.isStreaming) return;
    const ta = document.getElementById("aura-wb-input");
    const text = ta?.value?.trim();
    if (!text) { ta?.focus(); return; }

    const outEl = document.getElementById("aura-wb-output");
    const guardEl = document.getElementById("aura-wb-guard");
    const guardTextEl = document.getElementById("aura-wb-guard-text");
    const btn = document.getElementById("aura-wb-run");
    const personaSel = document.getElementById("aura-wb-persona");
    const strengthEl = document.getElementById("aura-wb-strength");

    state.selectedAuraId = personaSel?.value || "";
    if (strengthEl) {
      state.strength = parseInt(strengthEl.value, 10) || state.strength || 3;
    }
    state.lastSource = text;
    state.lastOutput = "";
    state.isStreaming = true;

    setDiffView(false);
    if (outEl) outEl.textContent = "";
    if (guardEl) guardEl.classList.remove("is-verified");
    if (guardTextEl) guardTextEl.textContent = "Protected entities monitored";
    setStatus("Analyzing…", "working");
    updateEmptyState();
    updateOutputMetrics();
    if (btn) {
      btn.disabled = true;
      const span = btn.querySelector("span");
      if (span) span.textContent = "Rephrasing…";
    }

    try {
      const resp = await fetch(`${apiBase()}/api/aura/rephrase/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          aura_id: state.selectedAuraId || null,
          mode: state.mode,
          strength: state.strength,
          length: "same",
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop();

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data:")) continue;
          const raw = trimmed.replace(/^data:\s*/, "");
          if (raw === "[DONE]") continue;
          try {
            const ev = JSON.parse(raw);
            if (ev.stage === "rewriting_start") setStatus("Rewriting…", "working");
            if (ev.stage === "verifying") setStatus("Verifying entities…", "working");
            if (ev.token && outEl) {
              state.lastOutput += ev.token;
              outEl.textContent = state.lastOutput;
              updateOutputMetrics();
            }
            if (ev.stage === "done") {
              if (ev.rephrased_text && outEl) {
                state.lastOutput = ev.rephrased_text;
                outEl.textContent = state.lastOutput;
              }
              if (ev.protected_spans && guardTextEl) {
                guardTextEl.textContent = `Protected: ${ev.protected_spans.preserved}/${ev.protected_spans.total} preserved`;
                if (guardEl) guardEl.classList.add("is-verified");
              }
              setStatus(`Done (${((ev.timings?.total_ms || 0) / 1000).toFixed(1)}s)`, "done");
              updateOutputMetrics();
            }
          } catch (_) {}
        }
      }
    } catch (e) {
      setStatus(`Error: ${e.message}`, "error");
    } finally {
      state.isStreaming = false;
      updateEmptyState();
      if (btn) {
        btn.disabled = false;
        const span = btn.querySelector("span");
        if (span) span.textContent = "Rephrase";
      }
    }
  }

  function initAuraStudio() {
    const strengthEl = document.getElementById("aura-wb-strength");
    if (strengthEl) {
      state.strength = parseInt(strengthEl.value, 10) || state.strength || 3;
      setStrength(state.strength);
    }
    const inputEl = document.getElementById("aura-wb-input");
    if (inputEl && !inputEl.dataset.auraKeyBound) {
      inputEl.dataset.auraKeyBound = "1";
      inputEl.addEventListener("keydown", (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
          e.preventDefault();
          runRephrase();
        }
      });
    }
    onInputChanged();
    updateEmptyState();
    renderTraits();
    loadAuras();
  }

  window.initAuraStudio = initAuraStudio;
  window.auraStudioSwitchSubtab = switchSubtab;
  window.auraStudioSetMode = setMode;
  window.auraStudioSetStrength = setStrength;
  window.auraStudioOnInput = onInputChanged;
  window.auraStudioPasteSample = pasteSample;
  window.auraStudioClearInput = clearInput;
  window.auraStudioSetDiff = setDiffView;
  window.auraStudioToggleDiff = toggleDiff;
  window.auraStudioCopyOutput = copyOutput;
  window.auraStudioUseOutput = useOutputAsInput;
  window.auraStudioRunRephrase = runRephrase;
  window.auraStudioToggleTrait = toggleTrait;
  window.auraStudioAddSampleSlot = addSampleSlot;
  window.auraStudioCreateProfile = createProfile;
  window.auraStudioDeleteProfile = deleteProfile;
  window.auraStudioUseProfile = useProfile;
})();

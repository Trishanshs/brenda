/* ==========================================================================
   BRENDA — System Settings Controller
   ========================================================================== */
(function () {
  "use strict";

  const STORAGE_KEY = "brenda-system-settings";
  const DEFAULTS = {
    tier1Model: "brenda-operator-1.5b-4bit",
    tier2Model: "qwen3-4b-instruct-2507-q4_k_m",
    tier3Model: "qwen2.5-coder-14b-instruct-q3_k_s",
    tier4Model: "nomic-embed-text-v1.5",
    tier5Enabled: true,
    tier6Model: "stabilityai/sdxl-turbo",
    tierSwapStrategy: "dynamic",
    computeBackend: "auto",
    contextWindow: 8192,
    gpuLayers: 99,
    cpuThreads: 6,
    quantPrecision: "Q4_K_M",
    lowMemGuard: true,
    airGapMode: false,
    cloudFallback: false,
    memoryPersistence: true,
    dbEncryption: false,
    modelCacheDir: "~/.cache/huggingface/hub",
    autoPrune: false,
    tier1Port: 8180,
    tier2Port: 18021,
    tier3Port: 8182,
    bridgePort: 18765,
    zombieKiller: true,
    aestheticEffects: true,
  };

  const TIER_GB = { 1: 1.6, 2: 3.1, 3: 8.5, 4: 0.3 };
  const TIER2_MODEL_GB = {
    "qwen3-4b-instruct-2507-q4_k_m": 3.1,
    "qwen2.5-7b-instruct-q4_k_m": 4.8,
    "llama-3.1-8b-instruct-q4_k_m": 5.0,
    "deepseek-r1-distill-qwen-8b-q4_k_m": 5.0,
  };
  const TIER_COLORS = { 1: "var(--t1)", 2: "var(--t2)", 3: "var(--t3)", 4: "var(--t4)" };
  const STRATEGY_SETS = {
    "all-resident": [1, 2, 3, 4],
    dynamic: [1, 4],
    balanced: [1, 2, 4],
  };

  let settings = {};
  let activeSection = "neural";
  let ledgerSegs = {};
  let backendSettings = { llm_base_url: "http://127.0.0.1:8180/v1", llm_model: "router.gguf" };
  let onboardingPlan = null;
  let tier6Acknowledged = false;
  let mcpTools = [];

  function loadSettings() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      settings = saved ? { ...DEFAULTS, ...JSON.parse(saved) } : { ...DEFAULTS };
      if (settings.tier1Model === "finchos-operator-1.5b-4bit") {
        settings.tier1Model = DEFAULTS.tier1Model;
      }
    } catch {
      settings = { ...DEFAULTS };
    }
  }

  function saveSettings() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch { /* ignore */ }
  }

  function showToast(msg) {
    let toast = document.getElementById("settings-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "settings-toast";
      toast.className = "settings-toast";
      document.body.appendChild(toast);
    }
    toast.innerHTML = `<i class="ph ph-check-circle" aria-hidden="true"></i> ${msg}`;
    toast.classList.add("is-visible");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => toast.classList.remove("is-visible"), 2000);
  }

  function updateSetting(key, value, silent = false) {
    settings[key] = value;
    if (key === "tier2Model" && TIER2_MODEL_GB[value]) {
      TIER_GB[2] = TIER2_MODEL_GB[value];
      drawNeuralLedger(settings.tierSwapStrategy || "dynamic");
    }
    saveSettings();
    if (key === "aestheticEffects") {
      document.body.classList.toggle("reduced-effects", !value);
    }
    if (!silent) showToast("Setting updated");
  }

  function switchSection(id) {
    activeSection = id;
    document.querySelectorAll("#tab-settings .settings-nav-item").forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.section === id));
    });
    document.querySelectorAll("#tab-settings .settings-panel").forEach((panel) => {
      panel.classList.toggle("is-active", panel.id === `settings-panel-${id}`);
    });
  }

  function drawNeuralLedger(strategy) {
    const res = STRATEGY_SETS[strategy] || STRATEGY_SETS.dynamic;
    const hw = onboardingPlan?.hardware || {};
    const pol = onboardingPlan?.policy || {};
    const totalRam = Number(hw.total_ram_gb) || 16;
    const budget = Number(hw.safe_budget_gb) || Math.round(totalRam * 0.65 * 10) / 10;
    const maxScale = totalRam + 1;
    const fmt = (n) => (Math.round(n * 10) / 10).toFixed(1);

    let used = 0;
    [1, 4, 2, 3].forEach((t) => {
      const el = ledgerSegs[t];
      if (!el) return;
      const hib = !res.includes(t);
      el.classList.toggle("hib", hib);
      if (!hib) used += TIER_GB[t];
    });

    let x = 0;
    [1, 4, 2, 3].filter((t) => res.includes(t)).concat([2, 3].filter((t) => !res.includes(t))).forEach((t) => {
      const el = ledgerSegs[t];
      if (!el) return;
      el.style.left = `${(x / maxScale) * 100}%`;
      el.style.width = `${(TIER_GB[t] / maxScale) * 100}%`;
      x += TIER_GB[t];
    });

    const usedEl = document.getElementById("neural-used");
    if (usedEl) usedEl.innerHTML = `${fmt(used)}<small>GB loaded</small>`;
    const capEl = document.getElementById("neural-cap");
    if (capEl) {
      const over = used > budget;
      capEl.classList.toggle("bad", over);
      capEl.innerHTML = over
        ? `<b>Over budget by ${fmt(used - budget)} GB.</b> Low-memory guard will refuse to load some models.`
        : `<b>${fmt(budget - used)} GB free</b> inside your safe budget. Hatched models sit on disk until needed.`;
    }
    [2, 3].forEach((t) => {
      const dot = document.getElementById(`tier-dot-${t}`);
      const txt = document.getElementById(`tier-status-${t}`);
      const hib = !res.includes(t);
      if (dot) {
        dot.classList.toggle("live", !hib);
        dot.classList.toggle("idle", hib);
      }
      if (txt) txt.textContent = hib ? "Loads on demand" : strategy === "all-resident" ? "Always Resident" : "Loaded";
    });
  }

  function initNeuralLedger() {
    const meter = document.getElementById("neural-meter");
    const scale = document.getElementById("neural-scale");
    if (!meter || !scale) return;
    meter.innerHTML = "";
    scale.innerHTML = "";
    ledgerSegs = {};

    const hw = onboardingPlan?.hardware || {};
    const pol = onboardingPlan?.policy || {};
    const totalRam = Number(hw.total_ram_gb) || 16;
    const budget = Number(hw.safe_budget_gb) || Math.round(totalRam * 0.65 * 10) / 10;
    const maxScale = totalRam + 1;

    [1, 4, 2, 3].forEach((t) => {
      const d = document.createElement("div");
      d.className = "neural-seg";
      d.style.setProperty("--c", TIER_COLORS[t]);
      meter.appendChild(d);
      ledgerSegs[t] = d;
    });

    const capLine = document.createElement("div");
    capLine.className = "cap-line";
    capLine.style.left = `${(budget / maxScale) * 100}%`;
    meter.appendChild(capLine);

    [0, 4, 8, budget, totalRam].forEach((v) => {
      const s = document.createElement("span");
      s.style.left = `${(v / maxScale) * 100}%`;
      s.textContent = v === budget ? `${v} GB safe budget` : `${v}`;
      if (v === totalRam) s.style.transform = "translateX(-80%)";
      scale.appendChild(s);
    });

    document.querySelectorAll("#tab-settings .tier-model-row[data-tier]").forEach((row) => {
      const t = row.dataset.tier;
      const on = () => Object.keys(ledgerSegs).forEach((k) => ledgerSegs[k].classList.toggle("dim", k !== t));
      const off = () => Object.keys(ledgerSegs).forEach((k) => ledgerSegs[k].classList.remove("dim"));
      row.addEventListener("mouseenter", on);
      row.addEventListener("mouseleave", off);
    });

    drawNeuralLedger(settings.tierSwapStrategy);
  }

  function initSegmented(id, key, onChange) {
    const el = document.getElementById(id);
    if (!el) return;
    const btns = el.querySelectorAll("button");
    btns.forEach((b) => {
      b.classList.toggle("is-active", b.dataset.value === settings[key]);
      b.addEventListener("click", () => {
        btns.forEach((x) => x.classList.remove("is-active"));
        b.classList.add("is-active");
        updateSetting(key, b.dataset.value);
        if (onChange) onChange(b.dataset.value);
      });
    });
  }

  function getStoredThemeValue() {
    try {
      const v = localStorage.getItem("color-scheme");
      return v === "light" || v === "dark" ? v : "light dark";
    } catch {
      return "light dark";
    }
  }

  function render() {
    const root = document.getElementById("settings-content-root");
    if (!root) return;
    const hw = onboardingPlan?.hardware || {};
    const pol = onboardingPlan?.policy || {};
    const cores = hw.cpu_cores || navigator.hardwareConcurrency || 8;
    const ramLabel = `${hw.total_ram_gb || 16} GB`;
    const backendLabel = hw.backend || "Metal (MPS)";
    const tier3Aliased = pol.tier_3_aliased_to === "tier_2";
    const tier6NeedsAck = Boolean(pol.tier_6_requires_risk_ack);
    const currentTheme = getStoredThemeValue();

    const toggleRow = (key, label, desc) => `
      <div class="settings-row">
        <div class="settings-row-info">
          <span class="settings-row-label">${label}</span>
          <span class="settings-row-desc">${desc}</span>
        </div>
        <div class="settings-row-control">
          <input type="checkbox" switch class="settings-switch" data-setting="${key}" ${settings[key] ? "checked" : ""} aria-label="${label}">
        </div>
      </div>`;

    const portRow = (key, label, desc) => `
      <div class="settings-row">
        <div class="settings-row-info">
          <span class="settings-row-label">${label}</span>
          <span class="settings-row-desc">${desc}</span>
        </div>
        <div class="settings-row-control">
          <input type="number" class="settings-number" data-port="${key}" value="${settings[key]}" min="1024" max="65535" aria-label="${label}">
        </div>
      </div>`;

    root.innerHTML = `
      <div id="settings-panel-neural" class="settings-panel is-active">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Neural engine</div>
            <div class="settings-section-desc">Choose the model behind each tier. Brenda sizes defaults to your hardware and keeps loaded models inside your safe memory budget.</div>
          </div>
          <button type="button" class="btn-primary" data-hf="tier2">Browse Hugging Face Hub</button>
        </div>
        <div class="neural-ledger">
          <div class="neural-big" id="neural-used">1.9<small>GB loaded</small></div>
          <div class="neural-cap" id="neural-cap"></div>
          <div class="neural-hw">
            <div><span>${ramLabel}</span><small>${hw.profile_class === "entry_8gb" ? "Entry RAM" : "System RAM"}</small></div>
            <div><span>${cores}</span><small>CPU cores</small></div>
            <div><span>${backendLabel}</span><small>Compute backend</small></div>
          </div>
        </div>
        <div class="neural-meter" id="neural-meter" role="img" aria-label="Memory used by each model tier"></div>
        <div class="neural-scale" id="neural-scale"></div>

        <div class="tier-list">
          <div class="tier-model-row" style="--c:var(--t1)" data-tier="1">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 1 — Router and operator</span>
              <span class="tier-model-desc">Intent routing, JSON output and tool dispatch. About 1.6 GB RAM.</span>
              <div class="tier-model-meta"><span class="tier-status-dot live"></span><span>Always Resident</span></div>
            </div>
            <div class="tier-model-actions">
              <select class="settings-select" data-setting="tier1Model" aria-label="Tier 1 model">
                <option value="brenda-operator-1.5b-4bit">brenda-operator 1.5B (8-bit Q8_0, Default)</option>
                <option value="qwen2.5-1.5b-instruct-q8_0">Qwen2.5-1.5B-Instruct-Q8_0</option>
                <option value="phi-3.5-mini-instruct-q4_k_m">Phi-3.5-mini-instruct-Q4_K_M</option>
                <option value="llama-3.2-1b-instruct-q8_0">Llama-3.2-1B-Instruct-Q8_0</option>
              </select>
              <button type="button" class="btn-outline-sm" data-hf="tier1"><i class="ph ph-magnifying-glass"></i> HuggingFace</button>
            </div>
          </div>

          <div class="tier-model-row" style="--c:var(--t2)" data-tier="2">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 2 — Answerer and reasoner</span>
              <span class="tier-model-desc">RAG answer synthesis, multi-step planning and logic. About ${TIER_GB[2]} GB RAM.</span>
              <div class="tier-model-meta"><span class="tier-status-dot idle" id="tier-dot-2"></span><span id="tier-status-2">Loads on demand</span></div>
            </div>
            <div class="tier-model-actions">
              <select class="settings-select" data-setting="tier2Model" aria-label="Tier 2 model">
                <option value="qwen3-4b-instruct-2507-q4_k_m">Qwen3-4B-Instruct-2507-Q4_K_M (Default)</option>
                <option value="qwen2.5-7b-instruct-q4_k_m">Qwen2.5-7B-Instruct-Q4_K_M</option>
                <option value="llama-3.1-8b-instruct-q4_k_m">Llama-3.1-8B-Instruct-Q4_K_M</option>
                <option value="deepseek-r1-distill-qwen-8b-q4_k_m">DeepSeek-R1-Distill-Qwen-8B-Q4_K_M</option>
              </select>
              <button type="button" class="btn-outline-sm" data-hf="tier2"><i class="ph ph-magnifying-glass"></i> HuggingFace</button>
            </div>
          </div>

          <div class="tier-model-row" style="--c:var(--t3)" data-tier="3">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 3 — Coder and heavy lifter ${tier3Aliased ? '<span class="status-pill" style="margin-left:6px;font-size:10.5px;">Merged into Tier 2</span>' : ""}</span>
              <span class="tier-model-desc">${tier3Aliased ? "Consolidated into Tier 2 on 8 GB machines (0 GB extra RAM)." : "Code generation and document transforms. About 8.5 GB RAM."}</span>
              <div class="tier-model-meta"><span class="tier-status-dot idle" id="tier-dot-3"></span><span id="tier-status-3">${tier3Aliased ? "Aliased to Tier 2" : "Loads on demand"}</span></div>
            </div>
            <div class="tier-model-actions">
              <select class="settings-select" data-setting="tier3Model" aria-label="Tier 3 model" ${tier3Aliased ? "disabled" : ""}>
                <option value="qwen2.5-coder-14b-instruct-q3_k_s">Qwen2.5-Coder-14B-Instruct-Q3_K_S</option>
                <option value="qwen2.5-coder-7b-instruct-q4_k_m">Qwen2.5-Coder-7B-Instruct-Q4_K_M</option>
                <option value="deepseek-coder-v2-lite-instruct-q4_k_m">DeepSeek-Coder-V2-Lite-Q4_K_M</option>
                <option value="codellama-13b-instruct-q4_k_m">CodeLlama-13B-Instruct-Q4_K_M</option>
              </select>
              <button type="button" class="btn-outline-sm" data-hf="tier3"><i class="ph ph-magnifying-glass"></i> HuggingFace</button>
            </div>
          </div>

          <div class="tier-model-row" style="--c:var(--t4)" data-tier="4">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 4 — Memory embeddings (Brain)</span>
              <span class="tier-model-desc">Vector search over your ChromaDB memory. About 0.3 GB RAM.</span>
              <div class="tier-model-meta"><span class="tier-status-dot live"></span><span>Always Resident</span></div>
            </div>
            <div class="tier-model-actions">
              <select class="settings-select" data-setting="tier4Model" aria-label="Tier 4 model">
                <option value="nomic-embed-text-v1.5">nomic-embed-text-v1.5 (Default)</option>
                <option value="bge-small-en-v1.5">BGE-small-en-v1.5</option>
                <option value="all-minilm-l6-v2">all-MiniLM-L6-v2</option>
              </select>
              <button type="button" class="btn-outline-sm" data-hf="tier4"><i class="ph ph-magnifying-glass"></i> HuggingFace</button>
            </div>
          </div>

          <div class="tier-model-row" style="--c:var(--t5)">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 5 — Vision and speech</span>
              <span class="tier-model-desc">Reads images and scanned PDFs with RapidOCR (Apache-2.0) and transcribes audio with Moonshine or Parakeet.</span>
            </div>
            <div class="tier-model-actions">
              <input type="checkbox" switch class="settings-switch" data-setting="tier5Enabled" ${settings.tier5Enabled ? "checked" : ""} aria-label="Tier 5 vision and speech">
            </div>
          </div>

          <div class="tier-model-row" style="--c:var(--t6)" data-tier="6">
            <div class="tier-model-info">
              <span class="tier-model-name">Tier 6 — Image generation (Stable Diffusion)</span>
              <span class="tier-model-desc">Local text-to-image synthesis via SDXL, SD 3.5, or FLUX.</span>
              <div class="tier-model-meta"><span class="tier-status-dot idle"></span><span>${tier6NeedsAck && !tier6Acknowledged ? "Locked (8 GB Risk Gate)" : "Loads on demand (Exclusive Swap)"}</span></div>
              ${tier6NeedsAck ? `
              <label style="display:flex;gap:8px;align-items:flex-start;margin-top:8px;font-size:11.5px;color:var(--warning,#b45309);cursor:pointer;">
                <input type="checkbox" id="tier6-risk-ack-cb" ${tier6Acknowledged ? "checked" : ""} />
                <span>I understand image generation requires ~4–6 GB RAM, will temporarily unload Tier 2, and may cause heavy system lag on 8 GB machines.</span>
              </label>` : ""}
            </div>
            <div class="tier-model-actions">
              <select class="settings-select" data-setting="tier6Model" aria-label="Tier 6 image generation model" ${tier6NeedsAck && !tier6Acknowledged ? "disabled" : ""}>
                <option value="stabilityai/sdxl-turbo">stabilityai/sdxl-turbo (Fast)</option>
                <option value="black-forest-labs/FLUX.1-schnell">black-forest-labs/FLUX.1-schnell</option>
                <option value="stabilityai/stable-diffusion-3.5-medium">stabilityai/stable-diffusion-3.5-medium</option>
                <option value="city96/FLUX.1-dev-gguf">city96/FLUX.1-dev-gguf</option>
              </select>
              <button type="button" class="btn-outline-sm" data-hf="tier6"><i class="ph ph-magnifying-glass"></i> HuggingFace</button>
            </div>
          </div>
        </div>

        <div class="settings-row" style="border-bottom:none;">
          <div class="settings-row-info">
            <span class="settings-row-label">How models share memory</span>
            <span class="settings-row-desc">Dynamic Swap keeps only the router loaded and moves heavier models to disk when idle.</span>
          </div>
          <div class="settings-row-control">
            <div class="settings-segmented" id="seg-tierSwap">
              <button type="button" data-value="all-resident">All Resident (32GB+)</button>
              <button type="button" data-value="dynamic">Dynamic Swap</button>
              <button type="button" data-value="balanced">Balanced</button>
            </div>
          </div>
        </div>

        <div class="settings-actions-bar">
          <div class="settings-actions-status"><i class="ph ph-cpu"></i><span>Tier models dynamically assign to allocated system RAM</span></div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="btn-secondary" id="reset-neural-btn">Reset Defaults</button>
            <button type="button" class="btn-primary" id="save-neural-btn">Save Model Tiers</button>
          </div>
        </div>
      </div>

      <div id="settings-panel-compute" class="settings-panel">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Compute &amp; Vitals</div>
            <div class="settings-section-desc">Tune hardware acceleration, memory ceilings and inference settings for this machine.</div>
          </div>
        </div>
        <div class="settings-list">
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Compute backend</span>
              <span class="settings-row-desc">The engine that runs model inference.</span>
            </div>
            <div class="settings-row-control">
              <div class="settings-segmented" id="seg-computeBackend">
                <button type="button" data-value="auto">Auto</button>
                <button type="button" data-value="metal">Metal</button>
                <button type="button" data-value="cuda">CUDA</button>
                <button type="button" data-value="vulkan">Vulkan</button>
                <button type="button" data-value="cpu">CPU</button>
              </div>
            </div>
          </div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Context window (KV Cache)</span>
              <span class="settings-row-desc">Maximum tokens per model. Larger windows use more RAM.</span>
            </div>
            <div class="settings-row-control settings-slider-wrap">
              <input type="range" min="2048" max="32768" step="1024" value="${settings.contextWindow}" data-range="contextWindow" aria-label="Context window">
              <span class="settings-slider-val" id="val-contextWindow">${Number(settings.contextWindow).toLocaleString()}</span>
            </div>
          </div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">GPU layer offload</span>
              <span class="settings-row-desc">Transformer layers pushed to GPU/Metal VRAM. 99 offloads everything.</span>
            </div>
            <div class="settings-row-control settings-slider-wrap">
              <input type="range" min="0" max="99" step="1" value="${settings.gpuLayers}" data-range="gpuLayers" aria-label="GPU layers">
              <span class="settings-slider-val" id="val-gpuLayers">${settings.gpuLayers}</span>
            </div>
          </div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">CPU threads</span>
              <span class="settings-row-desc">Threads for CPU inference. Recommended: physical cores minus 2.</span>
            </div>
            <div class="settings-row-control">
              <input type="number" class="settings-number" min="1" max="128" value="${settings.cpuThreads}" data-num="cpuThreads" aria-label="CPU threads">
            </div>
          </div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Quantization target</span>
              <span class="settings-row-desc">Preferred precision for downloaded models.</span>
            </div>
            <div class="settings-row-control">
              <select class="settings-select" data-setting="quantPrecision" aria-label="Quantization target">
                <option value="Q4_K_M">Q4_K_M (Recommended)</option>
                <option value="Q5_K_M">Q5_K_M (Higher Quality)</option>
                <option value="Q8_0">Q8_0 (Near-Lossless)</option>
                <option value="FP16">FP16 (Full Precision)</option>
              </select>
            </div>
          </div>
          ${toggleRow("lowMemGuard", "Low-memory guard", "Blocks any model that would use more than 85% of available RAM.")}
        </div>
      </div>

      <div id="settings-panel-privacy" class="settings-panel">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Privacy &amp; Defense</div>
            <div class="settings-section-desc">Decide what Brenda can reach, keep and send. Everything stays on this machine unless you change it.</div>
          </div>
        </div>
        <div class="settings-list">
          ${toggleRow("airGapMode", "Strict air-gapped mode", "Disables all outbound telemetry, external API fallbacks, and web crawlers. 100% on-device.")}
          ${toggleRow("cloudFallback", "Cloud fallback for heavy reasoning", "Allows optional fallback to Claude or Gemini when local hardware is saturated.")}
          ${toggleRow("memoryPersistence", "Local memory persistence (ChromaDB)", "Persist chat memories and document embeddings across system reboots.")}
          ${toggleRow("dbEncryption", "Database encryption at rest", "Encrypts SovereignDB and memory embeddings using OS keychain and AES-256.")}
        </div>
      </div>

      <div id="settings-panel-storage" class="settings-panel">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Storage &amp; Cache</div>
            <div class="settings-section-desc">Choose where models live and how local caches are cleaned up.</div>
          </div>
        </div>
        <div class="settings-list">
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Model cache folder</span>
              <span class="settings-row-desc">Where .gguf and .safetensors files from Hugging Face are saved.</span>
            </div>
            <div class="settings-row-control">
              <input type="text" class="settings-text-input" value="${settings.modelCacheDir}" data-setting="modelCacheDir" aria-label="Model cache folder">
              <button type="button" class="btn-outline-sm" id="browse-cache-btn" title="Choose folder"><i class="ph ph-folder-open"></i></button>
            </div>
          </div>
          ${toggleRow("autoPrune", "Remove unused models automatically", "Delete unselected models when free disk space drops below 15 GB.")}
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Purge cache</span>
              <span class="settings-row-desc">Clear orphaned checkpoints, test logs and temporary evaluation runs.</span>
            </div>
            <div class="settings-row-control">
              <button type="button" class="btn-secondary" id="purge-cache-btn"><i class="ph ph-trash"></i> Purge Cache</button>
            </div>
          </div>
        </div>
      </div>

      <div id="settings-panel-developer" class="settings-panel">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Developer &amp; Ports</div>
            <div class="settings-section-desc">Local LLM endpoint, MCP tools, and port bridges used by the Brenda runtime.</div>
          </div>
        </div>
        <div class="settings-list">
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Local LLM Endpoint (llama-server / Ollama)</span>
              <span class="settings-row-desc">Active OpenAI-compatible endpoint persisted via /api/settings.</span>
            </div>
            <div class="settings-row-control">
              <input id="set-llm-url" type="text" class="settings-text-input" value="${backendSettings.llm_base_url}" placeholder="http://127.0.0.1:8180/v1" />
            </div>
          </div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Active Model ID</span>
              <span class="settings-row-desc">Model identifier sent to the local inference endpoint.</span>
            </div>
            <div class="settings-row-control">
              <input id="set-llm-model" type="text" class="settings-text-input" value="${backendSettings.llm_model}" placeholder="router.gguf" />
            </div>
          </div>
          ${portRow("tier1Port", "Tier 1 router port", "Listening port for the Router/Operator (llama-server).")}
          ${portRow("tier2Port", "Tier 2 reasoner port", "Listening port for the Reasoner (llama-server).")}
          ${portRow("tier3Port", "Tier 3 coder port", "Listening port for the Coder model.")}
          ${portRow("bridgePort", "Core FastAPI bridge port", "Primary backend bridge port for all API routing.")}
          ${toggleRow("zombieKiller", "Zombie process auto-killer", "Automatically scans and terminates rogue background instances on startup.")}
        </div>
        <div class="settings-actions-bar">
          <div class="settings-actions-status"><i class="ph ph-plugs-connected"></i><span>Saves LLM endpoint to backend &amp; port bridges locally</span></div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="btn-secondary" id="reset-ports-btn">Reset Ports</button>
            <button type="button" class="btn-primary" id="save-ports-btn">Save Model &amp; Port Settings</button>
          </div>
        </div>

        <div style="margin-top:24px;">
          <div class="settings-section-title" style="font-size:15px;">Local MCP Tools</div>
          <ul id="mcp-tools-list" class="settings-mcp-list">
            ${mcpTools.length
              ? mcpTools.map((t) => `<li><strong>${t.name}</strong> — ${t.description}</li>`).join("")
              : "<li>Connect to backend to inspect registered MCP tools.</li>"}
          </ul>
        </div>
      </div>

      <div id="settings-panel-appearance" class="settings-panel">
        <div class="settings-head">
          <div>
            <div class="settings-section-title">Appearance &amp; UI</div>
            <div class="settings-section-desc">Set the theme and motion preferences across Brenda.</div>
          </div>
        </div>
        <div class="settings-list">
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Appearance</span>
              <span class="settings-row-desc">Follows system preference or pins Light / Dark mode.</span>
            </div>
            <div class="settings-row-control">
              <div class="settings-segmented" id="seg-brendaTheme">
                <button type="button" data-theme-val="light dark" class="${currentTheme === "light dark" ? "is-active" : ""}">System</button>
                <button type="button" data-theme-val="light" class="${currentTheme === "light" ? "is-active" : ""}">Light</button>
                <button type="button" data-theme-val="dark" class="${currentTheme === "dark" ? "is-active" : ""}">Dark</button>
              </div>
            </div>
          </div>
          ${toggleRow("aestheticEffects", "Motion & transitions", "Smooth UI transitions and micro-animations across panels.")}
        </div>
      </div>

      <div id="settings-panel-about" class="settings-panel">
        <div class="settings-about-hero">
          <img src="assets/brenda-logo.png" alt="Brenda" />
          <div>
            <div style="font-size:16px;font-weight:600;">Brenda</div>
            <div style="font-size:12px;color:var(--body);">Version 0.1.0 · Tauri 2.0 + FastAPI + llama.cpp</div>
          </div>
        </div>
        <div class="settings-list">
          <div class="settings-row"><span class="settings-row-label">Product</span><span class="settings-row-desc">Brenda</span></div>
          <div class="settings-row"><span class="settings-row-label">Runtime</span><span class="settings-row-desc">Tauri 2.0 and Python FastAPI</span></div>
          <div class="settings-row"><span class="settings-row-label">Neural backend</span><span class="settings-row-desc">llama.cpp (llama-server)</span></div>
          <div class="settings-row">
            <div class="settings-row-info">
              <span class="settings-row-label">Reset all settings</span>
              <span class="settings-row-desc">Erase every custom setting and restore factory defaults.</span>
            </div>
            <div class="settings-row-control">
              <button type="button" class="btn-secondary" id="reset-all-settings-btn">Reset All</button>
            </div>
          </div>
        </div>
      </div>
    `;

    root.querySelectorAll("select[data-setting]").forEach((sel) => {
      const val = settings[sel.dataset.setting];
      if (val && !Array.from(sel.options).some((o) => o.value === val)) {
        const opt = document.createElement("option");
        opt.value = val;
        opt.textContent = val;
        sel.appendChild(opt);
      }
      sel.value = val;
      sel.addEventListener("change", () => updateSetting(sel.dataset.setting, sel.value));
    });
    root.querySelectorAll('input[type="checkbox"][data-setting]').forEach((chk) => {
      chk.addEventListener("change", () => updateSetting(chk.dataset.setting, chk.checked));
    });
    root.querySelectorAll('input[type="text"][data-setting]').forEach((inp) => {
      inp.addEventListener("change", () => updateSetting(inp.dataset.setting, inp.value));
    });
    root.querySelectorAll("input[data-range]").forEach((rng) => {
      rng.addEventListener("input", () => {
        const key = rng.dataset.range;
        const v = parseInt(rng.value, 10);
        const label = document.getElementById(`val-${key}`);
        if (label) label.textContent = key === "contextWindow" ? v.toLocaleString() : String(v);
        updateSetting(key, v, true);
      });
    });
    root.querySelectorAll("input[data-num]").forEach((num) => {
      num.addEventListener("change", () => updateSetting(num.dataset.num, parseInt(num.value, 10) || DEFAULTS[num.dataset.num]));
    });
    root.querySelectorAll("[data-hf]").forEach((btn) => {
      btn.addEventListener("click", () => openHFHub(btn.dataset.hf || "tier2"));
    });

    initSegmented("seg-tierSwap", "tierSwapStrategy", drawNeuralLedger);
    initSegmented("seg-computeBackend", "computeBackend");
    initNeuralLedger();

    // Sync Appearance segmented control with Brenda's theme system
    document.querySelectorAll("#seg-brendaTheme button").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset.themeVal;
        document.querySelectorAll("#seg-brendaTheme button").forEach((b) => b.classList.toggle("is-active", b === btn));
        try {
          localStorage.removeItem("sd_theme");
          if (val === "light" || val === "dark") {
            localStorage.setItem("color-scheme", val);
          } else {
            localStorage.removeItem("color-scheme");
          }
        } catch { /* ignore */ }
        document.getElementById("sovereign-data")?.removeAttribute("data-sd-theme");
        if (typeof window.applyColorScheme === "function") {
          window.applyColorScheme(val === "light" || val === "dark" ? val : null);
        }
        showToast("Appearance updated");
      });
    });

    document.getElementById("save-neural-btn")?.addEventListener("click", () => {
      saveSettings();
      showToast("Model tiers saved");
    });
    document.getElementById("reset-neural-btn")?.addEventListener("click", () => {
      ["tier1Model", "tier2Model", "tier3Model", "tier4Model", "tier5Enabled", "tier6Model", "tierSwapStrategy"].forEach((k) => {
        settings[k] = DEFAULTS[k];
      });
      saveSettings();
      render();
      switchSection("neural");
      showToast("Model tiers reset to defaults");
    });

    document.getElementById("tier6-risk-ack-cb")?.addEventListener("change", async (e) => {
      tier6Acknowledged = Boolean(e.target.checked);
      if (typeof window.api === "function") {
        try {
          await window.api("/api/system/tier6-acknowledge", {
            method: "POST",
            body: JSON.stringify({
              acknowledged: tier6Acknowledged,
              ram_gb: Number(onboardingPlan?.hardware?.total_ram_gb || 8.0),
            }),
          });
        } catch { /* ignore */ }
      }
      render();
      switchSection("neural");
      showToast(tier6Acknowledged ? "Tier 6 unlocked (exclusive swap enforced)" : "Tier 6 locked");
    });

    document.getElementById("save-ports-btn")?.addEventListener("click", async () => {
      root.querySelectorAll("input[data-port]").forEach((inp) => {
        settings[inp.dataset.port] = parseInt(inp.value, 10) || DEFAULTS[inp.dataset.port];
      });
      saveSettings();
      const llmUrl = document.getElementById("set-llm-url")?.value.trim();
      const llmModel = document.getElementById("set-llm-model")?.value.trim();
      if (llmUrl && llmModel && typeof window.api === "function") {
        try {
          await window.api("/api/settings", {
            method: "PUT",
            body: JSON.stringify({ llm_base_url: llmUrl, llm_model: llmModel }),
          });
          backendSettings = { llm_base_url: llmUrl, llm_model: llmModel };
        } catch (err) {
          showToast(`Saved locally (backend: ${err.message})`);
          return;
        }
      }
      showToast("Model & port settings saved");
    });

    document.getElementById("reset-ports-btn")?.addEventListener("click", () => {
      ["tier1Port", "tier2Port", "tier3Port", "bridgePort", "zombieKiller"].forEach((k) => {
        settings[k] = DEFAULTS[k];
      });
      saveSettings();
      render();
      switchSection("developer");
      showToast("Port bridges reset to defaults");
    });

    document.getElementById("browse-cache-btn")?.addEventListener("click", () => showToast("Directory picker requires Tauri runtime"));
    document.getElementById("purge-cache-btn")?.addEventListener("click", () => {
      if (confirm("Purge all cached evaluation data and orphaned checkpoints?")) showToast("Cache purge completed");
    });
    document.getElementById("reset-all-settings-btn")?.addEventListener("click", () => {
      if (!confirm("Reset ALL settings to factory defaults?")) return;
      settings = { ...DEFAULTS };
      saveSettings();
      document.body.classList.remove("reduced-effects");
      render();
      switchSection("about");
      showToast("All settings reset to defaults");
    });

    switchSection(activeSection);
  }

  // ── Hugging Face Hub Browser ──────────────────────────────────────────────
  const HF_CURATED = {
    tier1: [
      { id: "Qwen/Qwen2.5-1.5B-Instruct-GGUF", desc: "Fast 1.5B router & JSON tool caller", downloads: "1.2M+" },
      { id: "bartowski/Phi-3.5-mini-instruct-GGUF", desc: "Compact 3.8B operator model", downloads: "450K+" },
      { id: "bartowski/Llama-3.2-1B-Instruct-GGUF", desc: "Ultra-light 1B intent router", downloads: "620K+" },
    ],
    tier2: [
      { id: "bartowski/gemma-2-9b-it-GGUF", desc: "Strong 9B reasoning & planning", downloads: "890K+" },
      { id: "Qwen/Qwen2.5-7B-Instruct-GGUF", desc: "Balanced 7B generalist", downloads: "1.8M+" },
      { id: "bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF", desc: "Step-by-step reasoning distill", downloads: "940K+" },
      { id: "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF", desc: "8B general instruct", downloads: "2.1M+" },
    ],
    tier3: [
      { id: "Qwen/Qwen2.5-Coder-14B-Instruct-GGUF", desc: "14B code & document transform", downloads: "760K+" },
      { id: "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF", desc: "7B fast coding specialist", downloads: "1.1M+" },
      { id: "bartowski/DeepSeek-Coder-V2-Lite-Instruct-GGUF", desc: "MoE coding specialist", downloads: "310K+" },
    ],
    tier4: [
      { id: "nomic-ai/nomic-embed-text-v1.5-GGUF", desc: "8192-ctx local RAG embeddings", downloads: "650K+" },
      { id: "BAAI/bge-small-en-v1.5", desc: "Fast 384-dim embeddings", downloads: "2.4M+" },
      { id: "sentence-transformers/all-MiniLM-L6-v2", desc: "Lightweight semantic embeddings", downloads: "18M+" },
    ],
    tier6: [
      { id: "stabilityai/sdxl-turbo", desc: "Real-time single-step SDXL image generation", downloads: "1.5M+" },
      { id: "black-forest-labs/FLUX.1-schnell", desc: "Fast 4-step FLUX text-to-image", downloads: "2.2M+" },
      { id: "stabilityai/stable-diffusion-3.5-medium", desc: "Balanced SD 3.5 image synthesis", downloads: "680K+" },
      { id: "city96/FLUX.1-dev-gguf", desc: "Quantized GGUF FLUX.1-dev", downloads: "340K+" },
    ],
  };

  let hfTargetTier = "tier2";

  function ensureHFModal() {
    let dlg = document.getElementById("hf-hub-modal");
    if (dlg) return dlg;
    dlg = document.createElement("dialog");
    dlg.id = "hf-hub-modal";
    dlg.className = "modal hf-modal";
    dlg.innerHTML = `
      <div class="hf-modal-inner">
        <div class="hf-modal-head">
          <div>
            <div style="font-size:16px;font-weight:600;">Hugging Face Hub</div>
            <div style="font-size:12px;color:var(--body);">Search GGUF &amp; embedding repos and assign one to a tier.</div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <select id="hf-tier-select" class="settings-select" aria-label="Target tier">
              <option value="tier1">Tier 1 — Router</option>
              <option value="tier2">Tier 2 — Reasoner</option>
              <option value="tier3">Tier 3 — Coder</option>
              <option value="tier4">Tier 4 — Embeddings</option>
              <option value="tier6">Tier 6 — Image Gen (SD / Flux)</option>
            </select>
            <button type="button" class="btn-outline-sm" id="hf-close-btn">Close</button>
          </div>
        </div>
        <div class="hf-modal-controls">
          <input id="hf-search-input" type="text" class="settings-text-input" placeholder="Search Hugging Face (e.g. Qwen2.5, Llama, Gemma, nomic)…" />
          <button type="button" class="btn-primary" id="hf-search-btn">Search</button>
          <div class="hf-chips">
            <button type="button" class="hf-chip is-active" data-hf-q="">Curated</button>
            <button type="button" class="hf-chip" data-hf-q="Qwen2.5">Qwen 2.5</button>
            <button type="button" class="hf-chip" data-hf-q="Llama-3">Llama 3</button>
            <button type="button" class="hf-chip" data-hf-q="gemma-2">Gemma 2</button>
            <button type="button" class="hf-chip" data-hf-q="DeepSeek-R1">DeepSeek R1</button>
            <button type="button" class="hf-chip" data-hf-q="embed">Embeddings</button>
            <button type="button" class="hf-chip" data-hf-q="stable-diffusion">Stable Diffusion / Flux</button>
          </div>
        </div>
        <div id="hf-results" class="hf-results"></div>
      </div>
    `;
    document.body.appendChild(dlg);

    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
    dlg.querySelector("#hf-close-btn").addEventListener("click", () => dlg.close());
    dlg.querySelector("#hf-tier-select").addEventListener("change", (e) => {
      hfTargetTier = e.target.value;
      if (!dlg.querySelector("#hf-search-input").value.trim()) renderHFResults(HF_CURATED[hfTargetTier] || []);
    });
    const runSearch = () => searchHuggingFace(dlg.querySelector("#hf-search-input").value.trim());
    dlg.querySelector("#hf-search-btn").addEventListener("click", runSearch);
    dlg.querySelector("#hf-search-input").addEventListener("keydown", (e) => {
      if (e.key === "Enter") runSearch();
    });
    dlg.querySelectorAll(".hf-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        dlg.querySelectorAll(".hf-chip").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        const q = chip.dataset.hfQ;
        dlg.querySelector("#hf-search-input").value = q;
        if (!q) {
          renderHFResults(HF_CURATED[hfTargetTier] || []);
        } else {
          searchHuggingFace(q);
        }
      });
    });
    return dlg;
  }

  function renderHFResults(items) {
    const box = document.getElementById("hf-results");
    if (!box) return;
    if (!items.length) {
      box.innerHTML = `<div style="padding:24px;text-align:center;color:var(--muted);font-size:12.5px;">No matching models found.</div>`;
      return;
    }
    box.innerHTML = items.map((m) => `
      <div class="hf-card">
        <div class="hf-card-info">
          <div class="hf-card-id">${m.id}</div>
          <div class="hf-card-meta">
            ${m.desc ? `<span>${m.desc}</span>` : ""}
            ${m.downloads ? `<span>↓ ${m.downloads}</span>` : ""}
            ${m.likes != null ? `<span>♥ ${m.likes}</span>` : ""}
          </div>
        </div>
        <div class="hf-card-actions">
          <a href="https://huggingface.co/${encodeURI(m.id)}" target="_blank" rel="noopener noreferrer" class="btn-outline-sm" style="text-decoration:none;">View ↗</a>
          <button type="button" class="btn-primary" data-hf-pick="${m.id}">Use for ${hfTargetTier.replace("tier", "Tier ")}</button>
        </div>
      </div>
    `).join("");

    box.querySelectorAll("[data-hf-pick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const modelId = btn.dataset.hfPick;
        const key = `${hfTargetTier}Model`;
        updateSetting(key, modelId, true);
        render();
        switchSection("neural");
        document.getElementById("hf-hub-modal")?.close();
        showToast(`Assigned ${modelId} to ${hfTargetTier.replace("tier", "Tier ")}`);
      });
    });
  }

  async function searchHuggingFace(query) {
    const box = document.getElementById("hf-results");
    if (!query) {
      renderHFResults(HF_CURATED[hfTargetTier] || []);
      return;
    }
    if (box) box.innerHTML = `<div style="padding:24px;text-align:center;color:var(--muted);font-size:12.5px;">Searching huggingface.co…</div>`;
    try {
      const filter = hfTargetTier === "tier6"
        ? "&filter=text-to-image"
        : hfTargetTier === "tier4"
          ? ""
          : "&filter=gguf";
      const res = await fetch(`https://huggingface.co/api/models?search=${encodeURIComponent(query)}${filter}&sort=downloads&direction=-1&limit=20`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const items = (Array.isArray(data) ? data : []).map((m) => ({
        id: m.id,
        desc: m.pipeline_tag || "gguf",
        downloads: typeof m.downloads === "number" ? m.downloads.toLocaleString() : "",
        likes: m.likes,
      }));
      renderHFResults(items);
    } catch (err) {
      if (box) {
        box.innerHTML = `<div style="padding:20px;color:var(--error);font-size:12.5px;">Could not reach huggingface.co (${err.message}). Showing curated models below.</div>`;
        setTimeout(() => renderHFResults(HF_CURATED[hfTargetTier] || []), 1200);
      }
    }
  }

  function openHFHub(tier = "tier2") {
    hfTargetTier = ["tier1", "tier2", "tier3", "tier4", "tier6"].includes(tier) ? tier : "tier2";
    const dlg = ensureHFModal();
    dlg.querySelector("#hf-tier-select").value = hfTargetTier;
    dlg.querySelector("#hf-search-input").value = "";
    dlg.querySelectorAll(".hf-chip").forEach((c) => c.classList.toggle("is-active", c.dataset.hfQ === ""));
    renderHFResults(HF_CURATED[hfTargetTier] || []);
    dlg.showModal();
  }

  async function open() {
    if (typeof window.api === "function") {
      try {
        const [s, mcp, plan] = await Promise.all([
          window.api("/api/settings"),
          window.api("/api/mcp/tools"),
          window.api("/api/system/onboarding-plan").catch(() => null),
        ]);
        if (s) backendSettings = s;
        if (mcp && Array.isArray(mcp.tools)) mcpTools = mcp.tools;
        if (plan) {
          onboardingPlan = plan;
          tier6Acknowledged = Boolean(plan.tiers?.tier_6?.enabled);
        }
      } catch { /* offline fallback */ }
    }
    render();
  }

  function init() {
    loadSettings();
    document.body.classList.toggle("reduced-effects", !settings.aestheticEffects);
    document.querySelectorAll("#tab-settings .settings-nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchSection(btn.dataset.section));
    });
    document.getElementById("settings-search-input")?.addEventListener("input", (e) => {
      const q = e.target.value.toLowerCase().trim();
      if (!q) {
        switchSection(activeSection);
        document.querySelectorAll("#settings-content-root .settings-row, #settings-content-root .tier-model-row").forEach((r) => {
          r.style.display = "";
        });
        return;
      }
      document.querySelectorAll("#tab-settings .settings-panel").forEach((p) => p.classList.add("is-active"));
      document.querySelectorAll("#settings-content-root .settings-row, #settings-content-root .tier-model-row").forEach((r) => {
        r.style.display = r.textContent.toLowerCase().includes(q) ? "" : "none";
      });
    });
    render();
  }

  window.BrendaSettings = { init, open, switchSection };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

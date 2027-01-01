// Brenda Tier 1 Presentation Layer — zero business logic, zero direct DB access.
// All state mutations & queries call Tier 2 FastAPI endpoints.
const _isRemoteTunnel =
  window.location.protocol.startsWith("http") &&
  !["127.0.0.1", "localhost"].includes(window.location.hostname) &&
  window.location.hostname !== "tauri.localhost";
const _isBackendOrigin = (
  (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost") &&
  window.location.port !== "" &&
  window.location.port !== "5173" &&
  window.location.port !== "3000"
) || _isRemoteTunnel;
const API_BASE = _isBackendOrigin ? window.location.origin : "http://127.0.0.1:18765";
window.API_BASE_URL = API_BASE;

function _promptRemoteApiKey(errorMsg = "") {
  if (!_isRemoteTunnel || document.getElementById("brenda-tunnel-auth-modal")) return;
  const overlay = document.createElement("div");
  overlay.id = "brenda-tunnel-auth-modal";
  overlay.style.cssText = "position:fixed;inset:0;z-index:99999;background:rgba(10,12,18,0.88);display:flex;align-items:center;justify-content:center;padding:20px;";
  overlay.innerHTML = `
    <div style="width:100%;max-width:380px;background:#161922;border:1px solid #2b3142;border-radius:12px;padding:20px;color:#e6e8ef;font-family:inherit;">
      <div style="font-size:15px;font-weight:600;margin-bottom:6px;">Brenda Tunnel Access</div>
      <div style="font-size:12.5px;opacity:0.75;margin-bottom:12px;">Enter a <code>brenda_...</code> API key to unlock remote access.</div>
      <input id="brenda-remote-key-input" type="password" placeholder="brenda_..." style="width:100%;box-sizing:border-box;padding:8px 10px;border-radius:8px;border:1px solid #2b3142;background:#0f1117;color:#e6e8ef;margin-bottom:10px;" />
      <div id="brenda-remote-key-err" style="font-size:12px;color:#ff7759;margin-bottom:8px;display:${errorMsg ? "block" : "none"};"></div>
      <button id="brenda-remote-key-submit" type="button" style="width:100%;padding:9px;border-radius:8px;border:none;background:#4f7cff;color:#fff;font-weight:600;cursor:pointer;">Unlock</button>
    </div>`;
  document.body.appendChild(overlay);
  const errEl = overlay.querySelector("#brenda-remote-key-err");
  if (errorMsg && errEl) errEl.textContent = errorMsg;
  const submit = async () => {
    const key = (overlay.querySelector("#brenda-remote-key-input")?.value || "").trim();
    if (!key) return;
    try {
      const r = await fetch(`${API_BASE}/api/keys/verify`, { method: "POST", headers: { "X-API-Key": key } });
      if (!r.ok) throw new Error("Invalid API key");
      const sec = window.location.protocol === "https:" ? "; Secure" : "";
      document.cookie = `brenda_api_key=${encodeURIComponent(key)}; path=/; SameSite=Lax${sec}`;
      window.location.reload();
    } catch (e) {
      if (errEl) { errEl.textContent = e.message || "Invalid key"; errEl.style.display = "block"; }
    }
  };
  overlay.querySelector("#brenda-remote-key-submit")?.addEventListener("click", submit);
  overlay.querySelector("#brenda-remote-key-input")?.addEventListener("keydown", (e) => { if (e.key === "Enter") submit(); });
}

if (_isRemoteTunnel && !document.cookie.split(";").some((c) => c.trim().startsWith("brenda_api_key="))) {
  window.addEventListener("DOMContentLoaded", () => _promptRemoteApiKey());
}

// ── Theme Management (Light / Dark / System) ────────────────────────────────
const colorSchemeMedia = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

function getSystemScheme() {
  return colorSchemeMedia?.matches ? "dark" : "light";
}

function getStoredScheme() {
  try {
    const val = localStorage.getItem("color-scheme");
    return val === "light" || val === "dark" ? val : null;
  } catch {
    return null;
  }
}

function applyColorScheme(stored = getStoredScheme()) {
  const metaContent = stored || "light dark";
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) meta.content = metaContent;

  const isDark = (stored || getSystemScheme()) === "dark";
  document.documentElement.classList.toggle("dark", isDark);
  document.documentElement.classList.toggle("light", !isDark);

  const toggleBtn = document.getElementById("btn-theme-toggle");
  if (toggleBtn) {
    toggleBtn.setAttribute("aria-pressed", String(isDark));
    toggleBtn.title = isDark ? "Switch to light theme" : "Switch to dark theme";
  }

  const themeSelect = document.getElementById("set-theme-select");
  if (themeSelect) {
    const sysOpt = themeSelect.querySelector('option[value="light dark"]');
    if (sysOpt) sysOpt.textContent = `System (Currently ${getSystemScheme()})`;
    themeSelect.value = metaContent;
  }

  const sdRoot = document.getElementById("sovereign-data");
  if (sdRoot && !sdRoot.hasAttribute("data-sd-theme")) {
    const sdToggle = document.getElementById("sd-theme-toggle");
    if (sdToggle) sdToggle.innerHTML = isDark ? '<i class="ph ph-sun" aria-hidden="true"></i> Light' : '<i class="ph ph-moon" aria-hidden="true"></i> Dark';
  }

  const architectFrame = document.getElementById("site-architect-iframe");
  if (architectFrame?.contentWindow) {
    try {
      architectFrame.contentWindow.postMessage({ type: "SET_THEME", theme: isDark ? "dark" : "light" }, "*");
    } catch {
      // ignore cross-origin frame errors before load
    }
  }
}

document.getElementById("btn-theme-toggle")?.addEventListener("click", () => {
  const isDarkNow = document.documentElement.classList.contains("dark");
  const target = isDarkNow ? "light" : "dark";
  try {
    localStorage.removeItem("sd_theme");
    if (target === getSystemScheme()) {
      localStorage.removeItem("color-scheme");
    } else {
      localStorage.setItem("color-scheme", target);
    }
  } catch {
    // ignore storage errors
  }
  document.getElementById("sovereign-data")?.removeAttribute("data-sd-theme");
  applyColorScheme(target === getSystemScheme() ? null : target);
});

document.getElementById("set-theme-select")?.addEventListener("change", (e) => {
  const val = e.target.value;
  try {
    localStorage.removeItem("sd_theme");
    if (val === "light" || val === "dark") {
      localStorage.setItem("color-scheme", val);
    } else {
      localStorage.removeItem("color-scheme");
    }
  } catch {
    // ignore storage errors
  }
  document.getElementById("sovereign-data")?.removeAttribute("data-sd-theme");
  applyColorScheme(val === "light" || val === "dark" ? val : null);
});

colorSchemeMedia?.addEventListener("change", () => applyColorScheme());
window.addEventListener("storage", (e) => {
  if (e.key === "color-scheme") applyColorScheme();
window.applyColorScheme = applyColorScheme;
});
applyColorScheme();
window.applyColorScheme = applyColorScheme;

let activeDraftId = null;
let activeTableId = null;
let activeTableName = null;
let lastDagRunId = null;
let pendingConfirmId = null;
const chatHistory = [];

async function api(path, opts = {}) {
  const headers = opts.body instanceof FormData ? (opts.headers || {}) : { "Content-Type": "application/json", ...(opts.headers || {}) };
  const res = await fetch(`${API_BASE}${path}`, { ...opts, headers });
  const raw = await res.text();
  let data = {};
  try {
    data = raw ? JSON.parse(raw) : {};
  } catch {
    data = { detail: raw };
  }
  if (!res.ok) {
    if (res.status === 401 && _isRemoteTunnel) _promptRemoteApiKey("API key required or invalid");
    const msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return data;
}
window.api = api;

// ── Tab Navigation ───────────────────────────────────────────────────────────
const sidebarChatBtn = document.getElementById("btn-sidebar-chat");

function syncLayoutPills(activeKey) {
  document.querySelectorAll(".layout-pill").forEach((p) => {
    const isMatch = activeKey === "chat" ? p.dataset.jumpChat === "true" : p.dataset.jumpTab === activeKey;
    p.classList.toggle("active", isMatch);
  });
}

function openChatView() {
  document.querySelectorAll(".nav-btn[data-tab]").forEach((b) => b.classList.remove("active"));
  document.getElementById("btn-open-settings")?.classList.remove("active");
  sidebarChatBtn.classList.add("active");
  const cv = document.getElementById("chat-view");
  cv.classList.remove("hidden", "docked");
  document.querySelector(".workspace")?.classList.add("hidden");
  syncLayoutPills("chat");
  const headerCrumb = document.getElementById("header-tab-name");
  if (headerCrumb) headerCrumb.textContent = "chat";
}

sidebarChatBtn.addEventListener("click", openChatView);

document.querySelectorAll(".nav-btn[data-tab]").forEach((btn) => {
  btn.addEventListener("click", () => {
    sidebarChatBtn.classList.remove("active");
    document.getElementById("btn-open-settings")?.classList.remove("active");
    document.querySelectorAll(".nav-btn[data-tab]").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.querySelector(".workspace")?.classList.remove("hidden");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    document.getElementById("chat-view").classList.add("hidden");
    document.getElementById("chat-view").classList.remove("docked");
    syncLayoutPills(btn.dataset.tab);
    const headerCrumb = document.getElementById("header-tab-name");
    if (headerCrumb) headerCrumb.textContent = btn.dataset.tab;
    if (btn.dataset.tab === "draft") {
      loadDrafts();
    }
    if (btn.dataset.tab === "aura" && typeof window.initAuraStudio === "function") {
      window.initAuraStudio();
    }
    if (btn.dataset.tab === "site-architect") {
      initSiteArchitect();
    }
    if (btn.dataset.tab === "ledger" && typeof window.initSovereignData === "function") {
      window.initSovereignData();
    }
    if (btn.dataset.tab === "api-keys") {
      loadBrendaApiKeys();
      checkBrendaTunnelStatus();
    }
  });
});

// ── Human Confirmation Modal ─────────────────────────────────────────────────
let pendingProposal = null;

function openConfirmModal(proposal) {
  pendingConfirmId = proposal.confirm_id;
  pendingProposal = proposal;
  document.getElementById("confirm-summary").textContent = proposal.summary || "";
  document.getElementById("confirm-tool").textContent = proposal.tool_name || "";
  document.getElementById("confirm-destination").textContent = proposal.destination || "";
  document.getElementById("confirm-args").textContent = JSON.stringify(proposal.resolved_args ?? {}, null, 2);
  document.getElementById("confirm-diff").textContent = JSON.stringify(
    {
      before: proposal.diff_before,
      after: proposal.diff_after,
      before_state_hash: proposal.before_state_hash,
      action_hash: proposal.action_hash,
    },
    null,
    2
  );
  document.getElementById("modal-confirm").showModal();
}

document.getElementById("btn-confirm-approve").addEventListener("click", async () => {
  if (!pendingConfirmId) return;
  const confirmBody = pendingProposal
    ? {
        approved_by: "user",
        expected_tool_name: pendingProposal.tool_name,
        expected_resolved_args: pendingProposal.resolved_args,
        expected_destination: pendingProposal.destination,
        expected_action_hash: pendingProposal.action_hash,
      }
    : { approved_by: "user" };
  await api(`/api/security/confirm/${pendingConfirmId}`, {
    method: "POST",
    headers: { "X-Brenda-Origin": "user_direct" },
    body: JSON.stringify(confirmBody),
  });
  pendingConfirmId = null;
  pendingProposal = null;
  document.getElementById("modal-confirm").close();
  await Promise.all([loadDrafts(), loadLedgerTables()]);
});

document.getElementById("btn-confirm-cancel").addEventListener("click", async () => {
  if (pendingConfirmId) {
    await api(`/api/security/cancel/${pendingConfirmId}`, { method: "POST" }).catch(() => {});
    pendingConfirmId = null;
  }
  document.getElementById("modal-confirm").close();
});

// ── 1. Brain (Knowledge Base Cards + Dropzone + Filters) ─────────────────────
let brainDocsCache = [];
let brainFilter = "all";
let brainFolder = "all";

function renderBrainDocs() {
  const grid = document.getElementById("brain-docs-grid");
  const foldersList = document.getElementById("brain-folders-list");
  document.getElementById("brain-count-pill").textContent = `${brainDocsCache.length} doc(s)`;

  const folders = Array.from(new Set(brainDocsCache.map((d) => (d.source || "manual").split(":")[0])));
  foldersList.innerHTML = "";
  folders.forEach((f) => {
    const li = document.createElement("li");
    li.className = brainFolder === f ? "active" : "";
    const icon = document.createElement("i");
    icon.className = "ph ph-folder";
    icon.setAttribute("aria-hidden", "true");
    li.append(icon, ` ${f}`);
    li.onclick = () => {
      brainFolder = brainFolder === f ? "all" : f;
      renderBrainDocs();
    };
    foldersList.appendChild(li);
  });

  const filtered = brainDocsCache.filter((d) => {
    const folder = (d.source || "manual").split(":")[0];
    if (brainFolder !== "all" && folder !== brainFolder) return false;
    const low = (d.title || "").toLowerCase();
    if (brainFilter === "pdf") return low.endsWith(".pdf");
    if (brainFilter === "md") return low.endsWith(".md");
    if (brainFilter === "other") return !low.endsWith(".pdf") && !low.endsWith(".md");
    return true;
  });

  grid.innerHTML = "";
  filtered.forEach((d) => {
    const card = document.createElement("div");
    card.className = "doc-card";
    const updated = d.created_at ? new Date(d.created_at * 1000).toLocaleDateString() : "Today";
    const folder = (d.source || "manual").split(":")[0];
    card.innerHTML = `
      <div class="doc-card-top">
        <span class="doc-icon"><i class="ph ph-file-text" aria-hidden="true"></i></span>
        <span class="ready-badge">READY</span>
      </div>
      <div class="doc-title" title="${d.title}">${d.title}</div>
      <div class="doc-meta"><span><i class="ph ph-folder" aria-hidden="true"></i> ${folder}</span><span>${d.chunk_count} chunks</span></div>
      <div class="doc-footer"><span>UPDATED ${updated}</span></div>
    `;
    const previewEl = document.createElement("div");
    const isPdf = (d.has_raw_pdf ?? (d.title || "").toLowerCase().endsWith(".pdf")) && !d.pdf_failed;
    if (isPdf) {
      previewEl.className = "doc-preview doc-preview-pdf";
      const img = document.createElement("img");
      img.src = `${API_BASE}/api/rag/docs/${encodeURIComponent(d.id)}/thumbnail`;
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.onerror = async () => {
        if (!img.dataset.fallbackTried) {
          img.dataset.fallbackTried = "1";
          try {
            const { pages } = await api(`/api/rag/docs/${d.id}/pages`);
            if (pages && pages[0] && pages[0].data_url) {
              img.src = pages[0].data_url;
              return;
            }
          } catch { /* fall through to text preview */ }
        }
        previewEl.className = "doc-preview doc-preview-text";
        previewEl.textContent = d.preview || "PDF document";
      };
      previewEl.appendChild(img);
    } else {
      previewEl.className = "doc-preview doc-preview-text";
      previewEl.textContent = d.preview || (d.preview === undefined ? "Loading preview..." : "No text preview available");
      if (d.preview === undefined) {
        api(`/api/rag/docs/${d.id}`)
          .then(({ document: full }) => {
            previewEl.textContent = (full && full.content ? full.content.slice(0, 240) : "") || "No text preview available";
          })
          .catch(() => {
            previewEl.textContent = "No text preview available";
          });
      }
    }
    card.insertBefore(previewEl, card.querySelector(".doc-title"));
async function openBrainDocument(docIdOrTitle, targetPage = null) {
  let docId = docIdOrTitle;
  if (docId && !String(docId).startsWith("doc_")) {
    if (!brainDocsCache.length) {
      try {
        const res = await api("/api/rag/docs");
        brainDocsCache = res.documents || [];
      } catch {}
    }
    const found = brainDocsCache.find((x) => x.title === docIdOrTitle || x.id === docIdOrTitle);
    if (found) docId = found.id;
  }
  if (!docId) return;
  const { document: full } = await api(`/api/rag/docs/${docId}`);
  document.getElementById("brain-modal-title").textContent = full.title;
  document.getElementById("brain-modal-meta").textContent = `${full.chunk_count} chunks · ${full.source}`;
  const pdfBox = document.getElementById("brain-modal-pdf-pages");
  const pdfControls = document.getElementById("brain-pdf-controls");
  const textPre = document.getElementById("brain-modal-content");
  if (full.has_raw_pdf) {
    const { pages } = await api(`/api/rag/docs/${docId}/pages`);
    pdfBox.innerHTML = pages
      .map((p) => `<img class="pdf-page-img" data-pdf-page="${p.page}" src="${p.data_url}" alt="Page ${p.page}" /><div class="pdf-page-label">Page ${p.page} of ${pages.length}</div>`)
      .join("");
    pdfBox.classList.remove("hidden");
    pdfControls.classList.remove("hidden");
    textPre.classList.add("hidden");
  } else {
    pdfBox.innerHTML = "";
    pdfBox.classList.add("hidden");
    pdfControls.classList.add("hidden");
    textPre.textContent = full.content || "(empty)";
    textPre.classList.remove("hidden");
  }
  document.getElementById("modal-brain-doc").showModal();
  if (full.has_raw_pdf && targetPage) {
    const targetEl = pdfBox.querySelector(`[data-pdf-page="${targetPage}"]`);
    if (targetEl) targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

    card.style.cursor = "pointer";
    card.onclick = () => openBrainDocument(d.id);
    const del = document.createElement("button");
    del.className = "icon-btn";
    del.setAttribute("aria-label", "Delete document");
    del.innerHTML = '<i class="ph ph-trash" aria-hidden="true"></i>';
    del.onclick = async (e) => {
      e.stopPropagation();
      await api(`/api/rag/docs/${d.id}`, { method: "DELETE" });
      await loadBrainDocs();
    };
    card.querySelector(".doc-footer").appendChild(del);
    grid.appendChild(card);
  });
}

async function loadBrainDocs() {
  const { documents, embedder_degraded, embedder_warning } = await api("/api/rag/docs");
  let banner = document.getElementById("brain-degraded-banner");
  if (embedder_degraded) {
    if (!banner) {
      banner = document.createElement("div");
      banner.id = "brain-degraded-banner";
      banner.style.cssText = "background:#fef3c7;color:#92400e;border:1px solid #f59e0b;padding:8px 12px;border-radius:6px;margin-bottom:10px;font-size:13px;font-weight:500;";
      const grid = document.getElementById("brain-grid");
      if (grid && grid.parentNode) grid.parentNode.insertBefore(banner, grid);
    }
    banner.textContent = embedder_warning || "Semantic search is degraded; using keyword fallback";
  } else if (banner) {
    banner.remove();
  }
  brainDocsCache = documents;
  renderBrainDocs();
}

async function navigateToLedgerTable(tableId) {
  const tabBtn = document.querySelector('[data-tab="ledger"]');
  if (tabBtn) tabBtn.click();
  if (typeof window.initSovereignData === "function") await window.initSovereignData();
  if (tableId && typeof window.openTableSheet === "function") await window.openTableSheet(tableId);
}

async function indexFileInBrain(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await api("/api/rag/upload", { method: "POST", body: form });
  await loadBrainDocs();
  return res && res.document ? res.document : null;
}

function showBrainSpreadsheetBanner(file) {
  const banner = document.getElementById("brain-sheet-banner");
  if (!banner) return indexFileInBrain(file);
  banner.classList.remove("hidden");
  banner.innerHTML = "";

  const info = document.createElement("div");
  info.className = "brain-sheet-info";
  const strong = document.createElement("strong");
  strong.textContent = file.name;
  const sub = document.createElement("span");
  sub.textContent = "Spreadsheet detected — choose how to ingest:";
  info.append(strong, sub);

  const actions = document.createElement("div");
  actions.className = "brain-sheet-actions";

  const btnBrain = document.createElement("button");
  btnBrain.type = "button";
  btnBrain.className = "btn-secondary";
  btnBrain.textContent = "Index in Brain";

  const btnLedger = document.createElement("button");
  btnLedger.type = "button";
  btnLedger.className = "btn-secondary";
  btnLedger.textContent = "Open in Ledger";

  const btnBoth = document.createElement("button");
  btnBoth.type = "button";
  btnBoth.className = "btn-primary";
  btnBoth.textContent = "Both";

  const btnClose = document.createElement("button");
  btnClose.type = "button";
  btnClose.className = "brain-sheet-dismiss";
  btnClose.textContent = "×";
  btnClose.title = "Dismiss";
  btnClose.onclick = () => banner.classList.add("hidden");

  const setBusy = (busy) => {
    btnBrain.disabled = busy;
    btnLedger.disabled = busy;
    btnBoth.disabled = busy;
  };

  btnBrain.onclick = async () => {
    setBusy(true);
    try {
      await indexFileInBrain(file);
      banner.classList.add("hidden");
      window.LedgerImport?.showGlobalToast(`Indexed "${file.name}" in Brain`);
    } catch (e) {
      window.LedgerImport?.showGlobalToast(e.message || "Brain indexing failed");
    } finally {
      setBusy(false);
    }
  };

  btnLedger.onclick = async () => {
    setBusy(true);
    try {
      await window.LedgerImport.openSheetImportFlow(file, {
        onSuccess: (res) => {
          banner.classList.add("hidden");
          window.LedgerImport.showGlobalToast(
            `Imported ${res.row_count} rows into "${res.table_name}"`,
            "Open in Ledger",
            () => navigateToLedgerTable(res.table_id)
          );
        },
      });
    } finally {
      setBusy(false);
    }
  };

  btnBoth.onclick = async () => {
    setBusy(true);
    let doc = null;
    try {
      doc = await indexFileInBrain(file);
    } catch (e) {
      window.LedgerImport?.showGlobalToast(`Brain indexing failed: ${e.message || e}`);
      setBusy(false);
      return;
    }
    try {
      await window.LedgerImport.openSheetImportFlow(file, {
        brainDocId: doc ? doc.id : null,
        onSuccess: (res) => {
          banner.classList.add("hidden");
          window.LedgerImport.showGlobalToast(
            `Indexed in Brain & imported ${res.row_count} rows`,
            "Open in Ledger",
            () => navigateToLedgerTable(res.table_id)
          );
        },
        onError: (msg) => {
          banner.classList.add("hidden");
          window.LedgerImport.showGlobalToast(`Indexed in Brain, but Ledger import failed: ${msg}`);
        },
      });
    } finally {
      setBusy(false);
    }
  };

  actions.append(btnBrain, btnLedger, btnBoth, btnClose);
  banner.append(info, actions);
}

async function uploadBrainFile(file) {
  if (!file) return;
  if (window.LedgerImport && window.LedgerImport.isSpreadsheetFile(file)) {
    showBrainSpreadsheetBanner(file);
    return;
  }
  await indexFileInBrain(file);
}

let pdfZoomPct = 82;
function applyPdfZoom() {
  document.getElementById("brain-modal-pdf-pages").style.setProperty("--pdf-zoom", `${pdfZoomPct}%`);
  document.getElementById("brain-pdf-zoom").textContent = `${Math.round((pdfZoomPct / 82) * 100)}%`;
}
document.getElementById("btn-pdf-zoom-in").addEventListener("click", () => {
  pdfZoomPct = Math.min(100, pdfZoomPct + 10);
  applyPdfZoom();
});
document.getElementById("btn-pdf-zoom-out").addEventListener("click", () => {
  pdfZoomPct = Math.max(42, pdfZoomPct - 10);
  applyPdfZoom();
});

document.getElementById("btn-close-brain-doc").addEventListener("click", () => {
  document.getElementById("modal-brain-doc").close();
});

document.getElementById("btn-brain-quick-add").addEventListener("click", () => {
  document.getElementById("brain-paste-card").classList.toggle("hidden");
});

document.getElementById("btn-brain-browse").addEventListener("click", () => document.getElementById("brain-file").click());
document.getElementById("btn-brain-upload-trigger").addEventListener("click", () => document.getElementById("brain-file").click());
document.getElementById("brain-file").addEventListener("change", async (e) => {
  if (e.target.files.length) await uploadBrainFile(e.target.files[0]);
  e.target.value = "";
});

const dropzone = document.getElementById("brain-dropzone");
dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", async (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length) await uploadBrainFile(e.dataTransfer.files[0]);
});

document.querySelectorAll(".filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    brainFilter = pill.dataset.filter;
    renderBrainDocs();
  });
});

document.querySelector('[data-kb-folder="all"]').addEventListener("click", () => {
  brainFolder = "all";
  renderBrainDocs();
});

document.getElementById("btn-brain-ingest").addEventListener("click", async () => {
  const title = document.getElementById("brain-title").value.trim();
  const content = document.getElementById("brain-content").value.trim();
  if (!title || !content) return;
  await api("/api/rag/ingest", { method: "POST", body: JSON.stringify({ title, content }) });
  document.getElementById("brain-title").value = "";
  document.getElementById("brain-content").value = "";
  document.getElementById("brain-paste-card").classList.add("hidden");
  await loadBrainDocs();
});

document.getElementById("btn-brain-search").addEventListener("click", async () => {
  const query = document.getElementById("brain-query").value.trim();
  if (!query) return;
  const { hits } = await api("/api/rag/search", { method: "POST", body: JSON.stringify({ query, limit: 6 }) });
  const box = document.getElementById("brain-results");
  box.innerHTML = hits.length
    ? hits.map((h) => `<div style="margin-bottom:10px;"><strong>${h.title || "Doc"}</strong> <span class="badge-taint">tainted</span> (RRF ${h.rrf_score})<br/>${h.content}</div>`).join("")
    : "No matches.";
  document.getElementById("brain-search-wrap").classList.remove("hidden");
});

document.getElementById("btn-brain-clear-search").addEventListener("click", () => {
  document.getElementById("brain-search-wrap").classList.add("hidden");
  document.getElementById("brain-query").value = "";
});

// ── 2. Draft (Finch Draft TipTap Editor) ─────────────────────────────────────
async function loadDrafts() {
  if (window.finchDocs && typeof window.finchDocs.initDraft === "function") {
    await window.finchDocs.initDraft();
  }
}

// ── 3. Ledger (Sovereign Data + App View + Interactive Builder) ──────────────
async function loadLedgerTables() {
  if (typeof window.initSovereignData === "function") {
    await window.initSovereignData();
  }
}

// ── 4. DAG Engine (Visual Canvas + Node Palette + Inspector) ─────────────────
const DEFAULT_DAG = {
  nodes: [
    { id: "1", type: "rag_search", x: 60, y: 160, params: { query: "Brenda", limit: 3 } },
    { id: "2", type: "human_gate", x: 370, y: 160, params: { prompt: "Approve RAG output?" } },
    { id: "3", type: "output", x: 680, y: 160, params: { text: "Summary: {{ node.1.text }}" } },
  ],
  edges: [
    { source: "1", target: "2" },
    { source: "2", target: "3" },
  ],
};

let currentDag = JSON.parse(JSON.stringify(DEFAULT_DAG));
let currentWorkflowId = null;
let selectedDagNodeId = null;
let connectSourceId = null;
let lastNodeStatuses = {};
let lastNodeTraces = {};
let dagZoom = 1;
let dagPan = { x: 0, y: 0 };
let dagLocked = false;
let dagPanMode = false;

const DAG_NODE_WIDTH = 248;
const DAG_NODE_PORT_Y = 52;

function dagNodeIconSvg(type) {
  const icons = {
    trigger_manual: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="6 3 20 12 6 21 6 3"/></svg>',
    rag_search: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',
    brain_ingest_url: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a4 4 0 0 0-4 4v2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8a2 2 0 0 0-2-2h-2V6a4 4 0 0 0-4-4Z"/></svg>',
    human_gate: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="6" x2="6" y1="3" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/></svg>',
    output: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
    llm_generate: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v3m0 12v3M3 12h3m12 0h3m-3.5-6.5-2 2m-7 7-2 2m0-11 2 2m7 7 2 2"/></svg>',
    web_fetch: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    draft_read: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>',
    draft_create: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    ledger_query: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/></svg>',
    ledger_add_row: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/></svg>',
    ledger_aggregate: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/></svg>',
  };
  return icons[type] || '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>';
}

function dagStatusBadge(status) {
  if (status === "completed" || status === "success") return { label: "Success", cls: "success" };
  if (status === "failed" || status === "error") return { label: "Failed", cls: "failed" };
  if (status === "awaiting_approval") return { label: "Awaiting", cls: "warn" };
  if (status === "skipped") return { label: "Skipped", cls: "neutral" };
  return { label: "Idle", cls: "neutral" };
}

function syncDagJson() {
  document.getElementById("dag-graph-json").value = JSON.stringify(currentDag, null, 2);
}

function addDagEdge(sourceId, targetId) {
  if (!sourceId || !targetId || sourceId === targetId) return;
  const exists = currentDag.edges.some((e) => e.source === sourceId && e.target === targetId);
  if (!exists) currentDag.edges.push({ source: sourceId, target: targetId });
}

function renderDagEdges(previewEdge = null) {
  const svg = document.getElementById("dag-edges-svg");
  const labelsEl = document.getElementById("dag-labels-layer");
  const byId = Object.fromEntries(currentDag.nodes.map((n) => [n.id, n]));
  let pathsHtml = "";
  let labelsHtml = "";

  currentDag.edges.forEach((e) => {
    const s = byId[e.source];
    const t = byId[e.target];
    if (!s || !t) return;
    const x1 = (s.x ?? 60) + DAG_NODE_WIDTH;
    const y1 = (s.y ?? 160) + DAG_NODE_PORT_Y;
    const x2 = t.x ?? 370;
    const y2 = (t.y ?? 160) + DAG_NODE_PORT_Y;
    const midX = (x1 + x2) / 2;
    const d = `M ${x1} ${y1} L ${midX} ${y1} L ${midX} ${y2} L ${x2} ${y2}`;
    const dash = e.dashed === false ? "" : 'stroke-dasharray="4 4"';
    pathsHtml += `<path d="${d}" fill="none" stroke="var(--hairline-strong)" stroke-width="1.5" ${dash} />`;
    if (e.label) {
      const ly = y1 + (y2 - y1) * 0.5;
      labelsHtml += `<div class="edge-label" style="left:${midX}px;top:${ly}px">${e.label}</div>`;
    }
  });

  if (previewEdge) {
    const { x1, y1, x2, y2 } = previewEdge;
    const midX = (x1 + x2) / 2;
    const d = `M ${x1} ${y1} L ${midX} ${y1} L ${midX} ${y2} L ${x2} ${y2}`;
    pathsHtml += `<path d="${d}" fill="none" stroke="var(--ink)" stroke-width="1.75" stroke-dasharray="4 4" />`;
  }

  svg.innerHTML = pathsHtml;
  if (labelsEl) labelsEl.innerHTML = labelsHtml;
}

function renderDagMinimap() {
  const minimap = document.getElementById("dag-minimap");
  if (!minimap) return;
  const scale = 0.12;
  minimap.innerHTML = currentDag.nodes
    .map((n) => `<div class="minimap-node" style="left:${(n.x ?? 60) * scale + 12}px;top:${(n.y ?? 160) * scale + 18}px;width:${DAG_NODE_WIDTH * scale}px;height:${104 * scale}px"></div>`)
    .join("");
}

function applyDagStageTransform() {
  const stage = document.getElementById("dag-flow-stage");
  const readout = document.getElementById("dag-zoom-readout");
  if (stage) stage.style.transform = `translate(${dagPan.x}px, ${dagPan.y}px) scale(${dagZoom})`;
  if (readout) readout.textContent = `${Math.round(dagZoom * 100)}%`;
}

window.openBrendaObject = async function (kind, id) {
  if (kind === "draft") {
    document.querySelector('[data-tab="draft"]')?.click();
    if (window.finchDocs && typeof window.finchDocs.initDraft === "function") {
      await window.finchDocs.initDraft();
    }
    if (typeof window.loadDraftDocs === "function") await window.loadDraftDocs();
    if (typeof window.openDraftEditor === "function") await window.openDraftEditor(id);
    return;
  }
  if (typeof window.initSovereignData === "function") await window.initSovereignData();
  if (typeof window.loadTableList === "function") await window.loadTableList();
  if (kind === "ledger" || kind === "ledger_row" || kind === "ledger_rows") {
    document.querySelector('[data-tab="sovereign"], [data-tab="ledger"]')?.click();
    if (id && typeof window.openTableSheet === "function") {
      await window.openTableSheet(Number(id));
    }
  }
};

document.getElementById("btn-dag-ledger")?.addEventListener("click", async () => {
  if (!currentWorkflowId) {
    alert("Save this workflow first to provision its Execution Ledger.");
    return;
  }
  try {
    const res = await api(`/api/dag/agents/${encodeURIComponent(currentWorkflowId)}/ledger`);
    if (res.ledger_sheet_id) {
      await window.openBrendaObject("ledger", res.ledger_sheet_id);
    }
  } catch (e) {
    alert("Failed to open agent ledger: " + (e.message || e));
  }
});

window.openDagRunTrace = async function (runId) {
  if (!runId) return;
  document.querySelector('[data-tab="dag"]')?.click();
  try {
    const { checkpoint } = await api(`/api/dag/checkpoints/${encodeURIComponent(runId)}`);
    if (!checkpoint) return;
    if (checkpoint.workflow_id) {
      const wf = cachedWorkflows.find((w) => w.id === checkpoint.workflow_id);
      if (wf) openDagInEditor(wf.name, wf.graph, wf.id);
    }
    lastDagRunId = runId;
    renderDagTrace(checkpoint.state || { run_id: runId, status: checkpoint.status, trace: [] });
  } catch (e) {
    console.warn("Failed to open DAG run trace:", e);
  }
};

window.openBrendaUri = async function (uri) {
  if (!uri || !String(uri).startsWith("brenda://")) return;
  try {
    const res = await api(`/api/dag/resolve-link?uri=${encodeURIComponent(uri)}`);
    if (res.kind === "artifact" && res.artifact) {
      if (res.artifact.is_deleted) {
        alert("This draft was deleted. The ledger row is preserved for auditability.");
        return;
      }
      if (res.artifact.artifact_type === "draft") {
        await window.openBrendaObject("draft", res.artifact.uri_or_path);
      } else {
        await window.openDagRunTrace(res.run_id);
      }
    } else if (res.kind === "run") {
      await window.openDagRunTrace(res.run_id);
    } else if (res.kind === "ledger" && res.ledger_sheet_id) {
      await window.openBrendaObject("ledger", res.ledger_sheet_id);
    }
  } catch (e) {
    console.warn("Failed to resolve brenda:// URI:", e);
  }
};

function updateDagInspector(node) {
  selectedDagNodeId = node.id;
  window.currentDag = currentDag;
  window.currentWorkflowId = currentWorkflowId;
  window.syncDagJson = syncDagJson;
  document.getElementById("dag-inspector-empty").classList.add("hidden");
  document.getElementById("dag-inspector-form").classList.remove("hidden");
  document.getElementById("insp-node-title").textContent = `#${node.id} · ${node.type}`;
  document.getElementById("insp-node-params").value = JSON.stringify(node.params || {}, null, 2);
  if (typeof window.renderDagVisualInspector === "function") window.renderDagVisualInspector(node);
}

function selectDagNode(node) {
  updateDagInspector(node);
  renderDagCanvas();
}

function renderDagCanvas() {
  syncDagJson();
  applyDagStageTransform();
  const cntEl = document.getElementById("dag-node-count");
  if (cntEl) cntEl.textContent = `${currentDag.nodes.length} nodes`;
  const layer = document.getElementById("dag-nodes-layer");
  layer.innerHTML = "";
  currentDag.nodes.forEach((n, idx) => {
    if (n.x == null) n.x = 60 + (idx % 3) * 310;
    if (n.y == null) n.y = 120 + Math.floor(idx / 3) * 140;

    const el = document.createElement("div");
    const st = lastNodeStatuses[n.id] || "";
    const trace = lastNodeTraces[n.id];
    const badge = dagStatusBadge(st);
    const spec = (typeof dagCatalogCache !== "undefined" ? dagCatalogCache : []).find((s) => s.type === n.type);
    const title = spec ? spec.label : n.type;
    const preview = Object.values(n.params || {})[0] || n.type;
    const timingText = trace?.duration_ms != null ? `${(trace.duration_ms / 1000).toFixed(1)}s` : (st ? st : "Not run");
    const isEntry = idx === 0 || n.type === "trigger_manual";

    el.className = `flow-node ${n.id === selectedDagNodeId ? "selected" : ""} ${st}`;
    el.dataset.nodeId = n.id;
    el.style.left = `${n.x}px`;
    el.style.top = `${n.y}px`;
    el.innerHTML = `
      <span class="node-port left"></span>
      <span class="node-port right"></span>
      <div class="node-top">
        <div class="node-icon ${isEntry ? "inverted" : ""}">${dagNodeIconSvg(n.type)}</div>
        <div style="min-width:0;flex:1">
          <div class="node-title">${title}</div>
          <div class="node-sub">${String(preview).slice(0, 40)}</div>
        </div>
      </div>
      <div class="node-bottom">
        <div class="node-timing">
          <span class="node-id-badge">#${n.id}</span>
          <span>${timingText}</span>
        </div>
        <span class="status-badge ${badge.cls}">${badge.label}</span>
      </div>
    `;

    const rightPort = el.querySelector(".node-port.right");
    rightPort?.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const stage = document.getElementById("dag-flow-stage");
      const x1 = (n.x ?? 60) + DAG_NODE_WIDTH;
      const y1 = (n.y ?? 160) + DAG_NODE_PORT_Y;
      const onMove = (m) => {
        const rect = stage.getBoundingClientRect();
        const x2 = (m.clientX - rect.left) / dagZoom;
        const y2 = (m.clientY - rect.top) / dagZoom;
        renderDagEdges({ x1, y1, x2, y2 });
      };
      const onUp = (m) => {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        const hit = document.elementFromPoint(m.clientX, m.clientY)?.closest(".flow-node");
        const targetId = hit?.dataset?.nodeId;
        if (targetId && targetId !== n.id) {
          addDagEdge(n.id, targetId);
          renderDagCanvas();
        } else {
          renderDagEdges();
        }
      };
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    });

    el.addEventListener("mousedown", (ev) => {
      if (dagPanMode) return;
      ev.preventDefault();
      ev.stopPropagation();
      if (connectSourceId === "__pick_source__") {
        connectSourceId = n.id;
        document.getElementById("btn-dag-connect").textContent = `Click target (#${n.id})…`;
        updateDagInspector(n);
        layer.querySelectorAll(".flow-node").forEach((nodeEl) => {
          nodeEl.classList.toggle("selected", nodeEl === el);
        });
        return;
      }
      if (connectSourceId) {
        if (connectSourceId !== n.id) {
          addDagEdge(connectSourceId, n.id);
          connectSourceId = null;
          document.getElementById("btn-dag-connect").textContent = "Connect";
          renderDagCanvas();
        }
        return;
      }
      updateDagInspector(n);
      layer.querySelectorAll(".flow-node").forEach((nodeEl) => {
        nodeEl.classList.toggle("selected", nodeEl === el);
      });
      if (dagLocked) return;
      const startX = ev.clientX;
      const startY = ev.clientY;
      const origX = n.x;
      const origY = n.y;
      const onMove = (m) => {
        n.x = Math.max(10, Math.round(origX + (m.clientX - startX) / dagZoom));
        n.y = Math.max(10, Math.round(origY + (m.clientY - startY) / dagZoom));
        el.style.left = `${n.x}px`;
        el.style.top = `${n.y}px`;
        renderDagEdges();
        renderDagMinimap();
      };
      const onUp = () => {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
        syncDagJson();
      };
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    });
    layer.appendChild(el);
  });
  renderDagEdges();
  renderDagMinimap();
}

const FALLBACK_DAG_NODES = [
  { type: "trigger_manual", label: "Manual Trigger", tab: "Logic", category: "TRIGGER", default_params: { input: "Run workflow" } },
  { type: "set_variable", label: "Set variable", tab: "Platform", category: "DATA", default_params: { key: "topic", value: "Brenda" } },
  { type: "parse_json", label: "Parse JSON", tab: "Platform", category: "DATA", default_params: { raw: "{}" } },
  { type: "format_text", label: "Format text", tab: "Platform", category: "DATA", default_params: { template: "{{ node.1.text }}" } },
  { type: "create_table", label: "Create table", tab: "Platform", category: "DATA", default_params: { name: "Tasks", columns: "Task,Status" } },
  { type: "ledger_query", label: "Ask the Ledger", tab: "Platform", category: "DATA", default_params: { sql: "SELECT * FROM v_deals LIMIT 10" } },
  { type: "ledger_add_row", label: "DB write", tab: "Platform", category: "DATA", default_params: { table_name: "Deals", values: { Account: "Acme", Stage: "Active" } } },
  { type: "ledger_aggregate", label: "Ledger Aggregate", tab: "Platform", category: "DATA", default_params: { view_name: "v_deals" } },
  { type: "rag_search", label: "Brain search", tab: "Platform", category: "BRAIN", default_params: { query: "Brenda", limit: 3 } },
  { type: "brain_ingest_url", label: "Brain Ingest URL", tab: "Connect", category: "BRAIN", default_params: { url: "https://news.ycombinator.com" } },
  { type: "web_fetch", label: "Web Fetch", tab: "Connect", category: "WEB", default_params: { url: "{{ url }}" } },
  { type: "draft_read", label: "Read Draft", tab: "Build", category: "DRAFT", default_params: { doc_ref: "Welcome to Brenda" } },
  { type: "draft_create", label: "Create Draft", tab: "Build", category: "DRAFT", default_params: { title: "DAG Output", content: "{{ node.1.text }}" } },
  { type: "llm_generate", label: "Local LLM", tab: "Platform", category: "AI", default_params: { prompt: "Summarize: {{ node.1.text }}" } },
  { type: "human_gate", label: "Human Gate", tab: "Logic", category: "CONTROL", default_params: { prompt: "Approve step?" } },
  { type: "output", label: "Final Output", tab: "Logic", category: "CONTROL", default_params: { text: "{{ node.1.text }}" } },
];

let dagCatalogCache = [...FALLBACK_DAG_NODES];
let dagActiveTab = "All";
let dagSearchText = "";

function setDagView(view) {
  document.getElementById("dag-view-list")?.classList.toggle("hidden", view !== "list");
  document.getElementById("dag-view-editor")?.classList.toggle("hidden", view !== "editor");
  if (view === "editor") renderDagCanvas();
  if (view === "list") renderDagBuilderNodeChips();
}

function updateDagIdPill() {
  const pill = document.getElementById("dag-wf-id-pill");
  if (!pill) return;
  pill.textContent = currentWorkflowId || "unsaved";
  pill.title = currentWorkflowId ? `Click to copy ${currentWorkflowId}` : "Save workflow to assign an ID";
}

function copyDagId(id, btn) {
  if (!id) return;
  navigator.clipboard?.writeText(id).catch(() => {});
  const prev = btn.textContent;
  btn.textContent = "Copied!";
  setTimeout(() => { btn.textContent = prev; }, 1200);
}

function renderDagBuilderNodeChips() {
  const box = document.getElementById("dag-builder-node-chips");
  const summary = document.getElementById("dag-nodes-summary");
  if (summary) summary.textContent = `${dagCatalogCache.length} nodes available`;
  if (!box) return;
  box.innerHTML = dagCatalogCache
    .map((s) => `<span class="dag-node-chip" title="${s.type}">${s.label}</span>`)
    .join("");
}

function openDagInEditor(name, graph, workflowId = null) {
  currentWorkflowId = workflowId;
  window.currentWorkflowId = workflowId;
  window.currentDag = currentDag;
  currentDag = graph || { nodes: [], edges: [] };
  lastNodeStatuses = {};
  lastNodeTraces = {};
  selectedDagNodeId = null;
  document.getElementById("dag-wf-name").value = name || "Untitled Workflow";
  document.getElementById("dag-inspector-form")?.classList.add("hidden");
  document.getElementById("dag-inspector-empty")?.classList.remove("hidden");
  updateDagIdPill();
  setDagView("editor");
}

function renderDagPalette() {
  const box = document.getElementById("dag-node-palette");
  box.innerHTML = "";
  const q = dagSearchText.toLowerCase();
  const filtered = dagCatalogCache.filter((s) => {
    if (dagActiveTab !== "All" && s.tab !== dagActiveTab) return false;
    if (q && !s.label.toLowerCase().includes(q) && !s.category.toLowerCase().includes(q)) return false;
    return true;
  });

  filtered.forEach((spec) => {
    const btn = document.createElement("button");
    btn.className = "palette-node-btn";
    btn.innerHTML = `<span><span class="status-dot dot-green"></span>${spec.label}</span><span class="cat-tag">${spec.category}</span>`;
    btn.onclick = () => {
      const nextId = String(currentDag.nodes.reduce((m, x) => Math.max(m, parseInt(x.id, 10) || 0), 0) + 1);
      const node = {
        id: nextId,
        type: spec.type,
        x: 60 + (currentDag.nodes.length % 3) * 310,
        y: 120 + Math.floor(currentDag.nodes.length / 3) * 140,
        params: JSON.parse(JSON.stringify(spec.default_params || {})),
      };
      currentDag.nodes.push(node);
      selectDagNode(node);
    };
    box.appendChild(btn);
  });
  renderDagBuilderNodeChips();
}

async function loadDagPalette() {
  try {
    const { nodes } = await api("/api/dag/nodes");
    if (Array.isArray(nodes) && nodes.length) dagCatalogCache = nodes;
  } catch {}
  renderDagPalette();
}

document.getElementById("dag-tool-search").addEventListener("input", (e) => {
  dagSearchText = e.target.value;
  renderDagPalette();
});
document.querySelectorAll(".dag-cat-tab").forEach((t) => {
  t.addEventListener("click", () => {
    document.querySelectorAll(".dag-cat-tab").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    dagActiveTab = t.dataset.dtab;
    renderDagPalette();
  });
});
document.getElementById("btn-dag-wf-drawer").addEventListener("click", async () => {
  await loadWorkflows();
  setDagView("list");
});
const startBlankDag = () => openDagInEditor("Untitled Workflow", {
  nodes: [{ id: "1", type: "trigger_manual", x: 60, y: 120, params: { input: "Run workflow" } }],
  edges: [],
}, null);
document.getElementById("btn-dag-new-blank")?.addEventListener("click", startBlankDag);
document.getElementById("btn-dag-empty-blank")?.addEventListener("click", startBlankDag);
document.getElementById("dag-wf-id-pill")?.addEventListener("click", (e) => copyDagId(currentWorkflowId, e.currentTarget));
document.querySelectorAll("#dag-builder-examples [data-example]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const promptEl = document.getElementById("dag-builder-prompt");
    promptEl.value = btn.dataset.example;
    promptEl.focus();
  });
});
document.getElementById("dag-builder-prompt")?.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    document.getElementById("btn-dag-generate")?.click();
  }
});
document.getElementById("dag-wf-filter")?.addEventListener("input", () => renderWorkflowsTable());
document.getElementById("btn-dag-generate")?.addEventListener("click", async () => {
  const promptEl = document.getElementById("dag-builder-prompt");
  const errEl = document.getElementById("dag-builder-error");
  const statusEl = document.getElementById("dag-builder-status");
  const genBtn = document.getElementById("btn-dag-generate");
  const prompt = (promptEl?.value || "").trim();
  errEl.classList.add("hidden");
  if (prompt.length < 3) {
    errEl.textContent = "Please describe the agent you want to build.";
    errEl.classList.remove("hidden");
    return;
  }
  genBtn.disabled = true;
  statusEl.textContent = "Generating workflow with local model…";
  try {
    const res = await api("/api/dag/generate", {
      method: "POST",
      body: JSON.stringify({ prompt }),
    });
    statusEl.textContent = "";
    openDagInEditor(res.name, res.graph, null);
  } catch (e) {
    statusEl.textContent = "";
    errEl.textContent = e.message || String(e);
    errEl.classList.remove("hidden");
  } finally {
    genBtn.disabled = false;
  }
});
document.getElementById("btn-dag-export").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify(currentDag, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${(document.getElementById("dag-wf-name").value || "workflow").replace(/\s+/g, "_")}.json`;
  a.click();
});

renderDagPalette();

function renderDagTrace(res) {
  document.getElementById("dag-status-pill").textContent = res.status;
  lastNodeStatuses = {};
  lastNodeTraces = {};
  (res.trace || []).forEach((t) => {
    lastNodeStatuses[t.node_id] = t.status;
    lastNodeTraces[t.node_id] = t;
  });
  document.getElementById("dag-node-cards").innerHTML = (res.trace || [])
    .map((n) => {
      const ms = typeof n.duration_ms === "number" ? ` · ${n.duration_ms}ms` : "";
      const err = n.error ? `<div style="color:#f87171;font-size:0.75rem;">${String(n.error).slice(0, 120)}</div>` : "";
      return `<div class="node-card ${n.status}"><strong>#${n.node_id}</strong> ${n.type}<br/><em>${n.status}${ms}</em>${err}</div>`;
    })
    .join("");
  document.getElementById("dag-output").textContent = JSON.stringify(res, null, 2);
  renderDagRunOutputsBar(res);
  const resumeBtn = document.getElementById("btn-dag-resume");
  if (resumeBtn) {
    const paused = res.status === "awaiting_approval";
    resumeBtn.textContent = paused ? "Approve & Resume" : "Resume Gate";
    resumeBtn.classList.toggle("btn-primary", paused);
    resumeBtn.style.boxShadow = paused ? "0 0 0 2px rgba(245, 158, 11, 0.55)" : "";
  }
  renderDagCanvas();
  if (res.status === "awaiting_approval") {
    const pausedTrace = (res.trace || []).find((t) => t.status === "awaiting_approval");
    showDagApprovalDialog(pausedTrace);
  }
}

function showDagApprovalDialog(pausedTrace) {
  let dlg = document.getElementById("dag-approval-dialog");
  if (dlg) dlg.remove();
  dlg = document.createElement("dialog");
  dlg.id = "dag-approval-dialog";
  dlg.style.cssText = "padding:16px;border-radius:10px;border:1px solid rgba(245,158,11,0.5);background:var(--surface,#1e1e26);color:var(--text,#f4f4f8);min-width:340px;max-width:460px;";

  const box = document.createElement("div");
  box.style.cssText = "display:flex;flex-direction:column;gap:10px;";
  const title = document.createElement("strong");
  title.textContent = `Approval Required (#${pausedTrace?.node_id || "?"})`;
  const msg = document.createElement("div");
  msg.style.cssText = "font-size:0.85rem;opacity:0.9;";
  msg.textContent = pausedTrace?.input?.prompt || pausedTrace?.output_preview || "Approve this step to continue the workflow?";

  const actions = document.createElement("div");
  actions.style.cssText = "display:flex;justify-content:flex-end;gap:8px;margin-top:4px;";
  const laterBtn = document.createElement("button");
  laterBtn.type = "button";
  laterBtn.className = "btn-outline-sm";
  laterBtn.textContent = "Later";
  laterBtn.onclick = () => dlg.close();

  const approveBtn = document.createElement("button");
  approveBtn.type = "button";
  approveBtn.className = "btn-primary";
  approveBtn.textContent = "Approve & Resume";
  approveBtn.onclick = () => {
    dlg.close();
    document.getElementById("btn-dag-resume")?.click();
  };

  actions.append(laterBtn, approveBtn);
  box.append(title, msg, actions);
  dlg.appendChild(box);
  document.body.appendChild(dlg);
  dlg.showModal();
}

function renderDagRunOutputsBar(res) {
  const cardsEl = document.getElementById("dag-node-cards");
  if (!cardsEl || !cardsEl.parentElement) return;
  let bar = document.getElementById("dag-run-outputs-bar");
  if (!bar) {
    bar = document.createElement("div");
    bar.id = "dag-run-outputs-bar";
    bar.style.cssText = "display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:8px;padding:8px 10px;border-radius:8px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);";
    cardsEl.parentElement.insertBefore(bar, cardsEl);
  }
  const links = Array.isArray(res?.links) ? res.links : [];
  if (!links.length) {
    bar.style.display = "none";
    bar.innerHTML = "";
    return;
  }
  bar.style.display = "flex";
  bar.innerHTML = `<span style="font-size:0.75rem;font-weight:600;opacity:0.75;">Outputs / Drafts:</span>`;
  links.forEach((lnk) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "btn-outline-sm";
    chip.style.cssText = "font-size:0.75rem;padding:3px 8px;display:inline-flex;align-items:center;gap:5px;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;";
    const rawLabel = String(lnk.title || lnk.id || "Draft").replace(/\s+/g, " ").trim();
    const shortLabel = rawLabel.length > 28 ? rawLabel.slice(0, 28) + "…" : rawLabel;
    chip.textContent = `${shortLabel}${lnk.tainted ? " ⚠" : ""}`;
    chip.title = rawLabel;
    chip.onclick = () => showDagArtifactDrawer(lnk);
    bar.appendChild(chip);
  });
}

async function showDagArtifactDrawer(lnk) {
  let dlg = document.getElementById("dag-artifact-drawer");
  if (dlg) dlg.remove();
  dlg = document.createElement("dialog");
  dlg.id = "dag-artifact-drawer";
  dlg.style.cssText = "padding:16px;border-radius:10px;border:1px solid rgba(255,255,255,0.15);background:var(--surface,#1e1e26);color:var(--text,#f4f4f8);min-width:380px;max-width:560px;";
  let preview = "";
  let art = null;
  if (lnk.artifact_id) {
    try {
      const data = await api(`/api/dag/artifacts/${encodeURIComponent(lnk.artifact_id)}`);
      art = data.artifact;
      preview = data.preview || "";
    } catch (_) {}
  }
  const title = art?.title || lnk.title || "Artifact";
  const status = art?.lifecycle_status || "Draft Created";
  const taint = art?.taint_level || (lnk.tainted ? "tainted" : "clean");
  dlg.innerHTML = `
    <div style="display:flex;flex-direction:column;gap:10px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>${title}</strong>
        <span style="font-size:0.75rem;opacity:0.8;">${status} · ${taint}</span>
      </div>
      <pre style="max-height:220px;overflow:auto;font-size:0.78rem;padding:8px;border-radius:6px;background:rgba(0,0,0,0.25);white-space:pre-wrap;">${(preview || "(No preview available)").replace(/</g, "&lt;")}</pre>
      <div style="display:flex;justify-content:flex-end;gap:8px;">
        <button type="button" class="btn-outline-sm" id="dag-art-close">Close</button>
        ${lnk.kind === "draft" ? '<button type="button" class="btn-primary" id="dag-art-open">Open in Draft</button>' : ""}
      </div>
    </div>
  `;
  document.body.appendChild(dlg);
  dlg.querySelector("#dag-art-close").onclick = () => dlg.close();
  const openBtn = dlg.querySelector("#dag-art-open");
  if (openBtn) {
    openBtn.onclick = async () => {
      dlg.close();
      await window.openBrendaObject("draft", art?.uri_or_path || lnk.id);
    };
  }
  dlg.showModal();
}

const dagCanvasEl = document.getElementById("dag-canvas");
const dagStageEl = document.getElementById("dag-flow-stage");
const dagNodesLayerEl = document.getElementById("dag-nodes-layer");
if (dagCanvasEl) {
  dagCanvasEl.addEventListener("mousedown", (e) => {
    if (!dagPanMode && e.target !== dagCanvasEl && e.target !== dagStageEl && e.target !== dagNodesLayerEl) return;
    e.preventDefault();
    const startX = e.clientX - dagPan.x;
    const startY = e.clientY - dagPan.y;
    const onMove = (ev) => {
      dagPan.x = ev.clientX - startX;
      dagPan.y = ev.clientY - startY;
      applyDagStageTransform();
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  });
}

document.getElementById("dag-tool-select")?.addEventListener("click", () => {
  dagPanMode = false;
  dagCanvasEl?.classList.remove("pan-mode");
  document.getElementById("dag-tool-select")?.classList.add("active");
  document.getElementById("dag-tool-pan")?.classList.remove("active");
});
document.getElementById("dag-tool-pan")?.addEventListener("click", () => {
  dagPanMode = true;
  dagCanvasEl?.classList.add("pan-mode");
  document.getElementById("dag-tool-pan")?.classList.add("active");
  document.getElementById("dag-tool-select")?.classList.remove("active");
});
document.getElementById("dag-zoom-in")?.addEventListener("click", () => {
  dagZoom = Math.min(1.6, +(dagZoom + 0.1).toFixed(2));
  applyDagStageTransform();
});
document.getElementById("dag-zoom-out")?.addEventListener("click", () => {
  dagZoom = Math.max(0.5, +(dagZoom - 0.1).toFixed(2));
  applyDagStageTransform();
});
document.getElementById("dag-reset-view")?.addEventListener("click", () => {
  dagZoom = 1;
  dagPan = { x: 0, y: 0 };
  applyDagStageTransform();
});
document.getElementById("dag-lock-btn")?.addEventListener("click", (e) => {
  dagLocked = !dagLocked;
  e.currentTarget.classList.toggle("active", dagLocked);
});

let cachedWorkflows = [];

function formatRelativeTime(epochSec) {
  if (!epochSec) return "—";
  const diff = Math.max(0, Math.floor(Date.now() / 1000 - epochSec));
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`;
  return new Date(epochSec * 1000).toLocaleDateString();
}

function renderWorkflowsTable() {
  const list = document.getElementById("dag-workflows-list");
  const table = document.getElementById("dag-wf-table");
  const empty = document.getElementById("dag-wf-empty");
  const noMatch = document.getElementById("dag-wf-no-match");
  const total = document.getElementById("dag-wf-total");
  const q = (document.getElementById("dag-wf-filter")?.value || "").trim().toLowerCase();

  if (total) total.textContent = String(cachedWorkflows.length);
  if (!list) return;
  list.innerHTML = "";

  const hasAny = cachedWorkflows.length > 0;
  const filtered = q
    ? cachedWorkflows.filter((wf) =>
        (wf.name || "").toLowerCase().includes(q) ||
        (wf.id || "").toLowerCase().includes(q) ||
        (wf.description || "").toLowerCase().includes(q)
      )
    : cachedWorkflows;

  empty?.classList.toggle("hidden", hasAny);
  noMatch?.classList.toggle("hidden", !hasAny || filtered.length > 0);
  table?.classList.toggle("hidden", filtered.length === 0);

  filtered.forEach((wf) => {
    const tr = document.createElement("tr");
    const nodeCount = wf.graph?.nodes?.length || 0;
    const edgeCount = wf.graph?.edges?.length || 0;
    const nodeLabel = `${nodeCount} ${nodeCount === 1 ? "node" : "nodes"}`;
    const edgeLabel = `${edgeCount} ${edgeCount === 1 ? "edge" : "edges"}`;
    tr.onclick = () => openDagInEditor(wf.name, wf.graph, wf.id);

    const tdName = document.createElement("td");
    const nameEl = document.createElement("div");
    nameEl.className = "dag-wf-name";
    nameEl.textContent = wf.name;
    tdName.appendChild(nameEl);
    if (wf.description) {
      const descEl = document.createElement("div");
      descEl.className = "dag-wf-desc";
      descEl.textContent = wf.description;
      tdName.appendChild(descEl);
    }

    const tdId = document.createElement("td");
    const idBtn = document.createElement("button");
    idBtn.type = "button";
    idBtn.className = "dag-id-badge";
    idBtn.textContent = wf.id;
    idBtn.title = "Click to copy ID";
    idBtn.onclick = (e) => {
      e.stopPropagation();
      copyDagId(wf.id, idBtn);
    };
    tdId.appendChild(idBtn);

    const tdCounts = document.createElement("td");
    tdCounts.className = "dag-wf-num";
    tdCounts.textContent = `${nodeLabel} · ${edgeLabel}`;

    const tdUpdated = document.createElement("td");
    tdUpdated.className = "dag-wf-num";
    tdUpdated.textContent = formatRelativeTime(wf.updated_at);
    if (wf.updated_at) tdUpdated.title = new Date(wf.updated_at * 1000).toLocaleString();

    const tdAction = document.createElement("td");
    tdAction.style.textAlign = "right";
    if (wf.ledger_sheet_id) {
      const ledgerBtn = document.createElement("button");
      ledgerBtn.type = "button";
      ledgerBtn.className = "dag-open-cue";
      ledgerBtn.style.marginRight = "6px";
      ledgerBtn.textContent = "Ledger →";
      ledgerBtn.onclick = (e) => {
        e.stopPropagation();
        window.openBrendaObject("ledger", wf.ledger_sheet_id);
      };
      tdAction.appendChild(ledgerBtn);
    }
    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "dag-open-cue";
    openBtn.textContent = "Open →";
    openBtn.onclick = (e) => {
      e.stopPropagation();
      openDagInEditor(wf.name, wf.graph, wf.id);
    };
    tdAction.appendChild(openBtn);

    tr.append(tdName, tdId, tdCounts, tdUpdated, tdAction);
    list.appendChild(tr);
  });
}

async function loadWorkflows() {
  const { workflows } = await api("/api/dag/workflows");
  cachedWorkflows = Array.isArray(workflows) ? workflows : [];
  renderWorkflowsTable();
}

document.getElementById("btn-dag-connect").addEventListener("click", (e) => {
  if (connectSourceId) {
    connectSourceId = null;
    e.currentTarget.textContent = "Connect";
    return;
  }
  if (!selectedDagNodeId) {
    connectSourceId = "__pick_source__";
    e.currentTarget.textContent = "Click source…";
    return;
  }
  connectSourceId = selectedDagNodeId;
  e.currentTarget.textContent = `Click target (#${connectSourceId})…`;
});

document.getElementById("btn-dag-json-toggle").addEventListener("click", () => {
  const canvas = document.getElementById("dag-canvas");
  const ed = document.getElementById("dag-graph-json");
  const showJson = ed.classList.contains("hidden");
  if (!showJson) {
    currentDag = JSON.parse(ed.value);
    renderDagCanvas();
  }
  ed.classList.toggle("hidden", !showJson);
  canvas.classList.toggle("hidden", showJson);
});

document.getElementById("btn-insp-apply").addEventListener("click", () => {
  const node = currentDag.nodes.find((n) => n.id === selectedDagNodeId);
  if (!node) return;
  node.params = JSON.parse(document.getElementById("insp-node-params").value || "{}");
  renderDagCanvas();
});

document.getElementById("btn-insp-delete").addEventListener("click", () => {
  if (!selectedDagNodeId) return;
  currentDag.nodes = currentDag.nodes.filter((n) => n.id !== selectedDagNodeId);
  currentDag.edges = currentDag.edges.filter((e) => e.source !== selectedDagNodeId && e.target !== selectedDagNodeId);
  selectedDagNodeId = null;
  document.getElementById("dag-inspector-form").classList.add("hidden");
  document.getElementById("dag-inspector-empty").classList.remove("hidden");
  renderDagCanvas();
});

document.getElementById("btn-dag-save").addEventListener("click", async () => {
  const name = document.getElementById("dag-wf-name").value.trim() || "Untitled DAG";
  const payload = { name, graph: currentDag };
  if (currentWorkflowId) payload.id = currentWorkflowId;
  const res = await api("/api/dag/workflows", { method: "POST", body: JSON.stringify(payload) });
  if (res.workflow?.id) {
    currentWorkflowId = res.workflow.id;
    window.currentWorkflowId = currentWorkflowId;
    updateDagIdPill();
  }
  await loadWorkflows();
});

function collectDagRunPayload(graph) {
  const trigger = (graph?.nodes || []).find((n) => ["trigger", "trigger_manual", "trigger_cron"].includes(n.type));
  let schema = Array.isArray(trigger?.params?.input_schema) ? trigger.params.input_schema.filter((f) => String(f?.name || "").trim()) : [];
  if (!schema.length) {
    const seen = new Set();
    const raw = JSON.stringify(graph || {});
    for (const m of raw.matchAll(/\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}/g)) {
      const name = m[1];
      if (name === "date" || name === "now" || seen.has(name)) continue;
      seen.add(name);
      schema.push({ name, type: name === "url" ? "url" : "text", required: true });
    }
  }
  if (!schema.length) return Promise.resolve({});

  return new Promise((resolve) => {
    let dlg = document.getElementById("dag-run-input-dialog");
    if (dlg) dlg.remove();
    dlg = document.createElement("dialog");
    dlg.id = "dag-run-input-dialog";
    dlg.style.cssText = "padding:16px;border-radius:10px;border:1px solid var(--border,rgba(128,128,128,0.35));background:var(--surface,#1e1e26);color:var(--text,#f4f4f8);min-width:340px;max-width:460px;";

    const form = document.createElement("form");
    form.style.cssText = "display:flex;flex-direction:column;gap:10px;";
    const title = document.createElement("strong");
    title.textContent = "Workflow Inputs";
    form.appendChild(title);

    const inputs = [];
    for (const f of schema) {
      const name = String(f.name).trim();
      const wrap = document.createElement("label");
      wrap.style.cssText = "display:flex;flex-direction:column;gap:4px;font-size:0.8rem;";
      wrap.textContent = f.description ? `${name} — ${f.description}` : name;
      const inp = document.createElement("input");
      inp.type = f.type === "number" ? "number" : "text";
      inp.value = f.default ?? "";
      inp.placeholder = f.type === "url" ? "https://..." : `Enter ${name}`;
      inp.required = Boolean(f.required);
      inp.style.cssText = "padding:6px 8px;border-radius:6px;border:1px solid var(--border,rgba(128,128,128,0.35));background:transparent;color:inherit;font-size:0.82rem;";
      wrap.appendChild(inp);
      form.appendChild(wrap);
      inputs.push({ name, inp });
    }

    const actions = document.createElement("div");
    actions.style.cssText = "display:flex;justify-content:flex-end;gap:8px;margin-top:4px;";
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn-outline-sm";
    cancelBtn.textContent = "Cancel";
    cancelBtn.onclick = () => { dlg.close(); resolve(null); };
    const runBtn = document.createElement("button");
    runBtn.type = "submit";
    runBtn.className = "btn-primary";
    runBtn.textContent = "Run";
    actions.append(cancelBtn, runBtn);
    form.appendChild(actions);

    form.onsubmit = (e) => {
      e.preventDefault();
      const payload = {};
      for (const { name, inp } of inputs) {
        if (inp.value !== "") payload[name] = inp.value;
      }
      dlg.close();
      resolve(payload);
    };
    dlg.oncancel = () => resolve(null);
    dlg.appendChild(form);
    document.body.appendChild(dlg);
    dlg.showModal();
    inputs[0]?.inp.focus();
  });
}

document.getElementById("btn-dag-run").addEventListener("click", async (e) => {
  const btn = e.currentTarget;
  const payload = await collectDagRunPayload(currentDag);
  if (payload === null) return;
  const origLabel = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Running…";
  document.getElementById("dag-status-pill").textContent = "running";
  document.getElementById("dag-node-cards").innerHTML = '<div class="node-card running">Running workflow…</div>';
  document.getElementById("dag-output").textContent = "Running workflow…";
  try {
    const body = { graph: currentDag, payload };
    if (currentWorkflowId) body.workflow_id = currentWorkflowId;
    const res = await api("/api/dag/execute", { method: "POST", body: JSON.stringify(body) });
    lastDagRunId = res.run_id;
    renderDagTrace(res);
  } catch (err) {
    document.getElementById("dag-status-pill").textContent = "error";
    document.getElementById("dag-node-cards").innerHTML = "";
    document.getElementById("dag-output").textContent = `Run failed: ${err?.message || err}`;
  } finally {
    btn.disabled = false;
    btn.textContent = origLabel;
  }
});

document.getElementById("btn-dag-resume").addEventListener("click", async (e) => {
  if (!lastDagRunId) return;
  const btn = e.currentTarget;
  const pausedNode = Object.keys(lastNodeStatuses).find((k) => lastNodeStatuses[k] === "awaiting_approval") || "2";
  btn.disabled = true;
  document.getElementById("dag-status-pill").textContent = "running";
  try {
    const body = { graph: currentDag, run_id: lastDagRunId, resume_from_node: pausedNode };
    if (currentWorkflowId) body.workflow_id = currentWorkflowId;
    const res = await api("/api/dag/execute", {
      method: "POST",
      body: JSON.stringify(body),
    });
    renderDagTrace(res);
  } catch (err) {
    document.getElementById("dag-status-pill").textContent = "error";
    document.getElementById("dag-output").textContent = `Resume failed: ${err?.message || err}`;
  } finally {
    btn.disabled = false;
  }
});

renderDagCanvas();

// ── Full Finch-style Action Chat View ────────────────────────────────────────
const chatView = document.getElementById("chat-view");
const chatEmpty = document.getElementById("chat-empty-state");
const chatMsgsBox = document.getElementById("chat-messages");
const threadMenu = document.getElementById("thread-menu");

let threads = JSON.parse(localStorage.getItem("brenda_chat_threads") || "[]");
let projects = JSON.parse(localStorage.getItem("brenda_chat_projects") || '[{"id":"p_default","name":"General"}]');
let activeThreadId = null;
let activeProjectFilter = null;
let showArchived = false;
let menuTargetThreadId = null;

function saveThreads() {
  localStorage.setItem("brenda_chat_threads", JSON.stringify(threads.slice(0, 50)));
}
function saveProjects() {
  localStorage.setItem("brenda_chat_projects", JSON.stringify(projects));
}

function renderProjects() {
  const list = document.getElementById("chat-projects-list");
  list.innerHTML = "";
  projects.forEach((p) => {
    const li = document.createElement("li");
    li.className = activeProjectFilter === p.id ? "active" : "";
    li.innerHTML = `<span class="proj-left"><span class="proj-dot"></span><span>${p.name}</span></span><span>›</span>`;
    li.onclick = () => {
      activeProjectFilter = activeProjectFilter === p.id ? null : p.id;
      renderProjects();
      renderThreadList(document.getElementById("chat-search").value);
    };
    list.appendChild(li);
  });
}

function buildThreadItem(t) {
  const li = document.createElement("li");
  li.className = t.id === activeThreadId ? "active" : "";
  const titleSpan = document.createElement("span");
  titleSpan.className = "thread-title";
  titleSpan.textContent = t.title;
  titleSpan.onclick = () => loadThread(t.id);

  const moreBtn = document.createElement("button");
  moreBtn.className = "thread-more";
  moreBtn.textContent = "···";
  moreBtn.onclick = (e) => {
    e.stopPropagation();
    menuTargetThreadId = t.id;
    const rect = moreBtn.getBoundingClientRect();
    threadMenu.style.left = `${Math.min(window.innerWidth - 200, rect.right + 4)}px`;
    threadMenu.style.top = `${Math.min(window.innerHeight - 230, rect.top)}px`;
    threadMenu.querySelector('[data-act="pin"]').innerHTML = t.pinned ? '<i class="ph ph-push-pin" aria-hidden="true"></i> Unpin chat' : '<i class="ph ph-push-pin" aria-hidden="true"></i> Pin chat';
    threadMenu.querySelector('[data-act="archive"]').innerHTML = t.archived ? '<i class="ph ph-archive" aria-hidden="true"></i> Unarchive' : '<i class="ph ph-archive" aria-hidden="true"></i> Archive';
    threadMenu.classList.remove("hidden");
  };

  li.append(titleSpan, moreBtn);
  return li;
}

function renderThreadList(filter = "") {
  const pinnedList = document.getElementById("chat-pinned-list");
  const pinnedLabel = document.getElementById("chat-pinned-label");
  const list = document.getElementById("chat-threads-list");
  pinnedList.innerHTML = "";
  list.innerHTML = "";

  const archivedCount = threads.filter((t) => t.archived).length;
  document.getElementById("archived-count").textContent = String(archivedCount);

  const q = filter.toLowerCase();
  const visible = threads.filter((t) => {
    if (Boolean(t.archived) !== showArchived) return false;
    if (activeProjectFilter && t.projectId !== activeProjectFilter) return false;
    if (q && !t.title.toLowerCase().includes(q)) return false;
    return true;
  });

  const pinned = visible.filter((t) => t.pinned);
  const older = visible.filter((t) => !t.pinned);

  pinnedLabel.classList.toggle("hidden", pinned.length === 0);
  pinned.forEach((t) => pinnedList.appendChild(buildThreadItem(t)));
  older.forEach((t) => list.appendChild(buildThreadItem(t)));
}

document.addEventListener("click", () => threadMenu.classList.add("hidden"));

threadMenu.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-act]");
  if (!btn || !menuTargetThreadId) return;
  const t = threads.find((x) => x.id === menuTargetThreadId);
  if (!t) return;
  const act = btn.dataset.act;

  if (act === "share") {
    const md = t.messages.map((m) => `**${m.role}:** ${m.content}`).join("\n\n");
    await navigator.clipboard?.writeText(md).catch(() => {});
  } else if (act === "rename") {
    const next = prompt("Rename chat:", t.title);
    if (next && next.trim()) t.title = next.trim();
  } else if (act === "move") {
    const names = projects.map((p, i) => `${i + 1}. ${p.name}`).join("\n");
    const choice = prompt(`Move to project (number, or 0 for none):\n${names}`, "1");
    const idx = parseInt(choice || "", 10) - 1;
    t.projectId = idx >= 0 && projects[idx] ? projects[idx].id : null;
  } else if (act === "pin") {
    t.pinned = !t.pinned;
  } else if (act === "archive") {
    t.archived = !t.archived;
  } else if (act === "delete") {
    threads = threads.filter((x) => x.id !== t.id);
    if (activeThreadId === t.id) startNewChat();
  }
  saveThreads();
  renderThreadList(document.getElementById("chat-search").value);
  threadMenu.classList.add("hidden");
});

document.getElementById("btn-new-project").addEventListener("click", () => {
  const name = prompt("New project name:");
  if (!name || !name.trim()) return;
  projects.push({ id: `p_${Date.now()}`, name: name.trim() });
  saveProjects();
  renderProjects();
});

document.getElementById("btn-toggle-archived").addEventListener("click", (e) => {
  showArchived = !showArchived;
  e.currentTarget.classList.toggle("active", showArchived);
  renderThreadList(document.getElementById("chat-search").value);
});

document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "n" && !chatView.classList.contains("hidden")) {
    e.preventDefault();
    startNewChat();
  }
});

function loadThread(id) {
  const t = threads.find((x) => x.id === id);
  if (!t) return;
  activeThreadId = id;
  chatHistory.length = 0;
  chatMsgsBox.innerHTML = "";
  if (t.messages.length) {
    chatEmpty.classList.add("hidden");
    chatMsgsBox.classList.remove("hidden");
    t.messages.forEach((m) => {
      chatHistory.push(m);
      if (m.asset_url) {
        const card = createChatImageCard(m.image_prompt || m.content || "");
        chatMsgsBox.appendChild(card.root);
        card.setImage(m.asset_url, m.image_alt || m.content, m.image_model || "SDXL-Lightning (4-step)", m.image_ratio || 1);
      } else {
        appendChatMessage(m.role, m.content, null, false, m.sources || null);
      }
    });
  } else {
    chatEmpty.classList.remove("hidden");
    chatMsgsBox.classList.add("hidden");
  }
  renderThreadList(document.getElementById("chat-search").value);
  if (chatView.classList.contains("hidden")) openChatView();
}

function startNewChat() {
  activeThreadId = null;
  chatHistory.length = 0;
  chatMsgsBox.innerHTML = "";
  chatEmpty.classList.remove("hidden");
  chatMsgsBox.classList.add("hidden");
  renderThreadList(document.getElementById("chat-search").value);
  if (chatView.classList.contains("hidden")) openChatView();
}

document.getElementById("btn-new-chat").addEventListener("click", startNewChat);
document.getElementById("chat-search").addEventListener("input", (e) => renderThreadList(e.target.value));

document.querySelectorAll(".starter-card").forEach((card) => {
  card.addEventListener("click", () => {
    document.getElementById("chat-input").value = card.dataset.prompt;
    sendChat();
  });
});

document.querySelectorAll(".agent-tile").forEach((tile) => {
  tile.addEventListener("click", () => {
    const inp = document.getElementById("chat-input");
    inp.value = tile.dataset.insert;
    inp.focus();
  });
});

// Model tier selector (#chat-mode-select) is read directly in sendChat().

function renderConfirmCard(parentEl, proposal) {
  const card = document.createElement("div");
  card.className = "chat-confirm-card";

  const titleEl = document.createElement("div");
  titleEl.style.fontSize = "0.78rem";
  const strongEl = document.createElement("strong");
  strongEl.textContent = proposal.summary || "";
  titleEl.appendChild(strongEl);

  const metaEl = document.createElement("div");
  metaEl.style.fontSize = "0.74rem";
  metaEl.style.marginTop = "4px";
  metaEl.textContent = `Tool: ${proposal.tool_name || ""} | Destination: ${proposal.destination || ""}`;

  const argsPre = document.createElement("pre");
  argsPre.className = "code-box";
  argsPre.style.minHeight = "40px";
  argsPre.style.maxHeight = "180px";
  argsPre.style.overflow = "auto";
  argsPre.style.wordBreak = "break-word";
  argsPre.style.margin = "6px 0";
  argsPre.textContent = JSON.stringify(proposal.resolved_args ?? {}, null, 2);

  const row = document.createElement("div");
  row.className = "row";
  const okBtn = document.createElement("button");
  okBtn.className = "btn-primary";
  okBtn.textContent = "Approve";
  okBtn.onclick = async () => {
    await api(`/api/security/confirm/${proposal.confirm_id}`, {
      method: "POST",
      headers: { "X-Brenda-Origin": "user_direct" },
      body: JSON.stringify({
        approved_by: "user",
        expected_tool_name: proposal.tool_name,
        expected_resolved_args: proposal.resolved_args,
        expected_destination: proposal.destination,
        expected_action_hash: proposal.action_hash,
      }),
    });
    card.textContent = "Confirmed & executed.";
    await Promise.all([loadDrafts(), loadLedgerTables()]);
  };
  const noBtn = document.createElement("button");
  noBtn.className = "btn-secondary";
  noBtn.textContent = "Cancel";
  noBtn.onclick = async () => {
    await api(`/api/security/cancel/${proposal.confirm_id}`, { method: "POST" }).catch(() => {});
    card.textContent = "Cancelled.";
  };
  row.append(okBtn, noBtn);
  card.append(titleEl, metaEl, argsPre, row);
  parentEl.appendChild(card);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderInlineMarkdown(escaped) {
  const codeSpans = [];
  let out = escaped.replace(/`([^`\n]+)`/g, (_, code) => {
    const idx = codeSpans.length;
    codeSpans.push(`<code>${code}</code>`);
    return `\u0000CODE${idx}\u0000`;
  });
  out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, url) => (
    `<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`
  ));
  out = out.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
  return out.replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => codeSpans[Number(idx)] || "");
}

function renderChatMarkdown(raw) {
  const src = String(raw || "").replace(/\r\n?/g, "\n");
  const codeBlocks = [];
  const withPlaceholders = src.replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
    const idx = codeBlocks.length;
    const cls = lang ? ` class="lang-${escapeHtml(lang)}"` : "";
    codeBlocks.push(`<pre><code${cls}>${escapeHtml(code.replace(/\n$/, ""))}</code></pre>`);
    return `\n\u0000BLOCK${idx}\u0000\n`;
  });

  const lines = withPlaceholders.split("\n");
  const html = [];
  let listType = null;
  let para = [];

  const flushPara = () => {
    if (!para.length) return;
    html.push(`<p>${para.map((l) => renderInlineMarkdown(escapeHtml(l))).join("<br>")}</p>`);
    para = [];
  };
  const closeList = () => {
    if (!listType) return;
    html.push(`</${listType}>`);
    listType = null;
  };

  for (const line of lines) {
    const trimmed = line.trim();
    const blockMatch = trimmed.match(/^\u0000BLOCK(\d+)\u0000$/);
    if (blockMatch) {
      flushPara();
      closeList();
      html.push(codeBlocks[Number(blockMatch[1])] || "");
      continue;
    }
    if (!trimmed) {
      flushPara();
      closeList();
      continue;
    }
    const hMatch = line.match(/^(#{1,3})\s+(.+)$/);
    if (hMatch) {
      flushPara();
      closeList();
      const lvl = hMatch[1].length;
      html.push(`<h${lvl}>${renderInlineMarkdown(escapeHtml(hMatch[2]))}</h${lvl}>`);
      continue;
    }
    const bqMatch = line.match(/^>\s?(.*)$/);
    if (bqMatch) {
      flushPara();
      closeList();
      html.push(`<blockquote>${renderInlineMarkdown(escapeHtml(bqMatch[1]))}</blockquote>`);
      continue;
    }
    const ulMatch = line.match(/^[-*]\s+(.+)$/);
    if (ulMatch) {
      flushPara();
      if (listType !== "ul") {
        closeList();
        listType = "ul";
        html.push("<ul>");
      }
      html.push(`<li>${renderInlineMarkdown(escapeHtml(ulMatch[1]))}</li>`);
      continue;
    }
    const olMatch = line.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      flushPara();
      if (listType !== "ol") {
        closeList();
        listType = "ol";
        html.push("<ol>");
      }
      html.push(`<li>${renderInlineMarkdown(escapeHtml(olMatch[1]))}</li>`);
      continue;
    }
    closeList();
    para.push(line);
  }
  flushPara();
  closeList();
  return html.join("");
}

function renderCitationRail(containerEl, mdEl, sources) {
  if (!Array.isArray(sources) || !sources.length) return;
  const oldRail = containerEl.querySelector(".rag-footnotes");
  if (oldRail) oldRail.remove();

  // Turn inline [1], [2] markers inside mdEl into interactive superscript buttons
  if (mdEl) {
    mdEl.innerHTML = mdEl.innerHTML.replace(/\[(\d+)\]/g, (_, n) => {
      const idx = Number(n);
      if (!sources.some((s) => Number(s.idx) === idx)) return `[${n}]`;
      return `<button class="cite-ref" type="button" data-cite-idx="${idx}" aria-label="Citation ${idx}">${idx}</button>`;
    });
  }

  const rail = document.createElement("div");
  rail.className = "rag-footnotes";
  sources.forEach((s, i) => {
    const idx = Number(s.idx || i + 1);
    const title = s.title || "Document";
    const pageNum = Number(s.page_num || 1);
    const sec = s.section_header || "";
    const locParts = [];
    if (pageNum) locParts.push(`p.${pageNum}`);
    if (sec) locParts.push(sec);

    const item = document.createElement("div");
    item.className = "rag-footnote-item";
    item.dataset.footnoteIdx = String(idx);

    const row = document.createElement("button");
    row.type = "button";
    row.className = "rag-footnote-row";
    row.setAttribute("aria-expanded", "false");
    row.innerHTML = `
      <span class="rag-footnote-left">
        <span class="rag-footnote-idx">${idx}</span>
        <span class="rag-footnote-doc">${escapeHtml(title)}</span>
        <span class="rag-footnote-loc">${escapeHtml(locParts.join(" · "))}</span>
      </span>
      <span class="rag-footnote-action">Excerpt ▾</span>
    `;

    const quote = document.createElement("div");
    quote.className = "rag-footnote-quote";
    const snipDiv = document.createElement("div");
    snipDiv.textContent = s.snippet || "";
    quote.appendChild(snipDiv);

    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "rag-quote-link";
    const isPdf = /\.pdf$/i.test(title);
    openBtn.textContent = isPdf ? `Open PDF at p.${pageNum} →` : "Open document →";
    openBtn.onclick = () => openBrainDocument(s.doc_id || title, isPdf ? pageNum : null);
    quote.appendChild(openBtn);

    item.append(row, quote);
    rail.appendChild(item);
  });

  const toggleIdx = (idx) => {
    const items = rail.querySelectorAll(".rag-footnote-item");
    const target = rail.querySelector(`.rag-footnote-item[data-footnote-idx="${idx}"]`);
    if (!target) return;
    const willOpen = !target.classList.contains("is-open");
    items.forEach((it) => {
      it.classList.remove("is-open");
      const r = it.querySelector(".rag-footnote-row");
      const a = it.querySelector(".rag-footnote-action");
      if (r) r.setAttribute("aria-expanded", "false");
      if (a) a.textContent = "Excerpt ▾";
    });
    containerEl.querySelectorAll(".cite-ref").forEach((b) => b.classList.remove("is-active"));
    if (willOpen) {
      target.classList.add("is-open");
      const r = target.querySelector(".rag-footnote-row");
      const a = target.querySelector(".rag-footnote-action");
      if (r) r.setAttribute("aria-expanded", "true");
      if (a) a.textContent = "Excerpt ▴";
      containerEl.querySelectorAll(`.cite-ref[data-cite-idx="${idx}"]`).forEach((b) => b.classList.add("is-active"));
    }
  };

  rail.querySelectorAll(".rag-footnote-row").forEach((r) => {
    r.addEventListener("click", () => toggleIdx(r.parentElement.dataset.footnoteIdx));
  });
  if (mdEl) {
    mdEl.querySelectorAll(".cite-ref").forEach((b) => {
      b.addEventListener("click", () => toggleIdx(b.dataset.citeIdx));
    });
  }

  containerEl.appendChild(rail);
}

function createPixelThinkEl(label = "Thinking...") {
  const wrap = document.createElement("div");
  wrap.className = "pixel-think";
  const grid = document.createElement("span");
  grid.className = "pixel-think-grid";
  grid.setAttribute("aria-hidden", "true");
  [0, 1, 2, 1, 2, 3, 2, 3, 4].forEach((v) => {
    const cell = document.createElement("i");
    cell.style.animationDelay = `${(v * 0.12).toFixed(2)}s`;
    grid.appendChild(cell);
  });
  const text = document.createElement("span");
  text.className = "pixel-think-label";
  text.textContent = label;
  wrap.append(grid, text);
  return { wrap, setLabel: (s) => { text.textContent = s; } };
}
window.createPixelThinkEl = createPixelThinkEl;

function appendChatMessage(role, text, proposal = null, persist = true, sources = null) {
  chatEmpty.classList.add("hidden");
  chatMsgsBox.classList.remove("hidden");

  const div = document.createElement("div");
  div.className = `chat-msg ${role}`;
  if (role === "user" && (text.length > 140 || text.includes("\n"))) {
    div.classList.add("is-long");
    const p = document.createElement("p");
    p.textContent = text;
    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "prompt-toggle-btn";
    toggleBtn.textContent = "Show full prompt";
    toggleBtn.setAttribute("aria-expanded", "false");
    toggleBtn.onclick = () => {
      const open = div.classList.toggle("open");
      toggleBtn.textContent = open ? "Hide full prompt" : "Show full prompt";
      toggleBtn.setAttribute("aria-expanded", String(open));
    };
    div.append(p, toggleBtn);
  } else if (role === "assistant") {
    const md = document.createElement("div");
    md.className = "chat-md";
    md.innerHTML = renderChatMarkdown(text);
    div.appendChild(md);
    if (Array.isArray(sources) && sources.length) renderCitationRail(div, md, sources);
  } else {
    div.textContent = text;
  }

  if (proposal) renderConfirmCard(div, proposal);

  chatMsgsBox.appendChild(div);
  chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;

  if (persist) {
    if (!activeThreadId) {
      activeThreadId = `t_${Date.now()}`;
      threads.unshift({ id: activeThreadId, title: text.slice(0, 36), projectId: activeProjectFilter, pinned: false, archived: false, messages: [] });
    }
    const t = threads.find((x) => x.id === activeThreadId);
    if (t) {
      t.messages.push({ role, content: text });
      saveThreads();
      renderThreadList(document.getElementById("chat-search").value);
    }
  }
  return div;
}

function openImageLightbox(src) {
  const dlg = document.getElementById("image-lightbox-dialog");
  const big = document.getElementById("image-lightbox-img");
  const dl = document.getElementById("image-lightbox-dl");
  if (!dlg || !big || !dl || !src) return;
  big.src = src;
  dl.href = src;
  dlg.showModal();
}

(function wireImageLightbox() {
  const dlg = document.getElementById("image-lightbox-dialog");
  const closeBtn = document.getElementById("image-lightbox-close");
  if (closeBtn && dlg) closeBtn.onclick = () => dlg.close();
  if (dlg) dlg.onclick = (e) => { if (e.target === dlg) dlg.close(); };
})();

const IMAGE_GEN_STAGES = [
  { key: "queued", label: "Queued",               progress: 4,   blur: 42, opacity: 0,    scale: 1.04,  noise: 0.06  },
  { key: "step1",  label: "Step 1/4 · Noise",     progress: 26,  blur: 42, opacity: 0.55, scale: 1.035, noise: 0.085 },
  { key: "step2",  label: "Step 2/4 · Denoising", progress: 54,  blur: 22, opacity: 0.78, scale: 1.025, noise: 0.065 },
  { key: "step3",  label: "Step 3/4 · Refining",  progress: 80,  blur: 8,  opacity: 0.94, scale: 1.015, noise: 0.038 },
  { key: "step4",  label: "Step 4/4 · Decoding",  progress: 96,  blur: 2,  opacity: 1,    scale: 1.006, noise: 0.015 },
  { key: "done",   label: "4-step",               progress: 100, blur: 0,  opacity: 1,    scale: 1,     noise: 0     },
];

function renderLatentPreviewCanvas(canvas, seedText) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const w = canvas.width;
  const h = canvas.height;

  // Deterministic PRNG seeded from prompt text so each prompt has a distinct latent field
  let seed = 2166136261;
  const text = seedText || "brenda";
  for (let i = 0; i < text.length; i++) {
    seed ^= text.charCodeAt(i);
    seed = Math.imul(seed, 16777619);
  }
  const rand = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  const baseHue = Math.floor(rand() * 360);
  const accentHue = (baseHue + 35 + Math.floor(rand() * 90)) % 360;
  const bg = ctx.createRadialGradient(w * 0.5, h * 0.4, w * 0.06, w * 0.5, h * 0.5, w * 0.78);
  bg.addColorStop(0, `hsl(${baseHue}, 22%, 34%)`);
  bg.addColorStop(0.55, `hsl(${baseHue}, 18%, 20%)`);
  bg.addColorStop(1, "#12141b");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Soft latent composition masses that resolve as blur decreases
  for (let i = 0; i < 6; i++) {
    const cx = w * (0.22 + rand() * 0.56);
    const cy = h * (0.22 + rand() * 0.56);
    const r = w * (0.14 + rand() * 0.24);
    const hue = i % 2 === 0 ? baseHue : accentHue;
    const sat = 24 + Math.floor(rand() * 28);
    const lit = 36 + Math.floor(rand() * 28);
    const g = ctx.createRadialGradient(cx - r * 0.2, cy - r * 0.2, r * 0.08, cx, cy, r);
    g.addColorStop(0, `hsla(${hue}, ${sat}%, ${lit}%, 0.78)`);
    g.addColorStop(0.65, `hsla(${hue}, ${sat}%, ${Math.max(14, lit - 18)}%, 0.35)`);
    g.addColorStop(1, "rgba(18, 20, 27, 0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
  }
}

function createChatImageCard(promptText) {
  const root = document.createElement("div");
  root.className = "chat-image-result";
  const stage = document.createElement("div");
  stage.className = "chat-image-stage";
  const frame = document.createElement("div");
  frame.className = "chat-image-frame";
  frame.setAttribute("data-state", "queued");

  // Layer 1: Drifting mesh glow
  const mesh = document.createElement("div");
  mesh.className = "chat-image-mesh";
  mesh.setAttribute("aria-hidden", "true");
  for (const tone of ["indigo", "slate", "warm"]) {
    const orb = document.createElement("div");
    orb.className = `chat-image-orb chat-image-orb--${tone}`;
    mesh.appendChild(orb);
  }

  // Layer 2: Progressive latent preview canvas + final image
  const latentCanvas = document.createElement("canvas");
  latentCanvas.className = "chat-image-latent";
  latentCanvas.width = 420;
  latentCanvas.height = 420;
  renderLatentPreviewCanvas(latentCanvas, promptText);

  const img = document.createElement("img");
  img.alt = promptText || "Generated image";
  img.tabIndex = 0;

  // Layer 3: Subtle monochrome latent noise grain (~10fps)
  const noiseCanvas = document.createElement("canvas");
  noiseCanvas.className = "chat-image-noise";
  noiseCanvas.width = 210;
  noiseCanvas.height = 210;
  const noiseCtx = noiseCanvas.getContext("2d");
  const noiseImgData = noiseCtx ? noiseCtx.createImageData(210, 210) : null;

  // Quiet queued state indicator
  const queuedHint = document.createElement("div");
  queuedHint.className = "chat-image-queued-hint";
  queuedHint.setAttribute("role", "status");
  const queuedSpan = document.createElement("span");
  queuedSpan.textContent = "Queued for local GPU";
  queuedHint.appendChild(queuedSpan);

  // Layer 4: 1px bottom progress hairline
  const progressTrack = document.createElement("div");
  progressTrack.className = "chat-image-progress-track";
  const progressFill = document.createElement("div");
  progressFill.className = "chat-image-progress-fill";
  progressTrack.appendChild(progressFill);

  frame.append(mesh, latentCanvas, img, noiseCanvas, queuedHint, progressTrack);
  stage.appendChild(frame);

  // Metadata bar
  const bar = document.createElement("div");
  bar.className = "chat-image-bar";
  const metaLeft = document.createElement("div");
  metaLeft.className = "chat-image-meta-left";
  const modelEl = document.createElement("span");
  modelEl.className = "chat-image-model";
  modelEl.textContent = "SDXL-Lightning";
  const sep1 = document.createElement("span");
  sep1.className = "chat-image-sep";
  sep1.textContent = "·";
  const statusEl = document.createElement("span");
  statusEl.className = "chat-image-status";
  statusEl.textContent = "Queued";
  const sep2 = document.createElement("span");
  sep2.className = "chat-image-sep";
  sep2.textContent = "·";
  sep2.style.display = "none";
  const timerEl = document.createElement("span");
  timerEl.className = "chat-image-timer";
  timerEl.textContent = "0.0s";
  timerEl.style.display = "none";
  metaLeft.append(modelEl, sep1, statusEl, sep2, timerEl);

  const actions = document.createElement("div");
  actions.className = "chat-image-actions";
  const openBtn = document.createElement("button");
  openBtn.type = "button";
  openBtn.textContent = "Open";
  const regenBtn = document.createElement("button");
  regenBtn.type = "button";
  regenBtn.textContent = "Regenerate";
  regenBtn.onclick = () => { if (promptText) sendChat(promptText); };
  actions.append(openBtn, regenBtn);

  bar.append(metaLeft, actions);
  root.append(stage, bar);

  let currentStage = 0;
  let stopped = false;
  let stepTimers = [];
  const startTime = performance.now();

  const tick = setInterval(() => {
    if (stopped) return;
    const elapsed = ((performance.now() - startTime) / 1000).toFixed(1);
    timerEl.textContent = `${elapsed}s`;
  }, 100);

  function drawNoiseFrame() {
    if (!noiseCtx || !noiseImgData) return;
    const data = noiseImgData.data;
    for (let i = 0; i < data.length; i += 4) {
      const v = (Math.random() * 255) | 0;
      data[i] = v;
      data[i + 1] = v;
      data[i + 2] = v;
      data[i + 3] = 255;
    }
    noiseCtx.putImageData(noiseImgData, 0, 0);
  }
  drawNoiseFrame();

  let lastNoiseTick = 0;
  function noiseLoop(now) {
    if (stopped || currentStage >= 5) return;
    if (now - lastNoiseTick > 105) {
      drawNoiseFrame();
      lastNoiseTick = now;
    }
    requestAnimationFrame(noiseLoop);
  }
  requestAnimationFrame(noiseLoop);

  const clearStepTimers = () => {
    stepTimers.forEach((t) => clearTimeout(t));
    stepTimers = [];
  };

  function applyStage(idx) {
    currentStage = idx;
    const cfg = IMAGE_GEN_STAGES[idx] || IMAGE_GEN_STAGES[0];
    frame.setAttribute("data-state", cfg.key);
    frame.classList.toggle("done", idx === 5);
    progressFill.style.width = `${cfg.progress}%`;
    statusEl.textContent = cfg.label;
    statusEl.classList.toggle("active", idx > 0 && idx < 5);
    actions.classList.toggle("visible", idx === 5);

    const showTimer = idx > 0;
    sep2.style.display = showTimer ? "inline" : "none";
    timerEl.style.display = showTimer ? "inline" : "none";

    latentCanvas.style.opacity = String(cfg.opacity);
    latentCanvas.style.filter = `blur(${cfg.blur}px)`;
    latentCanvas.style.transform = `scale(${cfg.scale})`;
    noiseCanvas.style.opacity = String(cfg.noise);
  }
  applyStage(0);

  const stopTimer = () => {
    stopped = true;
    clearInterval(tick);
    clearStepTimers();
  };

  const setPhase = (nextPhase) => {
    if (!nextPhase || stopped) return;
    const lower = nextPhase.toLowerCase();
    if (/queued|freeing memory|hibernating/.test(lower)) {
      queuedSpan.textContent = /freeing|hibernating/.test(lower) ? "Preparing local GPU" : "Queued for local GPU";
      applyStage(0);
      return;
    }
    const pctMatch = nextPhase.match(/(\d{1,3})\s*%/);
    if (pctMatch) {
      clearStepTimers();
      const pct = Number(pctMatch[1]);
      if (pct < 30) applyStage(1);
      else if (pct < 60) applyStage(2);
      else if (pct < 88) applyStage(3);
      else applyStage(4);
      return;
    }
    if (/synthesizing/.test(lower) && currentStage < 1) {
      applyStage(1);
      clearStepTimers();
      stepTimers.push(setTimeout(() => { if (!stopped && currentStage < 2) applyStage(2); }, 750));
      stepTimers.push(setTimeout(() => { if (!stopped && currentStage < 3) applyStage(3); }, 1550));
      stepTimers.push(setTimeout(() => { if (!stopped && currentStage < 4) applyStage(4); }, 2350));
    }
  };

  const setError = (errMsg) => {
    stopTimer();
    frame.setAttribute("data-state", "error");
    statusEl.classList.remove("active");
    statusEl.textContent = errMsg || "Image generation failed";
    noiseCanvas.style.opacity = "0";
  };

  const openFn = () => {
    if (frame.classList.contains("done") && img.src) openImageLightbox(img.src);
  };
  img.onclick = openFn;
  openBtn.onclick = openFn;
  img.onkeydown = (e) => { if (e.key === "Enter") openFn(); };

  function setImage(assetUrl, alt, model, ratio) {
    stopTimer();
    if (model) modelEl.textContent = model;
    if (alt) img.alt = alt;
    if (ratio && Number.isFinite(ratio) && ratio > 0) {
      frame.style.setProperty("--r", String(ratio));
    }
    const fullUrl = assetUrl.startsWith("/") ? `${API_BASE}${assetUrl}` : assetUrl;
    img.onload = () => {
      if (!ratio && img.naturalWidth && img.naturalHeight) {
        frame.style.setProperty("--r", String(img.naturalWidth / img.naturalHeight));
      }
      applyStage(5);
    };
    fetch(fullUrl)
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((b) => { img.src = URL.createObjectURL(b); })
      .catch(() => { img.src = fullUrl; });
  }

  return { root, frame, img, statusEl, stopTimer, setPhase, setError, setImage };
}

const pendingChatQueue = [];

async function sendChat(overrideMsg = null) {
  const inp = document.getElementById("chat-input");
  const isOverride = typeof overrideMsg === "string";
  const msg = (isOverride ? overrideMsg : inp.value).trim();
  if (!msg) return;
  const t1Status = currentOnboardingPlan?.tiers?.tier_1?.status;
  if (!msg.startsWith("@") && ["queued", "downloading", "verifying", "starting"].includes(t1Status)) {
    if (!isOverride) inp.value = "";
    pendingChatQueue.push(msg);
    appendChatMessage("assistant", "Tier 1 local router is still starting — your message is queued and will send automatically once ready.", null, false);
    return;
  }
  if (!isOverride) inp.value = "";
  appendChatMessage("user", msg);
  chatHistory.push({ role: "user", content: msg });

  const assistantDiv = appendChatMessage("assistant", "", null, false);
  const textEl = document.createElement("div");
  textEl.className = "chat-md";
  const thinking = createPixelThinkEl("Thinking...");
  assistantDiv.textContent = "";
  assistantDiv.appendChild(textEl);
  textEl.appendChild(thinking.wrap);
  let fullReply = "";
  let toolSources = null;
  let imageAssetUrl = null;
  let imageAlt = "";
  let imageModel = "";
  let imageRatio = 1;
  let imageCard = null;
  const ensureImageCard = () => {
    if (imageCard) return imageCard;
    imageCard = createChatImageCard(msg);
    if (assistantDiv.parentNode === chatMsgsBox) {
      chatMsgsBox.replaceChild(imageCard.root, assistantDiv);
      chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;
    }
    return imageCard;
  };

  try {
    const wasPasted = Boolean(window._chatInputPasted);
    window._chatInputPasted = false;
    const resp = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Brenda-Origin": "user_direct",
      },
      body: JSON.stringify({
        message: msg,
        session_id: activeThreadId || "default",
        history: chatHistory.slice(-8),
        model_tier: document.getElementById("chat-mode-select")?.value || "auto",
        pasted: wasPasted,
      }),
    });
    if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`);

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop();

      for (const part of parts) {
        for (const line of part.split("\n")) {
          if (!line.trim().startsWith("data:")) continue;
          const raw = line.replace(/^data:\s?/, "").trim();
          if (!raw || raw === "[DONE]") continue;
          if (raw.startsWith("<!-- telemetry:")) {
            const m = raw.match(/<!-- telemetry:(.*)-->/);
            if (m && !fullReply) {
              try {
                const t = JSON.parse(m[1]);
                if (t.status && /queued|freeing memory|hibernating|synthesizing/i.test(t.status)) {
                  ensureImageCard().setPhase(t.status);
                } else if (t.status) {
                  thinking.setLabel(t.status);
                }
              } catch {}
            }
            continue;
          }
          try {
            const data = JSON.parse(raw);
            if (data.type === "image_result" && data.asset_url) {
              imageAssetUrl = data.asset_url;
              imageAlt = data.enhanced_prompt || msg;
              imageModel = data.model || "SDXL-Lightning (4-step)";
              imageRatio = (data.width && data.height) ? data.width / data.height : 1;
              ensureImageCard().setImage(imageAssetUrl, imageAlt, imageModel, imageRatio);
            } else if (data.type === "tool_sources" && Array.isArray(data.sources)) {
              toolSources = data.sources;
            } else if (data.type === "tool_confirm" && data.proposal) {
              renderConfirmCard(assistantDiv, data.proposal);
            } else if (data.type === "dag_event") {
              if (!assistantDiv._dagSteps) {
                assistantDiv._dagSteps = new Map();
                const card = document.createElement("div");
                card.className = "dag-live-card";
                card.style.cssText =
                  "margin:8px 0;padding:10px 12px;border-radius:10px;border:1px solid var(--border, rgba(128,128,128,0.28));background:var(--surface, rgba(128,128,128,0.06));color:var(--text, inherit);font-size:0.82rem;line-height:1.55;";
                assistantDiv._dagCard = card;
                assistantDiv._dagStepsBox = document.createElement("div");
                assistantDiv._dagCard.appendChild(assistantDiv._dagStepsBox);
                assistantDiv.insertBefore(card, textEl);
              }
              const nid = data.node_id || "?";
              if (data.event && nid !== "?") {
                const prev = assistantDiv._dagSteps.get(nid) || {};
                const status =
                  data.event === "node_start" ? "running" :
                  data.event === "node_complete" ? "completed" :
                  data.event === "node_paused" ? "awaiting_approval" :
                  data.event === "node_failed" ? "failed" : prev.status || data.event;
                assistantDiv._dagSteps.set(nid, {
                  node_type: data.node_type || prev.node_type || "node",
                  status,
                  duration_ms: typeof data.duration_ms === "number" ? data.duration_ms : prev.duration_ms,
                  error: data.error || prev.error || "",
                });
              }
              const rows = Array.from(assistantDiv._dagSteps.entries()).map(([id, st]) => {
                const icon =
                  st.status === "completed" ? "✓" :
                  st.status === "awaiting_approval" ? "⏸" :
                  st.status === "failed" ? "✕" :
                  st.status === "reused" ? "↺" : "⏳";
                const ms = typeof st.duration_ms === "number" ? ` <span style="opacity:0.65;">(${st.duration_ms}ms)</span>` : "";
                const err = st.error ? ` <span style="color:#ef4444;">— ${st.error}</span>` : "";
                return `<div><span>${icon}</span> <strong>#${id}</strong> ${st.node_type} <em style="opacity:0.75;">${st.status}</em>${ms}${err}</div>`;
              });
              assistantDiv._dagStepsBox.innerHTML = rows.join("");
              chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;
            } else if (data.type === "taint_block" && data.taint_block) {
              const tb = data.taint_block;
              // Flip any failed-gate step in the live card to "paused for safety" (amber, not red failed)
              if (assistantDiv._dagSteps && assistantDiv._dagStepsBox) {
                for (const [id, st] of assistantDiv._dagSteps.entries()) {
                  if (st.status === "failed") {
                    assistantDiv._dagSteps.set(id, { ...st, status: "paused for safety", error: "" });
                  }
                }
                assistantDiv._dagStepsBox.innerHTML = Array.from(assistantDiv._dagSteps.entries()).map(([id, st]) => {
                  const icon = st.status === "completed" ? "✓" : st.status === "paused for safety" ? "⏸" : "⏳";
                  const ms = typeof st.duration_ms === "number" ? ` <span style="opacity:0.65;">(${st.duration_ms}ms)</span>` : "";
                  return `<div><span>${icon}</span> <strong>#${id}</strong> ${st.node_type} <em style="opacity:0.8;">${st.status}</em>${ms}</div>`;
                }).join("");
              }
              const tCard = document.createElement("div");
              tCard.className = "taint-block-card";
              tCard.style.cssText = "margin:8px 0;padding:10px 12px;border-radius:10px;border:1px solid rgba(245,158,11,0.5);background:rgba(245,158,11,0.1);font-size:0.82rem;";
              const plainSummary = tb.summary || (
                tb.target_table
                  ? `I paused before saving because ${tb.reason === "user_pasted" ? "this text was pasted" : "this content is untrusted"}. This will add to ${tb.target_table}: ${tb.preview || "(new row)"}`
                  : `I paused before saving because ${tb.reason === "user_pasted" ? "this text was pasted" : "this content is untrusted"}.`
              );
              const msgDiv = document.createElement("div");
              msgDiv.textContent = plainSummary;
              tCard.appendChild(msgDiv);
              const details = document.createElement("details");
              details.style.cssText = "margin-top:6px;font-size:0.72rem;opacity:0.78;";
              const detSum = document.createElement("summary");
              detSum.textContent = "Technical details";
              detSum.style.cursor = "pointer";
              const detBody = document.createElement("div");
              detBody.style.marginTop = "3px";
              detBody.textContent = `reason=${tb.reason || "untrusted"} · run=${tb.run_id || "-"} · node=${tb.node_type || "-"}`;
              details.append(detSum, detBody);
              tCard.appendChild(details);
              if (tb.run_id) {
                const btnRow = document.createElement("div");
                btnRow.style.cssText = "display:flex;gap:8px;margin-top:8px;";
                const approveBtn = document.createElement("button");
                approveBtn.type = "button";
                approveBtn.textContent = "Approve";
                approveBtn.style.cssText = "padding:5px 12px;border-radius:6px;border:none;background:#d97706;color:#fff;font-weight:600;cursor:pointer;";
                const rejectBtn = document.createElement("button");
                rejectBtn.type = "button";
                rejectBtn.textContent = "Reject";
                rejectBtn.style.cssText = "padding:5px 12px;border-radius:6px;border:1px solid rgba(128,128,128,0.45);background:transparent;color:inherit;font-weight:600;cursor:pointer;";
                rejectBtn.onclick = () => {
                  approveBtn.disabled = true;
                  rejectBtn.disabled = true;
                  tCard.style.cssText = "margin:6px 0;padding:5px 9px;border-radius:6px;border:1px solid rgba(128,128,128,0.35);background:rgba(128,128,128,0.08);font-size:0.76rem;display:inline-block;";
                  tCard.textContent = "Rejected — nothing was saved.";
                };
                approveBtn.onclick = async () => {
                  approveBtn.disabled = true;
                  rejectBtn.disabled = true;
                  approveBtn.textContent = "Approving…";
                  try {
                    const r = await api("/api/chat", {
                      method: "POST",
                      headers: { "X-Brenda-Origin": "user_direct" },
                      body: JSON.stringify({ message: `${tb.handle} approve-tainted ${tb.run_id}`, session_id: activeThreadId || "default" }),
                    });
                    // Flip all completed steps cleanly (remove paused/failed styling)
                    const doneTrace = (r.dag_result && r.dag_result.trace) || [];
                    if (assistantDiv._dagSteps && assistantDiv._dagStepsBox && doneTrace.length) {
                      doneTrace.forEach((t) => {
                        assistantDiv._dagSteps.set(t.node_id, {
                          node_type: t.type,
                          status: t.status,
                          duration_ms: t.duration_ms,
                          error: t.status === "failed" ? (t.error || "") : "",
                        });
                      });
                      assistantDiv._dagStepsBox.innerHTML = Array.from(assistantDiv._dagSteps.entries()).map(([id, st]) => {
                        const icon = st.status === "completed" ? "✓" : st.status === "failed" ? "✕" : "⏸";
                        const ms = typeof st.duration_ms === "number" ? ` <span style="opacity:0.65;">(${st.duration_ms}ms)</span>` : "";
                        return `<div><span>${icon}</span> <strong>#${id}</strong> ${st.node_type} <em style="opacity:0.75;">${st.status}</em>${ms}</div>`;
                      }).join("");
                    }
                    tCard.style.cssText = "margin:6px 0;padding:5px 9px;border-radius:6px;border:1px solid rgba(16,185,129,0.4);background:rgba(16,185,129,0.08);font-size:0.76rem;display:inline-flex;gap:8px;align-items:center;";
                    tCard.textContent = "Approved";
                    if (tb.target_table) {
                      const tblLink = document.createElement("a");
                      tblLink.href = "#";
                      tblLink.textContent = `Open ${tb.target_table}`;
                      tblLink.style.cssText = "color:#059669;text-decoration:underline;font-weight:600;";
                      tblLink.onclick = (ev) => {
                        ev.preventDefault();
                        const tabBtn = document.querySelector('[data-tab="ledger"]');
                        if (tabBtn) tabBtn.click();
                      };
                      tCard.appendChild(tblLink);
                    }
                    approveBtn.disabled = true;
                    textEl.innerHTML = renderChatMarkdown(r.reply || "Completed.");
                    chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;
                  } catch (e) {
                    approveBtn.disabled = false;
                    rejectBtn.disabled = false;
                    approveBtn.textContent = "Retry Approve";
                  }
                };
                btnRow.append(approveBtn, rejectBtn);
                tCard.appendChild(btnRow);
              }
              assistantDiv.appendChild(tCard);
              chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;
            } else if (data.type === "dag_draft" && data.draft_agent) {
              const da = data.draft_agent;
              const openBtn = document.createElement("button");
              openBtn.type = "button";
              openBtn.textContent = "Open in Agent Maker";
              openBtn.style.cssText = "margin-top:8px;padding:6px 12px;border-radius:7px;border:none;background:#2563eb;color:#fff;font-size:0.8rem;font-weight:600;cursor:pointer;";
              openBtn.onclick = () => {
                document.querySelector('[data-tab="dag"]')?.click();
                setTimeout(() => {
                  if (typeof openDagInEditor === "function") openDagInEditor(da.name, da.graph, null);
                }, 150);
              };
              assistantDiv.appendChild(openBtn);
            } else if (data.type === "dag_result" && data.dag_result) {
              const dr = data.dag_result;
              const _renderLinks = (parentEl, links) => {
                (links || []).forEach((lk) => {
                  const a = document.createElement("a");
                  a.href = "#";
                  a.style.cssText = "display:inline-block;margin:6px 8px 0 0;padding:4px 9px;border-radius:6px;border:1px solid rgba(124,58,237,0.45);color:#7c3aed;font-size:0.78rem;text-decoration:none;font-weight:600;";
                  if (lk.kind === "draft") {
                    a.textContent = `Open Draft: ${lk.title} (${lk.id})`;
                    a.onclick = async (ev) => {
                      ev.preventDefault();
                      await window.openBrendaObject("draft", lk.id);
                    };
                  } else {
                    a.textContent = `Open Ledger: ${lk.title}`;
                    a.onclick = async (ev) => {
                      ev.preventDefault();
                      await window.openBrendaObject("ledger", lk.id);
                    };
                  }
                  parentEl.appendChild(a);
                });
              };
              if (assistantDiv._dagCard && Array.isArray(dr.links) && dr.links.length) {
                _renderLinks(assistantDiv._dagCard, dr.links);
              }
              if (dr.status === "awaiting_approval" && dr.run_id && dr.paused_at_node && assistantDiv._dagCard) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.textContent = "Approve & Save Draft";
                btn.style.cssText =
                  "margin-top:8px;padding:6px 12px;border-radius:7px;border:none;background:#7c3aed;color:#fff;font-size:0.8rem;font-weight:600;cursor:pointer;";
                btn.onclick = async () => {
                  btn.disabled = true;
                  btn.textContent = "Approving…";
                  try {
                    const targetHandle = dr.handle || ((msg.match(/^@dag-([a-z0-9_-]+)/i) || [])[0] || "");
                    const res = await api("/api/chat", {
                      method: "POST",
                      headers: { "X-Brenda-Origin": "user_direct" },
                      body: JSON.stringify({
                        message: `${targetHandle} confirm ${dr.run_id}`,
                        session_id: activeThreadId || "default",
                      }),
                    });
                    // Update step states in place so paused gate becomes completed and stale text clears!
                    const doneTrace = (res.dag_result && res.dag_result.trace) || [];
                    doneTrace.forEach((t) => {
                      assistantDiv._dagSteps.set(t.node_id, {
                        node_type: t.type,
                        status: t.status,
                        duration_ms: t.duration_ms,
                        error: t.error || "",
                      });
                    });
                    assistantDiv._dagStepsBox.innerHTML = Array.from(assistantDiv._dagSteps.entries()).map(([id, st]) => {
                      const icon = st.status === "completed" ? "✓" : st.status === "failed" ? "✕" : "⏸";
                      const ms = typeof st.duration_ms === "number" ? ` <span style="opacity:0.65;">(${st.duration_ms}ms)</span>` : "";
                      return `<div><span>${icon}</span> <strong>#${id}</strong> ${st.node_type} <em style="opacity:0.75;">${st.status}</em>${ms}</div>`;
                    }).join("");
                    btn.remove();
                    if (res.dag_result && Array.isArray(res.dag_result.links)) {
                      _renderLinks(assistantDiv._dagCard, res.dag_result.links);
                    }
                    textEl.innerHTML = renderChatMarkdown(res.reply || "Completed.");
                  } catch (e) {
                    btn.disabled = false;
                    btn.textContent = "Retry Approve";
                    const errEl = document.createElement("div");
                    errEl.style.cssText = "margin-top:4px;color:#ef4444;";
                    errEl.textContent = `Approval failed: ${e.message}`;
                    assistantDiv._dagCard.appendChild(errEl);
                  }
                };
                assistantDiv._dagCard.appendChild(btn);
              }
            } else if (data.type === "token_usage") {
              updateTokenMeter(data.used_tokens, data.max_chat_tokens, data.compacted);
            } else if (data.token !== undefined) {
              fullReply += data.token;
              if (!imageCard) {
                textEl.innerHTML = renderChatMarkdown(fullReply);
                chatMsgsBox.scrollTop = chatMsgsBox.scrollHeight;
              } else if (!imageAssetUrl && /^Image generation failed:/i.test(fullReply)) {
                imageCard.setError(fullReply);
              }
            }
          } catch {}
        }
      }
    }

    if (imageCard) imageCard.stopTimer();
    if (!fullReply && !imageCard) textEl.textContent = "(done)";
    if (toolSources && toolSources.length && !imageCard) {
      renderCitationRail(assistantDiv, textEl, toolSources);
    }
    chatHistory.push({ role: "assistant", content: fullReply || "(done)" });
    const t = threads.find((x) => x.id === activeThreadId);
    if (t) {
      const msgObj = { role: "assistant", content: fullReply || "(done)" };
      if (toolSources && toolSources.length) msgObj.sources = toolSources;
      if (imageAssetUrl) {
        msgObj.asset_url = imageAssetUrl;
        msgObj.image_alt = imageAlt;
        msgObj.image_model = imageModel;
        msgObj.image_ratio = imageRatio;
        msgObj.image_prompt = msg;
      }
      t.messages.push(msgObj);
      saveThreads();
    }
  } catch (err) {
    if (imageCard) {
      imageCard.stopTimer();
      imageCard.statusEl.textContent = `Error: ${err.message}`;
    } else {
      textEl.textContent = `Error: ${err.message}`;
    }
  }
}

renderProjects();
renderThreadList();

// ── @rephrase Autocomplete Popup ─────────────────────────────────────────────
const _REPHRASE_MODES = ["formal", "simple", "fluent", "shorten", "expand", "copywriter"];
let _rephraseAuraCache = { ts: 0, items: [] };
let _rephraseMenuEl = null;
let _rephraseMenuItems = [];
let _rephraseActiveIdx = 0;

function _slugAura(name) {
  return String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

async function _getRephraseSuggestions(filter) {
  const now = Date.now();
  if (now - _rephraseAuraCache.ts > 10000) {
    try {
      const base = window.API_BASE_URL || "";
      const res = await fetch(`${base}/api/aura/list`);
      if (res.ok) {
        const data = await res.json();
        _rephraseAuraCache = { ts: now, items: data.auras || [] };
      }
    } catch (_) {}
  }
  const q = (filter || "").toLowerCase();
  const auraItems = _rephraseAuraCache.items.map((a) => ({
    slug: _slugAura(a.aura_name),
    label: `@rephrase-${_slugAura(a.aura_name)}`,
    meta: a.metadata?.is_default ? "Built-in" : "Profile",
  }));
  const modeItems = _REPHRASE_MODES.map((m) => ({
    slug: m,
    label: `@rephrase-${m}`,
    meta: "Mode",
  }));
  const all = [...auraItems, ...modeItems].filter((it) => it.slug && (!q || it.slug.includes(q)));
  const seen = new Set();
  return all.filter((it) => (seen.has(it.slug) ? false : (seen.add(it.slug), true)));
}

function _hideRephraseMenu() {
  if (_rephraseMenuEl) _rephraseMenuEl.style.display = "none";
  _rephraseMenuItems = [];
  _rephraseActiveIdx = 0;
}

function _applyRephraseSuggestion(item) {
  const inp = document.getElementById("chat-input");
  if (!inp || !item) return;
  inp.value = `${item.label} `;
  inp.focus();
  _hideRephraseMenu();
}

function _renderRephraseMenu() {
  const inp = document.getElementById("chat-input");
  const parent = inp?.closest(".composer-wrap") || inp?.parentElement;
  if (!inp || !parent) return;
  if (!_rephraseMenuEl) {
    _rephraseMenuEl = document.createElement("div");
    _rephraseMenuEl.id = "rephrase-autocomplete-menu";
    _rephraseMenuEl.style.cssText =
      "position:absolute;bottom:100%;left:0;right:0;margin-bottom:6px;background:var(--surface, #1e1e26);color:var(--text, #f4f4f8);border:1px solid var(--border, rgba(128,128,128,0.32));border-radius:10px;padding:4px;max-height:260px;overflow-y:auto;z-index:200;box-shadow:0 10px 28px rgba(0,0,0,0.3);display:none;";
    if (getComputedStyle(parent).position === "static") parent.style.position = "relative";
    parent.appendChild(_rephraseMenuEl);
  }
  if (!_rephraseMenuItems.length) {
    _hideRephraseMenu();
    return;
  }
  _rephraseMenuEl.innerHTML = _rephraseMenuItems
    .map(
      (it, idx) =>
        `<div data-idx="${idx}" style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:7px 10px;border-radius:7px;cursor:pointer;font-size:0.84rem;background:${idx === _rephraseActiveIdx ? "rgba(124,58,237,0.18)" : "transparent"};color:var(--text, inherit);">
          <div style="min-width:0;">
            <div style="font-weight:600;">${it.label}</div>
            ${it.desc ? `<div style="font-size:0.72rem;opacity:0.75;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${it.desc}</div>` : ""}
          </div>
          <span style="font-size:0.72rem;opacity:0.7;white-space:nowrap;">${it.meta}</span>
        </div>`
    )
    .join("");
  _rephraseMenuEl.querySelectorAll("[data-idx]").forEach((el) => {
    el.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      const idx = parseInt(el.getAttribute("data-idx"), 10);
      _applyRephraseSuggestion(_rephraseMenuItems[idx]);
    });
  });
  _rephraseMenuEl.style.display = "block";
}

let _dagAgentCache = { ts: 0, items: [] };

async function _getDagAgentSuggestions(filter) {
  const now = Date.now();
  if (now - _dagAgentCache.ts > 5000) {
    try {
      const base = window.API_BASE_URL || "";
      const res = await fetch(`${base}/api/dag/registry`);
      if (res.ok) {
        const data = await res.json();
        _dagAgentCache = { ts: now, items: data.agents || [] };
      }
    } catch (_) {}
  }
  const q = (filter || "").toLowerCase();
  return _dagAgentCache.items
    .filter((a) => !q || String(a.slug || "").includes(q) || String(a.name || "").toLowerCase().includes(q))
    .map((a) => {
      const reqHints = (a.input_schema || []).filter((f) => f.required).map((f) => f.name).join(", ");
      const cronTag = a.has_cron ? " · Scheduled (Run now)" : "";
      const meta = reqHints ? `in: ${reqHints}${cronTag}` : `v${a.version || 1} · ${a.node_count} nodes${cronTag}`;
      return {
        slug: a.slug,
        label: `${a.icon ? a.icon + " " : ""}${a.handle}`,
        desc: a.description || "No description yet",
        meta,
      };
    });
}

document.getElementById("chat-input").addEventListener("paste", () => {
  window._chatInputPasted = true;
});

document.getElementById("chat-input").addEventListener("input", async (e) => {
  const val = e.target.value || "";
  if (val === "@") {
    const [dags, reps] = await Promise.all([_getDagAgentSuggestions(""), _getRephraseSuggestions("")]);
    _rephraseMenuItems = [...dags, ...reps.slice(0, 6)];
    _rephraseActiveIdx = 0;
    _renderRephraseMenu();
    return;
  }
  const dm = val.match(/^@(?:d|da|dag)(?:-([a-z0-9_-]*))?$/i);
  if (dm) {
    _rephraseMenuItems = await _getDagAgentSuggestions(dm[1] || "");
    _rephraseActiveIdx = 0;
    _renderRephraseMenu();
    return;
  }
  const m = val.match(/^@(?:r|re|rep|reph|rephr|rephra|rephras|rephrase|repha|rephar|rephars|repharse)(?:-([a-z0-9-]*))?$/i);
  if (!m) {
    _hideRephraseMenu();
    return;
  }
  _rephraseMenuItems = await _getRephraseSuggestions(m[1] || "");
  _rephraseActiveIdx = 0;
  _renderRephraseMenu();
});

document.getElementById("chat-input").addEventListener("blur", () => {
  setTimeout(_hideRephraseMenu, 120);
});

document.getElementById("btn-chat-send").addEventListener("click", sendChat);
document.getElementById("chat-input").addEventListener("keydown", (e) => {
  if (_rephraseMenuEl && _rephraseMenuEl.style.display === "block" && _rephraseMenuItems.length) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      _rephraseActiveIdx = (_rephraseActiveIdx + 1) % _rephraseMenuItems.length;
      _renderRephraseMenu();
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      _rephraseActiveIdx = (_rephraseActiveIdx - 1 + _rephraseMenuItems.length) % _rephraseMenuItems.length;
      _renderRephraseMenu();
      return;
    }
    if (e.key === "Enter" || e.key === "Tab") {
      e.preventDefault();
      _applyRephraseSuggestion(_rephraseMenuItems[_rephraseActiveIdx]);
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      _hideRephraseMenu();
      return;
    }
  }
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendChat();
  }
});

// ── Settings & MCP (Full Two-Pane View) ──────────────────────────────────────
document.getElementById("btn-open-settings").addEventListener("click", async () => {
  sidebarChatBtn.classList.remove("active");
  document.querySelectorAll(".nav-btn[data-tab]").forEach((b) => b.classList.remove("active"));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
  document.getElementById("btn-open-settings").classList.add("active");
  document.querySelector(".workspace")?.classList.remove("hidden");
  document.getElementById("tab-settings")?.classList.add("active");
  document.getElementById("chat-view")?.classList.add("hidden");
  document.getElementById("chat-view")?.classList.remove("docked");
  syncLayoutPills("settings");
  const headerCrumb = document.getElementById("header-tab-name");
  if (headerCrumb) headerCrumb.textContent = "settings";
  if (window.BrendaSettings?.open) {
    await window.BrendaSettings.open();
  }
});

// ── Site Architect (Imported Studio on 5174/5173) ─────────────────────────────
let siteArchitectPort = null;

async function detectSiteArchitectPort() {
  const candidates = [5176, 5174, 5173, 5175];
  for (const port of candidates) {
    try {
      const controller = new AbortController();
      const id = setTimeout(() => controller.abort(), 450);
      await fetch(`http://localhost:${port}/`, { method: "HEAD", mode: "no-cors", signal: controller.signal });
      clearTimeout(id);
      return port;
    } catch {
      // try next port
    }
  }
  return null;
}

async function initSiteArchitect(forceReload = false) {
  const iframe = document.getElementById("site-architect-iframe");
  const offline = document.getElementById("site-architect-offline");
  const statusEl = document.getElementById("site-architect-status");
  const extLink = document.getElementById("link-site-architect-external");
  if (!iframe || !offline || !statusEl) return;

  if (siteArchitectPort && !forceReload && iframe.src) return;

  statusEl.textContent = "Site Architect: Probing localhost:5176…";
  const port = await detectSiteArchitectPort();
  if (!port) {
    siteArchitectPort = null;
    statusEl.textContent = "Site Architect: Offline";
    iframe.classList.add("hidden");
    offline.classList.remove("hidden");
    return;
  }

  siteArchitectPort = port;
  const url = `http://localhost:${port}/`;
  statusEl.textContent = `Site Architect: Connected (:${port})`;
  if (extLink) extLink.href = url;
  offline.classList.add("hidden");
  iframe.classList.remove("hidden");
  if (forceReload || iframe.src !== url) {
    iframe.src = url;
  }
}

document.getElementById("btn-site-architect-reload")?.addEventListener("click", () => initSiteArchitect(true));
document.getElementById("btn-site-architect-retry")?.addEventListener("click", () => initSiteArchitect(true));

window.addEventListener("message", (event) => {
  if (!event.data || !event.source) return;
  if (event.data.type === "REQUEST_THEME") {
    const isDark = document.documentElement.classList.contains("dark");
    event.source.postMessage({ type: "SET_THEME", theme: isDark ? "dark" : "light" }, "*");
  } else if (event.data.type === "OPEN_EXTERNAL_URL" && typeof event.data.url === "string") {
    const url = event.data.url;
    if (/^https?:\/\//i.test(url)) {
      if (window.__TAURI__?.core?.invoke) {
        window.__TAURI__.core.invoke("open_external_url", { url }).catch(() => {
          window.open(url, "_blank", "noopener,noreferrer");
        });
      } else {
        window.open(url, "_blank", "noopener,noreferrer");
      }
    }
  }
});

// ── ReUI App Shell Sidebar, Resizer & Topbar Switcher ────────────────────────
(() => {
  const sidebarEl = document.getElementById("app-sidebar");
  const collapseBtn = document.getElementById("btn-collapse-sidebar");

  collapseBtn?.addEventListener("click", () => {
    sidebarEl?.classList.toggle("collapsed");
  });

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "b") {
      e.preventDefault();
      sidebarEl?.classList.toggle("collapsed");
    }
  });

  document.querySelectorAll(".sidebar-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".sidebar-tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".sidebar-pane").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(`sidebar-pane-${tab.dataset.stab}`)?.classList.add("active");
    });
  });

  document.querySelectorAll(".layout-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      if (pill.dataset.jumpChat === "true") {
        openChatView();
      } else if (pill.dataset.jumpTab) {
        document.querySelector(`.nav-btn[data-tab="${pill.dataset.jumpTab}"]`)?.click();
      }
    });
  });
})();

// ── Brenda API Keys (brenda_*) & Tunnel & Usage Guide ───────────────────────
let brendaKeyDismissTimer = null;
let brendaTunnelUrl = null;
let brendaUsageTab = "curl";
let latestBrendaApiKey = null;

const BRENDA_USAGE_LABELS = {
  curl: "bash (cURL)",
  n8n: "HTTP / n8n Request",
  python: "Python (requests)",
  js: "JavaScript (fetch)",
};

function getBrendaUsageCode() {
  const base = (brendaTunnelUrl || API_BASE).replace(/\/$/, "");
  const endpoint = `${base}/api/keys/verify`;
  const key = latestBrendaApiKey || "brenda_your_api_key_here";
  if (brendaUsageTab === "n8n") {
    return `Endpoint:\n  POST ${endpoint}\n\nHeaders:\n  Content-Type: application/json\n  X-API-Key: ${key}`;
  }
  if (brendaUsageTab === "python") {
    return `import requests\n\nres = requests.post(\n    "${endpoint}",\n    headers={"X-API-Key": "${key}"},\n)\nprint(res.json())`;
  }
  if (brendaUsageTab === "js") {
    return `const res = await fetch("${endpoint}", {\n  method: "POST",\n  headers: { "X-API-Key": "${key}" },\n});\nconsole.log(await res.json());`;
  }
  return `curl -X POST "${endpoint}" \\\n  -H "Content-Type: application/json" \\\n  -H "X-API-Key: ${key}"`;
}

function updateBrendaUsageSnippet() {
  const snippetEl = document.getElementById("brenda-api-usage-snippet");
  const labelEl = document.getElementById("brenda-usage-lang-label");
  if (labelEl) labelEl.textContent = BRENDA_USAGE_LABELS[brendaUsageTab] || "bash (cURL)";
  if (snippetEl) snippetEl.textContent = getBrendaUsageCode();
}

function updateBrendaTunnelUI(isRunning, publicUrl = null) {
  brendaTunnelUrl = isRunning && publicUrl ? publicUrl : null;
  const ind = document.getElementById("brenda-tunnel-indicator");
  const txt = document.getElementById("brenda-tunnel-status-text");
  const wrap = document.getElementById("brenda-tunnel-url-wrap");
  const urlEl = document.getElementById("brenda-tunnel-url");
  const startBtn = document.getElementById("brenda-tunnel-start-btn");
  const stopBtn = document.getElementById("brenda-tunnel-stop-btn");
  if (brendaTunnelUrl) {
    if (ind) ind.style.background = "#22c55e";
    if (txt) txt.textContent = "Tunnel Online";
    if (urlEl) urlEl.textContent = brendaTunnelUrl;
    if (wrap) wrap.style.display = "block";
    if (startBtn) startBtn.style.display = "none";
    if (stopBtn) stopBtn.style.display = "block";
  } else {
    if (ind) ind.style.background = "#75758a";
    if (txt) txt.textContent = "Tunnel Offline";
    if (wrap) wrap.style.display = "none";
    if (startBtn) { startBtn.style.display = "block"; startBtn.disabled = true; }
    if (stopBtn) stopBtn.style.display = "none";
  }
  updateBrendaUsageSnippet();
}

async function checkBrendaTunnelStatus() {
  try {
    const data = await api("/api/tunnel/status");
    updateBrendaTunnelUI(Boolean(data.is_running && data.public_url), data.public_url);
  } catch {
    updateBrendaTunnelUI(false);
  }
}

document.querySelectorAll(".brenda-usage-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    brendaUsageTab = btn.dataset.utab || "curl";
    document.querySelectorAll(".brenda-usage-tab").forEach((b) => b.classList.toggle("active", b === btn));
    updateBrendaUsageSnippet();
  });
});

document.getElementById("brenda-usage-copy-btn")?.addEventListener("click", () => {
  const btn = document.getElementById("brenda-usage-copy-btn");
  navigator.clipboard.writeText(getBrendaUsageCode()).then(() => {
    if (btn) {
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = "Copy"; }, 1800);
    }
  });
});

document.getElementById("brenda-tunnel-copy")?.addEventListener("click", () => {
  const btn = document.getElementById("brenda-tunnel-copy");
  const url = document.getElementById("brenda-tunnel-url")?.textContent || "";
  if (!url) return;
  navigator.clipboard.writeText(url).then(() => {
    if (btn) {
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = "Copy"; }, 1800);
    }
  });
});

function showBrendaTunnelError(msg = "") {
  const el = document.getElementById("brenda-tunnel-error");
  if (!el) return;
  el.textContent = msg;
  el.style.display = msg ? "block" : "none";
}

document.getElementById("brenda-tunnel-start-btn")?.addEventListener("click", () => {
  showBrendaTunnelError("Public tunnel start is disabled.");
});

document.getElementById("brenda-tunnel-stop-btn")?.addEventListener("click", async () => {
  showBrendaTunnelError("");
  try {
    await api("/api/tunnel/stop", { method: "POST" });
    updateBrendaTunnelUI(false);
  } catch (err) {
    showBrendaTunnelError(`Failed to stop tunnel: ${err.message}`);
  }
});

function dismissBrendaNewKey() {
  latestBrendaApiKey = null;
  if (brendaKeyDismissTimer) { clearTimeout(brendaKeyDismissTimer); brendaKeyDismissTimer = null; }
  const banner = document.getElementById("brenda-new-key-banner");
  const valEl = document.getElementById("brenda-new-key-value");
  if (valEl) valEl.textContent = "";
  if (banner) banner.style.display = "none";
  updateBrendaUsageSnippet();
}

function showBrendaNewKey(rawKey) {
  latestBrendaApiKey = rawKey || null;
  const banner = document.getElementById("brenda-new-key-banner");
  const valEl = document.getElementById("brenda-new-key-value");
  if (!banner || !valEl) return;
  valEl.textContent = rawKey;
  banner.style.display = "block";
  updateBrendaUsageSnippet();
  if (brendaKeyDismissTimer) clearTimeout(brendaKeyDismissTimer);
  brendaKeyDismissTimer = setTimeout(dismissBrendaNewKey, 30000);
}

let brendaFeedbackTimer = null;
function showBrendaKeysFeedback(msg, isError = false) {
  const el = document.getElementById("brenda-keys-feedback");
  if (!el) return;
  el.textContent = msg;
  el.style.display = "block";
  el.style.borderColor = isError ? "rgba(255,119,89,0.6)" : "rgba(34,197,94,0.45)";
  el.style.color = isError ? "#ff7759" : "#4ade80";
  if (brendaFeedbackTimer) clearTimeout(brendaFeedbackTimer);
  brendaFeedbackTimer = setTimeout(() => { el.style.display = "none"; }, 5000);
}

async function loadBrendaApiKeys() {
  const listEl = document.getElementById("brenda-api-keys-list");
  updateBrendaUsageSnippet();
  if (!listEl) return;
  try {
    const res = await api("/api/keys");
    const keys = (res.keys || []).filter((k) => k.is_active);
    if (!keys.length) {
      listEl.innerHTML = `<div class="settings-row"><span class="settings-row-desc">No active Brenda API keys yet.</span></div>`;
      return;
    }
    listEl.innerHTML = "";
    const pillBase = "padding:5px 12px;font-size:12px;border-radius:999px;width:auto;height:auto;line-height:1.3;white-space:nowrap;cursor:pointer;background:transparent;";
    keys.forEach((k) => {
      const row = document.createElement("div");
      row.className = "settings-row";
      const created = k.created_at ? new Date(k.created_at * 1000).toLocaleDateString() : "";
      row.innerHTML = `
        <div class="settings-row-info">
          <span class="settings-row-label"></span>
          <span class="settings-row-desc">Created ${created} · Usage: ${k.usage_count || 0}</span>
        </div>
        <div class="settings-row-control" style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
          <button type="button" data-key-act="test" title="Check if this key is active" style="${pillBase}border:1px solid var(--border);color:inherit;">Test</button>
          <button type="button" data-key-act="rotate" title="Replace secret with a new brenda_ key (invalidates the old secret)" style="${pillBase}border:1px solid var(--border);color:inherit;">Rotate</button>
          <button type="button" data-key-act="delete" title="Permanently delete this key" style="${pillBase}border:1px solid rgba(255,119,89,0.6);color:#ff7759;">Delete</button>
        </div>`;
      row.querySelector(".settings-row-label").textContent = k.name;

      row.querySelector('[data-key-act="test"]').addEventListener("click", async () => {
        try {
          const r = await api(`/api/keys/${k.id}/test`, { method: "POST" });
          const d = r.data || {};
          showBrendaKeysFeedback(`✓ "${k.name}": ${d.detail || "Active"} (Usage: ${d.usage_count ?? 0})`, !d.valid);
        } catch (err) {
          showBrendaKeysFeedback(`Test failed: ${err.message}`, true);
        }
      });

      const rotBtn = row.querySelector('[data-key-act="rotate"]');
      rotBtn.addEventListener("click", async () => {
        if (rotBtn.dataset.confirm !== "1") {
          rotBtn.dataset.confirm = "1";
          rotBtn.textContent = "Confirm?";
          rotBtn.style.borderColor = "#4f7cff";
          rotBtn.style.color = "#4f7cff";
          setTimeout(() => {
            if (rotBtn.isConnected) {
              rotBtn.dataset.confirm = "";
              rotBtn.textContent = "Rotate";
              rotBtn.style.borderColor = "var(--border)";
              rotBtn.style.color = "inherit";
            }
          }, 3000);
          return;
        }
        try {
          const r = await api(`/api/keys/${k.id}/rotate`, { method: "POST" });
          if (r.data?.key) showBrendaNewKey(r.data.key);
          loadBrendaApiKeys();
          showBrendaKeysFeedback(`✓ "${k.name}" rotated — old secret invalidated, new key shown above.`);
        } catch (err) {
          showBrendaKeysFeedback(`Rotate failed: ${err.message}`, true);
        }
      });

      const delBtn = row.querySelector('[data-key-act="delete"]');
      delBtn.addEventListener("click", async () => {
        if (delBtn.dataset.confirm !== "1") {
          delBtn.dataset.confirm = "1";
          delBtn.textContent = "Confirm?";
          delBtn.style.background = "#ff7759";
          delBtn.style.color = "#ffffff";
          setTimeout(() => {
            if (delBtn.isConnected) {
              delBtn.dataset.confirm = "";
              delBtn.textContent = "Delete";
              delBtn.style.background = "transparent";
              delBtn.style.color = "#ff7759";
            }
          }, 3000);
          return;
        }
        try {
          await api(`/api/keys/${k.id}`, { method: "DELETE" });
          loadBrendaApiKeys();
          showBrendaKeysFeedback(`✓ "${k.name}" deleted.`);
        } catch (err) {
          showBrendaKeysFeedback(`Delete failed: ${err.message}`, true);
        }
      });
      listEl.appendChild(row);
    });
  } catch (err) {
    listEl.innerHTML = `<div class="settings-row"><span class="settings-row-desc">Backend needs restart to load /api/keys (${err.message}).</span></div>`;
  }
}

document.getElementById("brenda-key-gen-btn")?.addEventListener("click", async () => {
  const inp = document.getElementById("brenda-key-name-input");
  const name = (inp?.value || "").trim();
  if (!name) { alert("Enter a key name first"); return; }
  try {
    const res = await api("/api/keys", { method: "POST", body: JSON.stringify({ name }) });
    if (res.data?.key) showBrendaNewKey(res.data.key);
    if (inp) inp.value = "";
    loadBrendaApiKeys();
  } catch (err) {
    alert(`Failed to generate key: ${err.message}`);
  }
});
document.getElementById("brenda-new-key-copy")?.addEventListener("click", () => {
  const val = document.getElementById("brenda-new-key-value")?.textContent || "";
  if (val) navigator.clipboard.writeText(val);
});
document.getElementById("brenda-new-key-dismiss")?.addEventListener("click", dismissBrendaNewKey);

// ── Onboarding Status Pill, SSE Download Stream & Token Meter ───────────────
let currentOnboardingPlan = null;
let activeDownloadTier = null;

function updateTokenMeter(usedTokens = 0, maxTokens = 16384, compacted = false) {
  const el = document.getElementById("chat-token-meter");
  if (!el) return;
  const usedK = (Number(usedTokens) / 1000).toFixed(1);
  const maxK = Math.round(Number(maxTokens || 16384) / 1000);
  el.textContent = `${usedK}k / ${maxK}k ctx${compacted ? " · compacted" : ""}`;
}

function renderOnboardingUI(plan) {
  if (!plan) return;
  currentOnboardingPlan = plan;
  const pill = document.getElementById("health-pill");
  const hwEl = document.getElementById("onboarding-hw-summary");
  const dlEl = document.getElementById("onboarding-dl-status");
  const pauseBtn = document.getElementById("btn-onboarding-pause");
  const chatInput = document.getElementById("chat-input");

  const hw = plan.hardware || {};
  const pol = plan.policy || {};
  const tiers = plan.tiers || {};
  const t1 = tiers.tier_1 || {};
  const t2 = tiers.tier_2 || {};

  if (pol.max_chat_tokens) {
    updateTokenMeter(0, pol.max_chat_tokens, false);
  }

  if (hwEl) {
    hwEl.textContent = `${hw.total_ram_gb || "?"} GB · ${hw.backend || "CPU"} · ${hw.safe_budget_gb || "?"} GB Safe Budget`;
  }

  const t1Status = t1.status || "ready";
  const t2Status = t2.status || "ready";
  const t1Pct = Math.round((t1.progress || 0) * 100);
  const t2Pct = Math.round((t2.progress || 0) * 100);

  if (t1Status === "downloading" || t1Status === "queued" || t1Status === "verifying" || t1Status === "starting") {
    activeDownloadTier = "tier_1";
    if (pill) {
      if (t1Status === "queued") pill.textContent = "Preparing Tier 1…";
      else if (t1Status === "starting" || t1Status === "verifying") pill.textContent = "Starting Tier 1…";
      else pill.textContent = `Bootstrapping Tier 1 (${t1Pct}%)`;
    }
    if (chatInput) {
      chatInput.disabled = true;
      chatInput.placeholder = (t1Status === "starting" || t1Status === "verifying")
        ? "Starting local router…"
        : "Warming up local router (1.6 GB)...";
    }
    if (dlEl) {
      if (t1Status === "queued") dlEl.textContent = `Queued ${t1.model || "Tier 1"} download…`;
      else if (t1Status === "starting" || t1Status === "verifying") dlEl.textContent = `Starting ${t1.model || "Tier 1"} local router…`;
      else dlEl.textContent = `Downloading ${t1.model || "Tier 1"} (${t1Pct}%)`;
    }
    if (pauseBtn) {
      if (t1Status === "downloading" || t1Status === "queued") {
        pauseBtn.classList.remove("hidden");
        pauseBtn.textContent = "Pause";
      } else {
        pauseBtn.classList.add("hidden");
      }
    }
  } else if (t1Status === "paused" || t1Status === "error") {
    activeDownloadTier = "tier_1";
    if (pill) pill.textContent = t1Status === "error" ? "Tier 1 Download Error" : "Tier 1 Paused";
    if (dlEl) dlEl.textContent = t1.error || `Tier 1 paused at ${t1Pct}%.`;
    if (pauseBtn) {
      pauseBtn.classList.remove("hidden");
      pauseBtn.textContent = "Resume";
    }
  } else if (t2Status === "downloading") {
    activeDownloadTier = "tier_2";
    if (chatInput) {
      chatInput.disabled = false;
      chatInput.placeholder = "Ask anything, or use @brain / @ledger / @draft / @dag / @image / @web";
    }
    if (pill) pill.textContent = `Tier 1 Ready · Pulling Tier 2 (${t2Pct}%)`;
    const speed = t2.mb_per_sec ? ` · ${t2.mb_per_sec} MB/s` : "";
    if (dlEl) dlEl.textContent = `Pulling ${t2.model || "Tier 2"} (${t2Pct}%${speed})`;
    if (pauseBtn) {
      pauseBtn.classList.remove("hidden");
      pauseBtn.textContent = "Pause";
    }
  } else if (t2Status === "paused" || t2Status === "error") {
    activeDownloadTier = "tier_2";
    if (pill) pill.textContent = "Offline / Paused (Tier 1 Active)";
    if (dlEl) dlEl.textContent = t2.error || `Tier 2 paused at ${t2Pct}%. Tier 1 remains active.`;
    if (pauseBtn) {
      pauseBtn.classList.remove("hidden");
      pauseBtn.textContent = "Resume";
    }
  } else {
    activeDownloadTier = null;
    if (chatInput) {
      chatInput.disabled = false;
      chatInput.placeholder = "Ask anything, or use @brain / @ledger / @draft / @dag / @image / @web";
    }
    const llmHealthy = t1.healthy !== false;
    if (pill) {
      if (!llmHealthy) pill.textContent = "Local LLM Offline";
      else if (t2Status === "ready") pill.textContent = "Tier 2 Connected";
      else pill.textContent = "Tier 1 Connected";
    }
    if (dlEl) {
      dlEl.textContent = llmHealthy
        ? `${t1.model || "Tier 1"} & ${t2.model || "Tier 2"} ready.`
        : "Local LLM endpoint is unreachable on :8180.";
    }
    if (pauseBtn) pauseBtn.classList.add("hidden");
    if (llmHealthy) {
      while (pendingChatQueue.length > 0) {
        const queued = pendingChatQueue.shift();
        if (queued) sendChat(queued);
      }
    }
  }
}

function initOnboardingPopover() {
  const pill = document.getElementById("health-pill");
  const pop = document.getElementById("onboarding-popover");
  const customBtn = document.getElementById("btn-customize-tiers");
  const pauseBtn = document.getElementById("btn-onboarding-pause");

  pill?.addEventListener("click", (e) => {
    e.stopPropagation();
    pop?.classList.toggle("hidden");
  });
  document.addEventListener("click", (e) => {
    if (pop && !pop.contains(e.target) && e.target !== pill) {
      pop.classList.add("hidden");
    }
  });
  customBtn?.addEventListener("click", () => {
    pop?.classList.add("hidden");
    document.getElementById("btn-open-settings")?.click();
    window.BrendaSettings?.switchSection?.("neural");
  });
  pauseBtn?.addEventListener("click", async () => {
    if (!activeDownloadTier) return;
    const action = pauseBtn.textContent === "Resume" ? "resume" : "pause";
    try {
      await api("/api/system/download-control", {
        method: "POST",
        body: JSON.stringify({ tier: activeDownloadTier, action }),
      });
    } catch { /* ignore */ }
  });
}

function connectDownloadStream() {
  try {
    const es = new EventSource(`${API_BASE}/api/system/download-stream`);
    es.onmessage = (evt) => {
      try {
        const ev = JSON.parse(evt.data);
        if (!currentOnboardingPlan || !ev.tier) return;
        const target = currentOnboardingPlan.tiers?.[ev.tier];
        if (target) {
          target.status = ev.status;
          if (ev.tier === "tier_1" && ev.status === "ready") target.healthy = true;
          if (ev.tier === "tier_1" && ev.status === "error") target.healthy = false;
          if (typeof ev.progress === "number") target.progress = ev.progress;
          if (typeof ev.mb_per_sec === "number") target.mb_per_sec = ev.mb_per_sec;
          if (ev.error) target.error = ev.error;
          renderOnboardingUI(currentOnboardingPlan);
        }
      } catch { /* ignore */ }
    };
  } catch { /* ignore */ }
}

initOnboardingPopover();

// ── Backend Crash / Restart Listeners ────────────────────────────────────────
function showBackendFatalError(msg) {
  const pill = document.getElementById("health-pill");
  if (pill) pill.textContent = "Backend Error";
  let banner = document.getElementById("backend-fatal-banner");
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "backend-fatal-banner";
    banner.setAttribute("role", "alert");
    banner.style.cssText =
      "position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:9999;max-width:640px;" +
      "background:#7f1d1d;color:#fef2f2;border:1px solid #ef4444;border-radius:8px;" +
      "padding:12px 16px;font-size:13px;line-height:1.4;box-shadow:0 8px 24px rgba(0,0,0,0.35);";
    document.body.appendChild(banner);
  }
  banner.textContent = msg;
}

if (window.__TAURI__?.event?.listen) {
  window.__TAURI__.event.listen("backend-restarting", (ev) => {
    const pill = document.getElementById("health-pill");
    if (pill) pill.textContent = "Restarting Backend…";
    if (ev?.payload) console.warn(ev.payload);
  });
  window.__TAURI__.event.listen("backend-crashed", (ev) => {
    showBackendFatalError(
      ev?.payload || "Brenda backend stopped unexpectedly and failed to restart after 3 attempts."
    );
  });
}

// ── Bootstrap with Sidecar Retry ─────────────────────────────────────────────
async function bootstrap(retries = 15) {
  for (let i = 0; i < retries; i++) {
    if (window.__TAURI__?.core?.invoke) {
      const fatal = await window.__TAURI__.core.invoke("backend_error").catch(() => null);
      if (fatal) {
        showBackendFatalError(fatal);
        return;
      }
    }
    try {
      await api("/health");
      const plan = await api("/api/system/onboarding-plan").catch(() => null);
      if (plan) {
        renderOnboardingUI(plan);
        connectDownloadStream();
        for (const tierKey of ["tier_1", "tier_4"]) {
          if (plan.tiers?.[tierKey]?.status === "queued") {
            api("/api/system/download-control", {
              method: "POST",
              body: JSON.stringify({ tier: tierKey, action: "start" }),
            }).catch(() => null);
          }
        }
      } else {
        document.getElementById("health-pill").textContent = "Tier 2 Connected";
      }
      await Promise.all([loadBrainDocs(), loadDrafts(), loadLedgerTables(), loadDagPalette(), loadWorkflows()]);
      return;
    } catch {
      document.getElementById("health-pill").textContent = "Starting Backend…";
      await new Promise((r) => setTimeout(r, 800));
    }
  }
  document.getElementById("health-pill").textContent = "Backend Offline";
}
bootstrap();

/**
 * Shared Ledger Spreadsheet Import Client & Modal
 * Used by both Ledger ("Import Sheet") and Brain (upload bridge).
 */
(() => {
  const getApiBase = () => window.API_BASE_URL || '';

  function isSpreadsheetFile(file) {
    if (!file || !file.name) return false;
    return /\.(xlsx|csv|xls)$/i.test(file.name);
  }

  async function apiPreview(file, sheetName = null) {
    const form = new FormData();
    form.append('file', file);
    if (sheetName) form.append('sheet_name', sheetName);
    const resp = await fetch(`${getApiBase()}/api/ledger/import/preview`, {
      method: 'POST',
      body: form,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Preview failed (${resp.status})`);
    return data;
  }

  async function apiImport(file, { sheetName = null, tableName = null, conflictMode = 'error', brainDocId = null } = {}) {
    const form = new FormData();
    form.append('file', file);
    if (sheetName) form.append('sheet_name', sheetName);
    if (tableName) form.append('table_name', tableName);
    form.append('conflict_mode', conflictMode || 'error');
    if (brainDocId) form.append('brain_doc_id', brainDocId);
    const resp = await fetch(`${getApiBase()}/api/ledger/import`, {
      method: 'POST',
      body: form,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Import failed (${resp.status})`);
    return data;
  }

  function showGlobalToast(message, actionLabel = null, onAction = null) {
    let el = document.getElementById('ledger-bridge-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'ledger-bridge-toast';
      el.className = 'ledger-bridge-toast';
      document.body.appendChild(el);
    }
    el.innerHTML = '';
    const msgSpan = document.createElement('span');
    msgSpan.textContent = message;
    el.appendChild(msgSpan);
    if (actionLabel && typeof onAction === 'function') {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ledger-bridge-toast-btn';
      btn.textContent = actionLabel;
      btn.onclick = () => {
        el.classList.remove('show');
        onAction();
      };
      el.appendChild(btn);
    }
    el.classList.add('show');
    clearTimeout(el._timer);
    el._timer = setTimeout(() => el.classList.remove('show'), 5000);
  }

  function ensureModal() {
    let overlay = document.getElementById('ledger-import-modal-overlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'ledger-import-modal-overlay';
    overlay.className = 'ledger-import-modal-overlay';
    overlay.innerHTML = `
      <div class="ledger-import-modal" role="dialog" aria-modal="true" aria-labelledby="lim-title">
        <div class="lim-header">
          <h3 id="lim-title">Import Spreadsheet</h3>
          <button type="button" class="lim-close" id="lim-close-btn" aria-label="Close">&times;</button>
        </div>
        <div class="lim-body">
          <div class="lim-meta" id="lim-file-meta"></div>

          <div class="lim-field" id="lim-sheet-wrap" style="display:none;">
            <label for="lim-sheet-select">Worksheet Tab</label>
            <select id="lim-sheet-select"></select>
          </div>

          <div class="lim-field">
            <label for="lim-table-name">Target SQLite Table Name</label>
            <input id="lim-table-name" type="text" class="lim-mono" maxlength="64" />
          </div>

          <div class="lim-conflict" id="lim-conflict-wrap" style="display:none;">
            <div class="lim-conflict-title">Table name already exists</div>
            <select id="lim-conflict-mode">
              <option value="rename">Rename (auto-suffix new table)</option>
              <option value="append">Append rows (requires matching headers)</option>
              <option value="replace">Replace existing table (destructive)</option>
            </select>
            <label class="lim-confirm-replace" id="lim-replace-confirm-wrap" style="display:none;">
              <input type="checkbox" id="lim-replace-confirm" />
              <span>I confirm replacing and overwriting the existing table data</span>
            </label>
          </div>

          <div class="lim-preview-headers" id="lim-preview-headers"></div>
          <div class="lim-error" id="lim-error" style="display:none;"></div>
        </div>
        <div class="lim-footer">
          <button type="button" class="lim-btn-secondary" id="lim-cancel-btn">Cancel</button>
          <button type="button" class="lim-btn-primary" id="lim-submit-btn">Import to Ledger</button>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    return overlay;
  }

  function openModal(file, initialPreview, { brainDocId = null, onSuccess = null } = {}) {
    const overlay = ensureModal();
    const fileMeta = overlay.querySelector('#lim-file-meta');
    const sheetWrap = overlay.querySelector('#lim-sheet-wrap');
    const sheetSelect = overlay.querySelector('#lim-sheet-select');
    const tableInput = overlay.querySelector('#lim-table-name');
    const conflictWrap = overlay.querySelector('#lim-conflict-wrap');
    const conflictSelect = overlay.querySelector('#lim-conflict-mode');
    const replaceConfirmWrap = overlay.querySelector('#lim-replace-confirm-wrap');
    const replaceConfirm = overlay.querySelector('#lim-replace-confirm');
    const headersBox = overlay.querySelector('#lim-preview-headers');
    const errBox = overlay.querySelector('#lim-error');
    const submitBtn = overlay.querySelector('#lim-submit-btn');
    const cancelBtn = overlay.querySelector('#lim-cancel-btn');
    const closeBtn = overlay.querySelector('#lim-close-btn');

    let currentPreview = initialPreview;

    function syncSubmitState() {
      const needsConfirm = conflictWrap.style.display !== 'none' && conflictSelect.value === 'replace';
      replaceConfirmWrap.style.display = needsConfirm ? 'flex' : 'none';
      submitBtn.disabled = needsConfirm && !replaceConfirm.checked;
    }

    function renderPreview(pv) {
      currentPreview = pv;
      fileMeta.textContent = `${pv.filename} · ${pv.row_count} rows · ${pv.headers.length} columns`;

      if (pv.sheets && pv.sheets.length > 1) {
        sheetWrap.style.display = 'block';
        sheetSelect.innerHTML = '';
        pv.sheets.forEach((s) => {
          const opt = document.createElement('option');
          opt.value = s;
          opt.textContent = s;
          if (s === pv.selected_sheet) opt.selected = true;
          sheetSelect.appendChild(opt);
        });
      } else {
        sheetWrap.style.display = 'none';
      }

      tableInput.value = pv.suggested_table_name || '';
      conflictWrap.style.display = pv.table_exists ? 'block' : 'none';
      conflictSelect.value = 'rename';
      replaceConfirm.checked = false;

      const shown = pv.headers.slice(0, 8);
      const extra = pv.headers.length > 8 ? ` +${pv.headers.length - 8} more` : '';
      headersBox.textContent = `Columns: ${shown.join(', ')}${extra}`;
      errBox.style.display = 'none';
      errBox.textContent = '';
      syncSubmitState();
    }

    const closeModal = () => {
      overlay.classList.remove('open');
    };

    sheetSelect.onchange = async () => {
      errBox.style.display = 'none';
      submitBtn.disabled = true;
      try {
        const pv = await apiPreview(file, sheetSelect.value);
        renderPreview(pv);
      } catch (e) {
        errBox.textContent = e.message || 'Failed to preview sheet';
        errBox.style.display = 'block';
      } finally {
        syncSubmitState();
      }
    };

    conflictSelect.onchange = syncSubmitState;
    replaceConfirm.onchange = syncSubmitState;
    cancelBtn.onclick = closeModal;
    closeBtn.onclick = closeModal;

    submitBtn.onclick = async () => {
      errBox.style.display = 'none';
      submitBtn.disabled = true;
      const origText = submitBtn.textContent;
      submitBtn.textContent = 'Importing…';
      try {
        const conflictMode = conflictWrap.style.display !== 'none' ? conflictSelect.value : 'error';
        const res = await apiImport(file, {
          sheetName: currentPreview.selected_sheet,
          tableName: tableInput.value.trim() || currentPreview.suggested_table_name,
          conflictMode,
          brainDocId,
        });
        closeModal();
        if (typeof onSuccess === 'function') await onSuccess(res);
      } catch (e) {
        errBox.textContent = e.message || 'Import failed';
        errBox.style.display = 'block';
      } finally {
        submitBtn.textContent = origText;
        syncSubmitState();
      }
    };

    renderPreview(initialPreview);
    overlay.classList.add('open');
  }

  async function openSheetImportFlow(file, { brainDocId = null, onSuccess = null, onError = null, triggerBtn = null } = {}) {
    if (!file) return null;
    if (triggerBtn) triggerBtn.disabled = true;
    try {
      const pv = await apiPreview(file);
      if (pv.sheets.length === 1 && !pv.table_exists) {
        const res = await apiImport(file, {
          sheetName: pv.selected_sheet,
          tableName: pv.suggested_table_name,
          conflictMode: 'error',
          brainDocId,
        });
        if (typeof onSuccess === 'function') await onSuccess(res);
        return res;
      }
      openModal(file, pv, { brainDocId, onSuccess });
      return null;
    } catch (e) {
      const msg = e.message || 'Spreadsheet import failed';
      if (typeof onError === 'function') onError(msg);
      else showGlobalToast(msg);
      return null;
    } finally {
      if (triggerBtn) triggerBtn.disabled = false;
    }
  }

  window.LedgerImport = {
    isSpreadsheetFile,
    preview: apiPreview,
    importSheet: apiImport,
    openSheetImportFlow,
    showGlobalToast,
  };
})();

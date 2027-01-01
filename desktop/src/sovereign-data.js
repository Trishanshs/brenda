/**
 * Sovereign Data / Ledger — Custom Spreadsheet Grid + Ask Ledger Drawer
 * Wired to /api/sovereign/*, /api/chat/stream, and /api/tools/confirm|cancel.
 */
(() => {
  const getApiBase = () => window.API_BASE_URL || '';
  const getSdApi = () => `${getApiBase()}/api/sovereign`;

  const $ = (sel, root = document) => root.querySelector(sel);

  // State
  let sdInitialized = false;
  window.sdTables = [];
  let sdTables = window.sdTables;
  let sdActiveTableId = null;
  let sdColumns = [];
  let sdRowIds = [];
  let sdRows = [];
  let sdCellStyles = {};
  let sdSel = { r: 0, c: 0 };
  let sdSelectedRowIdx = null;
  let sdEditing = null;
  let sdToastTimer = null;
  let sdNewEntryCount = 0;
  let sdConfirmCallback = null;
  let sdAskSessionId = null;

  // Sort, Find, Filter, Formatting, Zoom & Undo/Redo state
  let sdSort = { colIdx: null, dir: 'asc' };
  let sdColMenuIdx = null;
  let sdColModalMode = 'add'; // 'add' | 'rename'
  let sdColModalTargetIdx = null;
  let sdFindMatches = [];
  let sdFindCursor = -1;
  let sdAgentLedgerFilter = 'all';

  function isAgentLedgerTable() {
    const active = sdTables.find((t) => t.id === sdActiveTableId);
    return !!(active && /^agent_ledger_/i.test(active.name || ''));
  }

  function renderAgentLedgerFilterPills() {
    const sheet = $('#sd-sheet');
    const stage = sheet?.closest('.sd-stage') || sheet?.parentElement;
    if (!stage || !stage.parentElement) return;
    let bar = $('#sd-agent-ledger-filters');
    if (!isAgentLedgerTable()) {
      if (bar) bar.style.display = 'none';
      return;
    }
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'sd-agent-ledger-filters';
      bar.className = 'sd-agent-ledger-filters';
      stage.parentElement.insertBefore(bar, stage);
    }
    bar.style.display = 'flex';
    const pills = [
      { id: 'all', label: 'All' },
      { id: 'has_draft', label: 'Has Draft' },
      { id: 'needs_review', label: 'Needs Review' },
      { id: 'failed', label: 'Failed' },
    ];
    bar.replaceChildren();
    pills.forEach((p) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = p.label;
      btn.style.cssText = `padding:3px 10px;border-radius:999px;border:1px solid rgba(255,255,255,0.16);cursor:pointer;font-size:11.5px;background:${sdAgentLedgerFilter === p.id ? 'rgba(99,102,241,0.28)' : 'transparent'};color:inherit;`;
      btn.onclick = () => {
        sdAgentLedgerFilter = p.id;
        renderAgentLedgerFilterPills();
        renderGrid();
      };
      bar.append(btn);
    });
  }

  async function showMultiArtifactDrawer(runId) {
    try {
      const resp = await fetch(`${getApiBase()}/api/dag/runs/${encodeURIComponent(runId)}/artifacts`);
      const data = await resp.json();
      const arts = data.artifacts || [];
      let dlg = $('#sd-multi-art-drawer');
      if (dlg) dlg.remove();
      dlg = document.createElement('dialog');
      dlg.id = 'sd-multi-art-drawer';
      dlg.style.cssText = 'padding:16px;border-radius:10px;border:1px solid rgba(255,255,255,0.15);background:var(--surface,#1e1e26);color:var(--text,#f4f4f8);min-width:360px;max-width:520px;';
      const listHtml = arts.map((a) => {
        const uri = `brenda://agents/${a.agent_id}/runs/${a.run_id}/artifacts/${a.artifact_id}`;
        const deleted = Number(a.is_deleted) === 1;
        return `<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.08);">
          <div><strong>${a.title || a.artifact_id}</strong> <span style="opacity:0.7;font-size:11px;">(${a.lifecycle_status})</span></div>
          ${deleted ? '<span style="opacity:0.6;font-size:11px;">Draft deleted</span>' : `<button type="button" class="sd-art-jump" data-uri="${uri}" style="padding:3px 8px;border-radius:6px;cursor:pointer;">Open</button>`}
        </div>`;
      }).join('');
      dlg.innerHTML = `<div style="display:flex;flex-direction:column;gap:8px;">
        <strong>Artifacts for ${runId}</strong>
        <div>${listHtml || 'No artifacts'}</div>
        <div style="text-align:right;"><button type="button" id="sd-art-close">Close</button></div>
      </div>`;
      document.body.append(dlg);
      dlg.querySelector('#sd-art-close').onclick = () => dlg.close();
      dlg.querySelectorAll('.sd-art-jump').forEach((btn) => {
        btn.onclick = () => {
          dlg.close();
          if (typeof window.openBrendaUri === 'function') window.openBrendaUri(btn.dataset.uri);
        };
      });
      dlg.showModal();
    } catch (e) {
      toast('Failed to load run artifacts');
    }
  }
  let sdUndoStack = [];
  let sdRedoStack = [];
  const SD_MAX_UNDO = 50;
  let sdWrap = false;
  let sdZoom = 100;
  let sdShowSysTables = false;

  // Templates for New Table Modal
  const SD_TEMPLATES = [
    { id: 'blank', label: 'Blank', columns: null },
    {
      id: 'crm',
      label: 'CRM',
      columns: [
        { name: 'Name', type: 'text', width: 180 },
        { name: 'Company', type: 'text', width: 160 },
        { name: 'Email', type: 'text', width: 200 },
        { name: 'Phone', type: 'text', width: 140 },
        { name: 'Stage', type: 'dropdown', width: 120 },
        { name: 'Notes', type: 'text', width: 200 },
      ],
    },
    {
      id: 'finance',
      label: 'Finance',
      columns: [
        { name: 'Description', type: 'text', width: 220 },
        { name: 'Amount', type: 'numeric', width: 120 },
        { name: 'Category', type: 'dropdown', width: 140 },
        { name: 'Date', type: 'text', width: 120 },
        { name: 'Receipt', type: 'text', width: 160 },
        { name: 'Notes', type: 'text', width: 200 },
      ],
    },
    {
      id: 'project',
      label: 'Project',
      columns: [
        { name: 'Task', type: 'text', width: 250 },
        { name: 'Status', type: 'dropdown', width: 120 },
        { name: 'Priority', type: 'dropdown', width: 100 },
        { name: 'Due Date', type: 'text', width: 120 },
        { name: 'Assignee', type: 'text', width: 140 },
        { name: 'Notes', type: 'text', width: 200 },
      ],
    },
    {
      id: 'inventory',
      label: 'Inventory',
      columns: [
        { name: 'Item', type: 'text', width: 200 },
        { name: 'SKU', type: 'text', width: 120 },
        { name: 'Quantity', type: 'numeric', width: 100 },
        { name: 'Price', type: 'numeric', width: 100 },
        { name: 'Supplier', type: 'text', width: 160 },
        { name: 'Notes', type: 'text', width: 200 },
      ],
    },
  ];

  // Helpers
  function colLetter(c) {
    let s = '';
    let n = c;
    while (n >= 0) {
      s = String.fromCharCode(65 + (n % 26)) + s;
      n = Math.floor(n / 26) - 1;
    }
    return s;
  }

  function isNumericCol(col) {
    if (!col) return false;
    if (col.col_type === 'numeric' || col.col_type === 'num') return true;
    return /^(amount|total|price|cost|qty|quantity|tax|balance)$/i.test((col.name || '').trim());
  }

  function isStatusCol(col) {
    if (!col) return false;
    return /^(status|stage)$/i.test((col.name || '').trim());
  }

  function statusClass(val) {
    const v = String(val || '').trim().toLowerCase();
    if (/^(paid|completed|done|approved|active|closed won|leading)$/.test(v)) return 'paid';
    if (/^(due|pending|in progress|open|to do|todo|qualified)$/.test(v)) return 'due';
    if (/^(overdue|late|failed|blocked|cancelled|lost|lagging)$/.test(v)) return 'late';
    return '';
  }

  function parseNumeric(val) {
    const cleaned = String(val ?? '').replace(/[$,%\s]/g, '');
    if (cleaned === '') return NaN;
    return Number(cleaned);
  }

  const sdTableDataCache = {};
  const sdTableFetching = new Set();

  function getCachedTableRows(sheetName) {
    const clean = String(sheetName || '').replace(/^['"]|['"]$/g, '').trim().toLowerCase();
    const tbl = (sdTables || []).find((t) => (t.name || '').trim().toLowerCase() === clean);
    if (!tbl) return null;
    if (sdTableDataCache[tbl.id]) return sdTableDataCache[tbl.id];
    if (!sdTableFetching.has(tbl.id)) {
      sdTableFetching.add(tbl.id);
      fetch(`${getSdApi()}/tables/${tbl.id}/data`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d && Array.isArray(d.data)) {
            sdTableDataCache[tbl.id] = d.data;
            if (typeof renderGrid === 'function') renderGrid();
          }
        })
        .catch(() => {})
        .finally(() => sdTableFetching.delete(tbl.id));
    }
    return null;
  }

  function evalFormula(expr, depth = 0, rowsCtx = sdRows) {
    const raw = String(expr || '').trim();
    if (!raw.startsWith('=')) return raw;
    if (depth > 8) return raw;
    const body = raw.slice(1).trim();

    const refToCoords = (ref) => {
      const m = /^([A-Z]+)(\d+)$/i.exec(ref.trim());
      if (!m) return null;
      let col = 0;
      const letters = m[1].toUpperCase();
      for (let i = 0; i < letters.length; i++) col = col * 26 + (letters.charCodeAt(i) - 64);
      return { r: parseInt(m[2], 10) - 1, c: col - 1 };
    };

    const resolveCell = (r, c, targetRows) => {
      if (!targetRows || !targetRows[r] || targetRows[r][c] === undefined) return '';
      const v = targetRows[r][c];
      const s = v === null || v === undefined ? '' : String(v);
      return s.startsWith('=') ? evalFormula(s, depth + 1, targetRows) : s;
    };

    const expandRange = (arg) => {
      let targetRows = rowsCtx;
      let refPart = arg.trim();
      const xMatch = /^(?:'([^']+)'|"([^"]+)"|([A-Za-z0-9_]+))!(.+)$/.exec(refPart);
      if (xMatch) {
        const sheet = xMatch[1] || xMatch[2] || xMatch[3];
        refPart = xMatch[4].trim();
        const remote = getCachedTableRows(sheet);
        if (!remote) return [];
        targetRows = remote;
      }
      const parts = refPart.split(':');
      if (parts.length === 2) {
        const a = refToCoords(parts[0]);
        const b = refToCoords(parts[1]);
        if (!a || !b) return [];
        const vals = [];
        for (let r = Math.min(a.r, b.r); r <= Math.max(a.r, b.r); r++) {
          for (let c = Math.min(a.c, b.c); c <= Math.max(a.c, b.c); c++) {
            vals.push(resolveCell(r, c, targetRows));
          }
        }
        return vals;
      }
      const p = refToCoords(refPart);
      if (p) return [resolveCell(p.r, p.c, targetRows)];
      return [arg];
    };

    const splitArgs = (argStr) => {
      const out = [];
      let cur = '', parens = 0, inQ = false, qChar = '';
      for (let i = 0; i < argStr.length; i++) {
        const ch = argStr[i];
        if ((ch === '"' || ch === "'") && !inQ) { inQ = true; qChar = ch; cur += ch; continue; }
        if (inQ && ch === qChar) { inQ = false; cur += ch; continue; }
        if (!inQ) {
          if (ch === '(') parens++;
          else if (ch === ')') parens--;
          else if (ch === ',' && parens === 0) { out.push(cur.trim()); cur = ''; continue; }
        }
        cur += ch;
      }
      if (cur.trim() !== '') out.push(cur.trim());
      return out;
    };

    const evalArg = (arg) => {
      const a = arg.trim();
      if (/^["'].*["']$/.test(a)) return a.slice(1, -1);
      return evalFormula('=' + a, depth + 1, rowsCtx);
    };

    // IF(cond, tVal, fVal)
    const ifMatch = /^IF\s*\(([\s\S]*)\)$/i.exec(body);
    if (ifMatch) {
      const parts = splitArgs(ifMatch[1]);
      if (parts.length >= 2) {
        const cmpMatch = /^(.+?)(<=|>=|<>|!=|=|<|>)(.+)$/.exec(parts[0]);
        let cond = false;
        if (cmpMatch) {
          const lv = evalArg(cmpMatch[1]), rv = evalArg(cmpMatch[3]), op = cmpMatch[2];
          const ln = parseNumeric(lv), rn = parseNumeric(rv);
          const useNum = !Number.isNaN(ln) && !Number.isNaN(rn);
          const l = useNum ? ln : String(lv), r = useNum ? rn : String(rv);
          if (op === '=' ) cond = l === r;
          else if (op === '<>' || op === '!=') cond = l !== r;
          else if (op === '<') cond = l < r;
          else if (op === '>') cond = l > r;
          else if (op === '<=') cond = l <= r;
          else if (op === '>=') cond = l >= r;
        } else {
          const v = evalArg(parts[0]);
          cond = Boolean(v && v !== '0' && v.toLowerCase() !== 'false');
        }
        const branch = cond ? parts[1] : (parts[2] ?? '""');
        return String(evalArg(branch));
      }
    }

    // ROUND(expr, digits)
    const roundMatch = /^ROUND\s*\(([\s\S]*)\)$/i.exec(body);
    if (roundMatch) {
      const parts = splitArgs(roundMatch[1]);
      if (parts.length >= 1) {
        const num = parseNumeric(evalArg(parts[0]));
        const digits = parts[1] !== undefined ? parseInt(evalArg(parts[1]), 10) || 0 : 0;
        if (!Number.isNaN(num)) {
          const factor = Math.pow(10, digits);
          return String(Math.round(num * factor) / factor);
        }
      }
    }

    // SUMPRODUCT(range1, range2, ...)
    const spMatch = /^SUMPRODUCT\s*\(([\s\S]*)\)$/i.exec(body);
    if (spMatch) {
      const parts = splitArgs(spMatch[1]).map((p) => expandRange(p).map((v) => {
        const n = parseNumeric(v);
        return Number.isNaN(n) ? 0 : n;
      }));
      if (parts.length >= 2) {
        const len = Math.min(...parts.map((a) => a.length));
        let sum = 0;
        for (let i = 0; i < len; i++) {
          let prod = 1;
          for (let j = 0; j < parts.length; j++) prod *= parts[j][i];
          sum += prod;
        }
        return String(sum);
      }
    }

    // Aggregate functions: SUM, AVG, AVERAGE, COUNT, MIN, MAX
    const fnMatch = /^(SUM|AVG|AVERAGE|COUNT|MIN|MAX)\s*\(([^)]*)\)$/i.exec(body);
    if (fnMatch) {
      const fn = fnMatch[1].toUpperCase();
      const args = fnMatch[2].split(',').flatMap((x) => expandRange(x.trim()));
      const nums = args.map(parseNumeric).filter((n) => !Number.isNaN(n));
      if (fn === 'COUNT') return String(args.filter((v) => String(v).trim() !== '').length);
      if (nums.length === 0) return '0';
      if (fn === 'SUM') return String(nums.reduce((a, b) => a + b, 0));
      if (fn === 'AVG' || fn === 'AVERAGE') return String(nums.reduce((a, b) => a + b, 0) / nums.length);
      if (fn === 'MIN') return String(Math.min(...nums));
      if (fn === 'MAX') return String(Math.max(...nums));
    }

    // Replace cross-table refs like 'Assumptions & Tiers'!B2
    let replaced = body.replace(/(?:'([^']+)'|"([^"]+)"|([A-Za-z0-9_]+))!([A-Z]+\d+)/gi, (_m, q1, q2, q3, cellRef) => {
      const sheet = q1 || q2 || q3;
      const remote = getCachedTableRows(sheet);
      if (!remote) return '0';
      const p = refToCoords(cellRef);
      if (!p) return '0';
      const n = parseNumeric(resolveCell(p.r, p.c, remote));
      return Number.isNaN(n) ? '0' : String(n);
    });

    // Simple arithmetic with local cell refs like =A1+B1*2
    replaced = replaced.replace(/\b([A-Z]+\d+)\b/gi, (m) => {
      const p = refToCoords(m);
      if (!p || !rowsCtx[p.r]) return '0';
      const n = parseNumeric(resolveCell(p.r, p.c, rowsCtx));
      return Number.isNaN(n) ? '0' : String(n);
    });
    if (/^[0-9+\-*/().\s]+$/.test(replaced)) {
      try {
        const res = Function(`"use strict"; return (${replaced})`)();
        if (typeof res === 'number' && Number.isFinite(res)) return String(res);
      } catch (_) {}
    }
    return raw;
  }

  function fmtCell(val, col) {
    let s = val === null || val === undefined ? '' : String(val);
    if (s.startsWith('=')) s = evalFormula(s);
    const fmt = (col && col.format) || {};
    const fmtType = fmt.type || 'auto';
    const dec = typeof fmt.decimals === 'number' ? fmt.decimals : 2;

    if (fmtType === 'text') return s;
    const shouldNum = fmtType !== 'auto' || isNumericCol(col);
    if (shouldNum && s !== '') {
      const num = parseNumeric(s);
      if (!Number.isNaN(num)) {
        if (fmtType === 'percent') {
          return `${(num * (Math.abs(num) <= 1 ? 100 : 1)).toFixed(dec)}%`;
        }
        const formatted = num.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec });
        return fmtType === 'currency' ? `$${formatted}` : formatted;
      }
    }
    return s;
  }

  function toast(msg) {
    const el = $('#sd-toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(sdToastTimer);
    sdToastTimer = setTimeout(() => el.classList.remove('show'), 2400);
  }

  function setSaveStatus(text) {
    const el = $('#sd-s-save');
    if (el) el.textContent = text;
  }

  // Initialization
  async function initSovereignData() {
    if (!sdInitialized) {
      sdInitialized = true;
      bindEvents();
    }
    await loadTableList();
    if (!sdActiveTableId && sdTables.length > 0) {
      await openTableSheet(sdTables[0].id);
    } else if (sdActiveTableId) {
      await loadTableData(sdActiveTableId);
    }
  }

  async function loadTableList() {
    try {
      const resp = await fetch(`${getSdApi()}/tables`);
      const data = await resp.json();
      window.sdTables = data.tables || [];
      sdTables = window.sdTables;
      renderTablesRail();
      window.dispatchEvent(new CustomEvent('context-updated'));
    } catch (e) {
      console.error('Failed to load tables:', e);
    }
  }

  function isSystemTableName(name) {
    const low = String(name || '').toLowerCase();
    return low.startsWith('_system_') || low.startsWith('app_') || low.startsWith('sqlite_') || low.startsWith('tool_audit') || low.includes('<img');
  }

  const sdCollapsedProjects = new Set();

  function renderTableRailItem(t, nested = false) {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.className = nested ? 'sd-tbl sd-tbl-nested' : 'sd-tbl';
    btn.dataset.action = 'open-table';
    btn.dataset.tableId = String(t.id);
    if (t.id === sdActiveTableId) btn.setAttribute('aria-current', 'true');

    const nameSpan = document.createElement('span');
    nameSpan.textContent = t.name || 'Untitled';
    const countSpan = document.createElement('span');
    countSpan.textContent = String(t.id === sdActiveTableId ? sdRows.length : t.row_count || 0);

    btn.append(nameSpan, countSpan);
    li.append(btn);

    if (Array.isArray(t.subsections) && t.subsections.length) {
      const subUl = document.createElement('ul');
      subUl.className = 'sd-sub-list';
      t.subsections.forEach((sub) => {
        const subLi = document.createElement('li');
        const subBtn = document.createElement('button');
        subBtn.className = 'sd-sub-btn';
        subBtn.dataset.action = 'open-subsection';
        subBtn.dataset.tableId = String(t.id);
        subBtn.dataset.rowIdx = String(sub.row_idx || 0);
        subBtn.textContent = `▸ ${sub.title}`;
        subLi.append(subBtn);
        subUl.append(subLi);
      });
      li.append(subUl);
    }
    return li;
  }

  function renderTablesRail() {
    const ul = $('#sd-tables');
    if (!ul) return;
    ul.replaceChildren();
    const visible = sdTables.filter((t) => sdShowSysTables || !isSystemTableName(t.name));

    const standalone = visible.filter((t) => !t.project_id);
    const byProject = new Map();
    visible
      .filter((t) => t.project_id)
      .forEach((t) => {
        const pid = String(t.project_id);
        if (!byProject.has(pid)) {
          byProject.set(pid, { id: t.project_id, name: t.project_name || `Project ${pid}`, tables: [] });
        }
        byProject.get(pid).tables.push(t);
      });

    // Render Projects first (mini-workspaces)
    byProject.forEach((proj, pid) => {
      const collapsed = sdCollapsedProjects.has(pid);
      const wrap = document.createElement('li');
      wrap.className = 'sd-proj-group';

      const hdr = document.createElement('div');
      hdr.className = 'sd-proj-head';

      const togBtn = document.createElement('button');
      togBtn.className = 'sd-proj-toggle';
      togBtn.dataset.action = 'toggle-project';
      togBtn.dataset.projectId = pid;
      togBtn.textContent = `${collapsed ? '▸' : '▾'} ${proj.name}`;

      const delBtn = document.createElement('button');
      delBtn.className = 'sd-proj-del';
      delBtn.dataset.action = 'delete-project';
      delBtn.dataset.projectId = pid;
      delBtn.title = 'Delete project';
      delBtn.setAttribute('aria-label', 'Delete project');
      delBtn.innerHTML = '<i class="ph ph-x" aria-hidden="true"></i>';

      hdr.append(togBtn, delBtn);
      wrap.append(hdr);

      if (!collapsed) {
        const pUl = document.createElement('ul');
        pUl.className = 'sd-proj-tables';
        proj.tables.forEach((t) => pUl.append(renderTableRailItem(t, true)));
        wrap.append(pUl);
      }
      ul.append(wrap);
    });

    // Render standalone tables
    standalone.forEach((t) => ul.append(renderTableRailItem(t, false)));
  }

  async function openTableSheet(tableId) {
    sdActiveTableId = Number(tableId);
    if (!sdTables.some((t) => Number(t.id) === sdActiveTableId)) {
      await loadTableList();
    }
    sdEditing = null;
    sdSel = { r: 0, c: 0 };
    sdSelectedRowIdx = null;
    sdSort = { colIdx: null, dir: 'asc' };
    sdUndoStack = [];
    sdRedoStack = [];
    sdFindMatches = [];
    sdFindCursor = -1;
    renderTablesRail();
    await loadTableData(sdActiveTableId);
  }

  async function loadTableData(tableId) {
    const sheet = $('#sd-sheet');
    if (!sheet) return;
    try {
      const resp = await fetch(`${getSdApi()}/tables/${tableId}/data`);
      const data = await resp.json();
      sdColumns = data.columns || [];
      sdRowIds = data.row_ids || [];
      sdRows = data.data || [];
      sdTableDataCache[tableId] = sdRows;
      sdCellStyles = data.cell_styles || {};

      const activeTable = sdTables.find((t) => t.id === tableId);
      const tname = $('#sd-tname');
      if (tname) tname.textContent = activeTable ? activeTable.name : `Table ${tableId}`;

      populateFilterColumns();
      renderTablesRail();
      renderAgentLedgerFilterPills();
      renderGrid();
      if (window.sdAppView) window.sdAppView.refresh();
      const findBar = $('#sd-findbar');
      if (findBar && findBar.classList.contains('open')) runFind(false);
      const brainEl = $('#sd-s-brain');
      if (brainEl) brainEl.textContent = 'Brain: not synced';
    } catch (e) {
      console.error('Failed to load table data:', e);
      toast('Failed to load table data');
    }
  }

  function getCellStyle(r, c) {
    const rid = sdRowIds[r];
    const col = sdColumns[c];
    if (!rid || !col) return {};
    const rowSt = sdCellStyles[String(rid)];
    return (rowSt && rowSt[String(col.id)]) || {};
  }

  function makeCell(r, c) {
    const td = document.createElement('td');
    const col = sdColumns[c];
    const val = sdRows[r] && sdRows[r][c] !== undefined ? sdRows[r][c] : '';
    td.dataset.r = String(r);
    td.dataset.c = String(c);

    if (sdWrap) td.classList.add('wrap');
    const colFmt = (col && col.format && col.format.type) || 'auto';
    if (colFmt !== 'text' && (colFmt !== 'auto' || isNumericCol(col))) td.classList.add('num');

    const st = getCellStyle(r, c);
    if (st.bold) td.style.fontWeight = '700';
    if (st.italic) td.style.fontStyle = 'italic';
    if (st.strike) td.style.textDecoration = 'line-through';
    if (st.fg) td.style.color = st.fg;
    if (st.bg) td.style.backgroundColor = st.bg;
    if (st.align) td.style.textAlign = st.align;

    if (isAgentLedgerTable()) {
      const cname = String(col?.name || '').toLowerCase();
      const sVal = String(val || '');
      if (cname === 'run_id' && sVal) {
        const a = document.createElement('button');
        a.type = 'button';
        a.className = 'sd-st';
        a.style.cssText = 'cursor:pointer;text-decoration:underline;background:transparent;border:none;color:inherit;padding:0;';
        a.textContent = sVal;
        a.onclick = (e) => {
          e.stopPropagation();
          if (typeof window.openDagRunTrace === 'function') window.openDagRunTrace(sVal);
        };
        td.append(a);
        return td;
      }
      if (cname === 'draft_link' && sVal) {
        if (sVal.startsWith('Draft deleted')) {
          const muted = document.createElement('span');
          muted.style.cssText = 'opacity:0.55;font-style:italic;font-size:11.5px;';
          muted.textContent = 'Draft deleted';
          td.append(muted);
          return td;
        }
        const mMore = sVal.match(/^(brenda:\/\/\S+)\s+\(\+(\d+)\s+more\)$/);
        const primaryUri = mMore ? mMore[1] : (sVal.startsWith('brenda://') ? sVal : '');
        if (primaryUri) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.style.cssText = 'cursor:pointer;padding:2px 7px;border-radius:5px;border:1px solid rgba(99,102,241,0.4);background:rgba(99,102,241,0.14);color:inherit;font-size:11.5px;';
          btn.textContent = 'Open Draft';
          btn.onclick = (e) => {
            e.stopPropagation();
            if (typeof window.openBrendaUri === 'function') window.openBrendaUri(primaryUri);
          };
          td.append(btn);
          if (mMore) {
            const runIdx = sdColumns.findIndex((c2) => String(c2.name || '').toLowerCase() === 'run_id');
            const rowRunId = runIdx >= 0 ? String(sdRows[r][runIdx] || '') : '';
            const moreBtn = document.createElement('button');
            moreBtn.type = 'button';
            moreBtn.style.cssText = 'cursor:pointer;margin-left:6px;padding:2px 6px;border-radius:5px;border:1px solid rgba(255,255,255,0.2);background:transparent;color:inherit;font-size:11px;';
            moreBtn.textContent = `+${mMore[2]} more`;
            moreBtn.onclick = (e) => {
              e.stopPropagation();
              if (rowRunId) showMultiArtifactDrawer(rowRunId);
            };
            td.append(moreBtn);
          }
          return td;
        }
      }
      if (cname === 'taint_level' && (sVal === 'tainted' || sVal === 'high')) {
        const badge = document.createElement('span');
        badge.className = 'sd-st';
        badge.style.cssText = 'background:rgba(245,158,11,0.2);color:#fbbf24;padding:1px 6px;border-radius:4px;font-size:11px;';
        badge.textContent = 'Tainted';
        td.append(badge);
        return td;
      }
    }

    if (isStatusCol(col) && String(val).trim() !== '' && !String(val).startsWith('=')) {
      const span = document.createElement('span');
      const cls = statusClass(val);
      span.className = cls ? `sd-st ${cls}` : 'sd-st';
      span.textContent = String(val);
      td.append(span);
    } else {
      td.textContent = fmtCell(val, col);
    }
    return td;
  }

  function renderGrid() {
    const sheet = $('#sd-sheet');
    if (!sheet) return;

    const tbl = document.createElement('table');
    tbl.className = 'sd-grid';

    const thead = tbl.createTHead().insertRow();
    const corner = document.createElement('th');
    corner.className = 'rn';
    thead.append(corner);

    sdColumns.forEach((col, i) => {
      const th = document.createElement('th');
      th.dataset.c = String(i);
      th.style.minWidth = `${col.width || 140}px`;
      th.title = 'Click to sort · Right-click for column options';
      const l = document.createElement('small');
      l.textContent = colLetter(i);
      th.append(l, document.createTextNode(col.name || `Col ${i + 1}`));
      if (sdSort.colIdx === i) {
        const ind = document.createElement('span');
        ind.className = 'sd-sort-ind';
        ind.textContent = sdSort.dir === 'asc' ? '↑' : '↓';
        th.append(ind);
      }
      thead.append(th);
    });

    const tbody = tbl.createTBody();
    const isAgentLedger = isAgentLedgerTable();
    const colIdxMap = {};
    if (isAgentLedger) {
      sdColumns.forEach((c2, idx2) => { colIdxMap[String(c2.name || '').toLowerCase()] = idx2; });
    }
    sdRows.forEach((rowVals, r) => {
      if (isAgentLedger && sdAgentLedgerFilter !== 'all') {
        const statusVal = String(rowVals[colIdxMap['status']] || '').toLowerCase();
        const gateVal = String(rowVals[colIdxMap['human_gate']] || '').toLowerCase();
        const linkVal = String(rowVals[colIdxMap['draft_link']] || '');
        if (sdAgentLedgerFilter === 'has_draft' && !linkVal.includes('brenda://')) return;
        if (sdAgentLedgerFilter === 'needs_review' && gateVal !== 'pending' && statusVal !== 'awaiting_approval') return;
        if (sdAgentLedgerFilter === 'failed' && statusVal !== 'failed') return;
      }
      const tr = tbody.insertRow();
      if (sdSelectedRowIdx === r) tr.classList.add('row-sel');
      const rn = document.createElement('th');
      rn.className = 'rn';
      rn.dataset.r = String(r);
      rn.textContent = String(r + 1);
      tr.append(rn);
      sdColumns.forEach((_, c) => tr.append(makeCell(r, c)));
    });

    const addTr = tbody.insertRow();
    addTr.className = 'addrow';
    addTr.dataset.action = 'add-row';
    const addTd = addTr.insertCell();
    addTd.colSpan = Math.max(1, sdColumns.length + 1);
    addTd.textContent = '+ Add row';

    sheet.replaceChildren(tbl);

    const meta = $('#sd-tmeta');
    if (meta) meta.textContent = `${sdRows.length} rows · ${sdColumns.length} columns`;
    const sRows = $('#sd-s-rows');
    if (sRows) sRows.textContent = `${sdRows.length} rows`;

    paintSelection();
  }

  function cellEl(r, c) {
    const sheet = $('#sd-sheet');
    return sheet ? sheet.querySelector(`td[data-r="${r}"][data-c="${c}"]`) : null;
  }

  function paintSelection() {
    const sheet = $('#sd-sheet');
    const bar = $('#sd-cellbar');
    const refEl = $('#sd-ref');
    const sumEl = $('#sd-s-sum');
    if (!sheet) return;

    sheet.querySelectorAll('.sel').forEach((el) => el.classList.remove('sel'));
    sheet.querySelectorAll('th.hi').forEach((el) => el.classList.remove('hi'));

    if (sdRows.length === 0 || sdColumns.length === 0) {
      if (refEl) refEl.textContent = '—';
      if (bar && document.activeElement !== bar) bar.value = '';
      if (sumEl) sumEl.textContent = '';
      return;
    }

    sdSel.r = Math.max(0, Math.min(sdRows.length - 1, sdSel.r));
    sdSel.c = Math.max(0, Math.min(sdColumns.length - 1, sdSel.c));

    const td = cellEl(sdSel.r, sdSel.c);
    if (td) {
      td.classList.add('sel');
      td.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    }
    const ch = sheet.querySelector(`thead th[data-c="${sdSel.c}"]`);
    const rh = sheet.querySelector(`th.rn[data-r="${sdSel.r}"]`);
    if (ch) ch.classList.add('hi');
    if (rh) rh.classList.add('hi');

    if (refEl) refEl.textContent = colLetter(sdSel.c) + (sdSel.r + 1);
    const val = sdRows[sdSel.r] && sdRows[sdSel.r][sdSel.c] !== undefined ? sdRows[sdSel.r][sdSel.c] : '';
    if (bar && document.activeElement !== bar) bar.value = val;

    const st = getCellStyle(sdSel.r, sdSel.c);
    const bBtn = $('#sd-btn-bold'); if (bBtn) bBtn.classList.toggle('active', !!st.bold);
    const iBtn = $('#sd-btn-italic'); if (iBtn) iBtn.classList.toggle('active', !!st.italic);
    const sBtn = $('#sd-btn-strike'); if (sBtn) sBtn.classList.toggle('active', !!st.strike);

    const col = sdColumns[sdSel.c];
    if (sumEl) {
      if (isNumericCol(col)) {
        const total = sdRows.reduce((acc, row) => {
          const n = parseNumeric(row[sdSel.c]);
          return acc + (Number.isNaN(n) ? 0 : n);
        }, 0);
        sumEl.textContent = `Column sum: ${total.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
      } else {
        sumEl.textContent = '';
      }
    }
  }

  function selectCell(r, c) {
    if (sdRows.length === 0 || sdColumns.length === 0) return;
    sdSelectedRowIdx = null;
    const sheet = $('#sd-sheet');
    if (sheet) sheet.querySelectorAll('tr.row-sel').forEach((tr) => tr.classList.remove('row-sel'));
    sdSel = {
      r: Math.max(0, Math.min(sdRows.length - 1, r)),
      c: Math.max(0, Math.min(sdColumns.length - 1, c)),
    };
    paintSelection();
  }

  // Cell Persistence + Undo/Redo
  async function persistCell(rowId, colId, strVal) {
    setSaveStatus('Saving…');
    try {
      const resp = await fetch(`${getSdApi()}/cell`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ row_id: rowId, col_id: colId, value: strVal }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      setSaveStatus('Saved on this device');
    } catch (e) {
      console.error('Cell save failed:', e);
      setSaveStatus('Save failed');
      toast('Failed to save cell');
    }
  }

  async function commitCell(r, c, value, recordUndo = true) {
    if (!sdActiveTableId || !sdRows[r] || !sdColumns[c]) return;
    const strVal = value === null || value === undefined ? '' : String(value);
    const prevVal = String(sdRows[r][c] ?? '');
    if (prevVal === strVal) {
      const oldTd = cellEl(r, c);
      if (oldTd) oldTd.replaceWith(makeCell(r, c));
      paintSelection();
      return;
    }

    const rowId = sdRowIds[r];
    const colId = sdColumns[c].id;
    if (recordUndo) {
      sdUndoStack.push({ rowId, colId, oldValue: prevVal, newValue: strVal });
      if (sdUndoStack.length > SD_MAX_UNDO) sdUndoStack.shift();
      sdRedoStack = [];
    }

    sdRows[r][c] = strVal;
    const oldTd = cellEl(r, c);
    if (oldTd) oldTd.replaceWith(makeCell(r, c));
    paintSelection();
    if (window.sdAppView) window.sdAppView.refresh();
    await persistCell(rowId, colId, strVal);
  }

  async function sdUndo() {
    if (sdUndoStack.length === 0) return;
    const act = sdUndoStack.pop();
    sdRedoStack.push(act);
    const r = sdRowIds.indexOf(act.rowId);
    const c = sdColumns.findIndex((col) => col.id === act.colId);
    if (r >= 0 && c >= 0) {
      await commitCell(r, c, act.oldValue, false);
      selectCell(r, c);
    } else {
      await persistCell(act.rowId, act.colId, act.oldValue);
    }
    toast('Undone');
  }

  async function sdRedo() {
    if (sdRedoStack.length === 0) return;
    const act = sdRedoStack.pop();
    sdUndoStack.push(act);
    const r = sdRowIds.indexOf(act.rowId);
    const c = sdColumns.findIndex((col) => col.id === act.colId);
    if (r >= 0 && c >= 0) {
      await commitCell(r, c, act.newValue, false);
      selectCell(r, c);
    } else {
      await persistCell(act.rowId, act.colId, act.newValue);
    }
    toast('Redone');
  }

  function startEdit(initial) {
    if (sdEditing || sdRows.length === 0 || sdColumns.length === 0) return;
    const { r, c } = sdSel;
    if (isAgentLedgerTable()) {
      const cname = String(sdColumns[c]?.name || '').toLowerCase();
      if (cname !== 'notes' && cname !== 'owner') {
        toast('System ledger columns are read-only (notes & owner are editable)');
        return;
      }
    }
    const td = cellEl(r, c);
    if (!td) return;
    const inp = document.createElement('input');
    inp.value = initial !== undefined ? initial : String(sdRows[r][c] ?? '');
    td.classList.add('editing');
    td.replaceChildren(inp);
    inp.focus();
    if (initial === undefined) inp.select();
    sdEditing = { r, c, inp };
  }

  function endEdit(save) {
    if (!sdEditing) return;
    const { r, c, inp } = sdEditing;
    sdEditing = null;
    if (save) {
      commitCell(r, c, inp.value);
    } else {
      const oldTd = cellEl(r, c);
      if (oldTd) oldTd.replaceWith(makeCell(r, c));
      paintSelection();
    }
    const sheet = $('#sd-sheet');
    if (sheet) sheet.focus();
  }

  // Sorting
  function sortByColumn(colIdx, forcedDir = null) {
    if (colIdx < 0 || colIdx >= sdColumns.length || sdRows.length === 0) return;
    const dir = forcedDir || (sdSort.colIdx === colIdx && sdSort.dir === 'asc' ? 'desc' : 'asc');
    sdSort = { colIdx, dir };

    const numeric = isNumericCol(sdColumns[colIdx]);
    const paired = sdRows.map((row, i) => ({ row, id: sdRowIds[i] }));
    paired.sort((a, b) => {
      const va = a.row[colIdx] ?? '';
      const vb = b.row[colIdx] ?? '';
      let cmp = 0;
      if (numeric) {
        const na = parseNumeric(va);
        const nb = parseNumeric(vb);
        if (!Number.isNaN(na) && !Number.isNaN(nb)) cmp = na - nb;
        else cmp = String(va).localeCompare(String(vb), undefined, { sensitivity: 'base' });
      } else {
        cmp = String(va).localeCompare(String(vb), undefined, { numeric: true, sensitivity: 'base' });
      }
      return dir === 'asc' ? cmp : -cmp;
    });

    sdRows = paired.map((p) => p.row);
    sdRowIds = paired.map((p) => p.id);
    renderGrid();
  }

  // Column Context Menu & Add/Rename Modal
  function openColMenu(colIdx, clientX, clientY) {
    const menu = $('#sd-col-menu');
    if (!menu) return;
    sdColMenuIdx = colIdx;
    menu.style.left = `${Math.min(clientX, window.innerWidth - 190)}px`;
    menu.style.top = `${Math.min(clientY, window.innerHeight - 190)}px`;
    menu.classList.add('open');
  }

  function closeColMenu() {
    const menu = $('#sd-col-menu');
    if (menu) menu.classList.remove('open');
  }

  function sdOpenAddColModal() {
    if (!sdActiveTableId) return;
    sdColModalMode = 'add';
    sdColModalTargetIdx = null;
    const titleEl = $('#sd-col-modal-title');
    const nameIn = $('#sd-col-name-input');
    const typeWrap = $('#sd-col-type-wrap');
    const typeSel = $('#sd-col-type-select');
    if (titleEl) titleEl.textContent = 'Add Column';
    if (nameIn) nameIn.value = '';
    if (typeWrap) typeWrap.style.display = 'block';
    if (typeSel) typeSel.value = 'text';
    const overlay = $('#sd-col-modal-overlay');
    if (overlay) {
      overlay.style.display = 'flex';
      requestAnimationFrame(() => overlay.classList.add('visible'));
      setTimeout(() => { if (nameIn) nameIn.focus(); }, 100);
    }
  }

  function sdOpenRenameColModal(colIdx) {
    if (colIdx === null || colIdx < 0 || colIdx >= sdColumns.length) return;
    sdColModalMode = 'rename';
    sdColModalTargetIdx = colIdx;
    const titleEl = $('#sd-col-modal-title');
    const nameIn = $('#sd-col-name-input');
    const typeWrap = $('#sd-col-type-wrap');
    if (titleEl) titleEl.textContent = `Rename "${sdColumns[colIdx].name}"`;
    if (nameIn) nameIn.value = sdColumns[colIdx].name || '';
    if (typeWrap) typeWrap.style.display = 'none';
    const overlay = $('#sd-col-modal-overlay');
    if (overlay) {
      overlay.style.display = 'flex';
      requestAnimationFrame(() => overlay.classList.add('visible'));
      setTimeout(() => { if (nameIn) { nameIn.focus(); nameIn.select(); } }, 100);
    }
  }

  function sdCloseColModal() {
    const overlay = $('#sd-col-modal-overlay');
    if (!overlay) return;
    overlay.classList.remove('visible');
    setTimeout(() => { overlay.style.display = 'none'; }, 200);
  }

  async function sdSubmitColModal() {
    const nameIn = $('#sd-col-name-input');
    const name = nameIn ? nameIn.value.trim() : '';
    if (!name || !sdActiveTableId) return;

    const btn = $('#sd-col-save-btn');
    if (btn) btn.disabled = true;
    try {
      if (sdColModalMode === 'add') {
        const colType = ($('#sd-col-type-select') && $('#sd-col-type-select').value) || 'text';
        const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/columns`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, col_type: colType }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${resp.status}`);
        }
        toast(`Added column "${name}"`);
      } else if (sdColModalMode === 'rename' && sdColModalTargetIdx !== null) {
        const col = sdColumns[sdColModalTargetIdx];
        const resp = await fetch(`${getSdApi()}/columns/${col.id}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.detail || `HTTP ${resp.status}`);
        }
        toast(`Renamed column to "${name}"`);
      }
      sdCloseColModal();
      await loadTableData(sdActiveTableId);
    } catch (e) {
      console.error('Column save failed:', e);
      toast(`Column failed: ${e.message}`);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function showColumnStats(colIdx) {
    if (!sdActiveTableId || colIdx === null || !sdColumns[colIdx]) return;
    const colName = sdColumns[colIdx].name;
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/column-stats?column=${encodeURIComponent(colName)}`);
      const data = await resp.json();
      if (data.numeric_count > 0) {
        toast(`${colName}: SUM ${data.sum} · AVG ${data.average} · MIN ${data.min} · MAX ${data.max}`);
      } else {
        toast(`${colName}: ${data.count} rows (non-numeric)`);
      }
    } catch (e) {
      console.error('Column stats failed:', e);
      toast('Failed to load column stats');
    }
  }

  function deleteColumnByIdx(colIdx) {
    if (colIdx === null || !sdColumns[colIdx]) return;
    const col = sdColumns[colIdx];
    sdShowConfirm(
      `Delete column "${col.name}"?`,
      'All data in this column will be permanently deleted.',
      async () => {
        try {
          await fetch(`${getSdApi()}/columns/${col.id}`, { method: 'DELETE' });
          await loadTableData(sdActiveTableId);
          toast(`Deleted column "${col.name}"`);
        } catch (e) {
          console.error('Delete column failed:', e);
          toast('Failed to delete column');
        }
      }
    );
  }

  // Inline Table Rename
  function startTableRename() {
    if (!sdActiveTableId) return;
    const h1 = $('#sd-tname');
    if (!h1 || h1.parentElement.querySelector('.sd-title-input')) return;
    const oldName = h1.textContent;
    const inp = document.createElement('input');
    inp.className = 'sd-title-input';
    inp.value = oldName;
    h1.style.display = 'none';
    h1.parentElement.insertBefore(inp, h1.nextSibling);
    inp.focus();
    inp.select();

    const finish = async (save) => {
      const newName = inp.value.trim();
      inp.remove();
      h1.style.display = '';
      if (save && newName && newName !== oldName) {
        try {
          const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: newName }),
          });
          if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
          h1.textContent = newName;
          await loadTableList();
          toast(`Renamed table to "${newName}"`);
        } catch (e) {
          console.error('Table rename failed:', e);
          toast('Failed to rename table');
        }
      }
    };

    inp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') finish(true);
      else if (e.key === 'Escape') finish(false);
    });
    inp.addEventListener('blur', () => finish(true), { once: true });
  }

  // Row & Table Operations
  async function addRow() {
    if (!sdActiveTableId) {
      toast('No table selected');
      return;
    }
    try {
      const emptyRow = sdColumns.map(() => '');
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/rows`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ values: emptyRow }),
      });
      const res = await resp.json().catch(() => ({}));
      if (!resp.ok || !res.row_id) {
        throw new Error(res.detail || `HTTP ${resp.status}`);
      }
      sdRows.push(emptyRow);
      sdRowIds.push(res.row_id);
      renderTablesRail();
      renderGrid();
      if (window.sdAppView) window.sdAppView.refresh();
      selectCell(sdRows.length - 1, 0);
      bumpLedgerNotification();
      toast('Row added');
    } catch (e) {
      console.error('Add row failed:', e);
      toast(`Failed to add row: ${e.message}`);
    }
  }

  async function deleteSelectedRow(force = false) {
    if (!sdActiveTableId || sdRows.length === 0) return;
    const r = sdSelectedRowIdx !== null ? sdSelectedRowIdx : sdSel.r;
    const rowId = sdRowIds[r];
    if (!rowId) return;
    try {
      const url = force ? `${getSdApi()}/rows/${rowId}?force=true` : `${getSdApi()}/rows/${rowId}`;
      const resp = await fetch(url, { method: 'DELETE' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      if (data.status === 'confirm_required') {
        sdShowConfirm('Confirm Row Deletion', data.reason || 'Delete this row?', () => deleteSelectedRow(true));
        return;
      }
      sdRows.splice(r, 1);
      sdRowIds.splice(r, 1);
      sdSelectedRowIdx = null;
      renderTablesRail();
      renderGrid();
      if (window.sdAppView) window.sdAppView.refresh();
      if (sdRows.length > 0) selectCell(Math.min(r, sdRows.length - 1), sdSel.c);
      toast('Row deleted');
    } catch (e) {
      console.error('Delete row failed:', e);
      toast('Failed to delete row');
    }
  }

  function deleteActiveTable() {
    if (!sdActiveTableId) return;
    const t = sdTables.find((x) => x.id === sdActiveTableId);
    const name = t ? t.name : 'this table';
    sdShowConfirm(
      `Delete "${name}"?`,
      'This spreadsheet and all its data will be permanently deleted.',
      async () => {
        try {
          await fetch(`${getSdApi()}/tables/${sdActiveTableId}`, { method: 'DELETE' });
          sdActiveTableId = null;
          sdColumns = [];
          sdRows = [];
          sdRowIds = [];
          await loadTableList();
          if (sdTables.length > 0) {
            await openTableSheet(sdTables[0].id);
          } else {
            renderGrid();
      if (window.sdAppView) window.sdAppView.refresh();
          }
          toast(`Deleted "${name}"`);
        } catch (e) {
          console.error('Delete table failed:', e);
          toast('Failed to delete table');
        }
      }
    );
  }

  // Quick Find
  function toggleFindBar(forceOpen = null) {
    const bar = $('#sd-findbar');
    const inp = $('#sd-find-input');
    if (!bar) return;
    const open = forceOpen !== null ? forceOpen : !bar.classList.contains('open');
    bar.classList.toggle('open', open);
    if (open && inp) {
      inp.focus();
      inp.select();
      runFind(true);
    } else {
      clearFindHighlights();
    }
  }

  function clearFindHighlights() {
    const sheet = $('#sd-sheet');
    if (sheet) sheet.querySelectorAll('td.find-match, td.find-current').forEach((el) => el.classList.remove('find-match', 'find-current'));
    sdFindMatches = [];
    sdFindCursor = -1;
    const cnt = $('#sd-find-count');
    if (cnt) cnt.textContent = '';
  }

  function runFind(jumpToFirst = true) {
    clearFindHighlights();
    const inp = $('#sd-find-input');
    const cnt = $('#sd-find-count');
    const q = inp ? inp.value.trim().toLowerCase() : '';
    if (!q) return;

    sdRows.forEach((row, r) => {
      row.forEach((val, c) => {
        if (String(val ?? '').toLowerCase().includes(q)) {
          sdFindMatches.push({ r, c });
          const td = cellEl(r, c);
          if (td) td.classList.add('find-match');
        }
      });
    });

    if (cnt) cnt.textContent = sdFindMatches.length ? `${sdFindMatches.length} match${sdFindMatches.length === 1 ? '' : 'es'}` : 'No matches';
    if (jumpToFirst && sdFindMatches.length > 0) stepFind(1);
  }

  function stepFind(delta) {
    if (sdFindMatches.length === 0) return;
    const sheet = $('#sd-sheet');
    if (sheet) sheet.querySelectorAll('td.find-current').forEach((el) => el.classList.remove('find-current'));
    sdFindCursor = (sdFindCursor + delta + sdFindMatches.length) % sdFindMatches.length;
    const m = sdFindMatches[sdFindCursor];
    const td = cellEl(m.r, m.c);
    if (td) td.classList.add('find-current');
    selectCell(m.r, m.c);
    const cnt = $('#sd-find-count');
    if (cnt) cnt.textContent = `${sdFindCursor + 1} / ${sdFindMatches.length}`;
  }

  // Brain Sync
  async function syncTableToBrain() {
    if (!sdActiveTableId) return;
    const btn = $('#sd-sync-brain-btn');
    const brainEl = $('#sd-s-brain');
    if (btn) btn.disabled = true;
    if (brainEl) brainEl.textContent = 'Brain: syncing…';
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/sync-to-brain`, { method: 'POST' });
      const data = await resp.json();
      if (resp.ok && data.status === 'success') {
        if (brainEl) brainEl.textContent = 'Brain: synced';
        toast('Table synced to Brain');
      } else {
        throw new Error(data.detail || 'Sync failed');
      }
    } catch (e) {
      console.error('Brain sync failed:', e);
      if (brainEl) brainEl.textContent = 'Brain: sync failed';
      toast('Brain sync failed (table may be empty)');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function syncAllToBrain() {
    const btn = $('#sd-sync-all-btn');
    if (btn) btn.disabled = true;
    try {
      const resp = await fetch(`${getSdApi()}/sync-all-to-brain`, { method: 'POST' });
      const data = await resp.json();
      if (data.status === 'success') {
        toast(`Synced ${data.synced} table(s) to Brain`);
        const brainEl = $('#sd-s-brain');
        if (brainEl) brainEl.textContent = 'Brain: synced';
      }
    } catch (e) {
      console.error('Sync all failed:', e);
      toast('Sync all failed');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  // Export / Import
  function toggleExportMenu(forceClose = false) {
    const menu = $('#sd-export-menu');
    if (!menu) return;
    if (forceClose) menu.classList.remove('open');
    else menu.classList.toggle('open');
  }

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.style.display = 'none';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  async function saveExportToDownloads(format) {
    if (!sdActiveTableId) return false;
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/export-save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ format, reveal: true }),
      });
      if (!resp.ok) return false;
      const data = await resp.json();
      if (data.status === 'success') {
        toast(`Saved to ~/Downloads/${data.filename}`);
        return true;
      }
      return false;
    } catch (_) {
      return false;
    }
  }

  async function exportCSV() {
    if (!sdActiveTableId) return;
    toggleExportMenu(true);
    if (await saveExportToDownloads('csv')) return;
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/export-csv`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const csv = await resp.text();
      const t = sdTables.find((x) => x.id === sdActiveTableId);
      downloadBlob(new Blob([csv], { type: 'text/csv;charset=utf-8' }), `${t ? t.name : 'export'}.csv`);
      toast('CSV exported');
    } catch (e) {
      console.error('CSV export failed:', e);
      toast(`CSV export failed: ${e.message}`);
    }
  }

  async function exportXLSX() {
    if (!sdActiveTableId) return;
    toggleExportMenu(true);
    if (await saveExportToDownloads('xlsx')) return;
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/export-xlsx`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const t = sdTables.find((x) => x.id === sdActiveTableId);
      downloadBlob(await resp.blob(), `${t ? t.name : 'export'}.xlsx`);
      toast('Excel exported');
    } catch (e) {
      console.error('XLSX export failed:', e);
      toast(`Excel export failed: ${e.message}`);
    }
  }

  async function exportPDF() {
    if (!sdActiveTableId) return;
    toggleExportMenu(true);
    if (await saveExportToDownloads('pdf')) return;
    const t = sdTables.find((x) => x.id === sdActiveTableId);
    const tableName = t ? t.name : 'Ledger Export';
    const headers = sdColumns.map((c) => c.name);
    const summaryMetrics = { 'Total Rows': String(sdRows.length) };
    sdColumns.forEach((col, i) => {
      if (isNumericCol(col)) {
        const sum = sdRows.reduce((acc, r) => {
          const n = parseNumeric(r[i]);
          return acc + (Number.isNaN(n) ? 0 : n);
        }, 0);
        summaryMetrics[`Total ${col.name}`] = sum.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      }
    });

    try {
      const resp = await fetch(`${getSdApi()}/export-pdf`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: tableName,
          subtitle: `Sovereign Data Export · ${sdRows.length} rows`,
          table_headers: headers,
          table_data: sdRows,
          summary_metrics: summaryMetrics,
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      downloadBlob(await resp.blob(), `${tableName}.pdf`);
      toast('PDF exported');
    } catch (e) {
      console.error('PDF export failed:', e);
      toast(`PDF export failed: ${e.message}`);
    }
  }

  // Ask Ledger Drawer (@ledger via /api/chat/stream + /api/tools/confirm|cancel)
  function renderAskMessage(el, rawText) {
    if (!el) return;
    const log = $('#sd-asklog');
    if (typeof window.marked === 'undefined' || typeof window.DOMPurify === 'undefined') {
      el.textContent = rawText;
      if (log) log.scrollTop = log.scrollHeight;
      return;
    }

    const html = window.DOMPurify.sanitize(window.marked.parse(rawText || ''));
    el.innerHTML = html;

    // Convert wide markdown tables into scannable record cards for humans
    el.querySelectorAll('table').forEach((tbl) => {
      const headers = Array.from(tbl.querySelectorAll('thead th')).map((th) => th.textContent.trim());
      const bodyRows = Array.from(tbl.querySelectorAll('tbody tr')).map((tr) =>
        Array.from(tr.querySelectorAll('td')).map((td) => td.textContent.trim())
      );

      if (headers.length >= 4 && bodyRows.length > 0) {
        const cardsWrap = document.createElement('div');
        cardsWrap.className = 'sd-msg-cards';
        const statusCol = headers.findIndex((h) => /^(status|stage|priority)$/i.test(h));
        const MAX_INITIAL = 5;

        bodyRows.forEach((cells, idx) => {
          const card = document.createElement('div');
          card.className = 'sd-msg-card';
          if (idx >= MAX_INITIAL) card.style.display = 'none';

          const head = document.createElement('div');
          head.className = 'sd-msg-card-head';
          const title = document.createElement('div');
          title.className = 'sd-msg-card-title';
          title.textContent = cells[0] || `Row ${idx + 1}`;
          head.append(title);

          if (statusCol >= 0 && cells[statusCol]) {
            const badge = document.createElement('span');
            badge.className = 'sd-msg-card-badge';
            const cls = statusClass(cells[statusCol]);
            const st = document.createElement('span');
            st.className = cls ? `sd-st ${cls}` : 'sd-st';
            st.textContent = cells[statusCol];
            badge.append(st);
            head.append(badge);
          }

          const dl = document.createElement('dl');
          headers.forEach((h, i) => {
            if (i === 0 || i === statusCol || !cells[i]) return;
            const dt = document.createElement('dt');
            dt.textContent = h;
            const dd = document.createElement('dd');
            dd.textContent = cells[i];
            dl.append(dt, dd);
          });

          card.append(head);
          if (dl.children.length > 0) card.append(dl);
          cardsWrap.append(card);
        });

        if (bodyRows.length > MAX_INITIAL) {
          const moreBtn = document.createElement('button');
          moreBtn.className = 'sd-btn sd-msg-more';
          moreBtn.textContent = `Show all ${bodyRows.length} rows`;
          moreBtn.addEventListener('click', () => {
            cardsWrap.querySelectorAll('.sd-msg-card').forEach((c) => { c.style.display = ''; });
            moreBtn.remove();
          });
          cardsWrap.append(moreBtn);
        }

        tbl.replaceWith(cardsWrap);
      } else {
        const wrap = document.createElement('div');
        wrap.className = 'sd-msg-table-wrap';
        tbl.parentNode.insertBefore(wrap, tbl);
        wrap.append(tbl);
      }
    });

    if (log) log.scrollTop = log.scrollHeight;
  }
  function appendAskMsg(text, isMe = false) {
    const log = $('#sd-asklog');
    if (!log) return null;
    const div = document.createElement('div');
    div.className = isMe ? 'sd-msg me' : 'sd-msg';
    div.textContent = text;
    log.append(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  function appendAskConfirm(payload) {
    const log = $('#sd-asklog');
    if (!log) return;
    const sheet = document.createElement('article');
    sheet.className = 'ledger-sheet';

    const bar = document.createElement('div');
    bar.className = 'ledger-sheet-bar';
    const kicker = document.createElement('span');
    kicker.className = 'ledger-kicker';
    const code = document.createElement('code');
    code.textContent = '@ledger';
    const dot = document.createElement('span');
    dot.className = 'ledger-dot is-coral';
    const src = document.createElement('span');
    src.className = 'ledger-source';
    src.textContent = payload.destination || 'SovereignDB';
    kicker.append(code, dot, src);
    const tel = document.createElement('span');
    tel.className = 'ledger-telemetry';
    tel.textContent = 'write gate';
    bar.append(kicker, tel);

    const prose = document.createElement('div');
    prose.className = 'ledger-prose';
    prose.textContent = payload.summary || 'Review mutation before writing to SovereignDB.';

    const strip = document.createElement('div');
    strip.className = 'gate-strip';

    const head = document.createElement('div');
    head.className = 'gate-head';
    const title = document.createElement('span');
    title.className = 'gate-title';
    title.textContent = 'Human Gate · Write Approval';
    head.append(title);

    const diff = document.createElement('div');
    diff.className = 'gate-diff';
    const after = payload.diff_after || {};
    Object.entries(after).forEach(([k, v]) => {
      const row = document.createElement('div');
      row.className = 'gate-diff-row';
      const plus = document.createElement('span');
      plus.className = 'gate-plus';
      plus.textContent = '+';
      const key = document.createElement('span');
      key.textContent = k;
      const eq = document.createElement('span');
      eq.textContent = '=';
      eq.style.color = 'var(--sd-mute)';
      const val = document.createElement('span');
      const before = payload.diff_before && payload.diff_before[k] !== undefined ? `${payload.diff_before[k]} → ` : '';
      val.textContent = `${before}${v}`;
      row.append(plus, key, eq, val);
      diff.append(row);
    });

    const grp = document.createElement('div');
    grp.className = 'gate-actions';
    const applyBtn = document.createElement('button');
    applyBtn.className = 'sd-btn primary';
    applyBtn.textContent = 'Approve & Write';
    const cancelBtn = document.createElement('button');
    cancelBtn.className = 'sd-btn';
    cancelBtn.textContent = 'Dismiss';

    applyBtn.addEventListener('click', async () => {
      applyBtn.disabled = true;
      cancelBtn.disabled = true;
      try {
        const resp = await fetch(`${getApiBase()}/api/tools/confirm`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ confirm_id: payload.confirm_id }),
        });
        if (resp.ok) {
          strip.classList.add('is-committed');
          dot.classList.remove('is-coral');
          title.textContent = 'Committed to SovereignDB';
          grp.remove();
          toast('Change applied');
          await loadTableList();
          if (sdActiveTableId) await loadTableData(sdActiveTableId);
        } else {
          const err = await resp.json().catch(() => ({}));
          applyBtn.textContent = err.detail || `Error ${resp.status}`;
        }
      } catch (e) {
        applyBtn.textContent = 'Failed';
      }
    });

    cancelBtn.addEventListener('click', async () => {
      applyBtn.disabled = true;
      cancelBtn.disabled = true;
      try {
        await fetch(`${getApiBase()}/api/tools/cancel`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ confirm_id: payload.confirm_id }),
        });
        strip.classList.add('is-dismissed');
        dot.classList.remove('is-coral');
        title.textContent = 'Mutation dismissed';
        grp.remove();
      } catch (e) {
        cancelBtn.textContent = 'Error';
      }
    });

    grp.append(applyBtn, cancelBtn);
    strip.append(head, diff, grp);
    sheet.append(bar, prose, strip);
    log.append(sheet);
    log.scrollTop = log.scrollHeight;
  }

  function highlightSqlInto(preEl, sql) {
    const tokenRe = /('[^']*')|(\b(?:SELECT|FROM|WHERE|AND|OR|AS|GROUP BY|ORDER BY|DESC|ASC|LIMIT|JOIN|LEFT|INNER|ON|HAVING|DISTINCT|CASE|WHEN|THEN|ELSE|END|IS|NOT|NULL|IN|LIKE)\b)|(\b(?:SUM|COUNT|AVG|MIN|MAX|COALESCE|ROUND)\b)|(\b\d+(?:\.\d+)?\b)/gi;
    let last = 0;
    let m;
    while ((m = tokenRe.exec(sql)) !== null) {
      if (m.index > last) preEl.append(document.createTextNode(sql.slice(last, m.index)));
      const span = document.createElement('span');
      span.className = m[1] ? 'sql-str' : m[2] ? 'sql-kw' : m[3] ? 'sql-fn' : 'sql-num';
      span.textContent = m[0];
      preEl.append(span);
      last = tokenRe.lastIndex;
    }
    if (last < sql.length) preEl.append(document.createTextNode(sql.slice(last)));
  }

  function renderLedgerSheet(el, nlData) {
    if (!el) return;
    const cols = Array.isArray(nlData.columns) ? nlData.columns : [];
    const rows = Array.isArray(nlData.rows) ? nlData.rows : [];
    const sql = (nlData.sql || '').trim();
    const viewMatch = sql.match(/\bFROM\s+([a-zA-Z0-9_]+)/i);
    const activeTbl = sdTables.find((t) => t.id === sdActiveTableId);
    const sourceName = (viewMatch && viewMatch[1]) || (activeTbl && activeTbl.name) || 'Ledger';
    const ms = nlData.execution_ms ?? 0;

    el.className = 'ledger-sheet';
    el.textContent = '';

    // Header bar
    const bar = document.createElement('div');
    bar.className = 'ledger-sheet-bar';
    const kicker = document.createElement('span');
    kicker.className = 'ledger-kicker';
    const tag = document.createElement('code');
    tag.textContent = '@ledger';
    const dot = document.createElement('span');
    dot.className = nlData.error ? 'ledger-dot is-coral' : 'ledger-dot';
    const src = document.createElement('span');
    src.className = 'ledger-source';
    src.textContent = sourceName;
    kicker.append(tag, dot, src);
    const tel = document.createElement('span');
    tel.className = 'ledger-telemetry';
    tel.textContent = `${rows.length} row${rows.length === 1 ? '' : 's'} · ${ms} ms`;
    bar.append(kicker, tel);
    el.append(bar);

    const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
    const fmtVal = (v) => (isNum(v) ? v.toLocaleString() : String(v ?? ''));
    const numCols = cols.filter((c) => rows.some((r) => isNum(r[c])));
    const barCol = numCols.length ? numCols[numCols.length - 1] : null;
    const maxBar = barCol ? Math.max(...rows.map((r) => (isNum(r[barCol]) ? Math.abs(r[barCol]) : 0)), 0) : 0;

    const bodyHost = document.createElement('div');
    el.append(bodyHost);

    const buildTable = () => {
      const wrap = document.createElement('div');
      wrap.className = 'ledger-table-wrap';
      const tbl = document.createElement('table');
      tbl.className = 'ledger-table';
      const thead = document.createElement('thead');
      const htr = document.createElement('tr');
      cols.forEach((c) => {
        const th = document.createElement('th');
        if (numCols.includes(c)) th.className = 'num';
        th.textContent = c;
        htr.append(th);
      });
      thead.append(htr);
      const tbody = document.createElement('tbody');
      rows.forEach((r) => {
        const tr = document.createElement('tr');
        cols.forEach((c, idx) => {
          const td = document.createElement('td');
          if (numCols.includes(c)) td.className = 'num';
          if (idx === 0 && !numCols.includes(c)) td.style.fontWeight = '500';
          if (c === barCol && maxBar > 0 && isNum(r[c]) && rows.length > 1) {
            const cell = document.createElement('div');
            cell.className = 'rev-cell';
            const valSpan = document.createElement('span');
            valSpan.textContent = fmtVal(r[c]);
            const track = document.createElement('div');
            track.className = 'rev-bar-track';
            const fill = document.createElement('div');
            fill.className = 'rev-bar-fill';
            fill.style.width = `${Math.round((Math.abs(r[c]) / maxBar) * 100)}%`;
            track.append(fill);
            cell.append(valSpan, track);
            td.append(cell);
          } else {
            td.textContent = fmtVal(r[c]);
          }
          tr.append(td);
        });
        tbody.append(tr);
      });
      tbl.append(thead, tbody);
      wrap.append(tbl);
      return wrap;
    };

    const buildKpi = () => {
      const band = document.createElement('div');
      band.className = 'kpi-band';
      const left = document.createElement('div');
      left.className = 'kpi-col';
      const lLbl = document.createElement('span');
      lLbl.className = 'kpi-label';
      lLbl.textContent = cols[0];
      const lVal = document.createElement('span');
      lVal.className = 'kpi-entity';
      lVal.textContent = fmtVal(rows[0][cols[0]]);
      left.append(lLbl, lVal);

      const right = document.createElement('div');
      right.className = 'kpi-col is-right';
      const rLbl = document.createElement('span');
      rLbl.className = 'kpi-label';
      rLbl.textContent = cols[1];
      const rVal = document.createElement('span');
      rVal.className = 'kpi-metric';
      rVal.textContent = fmtVal(rows[0][cols[1]]);
      right.append(rLbl, rVal);

      band.append(left, right);
      return band;
    };

    if (nlData.error) {
      const errDiv = document.createElement('div');
      errDiv.className = 'ledger-prose';
      errDiv.style.color = 'var(--sd-bad)';
      errDiv.textContent = nlData.error;
      bodyHost.append(errDiv);
    } else if (!cols.length || !rows.length) {
      const empty = document.createElement('div');
      empty.className = 'ledger-prose';
      empty.textContent = 'No matching rows found.';
      bodyHost.append(empty);
    } else if (rows.length === 1 && cols.length === 2) {
      let mode = 'card';
      const renderSingle = () => {
        bodyHost.textContent = '';
        bodyHost.append(mode === 'card' ? buildKpi() : buildTable());
        const sw = document.createElement('div');
        sw.className = 'view-switch-row';
        const hint = document.createElement('span');
        hint.className = 'view-switch-hint';
        hint.textContent = 'Single result';
        const seg = document.createElement('div');
        seg.className = 'mini-seg';
        ['card', 'table'].forEach((m) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = m === 'card' ? 'Card' : 'Table';
          if (mode === m) b.className = 'is-active';
          b.addEventListener('click', () => { mode = m; renderSingle(); });
          seg.append(b);
        });
        sw.append(hint, seg);
        bodyHost.append(sw);
      };
      renderSingle();
    } else {
      bodyHost.append(buildTable());
    }

    // Collapsible SQL & Actions rail
    if (sql) {
      const rail = document.createElement('div');
      rail.className = 'sql-rail';
      const row = document.createElement('div');
      row.className = 'sql-rail-row';

      const toggleBtn = document.createElement('button');
      toggleBtn.type = 'button';
      toggleBtn.className = 'sql-toggle-btn';
      toggleBtn.setAttribute('aria-expanded', 'false');
      const sqlTag = document.createElement('span');
      sqlTag.className = 'sql-tag';
      sqlTag.textContent = 'SQL';
      const caret = document.createElement('span');
      caret.className = 'sql-caret';
      caret.textContent = '▾';
      const preview = document.createElement('span');
      preview.className = 'sql-preview-text';
      preview.textContent = sql.replace(/\s+/g, ' ');
      toggleBtn.append(sqlTag, caret, preview);

      const actions = document.createElement('div');
      actions.className = 'sql-actions';
      const copySqlBtn = document.createElement('button');
      copySqlBtn.type = 'button';
      copySqlBtn.className = 'rail-action-btn';
      copySqlBtn.textContent = 'Copy SQL';
      copySqlBtn.addEventListener('click', () => {
        navigator.clipboard?.writeText(sql).then(() => toast('SQL copied')).catch(() => toast('Copy failed'));
      });
      actions.append(copySqlBtn);

      if (cols.length && rows.length) {
        const copyCsvBtn = document.createElement('button');
        copyCsvBtn.type = 'button';
        copyCsvBtn.className = 'rail-action-btn';
        copyCsvBtn.textContent = 'CSV';
        copyCsvBtn.addEventListener('click', () => {
          const escCsv = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
          const csv = [cols.map(escCsv).join(','), ...rows.map((r) => cols.map((c) => escCsv(r[c])).join(','))].join('\n');
          navigator.clipboard?.writeText(csv).then(() => toast('CSV copied')).catch(() => toast('Copy failed'));
        });
        actions.append(copyCsvBtn);
      }

      row.append(toggleBtn, actions);
      const codeWrap = document.createElement('div');
      codeWrap.className = 'sql-code-wrap';
      const pre = document.createElement('pre');
      pre.className = 'sql-code';
      highlightSqlInto(pre, sql);
      codeWrap.append(pre);

      toggleBtn.addEventListener('click', () => {
        const open = rail.classList.toggle('is-open');
        toggleBtn.setAttribute('aria-expanded', String(open));
      });

      rail.append(row, codeWrap);
      el.append(rail);
    }

    const log = $('#sd-asklog');
    if (log) log.scrollTop = log.scrollHeight;
  }

  async function sendAskLedger() {
    const input = $('#sd-askin');
    if (!input) return;
    const raw = input.value.trim();
    if (!raw) return;
    input.value = '';
    appendAskMsg(raw, true);

    const isBuilderIntent =
      typeof window.FinchBuilder !== 'undefined' &&
      (/^(?:\/build\b|(?:build|create|set\s*up|setup|generate|design|make)\s+(?:(?:a|an|me|the|my)\s+)?)/i.test(raw)) &&
      !/^add\s+\S+\s+\w+=/i.test(raw);

    if (isBuilderIntent) {
      const cleanPrompt = raw.replace(/^\/build\s*/i, '').trim() || raw;
      window.FinchBuilder.start({
        target: 'ledger',
        prompt: cleanPrompt,
        activeId: sdActiveTableId || null,
        containerEl: $('#sd-asklog'),
        onStepDone: async (evt) => {
          await loadTableList();
          if (evt && evt.table_id) {
            await loadTableData(evt.table_id);
          }
        },
        onComplete: async (evt) => {
          await loadTableList();
          if (evt && evt.active_table_id) {
            await loadTableData(evt.active_table_id);
          }
        },
        onUndo: async () => {
          await loadTableList();
          toast('Reverted Ledger build');
        },
        onFollowUp: (text) => {
          if (/export.*download/i.test(text)) {
            const expBtn = document.querySelector('[data-action="export-save"], [data-action="export"]');
            if (expBtn) expBtn.click();
            return;
          }
          if (/chart/i.test(text)) {
            const chartBtn = document.querySelector('[data-action="chart"]');
            if (chartBtn) { chartBtn.click(); return; }
          }
          const inp = $('#sd-askin');
          if (inp) {
            inp.value = `/build ${text}`;
            sendAskLedger();
          }
        },
      });
      return;
    }

    const stripped = raw.replace(/^@ledger\s*/i, '').trim();
    const isExplicitLedgerCmd = !stripped || /^(?:tables\b|add\s+|select\b|with\b)/i.test(stripped);
    const finalQuery = raw.toLowerCase().startsWith('@ledger') ? raw : `@ledger ${raw}`;

    const replyEl = appendAskMsg('Thinking…', false);
    if (replyEl && typeof window.createPixelThinkEl === 'function') {
      replyEl.textContent = '';
      replyEl.appendChild(window.createPixelThinkEl('Thinking…').wrap);
    }
    let fullText = '';

    try {
      const apiBase = getApiBase();
      if (!isExplicitLedgerCmd) {
        const nlResp = await fetch(`${getSdApi()}/nl2sql`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: stripped, table_id: sdActiveTableId || null }),
        });
        if (nlResp.ok) {
          const nlData = await nlResp.json();
          if (nlData.status === 'success') {
            renderLedgerSheet(replyEl, nlData);
            return;
          }
          renderLedgerSheet(replyEl, {
            columns: [],
            rows: [],
            sql: nlData.sql || '',
            execution_ms: 0,
            error: nlData.error || 'Could not run SQL query against Ledger.',
          });
          return;
        }
        throw new Error(`HTTP ${nlResp.status}`);
      }

      let resp = await fetch(`${apiBase}/api/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Brenda-Origin': 'user_direct',
        },
        body: JSON.stringify({
          message: finalQuery,
          session_id: sdAskSessionId || 'ledger',
          model_tier: 'auto',
        }),
      });
      if (resp.status === 405) {
        const params = new URLSearchParams({ message: finalQuery, session_id: sdAskSessionId || 'ledger' });
        resp = await fetch(`${apiBase}/api/chat/stream?${params.toString()}`);
      }
      if (!resp.ok || !resp.body) {
        const errText = await resp.text().catch(() => '');
        throw new Error(errText || `HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop() || '';
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const payloadStr = line.slice(6).trim();
          if (payloadStr === '[DONE]') continue;
          try {
            const data = JSON.parse(payloadStr);
            if (data.session_id) sdAskSessionId = data.session_id;
            if (data.type === 'tool_confirm' && (data.proposal || data.confirm_id)) {
              appendAskConfirm(data.proposal || data);
            } else if (data.token) {
              fullText += data.token;
              if (replyEl) renderAskMessage(replyEl, fullText);
            }
          } catch (_) {
            // ignore non-JSON telemetry comments
          }
        }
      }
      if (replyEl && !fullText) replyEl.textContent = 'Done.';
      else if (replyEl) renderAskMessage(replyEl, fullText);
    } catch (e) {
      console.error('Ask Ledger failed:', e);
      if (replyEl) replyEl.textContent = `Error: ${e.message}`;
    }
  }

  // Toolbar Helpers (Menus, Zoom, Formatting, Find & Replace, Filter, AI Tools)
  function closeAllDropdowns(exceptId = null) {
    const root = $('#sovereign-data');
    if (!root) return;
    root.querySelectorAll('.sd-dropdown-menu.open').forEach((m) => {
      if (m.id !== exceptId) m.classList.remove('open');
    });
  }

  function toggleMenu(menuId) {
    const m = document.getElementById(menuId);
    if (!m) return;
    const willOpen = !m.classList.contains('open');
    closeAllDropdowns(willOpen ? menuId : null);
    m.classList.toggle('open', willOpen);
  }

  function setZoom(pct) {
    sdZoom = Number(pct) || 100;
    const sheet = $('#sd-sheet');
    const btn = $('#sd-zoom-btn');
    if (sheet) sheet.setAttribute('data-zoom', String(sdZoom));
    if (btn) btn.textContent = `${sdZoom}% ▾`;
    closeAllDropdowns();
  }

  async function updateColFormat(patchFn) {
    if (!sdActiveTableId || !sdColumns[sdSel.c]) return;
    const col = sdColumns[sdSel.c];
    const fmt = { ...(col.format || {}) };
    patchFn(fmt);
    col.format = fmt;
    const newColType = fmt.type && fmt.type !== 'auto' && fmt.type !== 'text' ? 'numeric' : (fmt.type === 'text' ? 'text' : col.col_type);
    col.col_type = newColType;
    renderGrid();
    try {
      await fetch(`${getSdApi()}/columns/${col.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ col_type: newColType, format: fmt }),
      });
    } catch (e) {
      console.error('Column format save failed:', e);
    }
    closeAllDropdowns();
  }

  async function updateCellStyle(mutatorFn) {
    if (!sdActiveTableId || sdRows.length === 0 || !sdColumns[sdSel.c]) return;
    const r = sdSel.r;
    const c = sdSel.c;
    const rid = sdRowIds[r];
    const cid = sdColumns[c].id;
    if (!rid || !cid) return;

    const rKey = String(rid);
    const cKey = String(cid);
    if (!sdCellStyles[rKey]) sdCellStyles[rKey] = {};
    const st = { ...(sdCellStyles[rKey][cKey] || {}) };
    mutatorFn(st);
    sdCellStyles[rKey][cKey] = st;

    const oldTd = cellEl(r, c);
    if (oldTd) oldTd.replaceWith(makeCell(r, c));
    paintSelection();
    closeAllDropdowns();

    try {
      await fetch(`${getSdApi()}/cell`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ row_id: rid, col_id: cid, style: st }),
      });
    } catch (e) {
      console.error('Cell style save failed:', e);
    }
  }

  function toggleWrap() {
    sdWrap = !sdWrap;
    const btn = $('#sd-btn-wrap');
    if (btn) btn.classList.toggle('active', sdWrap);
    renderGrid();
  }

  async function findReplaceAll() {
    if (!sdActiveTableId) return;
    const findVal = ($('#sd-find-input') && $('#sd-find-input').value) || '';
    const repVal = ($('#sd-replace-input') && $('#sd-replace-input').value) || '';
    if (!findVal) { toast('Enter text to find'); return; }
    try {
      const resp = await fetch(`${getSdApi()}/find-replace`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ table_id: sdActiveTableId, find: findVal, replace: repVal }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
      toast(`Replaced ${data.replaced || 0} occurrence(s)`);
      if (data.replaced > 0) await loadTableData(sdActiveTableId);
    } catch (e) {
      console.error('Replace failed:', e);
      toast(`Replace failed: ${e.message}`);
    }
  }

  function populateFilterColumns() {
    const sel = $('#sd-filter-col');
    if (!sel) return;
    sel.replaceChildren();
    sdColumns.forEach((c) => {
      const opt = document.createElement('option');
      opt.value = c.name;
      opt.textContent = c.name;
      sel.append(opt);
    });
  }

  function toggleFilterBar(forceOpen = null) {
    const bar = $('#sd-filterbar');
    const btn = $('#sd-btn-filter');
    if (!bar) return;
    const open = forceOpen !== null ? forceOpen : !bar.classList.contains('open');
    bar.classList.toggle('open', open);
    if (btn) btn.classList.toggle('active', open);
    if (open) populateFilterColumns();
  }

  async function applyFilter() {
    if (!sdActiveTableId) return;
    const col = $('#sd-filter-col') && $('#sd-filter-col').value;
    const op = $('#sd-filter-op') && $('#sd-filter-op').value;
    const val = ($('#sd-filter-val') && $('#sd-filter-val').value.trim()) || '';
    if (!col) return;
    if (op !== 'empty' && op !== 'notempty' && !val) {
      await loadTableData(sdActiveTableId);
      return;
    }
    try {
      const resp = await fetch(`${getSdApi()}/filter`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ table_id: sdActiveTableId, filters: [{ column: col, op, value: val }] }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
      sdColumns = data.columns || sdColumns;
      sdRowIds = data.row_ids || [];
      sdRows = data.data || [];
      renderGrid();
      if (window.sdAppView) window.sdAppView.refresh();
      toast(`Filtered: ${sdRows.length} row(s)`);
    } catch (e) {
      console.error('Filter failed:', e);
      toast(`Filter failed: ${e.message}`);
    }
  }

  async function clearFilter() {
    const valIn = $('#sd-filter-val');
    if (valIn) valIn.value = '';
    toggleFilterBar(false);
    if (sdActiveTableId) await loadTableData(sdActiveTableId);
    toast('Filter cleared');
  }

  async function runBantScore() {
    if (!sdActiveTableId) return;
    closeAllDropdowns();
    toast('Scoring leads (BANT)…');
    try {
      const resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/bant-score`, { method: 'POST' });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
      await loadTableData(sdActiveTableId);
      toast(`Scored ${data.scored_count || 0} row(s)`);
    } catch (e) {
      console.error('BANT score failed:', e);
      toast(`BANT score failed: ${e.message}`);
    }
  }

  function toggleSysTables() {
    sdShowSysTables = !sdShowSysTables;
    const btn = $('#sd-sys-tables-toggle');
    if (btn) btn.textContent = sdShowSysTables ? 'Hide system tables' : 'Show system tables';
    renderTablesRail();
    closeAllDropdowns();
  }

  // Event Delegation
  function applySdTheme(root, theme) {
    if (theme === 'light' || theme === 'dark') {
      root.setAttribute('data-sd-theme', theme);
    } else {
      root.removeAttribute('data-sd-theme');
    }
    const btn = $('#sd-theme-toggle');
    if (btn) {
      const isDark = theme === 'dark' || (!theme && (document.documentElement.classList.contains('dark') || document.body.classList.contains('dark-mode') || (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches && !document.documentElement.classList.contains('light') && !document.body.classList.contains('light-mode'))));
      btn.innerHTML = isDark ? '<i class="ph ph-sun" aria-hidden="true"></i> Light' : '<i class="ph ph-moon" aria-hidden="true"></i> Dark';
    }
  }

  function bindEvents() {
    const importFileInput = $('#sd-import-sheet-file');
    if (importFileInput) {
      importFileInput.addEventListener('change', async (e) => {
        const file = e.target.files && e.target.files[0];
        e.target.value = '';
        if (!file || !window.LedgerImport) return;
        const btn = $('#sd-import-sheet-btn');
        await window.LedgerImport.openSheetImportFlow(file, {
          triggerBtn: btn,
          onSuccess: async (res) => {
            await loadTableList();
            if (res.table_id) await openTableSheet(res.table_id);
            const colCount = Array.isArray(res.columns) ? res.columns.length : 0;
            if (res.row_count === 0) {
              toast(`Imported header-only sheet (${colCount} cols, 0 rows)`);
            } else {
              toast(`Imported ${res.row_count} rows × ${colCount} cols`);
            }
          },
          onError: (msg) => toast(msg),
        });
      });
    }
    const root = $('#sovereign-data');
    if (!root) return;
    applySdTheme(root, localStorage.getItem('sd_theme'));

    root.addEventListener('click', (e) => {
      if (!e.target.closest('.sd-dropdown')) closeAllDropdowns();
      if (!e.target.closest('#sd-col-menu')) closeColMenu();

      const actionEl = e.target.closest('[data-action]');
      if (actionEl) {
        const act = actionEl.dataset.action;
        if (act === 'open-table') openTableSheet(Number(actionEl.dataset.tableId));
        else if (act === 'toggle-sd-theme') {
          const cur = root.getAttribute('data-sd-theme');
          const isDarkNow = cur === 'dark' || (!cur && (document.documentElement.classList.contains('dark') || document.body.classList.contains('dark-mode') || (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches && !document.documentElement.classList.contains('light') && !document.body.classList.contains('light-mode'))));
          const next = isDarkNow ? 'light' : 'dark';
          localStorage.setItem('sd_theme', next);
          applySdTheme(root, next);
        }
        else if (act === 'set-view-mode') window.sdAppView && window.sdAppView.setViewMode(actionEl.dataset.mode);
        else if (act === 'toggle-project') {
          const pid = actionEl.dataset.projectId;
          if (sdCollapsedProjects.has(pid)) sdCollapsedProjects.delete(pid);
          else sdCollapsedProjects.add(pid);
          renderTablesRail();
        } else if (act === 'delete-project') {
          const pid = actionEl.dataset.projectId;
          fetch(`${getSdApi()}/projects/${pid}`, { method: 'DELETE' })
            .then(() => loadTableList())
            .then(() => toast('Project deleted'))
            .catch(() => toast('Failed to delete project'));
        } else if (act === 'open-subsection') {
          const tid = Number(actionEl.dataset.tableId);
          const rIdx = Number(actionEl.dataset.rowIdx || 0);
          const jump = () => {
            const targetRow = Math.min(rIdx + 1, Math.max(0, sdRows.length - 1));
            if (typeof selectCell === 'function') selectCell(targetRow, 0);
            const td = document.querySelector(`#sd-sheet tbody tr:nth-child(${targetRow + 1})`);
            if (td) td.scrollIntoView({ behavior: 'smooth', block: 'center' });
          };
          if (sdActiveTableId !== tid) {
            openTableSheet(tid).then(jump);
          } else {
            jump();
          }
        }
        else if (act === 'new-table') createNewTable();
        else if (act === 'sync-all') syncAllToBrain();
        else if (act === 'add-row') addRow();
        else if (act === 'add-col') sdOpenAddColModal();
        else if (act === 'del-row') deleteSelectedRow();
        else if (act === 'del-table') deleteActiveTable();
        else if (act === 'sync') syncTableToBrain();
        else if (act === 'import-sheet') {
          const fileInput = $('#sd-import-sheet-file');
          if (fileInput) fileInput.click();
        }
        else if (act === 'toggle-export') toggleMenu('sd-export-menu');
        else if (act === 'toggle-menu') toggleMenu(actionEl.dataset.menu);
        else if (act === 'export-csv') exportCSV();
        else if (act === 'export-xlsx') exportXLSX();
        else if (act === 'export-pdf') exportPDF();
        else if (act === 'import-csv') { closeAllDropdowns(); sdImportCSV(); }
        else if (act === 'undo') sdUndo();
        else if (act === 'redo') sdRedo();
        else if (act === 'print') window.print();
        else if (act === 'set-zoom') setZoom(actionEl.dataset.zoom);
        else if (act === 'fmt-currency') updateColFormat((f) => { f.type = f.type === 'currency' ? 'auto' : 'currency'; });
        else if (act === 'fmt-percent') updateColFormat((f) => { f.type = f.type === 'percent' ? 'auto' : 'percent'; });
        else if (act === 'fmt-dec-less') updateColFormat((f) => { f.decimals = Math.max(0, (typeof f.decimals === 'number' ? f.decimals : 2) - 1); });
        else if (act === 'fmt-dec-more') updateColFormat((f) => { f.decimals = Math.min(6, (typeof f.decimals === 'number' ? f.decimals : 2) + 1); });
        else if (act === 'set-col-fmt') updateColFormat((f) => { f.type = actionEl.dataset.fmt || 'auto'; });
        else if (act === 'style-bold') updateCellStyle((s) => { s.bold = !s.bold; });
        else if (act === 'style-italic') updateCellStyle((s) => { s.italic = !s.italic; });
        else if (act === 'style-strike') updateCellStyle((s) => { s.strike = !s.strike; });
        else if (act === 'set-fg') updateCellStyle((s) => { if (actionEl.dataset.color) s.fg = actionEl.dataset.color; else delete s.fg; });
        else if (act === 'set-bg') updateCellStyle((s) => { if (actionEl.dataset.color) s.bg = actionEl.dataset.color; else delete s.bg; });
        else if (act === 'set-align') updateCellStyle((s) => { s.align = actionEl.dataset.align; });
        else if (act === 'toggle-wrap') toggleWrap();
        else if (act === 'toggle-find') toggleFindBar();
        else if (act === 'find-prev') stepFind(-1);
        else if (act === 'find-next') stepFind(1);
        else if (act === 'find-replace') findReplaceAll();
        else if (act === 'toggle-filter') toggleFilterBar();
        else if (act === 'apply-filter') applyFilter();
        else if (act === 'clear-filter') clearFilter();
        else if (act === 'fn-stats') { closeAllDropdowns(); showColumnStats(sdSel.c); }
        else if (act === 'fn-nl') {
          closeAllDropdowns();
          const app = $('#sd-app');
          const toggleBtn = $('#sd-ask-toggle');
          if (app && !app.classList.contains('ask-open')) {
            app.classList.add('ask-open');
            if (toggleBtn) toggleBtn.setAttribute('aria-pressed', 'true');
          }
          const askIn = $('#sd-askin');
          if (askIn) askIn.focus();
        } else if (act === 'fn-insert') {
          closeAllDropdowns();
          const bar = $('#sd-cellbar');
          if (bar) { bar.value = actionEl.dataset.fn || '=SUM('; bar.focus(); }
        } else if (act === 'tool-bant') runBantScore();
        else if (act === 'toggle-sys-tables') toggleSysTables();
        else if (act === 'chart') sdOpenChartModal();
        else if (act === 'col-sort-asc') { sortByColumn(sdColMenuIdx, 'asc'); closeColMenu(); }
        else if (act === 'col-sort-desc') { sortByColumn(sdColMenuIdx, 'desc'); closeColMenu(); }
        else if (act === 'col-rename') { const idx = sdColMenuIdx; closeColMenu(); sdOpenRenameColModal(idx); }
        else if (act === 'col-stats') { const idx = sdColMenuIdx; closeColMenu(); showColumnStats(idx); }
        else if (act === 'col-delete') { const idx = sdColMenuIdx; closeColMenu(); deleteColumnByIdx(idx); }
        else if (act === 'toggle-ask') {
          const app = $('#sd-app');
          const toggleBtn = $('#sd-ask-toggle');
          if (app) {
            const open = app.classList.toggle('ask-open');
            if (toggleBtn) toggleBtn.setAttribute('aria-pressed', String(open));
            if (open) {
              const askIn = $('#sd-askin');
              if (askIn) askIn.focus();
            }
          }
        } else if (act === 'ask-send') {
          sendAskLedger();
        }
        return;
      }

      const th = e.target.closest('thead th[data-c]');
      if (th) {
        sortByColumn(Number(th.dataset.c));
        return;
      }

      const rn = e.target.closest('th.rn[data-r]');
      if (rn) {
        const r = Number(rn.dataset.r);
        selectCell(r, 0);
        sdSelectedRowIdx = r;
        const tr = rn.closest('tr');
        if (tr) tr.classList.add('row-sel');
        return;
      }

      const td = e.target.closest('td[data-r]');
      if (td) {
        if (sdEditing) endEdit(true);
        selectCell(Number(td.dataset.r), Number(td.dataset.c));
      }
    });

    const tnameEl = $('#sd-tname');
    if (tnameEl) {
      tnameEl.addEventListener('dblclick', startTableRename);
    }

    const sheet = $('#sd-sheet');
    if (sheet) {
      sheet.addEventListener('contextmenu', (e) => {
        const th = e.target.closest('thead th[data-c]');
        if (th) {
          e.preventDefault();
          openColMenu(Number(th.dataset.c), e.clientX, e.clientY);
        }
      });

      sheet.addEventListener('dblclick', (e) => {
        if (e.target.closest('td[data-r]')) startEdit();
      });

      sheet.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
          e.preventDefault();
          sdUndo();
          return;
        }
        if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z'))) {
          e.preventDefault();
          sdRedo();
          return;
        }
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
          e.preventDefault();
          toggleFindBar(true);
          return;
        }

        if (sdEditing) {
          if (e.key === 'Enter') {
            e.preventDefault();
            endEdit(true);
            selectCell(sdSel.r + 1, sdSel.c);
          } else if (e.key === 'Tab') {
            e.preventDefault();
            endEdit(true);
            selectCell(sdSel.r, sdSel.c + 1);
          } else if (e.key === 'Escape') {
            endEdit(false);
          }
          return;
        }

        const k = e.key;
        if (k === 'ArrowDown') selectCell(sdSel.r + 1, sdSel.c);
        else if (k === 'ArrowUp') selectCell(sdSel.r - 1, sdSel.c);
        else if (k === 'ArrowLeft') selectCell(sdSel.r, sdSel.c - 1);
        else if (k === 'ArrowRight' || k === 'Tab') selectCell(sdSel.r, sdSel.c + 1);
        else if (k === 'Enter' || k === 'F2') startEdit();
        else if (k === 'Delete' || k === 'Backspace') commitCell(sdSel.r, sdSel.c, '');
        else if (k.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
          startEdit(k);
          e.preventDefault();
          return;
        } else {
          return;
        }
        e.preventDefault();
      });
    }

    const bar = $('#sd-cellbar');
    if (bar) {
      bar.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          commitCell(sdSel.r, sdSel.c, bar.value);
          if (sheet) sheet.focus();
        } else if (e.key === 'Escape') {
          bar.value = sdRows[sdSel.r] && sdRows[sdSel.r][sdSel.c] !== undefined ? sdRows[sdSel.r][sdSel.c] : '';
          if (sheet) sheet.focus();
        }
      });
    }

    const findIn = $('#sd-find-input');
    if (findIn) {
      findIn.addEventListener('input', () => runFind(false));
      findIn.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') stepFind(e.shiftKey ? -1 : 1);
        else if (e.key === 'Escape') toggleFindBar(false);
      });
    }

    const colNameIn = $('#sd-col-name-input');
    if (colNameIn) {
      colNameIn.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') sdSubmitColModal();
        else if (e.key === 'Escape') sdCloseColModal();
      });
    }

    const askIn = $('#sd-askin');
    if (askIn) {
      askIn.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') sendAskLedger();
      });
    }
  }

  // Modals (Create Table, Import CSV, Chart, Confirm)
  function createNewTable() {
    const overlay = $('#sd-create-modal-overlay');
    if (!overlay) return;
    const nameInput = $('#sd-new-table-name');
    if (nameInput) nameInput.value = '';
    document.querySelectorAll('.sd-tpl-card').forEach((c) => c.classList.remove('selected'));
    const blankCard = document.querySelector('.sd-tpl-card[data-tpl="blank"]');
    if (blankCard) blankCard.classList.add('selected');
    overlay.style.display = 'flex';
    requestAnimationFrame(() => overlay.classList.add('visible'));
    setTimeout(() => { if (nameInput) nameInput.focus(); }, 150);
  }

  function closeSdCreateModal() {
    const overlay = $('#sd-create-modal-overlay');
    if (!overlay) return;
    overlay.classList.remove('visible');
    setTimeout(() => { overlay.style.display = 'none'; }, 200);
  }

  function selectSdTemplate(id, el) {
    document.querySelectorAll('.sd-tpl-card').forEach((c) => c.classList.remove('selected'));
    if (el) el.classList.add('selected');
  }

  async function confirmCreateTable() {
    const nameInput = $('#sd-new-table-name');
    const name = nameInput ? nameInput.value.trim() : '';
    if (!name) {
      if (nameInput) {
        nameInput.style.borderColor = '#EF4444';
        nameInput.focus();
        setTimeout(() => { nameInput.style.borderColor = ''; }, 1500);
      }
      return;
    }
    const selectedCard = document.querySelector('.sd-tpl-card.selected');
    const tplId = selectedCard ? selectedCard.dataset.tpl : 'blank';
    const tpl = SD_TEMPLATES.find((t) => t.id === tplId);
    const btn = $('#sd-create-confirm-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'Creating…'; }
    try {
      const body = { name };
      if (tpl && tpl.columns) body.columns = tpl.columns;
      const resp = await fetch(`${getSdApi()}/tables`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await resp.json();
      if (data.table) {
        closeSdCreateModal();
        await loadTableList();
        await openTableSheet(data.table.id);
      }
    } catch (e) {
      console.error('Create table failed:', e);
      toast('Failed to create table');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Create'; }
    }
  }

  function sdImportCSV() {
    const overlay = $('#sd-import-modal-overlay');
    if (overlay) {
      overlay.style.display = 'flex';
      requestAnimationFrame(() => overlay.classList.add('visible'));
    }
  }

  function sdCloseImportModal() {
    const overlay = $('#sd-import-modal-overlay');
    if (!overlay) return;
    overlay.classList.remove('visible');
    setTimeout(() => { overlay.style.display = 'none'; }, 200);
  }

  function sdHandleCSVFile(input) {
    const file = input.files && input.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      const textarea = $('#sd-import-csv-text');
      if (textarea) textarea.value = e.target.result;
    };
    reader.readAsText(file);
  }

  async function sdConfirmImportCSV() {
    const textarea = $('#sd-import-csv-text');
    const csvText = textarea ? textarea.value.trim() : '';
    if (!csvText) { toast('Paste or upload CSV data'); return; }
    const mode = ($('#sd-import-mode') && $('#sd-import-mode').value) || 'current';
    const btn = $('#sd-import-confirm-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'Importing…'; }
    try {
      let resp;
      if (mode === 'new') {
        const name = ($('#sd-import-table-name') && $('#sd-import-table-name').value.trim()) || 'Imported Data';
        resp = await fetch(`${getSdApi()}/import-csv-new`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, csv_text: csvText }),
        });
      } else {
        resp = await fetch(`${getSdApi()}/tables/${sdActiveTableId}/import-csv`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ csv_text: csvText }),
        });
      }
      const data = await resp.json();
      toast(`Imported ${data.imported || 0} rows`);
      sdCloseImportModal();
      await loadTableList();
      if (data.table_id) await openTableSheet(data.table_id);
      else if (sdActiveTableId) await loadTableData(sdActiveTableId);
    } catch (e) {
      console.error('CSV import failed:', e);
      toast('CSV import failed');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Import'; }
    }
  }

  function sdOpenChartModal() {
    const overlay = $('#sd-chart-modal-overlay');
    if (overlay) {
      overlay.style.display = 'flex';
      requestAnimationFrame(() => overlay.classList.add('visible'));
    }
  }

  function sdCloseChartModal() {
    const overlay = $('#sd-chart-modal-overlay');
    if (!overlay) return;
    overlay.classList.remove('visible');
    setTimeout(() => { overlay.style.display = 'none'; }, 200);
  }

  async function sdGenerateChart() {
    if (!sdActiveTableId) return;
    const input = $('#sd-chart-prompt');
    const promptText = input ? input.value.trim() : '';
    if (!promptText) { toast('Describe the chart you want'); return; }
    const btn = $('#sd-chart-generate-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'Generating…'; }
    try {
      const resp = await fetch(`${getSdApi()}/chart`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ table_id: sdActiveTableId, request: promptText }),
      });
      const data = await resp.json();
      if (data.status === 'success' && data.config) {
        const box = $('#sd-chart-canvas-container');
        if (box) {
          box.style.height = '340px';
          box.style.display = 'block';
          const wrap = document.createElement('div');
          wrap.style.cssText = 'position:relative;width:100%;height:100%;';
          const canvas = document.createElement('canvas');
          canvas.id = 'sd-chart-canvas';
          wrap.append(canvas);
          box.replaceChildren(wrap);

          if (!window.Chart) {
            await new Promise((resolve) => {
              const s = document.createElement('script');
              s.src = 'chart.umd.min.js';
              s.onload = resolve;
              s.onerror = resolve;
              document.head.append(s);
            });
          }
          if (window._sdActiveChart) {
            try { window._sdActiveChart.destroy(); } catch (_) {}
          }
          if (window.Chart) {
            window._sdActiveChart = new window.Chart(canvas.getContext('2d'), data.config);
            toast('Chart generated');
          }
        }
      } else {
        toast('Chart generation failed');
      }
    } catch (e) {
      console.error('Chart generation failed:', e);
      toast('Chart generation failed');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Generate'; }
    }
  }

  function sdShowConfirm(title, message, onConfirm) {
    sdConfirmCallback = onConfirm;
    const overlay = $('#sd-confirm-overlay');
    if (!overlay) {
      if (window.confirm(`${title}\n${message}`)) onConfirm();
      return;
    }
    const titleEl = $('#sd-confirm-title');
    const msgEl = $('#sd-confirm-message');
    if (titleEl) titleEl.textContent = title;
    if (msgEl) msgEl.textContent = message;
    overlay.style.display = 'flex';
    requestAnimationFrame(() => overlay.classList.add('visible'));
  }

  function sdCloseConfirm() {
    const overlay = $('#sd-confirm-overlay');
    if (!overlay) return;
    overlay.classList.remove('visible');
    setTimeout(() => { overlay.style.display = 'none'; }, 200);
    sdConfirmCallback = null;
  }

  function sdDoConfirm() {
    const cb = sdConfirmCallback;
    sdCloseConfirm();
    if (cb) cb();
  }

  // Notification Badge
  function bumpLedgerNotification() {
    sdNewEntryCount++;
    updateLedgerBadge();
  }

  function updateLedgerBadge() {
    const badge = $('#ledger-notification-badge');
    if (!badge) return;
    if (sdNewEntryCount > 0) {
      badge.textContent = sdNewEntryCount > 99 ? '99+' : String(sdNewEntryCount);
      badge.style.display = 'flex';
    } else {
      badge.style.display = 'none';
    }
  }

  function clearLedgerNotifications() {
    sdNewEntryCount = 0;
    updateLedgerBadge();
  }

  // Aura Pipeline compatibility hook
  window.injectCRMOptreach = function (blocks) {
    const msg = `Subject: ${blocks.heading}\n\n${blocks.subheading ? blocks.subheading + '\n\n' : ''}${blocks.body_text}\n\n${blocks.call_to_action ? 'Action: ' + blocks.call_to_action : ''}`;
    if (sdActiveTableId && sdRows.length > 0) {
      const colIdx = sdColumns.findIndex((c) => /note|draft|message|email/i.test(c.name || ''));
      if (colIdx >= 0) {
        commitCell(sdSel.r, colIdx, msg);
        toast('Aura drafted message injected into cell');
        return;
      }
    }
    navigator.clipboard.writeText(msg).then(() => toast('Outreach message copied to clipboard'));
  };

  // Refresh when switching to the Ledger tab
  document.querySelectorAll('.nav-btn[data-tab="ledger"], .nav-btn[data-tab="sovereign"]').forEach((btn) => {
    btn.addEventListener('click', () => {
      loadTableList().then(() => {
        if (sdActiveTableId) loadTableData(sdActiveTableId);
      });
    });
  });

  // Refresh on window focus
  window.addEventListener('focus', () => {
    const tab = $('#sovereign-data');
    if (tab && tab.style.display !== 'none' && sdActiveTableId && !sdEditing) {
      loadTableData(sdActiveTableId);
    }
  });

  // Expose globals required by index.html, main.js, context-drawer.js
  window.initSovereignData = initSovereignData;
  window.loadTableList = loadTableList;
  window.openTableSheet = openTableSheet;
  window.clearLedgerNotifications = clearLedgerNotifications;
  window.createNewTable = createNewTable;
  window.closeSdCreateModal = closeSdCreateModal;
  window.selectSdTemplate = selectSdTemplate;
  window.confirmCreateTable = confirmCreateTable;
  window.sdCloseImportModal = sdCloseImportModal;
  window.sdHandleCSVFile = sdHandleCSVFile;
  window.sdConfirmImportCSV = sdConfirmImportCSV;
  window.sdCloseChartModal = sdCloseChartModal;
  window.sdGenerateChart = sdGenerateChart;
  window.sdCloseConfirm = sdCloseConfirm;
  window.sdDoConfirm = sdDoConfirm;
  window.sdBridge = {
    getSdApi,
    getTables: () => sdTables,
    getActiveTableId: () => sdActiveTableId,
    evalFormula,
    toast,
    syncCache: (tableId, rows) => {
      sdTableDataCache[tableId] = rows;
      if (Number(tableId) === Number(sdActiveTableId)) {
        sdRows = rows;
        renderGrid();
      }
    },
    onCellUpdated: (tableId, rowId, colId, val) => {
      if (Number(tableId) === Number(sdActiveTableId)) {
        const rIdx = sdRowIds.indexOf(rowId);
        const cIdx = sdColumns.findIndex((col) => col.id === colId);
        if (rIdx >= 0 && cIdx >= 0 && sdRows[rIdx]) {
          sdRows[rIdx][cIdx] = val;
          renderGrid();
        }
      }
    },
  };
  window.sdCloseColModal = sdCloseColModal;
  window.sdSubmitColModal = sdSubmitColModal;
})();

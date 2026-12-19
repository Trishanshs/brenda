/**
 * Sovereign Data / Ledger — Declarative App View (2-way bound Mini-Software)
 * Renders KPI cards, What-If controls, SVG charts, and subsection/status widgets
 * bound directly to Ledger tables and evalFormula().
 */
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);

  let sdViewMode = 'grid'; // 'app' | 'grid' | 'split'
  let activeProject = null;
  let projectTables = {}; // { [tableId]: { id, name, columns, row_ids, data, cell_styles } }
  const persistTimers = new Map();

  function bridge() {
    return window.sdBridge || null;
  }

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function colLettersToIdx(letters) {
    let col = 0;
    const up = String(letters || '').toUpperCase();
    for (let i = 0; i < up.length; i++) col = col * 26 + (up.charCodeAt(i) - 64);
    return col - 1;
  }

  function parseRef(refStr) {
    const raw = String(refStr || '').trim().replace(/^=/, '').trim();
    const xMatch = /^(?:'([^']+)'|"([^"]+)"|([A-Za-z0-9_ -]+))!([A-Z]+\d+)$/i.exec(raw);
    if (xMatch) {
      return {
        tableName: (xMatch[1] || xMatch[2] || xMatch[3] || '').trim(),
        coord: xMatch[4].toUpperCase(),
      };
    }
    const localMatch = /^([A-Z]+\d+)$/i.exec(raw);
    if (localMatch) {
      return { tableName: null, coord: localMatch[1].toUpperCase() };
    }
    return null;
  }

  function findTableByName(name) {
    const list = Object.values(projectTables);
    if (!name) {
      const b = bridge();
      const aid = b ? b.getActiveTableId() : null;
      return projectTables[aid] || list[0] || null;
    }
    const low = name.toLowerCase();
    return list.find((t) => (t.name || '').toLowerCase() === low) || list[0] || null;
  }

  function coordToRC(coord) {
    const m = /^([A-Z]+)(\d+)$/i.exec(coord || '');
    if (!m) return null;
    return { r: parseInt(m[2], 10) - 1, c: colLettersToIdx(m[1]) };
  }

  function evalRefValue(refStr) {
    const parsed = parseRef(refStr);
    const b = bridge();
    if (!parsed || !b) return '';
    const tbl = findTableByName(parsed.tableName);
    const rc = coordToRC(parsed.coord);
    if (!tbl || !rc || !tbl.data[rc.r]) return '';
    const raw = tbl.data[rc.r][rc.c];
    const s = raw === null || raw === undefined ? '' : String(raw);
    return s.startsWith('=') ? b.evalFormula(s, 0, tbl.data) : s;
  }

  function formatValue(val, fmtType) {
    if (val === '' || val === null || val === undefined) return '—';
    const num = Number(String(val).replace(/[$,%\s,]/g, ''));
    if (Number.isNaN(num)) return String(val);
    if (fmtType === 'currency') {
      return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(num);
    }
    if (fmtType === 'percent') {
      const pct = Math.abs(num) <= 1 ? num * 100 : num;
      return `${pct.toFixed(1)}%`;
    }
    if (fmtType === 'number') {
      return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(num);
    }
    return String(val);
  }

  function scheduleCellPersist(tableId, rowId, colId, val) {
    const key = `${rowId}:${colId}`;
    if (persistTimers.has(key)) clearTimeout(persistTimers.get(key));
    persistTimers.set(
      key,
      setTimeout(async () => {
        persistTimers.delete(key);
        const b = bridge();
        if (!b) return;
        try {
          await fetch(`${b.getSdApi()}/cell`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ row_id: rowId, col_id: colId, value: String(val) }),
          });
          b.onCellUpdated(tableId, rowId, colId, String(val));
        } catch (e) {
          console.error('App View cell persist failed:', e);
        }
      }, 160)
    );
  }

  function updateCellLocal(tbl, r, c, val) {
    if (!tbl || !tbl.data[r] || !tbl.columns[c]) return;
    tbl.data[r][c] = String(val);
    const b = bridge();
    if (b) b.syncCache(tbl.id, tbl.data);
    scheduleCellPersist(tbl.id, tbl.row_ids[r], tbl.columns[c].id, val);
  }

  function synthesizeFallbackLayout() {
    const tables = Object.values(projectTables);
    const kpis = [];
    const controls = [];
    const charts = [];
    const widgets = [];

    for (const tbl of tables) {
      const cols = tbl.columns || [];
      const rows = tbl.data || [];
      const styles = tbl.cell_styles || {};
      let hasSection = false;
      let hasStatus = cols.some((c) => /status|stage|priority|state/i.test(c.name || ''));

      for (let r = 0; r < rows.length; r++) {
        const rid = String(tbl.row_ids[r] || '');
        const rowSt = styles[rid] || {};
        for (let c = 0; c < cols.length; c++) {
          const val = String(rows[r][c] ?? '');
          const st = rowSt[String(cols[c].id)] || {};
          if (st.section) hasSection = true;
          const ref = `'${tbl.name}'!${String.fromCharCode(65 + (c % 26))}${r + 1}`;
          if (st.fg === '#60a5fa' && !val.startsWith('=') && controls.length < 6) {
            const n = Number(val);
            if (!Number.isNaN(n) && val.trim() !== '') {
              const label = c > 0 && rows[r][0] ? String(rows[r][0]) : cols[c].name;
              const max = Math.max(100, Math.ceil(Math.abs(n) * 3) || 100);
              controls.push({ label, ref, type: 'slider', min: 0, max, step: max > 500 ? 10 : 1 });
            }
          } else if (val.startsWith('=') && kpis.length < 4 && (st.bold || /total|sum|revenue|margin|profit|score/i.test(String(rows[r][0] || '')))) {
            const label = c > 0 && rows[r][0] ? String(rows[r][0]) : cols[c].name;
            kpis.push({ label, ref, format: 'number' });
          }
        }
      }

      const numCols = cols
        .map((c, idx) => ({ c, idx }))
        .filter(({ c, idx }) => idx > 0 && (c.col_type === 'numeric' || c.col_type === 'number' || rows.some((r) => !Number.isNaN(Number(r[idx])) && String(r[idx]).trim() !== '')));
      if (numCols.length && rows.length >= 2 && charts.length < 2) {
        charts.push({ title: tbl.name, type: 'bar', table: tbl.name, x_col: 0, y_cols: numCols.slice(0, 2).map((x) => x.idx) });
      }
      if (hasStatus || hasSection) {
        widgets.push({ title: tbl.name, table: tbl.name, kind: hasStatus ? 'status_table' : 'subsection_cards' });
      }
    }
    return { kpis, controls, charts, widgets };
  }

  function renderKpiBar(kpis) {
    const grid = el('div', 'sd-av-kpis');
    kpis.slice(0, 4).forEach((k) => {
      const card = el('div', 'sd-av-kpi');
      card.append(el('div', 'sd-av-kpi-label', k.label || 'Metric'));
      const valNode = el('div', 'sd-av-kpi-val', formatValue(evalRefValue(k.ref), k.format || 'auto'));
      valNode.dataset.kpiRef = k.ref || '';
      valNode.dataset.kpiFmt = k.format || 'auto';
      card.append(valNode);
      grid.append(card);
    });
    return grid;
  }

  function refreshLiveOutputs(root) {
    root.querySelectorAll('[data-kpi-ref]').forEach((node) => {
      node.textContent = formatValue(evalRefValue(node.dataset.kpiRef), node.dataset.kpiFmt);
    });
    const chartHosts = root.querySelectorAll('[data-chart-idx]');
    const layout = getEffectiveLayout();
    chartHosts.forEach((host) => {
      const idx = Number(host.dataset.chartIdx);
      const spec = (layout.charts || [])[idx];
      if (spec) {
        host.replaceChildren(buildChartSvg(spec));
      }
    });
  }

  function renderControlsPanel(controls, root) {
    const panel = el('section', 'sd-av-card sd-av-controls');
    panel.append(el('h3', 'sd-av-card-title', 'What-If Controls'));
    if (!controls.length) {
      panel.append(el('p', 'sd-av-empty', 'No editable input cells detected yet. Style input cells with blue text (#60a5fa) or define app_layout.controls.'));
      return panel;
    }

    const list = el('div', 'sd-av-ctrl-list');
    controls.forEach((ctrl) => {
      const parsed = parseRef(ctrl.ref);
      const tbl = parsed ? findTableByName(parsed.tableName) : null;
      const rc = parsed ? coordToRC(parsed.coord) : null;
      if (!tbl || !rc || !tbl.data[rc.r]) return;

      const curRaw = tbl.data[rc.r][rc.c];
      const item = el('div', 'sd-av-ctrl-item');
      const head = el('div', 'sd-av-ctrl-head');
      head.append(el('label', 'sd-av-ctrl-label', ctrl.label || parsed.coord));
      const readout = el('span', 'sd-av-ctrl-val', curRaw ?? '');
      head.append(readout);
      item.append(head);

      if (ctrl.type === 'toggle') {
        const chk = document.createElement('input');
        chk.type = 'checkbox';
        chk.className = 'sd-av-toggle';
        chk.checked = String(curRaw).toLowerCase() === 'true' || Number(curRaw) > 0;
        chk.addEventListener('change', () => {
          const next = chk.checked ? 1 : 0;
          readout.textContent = String(next);
          updateCellLocal(tbl, rc.r, rc.c, next);
          refreshLiveOutputs(root);
        });
        item.append(chk);
      } else {
        const num = Number(curRaw) || 0;
        const min = ctrl.min ?? 0;
        const max = ctrl.max ?? Math.max(100, Math.ceil(Math.abs(num) * 2) || 100);
        const step = ctrl.step ?? 1;
        const range = document.createElement('input');
        range.type = 'range';
        range.className = 'sd-av-slider';
        range.min = String(min);
        range.max = String(max);
        range.step = String(step);
        range.value = String(num);
        range.addEventListener('input', () => {
          readout.textContent = range.value;
          updateCellLocal(tbl, rc.r, rc.c, range.value);
          refreshLiveOutputs(root);
        });
        item.append(range);
      }
      list.append(item);
    });
    panel.append(list);
    return panel;
  }

  function buildChartSvg(spec) {
    const tbl = findTableByName(spec.table);
    if (!tbl || !tbl.data.length) return el('p', 'sd-av-empty', 'No chart data');
    const b = bridge();
    const xCol = spec.x_col ?? 0;
    const yCol = (spec.y_cols && spec.y_cols[0]) ?? 1;
    const points = [];
    for (let r = 0; r < Math.min(tbl.data.length, 12); r++) {
      const label = String(tbl.data[r][xCol] ?? '').trim();
      if (!label || /^(total|check)/i.test(label)) continue;
      let rawY = tbl.data[r][yCol];
      if (String(rawY || '').startsWith('=') && b) rawY = b.evalFormula(rawY, 0, tbl.data);
      const val = Number(String(rawY || '').replace(/[$,%\s,]/g, ''));
      if (!Number.isNaN(val)) points.push({ label: label.slice(0, 12), val });
    }
    if (!points.length) return el('p', 'sd-av-empty', 'No numeric series found');

    const w = 440, h = 190, padL = 38, padB = 28, padT = 14, padR = 12;
    const maxVal = Math.max(1, ...points.map((p) => Math.abs(p.val)));
    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.setAttribute('class', 'sd-av-svg');

    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const barW = Math.max(10, Math.floor(plotW / points.length) - 8);

    if (spec.type === 'line') {
      const coords = points.map((p, i) => {
        const x = padL + (points.length === 1 ? plotW / 2 : (i / (points.length - 1)) * plotW);
        const y = padT + plotH - (Math.max(0, p.val) / maxVal) * plotH;
        return { x, y, p };
      });
      const poly = document.createElementNS(svgNS, 'polyline');
      poly.setAttribute('fill', 'none');
      poly.setAttribute('stroke', 'var(--sd-accent)');
      poly.setAttribute('stroke-width', '2.5');
      poly.setAttribute('points', coords.map((c) => `${c.x},${c.y}`).join(' '));
      svg.append(poly);
      coords.forEach(({ x, y, p }) => {
        const dot = document.createElementNS(svgNS, 'circle');
        dot.setAttribute('cx', String(x));
        dot.setAttribute('cy', String(y));
        dot.setAttribute('r', '3.5');
        dot.setAttribute('fill', 'var(--sd-accent)');
        const title = document.createElementNS(svgNS, 'title');
        title.textContent = `${p.label}: ${p.val}`;
        dot.append(title);
        svg.append(dot);
      });
    } else {
      points.forEach((p, i) => {
        const x = padL + i * (plotW / points.length) + 4;
        const bh = (Math.max(0, p.val) / maxVal) * plotH;
        const y = padT + plotH - bh;
        const rect = document.createElementNS(svgNS, 'rect');
        rect.setAttribute('x', String(x));
        rect.setAttribute('y', String(y));
        rect.setAttribute('width', String(barW));
        rect.setAttribute('height', String(Math.max(2, bh)));
        rect.setAttribute('rx', '3');
        rect.setAttribute('fill', 'var(--sd-accent)');
        const title = document.createElementNS(svgNS, 'title');
        title.textContent = `${p.label}: ${p.val}`;
        rect.append(title);
        svg.append(rect);

        const lbl = document.createElementNS(svgNS, 'text');
        lbl.setAttribute('x', String(x + barW / 2));
        lbl.setAttribute('y', String(h - 8));
        lbl.setAttribute('text-anchor', 'middle');
        lbl.setAttribute('class', 'sd-av-svg-lbl');
        lbl.textContent = p.label.slice(0, 7);
        svg.append(lbl);
      });
    }
    return svg;
  }

  function renderWidget(w, root) {
    const tbl = findTableByName(w.table);
    const card = el('section', 'sd-av-card sd-av-widget');
    card.append(el('h3', 'sd-av-card-title', w.title || (tbl && tbl.name) || 'Table'));
    if (!tbl || !tbl.data.length) {
      card.append(el('p', 'sd-av-empty', 'No rows yet.'));
      return card;
    }

    const statusColIdx = tbl.columns.findIndex((c) => /status|stage|state|priority/i.test(c.name || ''));
    const statusCycle = ['Todo', 'In Progress', 'Done'];
    const wrap = el('div', 'sd-av-widget-rows');

    tbl.data.slice(0, 14).forEach((row, rIdx) => {
      const rid = String(tbl.row_ids[rIdx] || '');
      const rowSt = (tbl.cell_styles && tbl.cell_styles[rid]) || {};
      const firstSt = tbl.columns[0] ? rowSt[String(tbl.columns[0].id)] || {} : {};
      if (firstSt.section) {
        wrap.append(el('div', 'sd-av-sec-banner', row[0] || firstSt.section));
        return;
      }

      const rowEl = el('div', 'sd-av-wrow');
      const title = el('span', 'sd-av-wrow-title', row[0] || `Row ${rIdx + 1}`);
      rowEl.append(title);

      if (w.kind === 'status_table' && statusColIdx >= 0) {
        const curStatus = String(row[statusColIdx] || 'Todo');
        const pill = el('button', 'sd-av-pill', curStatus);
        pill.type = 'button';
        pill.addEventListener('click', () => {
          const idx = statusCycle.findIndex((s) => s.toLowerCase() === curStatus.toLowerCase());
          const next = statusCycle[(idx + 1) % statusCycle.length];
          pill.textContent = next;
          updateCellLocal(tbl, rIdx, statusColIdx, next);
          refreshLiveOutputs(root);
        });
        rowEl.append(pill);
      } else if (tbl.columns.length > 1) {
        const b = bridge();
        let v = row[1];
        if (String(v || '').startsWith('=') && b) v = b.evalFormula(v, 0, tbl.data);
        rowEl.append(el('span', 'sd-av-wrow-val', v ?? ''));
      }
      wrap.append(rowEl);
    });
    card.append(wrap);
    return card;
  }

  function getEffectiveLayout() {
    const raw = (activeProject && activeProject.app_layout) || {};
    const hasAny = (raw.kpis && raw.kpis.length) || (raw.controls && raw.controls.length) || (raw.charts && raw.charts.length) || (raw.widgets && raw.widgets.length);
    return hasAny ? raw : synthesizeFallbackLayout();
  }

  async function loadProjectData() {
    const b = bridge();
    if (!b) return;
    const allTables = b.getTables() || [];
    const activeTbl = allTables.find((t) => t.id === b.getActiveTableId()) || allTables[0];
    const pid = activeTbl ? activeTbl.project_id : null;

    try {
      const pResp = await fetch(`${b.getSdApi()}/projects`);
      const pData = await pResp.json();
      const projects = pData.projects || [];
      activeProject = (pid ? projects.find((p) => p.id === pid) : projects[0]) || { id: pid, name: activeTbl ? activeTbl.name : 'Ledger App', description: '', app_layout: {} };
    } catch {
      activeProject = { id: pid, name: activeTbl ? activeTbl.name : 'Ledger App', description: '', app_layout: {} };
    }

    const scopeTables = pid ? allTables.filter((t) => t.project_id === pid) : (activeTbl ? [activeTbl] : []);
    projectTables = {};
    await Promise.all(
      scopeTables.map(async (t) => {
        try {
          const resp = await fetch(`${b.getSdApi()}/tables/${t.id}/data`);
          const d = await resp.json();
          projectTables[t.id] = {
            id: t.id,
            name: t.name,
            columns: d.columns || [],
            row_ids: d.row_ids || [],
            data: d.data || [],
            cell_styles: d.cell_styles || {},
          };
          b.syncCache(t.id, d.data || []);
        } catch (e) {
          console.warn('Failed loading table for App View:', t.id, e);
        }
      })
    );
  }

  async function exportReportToDraft() {
    const b = bridge();
    if (!b) return;
    const layout = getEffectiveLayout();
    const lines = [`# ${activeProject ? activeProject.name : 'Ledger'} — Executive Report`, ''];
    if (activeProject && activeProject.description) lines.push(`> ${activeProject.description}`, '');

    if (layout.kpis && layout.kpis.length) {
      lines.push('## Key Metrics', '| Metric | Value |', '|---|---|');
      layout.kpis.forEach((k) => {
        lines.push(`| ${k.label} | ${formatValue(evalRefValue(k.ref), k.format || 'auto')} |`);
      });
      lines.push('');
    }

    Object.values(projectTables).forEach((tbl) => {
      lines.push(`## ${tbl.name}`);
      const headers = tbl.columns.map((c) => c.name || 'Col');
      lines.push(`| ${headers.join(' | ')} |`, `|${headers.map(() => '---').join('|')}|`);
      tbl.data.slice(0, 20).forEach((row) => {
        const vals = row.map((v) => {
          const s = String(v ?? '');
          return s.startsWith('=') ? b.evalFormula(s, 0, tbl.data) : s;
        });
        lines.push(`| ${vals.join(' | ')} |`);
      });
      lines.push('');
    });

    try {
      const resp = await fetch(`${b.getSdApi()}/docs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: `${activeProject ? activeProject.name : 'Ledger'} Report`,
          markdown: lines.join('\n'),
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      b.toast('Exported report to Draft!');
    } catch (e) {
      console.error('Export to Draft failed:', e);
      b.toast('Failed to export report to Draft');
    }
  }

  async function renderAppView() {
    const host = $('#sd-app-view');
    if (!host) return;
    host.replaceChildren(el('div', 'sd-av-loading', 'Loading App View…'));
    await loadProjectData();

    const layout = getEffectiveLayout();
    const wrap = el('div', 'sd-av-wrap');

    // Action Bar
    const header = el('div', 'sd-av-header');
    const titleBox = el('div', 'sd-av-titlebox');
    titleBox.append(el('h2', 'sd-av-title', (activeProject && activeProject.name) || 'Ledger App'));
    if (activeProject && activeProject.description) {
      titleBox.append(el('p', 'sd-av-subtitle', activeProject.description));
    }
    header.append(titleBox);

    const actions = el('div', 'sd-av-actions');
    const exportBtn = el('button', 'sd-btn primary', 'Export Report to Draft');
    exportBtn.type = 'button';
    exportBtn.addEventListener('click', exportReportToDraft);

    const aiBtn = el('button', 'sd-btn', 'Ask AI to Add Feature');
    aiBtn.type = 'button';
    aiBtn.addEventListener('click', () => {
      if (typeof window.openBuilderDrawer === 'function') {
        window.openBuilderDrawer('ledger');
      } else {
        const askBtn = $('#sd-ask-toggle');
        if (askBtn) askBtn.click();
      }
    });

    const refreshBtn = el('button', 'sd-btn ghost', '↻ Refresh');
    refreshBtn.type = 'button';
    refreshBtn.addEventListener('click', renderAppView);

    actions.append(exportBtn, aiBtn, refreshBtn);
    header.append(actions);
    wrap.append(header);

    // KPIs
    if (layout.kpis && layout.kpis.length) {
      wrap.append(renderKpiBar(layout.kpis));
    }

    // Main 2-column body: Controls + Charts/Widgets
    const body = el('div', 'sd-av-body');
    body.append(renderControlsPanel(layout.controls || [], wrap));

    const mainCol = el('div', 'sd-av-main');
    (layout.charts || []).forEach((ch, idx) => {
      const card = el('section', 'sd-av-card');
      card.append(el('h3', 'sd-av-card-title', ch.title || 'Chart'));
      const chartHost = el('div', 'sd-av-chart-host');
      chartHost.dataset.chartIdx = String(idx);
      chartHost.append(buildChartSvg(ch));
      card.append(chartHost);
      mainCol.append(card);
    });

    (layout.widgets || []).forEach((w) => {
      mainCol.append(renderWidget(w, wrap));
    });

    if (!mainCol.children.length) {
      const fallbackTbl = Object.values(projectTables)[0];
      if (fallbackTbl) mainCol.append(renderWidget({ title: fallbackTbl.name, table: fallbackTbl.name, kind: 'subsection_cards' }, wrap));
    }

    body.append(mainCol);
    wrap.append(body);
    host.replaceChildren(wrap);
  }

  function setViewMode(mode) {
    if (!['app', 'grid', 'split'].includes(mode)) return;
    sdViewMode = mode;
    const app = $('#sd-app');
    const av = $('#sd-app-view');
    const sheet = $('#sd-sheet');
    if (!app || !av || !sheet) return;

    app.classList.toggle('mode-app', mode === 'app');
    app.classList.toggle('mode-split', mode === 'split');
    av.hidden = mode === 'grid';
    sheet.hidden = mode === 'app';

    document.querySelectorAll('[data-action="set-view-mode"]').forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.dataset.mode === mode ? 'true' : 'false');
    });

    if (mode === 'app' || mode === 'split') {
      renderAppView();
    }
  }

  window.sdAppView = {
    setViewMode,
    getViewMode: () => sdViewMode,
    refresh: () => {
      if (sdViewMode === 'app' || sdViewMode === 'split') renderAppView();
    },
  };
})();

/**
 * Sovereign Data / Ledger — Auto-Synthesizing App View Dashboard
 * Renders Global Filters, KPIs, Time Trend, Aggregated Charts, Virtual Detail Table,
 * Collapsible What-If Scenarios, Column Role Overrides, and Filtered Exports.
 */
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const Q = () => window.sdAppQuery;
  const bridge = () => window.sdBridge || null;

  let sdViewMode = 'grid'; // 'app' | 'grid' | 'split'
  let activeTable = null; // { id, name, project_id, columns, row_ids, data, cell_styles }
  let activeLayout = {}; // persisted per-table app_layout
  let dataset = null;
  let queryResult = null;

  let filterState = {
    datePreset: 'all',
    startDate: '',
    endDate: '',
    dims: {}, // { [colIdx]: string[] }
    search: '',
  };

  let scenarioState = {
    priceDeltaPct: 0,
    volumeDeltaPct: 0,
    discountDeltaPct: 0,
    costDeltaPct: 0,
  };

  let uiState = {
    trendGranularity: 'auto',
    whatIfOpen: false,
    columnsOpen: false,
    sortColIdx: null,
    sortDir: 'desc',
    chartConfigs: [], // [{ dimIdx, measureIdx, agg, type }]
    detailColIdxs: null,
  };

  const persistTimers = new Map();

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function fmtMoney(n) {
    if (n === null || n === undefined || Number.isNaN(n)) return '—';
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: Math.abs(n) >= 100 ? 0 : 2,
    }).format(n);
  }

  function fmtNum(n, dec = 0) {
    if (n === null || n === undefined || Number.isNaN(n)) return '—';
    return new Intl.NumberFormat('en-US', { maximumFractionDigits: dec }).format(n);
  }

  function fmtPct(n) {
    if (n === null || n === undefined || Number.isNaN(n)) return '—';
    return `${(n * 100).toFixed(1)}%`;
  }

  function fmtDelta(cur, prev) {
    if (cur === null || prev === null || prev === 0 || Number.isNaN(cur) || Number.isNaN(prev)) {
      return { text: '—', cls: 'neutral' };
    }
    const pct = ((cur - prev) / Math.abs(prev)) * 100;
    const sign = pct > 0 ? '+' : '';
    return {
      text: `${sign}${pct.toFixed(1)}% vs prev`,
      cls: pct > 0.05 ? 'pos' : pct < -0.05 ? 'neg' : 'neutral',
    };
  }

  async function saveTableLayout(patch) {
    if (!activeTable || !bridge()) return;
    activeLayout = { ...activeLayout, ...patch };
    try {
      await fetch(`${bridge().getSdApi()}/tables/${activeTable.id}/app-layout`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ app_layout: activeLayout }),
      });
    } catch (e) {
      console.warn('Failed saving app_layout:', e);
    }
  }

  async function loadActiveTableData() {
    const b = bridge();
    if (!b) return false;
    const allTables = b.getTables() || [];
    const aid = b.getActiveTableId();
    const meta = allTables.find((t) => Number(t.id) === Number(aid)) || allTables[0];
    if (!meta) {
      activeTable = null;
      dataset = null;
      return false;
    }

    const [dataResp, layoutResp] = await Promise.all([
      fetch(`${b.getSdApi()}/tables/${meta.id}/data`).then((r) => r.json()),
      fetch(`${b.getSdApi()}/tables/${meta.id}/app-layout`).then((r) => r.json()).catch(() => ({ app_layout: {} })),
    ]);

    const tableChanged = !activeTable || Number(activeTable.id) !== Number(meta.id);
    activeTable = {
      id: meta.id,
      name: meta.name,
      project_id: meta.project_id,
      columns: dataResp.columns || [],
      row_ids: dataResp.row_ids || [],
      data: dataResp.data || [],
      cell_styles: dataResp.cell_styles || {},
    };
    activeLayout = layoutResp.app_layout || {};

    if (tableChanged) {
      filterState = { datePreset: 'all', startDate: '', endDate: '', dims: {}, search: '' };
      scenarioState = { priceDeltaPct: 0, volumeDeltaPct: 0, discountDeltaPct: 0, costDeltaPct: 0 };
      uiState.sortColIdx = null;
      uiState.chartConfigs = [];
      uiState.detailColIdxs = null;
    }

    dataset = Q().prepareDataset(activeTable.columns, activeTable.data, activeLayout.column_overrides || {});
    initDefaultChartConfigs();
    return true;
  }

  function initDefaultChartConfigs() {
    if (!dataset) return;
    if (uiState.chartConfigs.length) return;
    const dims = dataset.dimensions;
    const defaultMeasure = dataset.netRevCol ? dataset.netRevCol.idx : -1;

    // Prioritize Product, Region, Status if present, otherwise first 3 dimensions
    const pickDim = (rx, used) => dims.find((d) => !used.has(d.idx) && rx.test(d.name)) || null;
    const used = new Set();
    const chosen = [];
    const prod = pickDim(/product|item|sku|category|service/i, used);
    if (prod) { used.add(prod.idx); chosen.push({ dimIdx: prod.idx, measureIdx: defaultMeasure, agg: defaultMeasure >= 0 ? 'sum' : 'count', type: 'bar' }); }
    const reg = pickDim(/region|country|territory|market|city|location/i, used);
    if (reg) { used.add(reg.idx); chosen.push({ dimIdx: reg.idx, measureIdx: defaultMeasure, agg: defaultMeasure >= 0 ? 'sum' : 'count', type: 'bar' }); }
    const stat = pickDim(/status|state|stage/i, used);
    if (stat) { used.add(stat.idx); chosen.push({ dimIdx: stat.idx, measureIdx: -1, agg: 'count', type: 'donut' }); }

    for (const d of dims) {
      if (chosen.length >= 3) break;
      if (!used.has(d.idx)) {
        used.add(d.idx);
        chosen.push({ dimIdx: d.idx, measureIdx: defaultMeasure, agg: defaultMeasure >= 0 ? 'sum' : 'count', type: 'bar' });
      }
    }
    uiState.chartConfigs = chosen;
  }

  function runQuery() {
    if (!dataset) return;
    queryResult = Q().queryTable(dataset, filterState, scenarioState, {
      granularity: uiState.trendGranularity,
    });
  }

  function resetFilters() {
    filterState = { datePreset: 'all', startDate: '', endDate: '', dims: {}, search: '' };
    runQuery();
    renderDashboard();
  }

  function toggleDimFilter(colIdx, value) {
    const cur = filterState.dims[colIdx] ? [...filterState.dims[colIdx]] : [];
    const i = cur.indexOf(value);
    if (i >= 0) cur.splice(i, 1);
    else cur.push(value);
    if (cur.length) filterState.dims[colIdx] = cur;
    else delete filterState.dims[colIdx];
    runQuery();
    renderDashboard();
  }

  function renderHeader() {
    const header = el('div', 'sd-av-header');
    const titleBox = el('div', 'sd-av-titlebox');
    titleBox.append(el('h2', 'sd-av-title', activeTable ? activeTable.name : 'Ledger App'));
    const sub = `${fmtNum(queryResult ? queryResult.filtered.length : 0)} of ${fmtNum(activeTable ? activeTable.data.length : 0)} rows`;
    titleBox.append(el('p', 'sd-av-subtitle', sub));
    header.append(titleBox);

    const actions = el('div', 'sd-av-actions');

    const colsBtn = el('button', 'sd-btn', 'Columns');
    colsBtn.type = 'button';
    colsBtn.setAttribute('aria-pressed', String(uiState.columnsOpen));
    colsBtn.onclick = () => {
      uiState.columnsOpen = !uiState.columnsOpen;
      renderDashboard();
    };

    const whatIfBtn = el('button', 'sd-btn', 'What-If');
    whatIfBtn.type = 'button';
    whatIfBtn.setAttribute('aria-pressed', String(uiState.whatIfOpen));
    whatIfBtn.onclick = () => {
      uiState.whatIfOpen = !uiState.whatIfOpen;
      renderDashboard();
    };

    const exportCsvBtn = el('button', 'sd-btn', 'Export CSV');
    exportCsvBtn.type = 'button';
    exportCsvBtn.onclick = exportFilteredCSV;

    const exportDraftBtn = el('button', 'sd-btn primary', 'Export to Draft');
    exportDraftBtn.type = 'button';
    exportDraftBtn.onclick = exportReportToDraft;

    const refreshBtn = el('button', 'sd-btn ghost', '↻ Refresh');
    refreshBtn.type = 'button';
    refreshBtn.onclick = () => renderAppView();

    actions.append(colsBtn, whatIfBtn, exportCsvBtn, exportDraftBtn, refreshBtn);
    header.append(actions);
    return header;
  }

  function renderColumnsEditor() {
    if (!uiState.columnsOpen || !dataset) return null;
    const panel = el('section', 'sd-av-card sd-av-col-editor');
    const head = el('div', 'sd-av-card-head');
    head.append(el('h3', 'sd-av-card-title', 'Detected Column Types & Roles'));
    const closeBtn = el('button', 'sd-btn ghost', 'Done');
    closeBtn.type = 'button';
    closeBtn.onclick = () => { uiState.columnsOpen = false; renderDashboard(); };
    head.append(closeBtn);
    panel.append(head);

    const grid = el('div', 'sd-av-col-grid');
    const types = [
      ['identifier', 'Identifier (Label)'],
      ['date', 'Date (Time)'],
      ['currency', 'Currency (Sum)'],
      ['number', 'Number (Sum)'],
      ['rate', 'Rate / Unit (Avg)'],
      ['category', 'Category (Dimension)'],
      ['text', 'Text (Attribute)'],
    ];

    dataset.schema.forEach((col) => {
      const row = el('div', 'sd-av-col-row');
      row.append(el('span', 'sd-av-col-name', col.name));
      const sel = document.createElement('select');
      sel.setAttribute('aria-label', `Type for ${col.name}`);
      types.forEach(([val, lbl]) => {
        const opt = document.createElement('option');
        opt.value = val;
        opt.textContent = lbl;
        if (col.type === val) opt.selected = true;
        sel.append(opt);
      });
      sel.onchange = async () => {
        const overrides = { ...(activeLayout.column_overrides || {}), [col.name]: { type: sel.value } };
        await saveTableLayout({ column_overrides: overrides });
        dataset = Q().prepareDataset(activeTable.columns, activeTable.data, overrides);
        uiState.chartConfigs = [];
        initDefaultChartConfigs();
        runQuery();
        renderDashboard();
      };
      row.append(sel);
      grid.append(row);
    });
    panel.append(grid);
    return panel;
  }

  function renderFilterBar() {
    const bar = el('section', 'sd-av-filterbar');
    const topRow = el('div', 'sd-av-filter-row');

    if (dataset.dateCol) {
      const dateGroup = el('div', 'sd-av-date-presets');
      dateGroup.setAttribute('role', 'group');
      dateGroup.setAttribute('aria-label', 'Date range');
      const presets = [
        ['all', 'All'],
        ['30d', '30D'],
        ['month', 'Month'],
        ['quarter', 'Quarter'],
        ['ytd', 'YTD'],
        ['custom', 'Custom'],
      ];
      presets.forEach(([id, label]) => {
        const btn = el('button', 'sd-av-chip-btn', label);
        btn.type = 'button';
        btn.setAttribute('aria-pressed', String(filterState.datePreset === id));
        btn.onclick = () => {
          filterState.datePreset = id;
          runQuery();
          renderDashboard();
        };
        dateGroup.append(btn);
      });
      topRow.append(dateGroup);

      if (filterState.datePreset === 'custom') {
        const sIn = document.createElement('input');
        sIn.type = 'date';
        sIn.className = 'sd-av-date-in';
        sIn.setAttribute('aria-label', 'Start date');
        sIn.value = filterState.startDate;
        sIn.onchange = () => { filterState.startDate = sIn.value; runQuery(); renderDashboard(); };

        const eIn = document.createElement('input');
        eIn.type = 'date';
        eIn.className = 'sd-av-date-in';
        eIn.setAttribute('aria-label', 'End date');
        eIn.value = filterState.endDate;
        eIn.onchange = () => { filterState.endDate = eIn.value; runQuery(); renderDashboard(); };
        topRow.append(sIn, eIn);
      }
    }

    const searchIn = document.createElement('input');
    searchIn.type = 'search';
    searchIn.className = 'sd-av-search';
    searchIn.placeholder = 'Search rows…';
    searchIn.setAttribute('aria-label', 'Search rows');
    searchIn.value = filterState.search;
    searchIn.oninput = () => {
      filterState.search = searchIn.value;
      runQuery();
      renderDashboard({ preserveFocusId: 'sd-av-search' });
    };
    searchIn.id = 'sd-av-search';
    topRow.append(searchIn);
    bar.append(topRow);

    // Dimension multi-select dropdowns (shown when Custom is selected, or when table has no date column)
    const showDims = !dataset.dateCol || filterState.datePreset === 'custom';
    if (showDims && dataset.dimensions.length) {
      const dimRow = el('div', 'sd-av-filter-row');
      dataset.dimensions.slice(0, 5).forEach((dim) => {
        const wrap = el('div', 'sd-av-dim-dd');
        const selected = filterState.dims[dim.idx] || [];
        const btn = el('button', 'sd-av-dim-btn', selected.length ? `${dim.name} (${selected.length})` : dim.name);
        btn.type = 'button';
        btn.setAttribute('aria-expanded', 'false');

        const menu = el('div', 'sd-av-dim-menu');
        menu.hidden = true;
        const opts = dataset.dimOptions[dim.idx] || [];
        opts.forEach(({ val, count }) => {
          const lbl = el('label', 'sd-av-dim-opt');
          const chk = document.createElement('input');
          chk.type = 'checkbox';
          chk.checked = selected.includes(val);
          chk.onchange = () => toggleDimFilter(dim.idx, val);
          lbl.append(chk, el('span', '', val), el('small', '', String(count)));
          menu.append(lbl);
        });

        btn.onclick = (e) => {
          e.stopPropagation();
          const open = menu.hidden;
          document.querySelectorAll('.sd-av-dim-menu').forEach((m) => { m.hidden = true; });
          menu.hidden = !open;
          btn.setAttribute('aria-expanded', String(open));
        };
        wrap.append(btn, menu);
        dimRow.append(wrap);
      });
      bar.append(dimRow);
    }

    // Active chips
    const chips = [];
    if (filterState.datePreset !== 'all') {
      chips.push({ label: `Date: ${filterState.datePreset}`, onRemove: () => { filterState.datePreset = 'all'; runQuery(); renderDashboard(); } });
    }
    Object.entries(filterState.dims).forEach(([colIdxStr, vals]) => {
      const col = dataset.schema[Number(colIdxStr)];
      vals.forEach((v) => {
        chips.push({
          label: `${col ? col.name : 'Filter'}: ${v}`,
          onRemove: () => toggleDimFilter(Number(colIdxStr), v),
        });
      });
    });
    if (filterState.search.trim()) {
      chips.push({ label: `Search: "${filterState.search.trim()}"`, onRemove: () => { filterState.search = ''; runQuery(); renderDashboard(); } });
    }

    if (chips.length) {
      const chipRow = el('div', 'sd-av-chips');
      chips.forEach((c) => {
        const chip = el('button', 'sd-av-chip', `${c.label} ×`);
        chip.type = 'button';
        chip.onclick = c.onRemove;
        chipRow.append(chip);
      });
      const clearBtn = el('button', 'sd-av-chip-clear', 'Clear all');
      clearBtn.type = 'button';
      clearBtn.onclick = resetFilters;
      chipRow.append(clearBtn);
      bar.append(chipRow);
    }

    return bar;
  }

  function renderKpiRow() {
    const m = queryResult.metrics;
    const p = queryResult.prevMetrics;
    const grid = el('div', 'sd-av-kpis');

    if (dataset.measures.length === 0) {
      const cards = [{ label: 'Total Rows', value: fmtNum(m.totalRows), delta: { text: '—', cls: 'neutral' } }];
      const firstDim = dataset.dimensions[0];
      if (firstDim) {
        const top = Q().aggregateByDimension(dataset, queryResult.filtered, firstDim.idx, -1, 'count', 3);
        top.forEach((g) => cards.push({ label: `${firstDim.name}: ${g.label}`, value: fmtNum(g.count), delta: { text: '—', cls: 'neutral' } }));
      }
      cards.forEach((c) => {
        const card = el('div', 'sd-av-kpi');
        card.append(el('div', 'sd-av-kpi-label', c.label), el('div', 'sd-av-kpi-val', c.value));
        grid.append(card);
      });
      return grid;
    }

    const items = [
      { label: 'Net Revenue', val: fmtMoney(m.netRevenue), scen: m.hasScenario ? fmtMoney(m.scenario.netRevenue) : null, delta: fmtDelta(m.netRevenue, p && p.netRevenue) },
      { label: 'Gross Profit', val: fmtMoney(m.grossProfit), scen: m.hasScenario ? fmtMoney(m.scenario.grossProfit) : null, delta: fmtDelta(m.grossProfit, p && p.grossProfit) },
      { label: 'Margin', val: fmtPct(m.margin), scen: m.hasScenario ? fmtPct(m.scenario.margin) : null, delta: fmtDelta(m.margin, p && p.margin) },
      { label: 'Transactions', val: fmtNum(m.transactions), scen: m.hasScenario ? fmtNum(m.scenario.transactions) : null, delta: fmtDelta(m.transactions, p && p.transactions) },
      { label: 'Avg Order Value', val: fmtMoney(m.aov), scen: m.hasScenario ? fmtMoney(m.scenario.aov) : null, delta: fmtDelta(m.aov, p && p.aov) },
      { label: 'Refund Rate', val: fmtPct(m.refundRate), scen: null, delta: fmtDelta(m.refundRate, p && p.refundRate) },
    ];

    items.forEach((item) => {
      const card = el('div', 'sd-av-kpi');
      card.append(el('div', 'sd-av-kpi-label', item.label));
      card.append(el('div', 'sd-av-kpi-val', item.val));
      if (item.scen !== null) {
        card.append(el('div', 'sd-av-kpi-scen', `Scenario: ${item.scen}`));
      }
      const dEl = el('div', `sd-av-kpi-delta ${item.delta.cls}`, item.delta.text);
      card.append(dEl);
      grid.append(card);
    });
    return grid;
  }

  function renderTrendChart() {
    if (!dataset.dateCol) return null;
    const card = el('section', 'sd-av-card sd-av-trend-card');
    const head = el('div', 'sd-av-card-head');
    head.append(el('h3', 'sd-av-card-title', 'Revenue & Profit Over Time'));

    const granWrap = el('div', 'sd-av-gran-wrap');
    ['auto', 'day', 'week', 'month'].forEach((g) => {
      const btn = el('button', 'sd-av-chip-btn', g === 'auto' ? 'Auto' : g[0].toUpperCase() + g.slice(1));
      btn.type = 'button';
      btn.setAttribute('aria-pressed', String(uiState.trendGranularity === g));
      btn.onclick = () => { uiState.trendGranularity = g; runQuery(); renderDashboard(); };
      granWrap.append(btn);
    });
    head.append(granWrap);
    card.append(head);

    const pts = queryResult.trend.points;
    if (!pts.length) {
      card.append(el('p', 'sd-av-empty', 'No dated rows in current selection.'));
      return card;
    }

    const w = 820, h = 210, padL = 56, padR = 16, padT = 16, padB = 28;
    const plotW = w - padL - padR, plotH = h - padT - padB;
    const hasProfit = dataset.grossProfitCol || dataset.cogsCol;
    const maxY = Math.max(1, ...pts.map((p) => Math.max(p.revenue, hasProfit ? p.profit : 0)));
    const minY = Math.min(0, ...pts.map((p) => Math.min(p.revenue, hasProfit ? p.profit : 0)));
    const spanY = Math.max(1, maxY - minY);

    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.setAttribute('class', 'sd-av-svg');

    // Horizontal grid lines + Y labels
    for (let i = 0; i <= 3; i++) {
      const frac = i / 3;
      const y = padT + plotH - frac * plotH;
      const val = minY + frac * spanY;
      const line = document.createElementNS(svgNS, 'line');
      line.setAttribute('x1', String(padL));
      line.setAttribute('x2', String(w - padR));
      line.setAttribute('y1', String(y));
      line.setAttribute('y2', String(y));
      line.setAttribute('stroke', 'rgba(148,163,184,0.16)');
      svg.append(line);

      const lbl = document.createElementNS(svgNS, 'text');
      lbl.setAttribute('x', String(padL - 6));
      lbl.setAttribute('y', String(y + 4));
      lbl.setAttribute('text-anchor', 'end');
      lbl.setAttribute('class', 'sd-av-svg-lbl');
      lbl.textContent = Math.abs(val) >= 1000 ? `${(val / 1000).toFixed(0)}k` : fmtNum(val, 0);
      svg.append(lbl);
    }

    const toXY = (i, v) => ({
      x: padL + (pts.length === 1 ? plotW / 2 : (i / (pts.length - 1)) * plotW),
      y: padT + plotH - ((v - minY) / spanY) * plotH,
    });

    const revPoly = document.createElementNS(svgNS, 'polyline');
    revPoly.setAttribute('fill', 'none');
    revPoly.setAttribute('stroke', '#FF4F01');
    revPoly.setAttribute('stroke-width', '2.5');
    revPoly.setAttribute('points', pts.map((p, i) => { const c = toXY(i, p.revenue); return `${c.x},${c.y}`; }).join(' '));
    svg.append(revPoly);

    if (hasProfit) {
      const profPoly = document.createElementNS(svgNS, 'polyline');
      profPoly.setAttribute('fill', 'none');
      profPoly.setAttribute('stroke', '#34d399');
      profPoly.setAttribute('stroke-width', '2');
      profPoly.setAttribute('points', pts.map((p, i) => { const c = toXY(i, p.profit); return `${c.x},${c.y}`; }).join(' '));
      svg.append(profPoly);
    }

    // Non-overlapping X labels (at most 7 ticks)
    const step = Math.max(1, Math.ceil(pts.length / 7));
    pts.forEach((p, i) => {
      const c = toXY(i, p.revenue);
      const dot = document.createElementNS(svgNS, 'circle');
      dot.setAttribute('cx', String(c.x));
      dot.setAttribute('cy', String(c.y));
      dot.setAttribute('r', pts.length > 40 ? '2.5' : '3.5');
      dot.setAttribute('fill', '#FF4F01');
      const tip = document.createElementNS(svgNS, 'title');
      tip.textContent = hasProfit
        ? `${p.label}\nRevenue: ${fmtMoney(p.revenue)}\nProfit: ${fmtMoney(p.profit)}`
        : `${p.label}\nRevenue: ${fmtMoney(p.revenue)}`;
      dot.append(tip);
      svg.append(dot);

      if (i % step === 0 || i === pts.length - 1) {
        const lbl = document.createElementNS(svgNS, 'text');
        lbl.setAttribute('x', String(c.x));
        lbl.setAttribute('y', String(h - 8));
        lbl.setAttribute('text-anchor', 'middle');
        lbl.setAttribute('class', 'sd-av-svg-lbl');
        lbl.textContent = p.label;
        svg.append(lbl);
      }
    });

    card.append(svg);
    return card;
  }

  function renderCategoryChartCard(cfg, cfgIdx) {
    const card = el('section', 'sd-av-card');
    const dimCol = dataset.schema[cfg.dimIdx];
    const mCol = cfg.measureIdx >= 0 ? dataset.schema[cfg.measureIdx] : null;
    const title = `${mCol && cfg.agg !== 'count' ? mCol.name : 'Count'} by ${dimCol ? dimCol.name : 'Category'}`;

    const head = el('div', 'sd-av-card-head');
    head.append(el('h3', 'sd-av-card-title', title));

    const ctrl = el('div', 'sd-av-chart-ctrls');
    const dimSel = document.createElement('select');
    dimSel.setAttribute('aria-label', 'Group by');
    dataset.dimensions.forEach((d) => {
      const o = document.createElement('option');
      o.value = String(d.idx);
      o.textContent = d.name;
      if (d.idx === cfg.dimIdx) o.selected = true;
      dimSel.append(o);
    });
    dimSel.onchange = () => { cfg.dimIdx = Number(dimSel.value); renderDashboard(); };

    const typeBtn = el('button', 'sd-av-chip-btn', cfg.type === 'donut' ? 'Bar' : 'Donut');
    typeBtn.type = 'button';
    typeBtn.onclick = () => { cfg.type = cfg.type === 'donut' ? 'bar' : 'donut'; renderDashboard(); };

    ctrl.append(dimSel, typeBtn);
    head.append(ctrl);
    card.append(head);

    const groups = Q().aggregateByDimension(dataset, queryResult.filtered, cfg.dimIdx, cfg.measureIdx, cfg.agg, 10);
    if (!groups.length) {
      card.append(el('p', 'sd-av-empty', 'No data for this breakdown.'));
      return card;
    }

    const activeSelected = filterState.dims[cfg.dimIdx] || [];
    const fmtVal = (v) => (cfg.agg === 'count' || !mCol ? fmtNum(v) : mCol.type === 'currency' ? fmtMoney(v) : fmtNum(v, 1));

    if (cfg.type === 'donut') {
      const wrap = el('div', 'sd-av-donut-wrap');
      const total = Math.max(1, groups.reduce((s, g) => s + Math.max(0, g.value), 0));
      const palette = ['#FF4F01', '#60a5fa', '#34d399', '#fbbf24', '#a78bfa', '#f472b6', '#38bdf8', '#fb7185', '#4ade80', '#facc15', '#71717a'];
      const svgNS = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(svgNS, 'svg');
      svg.setAttribute('viewBox', '0 0 140 140');
      svg.setAttribute('class', 'sd-av-donut-svg');
      let acc = 0;
      const r = 48, cx = 70, cy = 70, circ = 2 * Math.PI * r;
      groups.forEach((g, idx) => {
        const frac = Math.max(0, g.value) / total;
        const dash = frac * circ;
        const circle = document.createElementNS(svgNS, 'circle');
        circle.setAttribute('cx', String(cx));
        circle.setAttribute('cy', String(cy));
        circle.setAttribute('r', String(r));
        circle.setAttribute('fill', 'none');
        circle.setAttribute('stroke', palette[idx % palette.length]);
        circle.setAttribute('stroke-width', '20');
        circle.setAttribute('stroke-dasharray', `${dash} ${circ}`);
        circle.setAttribute('stroke-dashoffset', String(-acc));
        circle.setAttribute('transform', `rotate(-90 ${cx} ${cy})`);
        if (!g.isOther) {
          circle.style.cursor = 'pointer';
          circle.onclick = () => toggleDimFilter(cfg.dimIdx, g.label);
        }
        const tip = document.createElementNS(svgNS, 'title');
        tip.textContent = `${g.label}: ${fmtVal(g.value)} (${(frac * 100).toFixed(1)}%)`;
        circle.append(tip);
        svg.append(circle);
        acc += dash;
      });
      wrap.append(svg);

      const legend = el('div', 'sd-av-legend');
      groups.forEach((g, idx) => {
        const item = el('button', 'sd-av-leg-item');
        item.type = 'button';
        if (activeSelected.includes(g.label)) item.classList.add('active');
        const sw = el('span', 'sd-av-leg-swatch');
        sw.style.background = palette[idx % palette.length];
        item.append(sw, el('span', 'sd-av-leg-lbl', g.label), el('span', 'sd-av-leg-val', fmtVal(g.value)));
        if (!g.isOther) item.onclick = () => toggleDimFilter(cfg.dimIdx, g.label);
        legend.append(item);
      });
      wrap.append(legend);
      card.append(wrap);
      return card;
    }

    // Horizontal sorted bars (never overlapping labels)
    const maxVal = Math.max(1, ...groups.map((g) => Math.abs(g.value)));
    const bars = el('div', 'sd-av-hbars');
    groups.forEach((g) => {
      const row = el('button', 'sd-av-hbar-row');
      row.type = 'button';
      if (activeSelected.includes(g.label)) row.classList.add('active');
      row.title = `${g.label}: ${fmtVal(g.value)} (${g.count} rows)`;
      if (!g.isOther) row.onclick = () => toggleDimFilter(cfg.dimIdx, g.label);

      const lbl = el('span', 'sd-av-hbar-lbl', g.label);
      const track = el('div', 'sd-av-hbar-track');
      const fill = el('div', 'sd-av-hbar-fill');
      fill.style.width = `${Math.max(2, (Math.max(0, g.value) / maxVal) * 100)}%`;
      track.append(fill);
      const val = el('span', 'sd-av-hbar-val', fmtVal(g.value));
      row.append(lbl, track, val);
      bars.append(row);
    });
    card.append(bars);
    return card;
  }

  function renderDetailTable() {
    const card = el('section', 'sd-av-card sd-av-detail-card');
    const head = el('div', 'sd-av-card-head');
    head.append(el('h3', 'sd-av-card-title', `Detail Rows (${fmtNum(queryResult.filtered.length)})`));
    card.append(head);

    if (!queryResult.filtered.length) {
      card.append(el('p', 'sd-av-empty', 'No rows match the current filters.'));
      return card;
    }

    // Choose default 6 columns: Date, Customer, Product, Amount, Status (or first 6)
    const cols = [];
    const pick = (rx) => dataset.schema.find((c) => rx.test(c.name) && !cols.includes(c));
    [ /date|time/i, /customer|client|account/i, /product|item|service/i, /net.?rev|revenue|amount|total/i, /status|state/i ].forEach((rx) => {
      const c = pick(rx);
      if (c) cols.push(c);
    });
    for (const c of dataset.schema) {
      if (cols.length >= 6) break;
      if (!cols.includes(c)) cols.push(c);
    }

    // Sort rows (copy reference array)
    let rows = queryResult.filtered;
    if (uiState.sortColIdx !== null) {
      const sCol = dataset.schema[uiState.sortColIdx];
      const dir = uiState.sortDir === 'asc' ? 1 : -1;
      rows = [...rows].sort((a, b) => {
        if (sCol && sCol.role === 'measure') {
          const av = Number.isNaN(a.nums[sCol.idx]) ? -Infinity : a.nums[sCol.idx];
          const bv = Number.isNaN(b.nums[sCol.idx]) ? -Infinity : b.nums[sCol.idx];
          return (av - bv) * dir;
        }
        return String(a.raw[uiState.sortColIdx] ?? '').localeCompare(String(b.raw[uiState.sortColIdx] ?? '')) * dir;
      });
    }

    const wrap = el('div', 'sd-av-vtable-wrap');
    const hdr = el('div', 'sd-av-vtable-hdr');
    hdr.style.gridTemplateColumns = `repeat(${cols.length}, minmax(100px, 1fr))`;
    cols.forEach((c) => {
      const th = el('button', 'sd-av-vth', `${c.name}${uiState.sortColIdx === c.idx ? (uiState.sortDir === 'asc' ? ' ↑' : ' ↓') : ''}`);
      th.type = 'button';
      th.onclick = () => {
        if (uiState.sortColIdx === c.idx) uiState.sortDir = uiState.sortDir === 'asc' ? 'desc' : 'asc';
        else { uiState.sortColIdx = c.idx; uiState.sortDir = 'desc'; }
        renderDashboard();
      };
      hdr.append(th);
    });
    wrap.append(hdr);

    // Virtual scrolling body
    const ROW_H = 34;
    const VIEW_H = 320;
    const viewport = el('div', 'sd-av-vtable-body');
    viewport.style.height = `${Math.min(VIEW_H, Math.max(ROW_H * 2, rows.length * ROW_H))}px`;
    const spacer = el('div', 'sd-av-vtable-spacer');
    spacer.style.height = `${rows.length * ROW_H}px`;
    const sliceHost = el('div', 'sd-av-vtable-slice');
    spacer.append(sliceHost);
    viewport.append(spacer);

    const renderSlice = () => {
      const top = viewport.scrollTop;
      const start = Math.max(0, Math.floor(top / ROW_H) - 3);
      const count = Math.ceil(VIEW_H / ROW_H) + 6;
      const end = Math.min(rows.length, start + count);
      sliceHost.style.transform = `translateY(${start * ROW_H}px)`;
      const frag = document.createDocumentFragment();
      for (let i = start; i < end; i++) {
        const pr = rows[i];
        const tr = el('div', 'sd-av-vtr');
        tr.style.gridTemplateColumns = `repeat(${cols.length}, minmax(100px, 1fr))`;
        cols.forEach((c) => {
          const val = pr.raw[c.idx] ?? '';
          const td = el('div', `sd-av-vtd${c.role === 'measure' ? ' num' : ''}`, String(val));
          td.title = String(val);
          tr.append(td);
        });
        tr.onclick = () => {
          if (sdViewMode === 'app') setViewMode('split');
        };
        frag.append(tr);
      }
      sliceHost.replaceChildren(frag);
    };

    viewport.addEventListener('scroll', renderSlice, { passive: true });
    renderSlice();
    wrap.append(viewport);

    // Totals footer
    const foot = el('div', 'sd-av-vtable-foot');
    foot.style.gridTemplateColumns = `repeat(${cols.length}, minmax(100px, 1fr))`;
    cols.forEach((c, idx) => {
      let text = idx === 0 ? 'Totals' : '';
      if (c.role === 'measure') {
        let sum = 0, cnt = 0;
        for (let i = 0; i < rows.length; i++) {
          const v = rows[i].nums[c.idx];
          if (!Number.isNaN(v)) { sum += v; cnt++; }
        }
        const val = c.agg === 'avg' ? (cnt ? sum / cnt : null) : sum;
        text = c.type === 'currency' ? fmtMoney(val) : fmtNum(val, 1);
      }
      foot.append(el('div', `sd-av-vtd${c.role === 'measure' ? ' num' : ''}`, text));
    });
    wrap.append(foot);

    card.append(wrap);
    return card;
  }

  function renderWhatIfPanel() {
    if (!uiState.whatIfOpen) return null;
    const panel = el('aside', 'sd-av-card sd-av-whatif');
    const head = el('div', 'sd-av-card-head');
    head.append(el('h3', 'sd-av-card-title', 'What-If Scenarios'));
    const resetBtn = el('button', 'sd-btn ghost', 'Reset');
    resetBtn.type = 'button';
    resetBtn.onclick = () => {
      scenarioState = { priceDeltaPct: 0, volumeDeltaPct: 0, discountDeltaPct: 0, costDeltaPct: 0 };
      runQuery();
      renderDashboard();
    };
    head.append(resetBtn);
    panel.append(head);

    const sliders = [
      ['Price Change', 'priceDeltaPct', -50, 100],
      ['Volume Change', 'volumeDeltaPct', -50, 100],
      ['Extra Discount', 'discountDeltaPct', -25, 50],
      ['Cost Change', 'costDeltaPct', -50, 100],
    ];
    sliders.forEach(([label, key, min, max]) => {
      const item = el('div', 'sd-av-ctrl-item');
      const h = el('div', 'sd-av-ctrl-head');
      const val = scenarioState[key] || 0;
      const readout = el('span', 'sd-av-ctrl-val', `${val > 0 ? '+' : ''}${val}%`);
      h.append(el('label', 'sd-av-ctrl-label', label), readout);
      const range = document.createElement('input');
      range.type = 'range';
      range.className = 'sd-av-slider';
      range.min = String(min);
      range.max = String(max);
      range.step = '1';
      range.value = String(val);
      range.oninput = () => {
        scenarioState[key] = Number(range.value);
        readout.textContent = `${scenarioState[key] > 0 ? '+' : ''}${scenarioState[key]}%`;
        runQuery();
        renderDashboard({ preserveFocusEl: range });
      };
      item.append(h, range);
      panel.append(item);
    });

    const m = queryResult.metrics;
    const comp = el('div', 'sd-av-scen-comp');
    comp.append(
      el('div', 'sd-av-scen-row', `Baseline Rev: ${fmtMoney(m.netRevenue)}`),
      el('div', 'sd-av-scen-row strong', `Scenario Rev: ${fmtMoney(m.hasScenario ? m.scenario.netRevenue : m.netRevenue)}`),
      el('div', 'sd-av-scen-row', `Baseline Profit: ${fmtMoney(m.grossProfit)}`),
      el('div', 'sd-av-scen-row strong', `Scenario Profit: ${fmtMoney(m.hasScenario ? m.scenario.grossProfit : m.grossProfit)}`)
    );
    panel.append(comp);
    panel.append(el('p', 'sd-av-scen-note', 'Scenarios are simulated locally and never overwrite source rows.'));
    return panel;
  }

  function exportFilteredCSV() {
    if (!activeTable || !queryResult) return;
    const headers = activeTable.columns.map((c) => c.name);
    const esc = (v) => {
      const s = String(v ?? '');
      const safe = /^[=+\-@]/.test(s) ? `'${s}` : s;
      return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
    };
    const lines = [headers.map(esc).join(',')];
    queryResult.filtered.forEach((pr) => {
      lines.push(pr.raw.map(esc).join(','));
    });
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${activeTable.name}_filtered.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  async function exportReportToDraft() {
    const b = bridge();
    if (!b || !activeTable || !queryResult) return;
    const m = queryResult.metrics;
    const lines = [`# ${activeTable.name} — App View Summary`, ''];
    lines.push(`- Rows: ${m.totalRows} (of ${activeTable.data.length})`);
    if (m.netRevenue !== null) lines.push(`- Net Revenue: ${fmtMoney(m.netRevenue)}`);
    if (m.grossProfit !== null) lines.push(`- Gross Profit: ${fmtMoney(m.grossProfit)}`);
    if (m.margin !== null) lines.push(`- Margin: ${fmtPct(m.margin)}`);
    lines.push(`- Transactions: ${fmtNum(m.transactions)}`);
    if (m.aov !== null) lines.push(`- Avg Order Value: ${fmtMoney(m.aov)}`);
    if (m.refundRate !== null) lines.push(`- Refund Rate: ${fmtPct(m.refundRate)}`);
    lines.push('');

    try {
      const resp = await fetch(`${b.getSdApi()}/docs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: `${activeTable.name} Report`, markdown: lines.join('\n') }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      b.toast('Exported filtered summary to Draft');
    } catch (e) {
      b.toast('Failed to export to Draft');
    }
  }

  function renderDashboard(opts = {}) {
    const host = $('#sd-app-view');
    if (!host) return;
    if (!activeTable || !dataset || !queryResult) {
      host.replaceChildren(el('p', 'sd-av-empty', 'Select or import a table to open App View.'));
      return;
    }

    const wrap = el('div', 'sd-av-wrap');
    wrap.append(renderHeader());
    const colEditor = renderColumnsEditor();
    if (colEditor) wrap.append(colEditor);
    wrap.append(renderFilterBar());

    const layout = el('div', `sd-av-shell${uiState.whatIfOpen ? ' with-whatif' : ''}`);
    const main = el('div', 'sd-av-main-col');

    if (queryResult.filtered.length === 0) {
      const empty = el('section', 'sd-av-card sd-av-empty-state');
      empty.append(el('p', '', 'No rows match the current filters.'));
      const rst = el('button', 'sd-btn primary', 'Reset filters');
      rst.type = 'button';
      rst.onclick = resetFilters;
      empty.append(rst);
      main.append(empty);
    } else {
      main.append(renderKpiRow());
      const trend = renderTrendChart();
      if (trend) main.append(trend);

      if (uiState.chartConfigs.length) {
        const cgrid = el('div', 'sd-av-chart-grid');
        uiState.chartConfigs.forEach((cfg, idx) => cgrid.append(renderCategoryChartCard(cfg, idx)));
        main.append(cgrid);
      }
      main.append(renderDetailTable());
    }

    layout.append(main);
    const whatIf = renderWhatIfPanel();
    if (whatIf) layout.append(whatIf);
    wrap.append(layout);

    host.replaceChildren(wrap);
    if (opts.preserveFocusId) {
      const f = document.getElementById(opts.preserveFocusId);
      if (f) {
        f.focus();
        if (typeof f.setSelectionRange === 'function') {
          const len = f.value.length;
          f.setSelectionRange(len, len);
        }
      }
    }
  }

  async function renderAppView() {
    const host = $('#sd-app-view');
    if (!host) return;
    host.replaceChildren(el('div', 'sd-av-loading', 'Loading App View…'));
    const ok = await loadActiveTableData();
    if (!ok) {
      host.replaceChildren(el('p', 'sd-av-empty', 'No table selected.'));
      return;
    }
    runQuery();
    renderDashboard();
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

  document.addEventListener('click', () => {
    document.querySelectorAll('.sd-av-dim-menu').forEach((m) => { m.hidden = true; });
  });

  window.sdAppView = {
    setViewMode,
    getViewMode: () => sdViewMode,
    refresh: () => {
      if (sdViewMode === 'app' || sdViewMode === 'split') renderAppView();
    },
  };
})();

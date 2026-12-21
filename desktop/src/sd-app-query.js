/**
 * Ledger App View — Column Detection & Single Query Layer
 * Pure JS (works in browser and Node tests). Offloads >15k-row queries to a Blob Worker when available.
 */
((root) => {
  const TYPE_TO_ROLE = {
    identifier: 'label',
    date: 'time',
    currency: 'measure',
    number: 'measure',
    rate: 'measure',
    category: 'dimension',
    text: 'attribute',
  };

  function parseNumeric(raw) {
    if (raw === null || raw === undefined) return NaN;
    const s = String(raw).trim();
    if (!s) return NaN;
    const negParen = /^\((.*)\)$/.exec(s);
    const cleaned = (negParen ? '-' + negParen[1] : s).replace(/[$€£¥₹,\s%]/g, '');
    if (!cleaned || !/^-?\d*(\.\d+)?$/.test(cleaned)) return NaN;
    const n = Number(cleaned);
    return Number.isFinite(n) ? n : NaN;
  }

  function parseDateMs(raw) {
    if (raw === null || raw === undefined) return NaN;
    const s = String(raw).trim();
    if (!s || /^\d+$/.test(s)) return NaN;
    // YYYY-MM-DD or YYYY/MM/DD
    let m = /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s].*)?$/.exec(s);
    if (m) {
      const t = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
      return Number.isFinite(t) ? t : NaN;
    }
    // YYYY-MM
    m = /^(\d{4})[-/](\d{1,2})$/.exec(s);
    if (m) {
      const t = Date.UTC(Number(m[1]), Number(m[2]) - 1, 1);
      return Number.isFinite(t) ? t : NaN;
    }
    // MM/DD/YYYY or DD/MM/YYYY (prefer MM/DD if <=12, else DD/MM)
    m = /^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$/.exec(s);
    if (m) {
      const a = Number(m[1]), b = Number(m[2]), y = Number(m[3]);
      const month = a > 12 ? b : a;
      const day = a > 12 ? a : b;
      const t = Date.UTC(y, month - 1, day);
      return Number.isFinite(t) ? t : NaN;
    }
    if (/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/i.test(s)) {
      const t = Date.parse(s);
      return Number.isFinite(t) ? t : NaN;
    }
    return NaN;
  }

  function detectColumns(columns, rows, overrides = {}) {
    const sampleLimit = Math.min(rows.length, 300);
    return columns.map((col, idx) => {
      const name = String(col.name || `Column ${idx + 1}`).trim();
      const ov = overrides[name] || overrides[String(col.id)] || null;
      if (ov && TYPE_TO_ROLE[ov.type]) {
        return {
          idx,
          id: col.id,
          name,
          type: ov.type,
          role: ov.role || TYPE_TO_ROLE[ov.type],
          agg: ov.agg || (ov.type === 'rate' ? 'avg' : 'sum'),
        };
      }

      let nonEmpty = 0, numCount = 0, currCount = 0, pctCount = 0, dateCount = 0;
      const distinct = new Set();
      for (let r = 0; r < sampleLimit; r++) {
        const val = rows[r] ? rows[r][idx] : '';
        const s = val === null || val === undefined ? '' : String(val).trim();
        if (!s) continue;
        nonEmpty++;
        distinct.add(s);
        if (/[$€£¥₹]/.test(s)) currCount++;
        if (/%$/.test(s)) pctCount++;
        if (!Number.isNaN(parseDateMs(s))) dateCount++;
        if (!Number.isNaN(parseNumeric(s))) numCount++;
      }

      const distinctRatio = nonEmpty ? distinct.size / nonEmpty : 0;
      const isIdHeader = /^(id|.*_id|txn.*id|order.*id|invoice.*id|customer.*id|sku|code|ref)$/i.test(name);
      const isDateHeader = /(date|month|day|week|year|time|created|updated|timestamp)/i.test(name);
      const isRateHeader = /(rate|margin|pct|percent|discount\s*%|unit.?price|price.?per|aov|ratio)/i.test(name);
      const isCurrHeader = /(revenue|sales|profit|cogs|cost|amount|price|gross|net|subtotal|total|fee|tax|balance|discount)/i.test(name);

      let type = 'text';
      if (nonEmpty > 0 && (dateCount / nonEmpty >= 0.7 || (isDateHeader && dateCount / nonEmpty >= 0.4))) {
        type = 'date';
      } else if (isIdHeader || (distinctRatio > 0.92 && nonEmpty >= 15 && currCount === 0 && !isCurrHeader && !isRateHeader && /^(txn|ord|inv|id|#|[a-z]{1,4}-?\d+)/i.test([...distinct][0] || ''))) {
        type = 'identifier';
      } else if (nonEmpty > 0 && (numCount / nonEmpty >= 0.75)) {
        if (isRateHeader || pctCount / nonEmpty >= 0.5) type = 'rate';
        else if (isCurrHeader || currCount / nonEmpty >= 0.3) type = 'currency';
        else type = 'number';
      } else if (nonEmpty > 0 && (distinct.size <= 30 || (nonEmpty >= 20 && distinctRatio <= 0.25))) {
        type = 'category';
      }

      return {
        idx,
        id: col.id,
        name,
        type,
        role: TYPE_TO_ROLE[type],
        agg: type === 'rate' ? 'avg' : 'sum',
      };
    });
  }

  function prepareDataset(columns, rows, overrides = {}) {
    const schema = detectColumns(columns, rows, overrides);
    const dateCol = schema.find((c) => c.role === 'time') || null;
    const statusCol = schema.find((c) => /^(status|state|payment.?status|order.?status)$/i.test(c.name))
      || schema.find((c) => c.role === 'dimension' && /status|state/i.test(c.name))
      || null;

    const findMeasure = (rx) => schema.find((c) => c.role === 'measure' && rx.test(c.name)) || null;
    const netRevCol = findMeasure(/net.?rev|net.?sales|net.?amount/i)
      || findMeasure(/revenue|sales|total|amount/i)
      || schema.find((c) => c.type === 'currency')
      || schema.find((c) => c.role === 'measure' && c.agg === 'sum')
      || null;
    const grossProfitCol = findMeasure(/gross.?profit|net.?profit|profit/i);
    const cogsCol = findMeasure(/cogs|cost.?of|unit.?cost|cost/i);

    const dimensions = schema.filter((c) => c.role === 'dimension');
    const measures = schema.filter((c) => c.role === 'measure');

    const numericCols = schema.filter((c) => c.role === 'measure');
    const parsedRows = new Array(rows.length);
    let minDateMs = Infinity;
    let maxDateMs = -Infinity;

    for (let r = 0; r < rows.length; r++) {
      const row = rows[r] || [];
      const nums = {};
      for (let m = 0; m < numericCols.length; m++) {
        const c = numericCols[m];
        nums[c.idx] = parseNumeric(row[c.idx]);
      }
      const dMs = dateCol ? parseDateMs(row[dateCol.idx]) : NaN;
      if (!Number.isNaN(dMs)) {
        if (dMs < minDateMs) minDateMs = dMs;
        if (dMs > maxDateMs) maxDateMs = dMs;
      }
      const statusVal = statusCol ? String(row[statusCol.idx] ?? '').trim() : '';
      const isRefunded = /refund|returned|chargeback|void|reversed/i.test(statusVal);
      const searchBlob = row.map((v) => (v === null || v === undefined ? '' : String(v).toLowerCase())).join('\t');
      parsedRows[r] = { rIdx: r, raw: row, nums, dMs, isRefunded, searchBlob };
    }

    // Collect distinct dimension values (capped at 100 for UI)
    const dimOptions = {};
    for (const d of dimensions) {
      const counts = new Map();
      for (let r = 0; r < rows.length; r++) {
        const v = String((rows[r] && rows[r][d.idx]) ?? '').trim() || '(Blank)';
        counts.set(v, (counts.get(v) || 0) + 1);
      }
      dimOptions[d.idx] = [...counts.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 100)
        .map(([val, count]) => ({ val, count }));
    }

    return {
      schema,
      dateCol,
      statusCol,
      netRevCol,
      grossProfitCol,
      cogsCol,
      dimensions,
      measures,
      dimOptions,
      parsedRows,
      minDateMs: Number.isFinite(minDateMs) ? minDateMs : null,
      maxDateMs: Number.isFinite(maxDateMs) ? maxDateMs : null,
    };
  }

  function resolveDateRange(dataset, filters) {
    if (!dataset.dateCol || dataset.maxDateMs === null) return { startMs: null, endMs: null };
    const preset = filters.datePreset || 'all';
    const anchor = dataset.maxDateMs;
    const DAY = 86400000;
    if (preset === 'all') return { startMs: null, endMs: null };
    if (preset === '30d') return { startMs: anchor - 29 * DAY, endMs: anchor };
    if (preset === 'month') {
      const dt = new Date(anchor);
      return { startMs: Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), 1), endMs: anchor };
    }
    if (preset === 'quarter') {
      const dt = new Date(anchor);
      const qStartMonth = Math.floor(dt.getUTCMonth() / 3) * 3;
      return { startMs: Date.UTC(dt.getUTCFullYear(), qStartMonth, 1), endMs: anchor };
    }
    if (preset === 'ytd') {
      const dt = new Date(anchor);
      return { startMs: Date.UTC(dt.getUTCFullYear(), 0, 1), endMs: anchor };
    }
    if (preset === 'custom') {
      const s = filters.startDate ? parseDateMs(filters.startDate) : null;
      const e = filters.endDate ? parseDateMs(filters.endDate) : null;
      return { startMs: Number.isNaN(s) ? null : s, endMs: Number.isNaN(e) ? null : e };
    }
    return { startMs: null, endMs: null };
  }

  function filterRows(dataset, filters, overrideRange = null) {
    const range = overrideRange || resolveDateRange(dataset, filters);
    const search = (filters.search || '').trim().toLowerCase();
    const dimFilters = filters.dims || {};
    const activeDims = Object.entries(dimFilters).filter(([, vals]) => Array.isArray(vals) && vals.length > 0);

    const out = [];
    const rows = dataset.parsedRows;
    for (let i = 0; i < rows.length; i++) {
      const pr = rows[i];
      if (range.startMs !== null && (Number.isNaN(pr.dMs) || pr.dMs < range.startMs)) continue;
      if (range.endMs !== null && (Number.isNaN(pr.dMs) || pr.dMs > range.endMs)) continue;

      let dimOk = true;
      for (let d = 0; d < activeDims.length; d++) {
        const [colIdxStr, allowed] = activeDims[d];
        const colIdx = Number(colIdxStr);
        const cellVal = String(pr.raw[colIdx] ?? '').trim() || '(Blank)';
        if (!allowed.includes(cellVal)) {
          dimOk = false;
          break;
        }
      }
      if (!dimOk) continue;
      if (search && !pr.searchBlob.includes(search)) continue;
      out.push(pr);
    }
    return out;
  }

  function computeMetrics(dataset, filtered, scenario = null) {
    const netIdx = dataset.netRevCol ? dataset.netRevCol.idx : -1;
    const gpIdx = dataset.grossProfitCol ? dataset.grossProfitCol.idx : -1;
    const cogsIdx = dataset.cogsCol ? dataset.cogsCol.idx : -1;

    const sc = scenario || {};
    const hasScenario = Boolean(sc.priceDeltaPct || sc.volumeDeltaPct || sc.discountDeltaPct || sc.costDeltaPct);
    const volF = 1 + (Number(sc.volumeDeltaPct) || 0) / 100;
    const priceF = (1 + (Number(sc.priceDeltaPct) || 0) / 100) * (1 - (Number(sc.discountDeltaPct) || 0) / 100);
    const costF = 1 + (Number(sc.costDeltaPct) || 0) / 100;

    let netRevenue = 0;
    let grossProfit = 0;
    let hasProfit = gpIdx >= 0 || (netIdx >= 0 && cogsIdx >= 0);
    let transactions = 0;
    let refunded = 0;

    let scenRevenue = 0;
    let scenProfit = 0;

    for (let i = 0; i < filtered.length; i++) {
      const pr = filtered[i];
      if (pr.isRefunded) {
        refunded++;
        continue;
      }
      transactions++;
      const rev = netIdx >= 0 && !Number.isNaN(pr.nums[netIdx]) ? pr.nums[netIdx] : 0;
      netRevenue += rev;

      let prof = 0;
      if (gpIdx >= 0 && !Number.isNaN(pr.nums[gpIdx])) {
        prof = pr.nums[gpIdx];
        grossProfit += prof;
      } else if (cogsIdx >= 0 && !Number.isNaN(pr.nums[cogsIdx])) {
        prof = rev - pr.nums[cogsIdx];
        grossProfit += prof;
      }

      if (hasScenario) {
        const sRev = rev * volF * priceF;
        scenRevenue += sRev;
        if (hasProfit) {
          const baseCost = cogsIdx >= 0 && !Number.isNaN(pr.nums[cogsIdx]) ? pr.nums[cogsIdx] : Math.max(0, rev - prof);
          scenProfit += sRev - baseCost * volF * costF;
        }
      }
    }

    const totalRows = filtered.length;
    const margin = netRevenue !== 0 && hasProfit ? grossProfit / netRevenue : null;
    const aov = transactions > 0 && netIdx >= 0 ? netRevenue / transactions : null;
    const refundRate = totalRows > 0 && dataset.statusCol ? refunded / totalRows : null;

    const scenMargin = scenRevenue !== 0 && hasProfit ? scenProfit / scenRevenue : null;
    const scenAov = transactions > 0 && netIdx >= 0 ? (scenRevenue / (transactions * volF)) : null;

    return {
      totalRows,
      transactions,
      refunded,
      netRevenue: netIdx >= 0 ? netRevenue : null,
      grossProfit: hasProfit ? grossProfit : null,
      margin,
      aov,
      refundRate,
      hasScenario,
      scenario: hasScenario ? {
        netRevenue: netIdx >= 0 ? scenRevenue : null,
        grossProfit: hasProfit ? scenProfit : null,
        margin: scenMargin,
        transactions: Math.round(transactions * volF),
        aov: scenAov,
      } : null,
    };
  }

  function formatBucketKey(dMs, granularity) {
    const dt = new Date(dMs);
    const y = dt.getUTCFullYear();
    const m = String(dt.getUTCMonth() + 1).padStart(2, '0');
    const d = String(dt.getUTCDate()).padStart(2, '0');
    if (granularity === 'day') return `${y}-${m}-${d}`;
    if (granularity === 'week') {
      const day = dt.getUTCDay() || 7;
      const mon = new Date(dMs - (day - 1) * 86400000);
      return `${mon.getUTCFullYear()}-${String(mon.getUTCMonth() + 1).padStart(2, '0')}-${String(mon.getUTCDate()).padStart(2, '0')}`;
    }
    return `${y}-${m}`;
  }

  function aggregateTimeSeries(dataset, filtered, granularity = 'auto') {
    if (!dataset.dateCol || !filtered.length) return { granularity: 'month', points: [] };
    let minMs = Infinity, maxMs = -Infinity;
    for (let i = 0; i < filtered.length; i++) {
      const d = filtered[i].dMs;
      if (!Number.isNaN(d)) {
        if (d < minMs) minMs = d;
        if (d > maxMs) maxMs = d;
      }
    }
    if (!Number.isFinite(minMs)) return { granularity: 'month', points: [] };

    let gran = granularity;
    if (gran === 'auto') {
      const spanDays = (maxMs - minMs) / 86400000;
      gran = spanDays <= 45 ? 'day' : spanDays <= 210 ? 'week' : 'month';
    }

    const netIdx = dataset.netRevCol ? dataset.netRevCol.idx : -1;
    const gpIdx = dataset.grossProfitCol ? dataset.grossProfitCol.idx : -1;
    const cogsIdx = dataset.cogsCol ? dataset.cogsCol.idx : -1;
    const buckets = new Map();

    for (let i = 0; i < filtered.length; i++) {
      const pr = filtered[i];
      if (Number.isNaN(pr.dMs)) continue;
      const key = formatBucketKey(pr.dMs, gran);
      let b = buckets.get(key);
      if (!b) {
        b = { label: key, revenue: 0, profit: 0, count: 0 };
        buckets.set(key, b);
      }
      if (!pr.isRefunded) {
        b.count++;
        const rev = netIdx >= 0 && !Number.isNaN(pr.nums[netIdx]) ? pr.nums[netIdx] : 0;
        b.revenue += rev;
        if (gpIdx >= 0 && !Number.isNaN(pr.nums[gpIdx])) b.profit += pr.nums[gpIdx];
        else if (cogsIdx >= 0 && !Number.isNaN(pr.nums[cogsIdx])) b.profit += rev - pr.nums[cogsIdx];
      }
    }

    const points = [...buckets.values()].sort((a, b) => a.label.localeCompare(b.label));
    return { granularity: gran, points };
  }

  function aggregateByDimension(dataset, filtered, dimColIdx, measureColIdx, agg = 'sum', maxGroups = 10) {
    if (dimColIdx === null || dimColIdx === undefined || dimColIdx < 0) return [];
    const groups = new Map();
    const isRate = measureColIdx >= 0 && dataset.schema[measureColIdx] && dataset.schema[measureColIdx].agg === 'avg';
    const effectiveAgg = isRate && agg === 'sum' ? 'avg' : agg;

    for (let i = 0; i < filtered.length; i++) {
      const pr = filtered[i];
      const key = String(pr.raw[dimColIdx] ?? '').trim() || '(Blank)';
      let g = groups.get(key);
      if (!g) {
        g = { label: key, sum: 0, count: 0, validCount: 0 };
        groups.set(key, g);
      }
      g.count++;
      if (measureColIdx >= 0 && !pr.isRefunded && !Number.isNaN(pr.nums[measureColIdx])) {
        g.sum += pr.nums[measureColIdx];
        g.validCount++;
      }
    }

    const items = [...groups.values()].map((g) => {
      let value = g.count;
      if (effectiveAgg === 'sum' && measureColIdx >= 0) value = g.sum;
      else if (effectiveAgg === 'avg' && measureColIdx >= 0) value = g.validCount > 0 ? g.sum / g.validCount : 0;
      return { label: g.label, value, count: g.count };
    });

    items.sort((a, b) => b.value - a.value);
    if (items.length <= maxGroups) return items;

    const top = items.slice(0, maxGroups);
    const rest = items.slice(maxGroups);
    const otherVal = effectiveAgg === 'avg'
      ? rest.reduce((s, x) => s + x.value, 0) / rest.length
      : rest.reduce((s, x) => s + x.value, 0);
    top.push({
      label: 'Other',
      value: otherVal,
      count: rest.reduce((s, x) => s + x.count, 0),
      isOther: true,
    });
    return top;
  }

  function queryTable(dataset, filters = {}, scenario = null, options = {}) {
    const filtered = filterRows(dataset, filters);
    const metrics = computeMetrics(dataset, filtered, scenario);

    // Previous period comparison
    let prevMetrics = null;
    if (dataset.dateCol && dataset.maxDateMs !== null) {
      const range = resolveDateRange(dataset, filters);
      if (range.startMs !== null && range.endMs !== null && range.endMs >= range.startMs) {
        const span = range.endMs - range.startMs;
        const prevRange = { startMs: range.startMs - span - 86400000, endMs: range.startMs - 86400000 };
        const prevFiltered = filterRows(dataset, filters, prevRange);
        if (prevFiltered.length > 0) prevMetrics = computeMetrics(dataset, prevFiltered, null);
      }
    }

    const trend = aggregateTimeSeries(dataset, filtered, options.granularity || 'auto');

    return {
      filtered,
      metrics,
      prevMetrics,
      trend,
    };
  }

  const api = {
    parseNumeric,
    parseDateMs,
    detectColumns,
    prepareDataset,
    resolveDateRange,
    filterRows,
    computeMetrics,
    aggregateTimeSeries,
    aggregateByDimension,
    queryTable,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.sdAppQuery = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);

/* Visual node inspector forms, run history drawer, and agent guardrails UI for Brenda Agent Maker */
(function () {
  const _apiBase = () => window.API_BASE_URL || "";

  async function _jsonFetch(path, opts = {}) {
    const res = await fetch(`${_apiBase()}${path}`, {
      ...opts,
      headers: { "Content-Type": "application/json", "X-Brenda-Origin": "user_direct", ...(opts.headers || {}) },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    return data;
  }

  function _el(tag, attrs = {}, html = "") {
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (k === "style") e.style.cssText = v;
      else if (k === "className") e.className = v;
      else if (k.startsWith("on") && typeof v === "function") e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v);
    });
    if (html) e.innerHTML = html;
    return e;
  }

  function _syncTextarea(node) {
    const ta = document.getElementById("insp-node-params");
    if (ta) ta.value = JSON.stringify(node.params || {}, null, 2);
    if (typeof window.syncDagJson === "function") window.syncDagJson();
  }

  function _ensureFormsHost() {
    const form = document.getElementById("dag-inspector-form");
    if (!form) return null;
    let host = document.getElementById("dag-visual-forms");
    if (!host) {
      host = _el("div", { id: "dag-visual-forms", style: "display:flex;flex-direction:column;gap:8px;font-size:0.78rem;" });
      const rawTa = document.getElementById("insp-node-params");
      const rawLabel = rawTa?.previousElementSibling;
      form.insertBefore(host, rawLabel || rawTa);
      // Add collapsible Advanced JSON toggle instead of forcing JSON on users
      if (rawTa && rawLabel) {
        const advBtn = _el("button", {
          type: "button",
          className: "btn-outline-sm",
          id: "btn-insp-raw-json-toggle",
          style: "align-self:flex-start;font-size:0.7rem;",
          onclick: () => {
            const hide = !rawTa.classList.contains("hidden");
            rawTa.classList.toggle("hidden", hide);
            rawLabel.classList.toggle("hidden", hide);
            advBtn.textContent = hide ? "Show Advanced JSON" : "Hide Advanced JSON";
          },
        });
        advBtn.textContent = "Show Advanced JSON";
        rawTa.classList.add("hidden");
        rawLabel.classList.add("hidden");
        form.insertBefore(advBtn, rawLabel);
      }
    }
    host.innerHTML = "";
    return host;
  }

  function _renderField(label, inputEl) {
    const wrap = _el("div", { style: "display:flex;flex-direction:column;gap:3px;" });
    wrap.appendChild(_el("label", { style: "font-size:0.72rem;opacity:0.8;font-weight:600;" }, label));
    wrap.appendChild(inputEl);
    return wrap;
  }

  const _inputStyle = "padding:5px 7px;border-radius:6px;border:1px solid var(--border, rgba(128,128,128,0.35));background:var(--surface, transparent);color:var(--text, inherit);font-size:0.76rem;";

  function _renderInputSchemaForm(host, node) {
    const params = (node.params = node.params || {});
    const schema = (params.input_schema = Array.isArray(params.input_schema) ? params.input_schema : []);
    const box = _el("div", { style: "display:flex;flex-direction:column;gap:6px;" });
    box.appendChild(_el("strong", {}, "Input Schema Fields"));

    schema.forEach((f, idx) => {
      const card = _el("div", { style: "padding:6px;border:1px solid var(--border, rgba(128,128,128,0.28));border-radius:6px;display:flex;flex-direction:column;gap:4px;" });
      const top = _el("div", { style: "display:flex;gap:4px;align-items:center;" });
      const nameIn = _el("input", { value: f.name || "", placeholder: "Field name (e.g. url)", style: _inputStyle + "flex:1;min-width:0;" });
      nameIn.oninput = () => { f.name = nameIn.value; _syncTextarea(node); };
      const rmBtn = _el("button", { type: "button", className: "btn-outline-sm", style: "color:#ef4444;padding:2px 6px;flex-shrink:0;", onclick: () => { schema.splice(idx, 1); _syncTextarea(node); window.renderDagVisualInspector(node); } }, "×");
      top.append(nameIn, rmBtn);

      const metaRow = _el("div", { style: "display:flex;gap:4px;" });
      const typeSel = _el("select", { style: _inputStyle + "flex:1;min-width:0;" });
      ["text", "url", "url_list", "number", "file", "draft_id", "select"].forEach((t) => {
        const o = _el("option", { value: t }, t);
        if (f.type === t) o.selected = true;
        typeSel.appendChild(o);
      });
      typeSel.onchange = () => { f.type = typeSel.value; _syncTextarea(node); };

      const srcSel = _el("select", { style: _inputStyle + "flex:1;min-width:0;" });
      ["instruction", "last_url", "last_message", "attachment", "selection"].forEach((s) => {
        const o = _el("option", { value: s }, `source: ${s}`);
        if (f.source === s) o.selected = true;
        srcSel.appendChild(o);
      });
      srcSel.onchange = () => { f.source = srcSel.value; _syncTextarea(node); };
      metaRow.append(typeSel, srcSel);

      const descIn = _el("input", { value: f.description || "", placeholder: "Question asked if missing", style: _inputStyle });
      descIn.oninput = () => { f.description = descIn.value; _syncTextarea(node); };

      const defIn = _el("input", { value: f.default || "", placeholder: "Default (optional)", style: _inputStyle });
      defIn.oninput = () => { f.default = defIn.value; _syncTextarea(node); };

      const reqChk = _el("input", { type: "checkbox", style: "width:auto;margin:0;" });
      reqChk.checked = Boolean(f.required);
      reqChk.onchange = () => { f.required = reqChk.checked; _syncTextarea(node); };
      const reqWrap = _el("label", { style: "display:flex;align-items:center;gap:5px;font-size:0.72rem;" });
      reqWrap.append(reqChk, document.createTextNode("Required"));

      card.append(top, metaRow, descIn, defIn, reqWrap);
      box.appendChild(card);
    });

    box.appendChild(_el("button", {
      type: "button",
      className: "btn-outline-sm",
      onclick: () => {
        schema.push({ name: `field_${schema.length + 1}`, type: "text", required: true, source: "instruction", description: "Please provide value." });
        _syncTextarea(node);
        window.renderDagVisualInspector(node);
      },
    }, "+ Add Input Field"));
    host.appendChild(box);
  }

  function _renderCronForm(host, node) {
    const params = (node.params = node.params || {});
    const exprIn = _el("input", { value: params.cron || "*/15 * * * *", placeholder: "*/15 * * * *", style: _inputStyle });
    exprIn.oninput = () => { params.cron = exprIn.value; _syncTextarea(node); };
    const tzIn = _el("input", { value: params.timezone || "UTC", placeholder: "UTC", style: _inputStyle });
    tzIn.oninput = () => { params.timezone = tzIn.value; _syncTextarea(node); };
    const missedSel = _el("select", { style: _inputStyle });
    ["skip", "catch_up_once"].forEach((v) => {
      const o = _el("option", { value: v }, v);
      if ((params.missed_run_policy || "skip") === v) o.selected = true;
      missedSel.appendChild(o);
    });
    missedSel.onchange = () => { params.missed_run_policy = missedSel.value; _syncTextarea(node); };
    const overlapSel = _el("select", { style: _inputStyle });
    ["skip", "queue_one"].forEach((v) => {
      const o = _el("option", { value: v }, v);
      if ((params.overlap_policy || "skip") === v) o.selected = true;
      overlapSel.appendChild(o);
    });
    overlapSel.onchange = () => { params.overlap_policy = overlapSel.value; _syncTextarea(node); };

    const previewOut = _el("div", { id: "cron-next-run-preview", style: "font-size:0.72rem;opacity:0.8;" }, "Next run: (click preview)");
    const prevBtn = _el("button", {
      type: "button",
      className: "btn-outline-sm",
      onclick: async () => {
        try {
          const r = await _jsonFetch("/api/dag/cron/preview", { method: "POST", body: JSON.stringify({ cron: params.cron || "*/15 * * * *", timezone: params.timezone || "UTC" }) });
          previewOut.textContent = `Next run: ${r.next_run}`;
        } catch (e) {
          previewOut.textContent = `Invalid cron: ${e.message}`;
        }
      },
    }, "Preview Next Run");

    host.append(
      _renderField("Cron Expression (5-field)", exprIn),
      _renderField("Timezone", tzIn),
      _renderField("Missed-Run Policy", missedSel),
      _renderField("Overlap Policy", overlapSel),
      prevBtn,
      previewOut,
    );
  }

  function _renderIfBranchForm(host, node) {
    const params = (node.params = node.params || {});
    const valIn = _el("input", { value: params.value || "", placeholder: "{{ node.1.text }}", style: _inputStyle });
    valIn.oninput = () => { params.value = valIn.value; _syncTextarea(node); };
    const opSel = _el("select", { style: _inputStyle });
    ["equals", "not_equals", "contains", "length_gt", "length_lt", "regex", "empty", "not_empty", "gt", "lt", "gte", "lte"].forEach((op) => {
      const o = _el("option", { value: op }, op);
      if ((params.operator || "not_empty") === op) o.selected = true;
      opSel.appendChild(o);
    });
    opSel.onchange = () => { params.operator = opSel.value; _syncTextarea(node); };
    const tgtIn = _el("input", { value: params.target || "", placeholder: "Comparison value", style: _inputStyle });
    tgtIn.oninput = () => { params.target = tgtIn.value; _syncTextarea(node); };
    host.append(_renderField("Value", valIn), _renderField("Operator", opSel), _renderField("Target", tgtIn));
  }

  async function _renderHttpRequestForm(host, node) {
    const params = (node.params = node.params || {});
    const mSel = _el("select", { style: _inputStyle });
    ["GET", "POST", "PUT", "DELETE"].forEach((m) => {
      const o = _el("option", { value: m }, m);
      if ((params.method || "GET") === m) o.selected = true;
      mSel.appendChild(o);
    });
    mSel.onchange = () => { params.method = mSel.value; _syncTextarea(node); };
    const urlIn = _el("input", { value: params.url || "", placeholder: "https://api.example.com/...", style: _inputStyle });
    urlIn.oninput = () => { params.url = urlIn.value; _syncTextarea(node); };

    const secSel = _el("select", { id: "insp-secret-picker", style: _inputStyle });
    secSel.appendChild(_el("option", { value: "" }, "(no auth secret)"));
    try {
      const { keys } = await _jsonFetch("/api/dag/secrets");
      (keys || []).forEach((k) => {
        const o = _el("option", { value: k }, k);
        if (params.auth_secret_ref === k) o.selected = true;
        secSel.appendChild(o);
      });
    } catch (_) {}
    secSel.onchange = () => { params.auth_secret_ref = secSel.value; _syncTextarea(node); };

    const newKeyName = _el("input", { placeholder: "New key name", style: _inputStyle + "flex:1;" });
    const newKeyVal = _el("input", { type: "password", placeholder: "Secret value", style: _inputStyle + "flex:1;" });
    const addKeyStatus = _el("div", { style: "font-size:0.7rem;opacity:0.8;" });
    const addKeyRow = _el("div", { style: "display:flex;gap:4px;" });
    addKeyRow.append(newKeyName, newKeyVal, _el("button", {
      type: "button",
      className: "btn-outline-sm",
      onclick: async () => {
        try {
          await _jsonFetch("/api/dag/secrets", { method: "POST", body: JSON.stringify({ ref: newKeyName.value.trim(), value: newKeyVal.value }) });
          params.auth_secret_ref = newKeyName.value.trim();
          _syncTextarea(node);
          addKeyStatus.textContent = `Saved '${params.auth_secret_ref}' to OS Keychain.`;
          window.renderDagVisualInspector(node);
        } catch (e) {
          addKeyStatus.textContent = `Error: ${e.message}`;
        }
      },
    }, "Add Key"));

    host.append(
      _renderField("Method", mSel),
      _renderField("URL", urlIn),
      _renderField("Auth Secret (Keys Manager)", secSel),
      addKeyRow,
      addKeyStatus,
    );
  }

  function _renderOutputAndAgentSettings(host, node) {
    const dag = window.currentDag || {};
    const needsCfgBadge = _el("div", {
      id: "dag-needs-config-badge",
      style: "padding:5px 8px;border-radius:6px;background:rgba(245,158,11,0.16);color:#b45309;font-size:0.72rem;font-weight:600;display:none;",
    }, "Needs configuration: set default value for required scheduled input(s).");
    const _updateNeedsCfgBadge = () => {
      const nodes = (window.currentDag && window.currentDag.nodes) || [];
      const cron = nodes.find((x) => x.type === "trigger_cron");
      if (!cron) { needsCfgBadge.style.display = "none"; return; }
      const schema = (cron.params && Array.isArray(cron.params.input_schema)) ? cron.params.input_schema : [];
      const payload = (cron.params && cron.params.payload) || {};
      const missing = schema.some((f) => f && f.required && !String(f.default || payload[f.name] || "").trim());
      needsCfgBadge.style.display = missing ? "block" : "none";
    };
    host.appendChild(needsCfgBadge);
    _updateNeedsCfgBadge();
    host.addEventListener("input", _updateNeedsCfgBadge);
    host.addEventListener("change", _updateNeedsCfgBadge);

    if (node.type === "output") {
      const tplIn = _el("textarea", { rows: "3", style: _inputStyle });
      tplIn.value = (dag.output && dag.output.template) || (node.params && node.params.text) || "";
      const preview = _el("div", { id: "dag-output-live-preview", style: "padding:6px;border-radius:6px;border:1px dashed var(--border, rgba(128,128,128,0.35));font-size:0.72rem;white-space:pre-wrap;" }, tplIn.value || "(preview)");
      tplIn.oninput = () => {
        dag.output = { ...(dag.output || {}), template: tplIn.value };
        node.params = { ...(node.params || {}), text: tplIn.value };
        preview.textContent = tplIn.value || "(preview)";
        _syncTextarea(node);
      };
      host.append(_renderField("Output Template (Chat Preview)", tplIn), preview);
    }

    // Agent-wide Run Limits & Allowed Local Hosts
    const limBox = _el("details", { style: "margin-top:6px;border-top:1px solid var(--border, rgba(128,128,128,0.2));padding-top:6px;" });
    limBox.appendChild(_el("summary", { style: "cursor:pointer;font-weight:600;font-size:0.74rem;" }, "Agent Limits & Local Hosts"));
    const lim = (dag.limits = dag.limits || {});
    ["max_duration_s", "max_nodes", "max_llm_calls", "max_map_items"].forEach((k) => {
      const inp = _el("input", { type: "number", value: lim[k] || "", placeholder: "default", style: _inputStyle });
      inp.oninput = () => { lim[k] = inp.value ? Number(inp.value) : undefined; if (typeof window.syncDagJson === "function") window.syncDagJson(); };
      limBox.appendChild(_renderField(k, inp));
    });
    const hostList = _el("div", { style: "font-size:0.7rem;opacity:0.8;margin-top:4px;" }, `Allowed hosts: ${(dag.allowed_local_hosts || []).join(", ") || "none"}`);
    const addHostIn = _el("input", { placeholder: "e.g. localhost:11434", style: _inputStyle });
    const addHostBtn = _el("button", {
      type: "button",
      className: "btn-outline-sm",
      style: "margin-top:4px;",
      onclick: () => {
        const h = addHostIn.value.trim();
        if (!h) return;
        if (!window.confirm(`Allow this agent to make requests to local/private host "${h}"? SSRF protection stays enabled for all other hosts.`)) return;
        dag.allowed_local_hosts = Array.from(new Set([...(dag.allowed_local_hosts || []), h]));
        hostList.textContent = `Allowed hosts: ${dag.allowed_local_hosts.join(", ")}`;
        addHostIn.value = "";
        if (typeof window.syncDagJson === "function") window.syncDagJson();
      },
    }, "+ Allow Local Host");
    limBox.append(_renderField("Allow Local/Private Host", addHostIn), addHostBtn, hostList);
    host.appendChild(limBox);
  }

  function _renderLlmForm(host, node) {
    const params = (node.params = node.params || {});
    const promptIn = _el("textarea", { rows: "3", placeholder: "Write prompt…", style: _inputStyle });
    promptIn.value = params.prompt || "";
    promptIn.oninput = () => { params.prompt = promptIn.value; _syncTextarea(node); };

    // Variable picker chips from upstream/other nodes
    const chipRow = _el("div", { style: "display:flex;flex-wrap:wrap;gap:4px;" });
    const otherNodes = ((window.currentDag && window.currentDag.nodes) || []).filter((n) => n.id !== node.id);
    otherNodes.forEach((on) => {
      const tok = `{{ node.${on.id}.text }}`;
      chipRow.appendChild(_el("button", {
        type: "button",
        className: "btn-outline-sm",
        style: "font-size:0.68rem;padding:2px 6px;",
        onclick: () => {
          promptIn.value = (promptIn.value ? promptIn.value + " " : "") + tok;
          params.prompt = promptIn.value;
          _syncTextarea(node);
        },
      }, `+ ${tok}`));
    });

    const tierSel = _el("select", { style: _inputStyle });
    ["reasoner", "router", "coder"].forEach((t) => {
      const o = _el("option", { value: t }, t);
      if ((params.model_tier || "reasoner") === t) o.selected = true;
      tierSel.appendChild(o);
    });
    tierSel.onchange = () => { params.model_tier = tierSel.value; _syncTextarea(node); };

    const maxTokIn = _el("input", { type: "number", value: params.max_tokens || 1024, style: _inputStyle });
    maxTokIn.oninput = () => { params.max_tokens = Number(maxTokIn.value || 1024); _syncTextarea(node); };

    const minCharsIn = _el("input", { type: "number", value: params.min_input_chars || "", placeholder: "auto (180 if external)", style: _inputStyle });
    minCharsIn.oninput = () => { params.min_input_chars = minCharsIn.value ? Number(minCharsIn.value) : undefined; _syncTextarea(node); };

    const verifyIn = _el("input", { value: typeof params.verify_against === "string" ? params.verify_against : "", placeholder: "{{ node.3.text }} (optional grounding)", style: _inputStyle });
    verifyIn.oninput = () => { params.verify_against = verifyIn.value; _syncTextarea(node); };

    const fmtSel = _el("select", { style: _inputStyle });
    [["", "Plain text"], ["captions_json", "3 Social Captions (JSON + hashtags)"]].forEach(([v, lbl]) => {
      const o = _el("option", { value: v }, lbl);
      if ((params.output_format || "") === v) o.selected = true;
      fmtSel.appendChild(o);
    });
    fmtSel.onchange = () => { params.output_format = fmtSel.value || undefined; _syncTextarea(node); };

    host.append(
      _renderField("Prompt", promptIn),
      otherNodes.length ? chipRow : _el("span"),
      _renderField("Model Tier", tierSel),
      _renderField("Max Tokens", maxTokIn),
      _renderField("Min Input Chars", minCharsIn),
      _renderField("Verify Against (no new facts)", verifyIn),
      _renderField("Output Format", fmtSel),
    );
  }

  function _renderParallelMapForm(host, node) {
    const params = (node.params = node.params || {});
    const itemsIn = _el("input", { value: Array.isArray(params.items) ? params.items.join(", ") : (params.items || ""), placeholder: "{{ node.1.items }} or a, b, c", style: _inputStyle });
    itemsIn.oninput = () => { params.items = itemsIn.value; _syncTextarea(node); };
    const concIn = _el("input", { type: "number", value: params.concurrency || 3, min: "1", max: "8", style: _inputStyle });
    concIn.oninput = () => { params.concurrency = Number(concIn.value || 3); _syncTextarea(node); };
    const errSel = _el("select", { style: _inputStyle });
    ["collect", "continue", "stop"].forEach((m) => {
      const o = _el("option", { value: m }, m);
      if ((params.on_error || "collect") === m) o.selected = true;
      errSel.appendChild(o);
    });
    errSel.onchange = () => { params.on_error = errSel.value; _syncTextarea(node); };

    const subTypeSel = _el("select", { style: _inputStyle });
    ["format_text", "llm_generate", "web_fetch"].forEach((t) => {
      const o = _el("option", { value: t }, t);
      if ((params.sub_node_type || "format_text") === t) o.selected = true;
      subTypeSel.appendChild(o);
    });
    const subParams = (params.sub_node_params = params.sub_node_params || { template: "{item}" });
    const subTplIn = _el("input", { value: subParams.template || subParams.prompt || subParams.url || "{item}", placeholder: "Use {item}", style: _inputStyle });
    const _syncSub = () => {
      const t = subTypeSel.value;
      params.sub_node_type = t;
      if (t === "llm_generate") params.sub_node_params = { prompt: subTplIn.value };
      else if (t === "web_fetch") params.sub_node_params = { url: subTplIn.value };
      else params.sub_node_params = { template: subTplIn.value };
      _syncTextarea(node);
    };
    subTypeSel.onchange = _syncSub;
    subTplIn.oninput = _syncSub;

    host.append(
      _renderField("Items List Source", itemsIn),
      _renderField("Concurrency", concIn),
      _renderField("On Item Error", errSel),
      _renderField("Sub-Step Node Type", subTypeSel),
      _renderField("Sub-Step Template / Prompt / URL", subTplIn),
    );
  }

  window.renderDagVisualInspector = function (node) {
    const host = _ensureFormsHost();
    if (!host || !node) return;
    if (node.type === "trigger_manual") _renderInputSchemaForm(host, node);
    else if (node.type === "trigger_cron") { _renderCronForm(host, node); _renderInputSchemaForm(host, node); }
    else if (node.type === "if_branch") _renderIfBranchForm(host, node);
    else if (node.type === "http_request") _renderHttpRequestForm(host, node);
    else if (node.type === "llm_generate") _renderLlmForm(host, node);
    else if (node.type === "parallel_map") _renderParallelMapForm(host, node);
    _renderOutputAndAgentSettings(host, node);
  };

  // Run History Drawer button in .dag-bottombar
  function _mountHistoryDrawer() {
    const bar = document.querySelector(".dag-bottombar");
    if (!bar || document.getElementById("btn-dag-run-history")) return;
    const btn = _el("button", { type: "button", id: "btn-dag-run-history", className: "btn-outline-sm" }, "Run History");
    btn.onclick = async () => {
      let drawer = document.getElementById("dag-history-drawer");
      if (!drawer) {
        drawer = _el("div", {
          id: "dag-history-drawer",
          style: "position:fixed;top:48px;right:12px;width:360px;max-height:78vh;overflow-y:auto;z-index:300;padding:12px;border-radius:10px;border:1px solid var(--border, rgba(128,128,128,0.35));background:var(--surface, #1e1e26);color:var(--text, #f4f4f8);box-shadow:0 12px 32px rgba(0,0,0,0.35);",
        });
        document.body.appendChild(drawer);
      }
      if (drawer._hideTimer) {
        clearTimeout(drawer._hideTimer);
        drawer._hideTimer = null;
      }
      const closeBtn = () => _el("button", { type: "button", className: "btn-outline-sm", onclick: () => { drawer.style.display = "none"; } }, "Close");
      const wfId = window.currentWorkflowId;
      if (!wfId) {
        drawer.innerHTML = "";
        const hdr = _el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;" }, "<strong>Run History</strong>");
        hdr.appendChild(closeBtn());
        drawer.appendChild(hdr);
        drawer.appendChild(_el("p", { style: "opacity:0.75;margin:0;" }, "Save or open a workflow first."));
        drawer.style.display = "block";
        drawer._hideTimer = setTimeout(() => { drawer.style.display = "none"; }, 5000);
        return;
      }
      drawer.style.display = "block";
      drawer.innerHTML = "<strong>Loading runs…</strong>";
      try {
        const { runs } = await _jsonFetch(`/api/dag/workflows/${wfId}/runs?limit=15`);
        drawer.innerHTML = "";
        const hdr = _el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;" }, "<strong>Run History</strong>");
        hdr.appendChild(closeBtn());
        drawer.appendChild(hdr);
        if (!runs || !runs.length) {
          drawer.appendChild(_el("div", { style: "opacity:0.7;" }, "No runs yet."));
          return;
        }
        runs.forEach((r) => {
          const item = _el("div", { style: "padding:8px;margin-bottom:6px;border-radius:8px;border:1px solid var(--border, rgba(128,128,128,0.25));font-size:0.75rem;" });
          const taintReasons = Array.from(new Set((r.trace || []).map((t) => t.taint_reason).filter(Boolean))).join(", ");
          item.innerHTML = `<div><strong>${r.run_id}</strong> · <em>${r.status}</em> (v${r.workflow_version || 1})</div>` +
            (taintReasons ? `<div style="opacity:0.75;">Taint: ${taintReasons}</div>` : "") +
            `<div style="opacity:0.7;margin-top:2px;">Inputs: ${JSON.stringify(r.inputs || {}).slice(0, 120)}</div>`;
          const act = _el("div", { style: "display:flex;gap:6px;margin-top:6px;" });
          act.appendChild(_el("button", {
            type: "button",
            className: "btn-outline-sm",
            onclick: async () => {
              await _jsonFetch(`/api/dag/runs/${r.run_id}/rerun`, { method: "POST" });
              btn.click();
            },
          }, "Re-run"));
          if (r.status === "unknown_outcome") {
            item.appendChild(_el("div", { style: "color:#d97706;font-size:0.72rem;margin:4px 0;" }, r.message || "Outcome unknown — this write was started before the app stopped. Do not repeat blindly."));
            act.appendChild(_el("button", {
              type: "button",
              className: "btn-outline-sm",
              onclick: async () => {
                await _jsonFetch("/api/dag/execute", { method: "POST", body: JSON.stringify({ workflow_id: wfId, run_id: r.run_id, resume_from_node: r.in_flight_node || "__resume__", in_flight_resolution: "mark_done" }) });
                btn.click();
              },
            }, "Mark done"));
            act.appendChild(_el("button", {
              type: "button",
              className: "btn-outline-sm",
              style: "color:#ef4444;",
              onclick: async () => {
                await _jsonFetch("/api/dag/execute", { method: "POST", body: JSON.stringify({ workflow_id: wfId, run_id: r.run_id, resume_from_node: r.in_flight_node || "__resume__", in_flight_resolution: "retry" }) });
                btn.click();
              },
            }, "Retry"));
          } else if (r.status === "interrupted" || r.status === "awaiting_approval") {
            act.appendChild(_el("button", {
              type: "button",
              className: "btn-outline-sm",
              onclick: async () => {
                const paused = (r.trace || []).find((t) => t.status === "awaiting_approval" || t.status === "failed")?.node_id || (r.status === "interrupted" ? "__resume__" : "1");
                await _jsonFetch("/api/dag/execute", { method: "POST", body: JSON.stringify({ workflow_id: wfId, run_id: r.run_id, resume_from_node: paused }) });
                btn.click();
              },
            }, "Resume"));
            act.appendChild(_el("button", {
              type: "button",
              className: "btn-outline-sm",
              style: "color:#ef4444;",
              onclick: async () => {
                await _jsonFetch(`/api/dag/runs/${r.run_id}/discard`, { method: "POST" });
                btn.click();
              },
            }, "Discard"));
          }
          item.appendChild(act);
          drawer.appendChild(item);
        });
      } catch (e) {
        drawer.innerHTML = "";
        const hdr = _el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;" }, "<strong>Run History</strong>");
        hdr.appendChild(closeBtn());
        drawer.appendChild(hdr);
        drawer.appendChild(_el("div", { style: "color:#f87171;font-size:0.8rem;" }, `Error: ${e.message}`));
      }
    };
    bar.appendChild(btn);
  }

  document.addEventListener("DOMContentLoaded", _mountHistoryDrawer);
  setTimeout(_mountHistoryDrawer, 800);
})();

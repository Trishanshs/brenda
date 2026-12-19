/* Shared Interactive Builder Widget for Finch OS (Ledger + Draft) */
(function (global) {
  'use strict';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function renderMdLite(str) {
    return esc(str).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  }

  function apiBase() {
    if (global.API_BASE_URL) return global.API_BASE_URL;
    if (global.location && global.location.origin && global.location.origin.startsWith('http')) {
      return '';
    }
    return 'http://127.0.0.1:8000';
  }

  async function apiJson(path, opts) {
    const res = await fetch(apiBase() + path, {
      headers: { 'Content-Type': 'application/json' },
      ...opts,
    });
    if (!res.ok) {
      const txt = await res.text().catch(() => res.statusText);
      throw new Error(txt || `HTTP ${res.status}`);
    }
    return res.json();
  }

  /**
   * Launch an interactive builder card inside `containerEl`.
   * @param {Object} cfg
   * @param {'ledger'|'draft'} cfg.target
   * @param {string} cfg.prompt
   * @param {string|number|null} [cfg.activeId]
   * @param {HTMLElement} cfg.containerEl
   * @param {Function} [cfg.onComplete]
   * @param {Function} [cfg.onUndo]
   * @param {Function} [cfg.onFollowUp]
   */
  async function start(cfg) {
    const {
      target,
      prompt,
      activeId = null,
      containerEl,
      onStepDone,
      onComplete,
      onUndo,
      onFollowUp,
    } = cfg || {};

    if (!containerEl || !prompt) return;

    const card = document.createElement('div');
    card.className = 'fb-card';
    containerEl.appendChild(card);
    card.scrollIntoView({ behavior: 'smooth', block: 'end' });

    const state = {
      target,
      prompt,
      activeId,
      answers: {},
      sourceIds: { brain_doc_ids: [], ledger_table_ids: [], draft_doc_ids: [] },
      plan: null,
      undoToken: null,
    };

    function setLoading(label) {
      card.innerHTML = `
        <div class="fb-header">
          <span class="fb-badge"><span class="fb-dot"></span> ${esc(label)}</span>
        </div>
      `;
    }

    function showError(msg) {
      card.innerHTML = `<div class="fb-error">Builder error: ${esc(msg)}</div>`;
    }

    // ── Stage 1: Clarify ──
    try {
      setLoading('Collecting info…');
      const clarify = await apiJson('/api/builder/clarify', {
        method: 'POST',
        body: JSON.stringify({ target, prompt, active_id: activeId }),
      });

      if (clarify.needs_clarification && Array.isArray(clarify.questions) && clarify.questions.length) {
        renderClarify(clarify.questions);
      } else {
        await loadPlan();
      }
    } catch (err) {
      showError(err.message);
    }

    function renderClarify(questions) {
      let html = `
        <div class="fb-header">
          <span class="fb-badge"><span class="fb-dot"></span> Collecting info…</span>
        </div>
      `;
      questions.forEach((q, qi) => {
        const qId = esc(q.id || `q${qi}`);
        html += `<div class="fb-q-block" data-qid="${qId}">
          <div class="fb-q-label">${qi + 1}. ${esc(q.question)}</div>
          <div class="fb-opt-list">`;
        (q.options || []).forEach((opt, oi) => {
          const checked = oi === 0 ? 'checked' : '';
          html += `
            <label class="fb-opt">
              <input type="radio" name="fb_q_${qId}" value="${esc(opt)}" ${checked} />
              <span>${esc(opt)}</span>
            </label>`;
        });
        if (q.allow_other !== false) {
          html += `
            <label class="fb-opt">
              <input type="radio" name="fb_q_${qId}" value="__other__" />
              <span>Other</span>
            </label>
            <input type="text" class="fb-other-input" placeholder="Specify custom answer…" style="display:none;" />`;
        }
        html += `</div></div>`;
      });

      html += `
        <div class="fb-actions">
          <button type="button" class="fb-btn ghost" data-fb-cancel>Cancel</button>
          <div class="fb-btn-group">
            <button type="button" class="fb-btn" data-fb-skip>Skip</button>
            <button type="button" class="fb-btn primary" data-fb-next>Next →</button>
          </div>
        </div>
      `;
      card.innerHTML = html;

      // Toggle "Other" input visibility
      card.querySelectorAll('.fb-q-block').forEach((blk) => {
        const otherInput = blk.querySelector('.fb-other-input');
        blk.querySelectorAll('input[type="radio"]').forEach((r) => {
          r.addEventListener('change', () => {
            if (otherInput) {
              otherInput.style.display = r.value === '__other__' && r.checked ? 'block' : 'none';
              if (r.value === '__other__' && r.checked) otherInput.focus();
            }
          });
        });
      });

      card.querySelector('[data-fb-cancel]')?.addEventListener('click', () => card.remove());
      card.querySelector('[data-fb-skip]')?.addEventListener('click', () => loadPlan());
      card.querySelector('[data-fb-next]')?.addEventListener('click', () => {
        const ans = {};
        card.querySelectorAll('.fb-q-block').forEach((blk) => {
          const qid = blk.getAttribute('data-qid');
          const sel = blk.querySelector('input[type="radio"]:checked');
          if (sel) {
            if (sel.value === '__other__') {
              const txt = blk.querySelector('.fb-other-input')?.value?.trim();
              if (txt) ans[qid] = txt;
            } else {
              ans[qid] = sel.value;
            }
          }
        });
        state.answers = ans;
        loadPlan();
      });
    }

    // ── Stage 2: Plan & Approve (+ Sources) ──
    async function loadPlan() {
      try {
        setLoading(state.target === 'ledger' ? 'Designing model (Tier 2 Reasoner)…' : 'Planning build (Tier 2)…');
        const plan = await apiJson('/api/builder/plan', {
          method: 'POST',
          body: JSON.stringify({
            target: state.target,
            prompt: state.prompt,
            answers: state.answers,
            source_ids: state.sourceIds,
            active_id: state.activeId,
          }),
        });
        state.plan = plan;
        renderPlan(plan);
      } catch (err) {
        showError(err.message);
      }
    }

    function renderPlan(plan) {
      const stepsHtml = (plan.steps || [])
        .map(
          (s, i) => `
          <div class="fb-step" data-step-id="${esc(s.id)}" data-status="pending">
            <span class="fb-step-num">${i + 1}</span>
            <div class="fb-step-body">
              <div class="fb-step-title">${esc(s.title)}</div>
              ${s.detail ? `<div class="fb-step-detail">${esc(s.detail)}</div>` : ''}
            </div>
          </div>`
        )
        .join('');

      const selectedPills = [
        ...state.sourceIds.brain_doc_ids.map((id) => `Brain: ${id}`),
        ...state.sourceIds.ledger_table_ids.map((id) => `Ledger #${id}`),
        ...state.sourceIds.draft_doc_ids.map((id) => `Draft`),
      ];

      card.innerHTML = `
        <div class="fb-header">
          <span class="fb-badge">Plan ready</span>
          <button type="button" class="fb-btn" data-fb-sources>+ Add sources</button>
        </div>
        ${plan.thoughts ? `<details class="fb-thoughts"><summary>Model thoughts</summary><p>${esc(plan.thoughts)}</p></details>` : ''}
        <div>
          <div class="fb-title">${esc(plan.title)}</div>
          <p class="fb-summary">${esc(plan.summary)}</p>
        </div>
        ${selectedPills.length ? `<div class="fb-source-pills">${selectedPills.map((p) => `<span class="fb-source-pill">${esc(p)}</span>`).join('')}</div>` : ''}
        <div class="fb-sources-slot"></div>
        <div class="fb-steps">${stepsHtml}</div>
        <div class="fb-actions">
          <button type="button" class="fb-btn ghost" data-fb-cancel>Cancel</button>
          <button type="button" class="fb-btn primary" data-fb-approve>Approve &amp; Build</button>
        </div>
      `;

      card.querySelector('[data-fb-cancel]')?.addEventListener('click', () => card.remove());
      card.querySelector('[data-fb-approve]')?.addEventListener('click', () => executePlan());
      card.querySelector('[data-fb-sources]')?.addEventListener('click', () => toggleSourcesPicker());
    }

    async function toggleSourcesPicker() {
      const slot = card.querySelector('.fb-sources-slot');
      if (!slot) return;
      if (slot.innerHTML.trim()) {
        slot.innerHTML = '';
        return;
      }
      slot.innerHTML = `<div class="fb-sources-panel">Loading sources…</div>`;
      try {
        const srcs = await apiJson('/api/builder/sources', { method: 'GET' });
        let html = `<div class="fb-sources-panel">`;

        const addGroup = (title, items, key, isNum) => {
          if (!items || !items.length) return;
          html += `<div><div class="fb-source-group-title">${esc(title)}</div>`;
          items.forEach((it) => {
            const val = String(it.id);
            const checked = state.sourceIds[key].map(String).includes(val) ? 'checked' : '';
            html += `<label class="fb-source-item">
              <input type="checkbox" data-src-key="${key}" data-src-num="${isNum ? '1' : '0'}" value="${esc(val)}" ${checked} />
              <span>${esc(it.title)}</span>
            </label>`;
          });
          html += `</div>`;
        };

        addGroup('Brain Docs', srcs.brain_docs, 'brain_doc_ids', false);
        addGroup('Ledger Tables', srcs.ledger_tables, 'ledger_table_ids', true);
        addGroup('Draft Docs', srcs.draft_docs, 'draft_doc_ids', false);

        if (!srcs.brain_docs?.length && !srcs.ledger_tables?.length && !srcs.draft_docs?.length) {
          html += `<div class="fb-summary">No sources available yet.</div>`;
        }
        html += `<div class="fb-actions"><button type="button" class="fb-btn primary" data-fb-apply-sources>Apply &amp; Re-plan</button></div></div>`;
        slot.innerHTML = html;

        slot.querySelector('[data-fb-apply-sources]')?.addEventListener('click', () => {
          const next = { brain_doc_ids: [], ledger_table_ids: [], draft_doc_ids: [] };
          slot.querySelectorAll('input[type="checkbox"]:checked').forEach((cb) => {
            const k = cb.getAttribute('data-src-key');
            const isNum = cb.getAttribute('data-src-num') === '1';
            next[k].push(isNum ? Number(cb.value) : cb.value);
          });
          state.sourceIds = next;
          loadPlan();
        });
      } catch (err) {
        slot.innerHTML = `<div class="fb-error">Could not load sources: ${esc(err.message)}</div>`;
      }
    }

    // ── Stage 3: Live Execution (SSE) ──
    async function executePlan() {
      if (!state.plan) return;
      const badge = card.querySelector('.fb-badge');
      if (badge) badge.innerHTML = `<span class="fb-dot"></span> Building…`;
      card.querySelector('.fb-actions')?.remove();
      card.querySelector('[data-fb-sources]')?.remove();

      try {
        const res = await fetch(apiBase() + '/api/builder/execute', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ plan_id: state.plan.plan_id }),
        });
        if (!res.ok || !res.body) {
          throw new Error(`HTTP ${res.status}`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const chunks = buffer.split('\n\n');
          buffer = chunks.pop() || '';

          for (const chunk of chunks) {
            const line = chunk.split('\n').find((l) => l.startsWith('data: '));
            if (!line) continue;
            let evt;
            try {
              evt = JSON.parse(line.slice(6));
            } catch (_) {
              continue;
            }
            handleSseEvent(evt);
          }
        }
      } catch (err) {
        showError(err.message);
      }
    }

    function handleSseEvent(evt) {
      if (evt.type === 'step_start') {
        const el = card.querySelector(`.fb-step[data-step-id="${CSS.escape(String(evt.step_id))}"]`);
        if (el) el.setAttribute('data-status', 'running');
      } else if (evt.type === 'step_done') {
        const el = card.querySelector(`.fb-step[data-step-id="${CSS.escape(String(evt.step_id))}"]`);
        if (el) {
          el.setAttribute('data-status', 'done');
          const num = el.querySelector('.fb-step-num');
          if (num) num.innerHTML = '<i class="ph ph-check" aria-hidden="true"></i>';
        }
        if (typeof onStepDone === 'function') {
          onStepDone(evt);
        }
      } else if (evt.type === 'error') {
        showError(evt.message || 'Execution failed');
      } else if (evt.type === 'complete') {
        state.undoToken = evt.undo_token;
        renderComplete(evt);
        if (typeof onComplete === 'function') {
          onComplete(evt);
        }
      }
    }

    // ── Stage 4: Summary, Undo & Follow-ups ──
    function renderComplete(evt) {
      const bullets = (evt.summary || []).map((b) => `<li>${renderMdLite(b)}</li>`).join('');
      const chips = (evt.follow_ups || [])
        .map((f) => `<button type="button" class="fb-chip" data-fb-followup="${esc(f)}">${esc(f)}</button>`)
        .join('');

      card.innerHTML = `
        <div class="fb-header">
          <span class="fb-badge" style="color:#34d399;"><i class="ph ph-check" aria-hidden="true"></i> Complete</span>
          ${evt.undo_token ? `<button type="button" class="fb-btn" data-fb-undo>Undo</button>` : ''}
        </div>
        <div class="fb-title">${esc(state.plan?.title || 'Build Complete')}</div>
        ${bullets ? `<ul class="fb-bullets">${bullets}</ul>` : ''}
        ${chips ? `<div class="fb-chips">${chips}</div>` : ''}
      `;

      const undoBtn = card.querySelector('[data-fb-undo]');
      if (undoBtn) {
        undoBtn.addEventListener('click', async () => {
          undoBtn.disabled = true;
          undoBtn.textContent = 'Undoing…';
          try {
            const res = await apiJson('/api/builder/undo', {
              method: 'POST',
              body: JSON.stringify({ undo_token: state.undoToken }),
            });
            undoBtn.textContent = 'Undone';
            if (typeof onUndo === 'function') onUndo(res);
          } catch (err) {
            undoBtn.disabled = false;
            undoBtn.textContent = 'Undo';
            showError(err.message);
          }
        });
      }

      card.querySelectorAll('[data-fb-followup]').forEach((chip) => {
        chip.addEventListener('click', () => {
          const text = chip.getAttribute('data-fb-followup');
          if (typeof onFollowUp === 'function') {
            onFollowUp(text);
          } else {
            start({ ...cfg, prompt: text });
          }
        });
      });
    }

    return card;
  }

  global.FinchBuilder = { start };
})(window);

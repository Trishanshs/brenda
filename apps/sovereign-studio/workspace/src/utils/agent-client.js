import { useState } from 'react';

let cachedWorkingBaseUrl = null;

/**
 * Executes a DAG workflow by ID.
 * @param {string} workflowId - The ID of the workflow to run.
 * @param {object} inputData - Optional payload mapping to DAG Webhook inputs.
 * @returns {Promise<any>}
 */
export async function executeWorkflow(workflowId, inputData = {}) {
  // Prevent duplicate concurrent submissions
  const lockKey = `_finch_wf_lock_${workflowId}`;
  if (window[lockKey]) return;
  window[lockKey] = true;

  // Create or retrieve toast notification container
  let toastContainer = document.getElementById('finch-toast-container');
  if (!toastContainer) {
    toastContainer = document.createElement('div');
    toastContainer.id = 'finch-toast-container';
    toastContainer.className = 'fixed bottom-4 right-4 z-50 flex flex-col gap-2 pointer-events-none';
    document.body.appendChild(toastContainer);
  }
  
  const toast = document.createElement('div');
  toast.className = 'bg-slate-900 border border-slate-700 text-white px-4 py-3 rounded shadow-lg text-sm transition-all transform duration-300 translate-y-10 opacity-0 max-w-md';
  toast.innerHTML = `<div class="flex items-center gap-2"><svg class="animate-spin h-4 w-4 text-[#BAFF00]" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg> <span>Running workflow <b>${workflowId}</b>...</span></div>`;
  toastContainer.appendChild(toast);
  
  requestAnimationFrame(() => {
    toast.classList.remove('translate-y-10', 'opacity-0');
  });

  try {
    console.log(`[Finch Bridge] Triggering workflow ${workflowId}...`, inputData);

    const candidateBases = [
      cachedWorkingBaseUrl,
      'http://127.0.0.1:18102',
      'http://127.0.0.1:18103',
      'http://127.0.0.1:18101',
      'http://127.0.0.1:18104'
    ].filter(Boolean);

    let response = null;
    let lastError = null;

    for (const base of candidateBases) {
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 60000);
        const res = await fetch(`${base}/api/automator/run-by-id/${workflowId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: inputData }),
          signal: controller.signal
        });
        clearTimeout(timeoutId);
        if (res.ok) {
          response = res;
          cachedWorkingBaseUrl = base;
          break;
        } else if (res.status === 404 || res.status === 500) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || errData.message || `Server responded with ${res.status}`);
        }
      } catch (err) {
        lastError = err;
      }
    }

    // Dismiss loading toast
    toast.classList.add('opacity-0');
    setTimeout(() => toast.remove(), 300);

    if (!response) {
      throw lastError || new Error(`Could not connect to workflow execution server`);
    }

    const data = await response.json();
    console.log(`[Finch Bridge] Result for ${workflowId}:`, data);
    
    // Show Result Modal
    showResultModal(data);
    
    return data;
  } catch (error) {
    console.error(`[Finch Bridge] Error executing workflow ${workflowId}:`, error);
    
    // Dismiss loading toast
    toast.classList.add('opacity-0');
    setTimeout(() => toast.remove(), 300);

    // Show error toast
    const errToast = document.createElement('div');
    errToast.className = 'bg-red-900 border border-red-700 text-white px-4 py-3 rounded shadow-lg text-sm fixed bottom-4 right-4 z-50 transition-all max-w-md opacity-0 translate-y-2';
    errToast.innerHTML = `<div class="flex items-center gap-2">
      <svg class="h-4 w-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
      <span>Failed to execute <b>${workflowId}</b>: ${error.message || 'Connection error'}</span>
    </div>`;
    document.body.appendChild(errToast);
    setTimeout(() => errToast.classList.remove('opacity-0', 'translate-y-2'), 10);
    setTimeout(() => {
      errToast.classList.add('opacity-0');
      setTimeout(() => errToast.remove(), 300);
    }, 4000);
    
    throw error;
  } finally {
    window[lockKey] = false;
  }
}

/**
 * Standard React hook for Agent integration.
 */
export function useAgent(workflowId) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const execute = async (inputData = {}) => {
    setLoading(true);
    setError(null);
    try {
      const result = await executeWorkflow(workflowId, inputData);
      setData(result);
      return result;
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return { execute, data, loading, error };
}

/**
 * Shows a clean modal with the workflow result
 */
function showResultModal(data) {
  let modal = document.getElementById('finch-result-modal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'finch-result-modal';
    modal.className = 'fixed inset-0 z-[9999] bg-black/60 backdrop-blur-sm flex items-center justify-center p-4 opacity-0 transition-opacity duration-300';
    
    const content = document.createElement('div');
    content.className = 'bg-[#121216] border border-[#272730] text-white rounded-2xl shadow-2xl w-full max-w-2xl flex flex-col overflow-hidden transform scale-95 transition-transform duration-300';
    
    const header = document.createElement('div');
    header.className = 'flex items-center justify-between px-6 py-4 border-b border-[#272730] bg-[#18181f]';
    header.innerHTML = `
      <div class="flex items-center gap-3">
        <div class="w-8 h-8 rounded-full bg-emerald-500/20 flex items-center justify-center text-emerald-400">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path></svg>
        </div>
        <div>
          <h3 id="finch-modal-title" class="font-bold text-white text-base m-0">Workflow Executed</h3>
          <p class="text-xs text-gray-400 m-0">DAG Graph Completed Successfully</p>
        </div>
      </div>
      <button id="finch-close-modal" class="text-gray-400 hover:text-white transition-colors p-1.5 rounded-lg hover:bg-[#272730] cursor-pointer">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
      </button>
    `;
    
    const body = document.createElement('div');
    body.id = 'finch-result-body';
    body.className = 'p-6 bg-[#121216] overflow-y-auto max-h-[60vh] text-sm text-gray-200';
    
    content.appendChild(header);
    content.appendChild(body);
    modal.appendChild(content);
    document.body.appendChild(modal);
    
    document.getElementById('finch-close-modal').onclick = () => {
      modal.classList.add('opacity-0');
      content.classList.replace('scale-100', 'scale-95');
      setTimeout(() => { modal.style.display = 'none'; }, 300);
    };
    
    modal.onclick = (e) => {
      if (e.target === modal) {
        modal.classList.add('opacity-0');
        content.classList.replace('scale-100', 'scale-95');
        setTimeout(() => { modal.style.display = 'none'; }, 300);
      }
    };
  }
  
  const bodyEl = document.getElementById('finch-result-body');
  const titleEl = document.getElementById('finch-modal-title');
  
  let displayContent = null;
  let customTitle = 'Workflow Completed';

  if (data && data.context && data.context.node) {
    const nodes = data.context.node;
    const nodeKeys = Object.keys(nodes).sort((a, b) => Number(b) - Number(a));
    
    for (const key of nodeKeys) {
      const n = nodes[key];
      if (n && n.message) {
        displayContent = n.message;
        if (n.title) customTitle = n.title;
        break;
      }
      if (n && n.response && typeof n.response === 'string') {
        displayContent = n.response;
        break;
      }
    }
  }

  if (!displayContent) {
    displayContent = data.result || data.message || data.output || data;
  }

  if (titleEl) titleEl.textContent = customTitle;
  
  let formattedHtml = '';
  if (typeof displayContent === 'string') {
    const safeText = displayContent.replace(/</g, '&lt;').replace(/>/g, '&gt;');
    formattedHtml = `<div class="whitespace-pre-wrap font-sans leading-relaxed text-gray-200">${safeText}</div>`;
  } else {
    formattedHtml = `<pre class="bg-[#18181f] p-4 rounded-xl text-xs text-gray-300 font-mono overflow-x-auto border border-[#272730]">${JSON.stringify(displayContent, null, 2)}</pre>`;
  }
  
  bodyEl.innerHTML = formattedHtml;
  modal.style.display = 'flex';
  
  setTimeout(() => {
    modal.classList.remove('opacity-0');
    modal.querySelector('.transform').classList.replace('scale-95', 'scale-100');
  }, 10);
}

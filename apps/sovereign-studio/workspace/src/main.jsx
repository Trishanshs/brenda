import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { executeWorkflow } from './utils/agent-client.js'
import html2canvas from 'html2canvas';
// --- Canvas Selection Engine ---
let currentSelectedElement = null;
let currentHoveredElement = null;

// UI Overlay Container
const overlayContainer = document.createElement('div');
overlayContainer.style.position = 'absolute';
overlayContainer.style.top = '0';
overlayContainer.style.left = '0';
overlayContainer.style.width = '100%';
overlayContainer.style.height = '100%';
overlayContainer.style.pointerEvents = 'none';
overlayContainer.style.zIndex = '9999';
document.body.appendChild(overlayContainer);

// Selection Pill
const selectionPill = document.createElement('div');
selectionPill.style.position = 'absolute';
selectionPill.style.display = 'none';
selectionPill.style.backgroundColor = '#ff7759';
selectionPill.style.color = 'white';
selectionPill.style.fontSize = '10px';
selectionPill.style.fontWeight = 'bold';
selectionPill.style.fontFamily = 'monospace';
selectionPill.style.padding = '2px 6px';
selectionPill.style.borderRadius = '4px 4px 0 0';
selectionPill.style.pointerEvents = 'auto';
selectionPill.style.cursor = 'default';
selectionPill.style.boxShadow = '0 -2px 4px rgba(0,0,0,0.1)';
selectionPill.style.transform = 'translateY(-100%)';
selectionPill.innerHTML = `
  <div style="display:flex; align-items:center; gap:6px;">
    <span class="pill-tagname">div</span>
    <div style="width:1px; height:10px; background:rgba(255,255,255,0.3);"></div>
    <div style="display:flex; gap:4px;">
      <svg style="width:12px; height:12px; cursor:pointer;" class="btn-parent" title="Select parent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="18 15 12 9 6 15"></polyline></svg>
      <svg style="width:12px; height:12px; cursor:pointer;" class="btn-dup" title="Duplicate" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
      <svg style="width:12px; height:12px; cursor:pointer;" class="btn-del" title="Delete" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
    </div>
  </div>
`;
overlayContainer.appendChild(selectionPill);

// Measurement Lines
const measureLines = document.createElement('div');
measureLines.style.position = 'absolute';
measureLines.style.top = '0';
measureLines.style.left = '0';
measureLines.style.width = '100%';
measureLines.style.height = '100%';
measureLines.style.display = 'none';
overlayContainer.appendChild(measureLines);

function updateSelectionPill() {
  if (currentSelectedElement) {
    const rect = currentSelectedElement.getBoundingClientRect();
    selectionPill.style.display = 'block';
    selectionPill.style.left = `${rect.left + window.scrollX}px`;
    selectionPill.style.top = `${rect.top + window.scrollY}px`;
    selectionPill.querySelector('.pill-tagname').textContent = currentSelectedElement.tagName.toLowerCase();
  } else {
    selectionPill.style.display = 'none';
  }
}

window.addEventListener('scroll', () => {
  updateSelectionPill();
  window.parent.postMessage({ type: 'CANVAS_SCROLL', scrollX: window.scrollX, scrollY: window.scrollY }, '*');
}, { passive: true });
window.addEventListener('resize', updateSelectionPill);

selectionPill.querySelector('.btn-parent').addEventListener('click', (e) => {
  e.stopPropagation();
  if (currentSelectedElement) {
    const parent = currentSelectedElement.parentElement?.closest('[data-ast-id]');
    if (parent) {
      const astId = parent.getAttribute('data-ast-id');
      window.parent.postMessage({ type: 'LAYER_ACTION', action: 'parent', astId }, '*');
    }
  }
});
selectionPill.querySelector('.btn-del').addEventListener('click', (e) => {
  e.stopPropagation();
  if (currentSelectedElement) {
    const astId = currentSelectedElement.getAttribute('data-ast-id');
    window.parent.postMessage({ type: 'LAYER_ACTION', action: 'delete', astId }, '*');
  }
});
selectionPill.querySelector('.btn-dup').addEventListener('click', (e) => {
  e.stopPropagation();
  if (currentSelectedElement) {
    const astId = currentSelectedElement.getAttribute('data-ast-id');
    window.parent.postMessage({ type: 'LAYER_ACTION', action: 'duplicate', astId }, '*');
  }
});

// Forward global shortcuts from canvas iframe to parent
document.addEventListener('keydown', (e) => {
  const isTyping = e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT' || e.target.isContentEditable);
  if (isTyping) return;

  const isMetaOrCtrl = e.metaKey || e.ctrlKey;
  if (isMetaOrCtrl) {
    const keyLower = e.key.toLowerCase();
    if (keyLower === 'z' || keyLower === 'y' || keyLower === 'd' || keyLower === 'k' || keyLower === '/') {
      e.preventDefault();
      window.parent.postMessage({
        type: 'KEY_EVENT',
        key: e.key,
        code: e.code,
        metaKey: e.metaKey,
        ctrlKey: e.ctrlKey,
        shiftKey: e.shiftKey
      }, '*');
      return;
    }
  }

  if (e.key === 'Delete' || e.key === 'Backspace') {
    e.preventDefault();
    window.parent.postMessage({
      type: 'KEY_EVENT',
      key: e.key,
      code: e.code,
      metaKey: false,
      ctrlKey: false,
      shiftKey: false
    }, '*');
    return;
  }

  if (e.key === 'Escape') {
    window.parent.postMessage({
      type: 'KEY_EVENT',
      key: 'Escape',
      code: 'Escape'
    }, '*');
  }
});

window.addEventListener('message', (e) => {
  if (e.data && e.data.type === 'RESTORE_SCROLL') {
    window.scrollTo(e.data.scrollX || 0, e.data.scrollY || 0);
  }
});

let isAltDown = false;

document.addEventListener('keydown', (e) => {
  if (e.key === 'Alt') {
    isAltDown = true;
    updateMeasurements();
  }
});
document.addEventListener('keyup', (e) => {
  if (e.key === 'Alt') {
    isAltDown = false;
    updateMeasurements();
  }
});

function drawMeasurement(x1, y1, x2, y2, value) {
  const line = document.createElement('div');
  line.style.position = 'absolute';
  line.style.backgroundColor = '#ec4899'; // pink-500
  
  const isHorizontal = y1 === y2;
  if (isHorizontal) {
    const left = Math.min(x1, x2);
    const width = Math.abs(x1 - x2);
    line.style.left = `${left}px`;
    line.style.top = `${y1}px`;
    line.style.width = `${width}px`;
    line.style.height = '1px';
    
    const label = document.createElement('div');
    label.style.position = 'absolute';
    label.style.left = `${left + width/2}px`;
    label.style.top = `${y1 - 10}px`;
    label.style.transform = 'translate(-50%, -50%)';
    label.style.backgroundColor = '#ec4899';
    label.style.color = 'white';
    label.style.fontSize = '8px';
    label.style.padding = '1px 4px';
    label.style.borderRadius = '2px';
    label.textContent = `${Math.round(value)}px`;
    measureLines.appendChild(label);
  } else {
    const top = Math.min(y1, y2);
    const height = Math.abs(y1 - y2);
    line.style.left = `${x1}px`;
    line.style.top = `${top}px`;
    line.style.width = '1px';
    line.style.height = `${height}px`;
    
    const label = document.createElement('div');
    label.style.position = 'absolute';
    label.style.left = `${x1 + 10}px`;
    label.style.top = `${top + height/2}px`;
    label.style.transform = 'translate(-50%, -50%)';
    label.style.backgroundColor = '#ec4899';
    label.style.color = 'white';
    label.style.fontSize = '8px';
    label.style.padding = '1px 4px';
    label.style.borderRadius = '2px';
    label.textContent = `${Math.round(value)}px`;
    measureLines.appendChild(label);
  }
  measureLines.appendChild(line);
}

function updateMeasurements() {
  measureLines.innerHTML = '';
  if (!isAltDown || !currentSelectedElement || !currentHoveredElement || currentSelectedElement === currentHoveredElement) {
    measureLines.style.display = 'none';
    return;
  }
  measureLines.style.display = 'block';
  
  const r1 = currentSelectedElement.getBoundingClientRect();
  const r2 = currentHoveredElement.getBoundingClientRect();
  
  const cx1 = r1.left + r1.width/2;
  const cy1 = r1.top + r1.height/2;
  
  const sx = window.scrollX;
  const sy = window.scrollY;

  if (r2.top < r1.top) {
    drawMeasurement(cx1 + sx, r2.bottom + sy, cx1 + sx, r1.top + sy, r1.top - r2.bottom);
  } else if (r2.top > r1.bottom) {
    drawMeasurement(cx1 + sx, r1.bottom + sy, cx1 + sx, r2.top + sy, r2.top - r1.bottom);
  }
  
  if (r2.left < r1.left) {
    drawMeasurement(r2.right + sx, cy1 + sy, r1.left + sx, cy1 + sy, r1.left - r2.right);
  } else if (r2.left > r1.right) {
    drawMeasurement(r1.right + sx, cy1 + sy, r2.left + sx, cy1 + sy, r2.left - r1.right);
  }
}

function selectElement(target, shouldScroll = false) {
  if (target) {
    if (currentSelectedElement && currentSelectedElement !== target) {
      currentSelectedElement.style.outline = '';
      currentSelectedElement.style.outlineOffset = '';
    }
    if (currentHoveredElement && currentHoveredElement !== target) {
      currentHoveredElement.style.outline = '';
    }
    
    target.style.outline = '2px solid #ff7759';
    target.style.outlineOffset = '-2px';
    currentSelectedElement = target;
    updateSelectionPill();
    
    if (shouldScroll) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    const classNameStr = typeof target.className === 'string' ? target.className : (target.className?.baseVal || '');
    let textContentStr = null;
    const tagName = target.tagName.toLowerCase();
    if (['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'span', 'button', 'a', 'label', 'li', 'strong', 'em', 'b', 'i', 'td', 'th'].includes(tagName)) {
      textContentStr = target.innerHTML;
    }

    window.parent.postMessage({
      type: 'AST_SELECT',
      astId: target.getAttribute('data-ast-id'),
      className: classNameStr,
      tagName: tagName,
      src: tagName === 'img' ? target.getAttribute('src') : null,
      textContent: textContentStr,
      workflowId: target.getAttribute('data-workflow-id') || (target.closest('[data-workflow-id]')?.getAttribute('data-workflow-id')) || ''
    }, '*');
  } else {
    if (currentSelectedElement) {
      currentSelectedElement.style.outline = '';
      currentSelectedElement.style.outlineOffset = '';
      currentSelectedElement = null;
      updateSelectionPill();
    }
    window.parent.postMessage({
      type: 'AST_SELECT',
      astId: null,
      className: '',
      tagName: '',
      src: null,
      textContent: null,
      workflowId: ''
    }, '*');
  }
}

document.addEventListener('click', (e) => {
  const target = e.target.closest('[data-ast-id]');
  if (target) {
    e.preventDefault();
    e.stopPropagation();
    selectElement(target);
  } else {
    selectElement(null);
  }
}, true);

// Inline text editing (double-click) - SB-44
document.addEventListener('dblclick', (e) => {
  const target = e.target.closest('[data-ast-id]');
  if (!target) return;
  const tagName = target.tagName.toLowerCase();
  const isTextElement = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'span', 'button', 'a', 'label', 'li'].includes(tagName);
  if (!isTextElement || target.children.length > 0) return;

  e.preventDefault();
  e.stopPropagation();

  const originalText = target.innerText;
  target.contentEditable = 'true';
  target.focus();
  target.style.outline = '2px dashed #ff7759';

  let committed = false;
  const commit = () => {
    if (committed) return;
    committed = true;
    target.contentEditable = 'false';
    target.style.outline = '2px solid #ff7759';
    const newText = target.innerText;
    if (newText !== originalText) {
      window.parent.postMessage({
        type: 'TEXT_CHANGE',
        astId: target.getAttribute('data-ast-id'),
        text: newText
      }, '*');
    }
  };

  const cancel = () => {
    if (committed) return;
    committed = true;
    target.contentEditable = 'false';
    target.style.outline = '2px solid #ff7759';
    target.innerText = originalText;
  };

  const handleBlur = () => {
    commit();
    target.removeEventListener('blur', handleBlur);
    target.removeEventListener('keydown', handleKeyDown);
  };

  const handleKeyDown = (ke) => {
    if (ke.key === 'Enter' && !ke.shiftKey) {
      ke.preventDefault();
      commit();
      target.blur();
    } else if (ke.key === 'Escape') {
      ke.preventDefault();
      cancel();
      target.blur();
    }
  };

  target.addEventListener('blur', handleBlur);
  target.addEventListener('keydown', handleKeyDown);
}, true);

// Right-click context menu forwarder on canvas elements - SB-23, SB-42
document.addEventListener('contextmenu', (e) => {
  const target = e.target.closest('[data-ast-id]');
  if (target) {
    e.preventDefault();
    selectElement(target);
    window.parent.postMessage({
      type: 'CANVAS_CONTEXT_MENU',
      astId: target.getAttribute('data-ast-id'),
      clientX: e.clientX,
      clientY: e.clientY
    }, '*');
  }
});

window.addEventListener('message', (e) => {
  if (e.data && e.data.type === 'SELECT_AST_NODE') {
    const target = document.querySelector(`[data-ast-id="${e.data.astId}"]`);
    if (target) {
      selectElement(target, true);
    }
  } else if (e.data && e.data.type === 'SELECT_PARENT_NODE') {
    const start = currentSelectedElement || (e.data.astId && document.querySelector(`[data-ast-id="${e.data.astId}"]`));
    if (start) {
      const parent = start.parentElement?.closest('[data-ast-id]');
      if (parent) {
        selectElement(parent, true);
      }
    }
  } else if (e.data && e.data.type === 'UPDATE_CLASS') {
    const target = document.querySelector(`[data-ast-id="${e.data.astId}"]`);
    if (target) {
      if (typeof target.className === 'string') {
        target.className = e.data.className;
      } else if (target.className?.baseVal !== undefined) {
        target.className.baseVal = e.data.className;
      }
    }
  } else if (e.data && e.data.type === 'UPDATE_TEXT') {
    const target = document.querySelector(`[data-ast-id="${e.data.astId}"]`);
    if (target) {
      target.innerText = e.data.textContent;
    }
  } else if (e.data && e.data.type === 'UPDATE_ATTR') {
    const target = document.querySelector(`[data-ast-id="${e.data.astId}"]`);
    if (target) {
      target.setAttribute(e.data.attrName, e.data.attrValue);
    }
  } else if (e.data && e.data.type === 'REQUEST_SCREENSHOT') {
    // Hide selection outlines before capturing
    const prevSelected = currentSelectedElement;
    if (prevSelected) {
      prevSelected.style.outline = '';
      prevSelected.style.outlineOffset = '';
    }
    
    html2canvas(document.body, { 
      useCORS: true, 
      allowTaint: true,
      scale: 1 // Lower scale to keep payload small
    }).then(canvas => {
      const dataUrl = canvas.toDataURL('image/png');
      window.parent.postMessage({
        type: 'SCREENSHOT_RESULT',
        dataUrl: dataUrl
      }, '*');
      
      // Restore selection outline
      if (prevSelected) {
        prevSelected.style.outline = '2px solid #ff7759';
        prevSelected.style.outlineOffset = '-2px';
      }
    }).catch(err => {
      console.error('Screenshot capture failed', err);
      window.parent.postMessage({
        type: 'SCREENSHOT_RESULT',
        dataUrl: null
      }, '*');
    });
  }
});
document.addEventListener('mouseover', (e) => {
  const target = e.target.closest('[data-ast-id]');
  if (target && target !== currentSelectedElement) {
    if (currentHoveredElement && currentHoveredElement !== currentSelectedElement) {
      currentHoveredElement.style.outline = '';
    }
    target.style.outline = '1px solid #ff7759';
    target.style.outlineOffset = '-1px';
    currentHoveredElement = target;
    updateMeasurements();
  }
}, true);

document.addEventListener('mouseout', (e) => {
  if (currentHoveredElement && currentHoveredElement !== currentSelectedElement) {
    currentHoveredElement.style.outline = '';
    currentHoveredElement.style.outlineOffset = '';
    currentHoveredElement = null;
    updateMeasurements();
  }
}, true);
// --- Drag and Drop Engine ---
let currentDropTarget = null;

document.addEventListener('dragover', (e) => {
  e.preventDefault();
  const target = e.target.closest('[data-ast-id]');
  if (target && target !== currentDropTarget) {
    if (currentDropTarget) {
      currentDropTarget.style.outline = '';
      currentDropTarget.style.outlineOffset = '';
    }
    // Highlight drop target with Cohere Coral style
    target.style.outline = '3px solid #ff7759';
    target.style.outlineOffset = '-3px';
    currentDropTarget = target;
  }
}, true);

document.addEventListener('dragleave', (e) => {
  if (currentDropTarget && e.target === currentDropTarget) {
    currentDropTarget.style.outline = '';
    currentDropTarget.style.outlineOffset = '';
    currentDropTarget = null;
  }
}, true);

document.addEventListener('drop', (e) => {
  e.preventDefault();
  if (currentDropTarget) {
    const componentId = e.dataTransfer.getData('text/plain');
    window.parent.postMessage({
      type: 'WIDGET_DROPPED',
      astId: currentDropTarget.getAttribute('data-ast-id'),
      componentId: componentId // Might be empty if cross-origin
    }, '*');
    currentDropTarget.style.outline = '';
    currentDropTarget.style.outlineOffset = '';
    currentDropTarget = null;
  }
}, true);

// --- Agent Bridge Event Listener ---
document.addEventListener('click', (e) => {
  // Check if we clicked on an element with a workflow ID, or a child of one
  const target = e.target.closest('[data-workflow-id]');
  if (target && !e.defaultPrevented) {
    // If the workflow is attached to a form, ignore clicks inside it. Forms are handled by the 'submit' event.
    if (target.tagName.toLowerCase() === 'form') {
      return;
    }
    
    // If it's a submit button inside a form that ALSO has a workflow ID, let the form submission handle it
    if (target.tagName.toLowerCase() === 'button' && target.type === 'submit') {
      const form = target.closest('form');
      if (form && form.hasAttribute('data-workflow-id')) {
        return;
      }
    }
    
    e.preventDefault();
    const workflowId = target.getAttribute('data-workflow-id');
    
    // Extract basic input data if it's an input or just send generic info
    let inputData = { 
      element: target.tagName.toLowerCase(),
      textContent: target.innerText?.substring(0, 50)
    };
    
    if (target.tagName.toLowerCase() === 'input' || target.tagName.toLowerCase() === 'textarea') {
      inputData.value = target.value;
    }
    
    executeWorkflow(workflowId, inputData).catch(console.error);
  }
});

document.addEventListener('submit', (e) => {
  const form = e.target;
  const workflowId = form.getAttribute('data-workflow-id');
  if (workflowId) {
    e.preventDefault();
    
    // Gather form data
    const formData = new FormData(form);
    const inputData = Object.fromEntries(formData.entries());
    
    // Fallback if inputs lack name attributes (common in AI-generated forms)
    if (Object.keys(inputData).length === 0) {
      const inputs = form.querySelectorAll('input, select, textarea');
      inputs.forEach((input, index) => {
        let key = input.getAttribute('name');
        if (!key) {
          const placeholder = input.getAttribute('placeholder');
          if (placeholder) {
            key = placeholder.toLowerCase().replace(/[^a-z0-9]/g, '_');
          } else {
            key = input.getAttribute('id') || `input_${index}`;
          }
        }
        inputData[key] = input.value;
      });
    }
    
    executeWorkflow(workflowId, inputData).catch(console.error);
  }
});
// -------------------------------


createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

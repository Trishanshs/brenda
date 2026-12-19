import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { CONFIG } from './config'

// Authenticate all Site Builder API requests with X-Finch-Session from parent Finch shell
window.FINCH_SESSION_TOKEN = (() => {
  try { return localStorage.getItem('finch_session_token') || null; } catch { return null; }
})();

window.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'FINCH_SESSION_TOKEN' && event.data.token) {
    window.FINCH_SESSION_TOKEN = event.data.token;
    try { localStorage.setItem('finch_session_token', event.data.token); } catch {}
  }
});

if (window.parent && window.parent !== window) {
  try { window.parent.postMessage({ type: 'REQUEST_FINCH_SESSION_TOKEN' }, '*'); } catch {}
}

const _originalFetch = window.fetch;
window.fetch = async function (resource, init) {
  try {
    const url = typeof resource === 'string' ? resource : (resource && resource.url ? resource.url : '');
    const isApiCall = url.includes('/api/') || url.startsWith(CONFIG.apiBase);
    const token = window.FINCH_SESSION_TOKEN || (() => {
      try { return localStorage.getItem('finch_session_token'); } catch { return null; }
    })();
    if (token && isApiCall) {
      init = init ? { ...init } : {};
      const headers = new Headers(init.headers || (resource instanceof Request ? resource.headers : {}));
      if (!headers.has('X-Finch-Session')) {
        headers.set('X-Finch-Session', token);
      }
      init.headers = headers;
    }
  } catch (e) {
    console.error('fetch session token injection error:', e);
  }
  return _originalFetch.call(this, resource, init);
};

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

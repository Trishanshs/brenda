// Central configuration for Site Builder (Studio)
const DEFAULT_API_PORT = 18108;
const DEFAULT_PREVIEW_PORT = 3005;
const DEFAULT_PUBLISH_PORT = 5185;

export const CONFIG = {
  apiPort: DEFAULT_API_PORT,
  apiHost: '127.0.0.1',
  get apiBase() {
    return `http://${this.apiHost}:${this.apiPort}`;
  },
  previewPort: DEFAULT_PREVIEW_PORT,
  previewHost: 'localhost',
  get previewBase() {
    return `http://${this.previewHost}:${this.previewPort}`;
  },
  publishPort: DEFAULT_PUBLISH_PORT,
  get publishBase() {
    return `http://${this.previewHost}:${this.publishPort}`;
  }
};

// Probe preview port at startup to detect if it changed (e.g. 3000 -> 3001)
export async function detectPreviewPort() {
  const candidatePorts = [3005, 3000, 3001, 3002];
  for (const port of candidatePorts) {
    try {
      const controller = new AbortController();
      const id = setTimeout(() => controller.abort(), 300);
      await fetch(`http://localhost:${port}/`, { method: 'HEAD', mode: 'no-cors', signal: controller.signal });
      clearTimeout(id);
      CONFIG.previewPort = port;
      return port;
    } catch (e) {
      // try next
    }
  }
  return CONFIG.previewPort;
}

export function getApiUrl(path) {
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  return `${CONFIG.apiBase}${cleanPath}`;
}

export function getPreviewUrl(route = '/', timestamp = null) {
  const cleanRoute = route.startsWith('/') ? route : `/${route}`;
  const base = `${CONFIG.previewBase}${cleanRoute}`;
  return timestamp ? `${base}?t=${timestamp}` : base;
}

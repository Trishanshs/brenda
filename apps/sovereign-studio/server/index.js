const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');
const fileUpload = require('express-fileupload');
const { injectAstIds, mutateClassName, injectComponentSubtree, addPageRoute } = require('./ast-engine');

const app = express();

const ALLOWED_ORIGINS = new Set([
    'http://localhost:1420',
    'http://127.0.0.1:1420',
    'http://localhost:5174',
    'http://127.0.0.1:5174',
    'http://localhost:3000',
    'http://127.0.0.1:3000',
    'tauri://localhost',
    'http://tauri.localhost',
    'https://tauri.localhost',
]);

app.use(cors({
    origin: (origin, callback) => {
        if (!origin || ALLOWED_ORIGINS.has(origin) || /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) {
            return callback(null, true);
        }
        return callback(null, false);
    },
    credentials: false,
    methods: ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'X-Finch-Session'],
}));
app.use(express.json({limit: '50mb'}));
app.use(fileUpload());

function getExpectedSessionToken() {
    if (process.env.FINCH_SESSION_TOKEN) return process.env.FINCH_SESSION_TOKEN.trim();
    const tokenFile = path.resolve(__dirname, '../../../backend/storage/finch_session.token');
    try {
        if (fs.existsSync(tokenFile)) {
            return fs.readFileSync(tokenFile, 'utf-8').trim();
        }
    } catch (e) {}
    return null;
}

app.use('/api', (req, res, next) => {
    if (req.method === 'OPTIONS') return next();
    const expected = getExpectedSessionToken();
    // If no session token is configured (e.g. Brenda local mode), allow localhost requests
    if (!expected) return next();
    const provided = req.headers['x-finch-session'];
    if (typeof provided !== 'string') {
        return res.status(401).json({ status: 'error', detail: 'Unauthorized: Missing or invalid Finch session token' });
    }
    const a = Buffer.from(provided);
    const b = Buffer.from(expected);
    if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
        return res.status(401).json({ status: 'error', detail: 'Unauthorized: Missing or invalid Finch session token' });
    }
    next();
});

app.get(['/', '/health'], (req, res) => {
    res.json({ status: 'healthy', service: 'ast-compiler', port: PORT || 18102 });
});

// Set up the workspace path
const WORKSPACE_DIR = path.resolve(__dirname, '../workspace/src');

process.on('unhandledRejection', (reason, promise) => {
    console.error('Unhandled Rejection at:', promise, 'reason:', reason);
});
process.on('uncaughtException', (err) => {
    console.error('Uncaught Exception:', err);
});

let cachedPythonUrl = null;
let lastPythonCheck = 0;

async function getPythonBaseUrl() {
    const now = Date.now();
    if (cachedPythonUrl && (now - lastPythonCheck < 10000)) {
        return cachedPythonUrl;
    }
    
    // Scan candidate ports for Brenda first, then Finch OS
    const candidatePorts = [18765, 18101, 18103, 18104, 18105, 18100, 18106, 18107];
    for (const port of candidatePorts) {
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 600);
            const res = await fetch(`http://127.0.0.1:${port}/health`, { signal: controller.signal });
            clearTimeout(timeoutId);
            if (res.ok) {
                const data = await res.json();
                if (data && (data.service === 'Finch OS' || data.status === 'ok')) {
                    cachedPythonUrl = `http://127.0.0.1:${port}`;
                    lastPythonCheck = now;
                    console.log(`[Python Discovery] Discovered active Finch backend at ${cachedPythonUrl}`);
                    return cachedPythonUrl;
                }
            }
        } catch (e) {}
    }
    
    return cachedPythonUrl || 'http://127.0.0.1:18103';
}

app.use('/api/automator', async (req, res) => {
    try {
        const pyBase = await getPythonBaseUrl();
        const targetUrl = `${pyBase}${req.originalUrl}`;
        const options = {
            method: req.method,
            headers: { 'Content-Type': 'application/json' },
        };
        if (['POST', 'PUT', 'PATCH'].includes(req.method) && req.body) {
            options.body = JSON.stringify(req.body);
        }
        const pyRes = await fetch(targetUrl, options);
        const data = await pyRes.json();
        res.status(pyRes.status).json(data);
    } catch (err) {
        console.error('[Proxy /api/automator] Error:', err);
        res.status(500).json({ status: 'error', error: err.message });
    }
});

async function fetchWithRetry(url, options, retries = 2) {
    for (let i = 0; i <= retries; i++) {
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 120000);
            const res = await fetch(url, { ...options, signal: options?.signal || controller.signal });
            clearTimeout(timeoutId);
            return res;
        } catch (err) {
            if (i === retries) throw err;
            console.warn(`[fetchWithRetry] Attempt ${i + 1} failed for ${url}: ${err.message}. Retrying...`);
            await new Promise(r => setTimeout(r, 1000));
        }
    }
}

const REGISTRY_DIR = path.resolve(__dirname, '../registry');

// Undo/Redo State
let undoStack = [];
let redoStack = [];

// Middleware to capture AST state before modifications
app.use('/api/ast', (req, res, next) => {
    if (req.method === 'POST' && !req.path.includes('/undo') && !req.path.includes('/redo') && !req.path.includes('/export') && !req.path.includes('/tree')) {
        const fileName = req.body.fileName || 'App.jsx';
        const filePath = path.join(WORKSPACE_DIR, fileName);
        if (fs.existsSync(filePath)) {
            const currentCode = fs.readFileSync(filePath, 'utf-8');
            undoStack.push({ fileName, code: currentCode });
            if (undoStack.length > 50) undoStack.shift();
            redoStack = [];
        }
    }
    next();
});

app.get('/api/ast/history-status', (req, res) => {
    const fileName = req.query.fileName || 'App.jsx';
    const canUndo = undoStack.some(entry => entry.fileName === fileName);
    const canRedo = redoStack.some(entry => entry.fileName === fileName);
    res.json({ success: true, canUndo, canRedo });
});

app.post('/api/ast/undo', (req, res) => {
    const fileName = req.body.fileName || 'App.jsx';
    const filePath = path.join(WORKSPACE_DIR, fileName);
    
    // Find the latest history entry for this file
    const index = undoStack.findLastIndex(entry => entry.fileName === fileName);
    if (index !== -1) {
        const previousState = undoStack[index];
        // Remove it and everything after it for this file
        undoStack.splice(index, 1);
        
        const currentCode = fs.readFileSync(filePath, 'utf-8');
        redoStack.push({ fileName, code: currentCode });
        
        fs.writeFileSync(filePath, previousState.code);
        const canUndo = undoStack.some(entry => entry.fileName === fileName);
        const canRedo = redoStack.some(entry => entry.fileName === fileName);
        return res.json({ success: true, canUndo, canRedo });
    }
    res.json({ success: false, message: 'Nothing to undo', canUndo: false, canRedo: redoStack.some(entry => entry.fileName === fileName) });
});

app.post('/api/ast/redo', (req, res) => {
    const fileName = req.body.fileName || 'App.jsx';
    const filePath = path.join(WORKSPACE_DIR, fileName);
    
    const index = redoStack.findLastIndex(entry => entry.fileName === fileName);
    if (index !== -1) {
        const nextState = redoStack[index];
        redoStack.splice(index, 1);
        
        const currentCode = fs.readFileSync(filePath, 'utf-8');
        undoStack.push({ fileName, code: currentCode });
        
        fs.writeFileSync(filePath, nextState.code);
        const canUndo = undoStack.some(entry => entry.fileName === fileName);
        const canRedo = redoStack.some(entry => entry.fileName === fileName);
        return res.json({ success: true, canUndo, canRedo });
    }
    res.json({ success: false, message: 'Nothing to redo', canUndo: undoStack.some(entry => entry.fileName === fileName), canRedo: false });
});

// Serve registry components visually
app.use('/registry', express.static(REGISTRY_DIR));
app.use('/projects', express.static(path.resolve(__dirname, '../projects')));

// Pages API
app.get('/api/pages', (req, res) => {
    try {
        const pagesDir = path.join(WORKSPACE_DIR, 'pages');
        if (!fs.existsSync(pagesDir)) {
            fs.mkdirSync(pagesDir, { recursive: true });
        }
        const files = fs.readdirSync(pagesDir).filter(f => f.endsWith('.jsx'));
        
        // Parse App.jsx to find routes
        const appCode = fs.readFileSync(path.join(WORKSPACE_DIR, 'App.jsx'), 'utf-8');
        const parser = require('@babel/parser');
        const traverse = require('@babel/traverse').default;
        
        const ast = parser.parse(appCode, { sourceType: 'module', plugins: ['jsx'] });
        const routeMap = {};
        
        traverse(ast, {
            JSXElement(p) {
                if (p.node.openingElement.name.name === 'Route') {
                    const pathAttr = p.node.openingElement.attributes.find(a => a.name.name === 'path');
                    const elementAttr = p.node.openingElement.attributes.find(a => a.name.name === 'element');
                    if (pathAttr && elementAttr && elementAttr.value.type === 'JSXExpressionContainer') {
                        const compName = elementAttr.value.expression.openingElement.name.name;
                        routeMap[`pages/${compName}.jsx`] = pathAttr.value.value;
                    }
                }
            }
        });

        const pagesData = files.map(f => {
            const id = `pages/${f}`;
            return {
                id: id,
                name: f.replace('.jsx', ''),
                route: routeMap[id] || `/${f.replace('.jsx', '').toLowerCase()}`
            };
        });
        
        res.json({ success: true, pages: pagesData });
    } catch (err) {
        res.status(500).json({ success: false, error: err.message });
    }
});

app.post('/api/pages/create', (req, res) => {
    try {
        let { routePath, pageName } = req.body;
        if (!routePath || !pageName) return res.status(400).json({ success: false, error: "Missing routePath or pageName" });
        
        if (!routePath.startsWith('/')) {
            routePath = '/' + routePath;
        }
        
        const fileName = `${pageName}.jsx`;
        const filePath = path.join(WORKSPACE_DIR, 'pages', fileName);
        
        if (fs.existsSync(filePath)) {
            return res.status(400).json({ success: false, error: "Page already exists" });
        }

        // 1. Create the empty page template
        const emptyPageCode = `export default function ${pageName}() {\n  return (\n    <div className="min-h-screen bg-white min-w-full min-h-[400px]" data-ast-id="${pageName}-root">\n      <div className="flex flex-col items-center justify-center h-[80vh] text-gray-400" data-ast-id="${pageName}-empty">\n        <h2 className="text-2xl font-bold mb-2">Blank Page</h2>\n        <p>Drag and drop a template here to get started.</p>\n      </div>\n    </div>\n  );\n}`;
        fs.writeFileSync(filePath, emptyPageCode);

        // 2. Add route to App.jsx
        addPageRoute(path.join(WORKSPACE_DIR, 'App.jsx'), pageName, routePath);

        res.json({ success: true, fileName: `pages/${fileName}` });
    } catch (err) {
        console.error(err);
        res.status(500).json({ success: false, error: err.message });
    }
});

app.post('/api/pages/delete', (req, res) => {
    try {
        const { pageName } = req.body;
        if (!pageName) return res.status(400).json({ success: false, error: "Missing pageName" });
        
        if (pageName === 'Home') return res.status(400).json({ success: false, error: "Cannot delete Home page" });

        const fileName = `${pageName}.jsx`;
        const filePath = path.join(WORKSPACE_DIR, 'pages', fileName);
        
        if (fs.existsSync(filePath)) {
            fs.unlinkSync(filePath);
        }

        // Note: Removing the route from App.jsx is complex via AST. 
        // For now, we will leave the route and just delete the file, or implement a removePageRoute function.
        // Let's implement removePageRoute in ast-engine.js!
        const { removePageRoute } = require('./ast-engine');
        if (removePageRoute) {
            removePageRoute(path.join(WORKSPACE_DIR, 'App.jsx'), pageName);
        }

        res.json({ success: true });
    } catch (err) {
        console.error(err);
        res.status(500).json({ success: false, error: err.message });
    }
});

app.get('/api/registry/components', (req, res) => {
    try {
        const fs = require('fs');
        const categories = fs.readdirSync(REGISTRY_DIR).filter(f => fs.statSync(path.join(REGISTRY_DIR, f)).isDirectory());
        
        const registry = categories.map(category => {
            const categoryPath = path.join(REGISTRY_DIR, category);
            const components = fs.readdirSync(categoryPath).filter(f => fs.statSync(path.join(categoryPath, f)).isDirectory());
            
            return {
                category,
                components: components.map(comp => {
                    let thumbExt = 'png';
                    if (fs.existsSync(path.join(categoryPath, comp, 'thumb.svg'))) {
                        thumbExt = 'svg';
                    }
                    return {
                        id: `${category}/${comp}`,
                        name: comp.replace(/([A-Z])/g, ' $1').trim(),
                        thumb: `http://localhost:18102/registry/${encodeURIComponent(category)}/${encodeURIComponent(comp)}/thumb.${thumbExt}`
                    };
                })
            };
        });
        
        res.json({ success: true, registry });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/registry/generate-from-image', async (req, res) => {
    try {
        const { image_base64, component_name, section_type, high_quality } = req.body;
        if (!image_base64) {
            return res.status(400).json({ success: false, error: "Missing image_base64" });
        }
        
        // Ensure user-custom directory exists
        const fs = require('fs');
        const userCustomDir = path.join(REGISTRY_DIR, 'user-custom');
        if (!fs.existsSync(userCustomDir)) {
            fs.mkdirSync(userCustomDir, { recursive: true });
        }
        
        const timestamp = Date.now();
        const safeName = (component_name || `Custom Section ${timestamp}`).replace(/[^a-zA-Z0-9]/g, '');
        const newComponentDir = path.join(userCustomDir, safeName);
        fs.mkdirSync(newComponentDir, { recursive: true });
        
        // Call Python Backend with the new multi-stage pipeline
        const pyBaseUrl = await getPythonBaseUrl();
        console.log("pyBaseUrl is:", pyBaseUrl); const response = await fetch(`${pyBaseUrl}/api/generate-template-from-image`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ image_base64, section_type, high_quality: !!high_quality })
        });
        
        const data = await response.json();
        if (data.status === 'success' && data.jsx) {
            // Auto-close void tags (img, input, hr, br) that LLMs frequently leave unclosed
            let safeJsx = data.jsx.replace(/<(img|input|br|hr)([^>]*?)(?<!\/)>/g, '<$1$2 />');
            
            // Write JSX
            fs.writeFileSync(path.join(newComponentDir, 'template.tsx'), safeJsx);
            // Write Thumbnail
            const base64Data = image_base64.replace(/^data:image\/\w+;base64,/, "");
            fs.writeFileSync(path.join(newComponentDir, 'thumb.png'), base64Data, 'base64');
            
            // Write pipeline metadata (analysis, fidelity score, warnings)
            const meta = {
                name: component_name || safeName,
                created: new Date().toISOString(),
                section_type: section_type || (data.analysis && data.analysis.section_type) || 'generic',
                fidelity_score: data.fidelity_score || 0,
                analysis: data.analysis || {},
                preprocessing: data.preprocessing || {},
                warnings: data.warnings || [],
                unresolved_components: data.unresolved_components || [],
            };
            fs.writeFileSync(path.join(newComponentDir, 'meta.json'), JSON.stringify(meta, null, 2));
            
            res.json({ 
                success: true, 
                componentId: `user-custom/${safeName}`,
                fidelity_score: data.fidelity_score || 0,
                warnings: data.warnings || [],
            });
        } else {
            throw new Error(data.message || "Failed to generate JSX from backend");
        }
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/inject', async (req, res) => {
    console.log("--- AST INJECT REQUEST RECEIVED ---", req.body.componentId);
    try {
        const { fileName = 'App.jsx', componentId, targetAstId } = req.body;
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { injectAstIds, injectComponentSubtree } = require('./ast-engine');
        let modified = false;

        if (componentId) {
            const templatePath = path.join(REGISTRY_DIR, componentId, 'template.tsx');
            const fs = require('fs');
            if (fs.existsSync(templatePath)) {
                let componentCode = fs.readFileSync(templatePath, 'utf-8');
                
                // Read design context if available
                let designContext = "Default Tailwind Design System";
                const designPath = path.join(WORKSPACE_DIR, 'design.md');
                if (fs.existsSync(designPath)) {
                    designContext = fs.readFileSync(designPath, 'utf-8');
                }
                
                let currentFileCode = fs.readFileSync(filePath, 'utf-8');
                if (currentFileCode) {
                    currentFileCode = currentFileCode.replace(/>([^<{]+)</g, (match, text) => {
                        const trimmed = text.trim();
                        if (trimmed.length > 40) {
                            return `>${trimmed.slice(0, 20)}...${trimmed.slice(-20)}<`;
                        }
                        return match;
                    });
                    // Limit context to first 3000 chars to stay within LLM context window
                    if (currentFileCode.length > 3000) {
                        currentFileCode = currentFileCode.slice(0, 3000) + '\n/* ... truncated ... */';
                    }
                }
                designContext += `\n\n--- CURRENT ACTIVE PAGE CONTEXT ---\nThe component will be injected into this file. Match its specific color variables, theme, and font styles:\n${currentFileCode}`;
                
                // Call Python AST Restyler (with 30s timeout to prevent hanging if backend is down)
                try {
                    const pyBaseUrl = await getPythonBaseUrl();
                    const controller = new AbortController();
                    const timeout = setTimeout(() => controller.abort(), 120000);
                    const pyResponse = await fetch(`${pyBaseUrl}/api/restyle-component`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ 
                            jsx_content: componentCode,
                            design_context: designContext 
                        }),
                        signal: controller.signal
                    });
                    clearTimeout(timeout);
                    
                    const pyData = await pyResponse.json();
                    if (pyData.status === 'success' && pyData.jsx_content) {
                        componentCode = pyData.jsx_content;
                    } else {
                        console.warn("Python restyle failed, falling back to original component:", pyData.message);
                    }
                } catch (pyErr) {
                    console.error("Error calling Python restyle API (continuing with original):", pyErr.name === 'AbortError' ? 'Timeout after 30s' : pyErr.message);
                }

                console.log("RESTYLED CODE:", componentCode);
                modified = injectComponentSubtree(filePath, componentCode, targetAstId, req.body.position || 'after', componentId);
            } else {
                throw new Error(`Template not found: ${componentId}`);
            }
        } else {
            modified = injectAstIds(filePath);
        }
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/inject-raw-jsx', (req, res) => {
    try {
        const { fileName = 'App.jsx', jsx, targetAstId, position = 'inside' } = req.body;
        if (!jsx || !targetAstId) {
            return res.status(400).json({ success: false, error: "Missing jsx or targetAstId" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { injectComponentSubtree } = require('./ast-engine');
        const modified = injectComponentSubtree(filePath, jsx, targetAstId, position);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/inject-structured-blocks', (req, res) => {
    try {
        const { fileName = 'App.jsx', blocks, targetAstId } = req.body;
        if (!blocks) {
            return res.status(400).json({ success: false, error: "Missing blocks payload" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { injectStructuredBlocks } = require('./ast-engine');
        const modified = injectStructuredBlocks(filePath, targetAstId, blocks);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/get-node-jsx', (req, res) => {
    try {
        const { fileName = 'App.jsx', targetAstId } = req.body;
        if (!targetAstId) {
            return res.status(400).json({ success: false, error: "Missing targetAstId" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { getNodeJsx } = require('./ast-engine');
        const jsx = getNodeJsx(filePath, targetAstId);
        if (jsx) {
            res.json({ success: true, jsx });
        } else {
            res.status(404).json({ success: false, error: "Node not found" });
        }
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/replace-node-jsx', (req, res) => {
    try {
        const { fileName = 'App.jsx', targetAstId, newJsx } = req.body;
        if (!targetAstId || !newJsx) {
            return res.status(400).json({ success: false, error: "Missing parameters" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { replaceNodeJsx } = require('./ast-engine');
        const modified = replaceNodeJsx(filePath, targetAstId, newJsx);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/reorder', (req, res) => {
    try {
        const { fileName = 'App.jsx', sourceAstId, targetAstId } = req.body;
        if (!sourceAstId || !targetAstId) {
            return res.status(400).json({ success: false, error: "Missing sourceAstId or targetAstId" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { reorderAstNodes } = require('./ast-engine');
        const modified = reorderAstNodes(filePath, sourceAstId, targetAstId);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/mutate-class', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId, className } = req.body;
        if (!astId || className === undefined) {
            return res.status(400).json({ success: false, error: "Missing astId or className" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        mutateClassName(filePath, astId, className);
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/mutate-tag', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId } = req.body;
        const tag = req.body.tag || req.body.tagName;
        if (!astId || !tag) {
            return res.status(400).json({ success: false, error: "Missing astId or tag" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { mutateTag } = require('./ast-engine');
        mutateTag(filePath, astId, tag);
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/mutate-attr', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId, attrName, attrValue } = req.body;
        if (!astId || !attrName || attrValue === undefined) {
            return res.status(400).json({ success: false, error: "Missing astId, attrName, or attrValue" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { mutateAttribute } = require('./ast-engine');
        mutateAttribute(filePath, astId, attrName, attrValue);
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/mutate-text', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId, text } = req.body;
        if (!astId) {
            return res.status(400).json({ success: false, error: "Missing astId" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { mutateTextContent } = require('./ast-engine');
        mutateTextContent(filePath, astId, text || '');
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/upload-image', (req, res) => {
    try {
        if (!req.files || Object.keys(req.files).length === 0) {
            return res.status(400).json({ success: false, error: 'No files were uploaded.' });
        }

        const targetFile = req.files.image;
        if (!targetFile) {
            return res.status(400).json({ success: false, error: 'File field must be named "image".' });
        }

        const assetsDir = path.join(WORKSPACE_DIR, 'assets', 'images');
        const fs = require('fs');
        if (!fs.existsSync(assetsDir)) {
            fs.mkdirSync(assetsDir, { recursive: true });
        }

        // Use timestamp to prevent overrides
        const filename = `${Date.now()}_${targetFile.name.replace(/[^a-zA-Z0-9.-]/g, '_')}`;
        const savePath = path.join(assetsDir, filename);

        targetFile.mv(savePath, (err) => {
            if (err) {
                console.error(err);
                return res.status(500).json({ success: false, error: err.message });
            }
            // Return public path that Vite can serve from src/assets/images
            res.json({ success: true, url: `/src/assets/images/${filename}` });
        });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.get('/api/ast/state', (req, res) => {
    try {
        const { fileName = 'pages/Home.jsx' } = req.query;
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { getStateVariables } = require('./ast-engine');
        const variables = getStateVariables(filePath);
        res.json({ success: true, variables });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/state', (req, res) => {
    try {
        const { fileName = 'App.jsx', varName, initialValue } = req.body;
        if (!varName) {
            return res.status(400).json({ success: false, error: "Missing varName" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { addStateVariable } = require('./ast-engine');
        const modified = addStateVariable(filePath, varName, initialValue);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/bind-data', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId, propName, expression } = req.body;
        if (!astId || !propName || !expression) {
            return res.status(400).json({ success: false, error: "Missing astId, propName, or expression" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { bindData } = require('./ast-engine');
        const modified = bindData(filePath, astId, propName, expression);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/inject-component', (req, res) => {
    try {
        const { fileName = 'App.jsx', componentJsx } = req.body;
        if (!componentJsx) {
            return res.status(400).json({ success: false, error: "Missing componentJsx" });
        }
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { replaceAppJSX } = require('./ast-engine');
        replaceAppJSX(filePath, componentJsx);
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/move-node', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId, direction } = req.body;
        if (!astId || !direction) return res.status(400).json({ success: false, error: "Missing astId or direction" });
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { moveAstNode } = require('./ast-engine');
        const modified = moveAstNode(filePath, astId, direction);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/delete-node', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId } = req.body;
        if (!astId) return res.status(400).json({ success: false, error: "Missing astId" });
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { deleteAstNode } = require('./ast-engine');
        const modified = deleteAstNode(filePath, astId);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/duplicate-node', (req, res) => {
    try {
        const { fileName = 'App.jsx', astId } = req.body;
        if (!astId) return res.status(400).json({ success: false, error: "Missing astId" });
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const { duplicateAstNode } = require('./ast-engine');
        const modified = duplicateAstNode(filePath, astId);
        res.json({ success: true, modified });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.get('/api/workflows', (req, res) => {
    try {
        const defaultWorkflows = [
            { id: 'wf_lead_scorer', name: 'Lead Scorer' },
            { id: 'wf_refund_processor', name: 'Refund Processor' },
            { id: 'wf_welcome_email', name: 'Welcome Email Automation' }
        ];
        res.json({ success: true, workflows: defaultWorkflows });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/reset', (req, res) => {
    try {
        const { fileName = 'App.jsx' } = req.body;
        const filePath = path.join(WORKSPACE_DIR, fileName);
        
        let compName = 'App';
        if (fileName.startsWith('pages/')) {
            compName = path.basename(fileName, '.jsx');
        }

        const blankTemplate = `export default function ${compName}() {\n  return (\n    <div className="min-h-screen bg-white min-w-full min-h-[400px]" data-ast-id="${compName}-root">\n      <div className="flex flex-col items-center justify-center h-[80vh] text-gray-400" data-ast-id="${compName}-empty">\n        <h2 className="text-2xl font-bold mb-2">Blank Page</h2>\n        <p>Drag and drop a template here to get started.</p>\n      </div>\n    </div>\n  );\n}\n`;
        const fs = require('fs');
        fs.writeFileSync(filePath, blankTemplate);
        
        const { injectAstIds } = require('./ast-engine');
        injectAstIds(filePath);
        
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.get('/api/export-project.zip', (req, res) => {
    try {
        const archiver = require('archiver');
        const fs = require('fs');
        const PROJECT_DIR = path.resolve(__dirname, '../workspace');
        const safeZipName = req.query.name || 'bonsai-project';

        res.setHeader('Content-Disposition', `attachment; filename="${safeZipName}.zip"`);
        res.setHeader('Content-Type', 'application/zip');

        const archive = archiver('zip', { zlib: { level: 9 } });
        archive.pipe(res);

        // We will recursively walk the workspace directory
        function walkDirectory(dir, archivePath = '') {
            const files = fs.readdirSync(dir);
            for (const file of files) {
                if (file === 'node_modules' || file === '.DS_Store' || file === 'dist' || file === '.vite') continue;
                
                const fullPath = path.join(dir, file);
                const stat = fs.statSync(fullPath);
                
                if (stat.isDirectory()) {
                    walkDirectory(fullPath, path.join(archivePath, file));
                } else {
                    if (fullPath.endsWith('vite.config.js')) {
                        let code = fs.readFileSync(fullPath, 'utf-8');
                        // Strip the hardcoded server port config
                        code = code.replace(/,?\s*server:\s*\{[\s\S]*?\}/g, '');
                        archive.append(code, { name: path.join(archivePath, file) });
                    } else if (fullPath.endsWith('.jsx') || fullPath.endsWith('.tsx')) {
                        let code = fs.readFileSync(fullPath, 'utf-8');
                        // Strip data-ast-id and data-section
                        code = code.replace(/\sdata-ast-id="[^"]*"/g, '').replace(/\sdata-section="[^"]*"/g, '');
                        archive.append(code, { name: path.join(archivePath, file) });
                    } else {
                        archive.file(fullPath, { name: path.join(archivePath, file) });
                    }
                }
            }
        }

        walkDirectory(PROJECT_DIR);
        archive.finalize();
    } catch (error) {
        console.error(error);
        res.status(500).send(error.message);
    }
});

app.post('/api/publish-local', async (req, res) => {
    try {
        const { spawn, execSync } = require('child_process');
        const fs = require('fs');
        const path = require('path');
        const os = require('os');

        const PROJECT_DIR = path.resolve(__dirname, '../workspace');
        const TEST_DIR = path.join(os.homedir(), 'Bonsai-Test-Site');
        const targetRoute = req.body.route || '';
        const pidFile = path.join(TEST_DIR, '.vite.pid');
        const logFile = path.join(TEST_DIR, 'vite.log');
        const dedicatedPort = 5185;

        // 1. Kill any existing Vite servers running for Bonsai-Test-Site or on dedicatedPort
        try {
            if (fs.existsSync(pidFile)) {
                const oldPid = parseInt(fs.readFileSync(pidFile, 'utf-8').trim(), 10);
                if (oldPid && !isNaN(oldPid)) {
                    try { process.kill(oldPid, 'SIGKILL'); } catch (e) {}
                }
            }
        } catch (e) {}

        try {
            execSync("pkill -9 -f 'Bonsai-Test-Site' || true", { stdio: 'ignore' });
            execSync(`lsof -ti:${dedicatedPort} | xargs kill -9 2>/dev/null || true`, { stdio: 'ignore' });
        } catch (e) {}

        // 2. Prepare TEST_DIR cleanly without deleting node_modules
        if (!fs.existsSync(TEST_DIR)) {
            fs.mkdirSync(TEST_DIR, { recursive: true });
        } else {
            // Delete old files except node_modules to guarantee no stale files remain
            const entries = fs.readdirSync(TEST_DIR);
            for (const entry of entries) {
                if (entry === 'node_modules') continue;
                fs.rmSync(path.join(TEST_DIR, entry), { recursive: true, force: true });
            }
        }

        // 3. Ensure node_modules exists (link from PROJECT_DIR for instant 0-second launch)
        const projNodeModules = path.join(PROJECT_DIR, 'node_modules');
        const testNodeModules = path.join(TEST_DIR, 'node_modules');
        if (!fs.existsSync(testNodeModules)) {
            if (fs.existsSync(projNodeModules)) {
                try {
                    fs.symlinkSync(projNodeModules, testNodeModules, 'junction');
                } catch (e) {
                    console.warn('[Zero-Touch] Symlink node_modules failed, running npm install:', e.message);
                    try {
                        execSync('npm install', { cwd: TEST_DIR, stdio: 'ignore' });
                    } catch (err) {}
                }
            } else {
                try {
                    execSync('npm install', { cwd: TEST_DIR, stdio: 'ignore' });
                } catch (err) {}
            }
        }

        // Clear Vite's pre-bundled cache in node_modules/.vite if present to ensure 100% fresh modules
        try {
            const viteCacheDir = path.join(TEST_DIR, 'node_modules', '.vite');
            if (fs.existsSync(viteCacheDir)) {
                fs.rmSync(viteCacheDir, { recursive: true, force: true });
            }
        } catch (e) {}

        // 4. Copy fresh project files from PROJECT_DIR
        function copyDir(src, dest) {
            fs.mkdirSync(dest, { recursive: true });
            let entries = fs.readdirSync(src, { withFileTypes: true });
            for (let entry of entries) {
                if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name === '.DS_Store' || entry.name === '.vite' || entry.name === 'vite.log') continue;
                let srcPath = path.join(src, entry.name);
                let destPath = path.join(dest, entry.name);
                if (entry.isDirectory()) {
                    copyDir(srcPath, destPath);
                } else {
                    fs.copyFileSync(srcPath, destPath);
                }
            }
        }
        copyDir(PROJECT_DIR, TEST_DIR);

        // 5. Clean server port from vite.config.js so Vite can bind cleanly to requested port
        const viteConfigPath = path.join(TEST_DIR, 'vite.config.js');
        if (fs.existsSync(viteConfigPath)) {
            let code = fs.readFileSync(viteConfigPath, 'utf-8');
            code = code.replace(/,?\s*server:\s*\{[\s\S]*?\}/g, '');
            fs.writeFileSync(viteConfigPath, code);
        }

        // 6. Clean data-ast-id attributes from JSX/TSX
        function cleanJsx(dir) {
            const files = fs.readdirSync(dir);
            for (const file of files) {
                const fullPath = path.join(dir, file);
                if (fs.statSync(fullPath).isDirectory()) {
                    cleanJsx(fullPath);
                } else if (fullPath.endsWith('.jsx') || fullPath.endsWith('.tsx')) {
                    let code = fs.readFileSync(fullPath, 'utf-8');
                    code = code.replace(/\sdata-ast-id="[^"]*"/g, '').replace(/\sdata-section="[^"]*"/g, '');
                    fs.writeFileSync(fullPath, code);
                }
            }
        }
        cleanJsx(TEST_DIR);

        // 7. Launch Vite daemon process with output redirected to vite.log
        const viteBinCandidates = [
            path.join(TEST_DIR, 'node_modules', 'vite', 'bin', 'vite.js'),
            path.join(PROJECT_DIR, 'node_modules', 'vite', 'bin', 'vite.js')
        ];
        const viteBin = viteBinCandidates.find(p => fs.existsSync(p));
        const outFd = fs.openSync(logFile, 'w');
        const customEnv = {
            ...process.env,
            PATH: `${path.dirname(process.execPath)}:${process.env.PATH || ''}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin`
        };

        let devProc;
        if (viteBin) {
            devProc = spawn(process.execPath, [viteBin, '--port', String(dedicatedPort), '--strictPort', 'false', '--clearScreen', 'false'], {
                cwd: TEST_DIR,
                detached: true,
                stdio: ['ignore', outFd, outFd],
                env: customEnv
            });
        } else {
            devProc = spawn('npx', ['vite', '--port', String(dedicatedPort), '--strictPort', 'false', '--clearScreen', 'false'], {
                cwd: TEST_DIR,
                detached: true,
                stdio: ['ignore', outFd, outFd],
                env: customEnv
            });
        }

        if (devProc) {
            devProc.on('error', (err) => {
                console.error('[Zero-Touch] Vite Process Error:', err);
            });
            if (devProc.pid) {
                try {
                    fs.writeFileSync(pidFile, devProc.pid.toString());
                } catch (e) {}
            }
            devProc.unref();
        }

        // 8. Poll vite.log until Vite reports ready (usually < 500ms)
        const startTime = Date.now();
        while (Date.now() - startTime < 4000) {
            if (fs.existsSync(logFile)) {
                const logText = fs.readFileSync(logFile, 'utf-8');
                const match = logText.match(/Local:\s+(https?:\/\/[^\s]+)/i) || logText.match(/https?:\/\/(?:localhost|127\.0\.0\.1):(\d+)/i);
                if (match) {
                    let rawUrl = match[1] || match[0];
                    if (/^\d+$/.test(rawUrl)) {
                        rawUrl = `http://localhost:${rawUrl}`;
                    }
                    rawUrl = rawUrl.trim().replace(/\/$/, '');
                    if (rawUrl.includes('127.0.0.1')) {
                        rawUrl = rawUrl.replace('127.0.0.1', 'localhost');
                    }
                    const finalUrl = `${rawUrl}${targetRoute}`;
                    console.log(`[Zero-Touch] Auto-Launch server ready at: ${finalUrl}`);
                    return res.json({ success: true, url: finalUrl });
                }
            }
            await new Promise(r => setTimeout(r, 100));
        }

        const fallbackUrl = `http://localhost:${dedicatedPort}${targetRoute}`;
        console.log(`[Zero-Touch] Fallback returning URL: ${fallbackUrl}`);
        return res.json({ success: true, url: fallbackUrl });

    } catch (error) {
        console.error('[Zero-Touch] Error:', error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.get('/api/ast/tree', (req, res) => {
    try {
        const fileName = req.query.fileName || 'App.jsx';
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const fs = require('fs');
        if (!fs.existsSync(filePath)) {
            return res.status(404).json({ success: false, error: 'File not found' });
        }
        const { getAstTree, injectAstIds } = require('./ast-engine');
        injectAstIds(filePath);
        const tree = getAstTree(filePath);
        res.json({ success: true, tree });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/ast/process-document', async (req, res) => {
    try {
        const { document_text, fileName = 'pages/Home.jsx' } = req.body;
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const fs = require('fs');
        
        if (!fs.existsSync(filePath)) {
            throw new Error(`File ${filePath} not found`);
        }
        
        const { getAstTextNodes, mutateTextContent } = require('./ast-engine');
        const textNodes = getAstTextNodes(filePath);
        
        // Request the text mutations from the Python backend
        const pyBaseUrl = await getPythonBaseUrl();
        const genRes = await fetch(`${pyBaseUrl}/api/populate-page-from-document`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                document_text: document_text, 
                text_nodes: textNodes 
            })
        });
        const genData = await genRes.json();
        
        if (!genData.mutations || !Array.isArray(genData.mutations)) {
            throw new Error("Generation failed: " + (genData.message || 'Invalid format returned by backend.'));
        }
        
        for (const mut of genData.mutations) {
            if (mut.astId && mut.text !== undefined) {
                try {
                    mutateTextContent(filePath, mut.astId, mut.text);
                } catch (err) {
                    console.warn(`Failed to mutate text for ${mut.astId}:`, err);
                }
            }
        }
        
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/prompter/generate', async (req, res) => {
    res.setTimeout(180000);
    res.setHeader('Connection', 'keep-alive');
    res.setHeader('Keep-Alive', 'timeout=180');
    try {
        const { prompt, fileName = 'pages/Home.jsx', targetAstId, builderMode = 'website' } = req.body;
        if (!prompt) {
            return res.status(400).json({ success: false, error: "Missing prompt" });
        }
        
        const filePath = path.join(WORKSPACE_DIR, fileName);
        const pyBaseUrl = await getPythonBaseUrl();

        // 1. If builderMode is 'tool', route to 3-agent Internal Tool Compiler
        if (builderMode === 'tool') {
            console.log("Routing /api/prompter/generate to Internal Tool Compiler for prompt:", prompt);
            const toolRes = await fetchWithRetry(`${pyBaseUrl}/api/generate-tool`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt })
            });
            const toolData = await toolRes.json();
            if (toolData.status === 'success' && toolData.jsx_code) {
                const pagesDir = path.dirname(filePath);
                if (!fs.existsSync(pagesDir)) {
                    fs.mkdirSync(pagesDir, { recursive: true });
                }
                let formattedJsx = toolData.jsx_code.trim().startsWith('<') ? toolData.jsx_code : `<div>${toolData.jsx_code}</div>`;
                formattedJsx = formattedJsx.replace(/>([^<]*?)<(\$?[0-9])/g, '>$1&lt;$2');
                const toolComponentCode = `import React from 'react';\n\nexport default function Home() {\n  return (\n${formattedJsx}\n  );\n}`;
                fs.writeFileSync(filePath, toolComponentCode);
                const { injectAstIds } = require('./ast-engine');
                injectAstIds(filePath);
                return res.json({ success: true, mode: 'tool', workflow_id: toolData.dag_graph?.id });
            } else {
                throw new Error(toolData.detail || toolData.message || "Failed to compile internal tool");
            }
        }
        
        // Attempt to read design.md from workspace
        let designContext = "Default Design System: Use clean, modern Tailwind CSS classes. Prefer dark mode defaults if unspecified.";
        const designPath = path.join(WORKSPACE_DIR, 'design.md');
        if (fs.existsSync(designPath)) {
            designContext = fs.readFileSync(designPath, 'utf-8');
        }
        
        // Call Python Backend Prompter Layer for websites
        const response = await fetchWithRetry(`${pyBaseUrl}/api/generate-from-prompt`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                prompt: prompt,
                design_context: designContext,
                builder_mode: builderMode
            })
        });
        
        const data = await response.json();
        if (data.status === 'success' && data.payload) {
            const { injectCanvasNodes, injectAstIds } = require('./ast-engine');
            // Inject the structured JSON payload as JSX
            const modified = injectCanvasNodes(filePath, targetAstId, data.payload);
            injectAstIds(filePath);
            res.json({ success: true, modified: modified, payload: data.payload });
        } else {
            throw new Error(data.message || "Failed to generate structure from prompt");
        }
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/prompter/generate-site', async (req, res) => {
    res.setTimeout(180000);
    res.setHeader('Connection', 'keep-alive');
    res.setHeader('Keep-Alive', 'timeout=180');
    console.log("generate-site endpoint hit!");
    try {
        const { prompt, builderMode = 'website' } = req.body;
        if (!prompt) return res.status(400).json({ success: false, error: "Missing prompt" });
        
        let designContext = "Default Design System: Use clean, modern Tailwind CSS classes. Prefer dark mode defaults if unspecified.";
        const designPath = path.join(WORKSPACE_DIR, 'design.md');
        if (fs.existsSync(designPath)) {
            designContext = fs.readFileSync(designPath, 'utf-8');
        }
        
        const pyBaseUrl = await getPythonBaseUrl();
        
        // 1. If builderMode is 'tool', route directly to the 3-agent Internal Tool Compiler
        if (builderMode === 'tool') {
            console.log("Routing to Internal Tool Compiler for prompt:", prompt);
            const toolRes = await fetchWithRetry(`${pyBaseUrl}/api/generate-tool`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt })
            });
            const toolData = await toolRes.json();
            if (toolData.status === 'success' && toolData.jsx_code) {
                const homeFilePath = path.join(WORKSPACE_DIR, 'pages/Home.jsx');
                const pagesDir = path.join(WORKSPACE_DIR, 'pages');
                if (!fs.existsSync(pagesDir)) {
                    fs.mkdirSync(pagesDir, { recursive: true });
                }
                let formattedJsx = toolData.jsx_code.trim().startsWith('<') ? toolData.jsx_code : `<div>${toolData.jsx_code}</div>`;
                formattedJsx = formattedJsx.replace(/>([^<]*?)<(\$?[0-9])/g, '>$1&lt;$2');
                const toolComponentCode = `import React from 'react';\n\nexport default function Home() {\n  return (\n${formattedJsx}\n  );\n}`;
                fs.writeFileSync(homeFilePath, toolComponentCode);
                const { injectAstIds } = require('./ast-engine');
                injectAstIds(homeFilePath);
                return res.json({ success: true, mode: 'tool', workflow_id: toolData.dag_graph?.id });
            } else {
                throw new Error(toolData.detail || toolData.message || "Failed to compile internal tool");
            }
        }
        
        // 2. Get the multipage plan for website mode
        const planRes = await fetch(`${pyBaseUrl}/api/generate-multipage-plan`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt })
        });
        const planData = await planRes.json();
        if (planData.status !== 'success' || !planData.plan) {
            throw new Error(planData.message || "Failed to generate multipage plan");
        }
        
        const pages = planData.plan.pages || [];
        const { injectCanvasNodes, addPageRoute } = require('./ast-engine');
        
        let results = [];
        
        const processPage = async (page) => {
            let safeName = (page.name || "Untitled")
                .split(/[\s_-]+/)
                .map(w => w.charAt(0).toUpperCase() + w.slice(1))
                .join('')
                .replace(/[^a-zA-Z0-9]/g, '');
            if (/^[0-9]/.test(safeName)) {
                safeName = "Page" + safeName;
            }
                
            const safeComponentName = safeName || "GeneratedPage";
            const fileName = `pages/${safeComponentName}.jsx`;
            const filePath = path.join(WORKSPACE_DIR, fileName);
            
            const pagesDir = path.join(WORKSPACE_DIR, 'pages');
            if (!fs.existsSync(pagesDir)) {
                fs.mkdirSync(pagesDir, { recursive: true });
            }
            
            if (!fs.existsSync(filePath)) {
                fs.writeFileSync(filePath, `export default function ${safeComponentName}() {\n  return (\n    <div className="w-full min-h-screen bg-black"></div>\n  );\n}\n`);
            }
            
            let finalPagePrompt = page.prompt;
            const codenameMatch = prompt.match(/\(Codename:\s*([^)]+)\)/i);
            if (codenameMatch) {
                finalPagePrompt += ` (Codename: ${codenameMatch[1]})`;
            }
            
            console.log("Generating layout for ", page.name, " with prompt: ", finalPagePrompt);
            const pageRes = await fetch(`${pyBaseUrl}/api/generate-from-prompt`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    prompt: finalPagePrompt,
                    design_context: designContext,
                    builder_mode: builderMode
                })
            });
            const pageData = await pageRes.json();
            
            if (pageData.status === 'success' && pageData.payload) {
                try {
                    injectCanvasNodes(filePath, null, pageData.payload);
                } catch (e) {
                    console.error(`Error in injectCanvasNodes:`, e);
                    throw e;
                }
                
                if (safeComponentName !== 'Home' && page.path !== '/') {
                    const appFilePath = path.join(WORKSPACE_DIR, 'App.jsx');
                    const appCode = fs.readFileSync(appFilePath, 'utf-8');
                    if (!appCode.includes(`import ${safeComponentName} from`)) {
                        addPageRoute(appFilePath, safeComponentName, page.path);
                    }
                }
                return { name: page.name, success: true };
            } else {
                return { name: page.name, success: false, error: pageData.message };
            }
        };

        // 2. Generate Home first for immediate canvas feedback
        const homePage = pages.find(p => p.name === 'Home' || p.path === '/') || pages[0];
        if (homePage) {
            const homeResult = await processPage(homePage);
            results.push(homeResult);
        }
        
        // 3. Generate remaining pages sequentially to prevent Node OOM / V8 heap crash (SIGKILL 137)
        const remainingPages = pages.filter(p => p !== homePage);
        if (remainingPages.length > 0) {
            for (const p of remainingPages) {
                const res = await processPage(p);
                results.push(res);
            }
        }
        console.log("All pages done");
        
        res.json({ success: true, plan: planData.plan, results });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

// --- Projects API ---
app.post('/api/projects/save', (req, res) => {
    try {
        const { projectName } = req.body;
        if (!projectName) return res.status(400).json({ success: false, error: "Missing projectName" });
        
        const PROJECTS_DIR = path.resolve(__dirname, '../projects');
        const PROJECT_DIR = path.resolve(__dirname, '../workspace');
        const fs = require('fs');
        
        if (!fs.existsSync(PROJECTS_DIR)) fs.mkdirSync(PROJECTS_DIR, { recursive: true });
        
        const targetDir = path.join(PROJECTS_DIR, projectName);
        
        if (fs.existsSync(targetDir)) {
            fs.rmSync(targetDir, { recursive: true, force: true });
        }
        
        function copyDir(src, dest) {
            fs.mkdirSync(dest, { recursive: true });
            let entries = fs.readdirSync(src, { withFileTypes: true });
            for (let entry of entries) {
                if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name === '.DS_Store') continue;
                let srcPath = path.join(src, entry.name);
                let destPath = path.join(dest, entry.name);
                if (entry.isDirectory()) {
                    copyDir(srcPath, destPath);
                } else {
                    fs.copyFileSync(srcPath, destPath);
                }
            }
        }
        
        copyDir(PROJECT_DIR, targetDir);
        
        if (req.body.previewImage) {
            const base64Data = req.body.previewImage.replace(/^data:image\/png;base64,/, "");
            fs.writeFileSync(path.join(targetDir, 'preview.png'), base64Data, 'base64');
        }

        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.get('/api/projects', (req, res) => {
    try {
        const PROJECTS_DIR = path.resolve(__dirname, '../projects');
        const fs = require('fs');
        if (!fs.existsSync(PROJECTS_DIR)) {
            return res.json({ success: true, projects: [] });
        }
        
        const projects = fs.readdirSync(PROJECTS_DIR).filter(f => {
            return fs.statSync(path.join(PROJECTS_DIR, f)).isDirectory();
        });
        
        res.json({ success: true, projects });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

app.post('/api/projects/load', (req, res) => {
    try {
        const { projectName } = req.body;
        if (!projectName) return res.status(400).json({ success: false, error: "Missing projectName" });
        
        const PROJECTS_DIR = path.resolve(__dirname, '../projects');
        const PROJECT_DIR = path.resolve(__dirname, '../workspace');
        const sourceDir = path.join(PROJECTS_DIR, projectName);
        const fs = require('fs');
        
        if (!fs.existsSync(sourceDir)) {
            return res.status(404).json({ success: false, error: "Project not found" });
        }
        
        const workspaceSrc = path.join(PROJECT_DIR, 'src');
        if (fs.existsSync(workspaceSrc)) {
            fs.rmSync(workspaceSrc, { recursive: true, force: true });
        }
        
        function copyDir(src, dest) {
            if (!fs.existsSync(dest)) {
                fs.mkdirSync(dest, { recursive: true });
            }
            let entries = fs.readdirSync(src, { withFileTypes: true });
            for (let entry of entries) {
                if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name === '.DS_Store') continue;
                let srcPath = path.join(src, entry.name);
                let destPath = path.join(dest, entry.name);
                if (entry.isDirectory()) {
                    copyDir(srcPath, destPath);
                } else {
                    fs.copyFileSync(srcPath, destPath);
                }
            }
        }
        
        copyDir(sourceDir, PROJECT_DIR);
        
        undoStack = [];
        redoStack = [];
        
        res.json({ success: true });
    } catch (error) {
        console.error(error);
        res.status(500).json({ success: false, error: error.message });
    }
});

const PORT = process.env.STUDIO_PORT || 18102;
app.listen(PORT, '127.0.0.1', () => {
    console.log(`AST Compiler Server running on http://127.0.0.1:${PORT}`);
});

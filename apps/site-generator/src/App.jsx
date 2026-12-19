import { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { 
  ChevronDown, ChevronRight, Eye, Play, Download, HelpCircle, 
  Plus, Trash2, Folder, Camera, Undo2, Redo2, Smartphone, 
  Monitor, Tablet, ZoomIn, ZoomOut, Search, Sparkles, 
  Layers, Box, Database, X, ArrowUp, Copy, Check, Upload, Square, Sparkle
} from 'lucide-react';
import TemplateGallery from './TemplateGallery';
import PropertyEditor from './components/PropertyEditor';
import LayersPanel from './components/LayersPanel';
import DropdownMenu from './components/DropdownMenu';
import StyleSelector from './components/StyleSelector';
import DarkVeil from './components/DarkVeil';
import TerminalLoaderOverlay from './components/TerminalLoaderOverlay';
import { generateEnrichedPrompt } from './utils/prompt-generator';
import { STYLE_SYSTEMS } from './data/styles';
import { getApiUrl, getPreviewUrl, detectPreviewPort, CONFIG } from './config';

function App() {
  const [prompt, setPrompt] = useState('');
  const [selectedStyle, setSelectedStyle] = useState('auto');
  const [loading, setLoading] = useState(false);
  const [showTerminalLoader, setShowTerminalLoader] = useState(false);
  const [lastPromptSnippet, setLastPromptSnippet] = useState('');
  const [currentStep, setCurrentStep] = useState(null); // { stage, msg }
  const [builderMode, setBuilderMode] = useState('website'); // 'website', 'tool', or 'mobile'

  // Theme State
  const [isDarkMode, setIsDarkMode] = useState(() => {
    try {
      if (localStorage.getItem('theme') === 'dark') return true;
      if (document.body && document.body.classList.contains('dark-mode')) return true;
      if (window.parent && window.parent !== window) {
        try {
          return window.parent.document.body.classList.contains('dark-mode');
        } catch (e) {
          // Cross-origin fallback
        }
      }
    } catch (e) {
      console.warn("Theme init fallback", e);
    }
    return false;
  });
  useEffect(() => {
    if (isDarkMode) {
      document.body.classList.add('dark-mode');
    } else {
      document.body.classList.remove('dark-mode');
    }
  }, [isDarkMode]);
  useEffect(() => {
    const handleThemeMessage = event => {
      if (event.data && event.data.type === 'SET_THEME') {
        setIsDarkMode(event.data.theme === 'dark');
      }
    };
    window.addEventListener('message', handleThemeMessage);
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage({
          type: 'REQUEST_THEME'
        }, '*');
      }
    } catch (e) {}
    return () => window.removeEventListener('message', handleThemeMessage);
  }, []);
  const [iframeUrl, setIframeUrl] = useState('');
  const [siteId, setSiteId] = useState(null);

  // Projects State
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [showProjectsModal, setShowProjectsModal] = useState(false);
  const [showPreviewModal, setShowPreviewModal] = useState(false);
  const [projectsList, setProjectsList] = useState([]);
  const [currentProjectName, setCurrentProjectName] = useState('architect');
  const [saveStatus, setSaveStatus] = useState(null); // null | 'saving' | 'success' | 'error'
  const [publishing, setPublishing] = useState(false);

  // Real Mutation Save Status & History State (SB-04, SB-08)
  const [mutationStatus, setMutationStatus] = useState('saved'); // 'saved' | 'saving' | 'error'
  const [lastFailedMutation, setLastFailedMutation] = useState(null);
  const [canUndo, setCanUndo] = useState(false);
  const [canRedo, setCanRedo] = useState(false);
  const [widgetSearch, setWidgetSearch] = useState('');
  const [attachedAsset, setAttachedAsset] = useState(null);
  const assetFileInputRef = useRef(null);
  const designUploadInputRef = useRef(null);
  const iframeScrollRef = useRef({ x: 0, y: 0 });

  // Phase 2 & 3 Navigation and Structure
  const [openMenu, setOpenMenu] = useState(null); // 'proj' | 'page' | 'run' | null
  const [registryCategories, setRegistryCategories] = useState([]);
  const [availableWorkflows, setAvailableWorkflows] = useState([
    { id: 'wf_lead_scorer', name: 'Lead Scorer' },
    { id: 'wf_refund_processor', name: 'Refund Processor' },
    { id: 'wf_welcome_email', name: 'Welcome Email Automation' }
  ]);
  const [pageVariables, setPageVariables] = useState([
    { name: 'title', initialValue: '"Experience"' }
  ]);
  const [stateVarName, setStateVarName] = useState('');
  const [stateVarVal, setStateVarVal] = useState('');
  const [stateVarError, setStateVarError] = useState('');
  const [newPageInput, setNewPageInput] = useState('');
  const [showNewPageForm, setShowNewPageForm] = useState(false);
  const [deletePageConfirm, setDeletePageConfirm] = useState(false);
  const [showCommandPalette, setShowCommandPalette] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState('');
  const [paletteIndex, setPaletteIndex] = useState(0);
  const [showCheatsheet, setShowCheatsheet] = useState(false);
  const [showHowToRun, setShowHowToRun] = useState(false);
  const [contextMenu, setContextMenu] = useState(null); // { x, y, astId }
  const [scopeManual, setScopeManual] = useState(null); // null | 'This selection' | 'This page' | 'Whole site'
  const abortControllerRef = useRef(null);

  // V2 UI State: Tabs Layers/Add/Data and Design/Logic/Copilot (SB-10, SB-30)
  const [isLeftPanelOpen, setIsLeftPanelOpen] = useState(true);
  const [isRightPanelOpen, setIsRightPanelOpen] = useState(true);
  const [activeRightTab, setActiveRightTab] = useState('design'); // 'design' | 'logic' | 'copilot'
  const [activeSidebarTab, setActiveSidebarTab] = useState('layers'); // 'layers' | 'add' | 'data'

  const initialMessages = {
    website: "I'm your Finch OS Site Architect. I can design multi-page web applications and inject responsive UI components straight into your canvas. What are we building today?",
    tool: "I'm your Finch Internal Tool Builder. Describe the tool you need — forms, dashboards, AI processors, CRUD apps — and I'll generate it with live backend bindings. What are we building?",
    mobile: "I'm your Mobile App Builder (Beta). Describe the mobile screen or flow you want to design. What are we building?"
  };
  const [messages, setMessages] = useState([{
    role: 'assistant',
    content: initialMessages.website
  }]);

  // Update initial message when mode changes (only if no other messages)
  useEffect(() => {
    if (messages.length === 1 && messages[0].role === 'assistant') {
      setMessages([{
        role: 'assistant',
        content: initialMessages[builderMode] || initialMessages.website
      }]);
    }
  }, [builderMode]);

  const [activePage, setActivePage] = useState('pages/Home.jsx');
  const [activeRoute, setActiveRoute] = useState('/');
  const [pages, setPages] = useState([{
    id: 'pages/Home.jsx',
    name: 'Home',
    route: '/'
  }]);
  const [treeRefreshTick, setTreeRefreshTick] = useState(0);
  const [showGallery, setShowGallery] = useState(false);
  const [selectedAstId, setSelectedAstId] = useState(null);
  const [propertyEditor, setPropertyEditor] = useState({
    className: '',
    tagName: '',
    src: null,
    textContent: null,
    workflowId: ''
  });
  const [injecting, setInjecting] = useState(false);
  const [pendingWidget, setPendingWidget] = useState(null); // click-to-inject: armed widget name
  const [breakpoint, setBreakpoint] = useState('desktop');
  const [scale, setScale] = useState(100);
  const [targetBreakpoint, setTargetBreakpoint] = useState('sync'); // sync, base, md, lg
  const [dataBinding, setDataBinding] = useState({
    varName: '',
    initialValue: '""',
    propName: 'children',
    expression: ''
  });
  const [stateSuccess, setStateSuccess] = useState(false);
  const messagesEndRef = useRef(null);
  const updateTimeoutRef = useRef(null);

  // Active Breakpoint Prefix for responsive editing (SB-31)
  const activeBreakpointPrefix = targetBreakpoint !== 'sync'
    ? (targetBreakpoint === 'base' ? '' : (targetBreakpoint.endsWith(':') ? targetBreakpoint : `${targetBreakpoint}:`))
    : (breakpoint === 'tablet' ? 'max-lg:' : (breakpoint === 'mobile' ? 'max-md:' : ''));

  const checkHistoryStatus = useCallback(async (pageFile = activePage) => {
    try {
      const res = await fetch(getApiUrl(`/api/ast/history-status?fileName=${encodeURIComponent(pageFile)}`));
      if (res.ok) {
        const data = await res.json();
        setCanUndo(!!data.canUndo);
        setCanRedo(!!data.canRedo);
      }
    } catch (e) {}
  }, [activePage]);

  useEffect(() => {
    checkHistoryStatus();
  }, [activePage, treeRefreshTick, checkHistoryStatus]);

  useEffect(() => {
    detectPreviewPort().then(port => {
      if (!iframeUrl) {
        setIframeUrl(getPreviewUrl(activeRoute));
      }
    });
  }, []);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth"
    });
  };
  useEffect(() => {
    scrollToBottom();
  }, [messages, selectedAstId, isRightPanelOpen]); // Also scroll when chat becomes visible

  useEffect(() => {
    fetch(getApiUrl('/api/pages')).then(res => res.json()).then(data => {
      if (data.success && data.pages) {
        setPages(data.pages);
      }
    }).catch(console.error);

    fetch(getApiUrl('/api/registry/components')).then(res => res.json()).then(data => {
      if (data.success && data.registry) {
        setRegistryCategories(data.registry);
      }
    }).catch(console.error);

    fetch(getApiUrl('/api/workflows')).then(res => res.json()).then(data => {
      if (data.success && data.workflows) {
        setAvailableWorkflows(data.workflows);
      }
    }).catch(console.error);
  }, []);

  useEffect(() => {
    if (activePage) {
      fetch(getApiUrl(`/api/ast/state?fileName=${encodeURIComponent(activePage)}`))
        .then(res => res.json())
        .then(data => {
          if (data.success && data.variables) {
            setPageVariables(data.variables);
          }
        })
        .catch(() => {});
    }
  }, [activePage, treeRefreshTick]);

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setLoading(false);
    setShowTerminalLoader(false);
    setCurrentStep(null);
    setMessages(prev => [...prev, {
      role: 'assistant',
      content: 'Generation cancelled.'
    }]);
  };

  const handleSend = async e => {
    if (e && e.preventDefault) e.preventDefault();
    const textOverride = typeof e === 'string' ? e : undefined;
    const messageToSend = textOverride || prompt;
    if (!messageToSend.trim()) return;
    const userMessage = messageToSend;

    // Only clear the input box if we used it
    if (!textOverride) {
      setPrompt('');
    }

    // Quick style edit check (SB-65) - fast patch without 180s full regeneration
    const styleKeywords = /(make|turn|change|set|round|color|background|border|shadow|padding|bg-|text-|rounded-)/i;
    if (selectedAstId && styleKeywords.test(userMessage) && !userMessage.toLowerCase().includes('section') && !userMessage.toLowerCase().includes('page') && !userMessage.toLowerCase().includes('generate')) {
      const lower = userMessage.toLowerCase();
      let patches = [];
      if (lower.includes('red')) patches.push('bg-red-500 text-white');
      else if (lower.includes('blue')) patches.push('bg-blue-600 text-white');
      else if (lower.includes('green') || lower.includes('emerald')) patches.push('bg-emerald-600 text-white');
      else if (lower.includes('purple')) patches.push('bg-purple-600 text-white');
      else if (lower.includes('amber') || lower.includes('yellow')) patches.push('bg-amber-500 text-black');
      else if (lower.includes('dark') || lower.includes('black')) patches.push('bg-zinc-900 text-white');
      else if (lower.includes('white')) patches.push('bg-white text-zinc-900');

      if (lower.includes('round')) patches.push('rounded-xl');
      if (lower.includes('shadow')) patches.push('shadow-lg');
      if (lower.includes('border')) patches.push('border border-zinc-700');
      if (lower.includes('pad')) patches.push('p-4');

      const words = userMessage.split(/\s+/);
      words.forEach(w => {
        if (/^(bg-|text-|rounded|p-|px-|py-|m-|mx-|my-|border|shadow|flex|grid|w-|h-)/.test(w)) {
          patches.push(w);
        }
      });

      if (patches.length > 0) {
        const patchStr = patches.join(' ');
        const currentCls = propertyEditor.className || '';
        const merged = `${currentCls} ${patchStr}`.trim();
        handleClassNameChange(merged);
        setMessages(prev => [
          ...prev,
          { role: 'user', content: userMessage },
          { role: 'assistant', content: `Applied quick style patch to ${selectedAstId}: added \`${patchStr}\`. Press Cmd+Z to undo.` }
        ]);
        return;
      }
    }

    // Generate enriched prompt with active style system rules
    const {
      enrichedPrompt,
      styleConfig
    } = generateEnrichedPrompt(userMessage, selectedStyle, builderMode);
    setMessages(prev => [...prev, {
      role: 'user',
      content: userMessage,
      styleName: styleConfig.name,
      styleIcon: styleConfig.icon
    }]);
    setLastPromptSnippet(userMessage);
    setLoading(true);
    setShowTerminalLoader(true);
    setCurrentStep({
      stage: 'planning',
      msg: `Applying ${styleConfig.name} style system...`
    });
    // Immediately open workspace view so progress & chat are visible during generation
    if (!siteId) setSiteId('local-workspace');

    // Dynamic progress step timers
    const stepTimer1 = setTimeout(() => {
      setCurrentStep({
        stage: 'llm',
        msg: `Writing multi-page component code...`
      });
    }, 2500);

    const stepTimer2 = setTimeout(() => {
      setCurrentStep({
        stage: 'ast',
        msg: `Compiling & injecting AST canvas nodes...`
      });
    }, 6000);

    abortControllerRef.current = new AbortController();

    try {
      // Call the Agentic Design Layer (Prompter Layer) with enriched style rules
      let endpoint = getApiUrl('/api/prompter/generate');
      if (!selectedAstId) {
        endpoint = getApiUrl('/api/prompter/generate-site');
      }
      const payload = {
        prompt: enrichedPrompt,
        rawPrompt: userMessage,
        styleId: selectedStyle,
        styleName: styleConfig.name,
        fileName: activePage || 'pages/Home.jsx',
        targetAstId: selectedAstId,
        builderMode: builderMode,
        imageUrl: attachedAsset?.url || undefined
      };
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(payload),
        signal: abortControllerRef.current.signal
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        throw new Error(data.error || data.detail || data.message || `Server error ${response.status}`);
      }

      // Success!
      if (!siteId) setSiteId('local-workspace');
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: "I've generated the design and injected it into the canvas! How does it look?"
      }]);

      // Tell the iframe to refresh and re-render the injected AST
      const newUrl = getPreviewUrl(activeRoute, new Date().getTime());
      setIframeUrl(newUrl);
      const iframeEl = document.getElementById('preview-iframe');
      if (iframeEl) {
        iframeEl.src = newUrl;
      }
      window.dispatchEvent(new CustomEvent('AST_MUTATION'));
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(activePage);
    } catch (err) {
      if (err.name === 'AbortError') {
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: "Generation was stopped."
        }]);
        return;
      }
      if (!siteId) setSiteId('local-workspace'); // Show the chat so the error is visible
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Error: ${err.message}`
      }]);
    } finally {
      clearTimeout(stepTimer1);
      clearTimeout(stepTimer2);
      setLoading(false);
      setCurrentStep(null);
      abortControllerRef.current = null;
    }
  };

  const handlePlan = async e => {
    if (e && e.preventDefault) e.preventDefault();
    const textOverride = typeof e === 'string' ? e : undefined;
    const messageToSend = textOverride || prompt;
    if (!messageToSend.trim()) return;
    const userMessage = messageToSend;

    if (!textOverride) {
      setPrompt('');
    }

    setMessages(prev => [...prev, {
      role: 'user',
      content: "[PLANNER] " + userMessage,
    }]);
    setLoading(true);
    setCurrentStep({
      stage: 'planning',
      msg: `Consulting Hierarchical Planner...`
    });
    // Immediately open workspace view so progress & chat are visible during planning
    if (!siteId) setSiteId('local-workspace');

    try {
      const response = await fetch(getApiUrl('/api/planner/execute'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ goal: userMessage })
      });
      const data = await response.json();
      if (!response.ok || data.status !== 'success') {
        throw new Error(data.detail || data.message || `Server error ${response.status}`);
      }

      let planText = "Planner Output:\n\n";
      if (data.result && data.result.final_output) {
          planText += data.result.final_output;
      } else {
          planText += JSON.stringify(data.result, null, 2);
      }

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: planText
      }]);
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Planner Error: ${err.message}`
      }]);
    } finally {
      setLoading(false);
      setCurrentStep(null);
    }
  };
  const handleKeyDown = e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };
  const handleInjectTemplate = async componentId => {
    setInjecting(true);
    setMessages(prev => [...prev, {
      role: 'user',
      content: `Inject ${componentId}`
    }]);
    setMessages(prev => [...prev, {
      role: 'assistant',
      content: `Injecting ${componentId} into the layout...`
    }]);
    try {
      const response = await fetch(getApiUrl('/api/ast/inject'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          componentId,
          targetAstId: selectedAstId,
          fileName: activePage
        })
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        throw new Error(data.error || 'Failed to inject template');
      }

      // Let Vite HMR handle the refresh automatically, update the AST layers
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(activePage);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Successfully injected ${componentId}! Click on the new elements to edit them.`
      }]);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Failed to inject component: ${err.message}`
      }]);
    } finally {
      setInjecting(false);
    }
  };
  const handleResetCanvas = async () => {
    setLoading(true);
    try {
      let targetFile = activePage;
      if (!targetFile || targetFile === 'App.jsx') {
        targetFile = 'pages/Home.jsx';
      }
      await fetch(getApiUrl('/api/ast/reset'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          fileName: targetFile
        })
      });
      setMessages([{
        role: 'assistant',
        content: "Starting a new project. What are we building?"
      }]);
      setSiteId(null);
      setIframeUrl(getPreviewUrl(activeRoute, new Date().getTime()));
      setTreeRefreshTick(t => t + 1);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };
  const handleSaveProject = async () => {
    const name = currentProjectName.trim();
    if (!name) return;
    try {
      setLoading(true);
      setSaveStatus('saving');
      const previewImage = await new Promise(resolve => {
        const handleMessage = e => {
          if (e.data && e.data.type === 'SCREENSHOT_RESULT') {
            window.removeEventListener('message', handleMessage);
            resolve(e.data.dataUrl);
          }
        };
        window.addEventListener('message', handleMessage);
        const iframe = document.getElementById('preview-iframe');
        if (iframe && iframe.contentWindow) {
          iframe.contentWindow.postMessage({
            type: 'REQUEST_SCREENSHOT'
          }, '*');
        } else {
          window.removeEventListener('message', handleMessage);
          resolve(null);
        }
        setTimeout(() => {
          window.removeEventListener('message', handleMessage);
          resolve(null);
        }, 2000);
      });
      const res = await fetch(getApiUrl('/api/projects/save'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          projectName: name,
          previewImage
        })
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.error || 'Failed to save project');
      }
      setSaveStatus('success');
      fetch(getApiUrl('/api/projects'))
        .then(r => r.json())
        .then(d => { if (d.success && d.projects) setProjectsList(d.projects); })
        .catch(() => {});
      setTimeout(() => {
        setShowSaveModal(false);
        setSaveStatus(null);
      }, 600);
    } catch (err) {
      console.error('Save Project Error:', err);
      setSaveStatus('error');
    } finally {
      setLoading(false);
    }
  };
  const handleLoadProjects = async () => {
    try {
      const res = await fetch(getApiUrl('/api/projects'));
      const data = await res.json();
      if (data.success) {
        setProjectsList(data.projects);
        setShowProjectsModal(true);
      }
    } catch (err) {
      console.error(err);
    }
  };
  const handleLoadProject = async projectName => {
    try {
      setLastPromptSnippet(`Blueprint: ${projectName}`);
      setLoading(true);
      setShowTerminalLoader(true);
      await fetch(getApiUrl('/api/projects/load'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          projectName
        })
      });
      setCurrentProjectName(projectName);
      setShowProjectsModal(false);
      setSiteId('local-workspace');
      setIframeUrl(getPreviewUrl(activeRoute, new Date().getTime()));
      
      fetch(getApiUrl('/api/pages'))
        .then(res => res.json())
        .then(data => { if (data.success && data.pages) setPages(data.pages); })
        .catch(console.error);

      window.dispatchEvent(new CustomEvent('AST_MUTATION'));
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(activePage);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };
  const handleExportCode = async () => {
    const safeZipName = currentProjectName ? currentProjectName.replace(/[^a-zA-Z0-9_-]/g, '_') : 'bonsai-project';
    const exportUrl = getApiUrl(`/api/export-project.zip?name=${encodeURIComponent(safeZipName)}`);
    try {
      if (window.top !== window) {
        window.top.postMessage({
          type: 'OPEN_EXTERNAL_URL',
          url: exportUrl
        }, '*');
      }
      
      const response = await fetch(exportUrl);
      if (!response.ok) throw new Error(`Export HTTP ${response.status}`);
      const blob = await response.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = `${safeZipName}.zip`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error('Export error:', error);
      const a = document.createElement('a');
      a.href = exportUrl;
      a.download = `${safeZipName}.zip`;
      a.target = '_blank';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  };
  const handlePublishLocal = async () => {
    try {
      setPublishing(true);
      const res = await fetch(getApiUrl('/api/publish-local'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ route: activeRoute })
      });
      const data = await res.json();
      if (data.success && data.url) {
        const targetUrl = data.url;
        
        if (window.top !== window) {
          window.top.postMessage({
            type: 'OPEN_EXTERNAL_URL',
            url: targetUrl
          }, '*');
        }

        const win = window.open(targetUrl, '_blank', 'noopener,noreferrer');
        if (!win) {
          const a = document.createElement('a');
          a.href = targetUrl;
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
        }
      } else {
        console.error('Failed to launch live server:', data.error);
      }
    } catch (err) {
      console.error('Publish Local Error:', err);
    } finally {
      setPublishing(false);
    }
  };

  // Handle AST Selection and Drops from iframe
  useEffect(() => {
    const handleMessage = e => {
      console.log('MESSAGE HANDLER TRIGGERED in App.jsx:', e.data);
      const data = typeof e.data === 'string' ? (() => { try { return JSON.parse(e.data); } catch(err) { return null; } })() : e.data;
      if (!data) return;

      if (data.type === 'OPEN_COPILOT') {
        setIsRightPanelOpen(true);
        setActiveRightTab('copilot');
        setTimeout(() => {
          const cpIn = document.getElementById('cpIn');
          if (cpIn) cpIn.focus();
        }, 50);
      } else if (data.type === 'CANVAS_CONTEXT_MENU') {
        setContextMenu({ x: data.clientX, y: data.clientY, astId: data.astId });
      } else if (data.type === 'AST_TREE_UPDATE') {
        if (data.tree) {
          // setLayers(data.tree.children || []);
        }
      } else if (data.type === 'AST_SELECT') {
        const astId = data.astId;
        setSelectedAstId(astId);
        setIsRightPanelOpen(true);
        if (astId && activeRightTab !== 'copilot') {
          setActiveRightTab('design');
        }

        // Sync activePage based on the astId prefix (e.g. Home-1-1234 -> pages/Home.jsx)
        let derivedFileName = activePage || 'pages/Home.jsx';
        if (astId) {
          const prefix = astId.split('-')[0];
          derivedFileName = prefix === 'App' ? 'App.jsx' : `pages/${prefix}.jsx`;
          setActivePage(derivedFileName);
        }
        setPropertyEditor({
          className: data.className,
          tagName: data.tagName || 'div',
          src: data.src || null,
          textContent: data.textContent || null,
          workflowId: data.workflowId || ''
        });
        // Click-to-inject: if a widget is armed, inject it into the clicked element
        if (window.__pendingWidget) {
          const widgetName = window.__pendingWidget;
          window.__pendingWidget = null;
          setPendingWidget(null);
          handleInjectWidget(widgetName, astId, derivedFileName);
        }

        // Bubble up to outer shell
        if (window.parent && window.parent !== window) {
          window.parent.postMessage(data, '*');
        }
      } else if (data.type === 'LAYER_ACTION') {
        const { action, astId } = data;
        if (action === 'delete') {
          handleLayerAction('delete-node', { astId });
          if (selectedAstId === astId) setSelectedAstId(null);
        } else if (action === 'duplicate') {
          handleLayerAction('duplicate-node', { astId });
        } else if (action === 'parent') {
          const iframe = document.getElementById('preview-iframe');
          if (iframe && iframe.contentWindow) {
            iframe.contentWindow.postMessage({ type: 'SELECT_PARENT_NODE', astId }, '*');
          }
        }
      } else if (data.type === 'CANVAS_SCROLL') {
        iframeScrollRef.current = { x: data.scrollX || 0, y: data.scrollY || 0 };
      } else if (data.type === 'KEY_EVENT') {
        handleGlobalKeyEvent(data);
      } else if (data.type === 'WIDGET_DROPPED') {
        // If dataTransfer worked (same origin), use it, otherwise use our fallback
        const compId = e.data.componentId || window.currentlyDraggingWidget;
        if (compId) {
          handleInjectWidget(compId, e.data.astId);
        }
      } else if (e.data && e.data.type === 'TAG_CHANGE') {
        setMutationStatus('saving');
        fetch(getApiUrl('/api/ast/mutate-tag'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: e.data.astId,
            tagName: e.data.tagName,
            fileName: activePage
          })
        }).then(res => res.json()).then(resData => {
          if (resData.success) {
            setMutationStatus('saved');
            checkHistoryStatus(activePage);
          } else {
            setMutationStatus('error');
          }
        }).catch(() => setMutationStatus('error'));
      } else if (e.data && e.data.type === 'ATTR_CHANGE') {
        setMutationStatus('saving');
        fetch(getApiUrl('/api/ast/mutate-attr'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: e.data.astId,
            attrName: e.data.attrName,
            attrValue: e.data.attrValue,
            fileName: activePage
          })
        }).then(res => res.json()).then(resData => {
          if (resData.success) {
            setMutationStatus('saved');
            checkHistoryStatus(activePage);
          } else {
            setMutationStatus('error');
          }
        }).catch(() => setMutationStatus('error'));
      } else if (e.data && e.data.type === 'PROPERTY_CHANGE') {
        setMutationStatus('saving');
        fetch(getApiUrl('/api/ast/mutate-class'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: e.data.astId,
            className: e.data.className,
            fileName: activePage
          })
        }).then(res => res.json()).then(resData => {
          if (resData.success) {
            setMutationStatus('saved');
            checkHistoryStatus(activePage);
          } else {
            setMutationStatus('error');
          }
        }).catch(() => setMutationStatus('error'));
      } else if (e.data && e.data.type === 'TEXT_CHANGE') {
        const derivedFileName = (e.data.astId && e.data.astId.split('-')[0] === 'App')
          ? 'App.jsx'
          : (e.data.astId && e.data.astId.split('-')[0] ? `pages/${e.data.astId.split('-')[0]}.jsx` : (activePage || 'pages/Home.jsx'));
        setMutationStatus('saving');
        fetch(getApiUrl('/api/ast/mutate-text'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: e.data.astId,
            text: e.data.text,
            fileName: derivedFileName
          })
        }).then(res => res.json()).then(resData => {
          if (resData.success) {
            setMutationStatus('saved');
            setTreeRefreshTick(t => t + 1);
            checkHistoryStatus(derivedFileName);
          } else {
            setMutationStatus('error');
          }
        }).catch(err => {
          console.error('Failed to save inline text edit:', err);
          setMutationStatus('error');
        });
        setPropertyEditor(prev => ({ ...prev, textContent: e.data.text }));
      } else if (e.data && e.data.type === 'INLINE_TEXT_INPUT') {
        setPropertyEditor(prev => ({ ...prev, textContent: e.data.text }));
      } else if (e.data && e.data.type === 'INJECT_AURA_BLOCKS') {
        const blocks = e.data.blocks;
        const currentAstId = selectedAstId;
        setInjecting(true);
        setMutationStatus('saving');
        fetch(getApiUrl('/api/ast/inject-structured-blocks'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            fileName: activePage,
            blocks: blocks,
            targetAstId: currentAstId
          })
        }).then(res => res.json()).then(data => {
          setInjecting(false);
          if (data.success) {
            setMutationStatus('saved');
            window.dispatchEvent(new CustomEvent('AST_MUTATION'));
            checkHistoryStatus(activePage);
          } else {
            setMutationStatus('error');
            console.error("Injection failed:", data.error);
            alert("Failed to inject section: " + data.error);
          }
        }).catch(err => {
          setInjecting(false);
          setMutationStatus('error');
          console.error(err);
          alert("Network error during injection");
        });
      }
    };
    window.addEventListener('message', handleMessage);
    const handleNav = e => {
      const routePath = e.detail.startsWith('/') ? e.detail : '/' + e.detail;
      setActiveRoute(routePath);
      const newUrl = `http://localhost:3000${routePath}?t=${new Date().getTime()}`;
      setIframeUrl(newUrl);
      const iframeEl = document.getElementById('preview-iframe');
      if (iframeEl) iframeEl.src = newUrl;
    };
    window.addEventListener('NAVIGATE_PAGE', handleNav);
    return () => {
      window.removeEventListener('message', handleMessage);
      window.removeEventListener('NAVIGATE_PAGE', handleNav);
    };
  }, [activePage, selectedAstId]);

  const handleInjectWidget = async (componentId, targetAstId, explicitFileName) => {
    try {
      const targetFile = explicitFileName || (targetAstId && targetAstId.split('-')[0] === 'App'
        ? 'App.jsx'
        : (targetAstId && targetAstId.split('-')[0] ? `pages/${targetAstId.split('-')[0]}.jsx` : (activePage || 'pages/Home.jsx')));

      setMutationStatus('saving');
      const response = await fetch(getApiUrl('/api/ast/inject'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          componentId: componentId.startsWith('core-widgets/') ? componentId : `core-widgets/${componentId}`,
          targetAstId: targetAstId || null,
          position: 'inside',
          fileName: targetFile
        })
      });
      const data = await response.json();
      if (!response.ok || !data.success) throw new Error(data.error);
      setMutationStatus('saved');
      window.dispatchEvent(new CustomEvent('AST_MUTATION'));
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(targetFile);
    } catch (err) {
      console.error('Inject error:', err);
      setMutationStatus('error');
    }
  };
  const handleClassNameChange = newClassName => {
    setPropertyEditor(prev => ({
      ...prev,
      className: newClassName
    }));
    // Post to iframe for immediate visual feedback without waiting for debounce/HMR
    const iframe = document.querySelector('iframe');
    if (iframe && iframe.contentWindow && selectedAstId) {
      iframe.contentWindow.postMessage({
        type: 'UPDATE_CLASS',
        astId: selectedAstId,
        className: newClassName
      }, '*');
    }
    if (updateTimeoutRef.current) {
      clearTimeout(updateTimeoutRef.current);
    }
    updateTimeoutRef.current = setTimeout(async () => {
      if (!selectedAstId) return;
      setMutationStatus('saving');
      try {
        const res = await fetch(getApiUrl('/api/ast/mutate-class'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: selectedAstId,
            className: newClassName,
            fileName: activePage
          })
        });
        const data = await res.json();
        if (data.success) {
          setMutationStatus('saved');
          checkHistoryStatus(activePage);
        } else {
          setMutationStatus('error');
          setLastFailedMutation(() => () => handleClassNameChange(newClassName));
        }
      } catch (err) {
        console.error(err);
        setMutationStatus('error');
        setLastFailedMutation(() => () => handleClassNameChange(newClassName));
      }
    }, 400);
  };

  const handleUpdateAttr = async (astId, attrName, attrValue) => {
    // Update iframe DOM immediately for snappy feedback
    const iframe = document.querySelector('iframe');
    if (iframe && iframe.contentWindow) {
      iframe.contentWindow.postMessage({
        type: 'UPDATE_ATTR',
        astId: astId,
        attrName: attrName,
        attrValue: attrValue
      }, '*');
    }
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/ast/mutate-attr'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          astId,
          attrName,
          attrValue,
          fileName: activePage
        })
      });
      const data = await res.json();
      if (data.success) {
        setMutationStatus('saved');
        checkHistoryStatus(activePage);
      } else {
        setMutationStatus('error');
        setLastFailedMutation(() => () => handleUpdateAttr(astId, attrName, attrValue));
      }
    } catch (err) {
      console.error(err);
      setMutationStatus('error');
      setLastFailedMutation(() => () => handleUpdateAttr(astId, attrName, attrValue));
    }
  };

  const handleUpdateText = async newText => {
    setPropertyEditor(prev => ({
      ...prev,
      textContent: newText
    }));
    if (!selectedAstId) return;

    // Update iframe DOM immediately for snappy feedback
    const iframe = document.querySelector('iframe');
    if (iframe && iframe.contentWindow) {
      iframe.contentWindow.postMessage({
        type: 'UPDATE_TEXT',
        astId: selectedAstId,
        textContent: newText
      }, '*');
    }
    if (updateTimeoutRef.current) {
      clearTimeout(updateTimeoutRef.current);
    }
    updateTimeoutRef.current = setTimeout(async () => {
      setMutationStatus('saving');
      try {
        const derivedFileName = (selectedAstId && selectedAstId.split('-')[0] === 'App')
          ? 'App.jsx'
          : (selectedAstId && selectedAstId.split('-')[0] ? `pages/${selectedAstId.split('-')[0]}.jsx` : (activePage || 'pages/Home.jsx'));
        const res = await fetch(getApiUrl('/api/ast/mutate-text'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            astId: selectedAstId,
            text: newText,
            fileName: derivedFileName
          })
        });
        const data = await res.json();
        if (data.success) {
          setMutationStatus('saved');
          setTreeRefreshTick(t => t + 1);
          checkHistoryStatus(derivedFileName);
        } else {
          setMutationStatus('error');
          setLastFailedMutation(() => () => handleUpdateText(newText));
        }
      } catch (err) {
        console.error("Network error mutating text:", err);
        setMutationStatus('error');
        setLastFailedMutation(() => () => handleUpdateText(newText));
      }
    }, 400);
  };

  const handleLayerAction = async (endpoint, payload = {}) => {
    const targetAstId = payload.astId || selectedAstId;
    if (!targetAstId) return;
    const targetFile = payload.fileName || (targetAstId.startsWith('App') ? 'App.jsx' : `pages/${targetAstId.split('-')[0]}.jsx`) || activePage;
    
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl(`/api/ast/${endpoint}`), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          astId: targetAstId,
          fileName: targetFile,
          ...payload
        })
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.error || 'Layer action failed');
      }
      setMutationStatus('saved');
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(targetFile);
    } catch (err) {
      console.error(`Layer action (${endpoint}) error:`, err);
      setMutationStatus('error');
      setLastFailedMutation(() => () => handleLayerAction(endpoint, payload));
    }
  };

  const handleUpdateTag = async newTag => {
    if (!selectedAstId) return;
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/ast/mutate-tag'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          astId: selectedAstId,
          tag: newTag,
          fileName: activePage
        })
      });
      const data = await res.json();
      if (data.success) {
        setPropertyEditor(prev => ({
          ...prev,
          tagName: newTag
        }));
        setMutationStatus('saved');
        setTreeRefreshTick(t => t + 1);
        checkHistoryStatus(activePage);
      } else {
        setMutationStatus('error');
        setLastFailedMutation(() => () => handleUpdateTag(newTag));
      }
    } catch (err) {
      console.error(err);
      setMutationStatus('error');
      setLastFailedMutation(() => () => handleUpdateTag(newTag));
    }
  };

  const handleUndo = async () => {
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/ast/undo'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fileName: activePage })
      });
      const data = await res.json();
      if (data.success) {
        setCanUndo(!!data.canUndo);
        setCanRedo(!!data.canRedo);
        setMutationStatus('saved');
        setTreeRefreshTick(t => t + 1);
        window.dispatchEvent(new CustomEvent('AST_MUTATION'));
      } else {
        setMutationStatus('saved');
      }
    } catch (err) {
      console.error('Undo error:', err);
      setMutationStatus('error');
      setLastFailedMutation(() => handleUndo);
    }
  };

  const handleRedo = async () => {
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/ast/redo'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fileName: activePage })
      });
      const data = await res.json();
      if (data.success) {
        setCanUndo(!!data.canUndo);
        setCanRedo(!!data.canRedo);
        setMutationStatus('saved');
        setTreeRefreshTick(t => t + 1);
        window.dispatchEvent(new CustomEvent('AST_MUTATION'));
      } else {
        setMutationStatus('saved');
      }
    } catch (err) {
      console.error('Redo error:', err);
      setMutationStatus('error');
      setLastFailedMutation(() => handleRedo);
    }
  };

  const handleRetryMutation = () => {
    if (lastFailedMutation) {
      const retryFn = lastFailedMutation;
      setLastFailedMutation(null);
      retryFn();
    }
  };

  const handleAssetFileChange = async e => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      setMutationStatus('saving');
      const formData = new FormData();
      formData.append('image', file);
      const res = await fetch(getApiUrl('/api/upload-image'), {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (data.success && data.url) {
        setAttachedAsset({ url: data.url, name: file.name });
        setMutationStatus('saved');
      } else {
        throw new Error(data.error || 'Upload failed');
      }
    } catch (err) {
      console.error('Attach Asset Error:', err);
      setMutationStatus('error');
    }
  };

  const handleGlobalKeyEvent = useCallback(e => {
    const isMeta = e.metaKey || e.ctrlKey;
    const keyLower = (e.key || '').toLowerCase();
    
    // Command Palette: Cmd+K
    if (isMeta && keyLower === 'k') {
      if (e.preventDefault) e.preventDefault();
      setShowCommandPalette(prev => !prev);
      return;
    }
    // Undo: Cmd+Z (without shift)
    if (isMeta && keyLower === 'z' && !e.shiftKey) {
      if (e.preventDefault) e.preventDefault();
      handleUndo();
      return;
    }
    // Redo: Cmd+Shift+Z or Cmd+Y
    if ((isMeta && keyLower === 'z' && e.shiftKey) || (isMeta && keyLower === 'y')) {
      if (e.preventDefault) e.preventDefault();
      handleRedo();
      return;
    }
    // Duplicate: Cmd+D
    if (isMeta && keyLower === 'd' && selectedAstId) {
      if (e.preventDefault) e.preventDefault();
      handleLayerAction('duplicate-node', { astId: selectedAstId });
      return;
    }
    // Delete: Delete or Backspace
    if ((e.key === 'Delete' || e.key === 'Backspace') && selectedAstId) {
      if (e.preventDefault) e.preventDefault();
      handleLayerAction('delete-node', { astId: selectedAstId });
      setSelectedAstId(null);
      return;
    }
    // Escape: close menus, deselect, or select parent
    if (e.key === 'Escape') {
      setOpenMenu(null);
      setContextMenu(null);
      setShowCommandPalette(false);
      setShowCheatsheet(false);
      setShowHowToRun(false);
      const iframe = document.getElementById('preview-iframe');
      if (iframe && iframe.contentWindow && selectedAstId) {
        iframe.contentWindow.postMessage({ type: 'SELECT_PARENT_NODE', astId: selectedAstId }, '*');
      }
    }
  }, [selectedAstId, activePage, canUndo, canRedo]);

  // Global keybindings on window
  useEffect(() => {
    const handleWindowKeyDown = e => {
      const isTyping = e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT' || e.target.isContentEditable);
      
      if (!isTyping && e.key === '?') {
        e.preventDefault();
        setShowCheatsheet(prev => !prev);
        return;
      }
      if (isTyping && e.key !== 'Escape' && !( (e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K') )) return;

      if ((e.metaKey || e.ctrlKey) && e.key === '\\') {
        e.preventDefault();
        setIsLeftPanelOpen(prev => !prev);
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key === '.') {
        e.preventDefault();
        setIsRightPanelOpen(prev => !prev);
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key === '/') {
        e.preventDefault();
        setIsRightPanelOpen(true);
        setActiveRightTab('copilot');
        setTimeout(() => {
          const cpInput = document.querySelector('textarea[placeholder*="Ask"]');
          if (cpInput) cpInput.focus();
        }, 50);
        return;
      }

      handleGlobalKeyEvent(e);
    };

    window.addEventListener('keydown', handleWindowKeyDown);
    return () => window.removeEventListener('keydown', handleWindowKeyDown);
  }, [handleGlobalKeyEvent]);
  const handleCreatePage = async (name, route) => {
    if (!name || !name.trim()) return;
    const cleanName = name.trim().replace(/[^a-zA-Z0-9_]/g, '');
    const cleanRoute = route ? (route.startsWith('/') ? route : '/' + route) : `/${cleanName.toLowerCase()}`;
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/pages/create'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pageName: cleanName, routePath: cleanRoute })
      });
      const data = await res.json();
      if (data.success) {
        setMutationStatus('saved');
        const pRes = await fetch(getApiUrl('/api/pages'));
        const pData = await pRes.json();
        if (pData.success && pData.pages) {
          setPages(pData.pages);
        }
        setActivePage(`pages/${cleanName}.jsx`);
        setActiveRoute(cleanRoute);
        const newUrl = getPreviewUrl(cleanRoute, Date.now());
        setIframeUrl(newUrl);
        setShowNewPageForm(false);
        setNewPageInput('');
        setTreeRefreshTick(t => t + 1);
      } else {
        setMutationStatus('error');
        alert(data.error || 'Failed to create page');
      }
    } catch (e) {
      console.error(e);
      setMutationStatus('error');
    }
  };

  const handleDeletePage = async (pageObj) => {
    if (!pageObj || pageObj.name === 'Home') return;
    if (!window.confirm(`Are you sure you want to delete "${pageObj.name}"? This cannot be undone.`)) return;
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/pages/delete'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pageName: pageObj.name })
      });
      const data = await res.json();
      if (data.success) {
        setMutationStatus('saved');
        const pRes = await fetch(getApiUrl('/api/pages'));
        const pData = await pRes.json();
        if (pData.success && pData.pages) {
          setPages(pData.pages);
        }
        setActivePage('pages/Home.jsx');
        setActiveRoute('/');
        const newUrl = getPreviewUrl('/', Date.now());
        setIframeUrl(newUrl);
        setTreeRefreshTick(t => t + 1);
      } else {
        setMutationStatus('error');
        alert(data.error || 'Failed to delete page');
      }
    } catch (e) {
      console.error(e);
      setMutationStatus('error');
    }
  };

  const handleAddState = async () => {
    const varName = stateVarName.trim();
    if (!varName) {
      setStateVarError('Variable name cannot be empty');
      return;
    }
    if (!/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(varName)) {
      setStateVarError('Must be a legal JS identifier (e.g. title, count, isActive)');
      return;
    }
    if (pageVariables.some(v => v.name === varName)) {
      setStateVarError(`Variable "${varName}" already exists on this page`);
      return;
    }
    setStateVarError('');
    setMutationStatus('saving');
    try {
      const res = await fetch(getApiUrl('/api/ast/state'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fileName: activePage || 'pages/Home.jsx',
          varName,
          initialValue: stateVarVal.trim() || '""'
        })
      });
      const data = await res.json();
      if (data.success) {
        setMutationStatus('saved');
        setStateSuccess(true);
        setTimeout(() => setStateSuccess(false), 2000);
        setPageVariables(prev => [...prev, { name: varName, initialValue: stateVarVal.trim() || '""' }]);
        setStateVarName('');
        setStateVarVal('');
        setTreeRefreshTick(t => t + 1);
        checkHistoryStatus(activePage);
      } else {
        setStateVarError(data.error || 'Failed to add state');
        setMutationStatus('error');
      }
    } catch (err) {
      console.error(err);
      setStateVarError('Network error');
      setMutationStatus('error');
    }
  };

  const handleBindData = async () => {
    if (!selectedAstId || !dataBinding.propName || !dataBinding.expression.trim()) return;
    setMutationStatus('saving');
    try {
      const response = await fetch(getApiUrl('/api/ast/bind-data'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fileName: activePage || 'pages/Home.jsx',
          astId: selectedAstId,
          propName: dataBinding.propName,
          expression: dataBinding.expression.trim()
        })
      });
      const data = await response.json();
      if (!response.ok || !data.success) throw new Error(data.error);
      setMutationStatus('saved');
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(activePage);
    } catch (err) {
      console.error('Bind data error:', err);
      setMutationStatus('error');
      setLastFailedMutation(() => handleBindData);
    }
  };

  const handleRemoveBinding = async () => {
    if (!selectedAstId || !dataBinding.propName) return;
    setMutationStatus('saving');
    try {
      const response = await fetch(getApiUrl('/api/ast/mutate-attr'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fileName: activePage || 'pages/Home.jsx',
          astId: selectedAstId,
          attrName: dataBinding.propName === 'children' ? 'children' : dataBinding.propName,
          attrValue: null
        })
      });
      const data = await response.json();
      if (!response.ok || !data.success) throw new Error(data.error);
      setMutationStatus('saved');
      setDataBinding(prev => ({ ...prev, expression: '' }));
      setTreeRefreshTick(t => t + 1);
      checkHistoryStatus(activePage);
    } catch (err) {
      console.error('Remove binding error:', err);
      setMutationStatus('error');
    }
  };

  const handleUploadDesign = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async (ev) => {
      const base64Image = ev.target?.result;
      setMutationStatus('saving');
      try {
        const res = await fetch(getApiUrl('/api/registry/generate-from-image'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            image_base64: base64Image,
            component_name: file.name.split('.')[0] || 'CustomComponent',
            high_quality: true
          })
        });
        const data = await res.json();
        if (data.success) {
          setMutationStatus('saved');
          const regRes = await fetch(getApiUrl('/api/registry/components'));
          const regData = await regRes.json();
          if (regData.success && regData.registry) {
            setRegistryCategories(regData.registry);
          }
          alert('Design converted to component successfully!');
        } else {
          setMutationStatus('error');
          alert('Failed to generate template from image: ' + data.error);
        }
      } catch (err) {
        console.error(err);
        setMutationStatus('error');
      } finally {
        if (designUploadInputRef.current) designUploadInputRef.current.value = '';
      }
    };
    reader.readAsDataURL(file);
  };

  const coreWidgets = [
    { name: 'Heading', id: 'Heading', tag: 'h2' },
    { name: 'Text', id: 'Text', tag: 'p' },
    { name: 'Button', id: 'Button', tag: 'button' },
    { name: 'Image', id: 'Image', tag: 'img' },
    { name: 'Flex row', id: 'FlexRow', tag: 'div' },
    { name: 'Grid', id: 'GridContainer', tag: 'div' },
    { name: 'Spacer', id: 'Spacer', tag: 'div' },
    { name: 'Divider', id: 'Divider', tag: 'hr' }
  ];

  const filteredCoreWidgets = coreWidgets.filter(w =>
    w.name.toLowerCase().includes(widgetSearch.toLowerCase())
  );

  const filteredSections = registryCategories.map(cat => ({
    ...cat,
    components: cat.components.filter(c =>
      c.name.toLowerCase().includes(widgetSearch.toLowerCase()) ||
      cat.category.toLowerCase().includes(widgetSearch.toLowerCase())
    )
  })).filter(cat => cat.components.length > 0);

  // Command palette actions
  const commandPaletteItems = useMemo(() => {
    const q = paletteQuery.toLowerCase().trim();
    const items = [
      // Navigation
      ...pages.map(p => ({
        id: `nav-${p.id}`,
        title: `Go to ${p.name}`,
        subtitle: p.route,
        category: 'Navigation',
        action: () => {
          setActivePage(p.id);
          setActiveRoute(p.route);
          setIframeUrl(getPreviewUrl(p.route));
          setTreeRefreshTick(t => t + 1);
        }
      })),
      // Actions
      { id: 'act-undo', title: 'Undo', subtitle: '⌘Z', category: 'Action', action: handleUndo },
      { id: 'act-redo', title: 'Redo', subtitle: '⇧⌘Z', category: 'Action', action: handleRedo },
      { id: 'act-prev', title: 'Open Preview', subtitle: 'Live in new tab', category: 'Action', action: () => window.open(getPreviewUrl(activeRoute), '_blank') },
      { id: 'act-clean', title: 'Run Clean Build Locally', subtitle: 'Port :5185', category: 'Action', action: handlePublishLocal },
      { id: 'act-export', title: 'Export Code (ZIP)', subtitle: 'Download project ZIP', category: 'Action', action: handleExportCode },
      { id: 'act-save', title: 'Save Snapshot', subtitle: 'Named checkpoint', category: 'Action', action: () => setShowSaveModal(true) },
      { id: 'act-newpage', title: 'New Page…', subtitle: 'Create a new route', category: 'Action', action: () => { setOpenMenu('page'); setShowNewPageForm(true); } },
      { id: 'act-left', title: 'Toggle Left Panel', subtitle: '⌘\\', category: 'View', action: () => setIsLeftPanelOpen(p => !p) },
      { id: 'act-right', title: 'Toggle Right Panel', subtitle: '⌘.', category: 'View', action: () => setIsRightPanelOpen(p => !p) },
      { id: 'act-cheat', title: 'Keyboard Shortcuts', subtitle: '?', category: 'Help', action: () => setShowCheatsheet(true) },
      // Widgets
      ...coreWidgets.map(w => ({
        id: `w-${w.id}`,
        title: `Insert ${w.name}`,
        subtitle: `Core Layout Widget`,
        category: 'Insert',
        action: () => {
          setPendingWidget(w.id);
          window.__pendingWidget = w.id;
          const iframe = document.getElementById('preview-iframe');
          if (iframe && iframe.contentWindow) {
            iframe.contentWindow.postMessage({ type: 'ARM_WIDGET', armed: true, widget: w.id }, '*');
          }
        }
      }))
    ];
    if (!q) return items;
    return items.filter(it => it.title.toLowerCase().includes(q) || (it.subtitle && it.subtitle.toLowerCase().includes(q)) || it.category.toLowerCase().includes(q));
  }, [paletteQuery, pages, activeRoute, handleUndo, handleRedo, handlePublishLocal, handleExportCode]);

  if (!siteId) {
    return (
      <div
        data-type="software"
        className="flex h-screen w-full flex-col items-center justify-start px-6 py-5 overflow-y-auto relative sa-dot-grid"
        style={{ color: 'var(--sa-text-main)' }}
      >
        {/* Top Utility Strip */}
        <div className="w-full max-w-4xl flex justify-between items-center mb-6 relative z-10">
          <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-[0.12em]" style={{ color: 'var(--sa-text-muted)' }}>
            <span className="inline-block w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--sa-primary)' }} />
            <span>Brenda · Site Generator</span>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              onClick={handleLoadProjects}
              className="px-3 py-1.5 rounded-md border text-xs font-medium transition-colors"
              style={{
                borderColor: 'var(--sa-border-strong)',
                backgroundColor: 'var(--sa-card-bg)',
                color: 'var(--sa-text-main)',
              }}
            >
              Saved Projects ({projectsList.length})
            </button>
            <button
              onClick={() => setSiteId('local-workspace')}
              className="px-3.5 py-1.5 rounded-md text-xs font-semibold transition-opacity hover:opacity-90"
              style={{
                backgroundColor: 'var(--sa-primary)',
                color: 'var(--sa-on-primary)',
              }}
            >
              Open Canvas →
            </button>
          </div>
        </div>

        <div data-enter className="w-full max-w-4xl my-auto relative z-10 py-4 space-y-8">
          {/* Header */}
          <div className="flex flex-col items-center text-center gap-2.5">
            <h1 className="text-3xl md:text-4xl font-medium tracking-[-0.03em]" style={{ color: 'var(--sa-text-main)' }}>
              Build local-first sites and internal tools
            </h1>
            <p className="text-sm max-w-xl" style={{ color: 'var(--sa-text-muted)' }}>
              Describe a web app, SQLite Ledger view, or static site compiled locally on your workspace.
            </p>
          </div>

          {/* Structured Command Composer */}
          <div
            className="w-full max-w-3xl mx-auto rounded-xl border p-4 space-y-3 transition-colors"
            style={{
              backgroundColor: 'var(--sa-card-bg)',
              borderColor: 'var(--sa-border)',
            }}
          >
            {/* Mode Tabs + Actions */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1 p-0.5 rounded-md border" style={{ backgroundColor: 'var(--sa-bg-header)', borderColor: 'var(--sa-border)' }}>
                {[
                  { id: 'website', label: 'Web App' },
                  { id: 'tool', label: 'Internal Tool' },
                  { id: 'mobile', label: 'Mobile App' },
                ].map((m) => {
                  const active = builderMode === m.id;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setBuilderMode(m.id)}
                      className="px-2.5 py-1 rounded text-xs font-medium transition-colors"
                      style={{
                        backgroundColor: active ? 'var(--sa-primary-soft)' : 'transparent',
                        color: active ? 'var(--sa-primary)' : 'var(--sa-text-muted)',
                      }}
                    >
                      {m.label}
                    </button>
                  );
                })}
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="file"
                  ref={assetFileInputRef}
                  accept="image/*"
                  className="hidden"
                  onChange={handleAssetFileChange}
                />
                {attachedAsset ? (
                  <div
                    className="px-2.5 py-1 rounded-md border text-xs flex items-center gap-1.5"
                    style={{
                      backgroundColor: 'var(--sa-primary-soft)',
                      borderColor: 'var(--sa-primary)',
                      color: 'var(--sa-primary)',
                    }}
                  >
                    <span className="truncate max-w-[140px] font-medium">{attachedAsset.name}</span>
                    <button
                      type="button"
                      onClick={() => setAttachedAsset(null)}
                      className="font-bold ml-0.5 opacity-80 hover:opacity-100"
                      title="Remove asset"
                    >
                      ×
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => assetFileInputRef.current?.click()}
                    className="px-2.5 py-1 rounded-md border text-xs font-medium transition-colors"
                    style={{
                      borderColor: 'var(--sa-border)',
                      backgroundColor: 'var(--sa-bg-header)',
                      color: 'var(--sa-text-muted)',
                    }}
                  >
                    Attach Asset
                  </button>
                )}
                <button
                  type="button"
                  onClick={handlePlan}
                  className="px-2.5 py-1 rounded-md border text-xs font-medium transition-colors"
                  style={{
                    borderColor: 'var(--sa-border)',
                    backgroundColor: 'var(--sa-bg-header)',
                    color: 'var(--sa-text-muted)',
                  }}
                >
                  Plan Mode
                </button>
              </div>
            </div>

            {/* Prompt Input */}
            <div className="flex items-center gap-3 pt-1">
              <input
                type="text"
                className="flex-1 bg-transparent border-none outline-none text-base py-2"
                style={{ color: 'var(--sa-text-main)' }}
                placeholder="Describe the site or tool to generate..."
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                onKeyDown={e => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
              />
              <span className="text-[10px] font-mono tracking-wider hidden md:inline shrink-0" style={{ color: 'var(--sa-text-muted)' }}>
                ⌘↵
              </span>
              <button
                onClick={handleSend}
                disabled={loading || !prompt.trim()}
                className="px-4 py-2 rounded-md text-xs font-semibold transition-opacity disabled:opacity-40 shrink-0"
                style={{
                  backgroundColor: 'var(--sa-primary)',
                  color: 'var(--sa-on-primary)',
                }}
              >
                {loading ? 'Generating...' : 'Generate Site'}
              </button>
            </div>

            {/* Integrated Style Selector */}
            <StyleSelector selectedStyle={selectedStyle} onSelectStyle={setSelectedStyle} />
          </div>

          {/* Brenda-Native Starter Blueprints */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <button
              type="button"
              onClick={() => {
                setBuilderMode('website');
                const p = 'Searchable knowledge base and citations portal backed by local RAG documents';
                setPrompt(p);
                handleSend(p);
              }}
              className="sa-blueprint-card rounded-lg border p-4 text-left flex flex-col items-start"
              style={{ borderColor: 'var(--sa-border)' }}
            >
              <div className="w-full h-14 mb-3 rounded border p-2 flex items-center justify-between gap-2" style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-header)' }}>
                <div className="w-5 h-5 rounded border flex items-center justify-center shrink-0" style={{ borderColor: 'var(--sa-primary)', backgroundColor: 'var(--sa-primary-soft)' }}>
                  <div className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--sa-primary)' }} />
                </div>
                <div className="flex-1 flex flex-col gap-1">
                  <div className="h-1.5 w-full rounded-sm opacity-25" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                  <div className="h-1.5 w-3/4 rounded-sm" style={{ backgroundColor: 'var(--sa-primary)' }} />
                  <div className="h-1.5 w-5/6 rounded-sm opacity-20" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                </div>
              </div>
              <h3 className="text-sm font-medium mb-0.5" style={{ color: 'var(--sa-text-main)' }}>Brain Knowledge Portal</h3>
              <p className="text-[11px]" style={{ color: 'var(--sa-text-muted)' }}>RAG docs & semantic search</p>
            </button>

            <button
              type="button"
              onClick={() => {
                setBuilderMode('tool');
                const p = 'Read-only SQLite operations dashboard with KPI summary and filtered data table';
                setPrompt(p);
                handleSend(p);
              }}
              className="sa-blueprint-card rounded-lg border p-4 text-left flex flex-col items-start"
              style={{ borderColor: 'var(--sa-border)' }}
            >
              <div className="w-full h-14 mb-3 rounded border p-2 flex flex-col gap-1.5" style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-header)' }}>
                <div className="flex gap-1">
                  <div className="h-2 flex-1 rounded-sm" style={{ backgroundColor: 'var(--sa-primary-soft)', border: '1px solid var(--sa-primary)' }} />
                  <div className="h-2 flex-1 rounded-sm opacity-20" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                </div>
                <div className="flex-1 grid grid-cols-3 gap-1">
                  <div className="rounded-sm opacity-15" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                  <div className="rounded-sm opacity-15" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                  <div className="rounded-sm opacity-15" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                </div>
              </div>
              <h3 className="text-sm font-medium mb-0.5" style={{ color: 'var(--sa-text-main)' }}>Ledger Operations View</h3>
              <p className="text-[11px]" style={{ color: 'var(--sa-text-muted)' }}>SQLite v_* table & KPIs</p>
            </button>

            <button
              type="button"
              onClick={() => {
                setBuilderMode('tool');
                const p = 'Multi-step workflow runner with checkpointing and human-gate approval cards';
                setPrompt(p);
                handleSend(p);
              }}
              className="sa-blueprint-card rounded-lg border p-4 text-left flex flex-col items-start"
              style={{ borderColor: 'var(--sa-border)' }}
            >
              <div className="w-full h-14 mb-3 rounded border p-2 flex items-center justify-center gap-1.5" style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-header)' }}>
                <div className="w-5 h-5 rounded border opacity-40" style={{ borderColor: 'var(--sa-text-main)' }} />
                <div className="w-4 h-px" style={{ backgroundColor: 'var(--sa-primary)' }} />
                <div className="w-5 h-5 rounded border" style={{ borderColor: 'var(--sa-primary)', backgroundColor: 'var(--sa-primary-soft)' }} />
                <div className="w-4 h-px opacity-30" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                <div className="w-5 h-5 rounded border opacity-40" style={{ borderColor: 'var(--sa-text-main)' }} />
              </div>
              <h3 className="text-sm font-medium mb-0.5" style={{ color: 'var(--sa-text-main)' }}>DAG Workflow Console</h3>
              <p className="text-[11px]" style={{ color: 'var(--sa-text-muted)' }}>Checkpoints & human_gate</p>
            </button>

            <button
              type="button"
              onClick={() => {
                setBuilderMode('website');
                const p = 'Clean product landing page compiled from local Markdown draft notes';
                setPrompt(p);
                handleSend(p);
              }}
              className="sa-blueprint-card rounded-lg border p-4 text-left flex flex-col items-start"
              style={{ borderColor: 'var(--sa-border)' }}
            >
              <div className="w-full h-14 mb-3 rounded border p-2 flex flex-col gap-1" style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-header)' }}>
                <div className="h-1.5 w-1/3 rounded-sm" style={{ backgroundColor: 'var(--sa-primary)' }} />
                <div className="h-2 w-2/3 rounded-sm opacity-35" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                <div className="mt-auto flex gap-1">
                  <div className="h-2 w-8 rounded-sm" style={{ backgroundColor: 'var(--sa-primary)' }} />
                  <div className="h-2 w-8 rounded-sm opacity-15" style={{ backgroundColor: 'var(--sa-text-main)' }} />
                </div>
              </div>
              <h3 className="text-sm font-medium mb-0.5" style={{ color: 'var(--sa-text-main)' }}>Local Studio Site</h3>
              <p className="text-[11px]" style={{ color: 'var(--sa-text-muted)' }}>Static site from Draft notes</p>
            </button>
          </div>

        {/* Saved Projects Preview Section */}
        {projectsList.length > 0 && <div className="space-y-4 text-left pt-6 border-t border-white/10 mt-6">
          <div className="flex justify-between items-center">
            <span className="text-[11px] font-semibold uppercase tracking-wider font-swiss text-gray-400">Saved Blueprints</span>
            <button onClick={() => setShowProjectsModal(true)} className="text-[11px] text-[#FF3366] hover:underline font-swiss uppercase">View All ({projectsList.length})</button>
          </div>
          <div className="grid grid-cols-4 gap-px bg-white/10 border border-white/10">
            {projectsList.slice(0, 4).map(p => <div key={p} className="glass-panel overflow-hidden cursor-pointer group transition-colors hover:bg-white/5 flex flex-col h-32 border-none" onClick={() => handleLoadProject(p)}>
              <div className="flex-1 bg-black/20 relative overflow-hidden flex items-center justify-center">
                <img src={getApiUrl(`/projects/${p}/preview.png`)} alt={p} className="w-full h-full object-cover object-top opacity-60 group-hover:opacity-100 transition-opacity mix-blend-luminosity hover:mix-blend-normal" onError={e => {
                  e.target.style.display = 'none';
                  if (e.target.nextSibling) e.target.nextSibling.style.display = 'flex';
                }} />
                <div className="hidden flex-col items-center justify-center text-gray-600">
                  <svg className="w-6 h-6 opacity-40" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"></path></svg>
                </div>
              </div>
              <div className="px-4 py-2 border-t flex justify-between items-center" style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-header)' }}>
                <span className="text-[11px] truncate" style={{ color: 'var(--sa-text-main)' }}>{p}</span>
                <span className="text-[10px] font-mono opacity-0 group-hover:opacity-100 transition-opacity" style={{ color: 'var(--sa-primary)' }}>Load ↗</span>
              </div>
            </div>)}
          </div>
        </div>}
      </div>
    </div>
    );
  }
  return (
    <div 
      className="flex flex-col h-screen w-full bg-[#09090b] text-[#ececf0] overflow-hidden select-none" 
      onClick={() => {
        if (openMenu) setOpenMenu(null);
        if (contextMenu) setContextMenu(null);
      }}
    >
      {/* 1. Host Shell Top Header (Only rendered when running standalone outside Finch OS shell) */}
      {window.self === window.top && (
        <div className="h-[44px] bg-[#111114] border-b border-[#26262c] flex items-center justify-between px-3 shrink-0 text-[13px] z-50">
          <div className="flex items-center gap-2">
            <button 
              onClick={() => setIsLeftPanelOpen(p => !p)} 
              className="w-[30px] h-[30px] grid place-items-center rounded-lg text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f] transition-colors" 
              title="Toggle left panel (⌘\)"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/></svg>
            </button>
            <div className="text-[#8b8b96] text-[13px] font-mono">
              ~ / studio / <b className="text-[#ececf0] font-semibold">{currentProjectName || 'architect'}</b>
            </div>
          </div>
          <button 
            onClick={() => {
              setIsRightPanelOpen(true);
              setActiveRightTab('copilot');
              setTimeout(() => {
                const cp = document.getElementById('cpIn');
                if (cp) cp.focus();
              }, 50);
            }}
            className="h-[30px] px-2.5 rounded-lg flex items-center gap-1.5 text-[12px] font-semibold text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f] transition-colors"
            title="Open AI Copilot"
          >
            <Sparkles className="w-3.5 h-3.5 text-[#ff7759]" />
            Sidekick
          </button>
        </div>
      )}

      {/* 2. Canvas Bar (SB-01 to SB-09) */}
      <div className="h-[52px] bg-[#111114] border-b border-[#26262c] flex items-center gap-2 px-3 shrink-0 relative z-40 text-[13px]">
        {/* Back to Studio */}
        <button 
          onClick={() => {
            if (window.top !== window) {
              window.top.postMessage({ type: 'SWITCH_TO_DASHBOARD' }, '*');
            } else {
              window.location.href = '/';
            }
          }} 
          className="w-[30px] h-[30px] grid place-items-center rounded-lg text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f] transition-colors" 
          title="Back to Studio"
        >
          <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="m15 6-6 6 6 6"/></svg>
        </button>

        {/* Project Pill Dropdown */}
        <div className="relative">
          <button 
            onClick={(e) => { e.stopPropagation(); setOpenMenu(openMenu === 'proj' ? null : 'proj'); }}
            className="h-[32px] px-2.5 bg-[#1a1a1f] border border-[#26262c] rounded-[9px] flex items-center gap-1.5 text-[#ececf0] hover:border-[#ff7759]/40 transition-colors text-[12px] font-medium"
          >
            <b className="font-semibold">{currentProjectName || 'architect'}</b>
            <ChevronDown className="w-3.5 h-3.5 text-[#8b8b96]" />
          </button>
          {openMenu === 'proj' && (
            <div className="absolute top-[calc(100%+6px)] left-0 min-w-[240px] bg-[#1a1a1f] border border-[#26262c] rounded-xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] p-1.5 z-50 animate-in fade-in zoom-in-95 duration-100" onClick={e => e.stopPropagation()}>
              <button onClick={() => { setOpenMenu(null); handleResetCanvas(); }} className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors">
                <Plus className="w-4 h-4 text-[#8b8b96]" /> New project
              </button>
              <button onClick={() => { setOpenMenu(null); handleLoadProjects(); }} className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors">
                <Folder className="w-4 h-4 text-[#8b8b96]" /> Open project…
              </button>
              <div className="h-px bg-[#26262c] my-1" />
              <button onClick={() => { setOpenMenu(null); setShowSaveModal(true); }} className="w-full flex items-start gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors">
                <Camera className="w-4 h-4 text-[#8b8b96] mt-0.5 shrink-0" />
                <div>
                  <div className="font-medium">Save snapshot</div>
                  <div className="text-[11px] text-[#8b8b96]">A named copy. Edits already autosave.</div>
                </div>
              </button>
            </div>
          )}
        </div>

        {/* Page Pill Dropdown (Mounts WebpagesPanel as Popover - SB-03) */}
        <div className="relative">
          <button 
            onClick={(e) => { e.stopPropagation(); setOpenMenu(openMenu === 'page' ? null : 'page'); }}
            className="h-[32px] px-2.5 bg-[#1a1a1f] border border-[#26262c] rounded-[9px] flex items-center gap-2 text-[#ececf0] hover:border-[#ff7759]/40 transition-colors text-[12px]"
          >
            <b className="font-semibold">{pages.find(p => p.id === activePage)?.name || 'Home'}</b>
            <span className="text-[#8b8b96] text-[11px] font-mono">{activeRoute}</span>
            <ChevronDown className="w-3.5 h-3.5 text-[#8b8b96]" />
          </button>
          {openMenu === 'page' && (
            <div className="absolute top-[calc(100%+6px)] left-0 min-w-[260px] bg-[#1a1a1f] border border-[#26262c] rounded-xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] p-2 z-50 animate-in fade-in zoom-in-95 duration-100" onClick={e => e.stopPropagation()}>
              <div className="px-2 py-1 text-[11px] uppercase tracking-wider font-semibold text-[#8b8b96]">Pages</div>
              <div className="max-h-[220px] overflow-y-auto space-y-0.5">
                {pages.map(p => (
                  <button
                    key={p.id}
                    onClick={() => {
                      setActivePage(p.id);
                      setActiveRoute(p.route);
                      setIframeUrl(getPreviewUrl(p.route));
                      setOpenMenu(null);
                      setTreeRefreshTick(t => t + 1);
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-[12.5px] transition-colors ${activePage === p.id ? 'bg-[#ff7759]/15 text-[#ff7759] font-medium' : 'text-[#ececf0] hover:bg-[#09090b]'}`}
                  >
                    <span>{p.name}</span>
                    <span className="text-[11px] font-mono text-[#8b8b96]">{p.route}</span>
                  </button>
                ))}
              </div>
              <div className="h-px bg-[#26262c] my-1.5" />
              
              {showNewPageForm ? (
                <div className="p-1 space-y-2">
                  <input 
                    type="text" 
                    placeholder="Page Name (e.g. About)" 
                    value={newPageInput} 
                    onChange={e => setNewPageInput(e.target.value)}
                    onKeyDown={e => {
                      if (e.key === 'Enter') handleCreatePage(newPageInput);
                      if (e.key === 'Escape') setShowNewPageForm(false);
                    }}
                    autoFocus
                    className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                  />
                  <div className="flex justify-end gap-1.5">
                    <button onClick={() => setShowNewPageForm(false)} className="px-2 py-1 text-[11px] text-[#8b8b96] hover:text-white">Cancel</button>
                    <button onClick={() => handleCreatePage(newPageInput)} disabled={!newPageInput.trim()} className="px-2.5 py-1 bg-[#ff7759] text-white rounded-md text-[11px] font-medium disabled:opacity-40">Create</button>
                  </div>
                </div>
              ) : (
                <button onClick={() => setShowNewPageForm(true)} className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors">
                  <Plus className="w-3.5 h-3.5 text-[#8b8b96]" /> New page
                </button>
              )}

              {activePage !== 'pages/Home.jsx' && (
                <button 
                  onClick={() => {
                    setOpenMenu(null);
                    const curPageObj = pages.find(p => p.id === activePage);
                    if (curPageObj) handleDeletePage(curPageObj);
                  }} 
                  className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-left text-[12.5px] text-red-400 hover:bg-red-500/10 transition-colors mt-0.5"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete this page
                </button>
              )}
            </div>
          )}
        </div>

        {/* Undo & Redo (SB-08) */}
        <button 
          onClick={handleUndo} 
          disabled={!canUndo} 
          className={`w-[30px] h-[30px] grid place-items-center rounded-lg transition-colors ${canUndo ? 'text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f]' : 'text-[#8b8b96]/30 cursor-not-allowed'}`}
          title="Undo (⌘Z)"
        >
          <Undo2 className="w-4 h-4" />
        </button>
        <button 
          onClick={handleRedo} 
          disabled={!canRedo} 
          className={`w-[30px] h-[30px] grid place-items-center rounded-lg transition-colors ${canRedo ? 'text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f]' : 'text-[#8b8b96]/30 cursor-not-allowed'}`}
          title="Redo (⇧⌘Z / ⌘Y)"
        >
          <Redo2 className="w-4 h-4" />
        </button>

        {/* Real Save Status (SB-04) */}
        <div className="flex items-center gap-1.5 px-1.5 text-[12px] text-[#8b8b96] min-w-[76px]" title={mutationStatus === 'saving' ? 'Saving changes...' : mutationStatus === 'error' ? 'Mutation failed' : 'All changes saved to disk'}>
          <i className={`w-2 h-2 rounded-full ${mutationStatus === 'saving' ? 'bg-amber-400 animate-pulse' : mutationStatus === 'error' ? 'bg-rose-500' : 'bg-[#94dec6]'}`} />
          <span>{mutationStatus === 'saving' ? 'Saving…' : mutationStatus === 'error' ? 'Error' : 'Saved'}</span>
          {mutationStatus === 'error' && lastFailedMutation && (
            <button onClick={handleRetryMutation} className="text-[#ff7759] underline text-[11px] ml-1">Retry</button>
          )}
        </div>

        {/* Device Switcher (Desktop, Tablet, Mobile) - SB-09, SB-31 */}
        <div className="flex bg-[#1a1a1f] border border-[#26262c] rounded-[9px] p-0.5">
          <button 
            onClick={() => { setBreakpoint('desktop'); setTargetBreakpoint('sync'); }}
            className={`w-[34px] h-[26px] grid place-items-center rounded-[7px] transition-colors ${breakpoint === 'desktop' ? 'bg-[#09090b] text-[#ff7759]' : 'text-[#8b8b96] hover:text-[#ececf0]'}`}
            title="Desktop (Base)"
          >
            <Monitor className="w-3.5 h-3.5" />
          </button>
          <button 
            onClick={() => { setBreakpoint('tablet'); setTargetBreakpoint('sync'); }}
            className={`w-[34px] h-[26px] grid place-items-center rounded-[7px] transition-colors ${breakpoint === 'tablet' ? 'bg-[#09090b] text-[#ff7759]' : 'text-[#8b8b96] hover:text-[#ececf0]'}`}
            title="Tablet (max-lg:)"
          >
            <Tablet className="w-3.5 h-3.5" />
          </button>
          <button 
            onClick={() => { setBreakpoint('mobile'); setTargetBreakpoint('sync'); }}
            className={`w-[34px] h-[26px] grid place-items-center rounded-[7px] transition-colors ${breakpoint === 'mobile' ? 'bg-[#09090b] text-[#ff7759]' : 'text-[#8b8b96] hover:text-[#ececf0]'}`}
            title="Mobile (max-md:)"
          >
            <Smartphone className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Zoom Controls */}
        <div className="flex items-center bg-[#1a1a1f] border border-[#26262c] rounded-[9px] h-[32px] px-2 text-[12px] font-mono text-[#8b8b96]">
          <button onClick={() => setScale(s => Math.max(25, s - 25))} className="px-1 hover:text-[#ececf0]" title="Zoom out">−</button>
          <span className="w-12 text-center text-[#ececf0]">{scale}%</span>
          <button onClick={() => setScale(s => Math.min(200, s + 25))} className="px-1 hover:text-[#ececf0]" title="Zoom in">+</button>
        </div>

        {/* Spacer */}
        <div className="flex-1" />

        {/* Preview Button (SB-05) */}
        <button 
          onClick={() => {
            const url = getPreviewUrl(activeRoute);
            window.open(url, '_blank', 'noopener,noreferrer');
          }}
          className="h-[32px] px-3.5 bg-[#ff7759] text-[#1a0a05] rounded-[9px] font-semibold text-[12.5px] flex items-center gap-1.5 hover:brightness-110 transition-all shadow-sm"
          title="Open live preview in new tab"
        >
          <Eye className="w-3.5 h-3.5" />
          <span>Preview</span>
        </button>

        {/* Run and Export Menu (SB-06) */}
        <div className="relative">
          <button 
            onClick={(e) => { e.stopPropagation(); setOpenMenu(openMenu === 'run' ? null : 'run'); }}
            className="h-[32px] px-2.5 rounded-[9px] flex items-center gap-1.5 text-[12.5px] font-medium text-[#8b8b96] hover:text-[#ececf0] hover:bg-[#1a1a1f] transition-colors"
          >
            <span>Run and export</span>
            <ChevronDown className="w-3.5 h-3.5 text-[#8b8b96]" />
          </button>
          {openMenu === 'run' && (
            <div className="absolute top-[calc(100%+6px)] right-0 min-w-[270px] bg-[#1a1a1f] border border-[#26262c] rounded-xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] p-1.5 z-50 animate-in fade-in zoom-in-95 duration-100" onClick={e => e.stopPropagation()}>
              <button 
                onClick={() => { setOpenMenu(null); handlePublishLocal(); }} 
                disabled={publishing}
                className="w-full flex items-start gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors"
              >
                <Play className="w-4 h-4 text-[#8b8b96] mt-0.5 shrink-0" />
                <div>
                  <div className="font-semibold">{publishing ? 'Starting build…' : 'Run clean build locally'}</div>
                  <div className="text-[11px] text-[#8b8b96]">Strips editor markup, serves on :5185</div>
                </div>
              </button>
              <button 
                onClick={() => { setOpenMenu(null); handleExportCode(); }} 
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors"
              >
                <Download className="w-4 h-4 text-[#8b8b96]" /> Export ZIP
              </button>
              <div className="h-px bg-[#26262c] my-1" />
              <button 
                onClick={() => { setOpenMenu(null); setShowHowToRun(true); }} 
                className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left text-[12.5px] text-[#ececf0] hover:bg-[#09090b] transition-colors"
              >
                <HelpCircle className="w-4 h-4 text-[#8b8b96]" /> How to run
              </button>
            </div>
          )}
        </div>
      </div>

      {/* 3. Main Workspace Grid */}
      <div className="flex-1 flex overflow-hidden min-h-0 relative">
        {/* Left Panel (292px / 48px rail - SB-10 to SB-14) */}
        <aside className={`${isLeftPanelOpen ? 'w-[292px]' : 'w-[48px]'} bg-[#111114] border-r border-[#26262c] flex flex-col shrink-0 min-h-0 transition-all duration-200 z-30`}>
          {isLeftPanelOpen ? (
            <>
              {/* Left Panel Tabs: Layers / Add / Data */}
              <div className="flex border-b border-[#26262c] shrink-0">
                <button
                  onClick={() => setActiveSidebarTab('layers')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeSidebarTab === 'layers' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Layers
                </button>
                <button
                  onClick={() => setActiveSidebarTab('add')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeSidebarTab === 'add' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Add
                </button>
                <button
                  onClick={() => setActiveSidebarTab('data')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeSidebarTab === 'data' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Data
                </button>
              </div>

              {/* Tab 1: Layers */}
              {activeSidebarTab === 'layers' && (
                <div className="flex-1 overflow-hidden flex flex-col">
                  <LayersPanel 
                    selectedAstId={selectedAstId} 
                    onSelectAstId={setSelectedAstId} 
                    onInjectArmedWidget={(targetAstId) => {
                      if (window.__pendingWidget) {
                        const w = window.__pendingWidget;
                        window.__pendingWidget = null;
                        setPendingWidget(null);
                        handleInjectWidget(w, targetAstId);
                      }
                    }}
                    onRefreshIframe={() => {
                      const newUrl = getPreviewUrl(activeRoute, Date.now());
                      setIframeUrl(newUrl);
                      const iframeEl = document.getElementById('preview-iframe');
                      if (iframeEl) iframeEl.src = newUrl;
                      window.dispatchEvent(new CustomEvent('AST_MUTATION'));
                    }} 
                    fileName={activePage || 'pages/Home.jsx'} 
                    refreshTick={treeRefreshTick}
                    onContextMenu={(e, id) => {
                      e.preventDefault();
                      setContextMenu({ x: e.clientX, y: e.clientY, astId: id });
                    }}
                  />
                </div>
              )}

              {/* Tab 2: Add (SB-11, SB-12) */}
              {activeSidebarTab === 'add' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-4">
                  {/* Armed Widget Notice */}
                  {pendingWidget && (
                    <div className="p-2.5 bg-[#ff7759]/15 border border-[#ff7759]/40 rounded-lg text-center">
                      <div className="text-[11px] font-semibold text-[#ff7759]">Armed: {pendingWidget}</div>
                      <div className="text-[10px] text-[#8b8b96]">Click on canvas or tree to insert</div>
                      <button 
                        onClick={() => {
                          setPendingWidget(null);
                          window.__pendingWidget = null;
                          const iframe = document.getElementById('preview-iframe');
                          if (iframe && iframe.contentWindow) {
                            iframe.contentWindow.postMessage({ type: 'ARM_WIDGET', armed: false }, '*');
                          }
                        }}
                        className="text-[10px] text-red-400 hover:underline mt-1 block w-full"
                      >
                        Cancel
                      </button>
                    </div>
                  )}

                  {/* Search Input */}
                  <div className="relative">
                    <input
                      id="addQ"
                      type="text"
                      placeholder="Search widgets and sections"
                      value={widgetSearch}
                      onChange={e => setWidgetSearch(e.target.value)}
                      className="w-full bg-[#1a1a1f] border border-[#26262c] rounded-lg px-3 py-2 text-xs text-[#ececf0] placeholder-[#8b8b96] outline-none focus:border-[#ff7759]"
                    />
                    {widgetSearch && (
                      <button onClick={() => setWidgetSearch('')} className="absolute right-2.5 top-2 text-xs text-[#8b8b96] hover:text-white">✕</button>
                    )}
                  </div>

                  {/* Basics: 8 Core Widgets */}
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8b8b96] mb-2">Basics</div>
                    <div className="grid grid-cols-2 gap-1.5">
                      {filteredCoreWidgets.map(w => (
                        <button
                          key={w.id}
                          onClick={() => {
                            setPendingWidget(w.id);
                            window.__pendingWidget = w.id;
                            const iframe = document.getElementById('preview-iframe');
                            if (iframe && iframe.contentWindow) {
                              iframe.contentWindow.postMessage({ type: 'ARM_WIDGET', armed: true, widget: w.id }, '*');
                            }
                          }}
                          draggable
                          onDragStart={() => {
                            window.currentlyDraggingWidget = w.id;
                          }}
                          className={`p-2.5 rounded-lg border text-left text-xs transition-colors bg-[#1a1a1f] ${pendingWidget === w.id ? 'border-[#ff7759] text-[#ff7759]' : 'border-[#26262c] text-[#ececf0] hover:border-[#ff7759]/60 hover:bg-[#1a1a1f]/80'}`}
                        >
                          <div className="font-medium">{w.name}</div>
                          <div className="text-[10px] text-[#8b8b96] font-mono">&lt;{w.tag}&gt;</div>
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Sections Categories */}
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8b8b96] mb-2">Sections</div>
                    <div className="space-y-2">
                      {filteredSections.map(cat => (
                        <details key={cat.category} className="group border-t border-[#26262c] pt-2" open={!widgetSearch}>
                          <summary className="cursor-pointer font-semibold text-xs flex justify-between items-center text-[#ececf0] py-1">
                            <span>{cat.category}</span>
                            <span className="text-[11px] text-[#8b8b96] font-normal">{cat.components.length}</span>
                          </summary>
                          <div className="grid grid-cols-2 gap-1.5 mt-2">
                            {cat.components.map(comp => (
                              <button
                                key={comp.id}
                                onClick={() => handleInjectTemplate(comp.id)}
                                className="p-2 rounded-lg border border-[#26262c] bg-[#1a1a1f] text-left text-[11px] text-[#ececf0] hover:border-[#ff7759] transition-colors truncate"
                                title={comp.name}
                              >
                                {comp.name.replace(cat.category, '').replace(/^[·\s]+/, '') || comp.name}
                              </button>
                            ))}
                          </div>
                        </details>
                      ))}
                    </div>
                  </div>

                  {/* Links */}
                  <div className="border-t border-[#26262c] pt-3 space-y-1.5">
                    <button onClick={() => setShowGallery(true)} className="text-xs text-[#ff7759] hover:underline font-semibold block">
                      Browse all sections in gallery →
                    </button>
                    <input 
                      type="file" 
                      ref={designUploadInputRef} 
                      accept="image/*" 
                      className="hidden" 
                      onChange={handleUploadDesign} 
                    />
                    <button 
                      onClick={() => designUploadInputRef.current?.click()} 
                      className="text-xs text-[#ff7759] hover:underline font-semibold block"
                    >
                      Upload a design (Image to JSX) →
                    </button>
                  </div>
                </div>
              )}

              {/* Tab 3: Data (SB-13) */}
              {activeSidebarTab === 'data' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-4">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8b8b96] mb-2">State on this page</div>
                    {pageVariables.length === 0 ? (
                      <div className="text-xs text-[#8b8b96] p-3 text-center bg-[#1a1a1f] rounded-lg border border-[#26262c]">
                        No variables yet.
                      </div>
                    ) : (
                      <div className="space-y-1.5">
                        {pageVariables.map(v => (
                          <div key={v.name} className="flex items-center justify-between px-2.5 py-1.5 bg-[#1a1a1f] border border-[#26262c] rounded-lg text-xs font-mono">
                            <span className="text-[#ececf0] font-semibold">{v.name}</span>
                            <span className="text-[#8b8b96] truncate max-w-[120px]">{v.initialValue}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Add State Variable Form */}
                  <div className="bg-[#1a1a1f] border border-[#26262c] rounded-xl p-3 space-y-3">
                    <div className="text-xs font-semibold text-[#ececf0]">Add variable</div>
                    <div>
                      <label className="block text-[11px] text-[#8b8b96] uppercase mb-1">Variable name</label>
                      <input 
                        type="text" 
                        placeholder="e.g. title" 
                        value={stateVarName} 
                        onChange={e => { setStateVarName(e.target.value); setStateVarError(''); }}
                        className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-[#8b8b96] uppercase mb-1">Initial value</label>
                      <input 
                        type="text" 
                        placeholder='e.g. "Hello"' 
                        value={stateVarVal} 
                        onChange={e => { setStateVarVal(e.target.value); setStateVarError(''); }}
                        className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                      />
                    </div>
                    {stateVarError && (
                      <div className="text-xs text-rose-400">{stateVarError}</div>
                    )}
                    {stateSuccess && (
                      <div className="text-xs text-[#94dec6]">✓ Variable added successfully!</div>
                    )}
                    <button 
                      onClick={handleAddState}
                      className="w-full py-2 bg-[#ff7759] text-[#1a0a05] rounded-lg text-xs font-bold hover:brightness-110 transition-all"
                    >
                      Add variable
                    </button>
                  </div>
                </div>
              )}
            </>
          ) : (
            /* Collapsed Rail (3 icons - SB-14) */
            <div className="flex flex-col items-center py-3 gap-4">
              <button onClick={() => { setIsLeftPanelOpen(true); setActiveSidebarTab('layers'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Layers">
                <Layers className="w-5 h-5" />
              </button>
              <button onClick={() => { setIsLeftPanelOpen(true); setActiveSidebarTab('add'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Add">
                <Box className="w-5 h-5" />
              </button>
              <button onClick={() => { setIsLeftPanelOpen(true); setActiveSidebarTab('data'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Data">
                <Database className="w-5 h-5" />
              </button>
            </div>
          )}
        </aside>

        {/* Center: Canvas Stage */}
        <section 
          className="flex-1 bg-[#09090b] p-6 flex flex-col items-center justify-start overflow-auto relative min-w-0 min-h-0"
          onClick={e => {
            if (e.target === e.currentTarget) setSelectedAstId(null);
          }}
        >
          <div 
            className={`h-full bg-white rounded-[10px] border border-[#26262c] overflow-hidden relative shadow-[0_12px_40px_rgba(0,0,0,0.55)] transition-all duration-300 ${breakpoint === 'desktop' ? 'w-full max-w-[1400px]' : ''}`}
            style={{
              width: breakpoint === 'tablet' ? '768px' : breakpoint === 'mobile' ? '390px' : undefined,
              transform: scale !== 100 ? `scale(${scale / 100})` : 'none',
              transformOrigin: 'top center'
            }}
          >
            <TerminalLoaderOverlay
              visible={showTerminalLoader}
              loading={loading}
              currentStep={currentStep}
              activeStyleName={STYLE_SYSTEMS[selectedStyle]?.name || 'Adaptive Modern'}
              promptSnippet={lastPromptSnippet}
              builderMode={builderMode}
              onRevealComplete={() => setShowTerminalLoader(false)}
              onCancel={handleStopGeneration}
              onDismiss={() => setShowTerminalLoader(false)}
            />

            <iframe 
              id="preview-iframe" 
              src={iframeUrl || getPreviewUrl(activeRoute)} 
              className="w-full h-full border-none" 
              title="Preview Canvas" 
            />
          </div>

          {/* Floating background build status pill when terminal card is minimized */}
          {loading && !showTerminalLoader && (
            <button 
              type="button"
              onClick={() => setShowTerminalLoader(true)}
              className="absolute bottom-6 left-1/2 -translate-x-1/2 z-40 bg-[#121214]/90 backdrop-blur-md border border-[#26262c] hover:border-[#ff7759]/50 px-4 py-2 rounded-full shadow-[0_12px_40px_rgba(0,0,0,0.6)] flex items-center gap-3 text-xs text-gray-200 hover:text-white transition-all cursor-pointer group"
            >
              <span className="w-2 h-2 rounded-full bg-[#ff7759] animate-ping" />
              <span className="font-mono text-[11px] text-[#ff7759] font-semibold">FINCH ARCHITECT</span>
              <span className="text-gray-400">Synthesizing layout…</span>
              <span className="text-[10px] bg-white/10 px-2 py-0.5 rounded text-gray-300 group-hover:bg-[#ff7759]/20 group-hover:text-[#ff7759]">Open Logs ↗</span>
            </button>
          )}
        </section>

        {/* Right Panel (316px / 48px rail - SB-30 to SB-37, SB-61 to SB-69) */}
        <aside className={`${isRightPanelOpen ? 'w-[316px]' : 'w-[48px]'} bg-[#111114] border-l border-[#26262c] flex flex-col shrink-0 min-h-0 transition-all duration-200 z-30`}>
          {isRightPanelOpen ? (
            <>
              {/* Right Panel Tabs: Design / Logic / Copilot */}
              <div className="flex border-b border-[#26262c] shrink-0 items-center">
                <button
                  onClick={() => setActiveRightTab('design')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeRightTab === 'design' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Design
                </button>
                <button
                  onClick={() => setActiveRightTab('logic')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeRightTab === 'logic' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Logic
                </button>
                <button
                  onClick={() => setActiveRightTab('copilot')}
                  className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-colors ${activeRightTab === 'copilot' ? 'text-[#ececf0] border-[#ff7759]' : 'text-[#8b8b96] border-transparent hover:text-[#ececf0]'}`}
                >
                  Copilot
                </button>
                <button onClick={() => setIsRightPanelOpen(false)} className="px-2.5 py-2.5 text-[#8b8b96] hover:text-white" title="Collapse Panel (⌘.)">
                  ✕
                </button>
              </div>

              {/* Tab 1: Design */}
              {activeRightTab === 'design' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-3">
                  {/* Breakpoint Context Banner */}
                  <div className="flex items-center justify-between px-2.5 py-2 bg-[#1a1a1f] border border-[#26262c] rounded-lg text-xs">
                    <span className="text-[#8b8b96]">Editing: <b className="text-[#ececf0] font-semibold">{breakpoint === 'desktop' ? 'Desktop (base)' : breakpoint === 'tablet' ? 'Tablet (max-lg:)' : 'Mobile (max-md:)'}</b></span>
                    {targetBreakpoint !== 'sync' && (
                      <span className="text-[10px] font-mono uppercase bg-[#ff7759]/20 text-[#ff7759] px-1.5 py-0.5 rounded font-bold">Manual</span>
                    )}
                  </div>

                  <PropertyEditor
                    className={propertyEditor.className}
                    tagName={propertyEditor.tagName}
                    src={propertyEditor.src}
                    textContent={propertyEditor.textContent}
                    workflowId={propertyEditor.workflowId}
                    selectedAstId={selectedAstId}
                    breakpointPrefix={activeBreakpointPrefix}
                    onChange={handleClassNameChange}
                    onUpdateText={handleUpdateText}
                    onUpdateAttr={(attrName, attrValue) => {
                      setPropertyEditor(prev => ({ ...prev, [attrName]: attrValue }));
                      handleUpdateAttr(selectedAstId, attrName, attrValue);
                    }}
                    onUpdateTag={handleUpdateTag}
                    onLayerAction={handleLayerAction}
                  />
                </div>
              )}

              {/* Tab 2: Logic */}
              {activeRightTab === 'logic' && (
                <div className="flex-1 overflow-y-auto p-3 space-y-4">
                  {!selectedAstId ? (
                    <div className="text-center text-[#8b8b96] py-12 px-4">
                      <b className="block text-sm text-[#ececf0] mb-1 font-medium">Nothing selected</b>
                      Select an element to bind data or attach a workflow trigger.
                    </div>
                  ) : (
                    <>
                      {/* Data Binding Section */}
                      <div className="bg-[#1a1a1f] border border-[#26262c] rounded-xl p-3 space-y-3">
                        <div className="text-xs font-semibold text-[#ececf0]">Data binding</div>
                        <div>
                          <label className="block text-[11px] text-[#8b8b96] uppercase mb-1">Property</label>
                          <select 
                            value={dataBinding.propName} 
                            onChange={e => setDataBinding({ ...dataBinding, propName: e.target.value })}
                            className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                          >
                            <option value="children">Text content (children)</option>
                            <option value="src">Image source (src)</option>
                            <option value="href">Link (href)</option>
                          </select>
                        </div>
                        <div>
                          <label className="block text-[11px] text-[#8b8b96] uppercase mb-1">Variable or expression</label>
                          <input 
                            type="text" 
                            placeholder="e.g. title"
                            value={dataBinding.expression} 
                            onChange={e => setDataBinding({ ...dataBinding, expression: e.target.value })}
                            className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                          />
                          {dataBinding.expression && !pageVariables.some(v => v.name === dataBinding.expression.trim()) && (
                            <div className="text-[11px] text-amber-400 mt-1">
                              ⚠️ Variable not declared on this page. Add it in the Data tab.
                            </div>
                          )}
                        </div>
                        <div className="flex gap-2 pt-1">
                          <button 
                            onClick={handleBindData}
                            className="flex-1 py-2 bg-[#ff7759] text-[#1a0a05] rounded-lg text-xs font-bold hover:brightness-110 transition-all"
                          >
                            Apply binding
                          </button>
                          {dataBinding.expression && (
                            <button 
                              onClick={handleRemoveBinding}
                              className="px-3 py-2 text-xs text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                            >
                              Remove
                            </button>
                          )}
                        </div>
                      </div>

                      {/* Workflow Section */}
                      <div className="bg-[#1a1a1f] border border-[#26262c] rounded-xl p-3 space-y-3">
                        <div className="text-xs font-semibold text-[#ececf0]">Workflow automation</div>
                        <div>
                          <label className="block text-[11px] text-[#8b8b96] uppercase mb-1">Run on click or submit</label>
                          <select 
                            value={propertyEditor.workflowId || ''} 
                            onChange={e => {
                              const wfId = e.target.value;
                              setPropertyEditor(prev => ({ ...prev, workflowId: wfId }));
                              handleUpdateAttr(selectedAstId, 'data-workflow-id', wfId);
                            }}
                            className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2 text-xs text-white outline-none focus:border-[#ff7759]"
                          >
                            <option value="">None</option>
                            {availableWorkflows.map(wf => (
                              <option key={wf.id} value={wf.id}>{wf.name || wf.id}</option>
                            ))}
                          </select>
                        </div>
                        <p className="text-[11px] text-[#8b8b96]">
                          Runs your autonomous Python &amp; DAG engine when clicked or submitted on the live site.
                        </p>
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* Tab 3: Copilot (SB-60 to SB-69) */}
              {activeRightTab === 'copilot' && (
                <div className="flex-1 flex flex-col overflow-hidden">
                  {/* Messages Scroll Area */}
                  <div className="flex-1 overflow-y-auto p-3 space-y-3 min-h-[200px]">
                    {messages.map((msg, idx) => (
                      <div key={idx} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                        <div className="text-[10px] text-[#8b8b96] mb-1 font-mono uppercase tracking-wider">
                          {msg.role === 'user' ? 'You' : 'Architect'}
                        </div>
                        <div className={`p-3 max-w-[92%] rounded-xl text-xs leading-relaxed relative group ${msg.role === 'user' ? 'bg-[#1a1a1f] text-[#ececf0] border border-[#26262c]' : 'bg-transparent border border-[#26262c] text-[#ececf0]'}`}>
                          <p className="whitespace-pre-wrap">{msg.content}</p>
                          {msg.role !== 'user' && (
                            <button onClick={handleUndo} className="absolute -right-7 top-2 p-1 text-[#8b8b96] hover:text-[#ff7759] opacity-0 group-hover:opacity-100 transition-opacity" title="Undo change (⌘Z)">
                              <Undo2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                    {loading && (
                      <div className="p-3 bg-[#1a1a1f] border border-[#26262c] rounded-xl text-xs space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#ff7759] flex items-center gap-1.5">
                            <span className="w-2 h-2 rounded-full bg-[#ff7759] animate-ping" />
                            Architect is working…
                          </span>
                          <button onClick={handleStopGeneration} className="text-[10px] bg-red-500/20 text-red-400 hover:bg-red-500/30 px-2 py-0.5 rounded font-medium">
                            Stop
                          </button>
                        </div>
                        <div className="text-[11px] text-[#8b8b96]">{currentStep?.msg || 'Processing request…'}</div>
                      </div>
                    )}
                    <div ref={messagesEndRef} />
                  </div>

                  {/* Copilot Controls & Input */}
                  <div className="border-t border-[#26262c] p-3 space-y-2 bg-[#111114]">
                    {/* Chips Row */}
                    <div className="flex items-center gap-1.5">
                      <button 
                        onClick={() => {
                          if (scopeManual === 'This selection') setScopeManual('This page');
                          else if (scopeManual === 'This page') setScopeManual('Whole site');
                          else setScopeManual(selectedAstId ? 'This selection' : 'This page');
                        }}
                        className="px-2.5 py-1 bg-[#1a1a1f] border border-[#26262c] rounded-full text-[11px] font-medium text-[#ececf0] hover:border-[#ff7759] transition-colors"
                      >
                        {scopeManual || (selectedAstId ? 'This selection' : 'This page')}
                      </button>
                      <button 
                        onClick={() => {
                          if (builderMode === 'website') setBuilderMode('tool');
                          else if (builderMode === 'tool') setBuilderMode('mobile');
                          else setBuilderMode('website');
                        }}
                        className="px-2.5 py-1 bg-[#1a1a1f] border border-[#26262c] rounded-full text-[11px] font-medium text-[#ececf0] hover:border-[#ff7759] transition-colors"
                      >
                        {builderMode === 'website' ? 'Web App' : builderMode === 'tool' ? 'Internal Tool' : 'Mobile App'}
                      </button>
                      <div className="flex-1" />
                      {loading && (
                        <button onClick={handleStopGeneration} className="px-2 py-1 bg-red-500/20 text-red-400 rounded-full text-[11px] font-medium hover:bg-red-500/30">
                          Stop
                        </button>
                      )}
                    </div>

                    {/* Input Row */}
                    <div className="flex items-end gap-1.5 bg-[#1a1a1f] border border-[#26262c] rounded-xl p-1.5 focus-within:border-[#ff7759] transition-colors">
                      <textarea
                        id="cpIn"
                        rows={2}
                        placeholder={selectedAstId ? "Make this red, round corners, or change text…" : "Ask for changes or add sections…"}
                        value={prompt}
                        onChange={e => setPrompt(e.target.value)}
                        onKeyDown={handleKeyDown}
                        className="w-full bg-transparent resize-none outline-none text-xs text-[#ececf0] placeholder-[#8b8b96] p-1.5"
                      />
                      <button
                        id="cpGo"
                        onClick={handleSend}
                        disabled={loading || !prompt.trim()}
                        className="w-8 h-8 rounded-lg bg-[#ff7759] text-[#1a0a05] grid place-items-center shrink-0 disabled:opacity-40 hover:brightness-110 transition-all font-bold"
                      >
                        <ArrowUp className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </>
          ) : (
            /* Collapsed Rail (3 icons) */
            <div className="flex flex-col items-center py-3 gap-4">
              <button onClick={() => { setIsRightPanelOpen(true); setActiveRightTab('design'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Design">
                <Square className="w-5 h-5 text-[#ff7759]" />
              </button>
              <button onClick={() => { setIsRightPanelOpen(true); setActiveRightTab('logic'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Logic">
                <Database className="w-5 h-5 text-[#ff7759]" />
              </button>
              <button onClick={() => { setIsRightPanelOpen(true); setActiveRightTab('copilot'); }} className="p-2 text-[#8b8b96] hover:text-[#ececf0]" title="Copilot">
                <Sparkles className="w-5 h-5 text-[#ff7759]" />
              </button>
            </div>
          )}
        </aside>
      </div>

      {/* 4. Context Menu (SB-24) */}
      {contextMenu && (
        <div 
          className="fixed z-50 bg-[#1a1a1f] border border-[#26262c] rounded-xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] p-1.5 min-w-[190px] animate-in fade-in zoom-in-95 duration-100"
          style={{ top: Math.min(contextMenu.y, window.innerHeight - 250), left: Math.min(contextMenu.x, window.innerWidth - 210) }}
          onClick={e => e.stopPropagation()}
        >
          <button 
            onClick={() => {
              handleLayerAction('duplicate-node', { astId: contextMenu.astId });
              setContextMenu(null);
            }} 
            className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            <span>Duplicate</span>
            <kbd className="text-[10px] text-[#8b8b96]">⌘D</kbd>
          </button>
          <button 
            onClick={() => {
              handleLayerAction('move-node', { direction: 'up', astId: contextMenu.astId });
              setContextMenu(null);
            }} 
            className="w-full flex items-center px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            Move up
          </button>
          <button 
            onClick={() => {
              handleLayerAction('move-node', { direction: 'down', astId: contextMenu.astId });
              setContextMenu(null);
            }} 
            className="w-full flex items-center px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            Move down
          </button>
          <button 
            onClick={() => {
              const iframe = document.getElementById('preview-iframe');
              if (iframe && iframe.contentWindow) {
                iframe.contentWindow.postMessage({ type: 'SELECT_PARENT_NODE', astId: contextMenu.astId }, '*');
              }
              setContextMenu(null);
            }} 
            className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            <span>Select parent</span>
            <kbd className="text-[10px] text-[#8b8b96]">Esc</kbd>
          </button>
          <button 
            onClick={() => {
              const newName = window.prompt('Rename layer', contextMenu.astId);
              if (newName) {
                handleUpdateAttr(contextMenu.astId, 'aria-label', newName);
              }
              setContextMenu(null);
            }} 
            className="w-full flex items-center px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            Rename…
          </button>
          <button 
            onClick={() => {
              navigator.clipboard?.writeText(contextMenu.astId);
              setContextMenu(null);
            }} 
            className="w-full flex items-center px-2.5 py-1.5 rounded-lg text-left text-xs text-[#ececf0] hover:bg-[#09090b]"
          >
            Copy layer ID
          </button>
          <div className="h-px bg-[#26262c] my-1" />
          <button 
            onClick={() => {
              handleLayerAction('delete-node', { astId: contextMenu.astId });
              if (selectedAstId === contextMenu.astId) setSelectedAstId(null);
              setContextMenu(null);
            }} 
            className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-left text-xs text-red-400 hover:bg-red-500/10"
          >
            <span>Delete</span>
            <kbd className="text-[10px] text-red-400/80">Del</kbd>
          </button>
        </div>
      )}

      {/* 5. Command Palette Modal (Cmd+K - SB-40 to SB-43) */}
      {showCommandPalette && (
        <div className="fixed inset-0 z-[100] flex items-start justify-center pt-24 bg-black/60 backdrop-blur-sm" onClick={() => setShowCommandPalette(false)}>
          <div className="bg-[#1a1a1f] border border-[#26262c] rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] w-[540px] max-w-[92vw] overflow-hidden animate-in fade-in zoom-in-95 duration-100" onClick={e => e.stopPropagation()}>
            <div className="flex items-center px-4 border-b border-[#26262c]">
              <Search className="w-4 h-4 text-[#8b8b96] mr-2.5 shrink-0" />
              <input
                id="palIn"
                type="text"
                placeholder="Type a command, page, or widget…"
                value={paletteQuery}
                onChange={e => { setPaletteQuery(e.target.value); setPaletteIndex(0); }}
                onKeyDown={e => {
                  if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    setPaletteIndex(i => Math.min(i + 1, commandPaletteItems.length - 1));
                  } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    setPaletteIndex(i => Math.max(i - 1, 0));
                  } else if (e.key === 'Enter') {
                    e.preventDefault();
                    if (commandPaletteItems[paletteIndex]) {
                      commandPaletteItems[paletteIndex].action();
                      setShowCommandPalette(false);
                    }
                  } else if (e.key === 'Escape') {
                    setShowCommandPalette(false);
                  }
                }}
                autoFocus
                className="w-full bg-transparent py-3.5 text-sm text-[#ececf0] placeholder-[#8b8b96] outline-none"
              />
              <kbd className="text-[10px] text-[#8b8b96] bg-[#09090b] px-1.5 py-0.5 rounded border border-[#26262c]">ESC</kbd>
            </div>
            <div className="max-h-[320px] overflow-y-auto p-2">
              {commandPaletteItems.length === 0 ? (
                <div className="text-center text-xs text-[#8b8b96] py-8">No results found</div>
              ) : (
                commandPaletteItems.map((item, idx) => (
                  <button
                    key={item.id}
                    onClick={() => {
                      item.action();
                      setShowCommandPalette(false);
                    }}
                    onMouseEnter={() => setPaletteIndex(idx)}
                    className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-left text-xs transition-colors ${paletteIndex === idx ? 'bg-[#09090b] text-[#ececf0]' : 'text-[#8b8b96] hover:bg-[#09090b]/50'}`}
                  >
                    <div>
                      <span className="font-medium text-[#ececf0]">{item.title}</span>
                      {item.subtitle && <span className="text-[11px] text-[#8b8b96] ml-2 font-mono">{item.subtitle}</span>}
                    </div>
                    <span className="text-[10px] text-[#8b8b96] uppercase tracking-wider">{item.category}</span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* 6. Shortcut Cheatsheet Modal (?) */}
      {showCheatsheet && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowCheatsheet(false)}>
          <div className="bg-[#1a1a1f] border border-[#26262c] rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] w-[480px] max-w-[92vw] p-5 space-y-4" onClick={e => e.stopPropagation()}>
            <div className="flex justify-between items-center border-b border-[#26262c] pb-3">
              <h3 className="font-semibold text-base text-[#ececf0]">Keyboard Shortcuts</h3>
              <button onClick={() => setShowCheatsheet(false)} className="text-[#8b8b96] hover:text-white">✕</button>
            </div>
            <div className="space-y-2 text-xs">
              {[
                { key: '⌘K', desc: 'Open Command Palette' },
                { key: '⌘Z', desc: 'Undo last mutation' },
                { key: '⇧⌘Z / ⌘Y', desc: 'Redo last undone mutation' },
                { key: '⌘\\', desc: 'Toggle Left Panel (Layers / Add / Data)' },
                { key: '⌘.', desc: 'Toggle Right Panel (Design / Logic / Copilot)' },
                { key: '⌘/', desc: 'Focus AI Copilot Prompt' },
                { key: '⌘D', desc: 'Duplicate selected element' },
                { key: 'Del / ⌫', desc: 'Delete selected element' },
                { key: 'Esc', desc: 'Select parent node / close modals' },
                { key: '?', desc: 'Toggle this cheatsheet' }
              ].map(s => (
                <div key={s.key} className="flex justify-between items-center py-1 border-b border-[#26262c]/40">
                  <span className="text-[#8b8b96]">{s.desc}</span>
                  <kbd className="font-mono bg-[#09090b] px-2 py-0.5 rounded text-[11px] border border-[#26262c] text-[#ececf0]">{s.key}</kbd>
                </div>
              ))}
            </div>
            <div className="text-right pt-1">
              <button onClick={() => setShowCheatsheet(false)} className="px-4 py-1.5 bg-[#ff7759] text-[#1a0a05] rounded-lg text-xs font-bold">
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 7. How to Run Modal */}
      {showHowToRun && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowHowToRun(false)}>
          <div className="bg-[#1a1a1f] border border-[#26262c] rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] w-[520px] max-w-[92vw] p-5 space-y-4" onClick={e => e.stopPropagation()}>
            <div className="flex justify-between items-center">
              <h3 className="font-semibold text-base text-[#ececf0]">How to run this project locally</h3>
              <button onClick={() => setShowHowToRun(false)} className="text-[#8b8b96] hover:text-white">✕</button>
            </div>
            <p className="text-xs text-[#8b8b96]">
              Export the ZIP from the Run and export menu, then run this in your terminal:
            </p>
            <div className="relative bg-[#13141a] border border-white/10 rounded-xl p-3 font-mono text-xs text-[#94dec6] overflow-x-auto">
              unzip -o export-project.zip -d my-app &amp;&amp; cd my-app &amp;&amp; npm install &amp;&amp; npm run dev
              <button
                onClick={() => navigator.clipboard?.writeText('unzip -o export-project.zip -d my-app && cd my-app && npm install && npm run dev')}
                className="absolute top-2.5 right-2.5 px-2 py-1 bg-[#1a1a1f] hover:bg-[#26262c] text-white rounded text-[10px] font-sans font-medium"
              >
                Copy
              </button>
            </div>
            <div className="flex justify-between items-center pt-2">
              <button 
                onClick={() => { setShowHowToRun(false); handlePublishLocal(); }}
                disabled={publishing}
                className="px-3.5 py-1.5 bg-[#1a1a1f] hover:bg-[#26262c] text-[#ececf0] border border-[#26262c] rounded-lg text-xs font-medium"
              >
                {publishing ? 'Building…' : 'Or Run Clean Build (:5185)'}
              </button>
              <button onClick={() => setShowHowToRun(false)} className="px-4 py-1.5 bg-[#ff7759] text-[#1a0a05] rounded-lg text-xs font-bold">
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 8. Save Snapshot Modal */}
      {showSaveModal && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => { if (saveStatus !== 'saving') setShowSaveModal(false); }}>
          <div className="bg-[#1a1a1f] border border-[#26262c] p-6 rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] w-96 max-w-full space-y-4" onClick={e => e.stopPropagation()}>
            <div className="flex justify-between items-center">
              <div>
                <h3 className="text-white text-base font-bold">Save snapshot</h3>
                <p className="text-[11px] text-[#8b8b96]">A named copy. Edits already autosave.</p>
              </div>
              <button onClick={() => setShowSaveModal(false)} className="text-[#8b8b96] hover:text-white">✕</button>
            </div>
            <input 
              type="text" 
              placeholder="Snapshot Name (e.g. hero-redesign)" 
              value={currentProjectName} 
              onChange={e => { setCurrentProjectName(e.target.value); setSaveStatus(null); }} 
              onKeyDown={e => {
                if (e.key === 'Enter' && currentProjectName.trim() && saveStatus !== 'saving') {
                  e.preventDefault();
                  handleSaveProject();
                }
              }}
              autoFocus
              className="w-full bg-[#09090b] border border-[#26262c] rounded-lg p-2.5 text-xs text-white placeholder-[#8b8b96] outline-none focus:border-[#ff7759]" 
            />
            {saveStatus === 'error' && (
              <div className="text-red-400 text-xs">Failed to save snapshot. Please try again.</div>
            )}
            {saveStatus === 'success' && (
              <div className="text-[#94dec6] text-xs">✓ Snapshot saved successfully!</div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setShowSaveModal(false)} disabled={saveStatus === 'saving'} className="px-3 py-1.5 text-xs text-[#8b8b96] hover:text-white">Cancel</button>
              <button onClick={handleSaveProject} disabled={!currentProjectName.trim() || saveStatus === 'saving'} className="px-4 py-1.5 bg-[#ff7759] text-[#1a0a05] rounded-lg text-xs font-bold hover:brightness-110 disabled:opacity-40">
                {saveStatus === 'saving' ? 'Saving…' : 'Save snapshot'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 9. Saved Projects Switcher Modal */}
      {showProjectsModal && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowProjectsModal(false)}>
          <div className="bg-[#1a1a1f] border border-[#26262c] p-6 rounded-2xl shadow-[0_12px_40px_rgba(0,0,0,0.55)] w-[720px] max-w-full space-y-4" onClick={e => e.stopPropagation()}>
            <div className="flex justify-between items-center">
              <h3 className="text-white text-base font-bold">Saved Projects</h3>
              <button onClick={() => setShowProjectsModal(false)} className="text-[#8b8b96] hover:text-white">✕</button>
            </div>
            <div className="grid grid-cols-2 gap-3 max-h-[60vh] overflow-y-auto pr-1">
              {projectsList.length === 0 ? (
                <div className="col-span-2 text-center text-[#8b8b96] py-12">No saved projects found.</div>
              ) : (
                projectsList.map(p => (
                  <div 
                    key={p} 
                    onClick={() => { handleLoadProject(p); setShowProjectsModal(false); }}
                    className="p-3 bg-[#09090b] border border-[#26262c] hover:border-[#ff7759] rounded-xl cursor-pointer transition-all flex items-center justify-between"
                  >
                    <span className="text-xs font-semibold text-[#ececf0] truncate">{p}</span>
                    <span className="text-[11px] text-[#ff7759] font-medium">Load →</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* 10. Design Gallery Modal */}
      {showGallery && (
        <TemplateGallery 
          onClose={() => setShowGallery(false)} 
          onSelectTemplate={handleInjectTemplate} 
          builderMode={builderMode} 
          onPromptSelect={text => setPrompt(text)} 
        />
      )}
    </div>
  );
}
export default App;

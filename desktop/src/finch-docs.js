/**
 * Draft — TipTap Document Editor for Finch OS
 * File-card grid → full editor view.
 * Auto-saves TipTap JSON to /api/sovereign/docs.
 */

function getDraftApiBase() {
    return (window.API_BASE_URL || "") + '/api/sovereign/docs';
}

// ── State ──────────────────────────────────────────────────
let draftInitialized = false;
window.draftDocs = [];
let draftDocs = window.draftDocs;
let draftActiveDocId = null;
let draftEditor = null;
let draftCurrentView = 'files'; // 'files' | 'editor'
let draftAutoSaveTimer = null;
let draftIsSaving = false;
let draftZenMode = false;
let draftAuras = [];

// ── Initialization ─────────────────────────────────────────
async function initDraft() {
    if (!draftInitialized) {
        draftInitialized = true;
    }
    await loadDraftDocs();
}

// ── Document List ──────────────────────────────────────────
async function loadDraftDocs() {
    try {
        const resp = await fetch(getDraftApiBase());
        const data = await resp.json();
        window.draftDocs = data.docs || [];
        draftDocs = window.draftDocs;
        window.dispatchEvent(new CustomEvent('context-updated'));

        if (draftCurrentView === 'files') {
            renderDraftCards();
        }
    } catch (e) {
        console.error('Failed to load draft docs:', e);
    }
}
window.loadDraftDocs = loadDraftDocs;

// ── File Card Grid ─────────────────────────────────────────
function renderDraftCards() {
    const container = document.getElementById('draft-files-grid');
    if (!container) return;
    showDraftView('files');

    if (draftDocs.length === 0) {
        container.innerHTML = `
        <div style="grid-column: 1 / -1; text-align: center; padding: 60px 0;">
            <i class="ph ph-article" style="font-size: 48px; color: var(--color-text-dim);"></i>
            <p style="margin-top: 12px; color: var(--color-text-muted);">No documents yet</p>
            <button class="primary" onclick="createDraftDoc()" style="margin-top: 12px;">
                <i class="ph ph-plus"></i> Create Document
            </button>
        </div>`;
        return;
    }

    const colors = [
        { bg: 'rgba(139, 92, 246, 0.08)', icon: '#8B5CF6', border: 'rgba(139, 92, 246, 0.2)' },
        { bg: 'rgba(59, 130, 246, 0.08)', icon: '#3B82F6', border: 'rgba(59, 130, 246, 0.2)' },
        { bg: 'rgba(16, 185, 129, 0.08)', icon: '#10B981', border: 'rgba(16, 185, 129, 0.2)' },
        { bg: 'rgba(236, 72, 153, 0.08)', icon: '#EC4899', border: 'rgba(236, 72, 153, 0.2)' },
        { bg: 'rgba(245, 158, 11, 0.08)', icon: '#F59E0B', border: 'rgba(245, 158, 11, 0.2)' },
        { bg: 'rgba(20, 184, 166, 0.08)', icon: '#14B8A6', border: 'rgba(20, 184, 166, 0.2)' },
    ];

    let html = draftDocs.map((doc, idx) => {
        const color = colors[idx % colors.length];
        const updated = doc.updated_at ? new Date(doc.updated_at + 'Z').toLocaleDateString() : '';
        const statusClass = doc.status || 'draft';
        const escDoc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#039;');
        const safeTitle = escDoc(doc.title || 'Untitled');
        const safeDocId = escDoc(doc.id);
        const safePreview = escDoc((doc.preview || '').trim());
        const previewHtml = safePreview
            ? `<div class="draft-file-preview"><div class="draft-file-preview-accent" style="background: ${color.icon};"></div><div class="draft-file-preview-text">${safePreview}</div></div>`
            : `<div class="draft-file-preview draft-file-preview-empty"><div class="draft-file-preview-accent" style="background: ${color.icon};"></div><div class="draft-file-icon" style="width: 44px; height: 44px; border-radius: 12px; display: flex; align-items: center; justify-content: center; background: ${color.bg}; border: 1px solid ${color.border};"><i class="ph ph-article" style="color: ${color.icon}; font-size: 20px;"></i></div></div>`;
        return `
        <div class="draft-file-card" data-doc-id="${safeDocId}" title="${safeTitle}">
            <button class="draft-card-delete" data-doc-id="${safeDocId}" data-doc-title="${safeTitle}"
                onclick="event.stopPropagation(); deleteDraftDoc(this.dataset.docId, this.dataset.docTitle)"
                title="Delete">
                <i class="ph ph-trash"></i>
            </button>
            ${previewHtml}
            <div class="draft-file-name" style="font-weight: 500; font-size: 0.92rem;">${safeTitle}</div>
            <div class="draft-file-meta" style="display: flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; opacity: 0.75;">
                <span class="draft-status-badge ${statusClass}">${statusClass}</span>
                <span>${updated}</span>
            </div>
        </div>`;
    }).join('');

    // + New card
    html += `
    <div class="draft-file-card draft-file-card-new" title="Create new document">
        <div class="draft-file-icon" style="width: 52px; height: 52px; border-radius: 14px; display: flex; align-items: center; justify-content: center; background: rgba(125,125,125,0.06); border: 1px dashed rgba(125,125,125,0.3);">
            <i class="ph ph-plus" style="font-size: 24px; opacity: 0.6;"></i>
        </div>
        <div class="draft-file-name" style="font-weight: 500; font-size: 0.9rem; opacity: 0.7;">New Document</div>
    </div>`;

    container.innerHTML = html;

    // Fallback: if running against an older backend that didn't include `preview` in list_docs, fetch lazily
    const missingPreview = draftDocs.filter((d) => d.preview === undefined);
    if (missingPreview.length) {
        const extractText = (node, out = []) => {
            if (!node || typeof node !== 'object' || out.join('').length >= 240) return out;
            if (typeof node.text === 'string' && node.text) out.push(node.text);
            if (Array.isArray(node.content)) node.content.forEach((c) => extractText(c, out));
            if (['paragraph', 'heading', 'listItem', 'blockquote'].includes(node.type) && out.length) out.push('\n');
            return out;
        };
        missingPreview.forEach((d) => {
            fetch(`${getDraftApiBase()}/${encodeURIComponent(d.id)}`)
                .then((r) => (r.ok ? r.json() : null))
                .then((data) => {
                    const txt = data && data.doc ? extractText(data.doc.content_json).join('').trim().slice(0, 240) : '';
                    d.preview = txt;
                    if (!txt) return;
                    const card = container.querySelector(`.draft-file-card[data-doc-id="${CSS.escape(String(d.id))}"]`);
                    const box = card && card.querySelector('.draft-file-preview');
                    if (!box) return;
                    box.classList.remove('draft-file-preview-empty');
                    const textEl = document.createElement('div');
                    textEl.className = 'draft-file-preview-text';
                    textEl.textContent = txt;
                    const iconEl = box.querySelector('.draft-file-icon');
                    if (iconEl) iconEl.remove();
                    box.appendChild(textEl);
                })
                .catch(() => {});
        });
    }
}

// Delegated click handler so Draft cards/New card always open even if inline onclick is blocked
document.addEventListener('click', (e) => {
    const delBtn = e.target.closest('.draft-card-delete');
    if (delBtn) return;
    const newCard = e.target.closest('.draft-file-card-new');
    if (newCard) {
        createDraftDoc();
        return;
    }
    const card = e.target.closest('.draft-file-card[data-doc-id]');
    if (card && card.dataset.docId) {
        openDraftEditor(card.dataset.docId);
    }
});

// ── Create Doc ─────────────────────────────────────────────
async function createDraftDoc() {
    try {
        const resp = await fetch(getDraftApiBase(), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title: 'Untitled' })
        });
        if (!resp.ok) {
            const txt = await resp.text().catch(() => '');
            throw new Error(`HTTP ${resp.status} ${txt}`);
        }
        const data = await resp.json();
        if (data.doc) {
            await loadDraftDocs();
            await openDraftEditor(data.doc.id);
        } else {
            throw new Error('Server did not return a document');
        }
    } catch (e) {
        console.error('Failed to create doc:', e);
        alert(`Could not create Draft document: ${e.message || e}`);
    }
}
window.createDraftDoc = createDraftDoc;

// ── Delete Doc ─────────────────────────────────────────────
function deleteDraftDoc(docId, title) {
    _draftConfirmCb = async () => {
        try {
            await fetch(`${getDraftApiBase()}/${docId}`, { method: 'DELETE' });
            if (draftActiveDocId === docId) {
                draftActiveDocId = null;
                destroyDraftEditor();
                backToDraftFiles();
            }
            await loadDraftDocs();
        } catch (e) {
            console.error('Failed to delete doc:', e);
        }
    };
    const overlay = document.getElementById('draft-confirm-overlay');
    document.getElementById('draft-confirm-title').textContent = `Delete "${title}"?`;
    document.getElementById('draft-confirm-message').textContent = 'This document will be permanently deleted.';
    if (overlay) {
        overlay.style.display = 'flex';
        requestAnimationFrame(() => overlay.classList.add('visible'));
    }
}

let _draftConfirmCb = null;
function draftCloseConfirm() {
    const overlay = document.getElementById('draft-confirm-overlay');
    if (overlay) {
        overlay.classList.remove('visible');
        setTimeout(() => overlay.style.display = 'none', 150);
    }
    _draftConfirmCb = null;
}

function draftDoConfirm() {
    const cb = _draftConfirmCb;
    draftCloseConfirm();
    if (cb) cb();
}

// ── Open Editor ────────────────────────────────────────────
async function openDraftEditor(docId) {
    if (!docId) return;
    draftActiveDocId = docId;
    draftCurrentView = 'editor';
    showDraftView('editor');

    try {
        const resp = await fetch(`${getDraftApiBase()}/${encodeURIComponent(docId)}`);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        const doc = data.doc;
        if (!doc) throw new Error('Document payload missing');

        // Title
        const titleInput = document.getElementById('draft-title-input');
        if (titleInput) titleInput.value = doc.title || 'Untitled';

        // Page setup restore
        if (doc.page_setup && typeof restoreDraftPageSetupUI === 'function') {
            try { restoreDraftPageSetupUI(doc.page_setup); } catch (err) { console.warn('Page setup restore failed:', err); }
        }

        // Parse content_json if stored as string
        let contentJson = doc.content_json || {};
        if (typeof contentJson === 'string') {
            try { contentJson = JSON.parse(contentJson); } catch { contentJson = {}; }
        }

        // Initialize TipTap
        initTipTapEditor(contentJson);

        // Load auras for selector
        try { loadDraftAuras(doc.aura_id); } catch (err) { console.warn('Failed to load auras:', err); }

        // Load persistent comments
        if (typeof loadDraftComments === 'function') {
            try { loadDraftComments(docId); } catch (err) { console.warn('Failed to load comments:', err); }
        }

        // Setup auto-save
        setupDraftAutoSave();

    } catch (e) {
        console.error('Failed to open doc:', e);
        showDraftView('files');
        draftCurrentView = 'files';
        alert(`Could not open Draft document: ${e.message || e}`);
    }
}
window.openDraftEditor = openDraftEditor;

// ── Custom TipTap Mark Extensions ───────────────────────────
function createCustomTipTapMarks() {
    if (!window.TipTap || !window.TipTap.Underline) return { TextStyleMark: null, SubscriptMark: null, SuperscriptMark: null };
    
    // Extract TipTap's Mark base class from Underline instance constructor
    const Mark = window.TipTap.Underline.constructor;
    if (!Mark || typeof Mark.create !== 'function') return { TextStyleMark: null, SubscriptMark: null, SuperscriptMark: null };

    const TextStyleMark = Mark.create({
        name: 'textStyle',
        addAttributes() {
            return {
                fontFamily: {
                    default: null,
                    parseHTML: el => el.style.fontFamily || null,
                    renderHTML: attrs => attrs.fontFamily ? { style: `font-family: ${attrs.fontFamily}` } : {},
                },
                fontSize: {
                    default: null,
                    parseHTML: el => el.style.fontSize || null,
                    renderHTML: attrs => attrs.fontSize ? { style: `font-size: ${attrs.fontSize}` } : {},
                },
                color: {
                    default: null,
                    parseHTML: el => el.style.color || null,
                    renderHTML: attrs => attrs.color ? { style: `color: ${attrs.color}` } : {},
                },
                backgroundColor: {
                    default: null,
                    parseHTML: el => el.style.backgroundColor || null,
                    renderHTML: attrs => attrs.backgroundColor ? { style: `background-color: ${attrs.backgroundColor}` } : {},
                },
                lineHeight: {
                    default: null,
                    parseHTML: el => el.style.lineHeight || null,
                    renderHTML: attrs => attrs.lineHeight ? { style: `line-height: ${attrs.lineHeight}` } : {},
                },
            };
        },
        parseHTML() {
            return [{ tag: 'span[style]' }];
        },
        renderHTML({ HTMLAttributes }) {
            return ['span', HTMLAttributes, 0];
        },
    });

    const SubscriptMark = Mark.create({
        name: 'subscript',
        parseHTML() {
            return [{ tag: 'sub' }];
        },
        renderHTML({ HTMLAttributes }) {
            return ['sub', HTMLAttributes, 0];
        },
    });

    const SuperscriptMark = Mark.create({
        name: 'superscript',
        parseHTML() {
            return [{ tag: 'sup' }];
        },
        renderHTML({ HTMLAttributes }) {
            return ['sup', HTMLAttributes, 0];
        },
    });

    return { TextStyleMark, SubscriptMark, SuperscriptMark };
}

// ── TipTap Editor Init ─────────────────────────────────────
function initTipTapEditor(content) {
    destroyDraftEditor();

    const editorEl = document.getElementById('draft-tiptap-editor');
    if (!editorEl || !window.TipTap) {
        console.error('TipTap not loaded or editor element missing');
        alert('TipTap editor failed to load. Check DevTools console.');
        return;
    }

    const { Editor, StarterKit, Placeholder, Link, Image, Table, TableRow, TableCell, TableHeader, TaskList, TaskItem, Underline, TextAlign } = window.TipTap;
    const { TextStyleMark, SubscriptMark, SuperscriptMark } = createCustomTipTapMarks();

    const extensions = [
        StarterKit.configure({
            heading: { levels: [1, 2, 3] },
        }),
        Placeholder.configure({
            placeholder: 'Start writing… Type / for commands',
        }),
        Link.configure({
            openOnClick: false,
            HTMLAttributes: { target: '_blank' },
        }),
        Image,
        Table.configure({ resizable: false }),
        TableRow,
        TableCell,
        TableHeader,
        TaskList,
        TaskItem.configure({ nested: true }),
        Underline,
        TextAlign.configure({ types: ['heading', 'paragraph'] }),
    ];

    if (TextStyleMark) extensions.push(TextStyleMark);
    if (SubscriptMark) extensions.push(SubscriptMark);
    if (SuperscriptMark) extensions.push(SuperscriptMark);

    try {
        draftEditor = new Editor({
            element: editorEl,
            extensions,
            content: (content && content.type) ? content : { type: 'doc', content: [{ type: 'paragraph' }] },
            editorProps: {
                attributes: { class: 'draft-prose' },
                handleKeyDown(view, event) {
                    const isCtrlOrMeta = event.ctrlKey || event.metaKey;

                    // Ctrl/Cmd + S: Save immediately
                    if (isCtrlOrMeta && (event.key === 's' || event.key === 'S')) {
                        event.preventDefault();
                        saveDraft();
                        return true;
                    }

                    // Ctrl/Cmd + F: Find & Replace
                    if (isCtrlOrMeta && (event.key === 'f' || event.key === 'F')) {
                        event.preventDefault();
                        toggleDraftFindReplace();
                        return true;
                    }

                    // Ctrl/Cmd + K: Hyperlink
                    if (isCtrlOrMeta && (event.key === 'k' || event.key === 'K')) {
                        event.preventDefault();
                        draftCmd('link');
                        return true;
                    }

                    // Ctrl/Cmd + P: Print / PDF
                    if (isCtrlOrMeta && (event.key === 'p' || event.key === 'P')) {
                        event.preventDefault();
                        exportDraft('print');
                        return true;
                    }

                    // Cmd/Ctrl + Alt + 1..3: Heading shortcuts (PRD 4.5)
                    if (isCtrlOrMeta && event.altKey) {
                        if (event.key === '1') {
                            event.preventDefault();
                            draftCmd('heading', 1);
                            return true;
                        } else if (event.key === '2') {
                            event.preventDefault();
                            draftCmd('heading', 2);
                            return true;
                        } else if (event.key === '3') {
                            event.preventDefault();
                            draftCmd('heading', 3);
                            return true;
                        } else if (event.key === '0') {
                            event.preventDefault();
                            draftCmd('paragraph');
                            return true;
                        }
                    }

                    // Cmd/Ctrl + \: Clear formatting (PRD 4.5)
                    if (isCtrlOrMeta && event.key === '\\') {
                        event.preventDefault();
                        draftCmd('clearFormatting');
                        return true;
                    }

                    // Slash command trigger
                    if (event.key === '/' && !isCtrlOrMeta) {
                        setTimeout(() => showSlashMenu(view), 10);
                    }
                    return false;
                },
            },
            onUpdate: () => {
                debouncedAutoSave();
                updateToolbarState();
                updateDraftPagination();
            },
            onSelectionUpdate: () => {
                updateToolbarState();
                updateDraftPagination();
                if (typeof updateDraftSelectionBubble === 'function') {
                    updateDraftSelectionBubble();
                }
                // Selection indicator in status bar (R10)
                const sel = draftEditor.state.selection;
                const selInd = document.getElementById('draft-selection-indicator');
                if (selInd) {
                    if (sel && sel.from !== sel.to) {
                        const selectedStr = draftEditor.state.doc.textBetween(sel.from, sel.to, ' ').trim();
                        const selWords = selectedStr ? selectedStr.split(/\s+/).filter(Boolean).length : 0;
                        const fullWords = (draftEditor.getText() || '').trim().split(/\s+/).filter(Boolean).length;
                        selInd.textContent = `${selWords} of ${fullWords} words selected`;
                        selInd.style.display = 'inline';
                    } else {
                        selInd.style.display = 'none';
                    }
                }
            },
        });
    } catch (err) {
        console.error('Failed to initialize TipTap Editor:', err);
        alert(`Failed to initialize Draft editor: ${err.message || err}`);
    }

    updateToolbarState();

    const bgContainer = document.getElementById('draft-pages-background');
    if (bgContainer) {
        delete bgContainer.dataset.pagesCount;
    }
    renderDraftPageSheets(1);

    const container = document.getElementById('draft-editor-container');
    if (container) {
        container.onscroll = () => updateDraftActivePage();
    }

    setTimeout(() => updateDraftPagination(), 50);
    setTimeout(() => updateDraftPagination(), 200);
    setTimeout(() => updateDraftPagination(), 500);
}

function destroyDraftEditor() {
    if (draftEditor) {
        try {
            draftEditor.destroy();
        } catch (e) {
            console.warn('draftEditor.destroy failed:', e);
        } finally {
            draftEditor = null;
        }
    }
    if (draftAutoSaveTimer) {
        clearTimeout(draftAutoSaveTimer);
        draftAutoSaveTimer = null;
    }
}

// ── Toolbar State ──────────────────────────────────────────
function updateToolbarState() {
    if (!draftEditor) return;

    const btns = {
        'bold': draftEditor.isActive('bold'),
        'italic': draftEditor.isActive('italic'),
        'underline': draftEditor.isActive('underline'),
        'strike': draftEditor.isActive('strike'),
        'code': draftEditor.isActive('code'),
        'bulletList': draftEditor.isActive('bulletList'),
        'orderedList': draftEditor.isActive('orderedList'),
        'taskList': draftEditor.isActive('taskList'),
        'blockquote': draftEditor.isActive('blockquote'),
        'codeBlock': draftEditor.isActive('codeBlock'),
        'h1': draftEditor.isActive('heading', { level: 1 }),
        'h2': draftEditor.isActive('heading', { level: 2 }),
        'h3': draftEditor.isActive('heading', { level: 3 }),
        'undo': draftEditor.can().undo(),
        'redo': draftEditor.can().redo(),
        'alignLeft': draftEditor.isActive({ textAlign: 'left' }),
        'alignCenter': draftEditor.isActive({ textAlign: 'center' }),
        'alignRight': draftEditor.isActive({ textAlign: 'right' }),
        'alignJustify': draftEditor.isActive({ textAlign: 'justify' }),
    };

    Object.entries(btns).forEach(([id, active]) => {
        const btn = document.getElementById(`draft-btn-${id}`);
        if (btn) {
            if (active) btn.classList.add('is-active');
            else btn.classList.remove('is-active');
            
            // Undo/redo specific logic to disable buttons if cannot undo/redo
            if ((id === 'undo' || id === 'redo')) {
               if(!active && !btn.classList.contains('is-active')) {
                   btn.style.opacity = '0.4';
                   btn.style.cursor = 'default';
               } else {
                   btn.style.opacity = '1';
                   btn.style.cursor = 'pointer';
               }
            }
        }
    });

    // Sync styles dropdown
    const styleDropdown = document.getElementById('draft-styles-dropdown');
    if (styleDropdown) {
        if (draftEditor.isActive('heading', { level: 1 })) styleDropdown.value = 'h1';
        else if (draftEditor.isActive('heading', { level: 2 })) styleDropdown.value = 'h2';
        else if (draftEditor.isActive('heading', { level: 3 })) styleDropdown.value = 'h3';
        else styleDropdown.value = 'p';
    }
}

// ── Format Painter & Active Formatting Memory ─────────────────
let draftCopiedFormat = null;
let draftFormatPainterActive = false;

function toggleDraftFormatPainter() {
    if (!draftEditor) return;
    const btn = document.getElementById('draft-btn-formatPainter');
    if (!draftFormatPainterActive) {
        draftCopiedFormat = {
            bold: draftEditor.isActive('bold'),
            italic: draftEditor.isActive('italic'),
            underline: draftEditor.isActive('underline'),
            strike: draftEditor.isActive('strike'),
            subscript: draftEditor.isActive('subscript'),
            superscript: draftEditor.isActive('superscript'),
            textStyle: draftEditor.getAttributes('textStyle') || {}
        };
        draftFormatPainterActive = true;
        if (btn) btn.classList.add('is-active');

        // One-shot mouseup listener to apply copied styling to selected text
        const proseEl = document.querySelector('#draft-tiptap-editor .ProseMirror');
        if (proseEl) {
            const applyPainterHandler = () => {
                if (!draftFormatPainterActive || !draftCopiedFormat) return;
                const { from, to } = draftEditor.state.selection;
                if (from !== to) {
                    const chain = draftEditor.chain().focus();
                    chain.unsetAllMarks();
                    if (draftCopiedFormat.bold) chain.toggleBold();
                    if (draftCopiedFormat.italic) chain.toggleItalic();
                    if (draftCopiedFormat.underline) chain.toggleUnderline();
                    if (draftCopiedFormat.strike) chain.toggleStrike();
                    if (draftCopiedFormat.subscript) chain.toggleMark('subscript');
                    if (draftCopiedFormat.superscript) chain.toggleMark('superscript');
                    if (draftCopiedFormat.textStyle && Object.keys(draftCopiedFormat.textStyle).length > 0) {
                        chain.setMark('textStyle', draftCopiedFormat.textStyle);
                    }
                    chain.run();
                }
                draftFormatPainterActive = false;
                draftCopiedFormat = null;
                if (btn) btn.classList.remove('is-active');
                proseEl.removeEventListener('mouseup', applyPainterHandler);
            };
            proseEl.addEventListener('mouseup', applyPainterHandler, { once: true });
        }
    } else {
        draftFormatPainterActive = false;
        draftCopiedFormat = null;
        if (btn) btn.classList.remove('is-active');
    }
}

// ── Text Case Transformation ──────────────────────────────────
function convertDraftTextCase(mode) {
    if (!draftEditor || !mode) return;
    const { from, to } = draftEditor.state.selection;
    if (from === to) return;
    const selectedText = draftEditor.state.doc.textBetween(from, to, ' ');
    let converted = selectedText;
    if (mode === 'upper') converted = selectedText.toUpperCase();
    else if (mode === 'lower') converted = selectedText.toLowerCase();
    else if (mode === 'title') {
        converted = selectedText.replace(/\w\S*/g, txt => txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase());
    } else if (mode === 'sentence') {
        converted = selectedText.charAt(0).toUpperCase() + selectedText.slice(1).toLowerCase();
    }
    draftEditor.chain().focus().insertContentAt({ from, to }, converted).run();
}

// ── Font Size Stepper ──────────────────────────────────────────
function adjustDraftFontSize(delta) {
    const sizeSelect = document.getElementById('draft-font-size');
    if (!sizeSelect) return;
    const curIdx = sizeSelect.selectedIndex;
    const newIdx = Math.max(0, Math.min(sizeSelect.options.length - 1, curIdx + delta));
    sizeSelect.selectedIndex = newIdx;
    draftCmd('fontSize', sizeSelect.value);
}

// ── Table Tool Router ──────────────────────────────────────────
function handleDraftTableTool(action) {
    if (!draftEditor || !action) return;
    switch (action) {
        case 'insert': draftEditor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run(); break;
        case 'addRowAbove': draftEditor.chain().focus().addRowBefore().run(); break;
        case 'addRowBelow': draftEditor.chain().focus().addRowAfter().run(); break;
        case 'addColLeft': draftEditor.chain().focus().addColumnBefore().run(); break;
        case 'addColRight': draftEditor.chain().focus().addColumnAfter().run(); break;
        case 'deleteRow': draftEditor.chain().focus().deleteRow().run(); break;
        case 'deleteCol': draftEditor.chain().focus().deleteColumn().run(); break;
        case 'deleteTable': draftEditor.chain().focus().deleteTable().run(); break;
        case 'mergeCells': draftEditor.chain().focus().mergeOrSplit().run(); break;
    }
    updateToolbarState();
}

// ── Toolbar Commands ───────────────────────────────────────
function draftCmd(cmd, opts) {
    if (!draftEditor) return;
    switch (cmd) {
        case 'undo': draftEditor.chain().focus().undo().run(); break;
        case 'redo': draftEditor.chain().focus().redo().run(); break;
        
        case 'style':
            if (opts === 'p') {
                draftEditor.chain().focus().setParagraph().run();
            } else if (opts === 'h1' || opts === 'h2' || opts === 'h3') {
                draftEditor.chain().focus().setHeading({ level: parseInt(opts.replace('h', '')) }).run();
            }
            break;

        case 'fontFamily':
            draftEditor.chain().focus().setMark('textStyle', { fontFamily: opts }).run();
            break;

        case 'fontSize':
            draftEditor.chain().focus().setMark('textStyle', { fontSize: opts }).run();
            break;

        case 'textColor':
            draftEditor.chain().focus().setMark('textStyle', { color: opts }).run();
            break;

        case 'highlightColor':
            draftEditor.chain().focus().setMark('textStyle', { backgroundColor: opts }).run();
            break;

        case 'subscript':
            draftEditor.chain().focus().toggleMark('subscript').run();
            break;

        case 'superscript':
            draftEditor.chain().focus().toggleMark('superscript').run();
            break;

        case 'lineSpacing':
            draftEditor.chain().focus().setMark('textStyle', { lineHeight: opts }).run();
            break;

        case 'indent':
            draftEditor.chain().focus().sinkListItem('listItem').run();
            break;

        case 'outdent':
            draftEditor.chain().focus().liftListItem('listItem').run();
            break;

        case 'clearFormatting':
            draftEditor.chain().focus().unsetAllMarks().clearNodes().run();
            break;

        case 'alignLeft': draftEditor.chain().focus().setTextAlign('left').run(); break;
        case 'alignCenter': draftEditor.chain().focus().setTextAlign('center').run(); break;
        case 'alignRight': draftEditor.chain().focus().setTextAlign('right').run(); break;
        case 'alignJustify': draftEditor.chain().focus().setTextAlign('justify').run(); break;

        case 'bold': draftEditor.chain().focus().toggleBold().run(); break;
        case 'italic': draftEditor.chain().focus().toggleItalic().run(); break;
        case 'underline': draftEditor.chain().focus().toggleUnderline().run(); break;
        case 'strike': draftEditor.chain().focus().toggleStrike().run(); break;
        case 'code': draftEditor.chain().focus().toggleCode().run(); break;
        case 'bulletList': draftEditor.chain().focus().toggleBulletList().run(); break;
        case 'orderedList': draftEditor.chain().focus().toggleOrderedList().run(); break;
        case 'taskList': draftEditor.chain().focus().toggleTaskList().run(); break;
        case 'blockquote': draftEditor.chain().focus().toggleBlockquote().run(); break;
        case 'codeBlock': draftEditor.chain().focus().toggleCodeBlock().run(); break;
        case 'hr': draftEditor.chain().focus().setHorizontalRule().run(); break;
        case 'pageBreak': draftEditor.chain().focus().setHorizontalRule().run(); break;
        case 'table':
            draftEditor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run();
            break;
        case 'link':
            const url = prompt('Enter URL:');
            if (url) draftEditor.chain().focus().setLink({ href: url }).run();
            break;
        case 'image':
            const imgUrl = prompt('Enter image URL:');
            if (imgUrl) draftEditor.chain().focus().setImage({ src: imgUrl }).run();
            break;
    }
    updateToolbarState();
}

// ── Slash Command Menu ─────────────────────────────────────
const SLASH_COMMANDS = [
    { label: 'Ask Jarvis AI', desc: 'Generate text with AI at cursor (/ai)', icon: 'ph-sparkle', cmd: 'ai_prompt', shortcut: '/ai' },
    { label: 'Insert Ledger Table', desc: 'Live data table from Sovereign Ledger (/ledger)', icon: 'ph-table', cmd: 'ledger_table', shortcut: '/ledger' },
    { label: 'Query Brain RAG', desc: 'Insert cited memory research (/brain)', icon: 'ph-brain', cmd: 'brain_query', shortcut: '/brain' },
    { label: 'Document Templates', desc: 'Proposal, SOW, Notes, Tech Spec (/template)', icon: 'ph-files', cmd: 'template_picker', shortcut: '/template' },
    { label: 'Heading 1', desc: 'Large heading (/h1)', icon: 'ph-text-h-one', cmd: 'h1', shortcut: '/h1' },
    { label: 'Heading 2', desc: 'Medium heading (/h2)', icon: 'ph-text-h-two', cmd: 'h2', shortcut: '/h2' },
    { label: 'Heading 3', desc: 'Small heading (/h3)', icon: 'ph-text-h-three', cmd: 'h3', shortcut: '/h3' },
    { label: 'Bullet List', desc: 'Unordered list (/bullet)', icon: 'ph-list-bullets', cmd: 'bulletList', shortcut: '/bullet' },
    { label: 'Numbered List', desc: 'Ordered list (/numbered)', icon: 'ph-list-numbers', cmd: 'orderedList', shortcut: '/numbered' },
    { label: 'Task List', desc: 'Checklist items (/todo)', icon: 'ph-check-square', cmd: 'taskList', shortcut: '/todo' },
    { label: 'Code Block', desc: 'Monospace code (/code)', icon: 'ph-code', cmd: 'codeBlock', shortcut: '/code' },
    { label: 'Quote', desc: 'Blockquote (/quote)', icon: 'ph-quotes', cmd: 'blockquote', shortcut: '/quote' },
    { label: 'Table', desc: '3×3 table (/table)', icon: 'ph-table', cmd: 'table', shortcut: '/table' },
    { label: 'Page Break', desc: 'Insert page break (/break)', icon: 'ph-file-dashed', cmd: 'hr', shortcut: '/break' },
    { label: 'Divider', desc: 'Horizontal rule (/divider)', icon: 'ph-minus', cmd: 'hr', shortcut: '/divider' },
    { label: 'Image', desc: 'Embed image URL (/image)', icon: 'ph-image', cmd: 'image', shortcut: '/image' },
];

let slashMenuVisible = false;
let slashSelectedIdx = 0;
let slashFilteredCommands = SLASH_COMMANDS;
let slashQuery = '';

function showSlashMenu(view) {
    hideSlashMenu();

    const { from } = view.state.selection;
    const coords = view.coordsAtPos(from);

    const menu = document.createElement('div');
    menu.className = 'draft-slash-menu';
    menu.id = 'draft-slash-menu';

    slashQuery = '';
    slashFilteredCommands = SLASH_COMMANDS;
    slashSelectedIdx = 0;
    renderSlashMenuItems(menu);

    document.body.appendChild(menu);

    // Position near cursor
    const menuRect = menu.getBoundingClientRect();
    menu.style.left = `${Math.min(coords.left, window.innerWidth - (menuRect.width || 300) - 16)}px`;
    menu.style.top = `${coords.bottom + 6}px`;

    slashMenuVisible = true;

    // Close on click outside
    setTimeout(() => {
        document.addEventListener('mousedown', _slashOutsideClick);
        document.addEventListener('keydown', _slashKeyHandler);
    }, 50);
}

function renderSlashMenuItems(menuEl) {
    const menu = menuEl || document.getElementById('draft-slash-menu');
    if (!menu) return;

    if (slashFilteredCommands.length === 0) {
        menu.innerHTML = '<div style="padding: 10px 14px; font-size: 12px; color: var(--color-text-dim);">No matching commands</div>';
        return;
    }

    menu.innerHTML = slashFilteredCommands.map((item, i) => `
        <button class="draft-slash-item ${i === slashSelectedIdx ? 'selected' : ''}"
                onmousedown="event.preventDefault(); slashExecute(${i})"
                onmouseenter="slashHighlight(${i})">
            <i class="ph ${item.icon}"></i>
            <span class="slash-label">${item.label}</span>
            <span class="slash-desc">${item.desc}</span>
        </button>
    `).join('');
}

function hideSlashMenu() {
    const menu = document.getElementById('draft-slash-menu');
    if (menu) menu.remove();
    slashMenuVisible = false;
    slashQuery = '';
    slashFilteredCommands = SLASH_COMMANDS;
    document.removeEventListener('mousedown', _slashOutsideClick);
    document.removeEventListener('keydown', _slashKeyHandler);
}

function _slashOutsideClick(e) {
    if (!e.target.closest('#draft-slash-menu')) hideSlashMenu();
}

function _slashKeyHandler(e) {
    if (!slashMenuVisible) return;
    if (e.key === 'Escape') { hideSlashMenu(); e.preventDefault(); return; }
    if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (slashFilteredCommands.length > 0) {
            slashSelectedIdx = (slashSelectedIdx + 1) % slashFilteredCommands.length;
            _updateSlashSelection();
        }
        return;
    }
    if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (slashFilteredCommands.length > 0) {
            slashSelectedIdx = (slashSelectedIdx - 1 + slashFilteredCommands.length) % slashFilteredCommands.length;
            _updateSlashSelection();
        }
        return;
    }
    if (e.key === 'Enter') {
        e.preventDefault();
        slashExecute(slashSelectedIdx);
        return;
    }
    if (e.key === 'Backspace') {
        if (slashQuery.length > 0) {
            slashQuery = slashQuery.slice(0, -1);
            filterSlashCommands();
        } else {
            hideSlashMenu();
        }
        return;
    }
    if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        slashQuery += e.key.toLowerCase();
        filterSlashCommands();
    }
}

function filterSlashCommands() {
    const q = slashQuery.trim();
    if (!q) {
        slashFilteredCommands = SLASH_COMMANDS;
    } else {
        slashFilteredCommands = SLASH_COMMANDS.filter(cmd => 
            cmd.label.toLowerCase().includes(q) || 
            (cmd.shortcut && cmd.shortcut.toLowerCase().includes(q)) ||
            (cmd.cmd && cmd.cmd.toLowerCase().includes(q)) ||
            cmd.desc.toLowerCase().includes(q)
        );
    }
    slashSelectedIdx = 0;
    renderSlashMenuItems();
}

function _updateSlashSelection() {
    const items = document.querySelectorAll('.draft-slash-item');
    items.forEach((el, i) => {
        if (i === slashSelectedIdx) el.classList.add('selected');
        else el.classList.remove('selected');
    });
}

function slashHighlight(idx) {
    slashSelectedIdx = idx;
    _updateSlashSelection();
}

function slashExecute(idx) {
    const selected = slashFilteredCommands[idx];
    hideSlashMenu();
    if (!draftEditor || !selected) return;

    // Delete the "/" and typed characters
    const { from } = draftEditor.state.selection;
    const charsToDelete = 1 + slashQuery.length;
    const textBefore = draftEditor.state.doc.textBetween(Math.max(0, from - charsToDelete), from);
    if (textBefore.startsWith('/')) {
        draftEditor.chain().focus().deleteRange({ from: from - textBefore.length, to: from }).run();
    }

    const command = selected.cmd;
    if (command === 'ai_prompt') {
        openJarvisSlashPrompt();
    } else if (command === 'ledger_table') {
        openDraftLedgerPicker();
    } else if (command === 'brain_query') {
        openBrainSlashQuery();
    } else if (command === 'template_picker') {
        openTemplatePicker();
    } else {
        draftCmd(command);
    }
}

// ── Jarvis AI Slash Command Handlers ───────────────────────────

async function openJarvisSlashPrompt() {
    if (!draftEditor) return;
    const { from } = draftEditor.state.selection;
    const bar = document.getElementById('draft-jarvis-inline-bar');
    const container = document.getElementById('draft-editor-container');
    if (bar && container) {
        try {
            const coords = draftEditor.view.coordsAtPos(from);
            const containerRect = container.getBoundingClientRect();
            bar.style.position = 'absolute';
            bar.style.top = `${Math.max(10, coords.top - containerRect.top + container.scrollTop + 20)}px`;
            bar.style.left = `${Math.max(20, Math.min(coords.left - containerRect.left + container.scrollLeft, containerRect.width - 380))}px`;
            bar.style.display = 'flex';
            const input = document.getElementById('draft-jarvis-custom-prompt') || document.getElementById('draft-jarvis-prompt-input');
            if (input) {
                input.placeholder = "Ask Jarvis what to write at cursor...";
                input.value = '';
                input.focus();
            }
            return;
        } catch (e) {
            // fallback to prompt
        }
    }
    const promptText = prompt("Ask Jarvis AI what to write at cursor (e.g. 'Draft executive summary for Q3 operations'):");
    if (!promptText || !promptText.trim()) return;
    await executeJarvisInlineStream({ action: 'prompt', instruction: promptText.trim(), targetFrom: from, targetTo: from });
}

async function openDraftLedgerPicker() {
    const modal = document.getElementById('draft-ledger-picker-modal');
    const select = document.getElementById('draft-ledger-table-select');
    if (!modal || !select) return;

    try {
        const resp = await fetch(`${window.API_BASE_URL || ''}/api/sovereign/tables`);
        const data = await resp.json();
        const tables = data.tables || [];
        if (tables.length === 0) {
            select.innerHTML = '<option value="">No tables available</option>';
        } else {
            select.innerHTML = '';
            tables.forEach(t => {
                const opt = document.createElement('option');
                opt.value = t.id;
                opt.textContent = `${t.name} (${t.row_count || 0} rows)`;
                select.appendChild(opt);
            });
        }
        modal.style.display = 'flex';
    } catch (e) {
        console.error('Failed to load ledger tables:', e);
        alert('Could not load Sovereign Ledger tables.');
    }
}

function closeDraftLedgerPicker() {
    const modal = document.getElementById('draft-ledger-picker-modal');
    if (modal) modal.style.display = 'none';
}

async function confirmInsertLedgerTable() {
    const select = document.getElementById('draft-ledger-table-select');
    const tableId = select?.value;
    if (!tableId || !draftEditor) {
        closeDraftLedgerPicker();
        return;
    }

    closeDraftLedgerPicker();

    try {
        const resp = await fetch(`${window.API_BASE_URL || ''}/api/sovereign/tables/${tableId}/data`);
        const data = await resp.json();
        const columns = (data.columns || []).map(c => c.name || c);
        const rows = data.data || [];

        if (columns.length === 0) {
            alert('Table has no defined columns.');
            return;
        }

        let tableHtml = '<table><thead><tr>';
        columns.forEach(col => {
            tableHtml += `<th>${col}</th>`;
        });
        tableHtml += '</tr></thead><tbody>';

        // Limit preview rows to 15 to avoid massive DOM
        const displayRows = rows.slice(0, 15);
        displayRows.forEach(row => {
            tableHtml += '<tr>';
            columns.forEach((_, cIdx) => {
                const cellVal = row[cIdx] !== undefined ? row[cIdx] : '';
                tableHtml += `<td>${cellVal}</td>`;
            });
            tableHtml += '</tr>';
        });

        tableHtml += '</tbody></table><p></p>';
        draftEditor.chain().focus().insertContent(tableHtml).run();
    } catch (e) {
        console.error('Failed to insert table data:', e);
        alert('Failed to insert ledger table: ' + e.message);
    }
}

async function openBrainSlashQuery() {
    if (!draftEditor) return;
    const query = prompt("Query Brain 2.0 RAG memory to insert cited research into doc:");
    if (!query || !query.trim()) return;

    try {
        const resp = await fetch(`${window.API_BASE_URL || ''}/api/memory/search`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: query.trim(), limit: 3 })
        });
        const data = await resp.json();
        const results = data.results || [];
        if (results.length === 0) {
            draftEditor.chain().focus().insertContent(`<blockquote><strong>Brain Insight (${query}):</strong> No direct matches found in indexed workspace memory.</blockquote><p></p>`).run();
            return;
        }

        let summaryHtml = `<blockquote><strong>Brain RAG Memory: ${query}</strong><br>`;
        results.forEach((r, idx) => {
            const filename = r.filename || r.source || 'Memory Source';
            const snippet = (r.snippet || r.text || '').substring(0, 280);
            summaryHtml += `<p style="margin: 4px 0;"><em>"${snippet}..."</em> — <strong>[${filename}]</strong></p>`;
        });
        summaryHtml += '</blockquote><p></p>';
        draftEditor.chain().focus().insertContent(summaryHtml).run();
    } catch (err) {
        console.error('Brain search failed:', err);
        alert('Failed to query Brain memory: ' + err.message);
    }
}

function openTemplatePicker() {
    if (!draftEditor) return;
    const choice = prompt("Select Starter Template:\n1: Project Proposal & Strategic Brief\n2: Statement of Work (SOW)\n3: Executive Meeting Minutes & Action Items\n4: Technical Architecture Specification\nEnter 1, 2, 3, or 4:");
    if (!choice) return;

    const DRAFT_TEMPLATES = {
        '1': `<h1>Project Proposal & Strategic Brief</h1><p><strong>Client / Organization:</strong> Enterprise Operations<br><strong>Prepared By:</strong> Finch Sovereign Workspace<br><strong>Date:</strong> ${new Date().toLocaleDateString()}</p><h2>1. Executive Summary & Goals</h2><p>Provide the core business case, problem statement, and proposed outcomes.</p><h2>2. Proposed Solution Architecture</h2><p>Describe technical approach, deliverables, and integration requirements.</p><h2>3. Commercials & Investment Summary</h2><table><thead><tr><th>Work Package</th><th>Description</th><th>Timeline</th><th>Investment</th></tr></thead><tbody><tr><td>Discovery & Architecture</td><td>Requirements, local RAG schema, and data modeling</td><td>2 Weeks</td><td>$15,000</td></tr><tr><td>Core Development & Deployment</td><td>Autonomous agents, ledger views, and API hardening</td><td>4 Weeks</td><td>$35,000</td></tr><tr><td>Enterprise Sign-off & Audit</td><td>Security compliance, air-gapped QA, and launch</td><td>2 Weeks</td><td>$10,000</td></tr></tbody></table><h2>4. Key Deliverables & Acceptance Criteria</h2><ul data-type="taskList"><li data-type="taskItem" data-checked="false">Operational AI workspace with zero cloud dependence</li><li data-type="taskItem" data-checked="false">Full audit logs and encrypted local backup pipelines</li></ul>`,
        '2': `<h1>Statement of Work (SOW)</h1><p><strong>Project:</strong> Enterprise Architecture Deployment<br><strong>Date:</strong> ${new Date().toLocaleDateString()}<br><strong>Status:</strong> Draft</p><h2>1. Executive Summary</h2><p>Provide a high-level summary of the mission objectives and deliverables.</p><h2>2. Scope of Deliverables</h2><ul data-type="taskList"><li data-type="taskItem" data-checked="false">System requirements and architecture baseline</li><li data-type="taskItem" data-checked="false">Local infrastructure deployment and hardening</li><li data-type="taskItem" data-checked="false">Quality assurance and security audit verification</li></ul><h2>3. Project Milestone Schedule</h2><table><thead><tr><th>Milestone</th><th>Target Date</th><th>Deliverable</th><th>Owner</th></tr></thead><tbody><tr><td>Phase 1: Architecture</td><td>Week 2</td><td>Architecture Design Doc</td><td>Lead Architect</td></tr><tr><td>Phase 2: Execution</td><td>Week 4</td><td>Deployed Core Stack</td><td>Engineering Team</td></tr><tr><td>Phase 3: Acceptance</td><td>Week 6</td><td>User Sign-off & Audit</td><td>Project Lead</td></tr></tbody></table><h2>4. Terms & Sign-off</h2><p>Authorized Signature: _______________________ Date: ___________</p>`,
        '3': `<h1>Meeting Minutes & Action Items</h1><p><strong>Topic:</strong> Executive Operations Sync<br><strong>Date:</strong> ${new Date().toLocaleDateString()}<br><strong>Attendees:</strong> Leadership Team</p><h2>Agenda</h2><ol><li>Review of operational metrics & KPI telemetry</li><li>Q3 strategy milestones and budget variance</li><li>Identified blockers & key decisions</li></ol><h2>Discussion Points</h2><p>Detailed discussion summary and contextual notes go here.</p><h2>Action Items & Key Tasks</h2><ul data-type="taskList"><li data-type="taskItem" data-checked="false">Review updated budget variance table in Sovereign Ledger</li><li data-type="taskItem" data-checked="false">Finalize security compliance checklist for Q3 deployment</li><li data-type="taskItem" data-checked="false">Publish meeting summary to team repository</li></ul>`,
        '4': `<h1>Technical Architecture Specification</h1><p><strong>System:</strong> Finch Autonomous Agent Engine<br><strong>Author:</strong> Sovereign Architect<br><strong>Version:</strong> 2.0</p><h2>1. Architecture Overview</h2><p>Detailed breakdown of local-first components, memory indexing, and execution loop.</p><h2>2. Data Schema & Persistence</h2><table><thead><tr><th>Entity</th><th>Storage Engine</th><th>Indexing</th><th>Sync Frequency</th></tr></thead><tbody><tr><td>sd_docs</td><td>SQLite (FTS5)</td><td>Parent/Child Chunks</td><td>On-Update Debounced (3s)</td></tr><tr><td>sd_ledger</td><td>SQLite Materialized</td><td>Relational Views</td><td>Immediate Transactional</td></tr><tr><td>sd_vectors</td><td>Nomic Embed Local</td><td>HNSW / Cosine</td><td>Background Watchdog</td></tr></tbody></table><h2>3. Non-Functional Requirements</h2><p>- Latency: Response generation &lt; 100ms.<br>- Availability: 100% offline-capable local operation.<br>- Security: Complete zero-cloud sovereign airgap.</p>`
    };

    const choiceKey = choice.trim().toLowerCase();
    const templateHtml = DRAFT_TEMPLATES[choiceKey] || 
                         (choiceKey.includes('prop') ? DRAFT_TEMPLATES['1'] : 
                         (choiceKey.includes('sow') ? DRAFT_TEMPLATES['2'] : 
                         (choiceKey.includes('meet') || choiceKey.includes('note') ? DRAFT_TEMPLATES['3'] : 
                         (choiceKey.includes('tech') || choiceKey.includes('spec') ? DRAFT_TEMPLATES['4'] : null))));
    if (templateHtml) {
        draftEditor.chain().focus().insertContent(templateHtml).run();
    }
}

// ── Inline Selection Bubble Bar & Jarvis Rewrite ───────────────

function updateDraftSelectionBubble() {
    const bubble = document.getElementById('draft-selection-bubble');
    if (!bubble || !draftEditor) return;

    const { from, to } = draftEditor.state.selection;
    if (from === to || draftCurrentView !== 'editor') {
        bubble.style.display = 'none';
        closeJarvisInlinePrompt();
        return;
    }

    try {
        const coords = draftEditor.view.coordsAtPos(from);
        const container = document.getElementById('draft-editor-container');
        if (!coords || !container) return;

        const containerRect = container.getBoundingClientRect();
        const top = Math.max(10, coords.top - containerRect.top + container.scrollTop - 44);
        const left = Math.max(20, Math.min(coords.left - containerRect.left + container.scrollLeft, containerRect.width - 340));

        bubble.style.position = 'absolute';
        bubble.style.top = `${top}px`;
        bubble.style.left = `${left}px`;
        bubble.style.display = 'flex';
        bubble.classList.add('draft-bubble-menu');
        if (!bubble._preventBlurBound) {
            bubble.addEventListener('mousedown', (e) => e.preventDefault());
            bubble._preventBlurBound = true;
        }
    } catch (e) {
        bubble.style.display = 'none';
    }
}

function toggleJarvisInlinePrompt() {
    const bar = document.getElementById('draft-jarvis-inline-bar');
    const bubble = document.getElementById('draft-selection-bubble');
    if (!bar) return;

    if (bar.style.display === 'none' || !bar.style.display) {
        if (bubble) {
            bar.style.position = 'absolute';
            bar.style.top = `${parseInt(bubble.style.top || '0') + 40}px`;
            bar.style.left = bubble.style.left;
        }
        bar.style.display = 'flex';
        const input = document.getElementById('draft-jarvis-custom-prompt') || document.getElementById('draft-jarvis-prompt-input');
        if (input) {
            input.value = '';
            input.focus();
        }
    } else {
        bar.style.display = 'none';
    }
}

function closeJarvisInlinePrompt() {
    const bar = document.getElementById('draft-jarvis-inline-bar');
    if (bar) bar.style.display = 'none';
}

async function executeJarvisInlineStream({ action = 'rewrite', instruction = '', targetFrom = null, targetTo = null }) {
    if (!draftEditor) return;
    const sel = draftEditor.state.selection;
    const from = (targetFrom !== null) ? targetFrom : sel.from;
    const to = (targetTo !== null) ? targetTo : sel.to;

    if (action === 'rewrite' && from === to) {
        alert('Please highlight text to rewrite with Jarvis.');
        return;
    }

    const fullDocText = draftEditor.getText();
    const selectedText = (from !== to) ? draftEditor.state.doc.textBetween(from, to, ' ') : '';
    const contextBefore = fullDocText.substring(0, from);
    const contextAfter = fullDocText.substring(to);

    closeJarvisInlinePrompt();
    const bubble = document.getElementById('draft-selection-bubble');
    if (bubble) bubble.style.display = 'none';

    setSaveState('saving');
    const indicator = document.getElementById('draft-save-status');
    if (indicator) {
        indicator.className = 'draft-save-indicator saving';
        indicator.innerHTML = '<i class="ph ph-sparkle spinning"></i> Jarvis writing…';
    }

    try {
        const docId = draftActiveDocId || 'temp';
        const resp = await fetch(`${getDraftApiBase()}/${docId}/ai-inline`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action,
                instruction,
                selected_text: selectedText,
                context_before: contextBefore,
                context_after: contextAfter
            })
        });

        if (!resp.ok) {
            throw new Error(`Server returned ${resp.status}`);
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let firstChunk = true;
        let currentPos = from;
        let initialTo = to;
        let accumulatedTokens = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                const trimmed = line.trim();
                if (!trimmed.startsWith('data:')) continue;
                const payloadStr = trimmed.replace(/^data:\s*/, '');
                if (payloadStr === '[DONE]') continue;

                try {
                    const data = JSON.parse(payloadStr);
                    if (data.token) {
                        const token = data.token;
                        accumulatedTokens += token;
                        if (firstChunk) {
                            const tr = draftEditor.state.tr.insertText(token, from, initialTo);
                            draftEditor.view.dispatch(tr);
                            currentPos = from + token.length;
                            firstChunk = false;
                        } else {
                            const tr = draftEditor.state.tr.insertText(token, currentPos, currentPos);
                            draftEditor.view.dispatch(tr);
                            currentPos += token.length;
                        }
                    } else if (data.stage === 'done' && data.was_repaired && data.rephrased_text && !firstChunk) {
                        const tr = draftEditor.state.tr.insertText(data.rephrased_text, from, currentPos);
                        draftEditor.view.dispatch(tr);
                        currentPos = from + data.rephrased_text.length;
                        accumulatedTokens = data.rephrased_text;
                    }
                } catch (pe) {
                    // ignore partial chunk json parse errors
                }
            }
        }

        // Full Rich Parse on Stream End (R2: Streamed AI output is parsed into rich nodes, no raw markdown)
        if (accumulatedTokens && draftEditor) {
            try {
                let html = '';
                if (window.marked && typeof window.marked.parse === 'function') {
                    html = window.marked.parse(accumulatedTokens);
                }
                if (html) {
                    draftEditor.chain()
                        .focus()
                        .deleteRange({ from, to: currentPos })
                        .insertContentAt(from, html)
                        .run();
                }
            } catch (parseErr) {
                console.warn('Jarvis post-stream markdown parse fallback:', parseErr);
            }
        }

        debouncedAutoSave();
        setSaveState('saved');
        if (indicator) {
            indicator.innerHTML = '<i class="ph ph-check-circle"></i> Jarvis Complete';
            indicator.className = 'draft-save-indicator saved';
            setTimeout(() => updateToolbarState(), 2000);
        }
    } catch (err) {
        console.error('Jarvis inline stream failed:', err);
        setSaveState('error');
        alert('Jarvis co-writing failed: ' + err.message);
    }
}

async function executeAuraSelectionRephrase() {
    if (!draftEditor) return;
    const { from, to } = draftEditor.state.selection;
    if (from === to) {
        alert('Please highlight text to rephrase with Aura.');
        return;
    }

    const selectedText = draftEditor.state.doc.textBetween(from, to, ' ');
    const bubble = document.getElementById('draft-selection-bubble');
    if (bubble) bubble.style.display = 'none';

    setSaveState('saving');
    const indicator = document.getElementById('draft-save-status');
    if (indicator) {
        indicator.className = 'draft-save-indicator saving';
        indicator.innerHTML = '<i class="ph ph-sparkle spinning"></i> Aura Rephrasing…';
    }

    try {
        const auraSelect = document.getElementById('draft-aura-select');
        const auraId = (auraSelect && auraSelect.value) || window.auraPortalState?.workbench?.selectedAuraId || '';
        const apiBase = window.API_BASE_URL || '';
        
        const resp = await fetch(`${apiBase}/api/aura/rephrase/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: selectedText,
                aura_id: auraId,
                mode: 'fast',
                strength: 3,
                length: 'same'
            })
        });

        if (!resp.ok) {
            throw new Error(`Server returned ${resp.status}`);
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let firstChunk = true;
        let currentPos = from;
        let initialTo = to;
        let accumulatedTokens = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                const trimmed = line.trim();
                if (!trimmed.startsWith('data:')) continue;
                const payloadStr = trimmed.replace(/^data:\s*/, '');
                if (payloadStr === '[DONE]') continue;

                try {
                    const data = JSON.parse(payloadStr);
                    if (data.token) {
                        const token = data.token;
                        accumulatedTokens += token;
                        if (firstChunk) {
                            const tr = draftEditor.state.tr.insertText(token, from, initialTo);
                            draftEditor.view.dispatch(tr);
                            currentPos = from + token.length;
                            firstChunk = false;
                        } else {
                            const tr = draftEditor.state.tr.insertText(token, currentPos, currentPos);
                            draftEditor.view.dispatch(tr);
                            currentPos += token.length;
                        }
                    } else if (data.stage === 'done' && data.was_repaired && data.rephrased_text && !firstChunk) {
                        const tr = draftEditor.state.tr.insertText(data.rephrased_text, from, currentPos);
                        draftEditor.view.dispatch(tr);
                        currentPos = from + data.rephrased_text.length;
                        accumulatedTokens = data.rephrased_text;
                    }
                } catch (pe) {
                    // ignore partial chunk json parse errors
                }
            }
        }

        debouncedAutoSave();
        setSaveState('saved');
        if (indicator) {
            indicator.innerHTML = '<i class="ph ph-check-circle"></i> Aura Rephrase Complete';
            indicator.className = 'draft-save-indicator saved';
            setTimeout(() => updateToolbarState(), 2000);
        }
    } catch (err) {
        console.error('Aura selection rephrase failed:', err);
        setSaveState('error');
        alert('Aura rephrase failed: ' + err.message);
    }
}
window.executeAuraSelectionRephrase = executeAuraSelectionRephrase;

async function executeJarvisQuickRewrite(instruction) {
    const promptMap = {
        'concise': 'Make concise, crisp, and direct while preserving meaning.',
        'formal': 'Rewrite in an executive, formal, and authoritative business tone.',
        'expand': 'Expand with concrete metrics, operational depth, and supporting detail.'
    };
    await executeJarvisInlineStream({ action: 'rewrite', instruction: promptMap[instruction] || instruction });
}

async function executeJarvisCustomRewrite() {
    const input = document.getElementById('draft-jarvis-custom-prompt') || document.getElementById('draft-jarvis-prompt-input');
    const val = input?.value?.trim();
    if (!val) return;
    input.value = '';
    const sel = draftEditor ? draftEditor.state.selection : null;
    if (sel && sel.from === sel.to) {
        await executeJarvisInlineStream({ action: 'prompt', instruction: val, targetFrom: sel.from, targetTo: sel.to });
    } else {
        await executeJarvisInlineStream({ action: 'rewrite', instruction: val });
    }
}

async function jarvisContinueWriting() {
    if (!draftEditor) return;
    const { to } = draftEditor.state.selection;
    await executeJarvisInlineStream({ action: 'continue', targetFrom: to, targetTo: to });
}

// ── Auto-Save ──────────────────────────────────────────────
function setupDraftAutoSave() {
    // Title debounce
    const titleInput = document.getElementById('draft-title-input');
    if (titleInput) {
        titleInput.oninput = () => debouncedAutoSave();
    }
}

function debouncedAutoSave() {
    if (draftAutoSaveTimer) clearTimeout(draftAutoSaveTimer);
    setSaveState('typing');
    draftAutoSaveTimer = setTimeout(() => saveDraft(), 3000);
}

async function saveDraft() {
    if (!draftActiveDocId || !draftEditor || draftIsSaving) return;

    draftIsSaving = true;
    setSaveState('saving');

    const titleInput = document.getElementById('draft-title-input');
    const title = titleInput ? titleInput.value.trim() : null;
    const content_json = draftEditor.getJSON();

    try {
        await fetch(`${getDraftApiBase()}/${draftActiveDocId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title: title || undefined,
                content_json: content_json
            })
        });
        setSaveState('saved');
    } catch (e) {
        console.error('Auto-save failed:', e);
        setSaveState('error');
    } finally {
        draftIsSaving = false;
        if (pendingDraftBackgroundUpdates.length > 0) {
            const nextDocId = pendingDraftBackgroundUpdates.shift();
            setTimeout(() => window.onDraftBackgroundUpdate(nextDocId), 100);
        }
    }
}

function setSaveState(state) {
    const indicator = document.getElementById('draft-save-status');
    if (!indicator) return;
    switch (state) {
        case 'typing':
            indicator.className = 'draft-save-indicator';
            indicator.innerHTML = '';
            break;
        case 'saving':
            indicator.className = 'draft-save-indicator saving';
            indicator.innerHTML = '<i class="ph ph-spinner-gap spinning"></i> Saving…';
            break;
        case 'saved':
            indicator.className = 'draft-save-indicator saved';
            indicator.innerHTML = '<i class="ph ph-check"></i> Saved';
            break;
        case 'error':
            indicator.className = 'draft-save-indicator';
            indicator.innerHTML = '<i class="ph ph-warning" style="color:var(--color-error)"></i> Save failed';
            break;
    }
}

// ── Aura Selector ──────────────────────────────────────────
async function loadDraftAuras(activeAuraId) {
    const select = document.getElementById('draft-aura-select');
    if (!select) return;

    try {
        const apiBase = window.API_BASE_URL || '';
        const resp = await fetch(`${apiBase}/api/aura/list`);
        const data = await resp.json();
        draftAuras = data.auras || [];

        let html = '<option value="">No Aura</option>';
        draftAuras.forEach(a => {
            const sel = a.aura_id === activeAuraId ? 'selected' : '';
            html += `<option value="${a.aura_id}" ${sel}>${a.aura_name || 'Unnamed'}</option>`;
        });
        select.innerHTML = html;
    } catch (e) {
        console.error('Failed to load auras:', e);
    }
}

function onDraftAuraChange() {
    if (!draftActiveDocId) return;
    const select = document.getElementById('draft-aura-select');
    const auraId = select ? select.value : null;

    fetch(`${getDraftApiBase()}/${draftActiveDocId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ aura_id: auraId || null })
    }).catch(e => console.error('Failed to update aura:', e));
}

// ── Export (Backend Markdown) ──────────────────────────────
async function exportDraftBackend(format) {
    if (!draftActiveDocId) return;

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/export`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ format: format || 'markdown' })
        });
        const data = await resp.json();

        if (data.content) {
            triggerFileDownload(data.content, `${data.title || 'document'}.md`, 'text/markdown');
            showExportIndicator('Markdown (.md)');
        }
    } catch (e) {
        console.error('Export failed:', e);
    }
}

// ── Sync to Brain ──────────────────────────────────────────
async function syncDraftToBrain() {
    if (!draftActiveDocId) return;

    const btn = document.getElementById('draft-sync-btn');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="ph ph-spinner-gap spinning"></i>';
    }

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/sync-to-brain`, { method: 'POST' });
        const data = await resp.json();
        if (data.status === 'success' && data.indexed) {
            if (btn) btn.innerHTML = '<i class="ph ph-check"></i>';
            setTimeout(() => {
                if (btn) { btn.innerHTML = '<i class="ph ph-brain"></i>'; btn.disabled = false; }
            }, 2000);
        } else {
            throw new Error('Sync failed');
        }
    } catch (e) {
        console.error('Brain sync failed:', e);
        if (btn) { btn.innerHTML = '<i class="ph ph-warning"></i>'; btn.disabled = false; }
    }
}

// ── Zen Mode ───────────────────────────────────────────────
function toggleDraftZen() {
    draftZenMode = !draftZenMode;
    document.body.classList.toggle('draft-zen-mode', draftZenMode);
    const btn = document.getElementById('draft-zen-btn');
    if (btn) {
        if (draftZenMode) btn.classList.add('is-active');
        else btn.classList.remove('is-active');
    }
}

// ── Draft Agent Modal ──────────────────────────────────────
window.openDraftAgentModal = async function() {
    const modal = document.getElementById('draft-agent-modal');
    if (!modal) return;
    
    // Refresh docs if needed
    try {
        if (draftDocs.length === 0) {
            await loadDraftDocs();
        }
    } catch (err) {
        console.warn("Failed to refresh drafts for Draft Agent:", err);
    }
    
    const select = document.getElementById('draft-agent-doc-select');
    if (select) {
        if (!draftDocs || draftDocs.length === 0) {
            select.innerHTML = '<option value="">No Drafts Available</option>';
        } else {
            select.innerHTML = '';
            draftDocs.forEach(doc => {
                const updated = doc.updated_at ? new Date(doc.updated_at + 'Z').toLocaleDateString() : '';
                const opt = document.createElement('option');
                opt.value = doc.id;
                opt.textContent = `${doc.title || 'Untitled'} (${updated})`;
                select.appendChild(opt);
            });
        }
    }
    
    modal.classList.add('visible');
    modal.style.display = 'flex';
};

window.closeDraftAgentModal = function() {
    const modal = document.getElementById('draft-agent-modal');
    if (modal) {
        modal.classList.remove('visible');
        modal.style.display = 'none';
    }
};

window.confirmDraftAgentAction = async function(action) {
    const select = document.getElementById('draft-agent-doc-select');
    const docId = select?.value;
    
    if (!docId) {
        alert("Please select a draft document first.");
        return;
    }
    
    window.closeDraftAgentModal();
    
    const doc = draftDocs.find(d => d.id === docId);
    
    if (action === 'insert') {
        try {
            // Need to fetch full doc to get content
            const resp = await fetch(`${getDraftApiBase()}/${docId}`);
            const data = await resp.json();
            
            // Extract text from TipTap JSON
            let textContent = '';
            if (data.doc && data.doc.content_json) {
                const extractText = (node) => {
                    if (node.type === 'text') return node.text;
                    if (node.type === 'paragraph' || node.type === 'heading') {
                        return (node.content || []).map(extractText).join('') + '\n\n';
                    }
                    if (node.content) return node.content.map(extractText).join('');
                    return '';
                };
                textContent = extractText(data.doc.content_json).trim();
            }
            
            if (textContent && window.appendMessage) {
                // Insert as User message
                window.appendMessage('User', textContent);
                
                // Persist it
                if (window.API_BASE_URL) {
                    if (!window.currentSessionId) {
                        const createRes = await fetch(`${window.API_BASE_URL}/api/chats`, { method: 'POST' });
                        const createData = await createRes.json();
                        if (createData.status === 'success') {
                            window.currentSessionId = createData.chat.id;
                        }
                    }
                    if (window.currentSessionId) {
                        await fetch(`${window.API_BASE_URL}/api/chats/${window.currentSessionId}/messages`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ role: 'user', content: textContent })
                        });
                    }
                }
            } else {
                alert("Document is empty or could not be read.");
            }
        } catch (e) {
            console.error("Failed to insert draft:", e);
        }
    } else if (action === 'update') {
        window.draftAgentEnabled = true;
        window.draftAgentDocId = docId;
        
        if (window.appendMessage) {
            window.appendMessage('Agent', `I have access to your Draft: **${doc?.title || 'Untitled'}**. How would you like me to update it?`);
        }
        
        const chatInput = document.getElementById('action-input');
        if (chatInput) {
            chatInput.focus();
        }
    }
};

// ── Navigation ─────────────────────────────────────────────
function showDraftView(view) {
    const filesView = document.getElementById('draft-files-view');
    const editorView = document.getElementById('draft-editor-view');
    if (filesView) filesView.style.display = view === 'files' ? 'flex' : 'none';
    if (editorView) editorView.style.display = view === 'editor' ? 'flex' : 'none';
}

function backToDraftFiles() {
    // Force save before leaving
    if (draftEditor && draftActiveDocId) {
        try {
            saveDraft();
        } catch (e) {
            console.warn('saveDraft on exit failed:', e);
        }
    }
    destroyDraftEditor();
    draftActiveDocId = null;
    draftCurrentView = 'files';

    // Exit zen mode if active
    if (draftZenMode) toggleDraftZen();

    showDraftView('files');
    loadDraftDocs();
}
window.backToDraftFiles = backToDraftFiles;

document.addEventListener('click', (e) => {
    if (e.target.closest('#draft-back-btn')) {
        e.preventDefault();
        backToDraftFiles();
    }
});

// ── Background Updates Queue & Hook ──────────────────────────
let pendingDraftBackgroundUpdates = [];

window.onDraftBackgroundUpdate = async (docId, mode = "append") => {
    if (draftActiveDocId === docId && draftEditor) {
        if (draftIsSaving) {
            console.log('Background update queued - user is currently saving');
            if (!pendingDraftBackgroundUpdates.includes(docId)) {
                pendingDraftBackgroundUpdates.push(docId);
            }
            return;
        }
        try {
            console.log(`Draft Agent update detected for ${docId} (mode=${mode}), refreshing editor...`);
            const resp = await fetch(`${getDraftApiBase()}/${docId}`);
            const data = await resp.json();
            if (data.doc && data.doc.content_json) {
                // Update editor content without triggering another save
                draftEditor.commands.setContent(data.doc.content_json, false);
                
                // Briefly show saved status
                const indicator = document.getElementById('draft-save-status');
                if (indicator) {
                    indicator.innerHTML = '<i class="ph ph-sparkle"></i> Agent Updated';
                    indicator.classList.add('saved');
                    setTimeout(() => setSaveState('saved'), 3000);
                }
            }
        } catch (e) {
            console.error('Failed to refresh doc after background update:', e);
        }
    }
};

// ── Word/Docs Multi-Page Pagination System ──────────────────────────────
const DRAFT_PAGE_HEIGHT = 1056; // Standard US Letter paper height @ 96 DPI (11 in)
const DRAFT_PAGE_GAP = 32;      // Workspace canvas gap between paper sheets
const DRAFT_PAGE_PADDING_TOP = 72;   // Top margin on each paper page
const DRAFT_PAGE_PADDING_BOTTOM = 116; // Bottom margin on each paper page (clears footer area)
const DRAFT_PRINTABLE_HEIGHT = DRAFT_PAGE_HEIGHT - DRAFT_PAGE_PADDING_TOP - DRAFT_PAGE_PADDING_BOTTOM; // 868px
const DRAFT_PAGE_STRIDE = DRAFT_PAGE_HEIGHT + DRAFT_PAGE_GAP; // 1088px

function updateDraftActivePage() {
    if (!draftEditor) return;
    const editorEl = document.getElementById('draft-tiptap-editor');
    if (!editorEl) return;
    const proseEl = editorEl.querySelector('.ProseMirror');
    if (!proseEl) return;

    const bgContainer = document.getElementById('draft-pages-background');
    const totalPages = bgContainer ? parseInt(bgContainer.dataset.pagesCount || '1', 10) : 1;

    const activePage = getActiveDraftPage(proseEl, totalPages);
    const pageBadge = document.getElementById('draft-page-indicator');
    if (pageBadge) {
        pageBadge.textContent = `Page ${activePage} of ${totalPages}`;
    }
}

function updateDraftPagination() {
    if (!draftEditor) return;
    const editorEl = document.getElementById('draft-tiptap-editor');
    if (!editorEl) return;

    const proseEl = editorEl.querySelector('.ProseMirror');
    if (!proseEl) return;

    // 1. Adjust element top margins across forbidden page break zones
    adjustDraftElementsAcrossPages(proseEl);

    // 2. Compute total pages from adjusted scrollHeight
    const docHeight = Math.max(DRAFT_PAGE_HEIGHT, proseEl.scrollHeight);
    const totalPages = docHeight <= DRAFT_PAGE_HEIGHT
        ? 1
        : 1 + Math.ceil((docHeight - DRAFT_PAGE_HEIGHT) / DRAFT_PAGE_STRIDE);

    // 3. Render paper background sheets
    renderDraftPageSheets(totalPages);

    // 4. Determine Active Page and Telemetry
    updateDraftActivePage();

    const text = draftEditor.getText();
    const words = text.trim() ? text.trim().split(/\s+/).filter(Boolean).length : 0;
    const chars = text.length;

    const wordsInd = document.getElementById('draft-words-indicator');
    if (wordsInd) {
        wordsInd.textContent = `${words.toLocaleString()} words`;
    }

    const charsInd = document.getElementById('draft-chars-indicator');
    if (charsInd) {
        charsInd.textContent = `${chars.toLocaleString()} chars`;
    }

    const readTimeInd = document.getElementById('draft-readtime-indicator');
    if (readTimeInd) {
        const readMins = Math.max(1, Math.ceil(words / 200));
        readTimeInd.textContent = `${readMins} min read`;
    }
}

function renderDraftPageSheets(totalPages) {
    let bgContainer = document.getElementById('draft-pages-background');
    if (!bgContainer) {
        bgContainer = document.createElement('div');
        bgContainer.id = 'draft-pages-background';
        bgContainer.className = 'draft-pages-background';
        const wrapper = document.getElementById('draft-pages-wrapper');
        if (wrapper) {
            wrapper.insertBefore(bgContainer, wrapper.firstChild);
        }
    }

    const pages = Math.max(1, totalPages || 1);
    const existingSheets = bgContainer.querySelectorAll('.draft-page-sheet').length;
    if (bgContainer.dataset.pagesCount === String(pages) && existingSheets === pages) {
        return;
    }

    bgContainer.dataset.pagesCount = String(pages);

    let html = '';
    for (let i = 1; i <= pages; i++) {
        // P9: Watermark completely removed
        html += `
        <div class="draft-page-sheet" id="draft-page-sheet-${i}">
            <div class="draft-page-footer-label">Page ${i} of ${pages}</div>
        </div>`;
    }
    bgContainer.innerHTML = html;
}

// Reentrancy guard – prevents recursive calls from layout changes
let _draftPaginationRunning = false;

function adjustDraftElementsAcrossPages(proseEl) {
    if (_draftPaginationRunning) return;
    _draftPaginationRunning = true;

    try {
        // ── PHASE 1: Reset ALL inline shifts ────────────────────────
        const allShiftable = Array.from(proseEl.querySelectorAll('*'));
        allShiftable.forEach(el => {
            if (el.style.marginTop) el.style.marginTop = '';
            if (el.style.paddingTop && el.dataset.pageShift) {
                el.style.paddingTop = '';
                delete el.dataset.pageShift;
            }
        });
        void proseEl.offsetHeight;

        // ── PHASE 2: Process all direct children of ProseMirror ─────
        // These are the top-level blocks: <p>, <h1>, <h2>, <h3>,
        // <ul>, <ol>, <blockquote>, <pre>, <table>, <hr>, <img>, etc.
        const topLevelBlocks = Array.from(proseEl.children);

        for (let i = 0; i < topLevelBlocks.length; i++) {
            const block = topLevelBlocks[i];
            if (block.classList.contains('is-editor-empty')) continue;

            const proseRect = proseEl.getBoundingClientRect();
            const blockRect = block.getBoundingClientRect();
            const blockTop = blockRect.top - proseRect.top;
            const blockHeight = block.offsetHeight;
            if (blockHeight === 0) continue;

            const isHR = block.tagName === 'HR';
            const isHeading = /^H[1-3]$/.test(block.tagName);
            const isList = block.tagName === 'UL' || block.tagName === 'OL';
            const isTable = block.tagName === 'TABLE';
            const isImage = block.tagName === 'IMG' || block.querySelector('img') !== null;
            const isBlockquote = block.tagName === 'BLOCKQUOTE';

            const pageIdx = Math.floor(Math.max(0, blockTop) / DRAFT_PAGE_STRIDE);
            const pagePrintableStart = pageIdx * DRAFT_PAGE_STRIDE + DRAFT_PAGE_PADDING_TOP;
            const pagePrintableEnd = pageIdx * DRAFT_PAGE_STRIDE + (DRAFT_PAGE_HEIGHT - DRAFT_PAGE_PADDING_BOTTOM);

            // For headings, factor in the next block so we don't orphan them
            let effectiveHeight = blockHeight;
            if (isHeading && i < topLevelBlocks.length - 1) {
                effectiveHeight += Math.min(topLevelBlocks[i + 1].offsetHeight, 80);
            }

            const inTopMargin = (pageIdx > 0) && (blockTop < pagePrintableStart);
            const breachesBottom = (blockTop + effectiveHeight) > pagePrintableEnd;

            // R8: Tables, images, blockquotes never split mid-element
            const mustMoveWhole = isTable || isImage || isBlockquote || isHeading;
            const blockFitsOnOnePage = blockHeight <= (DRAFT_PRINTABLE_HEIGHT);
            
            if (isHR) {
                // Page Break (<hr>) explicitly forces a new page start
                const isPageOneStart = (pageIdx === 0) && (Math.abs(blockTop - DRAFT_PAGE_PADDING_TOP) < 4);
                const targetPageIdx = isPageOneStart ? 0 : (pageIdx + 1);
                const targetStart = targetPageIdx * DRAFT_PAGE_STRIDE + DRAFT_PAGE_PADDING_TOP;
                const extraMargin = targetStart - blockTop;

                if (extraMargin > 0) {
                    block.style.marginTop = `${extraMargin}px`;
                    void proseEl.offsetHeight;
                }
            }
            else if (inTopMargin || (breachesBottom && (blockFitsOnOnePage || mustMoveWhole || !isList))) {
                const targetPageIdx = inTopMargin ? pageIdx : (pageIdx + 1);
                const targetStart = targetPageIdx * DRAFT_PAGE_STRIDE + DRAFT_PAGE_PADDING_TOP;
                const extraMargin = targetStart - blockTop;

                if (extraMargin > 0) {
                    block.style.marginTop = `${extraMargin}px`;
                    void proseEl.offsetHeight;
                }
            }
            // If it's a list that spans multiple pages, handle its <li> items
            else if (isList && breachesBottom) {
                _adjustListItemsAcrossPages(proseEl, block);
            }
        }
    } finally {
        _draftPaginationRunning = false;
    }
}

// ── Overflow More Menu & Legacy Format Fix Actions (R5, R15) ────────
window.toggleDraftMoreMenu = function(event) {
    if (event) event.stopPropagation();
    const menu = document.getElementById('draft-more-menu');
    const btn = document.getElementById('draft-more-btn');
    if (!menu || !btn) return;

    // Move menu to document.body so no parent container's overflow or stacking context can clip it!
    if (menu.parentElement !== document.body) {
        document.body.appendChild(menu);
    }

    const isOpen = menu.classList.toggle('open');
    btn.setAttribute('aria-expanded', String(isOpen));

    if (isOpen) {
        const rect = btn.getBoundingClientRect();
        menu.style.position = 'fixed';
        menu.style.top = `${rect.bottom + 6}px`;
        menu.style.right = `${Math.max(12, window.innerWidth - rect.right)}px`;
        menu.style.left = 'auto';
        menu.style.zIndex = '999999';
        menu.style.display = 'flex';
    } else {
        menu.style.display = 'none';
    }
};

window.closeDraftMoreMenu = function() {
    const menu = document.getElementById('draft-more-menu');
    const btn = document.getElementById('draft-more-btn');
    if (menu && menu.classList.contains('open')) {
        menu.classList.remove('open');
        menu.style.display = 'none';
        if (btn) btn.setAttribute('aria-expanded', 'false');
    }
};

document.addEventListener('click', (e) => {
    const menu = document.getElementById('draft-more-menu');
    const btn = document.getElementById('draft-more-btn');
    if (menu && menu.classList.contains('open')) {
        if (!menu.contains(e.target) && e.target !== btn && !btn.contains(e.target)) {
            window.closeDraftMoreMenu();
        }
    }
});

window.addEventListener('resize', () => window.closeDraftMoreMenu());

window.fixDraftFormatting = async function() {
    if (!draftActiveDocId) return;
    const menu = document.getElementById('draft-more-menu');
    if (menu) menu.classList.remove('open');

    const confirmed = confirm("Run 'Fix Formatting' on this document? A version snapshot will be saved first.");
    if (!confirmed) return;

    setSaveState('saving');
    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/fix-formatting`, {
            method: 'POST'
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        if (data.doc && data.doc.content_json && draftEditor) {
            draftEditor.commands.setContent(data.doc.content_json, false);
            setSaveState('saved');
            alert('Document formatting restored with clean typography and rich structure.');
        }
    } catch (e) {
        console.error('Failed to fix formatting:', e);
        setSaveState('error');
        alert('Could not fix formatting: ' + e.message);
    }
};

/**
 * For a <ul>/<ol> that spans a page boundary, iterate its <li> children
 * and push any that land in forbidden zones onto the next page.
 * Uses paddingTop (not marginTop) to avoid CSS margin-collapsing issues.
 */
function _adjustListItemsAcrossPages(proseEl, listEl) {
    const items = Array.from(listEl.children).filter(c => c.tagName === 'LI');

    for (let j = 0; j < items.length; j++) {
        const li = items[j];
        const proseRect = proseEl.getBoundingClientRect();
        const liRect = li.getBoundingClientRect();
        const liTop = liRect.top - proseRect.top;
        const liHeight = li.offsetHeight;
        if (liHeight === 0) continue;

        const pageIdx = Math.floor(Math.max(0, liTop) / DRAFT_PAGE_STRIDE);
        const pagePrintableStart = pageIdx * DRAFT_PAGE_STRIDE + DRAFT_PAGE_PADDING_TOP;
        const pagePrintableEnd = pageIdx * DRAFT_PAGE_STRIDE + (DRAFT_PAGE_HEIGHT - DRAFT_PAGE_PADDING_BOTTOM);

        const inTopMargin = (pageIdx > 0) && (liTop < pagePrintableStart);
        const breachesBottom = (liTop + liHeight) > pagePrintableEnd;

        if (inTopMargin || breachesBottom) {
            const targetPageIdx = inTopMargin ? pageIdx : (pageIdx + 1);
            const targetStart = targetPageIdx * DRAFT_PAGE_STRIDE + DRAFT_PAGE_PADDING_TOP;
            const shift = targetStart - liTop;

            if (shift > 0) {
                // Use paddingTop — it doesn't collapse with sibling margins
                li.style.paddingTop = `${shift}px`;
                li.dataset.pageShift = '1';
                void proseEl.offsetHeight;
            }
        }
    }
}

function getActiveDraftPage(proseEl, totalPages) {
    const container = document.getElementById('draft-editor-container');
    if (!container) return 1;

    const scrollTop = container.scrollTop;
    const activePage = Math.min(totalPages, Math.max(1, Math.floor((scrollTop + DRAFT_PAGE_HEIGHT / 2) / DRAFT_PAGE_STRIDE) + 1));
    return activePage;
}

function scrollToPrevDraftPage() {
    const container = document.getElementById('draft-editor-container');
    if (!container) return;

    const proseEl = document.querySelector('#draft-tiptap-editor .ProseMirror');
    const bgContainer = document.getElementById('draft-pages-background');
    const totalPages = bgContainer ? parseInt(bgContainer.dataset.pagesCount || '1', 10) : 1;
    const curPage = getActiveDraftPage(proseEl, totalPages);

    if (curPage > 1) {
        const targetScroll = (curPage - 2) * DRAFT_PAGE_STRIDE;
        container.scrollTo({ top: targetScroll, behavior: 'smooth' });
    }
}

function scrollToNextDraftPage() {
    const container = document.getElementById('draft-editor-container');
    if (!container) return;

    const proseEl = document.querySelector('#draft-tiptap-editor .ProseMirror');
    const bgContainer = document.getElementById('draft-pages-background');
    const totalPages = bgContainer ? parseInt(bgContainer.dataset.pagesCount || '1', 10) : 1;
    const curPage = getActiveDraftPage(proseEl, totalPages);

    if (curPage < totalPages) {
        const targetScroll = curPage * DRAFT_PAGE_STRIDE;
        container.scrollTo({ top: targetScroll, behavior: 'smooth' });
    }
}
window.scrollToPrevDraftPage = scrollToPrevDraftPage;
window.scrollToNextDraftPage = scrollToNextDraftPage;
window.updateDraftPagination = updateDraftPagination;

// ── Reading Time Calculation & Telemetry Update ───────────────
const originalUpdateDraftPagination = updateDraftPagination;
updateDraftPagination = function() {
    originalUpdateDraftPagination();
    if (!draftEditor) return;
    const text = draftEditor.getText();
    const words = text.trim() ? text.trim().split(/\s+/).length : 0;
    const readTimeMin = Math.max(1, Math.ceil(words / 200));
    const readTimeInd = document.getElementById('draft-readtime-indicator');
    if (readTimeInd) {
        readTimeInd.textContent = `${readTimeMin} min read`;
    }
    updateDraftOutlineTree();
};

// ── Find & Replace Engine ──────────────────────────────────────
let draftFindMatches = [];
let draftFindIndex = -1;

function toggleDraftFindReplace() {
    const bar = document.getElementById('draft-find-replace-bar');
    if (!bar) return;
    if (bar.style.display === 'none' || !bar.style.display) {
        bar.style.display = 'flex';
        const input = document.getElementById('draft-find-input');
        if (input) input.focus();
    } else {
        bar.style.display = 'none';
        draftFindMatches = [];
        draftFindIndex = -1;
    }
}

function getDraftFindMatches(query) {
    if (!draftEditor || !query) return [];
    const matches = [];
    const lowerQuery = query.toLowerCase();
    const qLen = query.length;

    draftEditor.state.doc.descendants((node, pos) => {
        if (node.isText && node.text) {
            const text = node.text.toLowerCase();
            let idx = text.indexOf(lowerQuery);
            while (idx !== -1) {
                matches.push({
                    from: pos + idx,
                    to: pos + idx + qLen,
                    text: node.text.substring(idx, idx + qLen)
                });
                idx = text.indexOf(lowerQuery, idx + 1);
            }
        }
    });
    return matches;
}

function highlightAndScrollMatch(match) {
    if (!draftEditor || !match) return;
    try {
        draftEditor.chain().focus().setTextSelection({ from: match.from, to: match.to }).run();
        const coords = draftEditor.view.coordsAtPos(match.from);
        const container = document.getElementById('draft-editor-container');
        if (container && coords) {
            const rect = container.getBoundingClientRect();
            const scrollTarget = container.scrollTop + (coords.top - rect.top) - 160;
            container.scrollTo({ top: Math.max(0, scrollTarget), behavior: 'smooth' });
        }
    } catch (e) {
        console.error('Failed to focus match:', e);
    }
}

function executeDraftFindNext() {
    if (!draftEditor) return;
    const query = document.getElementById('draft-find-input')?.value || '';
    const countEl = document.getElementById('draft-find-count');
    if (!query) {
        draftFindMatches = [];
        draftFindIndex = -1;
        if (countEl) countEl.textContent = '0 of 0';
        return;
    }

    draftFindMatches = getDraftFindMatches(query);

    if (draftFindMatches.length === 0) {
        draftFindIndex = -1;
        if (countEl) countEl.textContent = '0 of 0';
        return;
    }

    draftFindIndex = (draftFindIndex + 1) % draftFindMatches.length;
    if (countEl) countEl.textContent = `${draftFindIndex + 1} of ${draftFindMatches.length}`;
    highlightAndScrollMatch(draftFindMatches[draftFindIndex]);
}

function executeDraftFindPrev() {
    if (!draftEditor) return;
    const query = document.getElementById('draft-find-input')?.value || '';
    const countEl = document.getElementById('draft-find-count');
    if (!query) return;

    draftFindMatches = getDraftFindMatches(query);
    if (draftFindMatches.length === 0) {
        draftFindIndex = -1;
        if (countEl) countEl.textContent = '0 of 0';
        return;
    }

    draftFindIndex = (draftFindIndex - 1 + draftFindMatches.length) % draftFindMatches.length;
    if (countEl) countEl.textContent = `${draftFindIndex + 1} of ${draftFindMatches.length}`;
    highlightAndScrollMatch(draftFindMatches[draftFindIndex]);
}

function executeDraftReplaceNext() {
    if (!draftEditor) return;
    const findStr = document.getElementById('draft-find-input')?.value || '';
    const replaceStr = document.getElementById('draft-replace-input')?.value || '';
    if (!findStr) return;

    const matches = getDraftFindMatches(findStr);
    if (matches.length === 0) return;

    const targetIdx = (draftFindIndex >= 0 && draftFindIndex < matches.length) ? draftFindIndex : 0;
    const m = matches[targetIdx];

    // Native ProseMirror Transaction replaces only text nodes, never HTML tags
    const tr = draftEditor.state.tr.insertText(replaceStr, m.from, m.to);
    draftEditor.view.dispatch(tr);

    draftFindMatches = getDraftFindMatches(findStr);
    if (draftFindMatches.length > 0) {
        draftFindIndex = targetIdx % draftFindMatches.length;
        const countEl = document.getElementById('draft-find-count');
        if (countEl) countEl.textContent = `${draftFindIndex + 1} of ${draftFindMatches.length}`;
        highlightAndScrollMatch(draftFindMatches[draftFindIndex]);
    } else {
        draftFindIndex = -1;
        const countEl = document.getElementById('draft-find-count');
        if (countEl) countEl.textContent = '0 of 0';
    }
}

function executeDraftReplaceAll() {
    if (!draftEditor) return;
    const findStr = document.getElementById('draft-find-input')?.value || '';
    const replaceStr = document.getElementById('draft-replace-input')?.value || '';
    if (!findStr) return;

    const matches = getDraftFindMatches(findStr);
    if (matches.length === 0) {
        const countEl = document.getElementById('draft-find-count');
        if (countEl) countEl.textContent = '0 replaced';
        return;
    }

    // Replace backwards to prevent offset desynchronization
    let tr = draftEditor.state.tr;
    for (let i = matches.length - 1; i >= 0; i--) {
        const m = matches[i];
        tr = tr.insertText(replaceStr, m.from, m.to);
    }
    draftEditor.view.dispatch(tr);

    const countEl = document.getElementById('draft-find-count');
    if (countEl) countEl.textContent = `Replaced ${matches.length}`;
    draftFindMatches = [];
    draftFindIndex = -1;
}

// ── Document Outline Navigation Drawer ─────────────────────────
function toggleDraftOutlineDrawer() {
    const drawer = document.getElementById('draft-outline-drawer');
    if (!drawer) return;
    drawer.style.display = (drawer.style.display === 'none') ? 'flex' : 'none';
    if (drawer.style.display === 'flex') updateDraftOutlineTree();
}

function updateDraftOutlineTree() {
    const tree = document.getElementById('draft-outline-tree');
    if (!tree || !draftEditor) return;

    const headings = [];
    draftEditor.state.doc.descendants((node, pos) => {
        if (node.type.name === 'heading') {
            headings.push({ level: node.attrs.level, text: node.textContent, pos });
        }
    });

    if (headings.length === 0) {
        tree.innerHTML = '<div class="draft-outline-empty">No headings found</div>';
        return;
    }

    tree.innerHTML = headings.map(h => `
        <div class="draft-outline-item h${h.level}" onclick="jumpToDraftPos(${h.pos})">
            ${h.text || 'Untitled Heading'}
        </div>
    `).join('');
}

function jumpToDraftPos(pos) {
    if (!draftEditor) return;
    draftEditor.chain().focus().setTextSelection(pos).run();
}

// ── Comments & Discussion System ──────────────────────────────
let draftComments = [];

function toggleDraftCommentsDrawer() {
    const drawer = document.getElementById('draft-comments-drawer');
    if (!drawer) return;
    drawer.style.display = (drawer.style.display === 'none') ? 'flex' : 'none';
    if (drawer.style.display === 'flex' && draftActiveDocId) {
        loadDraftComments(draftActiveDocId);
    }
}

async function loadDraftComments(docId) {
    if (!docId) return;
    try {
        const resp = await fetch(`${getDraftApiBase()}/${docId}/comments`);
        const data = await resp.json();
        if (data.status === 'success') {
            draftComments = data.comments || [];
            renderDraftComments();
        }
    } catch (e) {
        console.error('Failed to load comments:', e);
    }
}

async function addDraftCommentFromInput() {
    const input = document.getElementById('draft-new-comment-input');
    if (!input || !input.value.trim() || !draftEditor || !draftActiveDocId) return;

    const { from, to } = draftEditor.state.selection;
    const selectedText = draftEditor.state.doc.textBetween(from, to, ' ') || 'Document note';
    const commentText = input.value.trim();

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/comments`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                comment_text: commentText,
                quote_text: selectedText,
                author: 'You'
            })
        });
        const data = await resp.json();
        if (data.status === 'success' && data.comment) {
            draftComments.unshift(data.comment);
            input.value = '';
            renderDraftComments();
        }
    } catch (e) {
        console.error('Failed to post comment:', e);
    }
}

async function resolveDraftComment(commentId, isResolved) {
    if (!draftActiveDocId) return;
    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/comments/${commentId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ resolved: !isResolved })
        });
        const data = await resp.json();
        if (data.status === 'success') {
            const c = draftComments.find(x => x.id === commentId);
            if (c) c.resolved = !isResolved ? 1 : 0;
            renderDraftComments();
        }
    } catch (e) {
        console.error('Failed to resolve comment:', e);
    }
}

async function deleteDraftComment(commentId) {
    if (!draftActiveDocId) return;
    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/comments/${commentId}`, {
            method: 'DELETE'
        });
        const data = await resp.json();
        if (data.status === 'success') {
            draftComments = draftComments.filter(x => x.id !== commentId);
            renderDraftComments();
        }
    } catch (e) {
        console.error('Failed to delete comment:', e);
    }
}

function renderDraftComments() {
    const list = document.getElementById('draft-comments-list');
    if (!list) return;
    if (draftComments.length === 0) {
        list.innerHTML = '<div class="draft-comments-empty" style="padding:16px;text-align:center;color:var(--color-text-dim,#888);font-size:0.8rem;">Select text and add a comment to begin feedback.</div>';
        return;
    }

    list.innerHTML = draftComments.map(c => {
        const isRes = c.resolved === 1 || c.resolved === true;
        const timeStr = c.created_at ? new Date(c.created_at + (c.created_at.endsWith('Z') ? '' : 'Z')).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : (c.timestamp || '');
        return `
        <div class="draft-comment-card" style="background:var(--color-bg-card,#222); border:1px solid ${isRes ? 'rgba(74,222,128,0.25)' : 'var(--color-border,#333)'}; border-radius:6px; padding:10px; margin-bottom:8px; opacity:${isRes ? '0.6' : '1'};">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                <div class="draft-comment-author" style="font-weight:600; font-size:0.8rem; color:var(--color-text-primary,#eee);">${c.author || 'User'} • <span style="font-weight:normal; opacity:0.7;">${timeStr}</span></div>
                <div style="display:flex; gap:6px;">
                    <button onclick="resolveDraftComment('${c.id}', ${isRes})" title="${isRes ? 'Reopen' : 'Mark as resolved'}" style="background:none; border:none; cursor:pointer; color:${isRes ? '#4ade80' : 'var(--color-text-dim,#888)'}; font-size:0.85rem;"><i class="ph ph-${isRes ? 'check-circle' : 'circle'}"></i></button>
                    <button onclick="deleteDraftComment('${c.id}')" title="Delete comment" style="background:none; border:none; cursor:pointer; color:var(--color-text-dim,#888); font-size:0.85rem;"><i class="ph ph-trash"></i></button>
                </div>
            </div>
            ${c.quote_text || c.quote ? `<div style="font-style: italic; opacity: 0.75; margin-bottom: 6px; font-size: 0.76rem; border-left: 2px solid #ff4f01; padding-left: 6px;">"${c.quote_text || c.quote}"</div>` : ''}
            <div style="font-size:0.82rem; color:var(--color-text-secondary,#ccc);">${c.comment_text || c.text || ''}</div>
        </div>
        `;
    }).join('');
}

// ── Visual Ruler Toggle ────────────────────────────────────────
function toggleDraftRuler() {
    const ruler = document.getElementById('draft-visual-ruler');
    if (!ruler) return;
    ruler.style.display = (ruler.style.display === 'none') ? 'block' : 'none';
}

// ── Interactive Color Picker Popover ──────────────────────────
function toggleDraftColorPicker(type) {
    const inputId = type === 'text' ? 'draft-text-color-input' : 'draft-bg-color-input';
    const input = document.getElementById(inputId);
    if (input) input.click();
}

// ── Interactive Image Upload Handler ──────────────────────────
function triggerDraftImagePicker() {
    let picker = document.getElementById('draft-image-file-picker');
    if (!picker) {
        picker = document.createElement('input');
        picker.type = 'file';
        picker.id = 'draft-image-file-picker';
        picker.accept = 'image/*';
        picker.style.display = 'none';
        picker.onchange = function() { handleDraftImageUpload(this); };
        document.body.appendChild(picker);
    }
    picker.click();
}

function handleDraftImageUpload(input) {
    if (!input.files || !input.files[0] || !draftEditor) return;
    const file = input.files[0];
    const reader = new FileReader();
    reader.onload = function(e) {
        draftEditor.chain().focus().setImage({ src: e.target.result }).run();
        input.value = '';
    };
    reader.readAsDataURL(file);
}

// ── Interactive Page Setup & Margins Engine ────────────────────
function openDraftPageSetupModal() {
    const modal = document.getElementById('draft-pagesetup-modal');
    if (modal) modal.style.display = 'flex';
}

function closeDraftPageSetupModal() {
    const modal = document.getElementById('draft-pagesetup-modal');
    if (modal) modal.style.display = 'none';
}

function restoreDraftPageSetupUI(pageSetup) {
    if (!pageSetup) return;
    try {
        const setup = typeof pageSetup === 'string' ? JSON.parse(pageSetup) : pageSetup;
        if (setup.size && document.getElementById('draft-paper-size-select')) {
            document.getElementById('draft-paper-size-select').value = setup.size;
        }
        if (setup.orientation && document.getElementById('draft-orientation-select')) {
            document.getElementById('draft-orientation-select').value = setup.orientation;
        }
        if (setup.margins && typeof setup.margins === 'object') {
            if (setup.margins.top && document.getElementById('draft-margin-top')) document.getElementById('draft-margin-top').value = setup.margins.top;
            if (setup.margins.bottom && document.getElementById('draft-margin-bottom')) document.getElementById('draft-margin-bottom').value = setup.margins.bottom;
            if (setup.margins.left && document.getElementById('draft-margin-left')) document.getElementById('draft-margin-left').value = setup.margins.left;
            if (setup.margins.right && document.getElementById('draft-margin-right')) document.getElementById('draft-margin-right').value = setup.margins.right;
        }
        applyDraftPageSetup(false);
    } catch (e) {
        console.error('Failed to restore page setup UI:', e);
    }
}

function applyDraftPageSetup(persist = true) {
    const size = document.getElementById('draft-paper-size-select')?.value || 'A4';
    const orientation = document.getElementById('draft-orientation-select')?.value || 'portrait';
    const marginTop = parseFloat(document.getElementById('draft-margin-top')?.value || '1.0');
    const marginBottom = parseFloat(document.getElementById('draft-margin-bottom')?.value || '1.0');
    const marginLeft = parseFloat(document.getElementById('draft-margin-left')?.value || '1.0');
    const marginRight = parseFloat(document.getElementById('draft-margin-right')?.value || '1.0');

    const topPx = Math.round(marginTop * 96);
    const bottomPx = Math.round(marginBottom * 96);
    const leftPx = Math.round(marginLeft * 96);
    const rightPx = Math.round(marginRight * 96);

    let sheetWidth = 794;
    let sheetHeight = 1123;
    if (size === 'Letter') { sheetWidth = 816; sheetHeight = 1056; }
    else if (size === 'Legal') { sheetWidth = 816; sheetHeight = 1344; }

    if (orientation === 'landscape') {
        const tmp = sheetWidth;
        sheetWidth = sheetHeight;
        sheetHeight = tmp;
    }

    const sheets = document.querySelectorAll('.draft-page-sheet');
    sheets.forEach(sheet => {
        sheet.style.width = `${sheetWidth}px`;
        sheet.style.minHeight = `${sheetHeight}px`;
    });

    const proseEl = document.querySelector('#draft-tiptap-editor .ProseMirror');
    if (proseEl) {
        proseEl.style.width = `${sheetWidth}px`;
        proseEl.style.paddingTop = `${topPx}px`;
        proseEl.style.paddingBottom = `${bottomPx}px`;
        proseEl.style.paddingLeft = `${leftPx}px`;
        proseEl.style.paddingRight = `${rightPx}px`;
    }

    const rulerTrack = document.getElementById('draft-visual-ruler');
    const leftRulerMargin = document.getElementById('draft-ruler-left-margin');
    const rightRulerMargin = document.getElementById('draft-ruler-right-margin');

    if (rulerTrack) rulerTrack.style.width = `${sheetWidth}px`;
    if (leftRulerMargin) leftRulerMargin.style.width = `${leftPx}px`;
    if (rightRulerMargin) rightRulerMargin.style.width = `${rightPx}px`;

    closeDraftPageSetupModal();
    if (window.updateDraftPagination) window.updateDraftPagination();

    if (persist && draftActiveDocId) {
        const pageSetupData = {
            size,
            orientation,
            margins: { top: marginTop, bottom: marginBottom, left: marginLeft, right: marginRight }
        };
        fetch(`${getDraftApiBase()}/${draftActiveDocId}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ page_setup: pageSetupData })
        }).catch(e => console.error('Failed to persist page setup:', e));
    }
}

// ── Version History Engine ─────────────────────────────────────
async function openDraftVersionsModal() {
    if (!draftActiveDocId) {
        alert('Please open or save a document first to view version history.');
        return;
    }
    const modal = document.getElementById('draft-versions-modal');
    const list = document.getElementById('draft-versions-list');
    if (modal) modal.style.display = 'flex';
    if (!list) return;

    list.innerHTML = '<div style="text-align: center; color: var(--color-text-dim); padding: 20px;"><i class="ph ph-spinner-gap spinning"></i> Loading versions...</div>';

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/versions`);
        const data = await resp.json();
        const versions = data.versions || [];

        if (versions.length === 0) {
            list.innerHTML = '<div style="text-align: center; color: var(--color-text-dim); padding: 20px;">No saved snapshots yet. Snapshots are created on save, AI actions, or manual restore.</div>';
            return;
        }

        list.innerHTML = versions.map(v => {
            const timeStr = v.created_at ? new Date(v.created_at + (v.created_at.endsWith('Z') ? '' : 'Z')).toLocaleString() : 'Unknown date';
            const badgeColor = v.source === 'jarvis_ai' ? 'rgba(255, 79, 1, 0.2)' : 'rgba(255,255,255,0.08)';
            const badgeTextColor = v.source === 'jarvis_ai' ? '#ff4f01' : 'var(--color-text-dim)';
            return `
            <div style="display:flex; justify-content:space-between; align-items:center; background:var(--color-bg-card,#222); border:1px solid var(--color-border,#333); border-radius:6px; padding:10px 12px;">
                <div>
                    <div style="display:flex; align-items:center; gap:8px;">
                        <span style="font-weight:600; font-size:0.85rem; color:var(--color-text-primary,#eee);">Rev #${v.revision || 1}</span>
                        <span style="font-size:0.7rem; background:${badgeColor}; color:${badgeTextColor}; padding:2px 6px; border-radius:4px; font-weight:500;">${v.source || 'manual'}</span>
                    </div>
                    <div style="font-size:0.75rem; color:var(--color-text-dim,#888); margin-top:2px;">${timeStr}</div>
                </div>
                <button onclick="restoreDraftVersion('${v.id}')" class="btn keys-secondary-btn" style="font-size:0.75rem; padding:4px 10px;">Restore</button>
            </div>
            `;
        }).join('');
    } catch (e) {
        console.error('Failed to load doc versions:', e);
        list.innerHTML = '<div style="text-align: center; color: var(--color-error); padding: 20px;">Failed to load version history.</div>';
    }
}

function closeDraftVersionsModal() {
    const modal = document.getElementById('draft-versions-modal');
    if (modal) modal.style.display = 'none';
}

async function restoreDraftVersion(versionId) {
    if (!draftActiveDocId || !versionId) return;
    if (!confirm('Restore this version? A backup snapshot of your current state will be created.')) return;

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/restore/${versionId}`, {
            method: 'POST'
        });
        const data = await resp.json();
        if (data.status === 'success' && data.doc) {
            if (data.doc.content_json && draftEditor) {
                draftEditor.commands.setContent(data.doc.content_json);
            }
            if (data.doc.title) {
                const titleInput = document.getElementById('draft-title-input');
                if (titleInput) titleInput.value = data.doc.title;
            }
            closeDraftVersionsModal();
            setSaveState('saved');
            alert('Document restored to selected version successfully.');
        } else {
            alert('Restore failed: ' + (data.detail || 'Unknown error'));
        }
    } catch (e) {
        console.error('Failed to restore version:', e);
        alert('Restore error occurred.');
    }
}

// ── Task Extraction (Ops Center Integration) ───────────────────
let _pendingDraftExtract = null;

function _renderDraftExtractTasksModal(tasks, docId, confirmId) {
    _pendingDraftExtract = { docId, confirmId };
    const modal = document.getElementById('draft-extract-tasks-modal');
    const summaryEl = document.getElementById('draft-extract-tasks-summary');
    const listEl = document.getElementById('draft-extract-tasks-list');
    if (summaryEl) {
        summaryEl.textContent = `Review ${tasks.length} extracted task(s) before adding them to Ops Center:`;
    }
    if (listEl) {
        listEl.innerHTML = '';
        tasks.forEach((t) => {
            const row = document.createElement('div');
            row.style.cssText = 'padding:10px 12px;border:1px solid var(--color-border);border-radius:8px;background:var(--color-bg-secondary, rgba(255,255,255,0.03));';
            const title = document.createElement('div');
            title.style.cssText = 'font-weight:600;font-size:0.9rem;margin-bottom:4px;';
            title.textContent = t.task || 'Untitled Task';
            const meta = document.createElement('div');
            meta.style.cssText = 'font-size:0.78rem;color:var(--color-text-dim);';
            const parts = [
                `Priority: ${String(t.priority || 'MEDIUM').toUpperCase()}`,
                t.due_date ? `Due: ${t.due_date}` : null,
                t.notes ? `Notes: ${t.notes}` : null,
            ].filter(Boolean);
            meta.textContent = parts.join(' · ');
            row.appendChild(title);
            row.appendChild(meta);
            listEl.appendChild(row);
        });
    }
    if (modal) modal.style.display = 'flex';
}

function closeDraftExtractTasksModal() {
    const modal = document.getElementById('draft-extract-tasks-modal');
    if (modal) modal.style.display = 'none';
}

async function cancelDraftExtractTasks() {
    const pending = _pendingDraftExtract;
    _pendingDraftExtract = null;
    closeDraftExtractTasksModal();
    if (pending && pending.confirmId) {
        try {
            await fetch(`${API_BASE}/api/security/cancel/${encodeURIComponent(pending.confirmId)}`, { method: 'POST' });
        } catch (e) { /* ignore */ }
    }
}

async function confirmDraftExtractTasks() {
    const pending = _pendingDraftExtract;
    if (!pending || !pending.confirmId) {
        closeDraftExtractTasksModal();
        return;
    }
    const approveBtn = document.getElementById('draft-extract-tasks-approve-btn');
    if (approveBtn) approveBtn.disabled = true;
    try {
        const resp = await fetch(`${getDraftApiBase()}/${pending.docId}/extract-tasks`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ approved: true, confirm_id: pending.confirmId })
        });
        const data = await resp.json();
        _pendingDraftExtract = null;
        closeDraftExtractTasksModal();
        if (data.status === 'success') {
            alert(`Successfully extracted ${data.count} task(s) to Ops Center Calendar!`);
        } else {
            alert('Task extraction failed: ' + (data.detail?.message || data.detail || 'Unknown error'));
        }
    } catch (e) {
        console.error('Failed to approve extracted tasks:', e);
        alert('Failed to connect to task extraction service.');
    } finally {
        if (approveBtn) approveBtn.disabled = false;
    }
}

async function extractDraftTasks() {
    if (!draftActiveDocId) {
        alert('Please open or save a document first.');
        return;
    }

    const btn = document.getElementById('draft-extract-tasks-btn');
    const origHtml = btn ? btn.innerHTML : '';
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="ph ph-spinner-gap spinning"></i> Extracting...';
    }

    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/extract-tasks`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ approved: false })
        });
        const data = await resp.json();
        if (data.status === 'approval_required') {
            if (!data.tasks || data.tasks.length === 0) {
                alert('No actionable tasks were detected in this document.');
                return;
            }
            _renderDraftExtractTasksModal(data.tasks, draftActiveDocId, data.confirm_id);
        } else if (data.status === 'success') {
            if (data.count > 0) {
                alert(`Successfully extracted ${data.count} task(s) to Ops Center Calendar!`);
            } else {
                alert('No actionable tasks were detected in this document.');
            }
        } else {
            alert('Task extraction failed: ' + (data.detail || 'Unknown error'));
        }
    } catch (e) {
        console.error('Failed to extract tasks:', e);
        alert('Failed to connect to task extraction service.');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = origHtml;
        }
    }
}

// ── Special Characters & Math Modals ───────────────────────────
function openDraftSpecialCharsModal() {
    const modal = document.getElementById('draft-specialchars-modal');
    if (modal) modal.style.display = 'flex';
}

function closeDraftSpecialCharsModal() {
    const modal = document.getElementById('draft-specialchars-modal');
    if (modal) modal.style.display = 'none';
}

function insertSpecialChar(char) {
    if (!draftEditor) return;
    draftEditor.chain().focus().insertContent(char).run();
    closeDraftSpecialCharsModal();
}

function openDraftMathModal() {
    const modal = document.getElementById('draft-math-modal');
    if (modal) modal.style.display = 'flex';
}

function closeDraftMathModal() {
    const modal = document.getElementById('draft-math-modal');
    if (modal) modal.style.display = 'none';
}

function insertDraftMathEquation() {
    const input = document.getElementById('draft-latex-input');
    if (!input || !input.value.trim() || !draftEditor) return;
    const latex = input.value.trim();
    draftEditor.chain().focus().insertContent(` <mark style="background: rgba(255, 79, 1, 0.15); padding: 2px 6px; border-radius: 4px; font-family: monospace;">$$ ${latex} $$</mark> `).run();
    input.value = '';
    closeDraftMathModal();
}

// ── Table of Contents Insertion ───────────────────────────────
function insertDraftTOC() {
    if (!draftEditor) return;
    const headings = [];
    draftEditor.state.doc.descendants((node) => {
        if (node.type.name === 'heading') {
            headings.push({ level: node.attrs.level, text: node.textContent });
        }
    });

    if (headings.length === 0) {
        alert('No headings found in document to generate Table of Contents.');
        return;
    }

    let tocHtml = '<h3>Table of Contents</h3><ul>';
    headings.forEach(h => {
        tocHtml += `<li style="margin-left: ${(h.level - 1) * 16}px;">${h.text}</li>`;
    });
    tocHtml += '</ul><hr>';

    draftEditor.chain().focus().insertContent(tocHtml).run();
}

// ── Complete Multi-Format Export Suite ──────────────────────────
function tiptapJsonToMarkdown(node) {
    if (!node) return '';
    if (typeof node === 'string') return node;
    if (Array.isArray(node)) return node.map(tiptapJsonToMarkdown).join('\n');

    const type = node.type || '';
    if (type === 'text') {
        let text = node.text || '';
        if (node.marks) {
            for (const m of node.marks) {
                if (m.type === 'bold') text = `**${text}**`;
                else if (m.type === 'italic') text = `*${text}*`;
                else if (m.type === 'strike') text = `~~${text}~~`;
                else if (m.type === 'code') text = `\`${text}\``;
                else if (m.type === 'link') text = `[${text}](${m.attrs?.href || '#'})`;
            }
        }
        return text;
    }
    if (type === 'horizontalRule') return '\n---\n';

    const inner = (node.content || []).map(tiptapJsonToMarkdown).join('');
    if (type === 'heading') {
        const lvl = node.attrs?.level || 1;
        return `\n${'#'.repeat(lvl)} ${inner}\n`;
    }
    if (type === 'paragraph') return `${inner}\n`;
    if (type === 'bulletList' || type === 'orderedList') return `\n${inner}\n`;
    if (type === 'listItem') return `- ${inner.trim()}\n`;
    if (type === 'taskItem') {
        const chk = node.attrs?.checked ? 'x' : ' ';
        return `- [${chk}] ${inner.trim()}\n`;
    }
    if (type === 'blockquote') return `\n> ${inner.trim()}\n`;
    if (type === 'codeBlock') {
        const lang = node.attrs?.language || '';
        return `\n\`\`\`${lang}\n${inner}\n\`\`\`\n`;
    }
    if (type === 'table') {
        const rows = (node.content || []).filter(r => r.type === 'tableRow');
        if (!rows.length) return '';
        let mdTable = '\n';
        rows.forEach((row, idx) => {
            const cells = (row.content || []).map(c => tiptapJsonToMarkdown(c).trim().replace(/\n+/g, ' '));
            mdTable += `| ${cells.join(' | ')} |\n`;
            if (idx === 0) {
                mdTable += `| ${cells.map(() => '---').join(' | ')} |\n`;
            }
        });
        return mdTable + '\n';
    }
    if (type === 'doc') return inner;
    return inner;
}

let _lastExportedFilePath = null;

window.revealDraftExportFile = async function(filePath) {
    const target = filePath || _lastExportedFilePath;
    if (!target) return;
    try {
        await fetch(`${getDraftApiBase()}/reveal-file`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: target })
        });
    } catch (e) {
        console.error('Failed to reveal file:', e);
    }
};

function showExportIndicator(label, filePath) {
    const indicator = document.getElementById('draft-save-status');
    if (!indicator) return;
    if (filePath) _lastExportedFilePath = filePath;

    indicator.innerHTML = `<i class="ph ph-check-circle" style="color: #10b981; font-size: 14px;"></i> Downloaded ${label}`;
    indicator.className = 'draft-save-indicator downloaded';
    indicator.setAttribute('title', 'Saved to ~/Downloads! Click to reveal in Finder');
    indicator.onclick = function() {
        if (_lastExportedFilePath) {
            window.revealDraftExportFile(_lastExportedFilePath);
        }
    };

    setTimeout(() => {
        if (indicator.classList.contains('downloaded')) {
            updateToolbarState();
        }
    }, 6000);
}

function triggerFileDownload(content, filename, contentType = 'text/plain') {
    if (!content) return;

    function doDownload(dataUrl) {
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = dataUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => {
            if (a.parentNode) a.parentNode.removeChild(a);
        }, 1500);
    }

    if (typeof content === 'string') {
        const blob = new Blob([content], { type: `${contentType};charset=utf-8` });
        const reader = new FileReader();
        reader.onload = function() {
            doDownload(reader.result);
        };
        reader.readAsDataURL(blob);
    } else if (content instanceof Blob) {
        const reader = new FileReader();
        reader.onload = function() {
            doDownload(reader.result);
        };
        reader.readAsDataURL(content);
    }
}
const downloadBlob = triggerFileDownload;

async function exportDraftDocx() {
    if (!draftActiveDocId) {
        alert('Please open a document first.');
        return;
    }
    const title = document.getElementById('draft-title-input')?.value || 'Document';
    try {
        const resp = await fetch(`${getDraftApiBase()}/${draftActiveDocId}/export-docx`, {
            method: 'POST'
        });
        if (!resp.ok) throw new Error('DOCX export failed on server');
        const blob = await resp.blob();
        triggerFileDownload(blob, `${title}.docx`, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
        showExportIndicator(`${title}.docx`, null);
    } catch (e) {
        console.error('Docx export error:', e);
        alert('Failed to export DOCX: ' + e.message);
    }
}

async function exportDraft(format) {
    if (!draftEditor || !format) return;
    const title = document.getElementById('draft-title-input')?.value || 'Document';

    if (format === 'print') {
        window.print();
        return;
    }

    let payloadContent = '';
    if (format === 'markdown') {
        payloadContent = tiptapJsonToMarkdown(draftEditor.getJSON()).trim();
    } else if (format === 'html' || format === 'pdf') {
        payloadContent = draftEditor.getHTML();
    } else if (format === 'txt' || format === 'rtf') {
        payloadContent = draftEditor.getText();
    }

    setSaveState('saving');
    try {
        const docId = draftActiveDocId || 'temp';
        const resp = await fetch(`${getDraftApiBase()}/${docId}/export-download`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                format: format,
                title: title,
                content: payloadContent,
                reveal: true
            })
        });

        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        if (data.status === 'success') {
            _lastExportedFilePath = data.path;
            showExportIndicator(data.filename, data.path);
            return;
        } else {
            throw new Error(data.detail || 'Export failed');
        }
    } catch (e) {
        console.warn('Backend export-download failed, using browser blob fallback:', e);
        if (format === 'docx') {
            await exportDraftDocx();
        } else if (format === 'markdown') {
            if (title && !payloadContent.startsWith('#')) {
                payloadContent = `# ${title}\n\n${payloadContent}`;
            }
            triggerFileDownload(payloadContent, `${title}.md`, 'text/markdown');
            showExportIndicator(`${title}.md`, null);
        } else if (format === 'html') {
            const htmlContent = `<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n<title>${title}</title>\n<style>\nbody { font-family: Inter, Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; line-height: 1.6; color: #1e293b; }\nh1, h2, h3 { color: #0f172a; }\ncode, pre { background: #f1f5f9; padding: 2px 6px; border-radius: 4px; font-family: monospace; }\ntable { border-collapse: collapse; width: 100%; margin: 16px 0; }\nth, td { border: 1px solid #cbd5e1; padding: 8px 12px; text-align: left; }\nblockquote { border-left: 4px solid #ff4f01; margin: 0; padding-left: 16px; color: #475569; }\n</style>\n</head>\n<body>\n<h1>${title}</h1>\n${draftEditor.getHTML()}\n</body>\n</html>`;
            triggerFileDownload(htmlContent, `${title}.html`, 'text/html');
            showExportIndicator(`${title}.html`, null);
        } else if (format === 'txt') {
            const textContent = `${title}\n\n${payloadContent}`;
            triggerFileDownload(textContent, `${title}.txt`, 'text/plain');
            showExportIndicator(`${title}.txt`, null);
        } else if (format === 'rtf') {
            const rtfContent = `{\\rtf1\\ansi\\deff0 {\\fonttbl{\\f0 Arial;}}\\f0\\fs22 ${payloadContent.replace(/\n/g, '\\par\n')}}`;
            triggerFileDownload(rtfContent, `${title}.rtf`, 'application/rtf');
            showExportIndicator(`${title}.rtf`, null);
        }
    }
}

window.handleDraftExportSelect = function(selectEl) {
    if (!selectEl) return;
    const format = selectEl.value;
    if (!format) return;
    exportDraft(format);
    setTimeout(() => {
        selectEl.selectedIndex = 0;
    }, 150);
};

// ── File Import Engine (.md, .txt, .docx) ───────────────────────
function triggerDraftFileImport() {
    let picker = document.getElementById('draft-import-file-picker');
    if (!picker) {
        picker = document.createElement('input');
        picker.type = 'file';
        picker.id = 'draft-import-file-picker';
        picker.accept = '.md,.txt,.docx';
        picker.style.display = 'none';
        picker.onchange = function() { handleDraftFileImport(this); };
        document.body.appendChild(picker);
    }
    picker.value = '';
    picker.click();
}

async function handleDraftFileImport(input) {
    if (!input.files || !input.files[0]) return;
    const file = input.files[0];
    const filename = file.name;
    const ext = filename.split('.').pop().toLowerCase();

    try {
        let contentPayload = '';
        if (ext === 'docx') {
            // Read as base64
            const reader = new FileReader();
            contentPayload = await new Promise((resolve, reject) => {
                reader.onload = () => {
                    const result = reader.result;
                    const base64 = result.split(',')[1];
                    resolve(base64);
                };
                reader.onerror = reject;
                reader.readAsDataURL(file);
            });
        } else {
            // Read as plain text
            const reader = new FileReader();
            contentPayload = await new Promise((resolve, reject) => {
                reader.onload = () => resolve(reader.result);
                reader.onerror = reject;
                reader.readAsText(file);
            });
        }

        const resp = await fetch(`${getDraftApiBase()}/import`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                filename: filename,
                content: contentPayload,
                content_base64: (ext === 'docx') ? contentPayload : btoa(unescape(encodeURIComponent(contentPayload))),
                format: ext
            })
        });

        const data = await resp.json();
        if (data.status === 'success' && data.doc) {
            await loadDraftDocs();
            await openDraftEditor(data.doc.id);
            alert(`File "${filename}" imported successfully!`);
        } else {
            alert('Import failed: ' + (data.detail || 'Unknown error'));
        }
    } catch (e) {
        console.error('Import error:', e);
        alert('File import failed: ' + e.message);
    }
}

// ── Global Exports & Namespace Aliasing ────────────────────────
window.toggleDraftColorPicker = toggleDraftColorPicker;
window.triggerDraftImagePicker = triggerDraftImagePicker;
window.handleDraftImageUpload = handleDraftImageUpload;
window.toggleDraftFormatPainter = toggleDraftFormatPainter;
window.convertDraftTextCase = convertDraftTextCase;
window.adjustDraftFontSize = adjustDraftFontSize;
window.handleDraftTableTool = handleDraftTableTool;
window.toggleDraftFindReplace = toggleDraftFindReplace;
window.executeDraftFindNext = executeDraftFindNext;
window.executeDraftFindPrev = executeDraftFindPrev;
window.executeDraftReplaceNext = executeDraftReplaceNext;
window.executeDraftReplaceAll = executeDraftReplaceAll;
window.toggleDraftOutlineDrawer = toggleDraftOutlineDrawer;
window.toggleDraftCommentsDrawer = toggleDraftCommentsDrawer;
window.loadDraftComments = loadDraftComments;
window.addDraftCommentFromInput = addDraftCommentFromInput;
window.resolveDraftComment = resolveDraftComment;
window.deleteDraftComment = deleteDraftComment;
window.renderDraftComments = renderDraftComments;
window.toggleDraftRuler = toggleDraftRuler;
window.openDraftPageSetupModal = openDraftPageSetupModal;
window.closeDraftPageSetupModal = closeDraftPageSetupModal;
window.restoreDraftPageSetupUI = restoreDraftPageSetupUI;
window.applyDraftPageSetup = applyDraftPageSetup;
window.openDraftVersionsModal = openDraftVersionsModal;
window.closeDraftVersionsModal = closeDraftVersionsModal;
window.restoreDraftVersion = restoreDraftVersion;
window.extractDraftTasks = extractDraftTasks;
window.openDraftSpecialCharsModal = openDraftSpecialCharsModal;
window.closeDraftSpecialCharsModal = closeDraftSpecialCharsModal;
window.insertSpecialChar = insertSpecialChar;
window.openDraftMathModal = openDraftMathModal;
window.closeDraftMathModal = closeDraftMathModal;
window.insertDraftMathEquation = insertDraftMathEquation;
window.insertDraftTOC = insertDraftTOC;
window.exportDraft = exportDraft;
window.exportDraftDocx = exportDraftDocx;
window.triggerDraftFileImport = triggerDraftFileImport;
window.handleDraftFileImport = handleDraftFileImport;

// Phase 3 Jarvis & Cross-Module Aliases
function showDraftVersionsModal() {
    return openDraftVersionsModal();
}
function extractDraftTasksToLedger() {
    return extractDraftTasks();
}
window.showDraftVersionsModal = showDraftVersionsModal;
window.extractDraftTasksToLedger = extractDraftTasksToLedger;
window.openDraftLedgerPicker = openDraftLedgerPicker;
window.closeDraftLedgerPicker = closeDraftLedgerPicker;
window.confirmInsertLedgerTable = confirmInsertLedgerTable;
window.openBrainSlashQuery = openBrainSlashQuery;
window.openTemplatePicker = openTemplatePicker;
window.openJarvisSlashPrompt = openJarvisSlashPrompt;
window.toggleJarvisInlinePrompt = toggleJarvisInlinePrompt;
window.closeJarvisInlinePrompt = closeJarvisInlinePrompt;
window.executeJarvisQuickRewrite = executeJarvisQuickRewrite;
window.executeJarvisCustomRewrite = executeJarvisCustomRewrite;
window.jarvisContinueWriting = jarvisContinueWriting;
window.toggleJarvisInlinePrompt = toggleJarvisInlinePrompt;
window.closeJarvisInlinePrompt = closeJarvisInlinePrompt;
window.executeJarvisInlineStream = executeJarvisInlineStream;
window.updateDraftSelectionBubble = updateDraftSelectionBubble;

const closeDraftEditor = typeof destroyDraftEditor === 'function' ? destroyDraftEditor : () => {};

// ── Shared Interactive Builder Drawer (Draft AI) ───────────────
function toggleDraftBuilderDrawer(forceOpen) {
    const drawer = document.getElementById('draft-builder-drawer');
    if (!drawer) return;
    const isHidden = drawer.style.display === 'none' || !drawer.style.display;
    const open = typeof forceOpen === 'boolean' ? forceOpen : isHidden;
    drawer.style.display = open ? 'flex' : 'none';
    if (open) {
        const comments = document.getElementById('draft-comments-drawer');
        if (comments) comments.style.display = 'none';
        const inp = document.getElementById('draft-builder-input');
        if (inp) setTimeout(() => inp.focus(), 50);
    }
}

async function openDraftBuilderNew() {
    await createDraftDoc();
    toggleDraftBuilderDrawer(true);
}

function sendDraftBuilderPrompt() {
    const inp = document.getElementById('draft-builder-input');
    const log = document.getElementById('draft-builder-log');
    if (!inp || !log) return;
    const prompt = inp.value.trim();
    if (!prompt || typeof window.FinchBuilder === 'undefined') return;
    inp.value = '';

    // Clear initial empty state
    const empty = log.querySelector('.draft-comments-empty');
    if (empty) empty.remove();

    const userBubble = document.createElement('div');
    userBubble.style.cssText = 'align-self:flex-end; background:rgba(37,99,235,0.18); border:1px solid rgba(37,99,235,0.35); color:#e5e7eb; padding:6px 10px; border-radius:8px; font-size:12px; max-width:90%;';
    userBubble.textContent = prompt;
    log.appendChild(userBubble);

    window.FinchBuilder.start({
        target: 'draft',
        prompt,
        activeId: typeof draftActiveDocId !== 'undefined' ? draftActiveDocId : null,
        containerEl: log,
        onComplete: async (evt) => {
            await loadDraftDocs();
            if (evt && evt.active_doc_id) {
                await openDraftEditor(evt.active_doc_id);
            }
        },
        onUndo: async (res) => {
            await loadDraftDocs();
            if (res && res.deleted_doc_id && res.deleted_doc_id === draftActiveDocId) {
                if (typeof backToDraftFiles === 'function') backToDraftFiles();
            } else if (res && res.restored_doc_id) {
                await openDraftEditor(res.restored_doc_id);
            }
        },
        onFollowUp: (text) => {
            const box = document.getElementById('draft-builder-input');
            if (box) {
                box.value = text;
                sendDraftBuilderPrompt();
            }
        },
    });
}

window.toggleDraftBuilderDrawer = toggleDraftBuilderDrawer;
window.openDraftBuilderNew = openDraftBuilderNew;
window.sendDraftBuilderPrompt = sendDraftBuilderPrompt;

// Single Source of Truth Namespace
window.finchDocs = {
    initDraft,
    openDraftEditor,
    closeDraftEditor,
    createDraftDoc,
    saveDraft,
    exportDraft,
    exportDraftDocx,
    triggerDraftFileImport,
    extractDraftTasks,
    extractDraftTasksToLedger,
    openDraftVersionsModal,
    showDraftVersionsModal,
    openDraftLedgerPicker,
    confirmInsertLedgerTable,
    openBrainSlashQuery,
    openTemplatePicker,
    openJarvisSlashPrompt,
    executeJarvisInlineStream,
    loadDraftComments,
    applyDraftPageSetup
};
window.aegisDocs = window.finchDocs;

console.log('Extended Word/Docs features loaded in Draft (finch-docs.js)');


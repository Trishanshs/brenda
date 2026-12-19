import React, { useState, useEffect } from 'react';
import { parseTailwindClasses, computeInheritedState } from '../utils/tailwind-parser';
import { generateTailwindClasses } from '../utils/tailwind-generator';
import { getApiUrl } from '../config';

const PREDEFINED_COLORS = [
  'transparent', 'current', 'white', 'black',
  'gray-100', 'gray-300', 'gray-500', 'gray-700', 'gray-900',
  'red-500', 'yellow-500', 'green-500', 'blue-500', 'indigo-500', 'purple-500', 'pink-500',
  'orange-500', 'teal-500', 'cyan-500', 'rose-500'
];

const QUICK_COLORS = ['#1a1a1a', '#c2523a', '#2f6fe0', '#16a34a', '#efe6dc', '#ffffff'];

const ColorPicker = ({ value, onChange, label, onReset, isInherited }) => {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <div className="relative mb-3">
      <div className="flex items-center justify-between mb-1">
        <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500">
          {label} {isInherited && <span className="text-gray-600">(inherited)</span>}
        </label>
        {onReset && (
          <button onClick={onReset} className="text-[10px] text-cohere-coral hover:underline">
            Reset
          </button>
        )}
      </div>
      <div className="flex items-center gap-2 mb-2">
        <div 
          className="w-8 h-8 rounded-[8px] border border-[#242429] cursor-pointer flex items-center justify-center overflow-hidden bg-[#121214]"
          onClick={() => setIsOpen(!isOpen)}
        >
          {value && value !== 'transparent' && <div className={`w-full h-full bg-${value}`}></div>}
          {(!value || value === 'transparent') && <span className="text-[#242429] text-xs">/</span>}
        </div>
        <input 
          type="text" 
          className="flex-1 p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" 
          value={value || ''} 
          onChange={e => onChange(e.target.value)} 
          placeholder="e.g. blue-500" 
        />
      </div>
      {/* Quick Swatches */}
      <div className="flex items-center gap-1.5 flex-wrap">
        {QUICK_COLORS.map(c => (
          <button
            key={c}
            type="button"
            className="w-5 h-5 rounded-full border border-[#242429] hover:scale-110 transition-transform"
            style={{ backgroundColor: c }}
            onClick={() => onChange(c.startsWith('#') ? `[${c}]` : c)}
            title={c}
          />
        ))}
      </div>
      {isOpen && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setIsOpen(false)}></div>
          <div className="absolute z-20 mt-2 p-3 bg-[#0B0B0C] border border-[#242429] rounded-[8px] shadow-xl w-[280px] grid grid-cols-5 gap-2 left-0">
            {PREDEFINED_COLORS.map(color => (
              <div 
                key={color}
                className={`w-8 h-8 rounded cursor-pointer ${color === 'transparent' ? 'border border-[#242429] flex items-center justify-center text-xs' : `bg-${color}`} hover:ring-2 hover:ring-cohere-coral hover:scale-110 transition-transform`}
                onClick={() => { onChange(color); setIsOpen(false); }}
                title={color}
              >{color === 'transparent' ? 'X' : ''}</div>
            ))}
          </div>
        </>
      )}
    </div>
  );
};

const Section = ({ title, id, isModified, openSection, setOpenSection, children }) => (
  <div className={`border-b border-[#242429] bg-[#0B0B0C] ${isModified ? 'border-l-2 border-l-cohere-coral' : 'border-l-2 border-l-transparent'}`}>
    <button 
      className="w-full text-left px-4 py-3 flex justify-between items-center text-[11px] font-bold font-mono tracking-wide text-gray-200 uppercase hover:bg-[#121214] transition-colors"
      onClick={() => setOpenSection(openSection === id ? null : id)}
    >
      <span className="flex items-center gap-2">
        {title}
        {isModified && <div className="w-1.5 h-1.5 rounded-full bg-cohere-coral shadow-[0_0_8px_rgba(255,107,107,0.8)] animate-pulse" title="Modified"></div>}
      </span>
      <svg className={`w-3 h-3 text-gray-500 transform transition-transform duration-200 ${openSection === id ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" /></svg>
    </button>
    {openSection === id && (
      <div className="px-4 py-3 bg-[#0B0B0C]">
        {children}
      </div>
    )}
  </div>
);

export default function PropertyEditor({ 
  className, 
  tagName, 
  src, 
  textContent, 
  onChange, 
  onUpdateAttr, 
  onUpdateText, 
  onUpdateTag,
  onLayerAction,
  nodeName,
  selectedAstId, 
  breakpointPrefix = '' 
}) {
  const [state, setState] = useState(() => parseTailwindClasses(className, breakpointPrefix));
  const inheritedState = React.useMemo(() => computeInheritedState(className, breakpointPrefix), [className, breakpointPrefix]);
  const [openSection, setOpenSection] = useState('typography');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showOverflow, setShowOverflow] = useState(false);

  useEffect(() => {
    queueMicrotask(() => {
      setState(parseTailwindClasses(className, breakpointPrefix));
    });
  }, [className, selectedAstId, breakpointPrefix, tagName]);

  const updateState = (updater) => {
    const newState = updater({ ...state });
    setState(newState);
    onChange(generateTailwindClasses(newState, breakpointPrefix));
  };

  const handleLayoutChange = (key, value) => updateState(s => { s.layout[key] = value; return s; });
  const handleFlexChange = (key, value) => updateState(s => { s.flex[key] = value; return s; });
  const handleSpacingChange = (key, value) => updateState(s => { s.spacing[key] = value; return s; });
  const handleAppearanceChange = (key, value) => updateState(s => { s.appearance[key] = value; return s; });
  const handleSizingChange = (key, value) => updateState(s => { s.sizing[key] = value; return s; });
  const handleTypographyChange = (key, value) => updateState(s => { s.typography[key] = value; return s; });
  
  const handleResetToInherited = (category, prop) => {
    updateState(s => {
      if (prop && s[category]) {
        s[category][prop] = '';
      } else if (s[category]) {
        Object.keys(s[category]).forEach(k => { s[category][k] = ''; });
      }
      return s;
    });
  };
  
  const isCategoryModified = (categoryState) => {
    if (!categoryState) return false;
    return Object.values(categoryState).some(val => val !== undefined && val !== null && val !== '');
  };

  const handleRawClassChange = (newClasses) => {
    onChange(newClasses);
  };

  // SB-37 Empty state when nothing is selected
  if (!selectedAstId) {
    return (
      <div className="flex flex-col items-center justify-center p-6 text-center text-gray-500 min-h-[360px]">
        <div className="w-12 h-12 rounded-xl bg-[#18181c] border border-[#26262c] flex items-center justify-center text-gray-400 mb-3 shadow-sm">
          <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path strokeLinecap="round" strokeLinejoin="round" d="M15.042 21.672L13.684 16.6m0 0l-2.51 2.225.569-9.47 5.227 7.917-3.286-.672zM12 2.25V4.5m5.834.166l-1.591 1.591M20.25 10.5H18M7.757 6.257L6.166 4.666M4.5 10.5H2.25" />
          </svg>
        </div>
        <div className="text-sm font-medium text-gray-200 mb-1">No Element Selected</div>
        <div className="text-xs text-[#8b8b96] max-w-[220px] leading-relaxed mb-6">
          Click any layer on the canvas or layer tree to inspect and adjust styling, layout, and attributes.
        </div>
        <div className="w-full max-w-[240px] p-3 rounded-lg bg-[#141418] border border-[#222228] text-left space-y-2 text-[11px] font-mono">
          <div className="text-[10px] uppercase tracking-wider text-gray-500 font-sans font-semibold mb-1">Canvas Shortcuts</div>
          <div className="flex justify-between text-gray-400">
            <span>Select element</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[#1e1e24] text-gray-300">Click</kbd>
          </div>
          <div className="flex justify-between text-gray-400">
            <span>Inline text edit</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[#1e1e24] text-gray-300">Double click</kbd>
          </div>
          <div className="flex justify-between text-gray-400">
            <span>Command palette</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[#1e1e24] text-gray-300">⌘K</kbd>
          </div>
          <div className="flex justify-between text-gray-400">
            <span>Undo / Redo</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[#1e1e24] text-gray-300">⌘Z / ⌘Y</kbd>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col text-white">
      {/* Inspector Header (SB-33) */}
      <div className="px-3 py-2 border-b border-[#26262c] flex items-center gap-2 bg-[#141418] rounded-t-lg shrink-0">
        <select 
          className="bg-[#121214] border border-[#242429] rounded px-2 py-1 text-xs text-white font-mono outline-none focus:border-cohere-coral cursor-pointer"
          value={tagName || 'div'}
          onChange={e => onUpdateTag && onUpdateTag(e.target.value)}
          aria-label="HTML tag"
        >
          {['div', 'section', 'main', 'article', 'aside', 'header', 'footer', 'nav', 'h1', 'h2', 'h3', 'p', 'span', 'a', 'img', 'button', 'form'].map(t => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <span className="flex-1 text-xs text-gray-300 font-mono truncate" title={nodeName || selectedAstId}>
          {nodeName || selectedAstId}
        </span>
        <div className="relative">
          <button 
            type="button" 
            onClick={() => setShowOverflow(!showOverflow)}
            className="w-7 h-7 rounded hover:bg-[#121214] flex items-center justify-center text-gray-400 hover:text-white"
            title="More actions"
          >
            •••
          </button>
          {showOverflow && (
            <>
              <div className="fixed inset-0 z-30" onClick={() => setShowOverflow(false)} />
              <div className="absolute right-0 top-8 z-40 bg-[#121214] border border-[#242429] rounded-lg shadow-xl py-1 w-36 text-xs text-gray-300">
                <button 
                  onClick={() => { setShowOverflow(false); onLayerAction && onLayerAction('move-node', { direction: 'up' }); }}
                  className="w-full text-left px-3 py-1.5 hover:bg-[#1a1a1f] flex items-center gap-2"
                >
                  Move up
                </button>
                <button 
                  onClick={() => { setShowOverflow(false); onLayerAction && onLayerAction('move-node', { direction: 'down' }); }}
                  className="w-full text-left px-3 py-1.5 hover:bg-[#1a1a1f] flex items-center gap-2"
                >
                  Move down
                </button>
                <button 
                  onClick={() => { setShowOverflow(false); onLayerAction && onLayerAction('duplicate-node'); }}
                  className="w-full text-left px-3 py-1.5 hover:bg-[#1a1a1f] flex items-center gap-2"
                >
                  Duplicate
                </button>
                <button 
                  onClick={() => { setShowOverflow(false); navigator.clipboard.writeText(selectedAstId); }}
                  className="w-full text-left px-3 py-1.5 hover:bg-[#1a1a1f] flex items-center gap-2"
                >
                  Copy layer ID
                </button>
                <hr className="border-[#242429] my-1" />
                <button 
                  onClick={() => { setShowOverflow(false); onLayerAction && onLayerAction('delete-node'); }}
                  className="w-full text-left px-3 py-1.5 hover:bg-red-500/10 text-red-400 flex items-center gap-2"
                >
                  Delete
                </button>
              </div>
            </>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto overflow-x-hidden min-h-0 custom-scrollbar">
        {/* Content Section */}
        {textContent !== null && textContent !== undefined && (
          <Section openSection={openSection} setOpenSection={setOpenSection} title="Content" id="content" isModified={true}>
            <div className="space-y-3">
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Text Content</label>
              <textarea 
                className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white min-h-[80px]"
                value={textContent || ''}
                onChange={(e) => onUpdateText && onUpdateText(e.target.value)}
                placeholder="Enter text..."
              />
            </div>
          </Section>
        )}

        {/* Image Section (SB-34) */}
        {tagName === 'img' && (
          <Section openSection={openSection} setOpenSection={setOpenSection} title="Image" id="image" isModified={true}>
            <div className="space-y-3">
              <div>
                <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Image Source (src)</label>
                <input 
                  type="text" 
                  className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action bg-[#121214] text-white"
                  value={src || ''}
                  onChange={e => onUpdateAttr && onUpdateAttr('src', e.target.value)}
                  placeholder="https://... or /assets/..."
                />
              </div>
            </div>
          </Section>
        )}

            {/* Layout Section */}
        <Section openSection={openSection} setOpenSection={setOpenSection} title="Layout" id="layout" isModified={isCategoryModified(state.layout) || isCategoryModified(state.flex)}>
          <div>
            <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-2">Display</label>
            <div className="flex bg-[#121214] rounded-[8px] p-1 border border-[#242429]">
              {['block', 'flex', 'grid', 'hidden'].map(d => (
                <button 
                  key={d} 
                  onClick={() => handleLayoutChange('display', d)}
                  className={`flex-1 py-1.5 text-[11px] rounded-[6px] transition-all ${state.layout.display === d ? 'bg-[#242429] shadow-sm font-medium text-white border border-[#3f3f46]' : 'text-gray-500 hover:text-white'}`}
                >{d}</button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-2">Position</label>
            <div className="flex bg-[#121214] rounded-[8px] p-1 border border-[#242429]">
              {['relative', 'absolute', 'fixed', 'sticky'].map(d => (
                <button 
                  key={d} 
                  onClick={() => handleLayoutChange('position', d)}
                  className={`flex-1 py-1.5 text-[11px] rounded-[6px] transition-all ${state.layout.position === d ? 'bg-[#242429] shadow-sm font-medium text-white border border-[#3f3f46]' : 'text-gray-500 hover:text-white'}`}
                >{d.substring(0,3)}</button>
              ))}
            </div>
          </div>

          {(state.layout.display === 'flex' || state.layout.display === 'inline-flex') && (
            <div className="bg-[#121214] p-3 rounded-[8px] border border-[#242429] space-y-4">
              <div>
                <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-2">Direction</label>
                <div className="flex bg-[#0B0B0C] rounded-[8px] p-1 border border-[#242429]">
                  {['row', 'col'].map(d => (
                    <button 
                      key={d} 
                      onClick={() => handleFlexChange('direction', d)}
                      className={`flex-1 py-1.5 text-[11px] rounded-[6px] transition-all ${state.flex.direction === d ? 'bg-[#242429] shadow-sm font-medium text-white' : 'text-gray-500 hover:text-white'}`}
                    >{d.toUpperCase()}</button>
                  ))}
                </div>
              </div>
              
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Justify</label>
                  <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#0B0B0C] text-white" value={state.flex.justify} onChange={e => handleFlexChange('justify', e.target.value)}>
                    <option value="">Default</option>
                    <option value="start">Start</option>
                    <option value="center">Center</option>
                    <option value="end">End</option>
                    <option value="between">Space Between</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Align</label>
                  <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#0B0B0C] text-white" value={state.flex.align} onChange={e => handleFlexChange('align', e.target.value)}>
                    <option value="">Default</option>
                    <option value="start">Start</option>
                    <option value="center">Center</option>
                    <option value="end">End</option>
                    <option value="stretch">Stretch</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Gap</label>
                <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#0B0B0C] text-white" value={state.flex.gap || ''} onChange={e => handleFlexChange('gap', e.target.value)} placeholder="e.g. 4" />
              </div>
            </div>
          )}
        </Section>

        {/* Image Section */}
        {tagName === 'img' && (
          <Section openSection={openSection} setOpenSection={setOpenSection} title="Image Properties" id="image" isModified={!!src}>
            <div className="space-y-3">
              {src && (
                <div className="w-full h-24 bg-[#121214] rounded-lg overflow-hidden border border-[#242429] flex items-center justify-center">
                  <img src={src} alt="Preview" className="max-w-full max-h-full object-contain" />
                </div>
              )}
              <label className="block">
                <span className="block w-full py-2 px-4 bg-[#242429] border border-cohere-coral/30 hover:border-cohere-coral text-cohere-coral text-center text-xs font-bold rounded-lg cursor-pointer hover:bg-[#1A1A1F] transition-colors shadow-sm">
                  Upload from Computer / Brain
                </span>
                <input 
                  type="file" 
                  accept="image/*" 
                  className="hidden" 
                  onChange={async (e) => {
                    const file = e.target.files[0];
                    if (file) {
                      const formData = new FormData();
                      formData.append('image', file);
                      try {
                        const res = await fetch(getApiUrl('/api/upload-image'), {
                          method: 'POST',
                          body: formData
                        });
                        const data = await res.json();
                        if (data.success && data.url) {
                          onUpdateAttr('src', data.url);
                        } else {
                          console.error("Upload failed:", data.error);
                        }
                      } catch (err) {
                        console.error("Upload error:", err);
                      }
                    }
                  }} 
                />
              </label>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1 mt-3">Image Source (URL)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={src || ''} onChange={e => onUpdateAttr('src', e.target.value)} placeholder="https://..." />
            </div>
          </Section>
        )}

        {/* Spacing Section */}
        <Section openSection={openSection} setOpenSection={setOpenSection} title="Spacing" id="spacing" isModified={isCategoryModified(state.spacing)}>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Padding All (p-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.spacing.p || ''} onChange={e => handleSpacingChange('p', e.target.value)} placeholder="e.g. 4" />
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Margin All (m-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.spacing.m || ''} onChange={e => handleSpacingChange('m', e.target.value)} placeholder="e.g. 4" />
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Padding X (px-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.spacing.px || ''} onChange={e => handleSpacingChange('px', e.target.value)} placeholder="e.g. 4" />
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Padding Y (py-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.spacing.py || ''} onChange={e => handleSpacingChange('py', e.target.value)} placeholder="e.g. 4" />
            </div>
          </div>
        </Section>

        {/* Appearance Section */}
        <Section openSection={openSection} setOpenSection={setOpenSection} title="Appearance" id="appearance" isModified={isCategoryModified(state.appearance)}>
          <ColorPicker label="Background Color" value={state.appearance.bgColor} onChange={val => handleAppearanceChange('bgColor', val)} />
          <ColorPicker label="Text Color" value={state.appearance.textColor} onChange={val => handleAppearanceChange('textColor', val)} />
          
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Rounded</label>
              <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.appearance.rounded || ''} onChange={e => handleAppearanceChange('rounded', e.target.value)}>
                <option value="">None</option>
                <option value="DEFAULT">Default</option>
                <option value="sm">Small</option>
                <option value="md">Medium</option>
                <option value="lg">Large</option>
                <option value="xl">XL</option>
                <option value="full">Full</option>
              </select>
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Shadow</label>
              <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.appearance.shadow || ''} onChange={e => handleAppearanceChange('shadow', e.target.value)}>
                <option value="">None</option>
                <option value="DEFAULT">Default</option>
                <option value="sm">Small</option>
                <option value="md">Medium</option>
                <option value="lg">Large</option>
                <option value="xl">XL</option>
                <option value="2xl">2XL</option>
                <option value="inner">Inner</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1 mt-2">Opacity</label>
            <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.appearance.opacity || ''} onChange={e => handleAppearanceChange('opacity', e.target.value)} placeholder="0-100" />
          </div>
        </Section>
        
        {/* Sizing Section */}
        <Section openSection={openSection} setOpenSection={setOpenSection} title="Sizing" id="sizing" isModified={isCategoryModified(state.sizing)}>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Width (w-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.sizing.w || ''} onChange={e => handleSizingChange('w', e.target.value)} placeholder="e.g. full, fit, 64" />
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Height (h-)</label>
              <input type="text" className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.sizing.h || ''} onChange={e => handleSizingChange('h', e.target.value)} placeholder="e.g. full, 64" />
            </div>
          </div>
        </Section>
        
        {/* Typography Section */}
        <Section openSection={openSection} setOpenSection={setOpenSection} title="Typography" id="typography" isModified={isCategoryModified(state.typography)}>
          <div className="grid grid-cols-2 gap-3">
             <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Size</label>
              <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.typography.fontSize || ''} onChange={e => handleTypographyChange('fontSize', e.target.value)}>
                {!state.typography.fontSize && inheritedState.typography.fontSize ? (
                  <option value="" className="italic text-gray-500">Inherited ({inheritedState.typography.fontSize})</option>
                ) : (
                  <option value="">Default</option>
                )}
                <option value="xs">Extra Small</option>
                <option value="sm">Small</option>
                <option value="base">Base</option>
                <option value="lg">Large</option>
                <option value="xl">XL</option>
                <option value="2xl">2XL</option>
                <option value="3xl">3XL</option>
                <option value="4xl">4XL</option>
                <option value="5xl">5XL</option>
              </select>
            </div>
            <div>
              <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Weight</label>
              <select className="w-full p-2 border border-[#242429] rounded-[8px] text-xs outline-none focus:border-cohere-action focus:ring-1 focus:ring-cohere-action/20 transition-all bg-[#121214] text-white" value={state.typography.fontWeight || ''} onChange={e => handleTypographyChange('fontWeight', e.target.value)}>
                {!state.typography.fontWeight && inheritedState.typography.fontWeight ? (
                  <option value="" className="italic text-gray-500">Inherited ({inheritedState.typography.fontWeight})</option>
                ) : (
                  <option value="">Default</option>
                )}
                <option value="thin">Thin</option>
                <option value="normal">Normal</option>
                <option value="medium">Medium</option>
                <option value="semibold">Semibold</option>
                <option value="bold">Bold</option>
                <option value="extrabold">Extra Bold</option>
              </select>
            </div>
          </div>
          <div className="mt-3">
             <label className="block text-[10px] uppercase font-mono tracking-wide text-gray-500 mb-1">Text Alignment</label>
             <div className="flex bg-[#121214] rounded-[8px] p-1 border border-[#242429]">
              {['left', 'center', 'right', 'justify'].map(d => (
                <button 
                  key={d} 
                  onClick={() => handleTypographyChange('textAlign', d)}
                  className={`flex-1 py-1.5 text-[11px] rounded-[6px] transition-all ${state.typography.textAlign === d ? 'bg-[#242429] shadow-sm font-medium text-white border border-[#3f3f46]' : 'text-gray-500 hover:text-white'}`}
                >{d.substring(0,1).toUpperCase()}</button>
              ))}
            </div>
          </div>
        </Section>
        
      </div>

      {/* Advanced Tailwind (SB-37) */}
      <div className="p-3 bg-[#0B0B0C] border-t border-[#242429] shrink-0">
        <button 
          onClick={() => setShowAdvanced(!showAdvanced)} 
          className="w-full flex justify-between items-center text-[10px] uppercase font-mono tracking-wide text-gray-400 hover:text-white transition-colors"
        >
          <span className="flex items-center gap-1.5">
            <span>Advanced Tailwind</span>
            <span className="text-gray-500 font-normal lowercase">({className ? className.trim().split(/\s+/).filter(Boolean).length : 0} classes)</span>
          </span>
          <svg className={`w-3 h-3 transform transition-transform duration-200 ${showAdvanced ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" /></svg>
        </button>
        {showAdvanced && (
          <div className="mt-2.5">
            <textarea 
              className="w-full bg-[#121214] border border-[#242429] rounded-[8px] p-2.5 text-[11px] text-gray-300 h-24 focus:border-cohere-coral focus:outline-none font-mono"
              value={className || ''}
              onChange={(e) => handleRawClassChange(e.target.value)}
              spellCheck="false"
              placeholder="Tailwind classes..."
            />
          </div>
        )}
      </div>
    </div>
  );
}

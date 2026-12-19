import React, { useState } from 'react';
import { useCanvas } from '../store/CanvasContext';

export default function CanvasInspector() {
  const { state, dispatch } = useCanvas();
  const [activeTab, setActiveTab] = useState('TOOLS');
  const [activeSubTab, setActiveSubTab] = useState('Adjust');

  const { selectedType } = state.selectionState;

  // Determine selection bar color and label
  let selectionColor = 'bg-gray-500';
  let selectionLabel = 'Canvas';
  
  if (selectedType === 'image') {
    selectionColor = 'bg-blue-500';
    selectionLabel = 'Image selected';
  } else if (selectedType === 'text') {
    selectionColor = 'bg-purple-500';
    selectionLabel = 'Text selected';
  } else if (selectedType === 'shape') {
    selectionColor = 'bg-teal-500';
    selectionLabel = 'Shape selected';
  }

  return (
    <div className="w-80 shrink-0 bg-[#141414] border-l border-white/5 flex flex-col z-20 pb-20">
      
      {/* Header */}
      <div className="p-4 pb-0 flex flex-col gap-3">
        <div className="flex justify-between items-center text-sm font-semibold text-white/80">
          <div className="flex items-center gap-2">
            <span className="text-white/40">{'>'}</span> Canvas Inspector
          </div>
          <span className="text-emerald-400">⚡</span>
        </div>
        
        {/* Selection Indicator Bar */}
        <div className="flex items-center gap-2">
          <div className={`h-1 flex-1 ${selectionColor} rounded-full`}></div>
          <span className="text-xs text-white/60 w-24 text-right">{selectionLabel}</span>
        </div>

        {/* Tabs */}
        <div className="flex text-xs font-bold tracking-wider mt-2">
          {['LAYERS', 'TOOLS', 'PRESETS'].map(tab => (
            <button 
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`flex-1 pb-2 ${activeTab === tab ? `text-white border-b-2 border-${selectionColor.split('-')[1]}-500` : 'text-white/40 border-b border-white/5 hover:text-white/80'}`}
              style={activeTab === tab ? { borderColor: getHexFromTailwindColor(selectionColor) } : {}}
            >
              {tab === 'TOOLS' ? 'CONTEXT' : tab}
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 custom-scrollbar">
        {activeTab === 'LAYERS' && <LayersTab />}
        {activeTab === 'TOOLS' && <ContextToolsTab selectedType={selectedType} activeSubTab={activeSubTab} setActiveSubTab={setActiveSubTab} />}
        {activeTab === 'PRESETS' && <PresetsTab />}
      </div>

      {/* Temp debugging buttons to change selection */}
      <div className="p-4 border-t border-white/5 bg-[#1a1a1c] flex flex-wrap gap-2 justify-center shrink-0">
        <div className="w-full text-[10px] text-white/30 text-center uppercase tracking-widest mb-1">Debug Selection Context</div>
        <button className="text-[10px] px-2 py-1 bg-white/10 rounded" onClick={() => dispatch({type: 'SET_SELECTION', payload: {id: null, type: null}})}>None</button>
        <button className="text-[10px] px-2 py-1 bg-blue-500/20 text-blue-300 rounded" onClick={() => dispatch({type: 'SET_SELECTION', payload: {id: 1, type: 'image'}})}>Image</button>
        <button className="text-[10px] px-2 py-1 bg-purple-500/20 text-purple-300 rounded" onClick={() => dispatch({type: 'SET_SELECTION', payload: {id: 2, type: 'text'}})}>Text</button>
        <button className="text-[10px] px-2 py-1 bg-teal-500/20 text-teal-300 rounded" onClick={() => dispatch({type: 'SET_SELECTION', payload: {id: 3, type: 'shape'}})}>Shape</button>
      </div>

    </div>
  );
}

// Helper for exact hex mapping if tailwind dynamic class won't work in style prop easily
function getHexFromTailwindColor(twColor) {
  if(twColor.includes('blue')) return '#3b82f6';
  if(twColor.includes('purple')) return '#a855f7';
  if(twColor.includes('teal')) return '#14b8a6';
  return '#6b7280'; // gray
}

// Subcomponents
function LayersTab() {
  return (
    <div className="flex flex-col gap-4 text-sm text-white/70">
       <input type="text" placeholder="Search layers..." className="w-full bg-white/5 border border-white/10 rounded p-2 text-xs focus:outline-none" />
       <div className="flex justify-between items-center border-b border-white/10 pb-2">
         <div className="flex gap-2">
           <div className="w-4 h-4 border border-white/40"></div>
           <div className="w-4 h-4 border border-dashed border-white/40"></div>
         </div>
         <span className="text-white/40">🗑</span>
       </div>
       <div className="flex justify-between items-center text-xs">
         <span>Mode: <span className="text-white">Normal ▾</span></span>
       </div>
       <div className="flex justify-between items-center text-xs">
         <span className="mr-2">Opacity:</span>
         <input type="range" className="flex-1 mr-2" />
         <span>100%</span>
       </div>
       <div className="mt-4 text-center text-white/30 text-xs italic">
         Nothing here yet — add an element to the canvas
       </div>
    </div>
  );
}

function ContextToolsTab({ selectedType, activeSubTab, setActiveSubTab }) {
  // If no selection, show canvas brand stuff
  if (!selectedType) {
    return (
      <div className="flex flex-col gap-6">
        <Section title="CANVAS COLOUR" defaultOpen>
          <div className="flex items-center gap-2 text-xs text-white/80">
            <span>Background:</span>
            <div className="w-6 h-6 rounded bg-[#0A0A0A] border border-white/20"></div>
            <span className="font-mono text-white/50">#0A0A0A</span>
          </div>
        </Section>
        <Section title="BRAND COLOURS" defaultOpen>
          <div className="flex flex-col gap-2 text-xs text-white/80">
             <ColorRow label="Primary" color="#BAFF00" />
             <ColorRow label="Secondary" color="#FFFFFF" />
             <ColorRow label="Accent" color="#FF3366" />
             <button className="mt-2 text-left text-white/40 hover:text-white underline">Edit brand kit</button>
          </div>
        </Section>
      </div>
    );
  }

  // Determine subtabs
  let subtabs = [];
  if (selectedType === 'image') subtabs = ['Adjust', 'Filter', 'Color', 'FX'];
  if (selectedType === 'text') subtabs = ['Type', 'Color', 'FX'];
  if (selectedType === 'shape') subtabs = ['Color', 'FX'];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3 text-xs text-white/40 border-b border-white/5 pb-2">
        {subtabs.map(tab => (
          <span 
            key={tab} 
            className={`cursor-pointer ${activeSubTab === tab ? `text-white border-b-2 border-${getHexFromTailwindColor(selectedType === 'image' ? 'blue' : selectedType === 'text' ? 'purple' : 'teal')} pb-[9px] -mb-[9px]` : 'hover:text-white/80'}`}
            onClick={() => setActiveSubTab(tab)}
          >
            {tab}
          </span>
        ))}
      </div>

      <div className="mt-2">
        {/* Render tools based on subtab */}
        {activeSubTab === 'Adjust' && selectedType === 'image' && (
          <Section title="TONE" defaultOpen>
            <div className="grid grid-cols-3 gap-2">
              <ToolTile icon="☀" label="Brightness" />
              <ToolTile icon="▦" label="Levels" />
              <ToolTile icon="◜" label="Curves" />
              <ToolTile icon="◎" label="Exposure" />
              <ToolTile icon="◑" label="Shadows" />
            </div>
          </Section>
        )}
        {activeSubTab === 'Type' && selectedType === 'text' && (
          <div className="text-white/50 text-xs text-center py-8">Typography tools here</div>
        )}
        {/* Placeholder for other views */}
        {activeSubTab !== 'Adjust' && activeSubTab !== 'Type' && (
           <div className="text-white/30 text-xs italic py-4">Tools for {activeSubTab} will appear here.</div>
        )}
      </div>
    </div>
  );
}

function Section({ title, defaultOpen, children }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex justify-between items-center cursor-pointer text-xs font-bold tracking-wider text-white/50" onClick={() => setOpen(!open)}>
        <span>{title}</span>
        <span className="text-[10px]">{open ? '▾' : '▸'}</span>
      </div>
      {open && <div className="mt-1">{children}</div>}
    </div>
  );
}

function ToolTile({ icon, label }) {
  const [expanded, setExpanded] = useState(false);

  if (expanded) {
    return (
      <div className="col-span-3 bg-[#1a1a1c] border border-blue-500 rounded-xl p-3 flex flex-col gap-3">
        <div className="flex justify-between items-center">
          <span className="text-xs font-bold text-white">{label}</span>
          <button onClick={() => setExpanded(false)} className="text-white/40 hover:text-white">✕</button>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="w-16">{label}</span>
          <input type="range" className="flex-1" />
          <span className="w-8 text-right">+20</span>
        </div>
        <div className="flex gap-2 mt-1">
          <button className="flex-1 py-1 bg-white/10 hover:bg-white/20 rounded text-xs">Reset</button>
          <button onClick={() => setExpanded(false)} className="flex-1 py-1 bg-blue-500 text-white rounded text-xs">Apply</button>
        </div>
      </div>
    );
  }

  return (
    <div onClick={() => setExpanded(true)} className="bg-[#1a1a1c] hover:bg-[#1e1e1e] border border-white/5 hover:border-white/20 rounded-xl aspect-square flex flex-col items-center justify-center gap-2 cursor-pointer transition-colors group">
      <div className="text-xl text-white/70 group-hover:text-white">{icon}</div>
      <div className="text-[10px] text-white/50 group-hover:text-white/80 text-center leading-tight">{label}</div>
    </div>
  );
}

function ColorRow({ label, color }) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-16">{label}:</span>
      <div className="w-4 h-4 rounded-sm border border-white/20" style={{ backgroundColor: color }}></div>
    </div>
  );
}

function PresetsTab() {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3 text-[11px] font-medium text-white/40 pb-2 border-b border-white/5">
        <span className="text-white">Palettes</span>
        <span className="hover:text-white cursor-pointer">Typography</span>
        <span className="hover:text-white cursor-pointer">Logos</span>
        <span className="hover:text-white cursor-pointer">Styles</span>
      </div>
      
      <input type="text" placeholder="Search palettes..." className="w-full bg-white/5 border border-white/10 rounded p-2 text-xs focus:outline-none text-white" />
      
      <div className="flex gap-2 text-[10px] text-white/50 flex-wrap items-center">
        <span className="text-white/30 font-bold tracking-widest mr-1">MOOD</span>
        <span className="bg-white/10 px-2 py-0.5 rounded cursor-pointer hover:text-white transition-colors">Warm</span>
        <span className="bg-white/10 px-2 py-0.5 rounded cursor-pointer hover:text-white transition-colors">Cool</span>
        <span className="bg-white/10 px-2 py-0.5 rounded cursor-pointer hover:text-white transition-colors">Neutral</span>
      </div>

      <div className="flex flex-col gap-1 mt-2">
        <PaletteRow name="Aura Portal" desc="Dark, cosmic" colors={['#1a0b2e', '#4c1d95', '#7c3aed', '#c4b5fd', '#f5f3ff']} />
        <PaletteRow name="Midnight Luxe" desc="Dark, opulent" colors={['#0f172a', '#1e293b', '#fbbf24', '#f59e0b', '#d97706']} />
        <PaletteRow name="Neon Nights" desc="Dark, electric" colors={['#09090b', '#71717a', '#fdf4ff', '#f0abfc', '#c026d3']} />
      </div>
      
      <button className="text-xs text-white/40 hover:text-white mt-4 flex items-center justify-center border border-white/10 py-2 rounded border-dashed transition-colors hover:border-white/30">+ Create palette</button>
    </div>
  );
}

function PaletteRow({ name, desc, colors }) {
  return (
    <div className="flex items-center gap-3 p-2 hover:bg-white/5 rounded cursor-pointer group transition-colors">
      <div className="flex gap-[1px]">
        {colors.map((c, i) => <div key={i} className="w-3 h-3 rounded-full" style={{ backgroundColor: c }}></div>)}
      </div>
      <div className="flex-1 flex justify-between items-center text-xs">
        <span className="text-white/80 group-hover:text-white">{name}</span>
        <span className="text-white/30 text-[10px]">{desc}</span>
      </div>
      <span className="text-white/20 group-hover:text-white opacity-0 group-hover:opacity-100 transition-opacity">⋮</span>
    </div>
  );
}

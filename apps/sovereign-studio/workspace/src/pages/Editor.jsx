import React, { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useCanvas } from '../store/CanvasContext';
import { LayoutTemplate, Shapes, Type, Palette, UploadCloud, Image as ImageIcon, FolderClosed } from 'lucide-react';
import CanvasInspector from '../components/CanvasInspector';

export default function Editor() {
  const { state } = useCanvas();
  const location = useLocation();
  const intent = location.state?.intent || 'Untitled Design';

  const [isTrayExpanded, setTrayExpanded] = useState(false);

  return (
    <div className="flex-1 bg-[#0b0b0c] flex flex-col h-screen overflow-hidden text-white font-sans">
      {/* Top Bar */}
      <header className="flex justify-between items-center h-14 px-4 border-b border-white/5 bg-[#0b0b0c] z-10 shrink-0">
        <div className="text-sm font-medium tracking-wide">
          <span className="text-white/50">logomind / canvas / </span>
          <span className="text-white cursor-pointer hover:underline">{intent}</span>
        </div>
        <div className="flex gap-2">
          <button className="text-xs font-semibold px-4 py-1.5 bg-white/5 hover:bg-white/10 rounded-md transition-colors">Sidekick</button>
          <button className="text-xs font-semibold px-4 py-1.5 bg-white/5 hover:bg-white/10 rounded-md transition-colors">Restore Panel</button>
        </div>
      </header>

      {/* Main Body */}
      <div className="flex flex-1 overflow-hidden relative">
        
        {/* Left Module Tray */}
        <div className={`flex shrink-0 border-r border-white/5 bg-[#0b0b0c] transition-all duration-300 ${isTrayExpanded ? 'w-72' : 'w-14'}`}>
          <div className="w-14 shrink-0 flex flex-col items-center py-4 gap-4 border-r border-white/5 bg-[#121214]">
            <TrayIcon icon={LayoutTemplate} label="Templates" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={Shapes} label="Elements" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={Type} label="Text" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={Palette} label="Brand" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={UploadCloud} label="Uploads" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={ImageIcon} label="Photos" onClick={() => setTrayExpanded(true)} />
            <TrayIcon icon={FolderClosed} label="Folders" onClick={() => setTrayExpanded(true)} />
          </div>
          {/* Expanded Tray Content */}
          <div className={`flex-1 flex flex-col overflow-hidden ${isTrayExpanded ? 'opacity-100' : 'opacity-0'} transition-opacity`}>
             <div className="p-4 flex justify-between items-center border-b border-white/5">
                <h3 className="font-semibold text-sm">Library</h3>
                <button onClick={() => setTrayExpanded(false)} className="text-white/50 hover:text-white">✕</button>
             </div>
             <div className="p-4 overflow-y-auto">
               <p className="text-xs text-white/50">Select a module from the left to view contents.</p>
             </div>
          </div>
        </div>

        {/* Canvas Area */}
        <div className="flex-1 flex flex-col relative overflow-hidden bg-[#1a1a1c] items-center justify-center">
          
          {/* Floating Shape Toolbar (Placeholder) */}
          <div className="absolute top-4 bg-[#121214] border border-white/10 px-4 py-2 rounded-xl flex gap-3 shadow-xl z-10">
             <div className="text-xs font-mono text-white/50 flex items-center">Floating Tools</div>
          </div>

          {/* Actual Canvas Container */}
          <div className="relative shadow-2xl bg-white w-[500px] h-[500px] flex items-center justify-center">
             {/* 8x8 Grid overlay */}
             <div className="absolute inset-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI4IiBoZWlnaHQ9IjgiPgo8cmVjdCB3aWR0aD0iOCIgaGVpZ2h0PSI4IiBmaWxsPSJub25lIi8+CjxjaXJjbGUgY3g9IjEiIGN5PSIxIiByPSIwLjUiIGZpbGw9IiNlNWU1ZTUiLz4KPC9zdmc+')] opacity-50 pointer-events-none"></div>
             
             {/* Empty State Ghost Text */}
             {state.elementsState.length === 0 && (
                <span className="text-black/20 text-sm font-medium z-10 pointer-events-none">Start designing, or describe your idea below</span>
             )}
          </div>

          {/* Canvas Resize Pill */}
          <div className="absolute bottom-20 bg-[#121214] border border-white/10 px-4 py-1.5 rounded-full text-xs font-medium text-white/80 shadow-lg cursor-pointer hover:bg-[#1a1a1c] transition-colors">
            Logo · 500×500
          </div>
        </div>

        {/* Aura Dock */}
        <CanvasInspector />

      </div>
      
      {/* Status Bar */}
      <footer className="h-8 shrink-0 bg-[#0b0b0c] border-t border-white/5 flex items-center justify-between px-4 text-xs font-medium text-white/40 z-10">
        <div className="flex gap-4">
          <span className="hover:text-white cursor-pointer">100%</span>
          <span className="hover:text-white cursor-pointer">✎ Rulers</span>
          <span className="hover:text-white cursor-pointer">⊞ Snap</span>
          <span className="hover:text-white cursor-pointer">⊟ Grid</span>
        </div>
        <div className="flex gap-4 items-center">
          <span>{state.canvasState.format}</span>
          <span>{state.canvasState.width}×{state.canvasState.height}</span>
          <span className="flex items-center gap-1"><span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> READY</span>
        </div>
      </footer>
    </div>
  );
}

function TrayIcon({ icon: Icon, label, onClick }) {
  return (
    <button onClick={onClick} className="p-2.5 text-white/50 hover:text-white hover:bg-white/5 rounded-lg transition-colors group relative">
      <Icon size={20} strokeWidth={1.5} />
      {/* Tooltip */}
      <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 px-2 py-1 bg-black text-white text-xs rounded opacity-0 pointer-events-none group-hover:opacity-100 whitespace-nowrap z-50">
        {label}
      </div>
    </button>
  );
}

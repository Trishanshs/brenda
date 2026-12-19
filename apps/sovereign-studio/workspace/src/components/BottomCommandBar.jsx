import React, { useState, useEffect } from 'react';
import { ArrowUp } from 'lucide-react';

export default function BottomCommandBar() {
  const [aiState, setAiState] = useState('ready'); // ready, processing, offline
  const [isCommandPaletteOpen, setCommandPaletteOpen] = useState(false);
  
  const togglePalette = () => setCommandPaletteOpen(!isCommandPaletteOpen);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        togglePalette();
      }
      if (e.key === 'Escape' && isCommandPaletteOpen) {
        setCommandPaletteOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isCommandPaletteOpen]);

  const handleInputChange = (e) => {
    if (e.target.value === '/') {
      setCommandPaletteOpen(true);
      e.target.value = '';
    }
  }

  return (
    <>
      {/* Bottom Fixed Bar */}
      <div className="fixed bottom-6 left-1/2 -translate-x-1/2 w-full max-w-3xl z-40 px-4">
        <div className="bg-[#1a1a1c] border border-white/10 rounded-2xl shadow-2xl flex items-center p-2 pl-4 pr-3">
          
          {/* AI Status Indicator */}
          <div className="flex items-center justify-center mr-3" title={`AI Status: ${aiState}`}>
            <div className={`w-2.5 h-2.5 rounded-full ${aiState === 'ready' ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)] animate-pulse' : aiState === 'processing' ? 'bg-amber-500 animate-pulse' : 'bg-gray-500'}`}></div>
          </div>
          
          {/* Input */}
          <input 
            type="text" 
            onChange={handleInputChange}
            placeholder={aiState === 'processing' ? "Working on it..." : "Design something, or type / for commands..."}
            className="flex-1 bg-transparent text-sm text-white placeholder-white/40 focus:outline-none min-w-0 py-2"
          />
          
          {/* Right Actions */}
          <div className="flex items-center gap-2 ml-3">
            <button 
              onClick={togglePalette}
              className="px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/5 text-xs font-mono text-white/60 transition-colors"
            >
              ⌘K
            </button>
            <button className="p-2 rounded-lg bg-white/10 hover:bg-white/20 text-white transition-colors">
              <ArrowUp size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Command Palette Overlay */}
      {isCommandPaletteOpen && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[100] flex items-center justify-center p-4">
          <div className="bg-[#121214] border border-white/10 w-full max-w-xl rounded-2xl shadow-2xl overflow-hidden flex flex-col" onClick={e => e.stopPropagation()}>
            <div className="p-4 border-b border-white/5 flex items-center">
              <span className="text-white/40 mr-3 font-mono">/</span>
              <input 
                type="text" 
                autoFocus
                placeholder="Search commands..." 
                className="flex-1 bg-transparent text-white focus:outline-none text-lg"
              />
              <button onClick={() => setCommandPaletteOpen(false)} className="text-white/40 hover:text-white text-xs px-2 py-1 bg-white/5 rounded">✕</button>
            </div>
            
            <div className="max-h-[60vh] overflow-y-auto p-2 pb-4">
              <div className="px-3 py-2 text-xs font-bold text-white/30 tracking-wider">DESIGN</div>
              <CommandItem cmd="/new [format]" desc="New canvas" />
              <CommandItem cmd="/template [query]" desc="Apply template" />
              <CommandItem cmd="/restyle" desc="Cycle 3 variants" />
              
              <div className="px-3 py-2 text-xs font-bold text-white/30 tracking-wider mt-2">CANVAS</div>
              <CommandItem cmd="/resize [format]" desc="Resize canvas" />
              <CommandItem cmd="/grid" desc="Toggle grid" />
              <CommandItem cmd="/rulers" desc="Toggle rulers" />
              <CommandItem cmd="/snap" desc="Toggle snap guides" />

              <div className="px-3 py-2 text-xs font-bold text-white/30 tracking-wider mt-2">TOOLS</div>
              <CommandItem cmd="/brightness" desc="Open Brightness tool" />
              <CommandItem cmd="/contrast" desc="Open Contrast tool" />
              <CommandItem cmd="/hue" desc="Open Hue/Sat tool" />
              <CommandItem cmd="/invert" desc="Apply Invert" />

              <div className="px-3 py-2 text-xs font-bold text-white/30 tracking-wider mt-2">EXPORT</div>
              <CommandItem cmd="/export png" desc="Export as PNG" />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

function CommandItem({ cmd, desc }) {
  return (
    <div className="flex justify-between items-center px-3 py-3 rounded-xl hover:bg-white/5 cursor-pointer group transition-colors">
      <span className="text-white font-mono text-sm">{cmd}</span>
      <span className="text-white/40 text-sm group-hover:text-white/60">{desc}</span>
    </div>
  );
}

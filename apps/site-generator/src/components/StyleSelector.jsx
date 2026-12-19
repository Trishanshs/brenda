import { useState } from 'react';
import { STYLE_SYSTEMS } from '../data/styles.js';

export default function StyleSelector({ selectedStyle, onSelectStyle, compact = false }) {
  const [showDetails, setShowDetails] = useState(false);
  const activeConfig = STYLE_SYSTEMS[selectedStyle] || STYLE_SYSTEMS.auto;

  return (
    <div className="space-y-2 border-t pt-3" style={{ borderColor: 'var(--sa-border)' }}>
      {/* Style System Selector Header & Buttons */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 overflow-x-auto pt-1 pb-2 px-1 text-xs no-scrollbar">
          <span className="text-[11px] font-mono flex items-center gap-1 shrink-0 mr-1" style={{ color: 'var(--sa-text-muted)' }}>
            <span>Style:</span>
          </span>
          {Object.values(STYLE_SYSTEMS).map((sys) => {
            const isSelected = selectedStyle === sys.id;
            return (
              <button
                key={sys.id}
                type="button"
                onClick={() => onSelectStyle(sys.id)}
                className="relative flex flex-col items-center gap-1.5 p-2 rounded-lg transition-all shrink-0 w-24 group border"
                style={{
                  backgroundColor: isSelected ? 'var(--sa-primary-soft)' : 'transparent',
                  borderColor: isSelected ? 'var(--sa-primary)' : 'transparent',
                  opacity: isSelected ? 1 : 0.72,
                }}
                title={`${sys.codename} — ${sys.bestFit || 'Adaptive style system'}`}
              >
                {sys.palette ? (
                  <div
                    className="w-full h-12 border relative overflow-hidden flex flex-col p-1.5 gap-1 transition-transform group-hover:scale-[1.03]"
                    style={{
                      backgroundColor: sys.palette.background || sys.palette.background_light || '#ffffff',
                      borderColor: sys.palette.border || 'var(--sa-border)',
                      borderRadius: sys.tokens?.radius_card || '6px'
                    }}
                  >
                    <div className="w-full flex items-center justify-between">
                      <div className="w-2 h-2 rounded-full" style={{ backgroundColor: sys.palette.primary || '#ccc' }}></div>
                      <div className="w-6 h-1 rounded-full opacity-30" style={{ backgroundColor: sys.palette.text || sys.palette.primary || '#000' }}></div>
                    </div>
                    <div className="w-full flex-1 flex gap-1 mt-0.5">
                      <div className="w-1/3 h-full opacity-20" style={{ backgroundColor: sys.palette.text || '#000', borderRadius: sys.tokens?.radius_button || '4px' }}></div>
                      <div className="w-2/3 h-full flex flex-col gap-0.5">
                        <div className="w-full h-1 opacity-50 rounded-full" style={{ backgroundColor: sys.palette.text || '#000' }}></div>
                        <div className="w-3/4 h-1 opacity-30 rounded-full" style={{ backgroundColor: sys.palette.text || '#000' }}></div>
                        <div className="mt-auto w-full h-2 border" style={{ backgroundColor: sys.palette.accent || sys.palette.secondary || sys.palette.primary || '#ccc', borderColor: sys.palette.border || 'transparent', borderRadius: sys.tokens?.radius_button || '4px' }}></div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div
                    className="w-full h-12 border rounded-md flex items-center justify-center group-hover:scale-[1.03] transition-transform"
                    style={{ borderColor: 'var(--sa-border)', backgroundColor: 'var(--sa-bg-elevated)' }}
                  >
                    <span className="text-lg">{sys.icon}</span>
                  </div>
                )}
                <span
                  className="text-[10px] text-center leading-tight"
                  style={{
                    color: isSelected ? 'var(--sa-text-main)' : 'var(--sa-text-muted)',
                    fontWeight: isSelected ? 600 : 500,
                  }}
                >
                  {sys.codename}
                </span>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => setShowDetails(!showDetails)}
          className="text-[11px] transition-colors flex items-center gap-1 shrink-0 ml-1 font-mono px-2 py-1 rounded-md border"
          style={{
            color: 'var(--sa-text-muted)',
            borderColor: 'var(--sa-border)',
            backgroundColor: 'var(--sa-bg-header)',
          }}
          title="View active style system rules"
        >
          <span>{showDetails ? 'Hide Rules' : 'System Info'}</span>
        </button>
      </div>

      {/* Expanded Active Style System Info Card */}
      {showDetails && (
        <div
          className="p-3 border rounded-lg text-xs space-y-2 transition-all text-left"
          style={{
            backgroundColor: 'var(--sa-bg-header)',
            borderColor: 'var(--sa-border)',
          }}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold" style={{ color: 'var(--sa-text-main)' }}>
              <span className="text-sm">{activeConfig.icon}</span>
              <span>{activeConfig.name}</span>
              <span
                className="px-2 py-0.5 rounded text-[10px] font-mono border"
                style={{
                  backgroundColor: 'var(--sa-primary-soft)',
                  color: 'var(--sa-primary)',
                  borderColor: 'var(--sa-primary)',
                }}
              >
                {activeConfig.codename}
              </span>
            </div>
            {activeConfig.bestFit && (
              <span className="text-[10px] font-mono hidden sm:inline" style={{ color: 'var(--sa-text-muted)' }}>
                Target: {activeConfig.bestFit}
              </span>
            )}
          </div>

          {activeConfig.tokens && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t text-[11px]" style={{ borderColor: 'var(--sa-border)' }}>
              <div>
                <span className="block text-[10px] uppercase font-mono" style={{ color: 'var(--sa-text-muted)' }}>Radius</span>
                <span className="font-medium" style={{ color: 'var(--sa-text-main)' }}>{activeConfig.tokens.radius_button} (btn)</span>
              </div>
              <div>
                <span className="block text-[10px] uppercase font-mono" style={{ color: 'var(--sa-text-muted)' }}>Shadow</span>
                <span className="font-medium" style={{ color: 'var(--sa-text-main)' }}>{activeConfig.tokens.shadow}</span>
              </div>
              <div>
                <span className="block text-[10px] uppercase font-mono" style={{ color: 'var(--sa-text-muted)' }}>Fonts</span>
                <span className="font-medium" style={{ color: 'var(--sa-text-main)' }}>{activeConfig.typography?.display_font || 'Inter'}</span>
              </div>
              <div>
                <span className="block text-[10px] uppercase font-mono" style={{ color: 'var(--sa-text-muted)' }}>Palette</span>
                <div className="flex items-center gap-1 mt-0.5">
                  {activeConfig.palette && Object.values(activeConfig.palette).slice(0, 4).map((c, i) => (
                    <span key={i} className="w-3 h-3 rounded-full border" style={{ backgroundColor: c, borderColor: 'var(--sa-border)' }} />
                  ))}
                </div>
              </div>
            </div>
          )}

          <p className="text-[11px] leading-relaxed pt-1 border-t" style={{ color: 'var(--sa-text-muted)', borderColor: 'var(--sa-border)' }}>
            {activeConfig.prompt_modifier}
          </p>
        </div>
      )}
    </div>
  );
}

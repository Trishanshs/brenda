import { useState, useRef, useEffect } from 'react';

export default function DropdownMenu({ triggerText, triggerIcon, options }) {
  const [isOpen, setIsOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    function handleClickOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    }
    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    } else {
      document.removeEventListener("mousedown", handleClickOutside);
    }
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [isOpen]);

  return (
    <div className="relative inline-block text-left" ref={menuRef}>
      <button 
        onClick={() => setIsOpen(!isOpen)} 
        className="px-3 py-1.5 text-[11px] font-bold text-gray-300 hover:text-white hover:bg-[#121214] rounded-lg transition-colors border border-transparent hover:border-[#242429] flex items-center gap-1 whitespace-nowrap flex-shrink-0"
      >
        {triggerText} {triggerIcon || '▼'}
      </button>
      
      {isOpen && (
        <div className="absolute right-0 mt-2 w-48 origin-top-right rounded-xl bg-[#121214] border border-[#242429] shadow-[0_4px_20px_rgba(0,0,0,0.5)] ring-1 ring-black ring-opacity-5 focus:outline-none z-[100] py-1 overflow-hidden">
          {options.map((option, idx) => {
            if (option.separator) {
              return <div key={`sep-${idx}`} className="h-px w-full bg-[#242429] my-1" />;
            }
            return (
              <button
                key={option.label || idx}
                onClick={() => {
                  setIsOpen(false);
                  option.onClick && option.onClick();
                }}
                disabled={option.disabled}
                className={`w-full text-left px-4 py-2.5 text-[11px] font-bold transition-colors flex items-center justify-between
                  ${option.highlight ? 'bg-cohere-coral text-white hover:bg-cohere-coral/90' : option.danger ? 'text-red-400 hover:bg-red-500/10 hover:text-red-300' : 'text-gray-300 hover:bg-[#1A1A1D] hover:text-white'}
                  ${option.disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
                `}
              >
                <span>{option.label}</span>
                {option.icon && <span className="ml-2 text-[10px]">{option.icon}</span>}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

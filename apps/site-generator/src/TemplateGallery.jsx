import React, { useState, useEffect } from 'react';
import toolPrompts from './data/tool-prompts.json';
import { getApiUrl } from './config';

export default function TemplateGallery({ onSelectTemplate, onClose, builderMode, onPromptSelect }) {
  const [categories, setCategories] = useState([]);
  const [activeTab, setActiveTab] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = React.useRef(null);

  const fetchCategories = () => {
    fetch(getApiUrl('/api/registry/components'))
      .then(res => res.json())
      .then(data => {
        if (data.success && data.registry.length > 0) {
          setCategories(data.registry);
          // Only set active tab if not already set, or if current tab doesn't exist anymore
          if (!activeTab && data.registry.length > 0) {
            setActiveTab(data.registry[0].category);
          }
        }
        setLoading(false);
      })
      .catch(err => {
        console.error("Failed to load components", err);
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchCategories();
  }, []);

  useEffect(() => {
    queueMicrotask(() => {
      if (builderMode === 'tool' && toolPrompts.length > 0) {
        if (!toolPrompts.find(c => c.category === activeTab)) {
          setActiveTab(toolPrompts[0].category);
        }
      } else if (builderMode === 'website' && categories.length > 0) {
        if (!categories.find(c => c.category === activeTab)) {
          setActiveTab(categories[0].category);
        }
      }
    });
  }, [builderMode, toolPrompts, categories, activeTab]);

  const handleFileUpload = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setUploading(true);
    const reader = new FileReader();
    reader.onload = async (event) => {
      const base64Image = event.target.result;
      try {
        const res = await fetch(getApiUrl('/api/registry/generate-from-image'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ 
            image_base64: base64Image, 
            component_name: file.name.split('.')[0],
            high_quality: true 
          })
        });
        const data = await res.json();
        if (data.success) {
          fetchCategories();
          setActiveTab('user-custom');
        } else {
          alert('Failed to generate template: ' + data.error);
        }
      } catch (err) {
        console.error("Error generating from image", err);
        alert("Error uploading image");
      } finally {
        setUploading(false);
        if (fileInputRef.current) fileInputRef.current.value = '';
      }
    };
    reader.readAsDataURL(file);
  };

  const activeCategory = categories.find(c => c.category === activeTab);

  return (
    <div className="fixed inset-0 z-[100] flex">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-slate-900/50 backdrop-blur-sm" onClick={onClose}></div>
      
      {/* Slide-over panel */}
      <div className="absolute inset-y-0 right-0 w-full max-w-5xl bg-white shadow-2xl flex flex-col transform transition-transform duration-300">
        <div className="flex items-center justify-between px-8 py-8 border-b border-[#e5e7eb]">
          <div>
            <h2 className="text-[32px] display-font tracking-tight text-[#17171c]">
              {builderMode === 'tool' ? 'Internal Tool Templates' : 'Template Library'}
            </h2>
            <p className="text-[#75758a] mt-2 text-[15px]">
              {builderMode === 'tool' 
                ? 'Select a template to generate a fully functional internal tool with database and AI backend bindings.'
                : 'Browse and inject premium layout sections into your canvas.'}
            </p>
          </div>
          <button 
            onClick={onClose}
            className="p-3 text-[#93939f] hover:text-[#17171c] hover:bg-[#f9fafb] rounded-full transition-colors"
          >
            <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar */}
          <div className="w-64 bg-white border-r border-[#e5e7eb] overflow-y-auto p-6 flex flex-col gap-2">
            {builderMode === 'tool' ? (
              // Tool Mode Sidebar
              toolPrompts.map(cat => (
                <button
                  key={cat.category}
                  onClick={() => setActiveTab(cat.category)}
                  className={`text-left px-4 py-2.5 rounded-[12px] text-[15px] font-medium transition-colors border-2 ${
                    activeTab === cat.category 
                      ? 'border-indigo-500 text-[#17171c] shadow-sm' 
                      : 'border-transparent text-[#75758a] hover:bg-[#f9fafb]'
                  }`}
                >
                  {cat.category}
                  <span className={`ml-2 text-[11px] py-0.5 px-2 rounded-full font-mono ${activeTab === cat.category ? 'bg-indigo-500 text-white' : 'bg-[#f2f2f2] text-[#93939f]'}`}>
                    {cat.prompts.length}
                  </span>
                </button>
              ))
            ) : (
              // Website Mode Sidebar
              <>
                {loading && <p className="text-[#93939f]">Loading categories...</p>}
                {categories.map(cat => (
                  <button
                    key={cat.category}
                    onClick={() => setActiveTab(cat.category)}
                    className={`text-left px-4 py-2.5 rounded-[12px] text-[15px] font-medium transition-colors border-2 ${
                      activeTab === cat.category 
                        ? 'border-[#ff7759] text-[#17171c] shadow-sm' 
                        : 'border-transparent text-[#75758a] hover:bg-[#f9fafb]'
                    }`}
                  >
                    {cat.category}
                    <span className={`ml-2 text-[11px] py-0.5 px-2 rounded-full font-mono ${activeTab === cat.category ? 'bg-[#ff7759] text-white' : 'bg-[#f2f2f2] text-[#93939f]'}`}>
                      {cat.components.length}
                    </span>
                  </button>
                ))}

                <div className="mt-auto pt-6 border-t border-[#e5e7eb]">
                  <input 
                    type="file" 
                    accept="image/*" 
                    className="hidden" 
                    ref={fileInputRef} 
                    onChange={handleFileUpload} 
                  />
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                    className={`w-full py-3 px-4 rounded-[12px] font-medium text-[15px] transition-all flex items-center justify-center gap-2 ${
                      uploading 
                        ? 'bg-gray-100 text-gray-400 cursor-not-allowed' 
                        : 'bg-[#1863dc] text-white hover:bg-[#1350b5] shadow-sm hover:shadow-md'
                    }`}
                  >
                    {uploading ? (
                      <>
                        <svg className="animate-spin h-5 w-5 text-gray-400" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        Generating...
                      </>
                    ) : (
                      <>
                        <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                        </svg>
                        Upload Design
                      </>
                    )}
                  </button>
                  <p className="text-[12px] text-[#93939f] mt-2 text-center">Convert images to JSX templates.</p>
                </div>
              </>
            )}
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto p-8 bg-[#f9fafb]">
            {builderMode === 'tool' ? (
              <div className="grid grid-cols-2 gap-6">
                {toolPrompts.find(c => c.category === activeTab)?.prompts?.map((prompt) => (
                  <div 
                    key={prompt.id}
                    onClick={() => {
                      if (onPromptSelect) onPromptSelect(prompt.text);
                      onClose();
                    }}
                    className="group bg-white p-6 border border-[#e5e7eb] rounded-[16px] hover:border-indigo-500 cursor-pointer transition-all shadow-sm hover:shadow-lg flex flex-col gap-4"
                  >
                    <div className="w-10 h-10 rounded-full bg-indigo-50 flex items-center justify-center text-indigo-500 group-hover:scale-110 transition-transform">
                      <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                      </svg>
                    </div>
                    <p className="text-[#4b5563] text-[15px] leading-relaxed">{prompt.text}</p>
                    <div className="mt-auto pt-4 flex items-center gap-2 text-xs font-bold font-mono tracking-wide uppercase text-indigo-600 opacity-0 group-hover:opacity-100 transition-opacity">
                      Use Template
                      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" />
                      </svg>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-6">
                {activeCategory?.components.map((comp) => (
                  <div 
                    key={comp.id}
                    onClick={() => {
                      onSelectTemplate(comp.id);
                      onClose();
                    }}
                    className="group bg-white p-4 border border-[#e5e7eb] rounded-[16px] hover:border-[#1863dc] cursor-pointer transition-all shadow-sm hover:shadow-lg overflow-hidden flex flex-col"
                  >
                    <div className="w-full h-48 bg-gray-100 rounded-[12px] overflow-hidden mb-4 border border-gray-100">
                      <img src={comp.thumb} alt={comp.name} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" onError={(e) => { e.target.src = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMDAlIiBoZWlnaHQ9IjEwMCUiPjxyZWN0IHdpZHRoPSIxMDAlIiBoZWlnaHQ9IjEwMCUiIGZpbGw9IiNlN2U1ZWIiLz48L3N2Zz4='}} />
                    </div>
                    <div className="flex items-center justify-between mt-auto">
                      <h3 className="text-[#212121] font-bold text-[16px] tracking-tight">{comp.name}</h3>
                      <div className="text-xs font-bold font-mono tracking-wide uppercase text-[#1863dc] opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1.5">
                        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>
                        Inject
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

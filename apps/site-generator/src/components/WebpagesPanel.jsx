import React, { useState, useEffect, useCallback } from 'react';
import { File, Plus, LayoutTemplate, Trash2 } from 'lucide-react';
import { getApiUrl } from '../config';

export default function WebpagesPanel({ activePage, setActivePage }) {
  const [pages, setPages] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [newPageName, setNewPageName] = useState('');
  const [newPageRoute, setNewPageRoute] = useState('');

  const fetchPages = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch(getApiUrl('/api/pages'));
      const data = await res.json();
      if (data.success) {
        setPages(data.pages);
        if (!activePage && data.pages.length > 0) {
          setActivePage(data.pages[0].id);
        }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  }, [activePage, setActivePage]);

  useEffect(() => {
    const run = async () => {
      await fetchPages();
    };
    run();
  }, [fetchPages]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newPageName || !newPageRoute) return;

    try {
      const res = await fetch(getApiUrl('/api/pages/create'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pageName: newPageName, routePath: newPageRoute })
      });
      const data = await res.json();
      if (data.success) {
        setIsCreating(false);
        setNewPageName('');
        setNewPageRoute('');
        await fetchPages();
        setActivePage(data.fileName);
      } else {
        alert(data.error);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleDelete = async (e, pageName) => {
    e.stopPropagation(); // prevent clicking the row
    if (pageName === 'Home') {
        alert('Cannot delete Home page');
        return;
    }
    if (confirm(`Are you sure you want to delete ${pageName}?`)) {
        try {
            const res = await fetch(getApiUrl('/api/pages/delete'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ pageName })
            });
            const data = await res.json();
            if (data.success) {
                await fetchPages();
                if (activePage === `pages/${pageName}.jsx`) {
                    setActivePage('pages/Home.jsx');
                    window.dispatchEvent(new CustomEvent('NAVIGATE_PAGE', { detail: '/' }));
                }
            } else {
                alert(data.error);
            }
        } catch (err) {
            console.error(err);
        }
    }
  };

  return (
    <div className="w-full h-full bg-[#0B0B0C] flex flex-col">
      <div className="p-4 border-b border-[#242429] flex justify-between items-center bg-[#0B0B0C]">
        <h2 className="text-xs font-bold uppercase tracking-wider text-gray-500 flex items-center gap-2">
          <LayoutTemplate className="w-4 h-4 text-cohere-coral" />
          Webpages
        </h2>
        <button 
          onClick={() => setIsCreating(true)}
          className="p-1.5 hover:bg-[#121214] border border-transparent hover:border-[#242429] rounded-md transition-colors"
          title="New Page"
        >
          <Plus className="w-4 h-4 text-cohere-coral" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {isCreating && (
          <form onSubmit={handleCreate} className="p-3 bg-[#121214] rounded-lg border border-[#242429] mb-4 animate-in fade-in slide-in-from-top-2">
            <h3 className="text-[10px] font-bold text-gray-400 mb-2 uppercase tracking-wider">Create New Page</h3>
            <input 
              type="text" 
              placeholder="Component (e.g. About)" 
              value={newPageName}
              onChange={(e) => {
                  const val = e.target.value.replace(/[^a-zA-Z0-9]/g, '');
                  setNewPageName(val);
                  setNewPageRoute('/' + val.toLowerCase());
              }}
              className="w-full text-xs px-2 py-2 mb-2 rounded border border-[#242429] bg-[#0B0B0C] text-white focus:outline-none focus:border-cohere-action"
              autoFocus
            />
            <input 
              type="text" 
              placeholder="Route (e.g. /about)" 
              value={newPageRoute}
              onChange={(e) => setNewPageRoute(e.target.value)}
              className="w-full text-xs px-2 py-2 mb-3 rounded border border-[#242429] bg-[#0B0B0C] text-white focus:outline-none focus:border-cohere-action"
            />
            <div className="flex gap-2">
              <button type="submit" className="flex-1 bg-cohere-coral hover:bg-cohere-coral/90 text-white text-xs font-bold py-1.5 rounded transition-colors">
                Create
              </button>
              <button type="button" onClick={() => setIsCreating(false)} className="flex-1 bg-[#242429] hover:bg-[#242429]/80 text-white text-xs font-bold py-1.5 rounded transition-colors">
                Cancel
              </button>
            </div>
          </form>
        )}

        {isLoading ? (
          <div className="p-4 text-xs font-mono text-gray-500 text-center">Loading pages...</div>
        ) : (
          <div className="space-y-2">
            {pages.map((page) => (
              <div 
                key={page.id}
                onClick={() => {
                  setActivePage(page.id);
                  // Dispatch event for App to update iframe
                  window.dispatchEvent(new CustomEvent('NAVIGATE_PAGE', { detail: page.route }));
                }}
                className={`flex items-center justify-between p-2.5 rounded-lg cursor-pointer transition-colors group border
                  ${activePage === page.id 
                    ? 'bg-[#121214] border-cohere-coral text-cohere-coral' 
                    : 'bg-[#121214] border-[#242429] text-gray-300 hover:border-gray-600'
                  }
                `}
              >
                <div className="flex items-center gap-3">
                  <File className={`w-4 h-4 ${activePage === page.id ? 'text-cohere-coral' : 'text-gray-500 group-hover:text-gray-400'}`} />
                  <span className="text-xs font-medium">{page.name}</span>
                </div>
                <div className="flex items-center gap-2">
                    <div className={`text-[10px] px-2 py-0.5 rounded ${activePage === page.id ? 'bg-cohere-coral/10 text-cohere-coral' : 'bg-[#0B0B0C] text-gray-500 opacity-50 group-hover:opacity-100 transition-opacity'}`}>
                    {page.route}
                    </div>
                    {page.name !== 'Home' && (
                        <button 
                            onClick={(e) => handleDelete(e, page.name)}
                            className="opacity-0 group-hover:opacity-100 p-1 text-gray-500 hover:text-red-500 transition-all"
                            title="Delete Page"
                        >
                            <Trash2 className="w-3.5 h-3.5" />
                        </button>
                    )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

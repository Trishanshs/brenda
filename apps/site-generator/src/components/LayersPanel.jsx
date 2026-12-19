import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { ChevronRight, ChevronDown, Package, Type, Link2, Image, Layout, Box, EyeOff, Trash2, Edit2, Code, Smartphone } from 'lucide-react';
import { getApiUrl } from '../config';

const semanticIcons = {
  div: <Box className="w-3.5 h-3.5 text-gray-500" />,
  section: <Layout className="w-3.5 h-3.5 text-indigo-400" />,
  main: <Layout className="w-3.5 h-3.5 text-indigo-400" />,
  article: <Layout className="w-3.5 h-3.5 text-indigo-400" />,
  aside: <Layout className="w-3.5 h-3.5 text-indigo-400" />,
  header: <Layout className="w-3.5 h-3.5 text-indigo-500" />,
  footer: <Layout className="w-3.5 h-3.5 text-indigo-500" />,
  a: <Link2 className="w-3.5 h-3.5 text-blue-400" />,
  p: <Type className="w-3.5 h-3.5 text-gray-400" />,
  span: <Type className="w-3.5 h-3.5 text-gray-400" />,
  h1: <Type className="w-3.5 h-3.5 text-gray-200 font-bold" />,
  h2: <Type className="w-3.5 h-3.5 text-gray-200 font-bold" />,
  h3: <Type className="w-3.5 h-3.5 text-gray-200 font-bold" />,
  img: <Image className="w-3.5 h-3.5 text-emerald-400" />,
  button: <Package className="w-3.5 h-3.5 text-cohere-coral" />,
  default: <Code className="w-3.5 h-3.5 text-gray-500" />
};

function LayerNode({ node, depth = 0, selectedAstId, onSelect, onRename, onHide, onDelete, onReorder, onContextMenu, showAll }) {
  const [isExpanded, setIsExpanded] = useState(true);
  const [isHovered, setIsHovered] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [editName, setEditName] = useState(node.displayName || '');
  const [dragOver, setDragOver] = useState(false);
  const rowRef = React.useRef(null);

  const hasChildren = node.children && node.children.length > 0;
  const isSelected = selectedAstId === node.astId;
  const hasResponsiveOverrides = node.className && (node.className.includes('md:') || node.className.includes('lg:') || node.className.includes('sm:') || node.className.includes('max-'));

  const icon = semanticIcons[node.tagName] || semanticIcons.default;
  
  // SB-20 label priority: custom name (aria-label) > section name (data-section) > text content > tag name
  const displayName = useMemo(() => {
    if (node.displayName) return node.displayName;
    if (node.sectionName) return node.sectionName;
    if (node.textContent) {
      const text = node.textContent.trim();
      const truncated = text.length > 24 ? text.slice(0, 24) + '…' : text;
      return truncated;
    }
    return node.tagName.charAt(0).toUpperCase() + node.tagName.slice(1);
  }, [node.displayName, node.sectionName, node.textContent, node.tagName]);

  const isHidden = node.className && node.className.includes('hidden');

  // SB-22 Auto scroll-into-view
  useEffect(() => {
    if (isSelected && rowRef.current) {
      rowRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }, [isSelected]);

  // SB-22 Auto-expand ancestors when a child is selected
  useEffect(() => {
    const hasSelectedChild = (n) => {
      if (!n || !n.children) return false;
      return n.children.some(c => c.astId === selectedAstId || hasSelectedChild(c));
    };
    if (hasSelectedChild(node)) {
      setIsExpanded(true);
    }
  }, [selectedAstId, node]);

  const handleRenameSubmit = (e) => {
    e.preventDefault();
    if (editName.trim() !== node.displayName) {
      onRename(node.astId, editName.trim());
    }
    setIsEditing(false);
  };

  return (
    <div>
      <div 
        ref={rowRef}
        draggable={!!node.astId}
        onDragStart={(e) => {
          e.stopPropagation();
          e.dataTransfer.setData('text/plain', node.astId);
          e.dataTransfer.effectAllowed = 'move';
        }}
        onDragOver={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragOver(true);
        }}
        onDragLeave={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragOver(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setDragOver(false);
          const sourceAstId = e.dataTransfer.getData('text/plain');
          if (sourceAstId && sourceAstId !== node.astId) {
            onReorder(sourceAstId, node.astId);
          }
        }}
        className={`flex items-center group relative h-7 cursor-pointer text-sm select-none border border-transparent
          ${isSelected ? 'bg-[#121214] border-cohere-coral/50' : 'hover:bg-[#121214]'}
          ${dragOver ? 'border-t-cohere-coral bg-cohere-coral/10' : ''}
        `}
        style={{ paddingLeft: `${depth * 14 + 6}px` }}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(node.astId);
        }}
        onContextMenu={(e) => {
          if (onContextMenu) {
            e.preventDefault();
            e.stopPropagation();
            onSelect(node.astId);
            onContextMenu(e, node.astId);
          }
        }}
        onDoubleClick={(e) => {
          e.stopPropagation();
          setIsEditing(true);
        }}
      >
        <div className="w-4 flex items-center justify-center shrink-0" onClick={(e) => { e.stopPropagation(); setIsExpanded(!isExpanded); }}>
          {hasChildren && (
            isExpanded ? 
            <ChevronDown className={`w-3.5 h-3.5 ${isSelected ? 'text-cohere-coral' : 'text-gray-500'} hover:text-white`} /> : 
            <ChevronRight className={`w-3.5 h-3.5 ${isSelected ? 'text-cohere-coral' : 'text-gray-500'} hover:text-white`} />
          )}
        </div>
        
        <div className="mx-1 shrink-0 opacity-80">
          {icon}
        </div>
        
        <div className="flex-1 truncate ml-1 text-xs flex items-center justify-between">
          {isEditing ? (
            <form onSubmit={handleRenameSubmit} className="flex-1">
              <input
                autoFocus
                type="text"
                value={editName}
                onChange={e => setEditName(e.target.value)}
                onBlur={() => setIsEditing(false)}
                className="w-full bg-[#0B0B0C] border border-cohere-action px-1 outline-none text-xs text-white rounded"
              />
            </form>
          ) : (
            <span className={`${isSelected ? 'text-cohere-coral font-medium' : 'text-gray-300'} ${isHidden ? 'opacity-40' : ''}`}>
              {displayName}
            </span>
          )}
          
          <div className="flex items-center">
            {hasResponsiveOverrides && !isEditing && (
              <Smartphone className="w-3 h-3 text-cohere-coral opacity-70 ml-1" title="Has responsive breakpoints" />
            )}
            {!isEditing && (
              <span className="text-[10px] text-gray-500 font-mono ml-2 shrink-0">
                {node.tagName}
              </span>
            )}
          </div>
        </div>

        {/* Quick Actions on Hover */}
        {isHovered && !isEditing && (
          <div className="absolute right-2 flex items-center gap-1 bg-[#121214] pl-2 rounded">
            <button onClick={(e) => { e.stopPropagation(); onHide(node.astId, node.className); }} className="p-0.5 text-gray-500 hover:text-white">
              <EyeOff className="w-3.5 h-3.5" />
            </button>
            <button onClick={(e) => { e.stopPropagation(); onDelete(node.astId); }} className="p-0.5 text-gray-500 hover:text-red-500">
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>

      {isExpanded && hasChildren && (
        <div>
          {node.children.map((child, i) => (
            <LayerNode 
              key={child.astId || i} 
              node={child} 
              depth={depth + 1} 
              selectedAstId={selectedAstId} 
              onSelect={onSelect}
              onRename={onRename}
              onHide={onHide}
              onDelete={onDelete}
              onReorder={onReorder}
              onContextMenu={onContextMenu}
              showAll={showAll}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default function LayersPanel({ selectedAstId, onSelectAstId, onInjectArmedWidget, onRefreshIframe, onContextMenu, fileName, refreshTick }) {
  const [tree, setTree] = useState(null);
  const [showAll, setShowAll] = useState(false);

  // Compute simplified tree and active selection mapping
  const { displayTree, visibleSelectedAstId } = React.useMemo(() => {
    if (!tree) return { displayTree: null, visibleSelectedAstId: selectedAstId };

    if (showAll) {
      return { displayTree: tree, visibleSelectedAstId: selectedAstId };
    }

    const simplify = (n) => {
      let meaningfulChildren = [];
      if (n.children) {
        for (const child of n.children) {
          meaningfulChildren = meaningfulChildren.concat(simplify(child));
        }
      }
      
      const isSemantic = () => {
        if (n.displayName) return true;
        const tag = n.tagName.toLowerCase();
        if (['path', 'g', 'defs'].includes(tag)) return false; 
        if (tag === 'svg') return true;
        
        const nonSemantic = ['div', 'span', 'fragment'];
        if (!nonSemantic.includes(tag)) return true; 
        
        // Keep grouping divs that have more than 1 meaningful child
        if (meaningfulChildren.length > 1) return true;
        
        return false;
      };

      if (isSemantic()) {
        if (n.tagName.toLowerCase() === 'svg') {
          return [{ ...n, children: [] }];
        }
        return [{ ...n, children: meaningfulChildren }];
      } else {
        return meaningfulChildren;
      }
    };

    const simplifiedChildren = tree.children ? tree.children.flatMap(simplify) : [];
    const simplifiedTree = { ...tree, children: simplifiedChildren };

    const validAstIds = new Set();
    const collectIds = (nodes) => {
      for (const n of nodes) {
        if (n.astId) validAstIds.add(n.astId);
        if (n.children) collectIds(n.children);
      }
    };
    collectIds(simplifiedChildren);

    // Find the nearest visible ancestor for the currently selected AST ID
    let mappedAstId = selectedAstId;
    if (selectedAstId && !validAstIds.has(selectedAstId)) {
      const dfs = (n, lastVisible) => {
        const isVisible = validAstIds.has(n.astId);
        const currentVisible = isVisible ? n.astId : lastVisible;
        if (n.astId === selectedAstId) {
          return currentVisible;
        }
        if (n.children) {
          for (const c of n.children) {
            const found = dfs(c, currentVisible);
            if (found !== undefined) return found;
          }
        }
        return undefined;
      };
      
      let foundAstId = undefined;
      if (tree.children) {
        for (const c of tree.children) {
          foundAstId = dfs(c, null);
          if (foundAstId !== undefined) break;
        }
      }
      mappedAstId = foundAstId || selectedAstId;
    }

    return { displayTree: simplifiedTree, visibleSelectedAstId: mappedAstId };
  }, [tree, showAll, selectedAstId]);

  const fetchTree = useCallback(async () => {
    try {
      const res = await fetch(getApiUrl(`/api/ast/tree?fileName=${fileName}`));
      if (res.ok) {
        const data = await res.json();
        if (data.success) {
          setTree(data.tree);
        }
      }
    } catch (err) {
      console.error('Failed to fetch tree:', err);
    }
  }, [fileName]);

  useEffect(() => {
    fetchTree();

    const handleFocus = () => {
      fetchTree();
    };
    window.addEventListener('focus', handleFocus);

    // Slow fallback poll (10s) only while visible
    const interval = setInterval(() => {
      if (!document.hidden) {
        fetchTree();
      }
    }, 10000);

    return () => {
      window.removeEventListener('focus', handleFocus);
      clearInterval(interval);
    };
  }, [fileName, refreshTick, fetchTree]);

  const handleSelect = (astId) => {
    if (window.__pendingWidget && onInjectArmedWidget) {
      onInjectArmedWidget(astId);
      return;
    }
    if (astId) {
      onSelectAstId(astId);
      const iframe = document.getElementById('preview-iframe');
      if (iframe && iframe.contentWindow) {
        iframe.contentWindow.postMessage({ type: 'SELECT_AST_NODE', astId }, '*');
      }
    }
  };

  const handleRename = async (astId, newName) => {
    try {
      await fetch(getApiUrl('/api/ast/mutate-attr'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ astId, attrName: 'aria-label', attrValue: newName, fileName })
      });
      fetchTree(); // refresh immediately
    } catch (err) {
      console.error(err);
    }
  };

  const handleHide = async (astId, currentClassName = '') => {
    try {
      let newClass = currentClassName;
      if (newClass.includes('hidden')) {
        newClass = newClass.replace(/\bhidden\b/g, '').trim();
      } else {
        newClass = newClass ? `${newClass} hidden` : 'hidden';
      }
      
      await fetch(getApiUrl('/api/ast/mutate-class'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ astId, className: newClass.replace(/\s+/g, ' ').trim(), fileName })
      });
      fetchTree();
    } catch (err) {
      console.error(err);
    }
  };

  const handleDelete = async (astId) => {
    try {
      await fetch(getApiUrl('/api/ast/delete-node'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ astId, fileName })
      });
      fetchTree();
    } catch (err) {
      console.error(err);
    }
  };

  const handleReorder = async (sourceAstId, targetAstId) => {
    try {
      await fetch(getApiUrl('/api/ast/reorder'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sourceAstId, targetAstId, fileName })
      });
      fetchTree();
    } catch (err) {
      console.error(err);
    }
  };

  if (!tree) {
    return <div className="p-4 text-xs font-mono text-gray-500">Loading layers...</div>;
  }

  return (
    <div className="flex flex-col h-full bg-[#0B0B0C]">
      {/* SB-10 & SB-25 Header tools bar with quiet Show all toggle */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-[#242429] text-xs text-gray-400 shrink-0">
        <span className="font-semibold text-gray-300">Page tree</span>
        <label className="flex items-center gap-1.5 cursor-pointer text-[11px] text-gray-400 hover:text-white select-none">
          <input 
            type="checkbox" 
            checked={showAll} 
            onChange={e => setShowAll(e.target.checked)}
            className="rounded border-[#242429] bg-[#121214] text-cohere-coral focus:ring-0 cursor-pointer"
          />
          Show all
        </label>
      </div>
      
      <div className="flex-1 overflow-y-auto py-1">
        {displayTree?.children && displayTree.children.map((child, i) => (
          <LayerNode 
            key={child.astId || i} 
            node={child} 
            selectedAstId={visibleSelectedAstId} 
            onSelect={handleSelect}
            onRename={handleRename}
            onHide={handleHide}
            onDelete={handleDelete}
            onReorder={handleReorder}
            onContextMenu={onContextMenu}
            showAll={showAll}
          />
        ))}
      </div>
    </div>
  );
}

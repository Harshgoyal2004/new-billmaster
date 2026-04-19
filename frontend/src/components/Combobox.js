import React, { useState, useEffect, useRef } from 'react';
import { ChevronDown, Search, Plus, Check } from 'lucide-react';

/**
 * Combobox with optional Quick-Add support.
 * Props:
 *   items       - array of objects, each must have { [valueKey]: string, [searchKey]: string }
 *   value       - currently selected valueKey value
 *   onChange    - (id, item) => void
 *   onQuickAdd  - (queryString) => void  — enables "Create X" option when provided
 *   canCreate   - bool — show Create option when no match (requires onQuickAdd)
 *   placeholder - string
 *   searchKey   - key to display/search (default: 'name')
 *   valueKey    - key for the id value (default: 'id')
 *   disabled    - bool
 *   data-testid - string
 */
export function Combobox({
  items,
  value,
  onChange,
  onQuickAdd,
  placeholder,
  searchKey = 'name',
  valueKey,
  canCreate = false,
  disabled = false,
  'data-testid': testid,
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const ref = useRef(null);
  const inputRef = useRef(null);
  const vKey = valueKey || 'id';

  const selected = items.find(i => i[vKey] === value);
  const displayText = selected ? selected[searchKey] : '';
  const filtered = items.filter(i =>
    i[searchKey]?.toLowerCase().includes(query.toLowerCase())
  );

  useEffect(() => {
    function handleClick(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  useEffect(() => {
    if (open) {
      inputRef.current?.focus();
      setQuery('');
    }
  }, [open]);

  const handleSelect = (item) => {
    onChange(item[vKey], item);
    setOpen(false);
    setQuery('');
  };

  const handleCreate = () => {
    if (onQuickAdd && query.trim()) {
      onQuickAdd(query.trim());
      setOpen(false);
      setQuery('');
    }
  };

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        disabled={disabled}
        onClick={() => !disabled && setOpen(o => !o)}
        data-testid={testid}
        className={`w-full flex items-center justify-between border rounded-md px-3 py-2 text-sm bg-white text-left
          ${disabled
            ? 'bg-slate-50 text-slate-400 cursor-not-allowed border-slate-200'
            : 'border-slate-300 hover:border-blue-400 focus:ring-1 focus:ring-blue-500'}
          ${open ? 'border-blue-500 ring-1 ring-blue-500' : ''}`}
      >
        <span className={displayText ? 'text-slate-900' : 'text-slate-400'}>
          {displayText || placeholder || 'Select...'}
        </span>
        <ChevronDown size={14} className="text-slate-400 shrink-0" />
      </button>

      {open && (
        <div className="absolute z-50 mt-1 w-full bg-white border border-slate-200 rounded-md shadow-lg overflow-hidden">
          <div className="p-2 border-b border-slate-100">
            <div className="relative">
              <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                ref={inputRef}
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Search..."
                className="w-full pl-7 pr-3 py-1.5 text-xs border border-slate-200 rounded focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>
          <ul className="max-h-48 overflow-y-auto">
            {filtered.map(item => (
              <li
                key={item[vKey]}
                onClick={() => handleSelect(item)}
                className={`px-3 py-2 text-sm cursor-pointer hover:bg-blue-50 flex items-center justify-between
                  ${value === item[vKey] ? 'bg-blue-50 text-blue-700 font-medium' : 'text-slate-700'}`}
              >
                <span>{item[searchKey]}</span>
                {value === item[vKey] && <Check size={13} className="text-blue-600" />}
              </li>
            ))}
            {canCreate && query && !filtered.some(i => i[searchKey]?.toLowerCase() === query.toLowerCase()) && (
              <li
                onClick={handleCreate}
                className="px-3 py-2 text-sm cursor-pointer hover:bg-green-50 text-green-700 font-medium border-t border-slate-100 flex items-center gap-2"
              >
                <Plus size={13} /> Create "{query}"
              </li>
            )}
            {filtered.length === 0 && !canCreate && (
              <li className="px-3 py-2 text-sm text-slate-400 text-center">No results</li>
            )}
          </ul>
        </div>
      )}
    </div>
  );
}

export default Combobox;

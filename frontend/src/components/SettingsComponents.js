import React from 'react';
import { Plus, Pencil, Trash2, X } from 'lucide-react';
import { Button } from './ui/button';
import { Label } from './ui/label';

/**
 * Reusable CRUD Table used in Settings page.
 */
export function CrudTable({
  title,
  items,
  columns,
  onAdd,
  onEdit,
  onDelete,
  canAdd = true,
  canEdit = true,
  canDelete = true,
  renderExtra,
  addLabel = 'Add',
}) {
  return (
    <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200">
        <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
        {canAdd && (
          <Button size="sm" onClick={onAdd} className="bg-blue-600 hover:bg-blue-700 text-white text-xs gap-1">
            <Plus size={13} /> {addLabel}
          </Button>
        )}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full erp-table">
          <thead>
            <tr>
              {columns.map(c => <th key={c.key}>{c.label}</th>)}
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={columns.length + 1} className="py-8 text-center text-slate-400 text-sm">
                  No {title.toLowerCase()} yet
                </td>
              </tr>
            ) : items.map((item, idx) => (
              <tr key={item.id || idx}>
                {columns.map(c => (
                  <td key={c.key} className={c.className || ''}>
                    {c.render ? c.render(item) : (item[c.key] || '—')}
                  </td>
                ))}
                <td>
                  <div className="flex items-center justify-end gap-1">
                    {renderExtra && renderExtra(item)}
                    {canEdit && (
                      <button onClick={() => onEdit(item)} className="p-1.5 text-slate-400 hover:text-blue-600 rounded">
                        <Pencil size={13} />
                      </button>
                    )}
                    {canDelete && (
                      <button onClick={() => onDelete(item)} className="p-1.5 text-slate-400 hover:text-red-600 rounded">
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/**
 * Reusable Modal dialog used in Settings page.
 */
export function Modal({ title, children, onClose, onSave, saving }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-white rounded-lg shadow-xl w-full max-w-md">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
          <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            <X size={16} />
          </button>
        </div>
        <div className="px-5 py-4 space-y-4">{children}</div>
        <div className="flex justify-end gap-3 px-5 py-4 border-t border-slate-100">
          <Button variant="outline" size="sm" onClick={onClose}>Cancel</Button>
          <Button size="sm" onClick={onSave} disabled={saving} className="bg-blue-600 hover:bg-blue-700 text-white">
            {saving ? 'Saving...' : 'Save'}
          </Button>
        </div>
      </div>
    </div>
  );
}

/**
 * Labelled form field wrapper used in Settings modals.
 */
export function FormField({ label, children }) {
  return (
    <div>
      <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">
        {label}
      </Label>
      {children}
    </div>
  );
}

import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth, api } from '../contexts/AuthContext';
import {
  Plus, Search, Download, Pencil, XCircle, RefreshCw, CheckCircle,
  FileText, X, Printer, Clock, Bell, ChevronDown, ChevronUp
} from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '../components/ui/alert-dialog';

const STATUS_STYLES = {
  DRAFT: 'bg-slate-100 text-slate-600 border-slate-200',
  FINAL: 'bg-emerald-100 text-emerald-700 border-emerald-200',
  MODIFIED: 'bg-blue-100 text-blue-700 border-blue-200',
  CANCELLED: 'bg-red-100 text-red-600 border-red-200',
};

function StatusBadge({ status }) {
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold border ${STATUS_STYLES[status] || STATUS_STYLES.DRAFT}`}>
      {status}
    </span>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [orders, setOrders] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(0);
  const [stats, setStats] = useState({ total: 0, draft: 0, final: 0, cancelled: 0 });
  const [toast, setToast] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [pdfViewer, setPdfViewer] = useState(null);
  const [pdfLoading, setPdfLoading] = useState(false);

  // Truck edit requests (Admin/SuperAdmin)
  const [pendingTruckEdits, setPendingTruckEdits] = useState([]);
  const [truckEditsPanel, setTruckEditsPanel] = useState(false);

  // Order history modal
  const [historyModal, setHistoryModal] = useState(null);

  const showToast = (type, msg) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4000);
  };

  const PAGE_SIZE = 20;
  const isSuperAdminOrAdmin = ['SUPER_ADMIN', 'ADMIN'].includes(user?.role);

  const fetchOrders = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ skip: page * PAGE_SIZE, limit: PAGE_SIZE });
      if (search) params.append('search', search);
      if (statusFilter) params.append('status', statusFilter);
      const res = await api.get(`/orders/?${params}`);
      setOrders(res.data.orders || []);
      setTotal(res.data.total || 0);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, page]);

  useEffect(() => { fetchOrders(); }, [fetchOrders]);

  useEffect(() => {
    async function fetchStats() {
      try {
        const [all, draft, fin, can] = await Promise.all([
          api.get('/orders/?limit=1'),
          api.get('/orders/?limit=1&status=DRAFT'),
          api.get('/orders/?limit=1&status=FINAL'),
          api.get('/orders/?limit=1&status=CANCELLED'),
        ]);
        setStats({
          total: all.data.total,
          draft: draft.data.total,
          final: fin.data.total,
          cancelled: can.data.total,
        });
      } catch {}
    }
    fetchStats();
  }, [orders]);

  // Fetch pending truck edit requests (Admin/SuperAdmin only)
  const fetchPendingTruckEdits = useCallback(async () => {
    if (!isSuperAdminOrAdmin) return;
    try {
      const res = await api.get('/orders/truck-edit-requests?status=PENDING');
      setPendingTruckEdits(res.data || []);
    } catch (e) {}
  }, [isSuperAdminOrAdmin]);

  useEffect(() => { fetchPendingTruckEdits(); }, [fetchPendingTruckEdits]);

  const handleCancel = (orderId) => {
    setConfirm({
      type: 'cancel', orderId,
      title: 'Cancel Order?',
      desc: 'This will mark the order as CANCELLED and send a cancellation email. This cannot be undone.',
      actionLabel: 'Yes, Cancel',
      actionClass: 'bg-red-600 hover:bg-red-700 text-white',
    });
  };

  const handleFinalize = (orderId) => {
    setConfirm({
      type: 'finalize', orderId,
      title: 'Finalize Order?',
      desc: 'A permanent DO number will be generated and a confirmation email sent.',
      actionLabel: 'Yes, Finalize',
      actionClass: 'bg-green-700 hover:bg-green-800 text-white',
    });
  };

  const executeConfirmed = async () => {
    if (!confirm) return;
    setActionLoading(true);
    try {
      if (confirm.type === 'finalize') {
        await api.post(`/orders/${confirm.orderId}/finalize`);
        showToast('success', 'Order finalized! DO number generated.');
      } else if (confirm.type === 'cancel') {
        await api.post(`/orders/${confirm.orderId}/cancel`);
        showToast('success', 'Order cancelled.');
      }
      fetchOrders();
    } catch (e) {
      showToast('error', e.response?.data?.detail || 'Operation failed');
    } finally {
      setActionLoading(false);
      setConfirm(null);
    }
  };

  const handleDownloadPdf = async (orderId, doNumber) => {
    const token = localStorage.getItem('session_token');
    const base = process.env.REACT_APP_BACKEND_URL;
    setPdfLoading(true);
    showToast('success', 'Loading PDF...');
    try {
      const res = await fetch(`${base}/api/orders/${orderId}/pdf?t=${encodeURIComponent(token)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const name = `DO_${(doNumber || orderId).replace(/\//g, '-')}.pdf`;
      setPdfViewer({ url, name });
      setToast(null);
    } catch (e) {
      showToast('error', 'Failed to load PDF. Please try again.');
    } finally {
      setPdfLoading(false);
    }
  };

  const closePdfViewer = () => {
    if (pdfViewer) {
      URL.revokeObjectURL(pdfViewer.url);
      setPdfViewer(null);
    }
  };

  const handleApproveTruckEdit = async (orderId, requestId) => {
    try {
      await api.post(`/orders/${orderId}/approve-truck-edit/${requestId}`);
      showToast('success', 'Truck edit approved and applied.');
      fetchPendingTruckEdits();
      fetchOrders();
    } catch (e) {
      showToast('error', e.response?.data?.detail || 'Failed to approve');
    }
  };

  const handleRejectTruckEdit = async (orderId, requestId) => {
    try {
      await api.post(`/orders/${orderId}/reject-truck-edit/${requestId}`);
      showToast('success', 'Truck edit request rejected.');
      fetchPendingTruckEdits();
    } catch (e) {
      showToast('error', e.response?.data?.detail || 'Failed to reject');
    }
  };

  const handleViewHistory = async (orderId, doNumber) => {
    setHistoryModal({ orderId, displayId: doNumber || orderId, loading: true, data: null });
    try {
      const res = await api.get(`/orders/${orderId}/history`);
      setHistoryModal(prev => ({ ...prev, loading: false, data: res.data || [] }));
    } catch (e) {
      setHistoryModal(prev => ({ ...prev, loading: false, data: [] }));
      showToast('error', 'Failed to load history');
    }
  };

  const statCards = [
    { label: 'Total Orders', value: stats.total, color: 'text-slate-700', bg: 'bg-white' },
    { label: 'Drafts', value: stats.draft, color: 'text-slate-500', bg: 'bg-slate-50' },
    { label: 'Finalized', value: stats.final, color: 'text-emerald-600', bg: 'bg-emerald-50' },
    { label: 'Cancelled', value: stats.cancelled, color: 'text-red-600', bg: 'bg-red-50' },
  ];

  return (
    <div className="space-y-5" data-testid="dashboard-page">
      {/* Toast */}
      {toast && (
        <div className={`fixed top-4 right-4 z-50 flex items-center gap-3 px-4 py-3 rounded-lg shadow-lg text-sm font-medium
          ${toast.type === 'success' ? 'bg-green-600 text-white' : 'bg-red-600 text-white'}`}
          data-testid="toast-notification"
        >
          <CheckCircle size={16} />
          {toast.msg}
        </div>
      )}

      {/* Confirm Dialog */}
      <AlertDialog open={!!confirm} onOpenChange={open => !open && setConfirm(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{confirm?.title}</AlertDialogTitle>
            <AlertDialogDescription>{confirm?.desc}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => setConfirm(null)} disabled={actionLoading}>
              Cancel
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={executeConfirmed}
              disabled={actionLoading}
              className={confirm?.actionClass}
              data-testid="confirm-action-btn"
            >
              {actionLoading ? 'Processing...' : confirm?.actionLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 font-['Manrope']">Order Dashboard</h1>
          <p className="text-slate-500 text-sm mt-0.5">
            {user?.role === 'BROKER' ? 'Showing your assigned orders' : 'All delivery orders'}
          </p>
        </div>
        <Button
          onClick={() => navigate('/orders/new')}
          data-testid="new-order-btn"
          className="bg-blue-600 hover:bg-blue-700 text-white gap-2"
        >
          <Plus size={16} /> New Order
        </Button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {statCards.map(card => (
          <div key={card.label} className={`${card.bg} border border-slate-200 rounded-lg p-4`}>
            <div className="text-xs text-slate-500 font-medium uppercase tracking-wider mb-1">{card.label}</div>
            <div className={`text-2xl font-bold ${card.color} font-['Manrope']`}>{card.value}</div>
          </div>
        ))}
      </div>

      {/* Pending Truck Edit Requests — Admin/SuperAdmin only */}
      {isSuperAdminOrAdmin && pendingTruckEdits.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4" data-testid="truck-edit-panel">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bell size={15} className="text-amber-600" />
              <span className="text-sm font-semibold text-amber-800">
                {pendingTruckEdits.length} Pending Truck Edit Request{pendingTruckEdits.length > 1 ? 's' : ''}
              </span>
            </div>
            <button
              onClick={() => setTruckEditsPanel(p => !p)}
              className="flex items-center gap-1 text-xs text-amber-700 hover:text-amber-900 font-medium"
              data-testid="truck-edits-toggle"
            >
              {truckEditsPanel ? <><ChevronUp size={13} /> Hide</> : <><ChevronDown size={13} /> View All</>}
            </button>
          </div>
          {truckEditsPanel && (
            <div className="mt-3 space-y-2">
              {pendingTruckEdits.map(req => (
                <div key={req.request_id} className="flex items-center justify-between bg-white border border-amber-100 rounded-md px-3 py-2.5" data-testid={`truck-edit-row-${req.request_id}`}>
                  <div className="flex-1 min-w-0">
                    <div className="text-xs font-mono font-semibold text-slate-700">{req.do_number || req.order_id}</div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      <span className="font-medium text-slate-700">{req.requested_by_name}</span> wants to change:{' '}
                      <span className="font-mono text-red-500 line-through">{req.current_truck_no || '—'}</span>
                      {' → '}
                      <span className="font-mono text-green-700 font-semibold">{req.new_truck_no}</span>
                      {req.reason && <span className="text-slate-400 ml-1.5">({req.reason})</span>}
                    </div>
                  </div>
                  <div className="flex gap-2 ml-3 shrink-0">
                    <button
                      onClick={() => handleApproveTruckEdit(req.order_id, req.request_id)}
                      className="px-2.5 py-1 text-xs bg-green-50 text-green-700 border border-green-200 rounded hover:bg-green-100 font-medium transition-colors"
                      data-testid={`approve-truck-edit-${req.request_id}`}
                    >
                      Approve
                    </button>
                    <button
                      onClick={() => handleRejectTruckEdit(req.order_id, req.request_id)}
                      className="px-2.5 py-1 text-xs bg-red-50 text-red-600 border border-red-200 rounded hover:bg-red-100 font-medium transition-colors"
                      data-testid={`reject-truck-edit-${req.request_id}`}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-lg p-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <Input
              placeholder="Search DO #, Party, Truck..."
              value={search}
              onChange={e => { setSearch(e.target.value); setPage(0); }}
              className="pl-9 text-sm"
              data-testid="order-search-input"
            />
          </div>
          <select
            value={statusFilter}
            onChange={e => { setStatusFilter(e.target.value); setPage(0); }}
            className="border border-slate-300 rounded-md px-3 py-2 text-sm text-slate-700 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            data-testid="status-filter"
          >
            <option value="">All Statuses</option>
            <option value="DRAFT">Draft</option>
            <option value="FINAL">Final</option>
            <option value="MODIFIED">Modified</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
          <Button variant="outline" size="icon" onClick={fetchOrders} className="shrink-0">
            <RefreshCw size={15} />
          </Button>
        </div>
      </div>

      {/* Orders Table */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full erp-table" data-testid="order-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>DO Number</th>
                <th>Party</th>
                <th>Mill</th>
                <th>Truck</th>
                <th className="text-right">Qty (MT)</th>
                <th>Status</th>
                <th className="text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="py-12 text-center text-slate-400">
                  <div className="w-6 h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto" />
                </td></tr>
              ) : orders.length === 0 ? (
                <tr><td colSpan={8} className="py-12 text-center text-slate-400 text-sm">
                  No orders found.{' '}
                  <button onClick={() => navigate('/orders/new')} className="text-blue-600 hover:underline">
                    Create your first order
                  </button>
                </td></tr>
              ) : orders.map(order => {
                const date = order.created_at ? new Date(order.created_at).toLocaleDateString('en-IN') : '-';
                const totalQty = (order.items || []).reduce((s, i) => s + (i.quantity || 0), 0);
                const millNames = [...new Set((order.items || []).map(i => i.mill_name).filter(Boolean))].join(', ') || '-';
                const partyNames = [...new Set((order.items || []).map(i => i.bill_to_name).filter(Boolean))].join(', ') || '-';
                const canCancelAsAdmin = isSuperAdminOrAdmin && order.status !== 'CANCELLED';
                const canCancelAsBroker = user?.role === 'BROKER' && order.status === 'DRAFT' && order.created_by_user_id === user?.user_id;
                return (
                  <tr key={order.order_id} data-testid={`order-row-${order.order_id}`}>
                    <td className="text-xs text-slate-500">{date}</td>
                    <td className="font-mono text-xs font-medium text-blue-700">
                      {order.do_number || <span className="text-slate-400 italic">DRAFT</span>}
                    </td>
                    <td className="font-medium text-slate-800 max-w-[150px] truncate" title={partyNames}>{partyNames}</td>
                    <td className="text-slate-600 text-xs max-w-[120px] truncate" title={millNames}>{millNames}</td>
                    <td className="text-slate-600 text-xs">
                      {order.truck_no || <span className="italic text-slate-400">Self</span>}
                    </td>
                    <td className="text-right font-mono text-sm">{totalQty.toFixed(2)}</td>
                    <td><StatusBadge status={order.status} /></td>
                    <td>
                      <div className="flex items-center justify-end gap-1">
                        {isSuperAdminOrAdmin && order.status === 'DRAFT' && (
                          <button
                            onClick={() => handleFinalize(order.order_id)}
                            className="px-2 py-1 text-xs bg-green-50 text-green-700 border border-green-200 rounded hover:bg-green-100 transition-colors"
                            data-testid={`finalize-btn-${order.order_id}`}
                            title="Finalize"
                          >
                            Finalize
                          </button>
                        )}
                        {order.status !== 'CANCELLED' && (
                          <button
                            onClick={() => navigate(`/orders/${order.order_id}/edit`)}
                            className="p-1.5 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded transition-colors"
                            data-testid={`edit-btn-${order.order_id}`}
                            title="Edit"
                          >
                            <Pencil size={14} />
                          </button>
                        )}
                        {order.do_number && (
                          <button
                            onClick={() => handleDownloadPdf(order.order_id, order.do_number)}
                            disabled={pdfLoading}
                            className="p-1.5 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded transition-colors disabled:opacity-50"
                            data-testid={`pdf-btn-${order.order_id}`}
                            title="View / Download PDF"
                          >
                            {pdfLoading ? (
                              <div className="w-3.5 h-3.5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                            ) : (
                              <FileText size={14} />
                            )}
                          </button>
                        )}
                        {isSuperAdminOrAdmin && (
                          <button
                            onClick={() => handleViewHistory(order.order_id, order.do_number)}
                            className="p-1.5 text-slate-400 hover:text-violet-600 hover:bg-violet-50 rounded transition-colors"
                            data-testid={`history-btn-${order.order_id}`}
                            title="View History"
                          >
                            <Clock size={14} />
                          </button>
                        )}
                        {(canCancelAsAdmin || canCancelAsBroker) && (
                          <button
                            onClick={() => handleCancel(order.order_id)}
                            className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors"
                            data-testid={`cancel-btn-${order.order_id}`}
                            title="Cancel"
                          >
                            <XCircle size={14} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-slate-100">
            <span className="text-xs text-slate-500">{total} total orders</span>
            <div className="flex gap-2">
              <button disabled={page === 0} onClick={() => setPage(p => p - 1)} className="px-3 py-1 text-xs border rounded disabled:opacity-40 hover:bg-slate-50">Prev</button>
              <span className="px-3 py-1 text-xs text-slate-600">Page {page + 1}</span>
              <button disabled={(page + 1) * PAGE_SIZE >= total} onClick={() => setPage(p => p + 1)} className="px-3 py-1 text-xs border rounded disabled:opacity-40 hover:bg-slate-50">Next</button>
            </div>
          </div>
        )}
      </div>

      {/* PDF Viewer Modal */}
      {pdfViewer && (
        <div className="fixed inset-0 z-50 flex flex-col bg-gray-900" data-testid="pdf-viewer-modal">
          <div className="flex items-center justify-between px-4 py-2.5 bg-white border-b border-gray-200 shadow-sm shrink-0">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 bg-blue-600 rounded flex items-center justify-center">
                <FileText size={14} className="text-white" />
              </div>
              <div>
                <p className="text-sm font-semibold text-gray-800 leading-tight">{pdfViewer.name}</p>
                <p className="text-xs text-gray-400">Delivery Order</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => window.print()}
                className="flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 text-slate-700 text-xs font-semibold rounded-md hover:bg-slate-50 transition-colors"
                data-testid="pdf-print-btn"
              >
                <Printer size={12} />
                Print
              </button>
              <a
                href={pdfViewer.url}
                download={pdfViewer.name}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white text-xs font-semibold rounded-md hover:bg-blue-700 transition-colors"
                data-testid="pdf-download-btn"
              >
                <Download size={12} />
                Download PDF
              </a>
              <button
                onClick={closePdfViewer}
                className="p-1.5 text-gray-500 hover:text-gray-900 hover:bg-gray-100 rounded transition-colors"
                data-testid="pdf-close-btn"
              >
                <X size={16} />
              </button>
            </div>
          </div>
          <embed
            src={pdfViewer.url}
            type="application/pdf"
            className="flex-1 w-full border-0"
            style={{ minHeight: 0, height: 'calc(100vh - 48px)' }}
          />
        </div>
      )}

      {/* Order History Modal */}
      {historyModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          onClick={e => e.target === e.currentTarget && setHistoryModal(null)}
          data-testid="history-modal"
        >
          <div className="bg-white rounded-lg shadow-xl w-full max-w-2xl max-h-[80vh] flex flex-col">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 shrink-0">
              <div className="flex items-center gap-2">
                <Clock size={15} className="text-slate-500" />
                <h3 className="text-sm font-semibold text-slate-800">Order History</h3>
                <span className="text-xs text-slate-400 font-mono">{historyModal.displayId}</span>
              </div>
              <button onClick={() => setHistoryModal(null)} className="text-slate-400 hover:text-slate-700">
                <X size={16} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3">
              {historyModal.loading ? (
                <div className="flex justify-center py-8">
                  <div className="w-6 h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
                </div>
              ) : !historyModal.data?.length ? (
                <p className="text-sm text-slate-400 text-center py-8">No history records found for this order.</p>
              ) : historyModal.data.map((h) => (
                <div key={h.history_id} className="border border-slate-200 rounded-lg overflow-hidden">
                  <div className="px-3 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-bold px-1.5 py-0.5 rounded ${h.action === 'CANCEL' ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'}`}>
                        {h.action}
                      </span>
                      <span className="text-xs text-slate-500">
                        {h.changed_at ? new Date(h.changed_at).toLocaleString('en-IN') : ''}
                      </span>
                    </div>
                    <span className="text-xs text-slate-400 font-mono">{h.changed_by_user_id}</span>
                  </div>
                  <pre className="p-3 text-xs text-slate-600 overflow-x-auto bg-white max-h-56 overflow-y-auto leading-relaxed">
                    {JSON.stringify(h.snapshot, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

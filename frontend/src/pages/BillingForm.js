import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useAuth, api } from '../contexts/AuthContext';
import { Plus, Trash2, ArrowLeft, Save, FileText, X, CheckCircle, BookmarkPlus } from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { Checkbox } from '../components/ui/checkbox';
import { Combobox } from '../components/Combobox';

// ─── Data factories ────────────────────────────────────────────────────────────
const emptySubItem = () => ({
  item_id: `item_${Date.now()}_${Math.random().toString(36).slice(2)}`,
  mill_id: '', mill_name: '', grade_id: '', grade_name: '',
  quantity: '', price: '', bgn_number: '',
});

const emptyPartyGroup = () => ({
  pg_id: `pg_${Date.now()}_${Math.random().toString(36).slice(2)}`,
  bill_to_name: '', bill_to_address: '', bill_to_gst: '',
  ship_to_name: '', ship_to_address: '', ship_to_gst: '',
  subitems: [emptySubItem()],
});

// ─── GradeRow ─────────────────────────────────────────────────────────────────
function GradeRow({ si, pgIdx, siIdx, isBroker, sameBgnAll, mills, getGradesForMill, showDelete, onMill, onGrade, onUpdate, onRemove }) {
  return (
    <tr className="border-b border-slate-100 last:border-0 hover:bg-slate-50/50" data-testid={`grade-row-${pgIdx}-${siIdx}`}>
      <td className="py-1.5 px-2 text-xs text-slate-400 font-mono w-6 text-center">{siIdx + 1}</td>
      {!isBroker && (
        <td className="py-1.5 px-2 min-w-[150px]">
          <Combobox
            items={mills.map(m => ({ ...m, id: m.mill_id }))}
            value={si.mill_id}
            onChange={onMill}
            placeholder="Mill..."
            data-testid={`grade-mill-${pgIdx}-${siIdx}`}
          />
        </td>
      )}
      <td className="py-1.5 px-2 min-w-[120px]">
        <Combobox
          items={getGradesForMill(si.mill_id).map(g => ({ ...g, id: g.grade_id }))}
          value={si.grade_id}
          onChange={onGrade}
          placeholder="Grade..."
          disabled={!isBroker && !si.mill_id}
          data-testid={`grade-grade-${pgIdx}-${siIdx}`}
        />
      </td>
      <td className="py-1.5 px-2 w-24">
        <Input
          type="number" min="0" step="0.01"
          value={si.quantity === 0 ? '' : si.quantity}
          onChange={e => onUpdate('quantity', e.target.value)}
          placeholder="Qtls"
          className="text-sm"
          data-testid={`grade-qty-${pgIdx}-${siIdx}`}
        />
      </td>
      {!isBroker && (
        <td className="py-1.5 px-2 w-24">
          <Input
            type="number" min="0" step="0.01"
            value={si.price === 0 ? '' : si.price}
            onChange={e => onUpdate('price', e.target.value)}
            placeholder="Rate"
            className="text-sm"
            data-testid={`grade-price-${pgIdx}-${siIdx}`}
          />
        </td>
      )}
      {!isBroker && (
        <td className="py-1.5 px-2 w-28">
          <Input
            value={si.bgn_number || ''}
            onChange={e => onUpdate('bgn_number', e.target.value)}
            placeholder="BGN #"
            className="text-sm"
            disabled={sameBgnAll}
            data-testid={`grade-bgn-${pgIdx}-${siIdx}`}
          />
        </td>
      )}
      <td className="py-1.5 px-2 w-8">
        {showDelete && (
          <button onClick={onRemove} className="text-slate-300 hover:text-red-500 transition-colors" data-testid={`grade-remove-${pgIdx}-${siIdx}`}>
            <Trash2 size={13} />
          </button>
        )}
      </td>
    </tr>
  );
}

// ─── PartyGroupCard ────────────────────────────────────────────────────────────
function PartyGroupCard({
  pg, pgIdx, totalGroups, isBroker, sameBgnAll,
  mills, partyMaster, getGradesForMill,
  onUpdatePg, onRemovePg,
  onBillToSelect, onShipToSelect, onSameAsBillTo,
  onQuickAddBillTo, onQuickAddShipTo,
  onSaveBillToParty, onSaveShipToParty,
  onAddSubItem, onRemoveSubItem, onUpdateSubItem,
  onMillChange, onGradeChange,
}) {
  const billToInList = partyMaster.find(p => p.name.toLowerCase() === (pg.bill_to_name || '').toLowerCase());
  const shipToInList = partyMaster.find(p => p.name.toLowerCase() === (pg.ship_to_name || '').toLowerCase());
  const linkedMills = billToInList?.party_id
    ? mills.filter(m => m.linked_party_id === billToInList.party_id)
    : [];
  const millsToShow = linkedMills.length > 0 ? linkedMills : mills;
  const millsAreFiltered = linkedMills.length > 0;

  return (
    <div className="border border-slate-200 rounded-lg overflow-hidden shadow-sm" data-testid={`party-group-${pgIdx}`}>
      <div className="bg-slate-800 px-4 py-2.5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-xs font-bold text-slate-300 tracking-wider uppercase font-mono">
            Party Row {pgIdx + 1}
          </span>
          {pg.bill_to_name && (
            <span className="text-xs text-white font-medium truncate max-w-[200px]">— {pg.bill_to_name}</span>
          )}
        </div>
        {totalGroups > 1 && (
          <button onClick={onRemovePg} className="text-slate-500 hover:text-red-400 transition-colors" data-testid={`pg-remove-${pgIdx}`}>
            <Trash2 size={14} />
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-100">
        {/* Bill To */}
        <div className="p-3 space-y-1.5">
          <span className="text-[11px] font-bold text-blue-700 uppercase tracking-widest block">Bill To</span>
          <Combobox
            items={partyMaster.map(p => ({ ...p, id: p.party_id }))}
            value={partyMaster.find(p => p.name === pg.bill_to_name)?.party_id || ''}
            onChange={onBillToSelect}
            onQuickAdd={onQuickAddBillTo}
            canCreate={!isBroker}
            placeholder="Quick-fill from party list..."
            data-testid={`pg-bill-party-combobox-${pgIdx}`}
          />
          <Input value={pg.bill_to_name || ''} onChange={e => onUpdatePg('bill_to_name', e.target.value)} placeholder="Party Name *" className="text-sm" data-testid={`pg-bill-name-${pgIdx}`} />
          {pg.bill_to_name && !billToInList && !isBroker && (
            <button type="button" onClick={onSaveBillToParty} className="flex items-center gap-1 text-xs text-blue-600 hover:text-blue-800 font-medium" data-testid={`save-bill-party-${pgIdx}`}>
              <BookmarkPlus size={10} /> Save to parties list
            </button>
          )}
          <Input value={pg.bill_to_address || ''} onChange={e => onUpdatePg('bill_to_address', e.target.value)} placeholder="Address" className="text-sm" data-testid={`pg-bill-addr-${pgIdx}`} />
          <Input value={pg.bill_to_gst || ''} onChange={e => onUpdatePg('bill_to_gst', e.target.value)} placeholder="GSTIN" className="text-sm font-mono" data-testid={`pg-bill-gst-${pgIdx}`} />
        </div>

        {/* Ship To */}
        <div className="p-3 space-y-1.5">
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-bold text-green-700 uppercase tracking-widest">Ship To</span>
            <button type="button" onClick={onSameAsBillTo} className="text-[10px] text-slate-400 hover:text-green-700 underline" data-testid={`pg-same-bill-ship-${pgIdx}`}>
              Same as Bill To
            </button>
          </div>
          <Combobox
            items={partyMaster.map(p => ({ ...p, id: p.party_id }))}
            value={partyMaster.find(p => p.name === pg.ship_to_name)?.party_id || ''}
            onChange={onShipToSelect}
            onQuickAdd={onQuickAddShipTo}
            canCreate={!isBroker}
            placeholder="Quick-fill from party list..."
            data-testid={`pg-ship-party-combobox-${pgIdx}`}
          />
          <Input value={pg.ship_to_name || ''} onChange={e => onUpdatePg('ship_to_name', e.target.value)} placeholder="Party Name" className="text-sm" data-testid={`pg-ship-name-${pgIdx}`} />
          {pg.ship_to_name && !shipToInList && !isBroker && (
            <button type="button" onClick={onSaveShipToParty} className="flex items-center gap-1 text-xs text-blue-600 hover:text-blue-800 font-medium" data-testid={`save-ship-party-${pgIdx}`}>
              <BookmarkPlus size={10} /> Save to parties list
            </button>
          )}
          <Input value={pg.ship_to_address || ''} onChange={e => onUpdatePg('ship_to_address', e.target.value)} placeholder="Address" className="text-sm" data-testid={`pg-ship-addr-${pgIdx}`} />
          <Input value={pg.ship_to_gst || ''} onChange={e => onUpdatePg('ship_to_gst', e.target.value)} placeholder="GSTIN" className="text-sm font-mono" data-testid={`pg-ship-gst-${pgIdx}`} />
        </div>
      </div>

      {/* Grades table */}
      <div className="border-t border-slate-100">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="py-1.5 px-2 text-xs font-semibold text-slate-400 w-6 text-center">#</th>
                {!isBroker && (
                  <th className="py-1.5 px-2 text-left text-xs font-semibold text-slate-500 uppercase">
                    Mill
                    {millsAreFiltered && (
                      <span className="ml-1.5 px-1.5 py-0.5 bg-blue-100 text-blue-600 rounded text-[10px] font-medium normal-case">
                        {linkedMills.length} linked
                      </span>
                    )}
                  </th>
                )}
                <th className="py-1.5 px-2 text-left text-xs font-semibold text-slate-500 uppercase">Grade</th>
                <th className="py-1.5 px-2 text-left text-xs font-semibold text-slate-500 uppercase">Qtls</th>
                {!isBroker && <th className="py-1.5 px-2 text-left text-xs font-semibold text-slate-500 uppercase">Rate/MT</th>}
                {!isBroker && <th className="py-1.5 px-2 text-left text-xs font-semibold text-slate-500 uppercase">BGN #</th>}
                <th className="w-8" />
              </tr>
            </thead>
            <tbody>
              {pg.subitems.map((si, siIdx) => (
                <GradeRow
                  key={si.item_id}
                  si={si}
                  pgIdx={pgIdx}
                  siIdx={siIdx}
                  isBroker={isBroker}
                  sameBgnAll={sameBgnAll}
                  mills={millsToShow}
                  getGradesForMill={getGradesForMill}
                  showDelete={pg.subitems.length > 1}
                  onMill={(id, m) => onMillChange(siIdx, id, m)}
                  onGrade={(id, g) => onGradeChange(siIdx, id, g)}
                  onUpdate={(key, val) => onUpdateSubItem(siIdx, key, val)}
                  onRemove={() => onRemoveSubItem(siIdx)}
                />
              ))}
            </tbody>
          </table>
        </div>
        <div className="px-3 py-2 flex items-center gap-3">
          {pg.subitems.length < 4 ? (
            <button onClick={onAddSubItem} className="flex items-center gap-1.5 text-xs text-blue-600 hover:text-blue-700 font-medium" data-testid={`pg-add-grade-${pgIdx}`}>
              <Plus size={12} /> Add Grade
            </button>
          ) : (
            <span className="text-xs text-slate-400">Max 4 grades per party</span>
          )}
        </div>
      </div>
    </div>
  );
}

// ─── BillingForm ──────────────────────────────────────────────────────────────
export default function BillingForm() {
  const { orderId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isEdit = Boolean(orderId);
  const isBroker = user?.role === 'BROKER';
  const isSuperAdmin = user?.role === 'SUPER_ADMIN';
  const isAdminOrAbove = ['SUPER_ADMIN', 'ADMIN'].includes(user?.role);

  // Master data
  const [partyMaster, setPartyMaster] = useState([]);
  const [mills, setMills] = useState([]);
  const [trucks, setTrucks] = useState([]);
  const [factories, setFactories] = useState([]);
  const [grades, setGrades] = useState([]);
  const [states, setStates] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [pincodes, setPincodes] = useState([]);
  const [millGradesMap, setMillGradesMap] = useState({});
  const [brokers, setBrokers] = useState([]);

  // Form fields
  const [form, setForm] = useState({
    sell_order_flag: true,
    is_credit: false,
    factory_id: '',
    truck_id: '',
    truck_no: '',
    driver_name: '',
    ship_to_state_id: '',
    ship_to_district_id: '',
    ship_to_pincode_id: '',
    ship_to_state_name: '',
    ship_to_district_name: '',
    ship_to_pincode_code: '',
    assigned_to_broker_id: '',
  });

  const [partyGroups, setPartyGroups] = useState([emptyPartyGroup()]);
  const [sameBgnAll, setSameBgnAll] = useState(false);
  const [commonBgn, setCommonBgn] = useState('');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [toast, setToast] = useState(null);

  // Broker-specific state
  const [orderStatus, setOrderStatus] = useState(null);
  const [truckEditModal, setTruckEditModal] = useState(false);
  const [truckEditForm, setTruckEditForm] = useState({ new_truck_id: '', new_truck_no: '', reason: '' });
  const [hasPendingTruckEdit, setHasPendingTruckEdit] = useState(false);
  const [submittingTruckEdit, setSubmittingTruckEdit] = useState(false);

  // ── Load master data ──────────────────────────────────────────────────────
  useEffect(() => {
    async function load() {
      try {
        const [partyRes, millRes, truckRes, factoryRes, gradeRes, stateRes] = await Promise.all([
          api.get('/masters/parties'),
          api.get('/masters/mills'),
          api.get('/masters/trucks'),
          api.get('/masters/factories'),
          api.get('/masters/grades'),
          api.get('/locations/states'),
        ]);
        setPartyMaster(partyRes.data || []);
        setMills(millRes.data || []);
        setTrucks(truckRes.data || []);
        setFactories(factoryRes.data || []);
        setGrades(gradeRes.data || []);
        setStates(stateRes.data || []);
      } catch (e) { console.error(e); }
    }
    load();
  }, []);

  useEffect(() => {
    if (!isAdminOrAbove) return;
    api.get('/auth/users').then(res => {
      setBrokers((res.data || []).filter(u => u.role === 'BROKER'));
    }).catch(() => {});
  }, [isAdminOrAbove]);

  const loadDistricts = useCallback(async (stateId) => {
    try {
      const res = await api.get(`/locations/districts?state_id=${stateId}`);
      setDistricts(res.data || []);
    } catch (e) { console.error(e); }
  }, []);

  const loadPincodes = useCallback(async (districtId) => {
    try {
      const res = await api.get(`/locations/pincodes?district_id=${districtId}`);
      setPincodes(res.data || []);
    } catch (e) { console.error(e); }
  }, []);

  const loadMillGrades = useCallback(async (millId) => {
    if (millGradesMap[millId]) return millGradesMap[millId];
    try {
      const res = await api.get(`/masters/mills/${millId}/grades`);
      const gradeList = res.data || [];
      setMillGradesMap(prev => ({ ...prev, [millId]: gradeList }));
      return gradeList;
    } catch (e) {
      console.error('Failed to load mill grades:', e);
      return grades;
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [grades]);

  // Check pending truck edit for this order (broker only)
  useEffect(() => {
    if (!isEdit || !isBroker || !orderId) return;
    api.get(`/orders/${orderId}/truck-edit-requests`)
      .then(res => {
        setHasPendingTruckEdit((res.data || []).some(r => r.status === 'PENDING'));
      })
      .catch(() => {});
  }, [isEdit, isBroker, orderId]);

  // ── Load existing order (edit mode) ────────────────────────────────────────
  useEffect(() => {
    if (!isEdit) return;
    setLoading(true);
    api.get(`/orders/${orderId}`)
      .then(res => {
        const o = res.data;
        setOrderStatus(o.status);
        setForm({
          sell_order_flag: o.sell_order_flag ?? true,
          is_credit: o.is_credit ?? false,
          factory_id: o.factory_id || '',
          truck_id: o.truck_id || '',
          truck_no: o.truck_no || '',
          driver_name: o.driver_name || '',
          ship_to_state_id: o.ship_to_state_id || '',
          ship_to_district_id: o.ship_to_district_id || '',
          ship_to_pincode_id: o.ship_to_pincode_id || '',
          ship_to_state_name: o.ship_to_state_name || '',
          ship_to_district_name: o.ship_to_district_name || '',
          ship_to_pincode_code: o.ship_to_pincode_code || '',
          assigned_to_broker_id: o.assigned_to_broker_id || '',
        });
        if (o.ship_to_state_id) loadDistricts(o.ship_to_state_id);
        if (o.ship_to_district_id) loadPincodes(o.ship_to_district_id);

        const items = o.items || [];
        if (items.length === 0) { setPartyGroups([emptyPartyGroup()]); return; }

        const groupMap = {};
        const groupOrder = [];
        items.forEach(item => {
          const key = (item.bill_to_name || o.bill_to_name || '').trim() || `__pg${groupOrder.length}`;
          if (!groupMap[key]) {
            groupMap[key] = {
              pg_id: `pg_${Date.now()}_${Math.random()}`,
              bill_to_name: item.bill_to_name || o.bill_to_name || '',
              bill_to_address: item.bill_to_address || o.bill_to_address || '',
              bill_to_gst: item.bill_to_gst || o.bill_to_gst || '',
              ship_to_name: item.ship_to_name || o.ship_to_name || '',
              ship_to_address: item.ship_to_address || o.ship_to_address || '',
              ship_to_gst: item.ship_to_gst || o.ship_to_gst || '',
              subitems: [],
            };
            groupOrder.push(key);
          }
          groupMap[key].subitems.push({
            item_id: item.item_id || `item_${Date.now()}_${Math.random()}`,
            mill_id: item.mill_id || '',
            mill_name: item.mill_name || '',
            grade_id: item.grade_id || '',
            grade_name: item.grade_name || '',
            quantity: item.quantity?.toString() || '',
            price: item.price?.toString() || '',
            bgn_number: item.bgn_number || '',
          });
        });
        setPartyGroups(groupOrder.map(k => groupMap[k]));

        // Pre-load mill grades for existing items
        const millIds = [...new Set(items.map(i => i.mill_id).filter(Boolean))];
        millIds.forEach(mid => loadMillGrades(mid));
      })
      .catch(() => setError('Failed to load order'))
      .finally(() => setLoading(false));
  }, [orderId, isEdit, loadDistricts, loadPincodes, loadMillGrades]);

  // ── BGN sync ────────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!sameBgnAll || !commonBgn) return;
    setPartyGroups(prev => prev.map(pg => ({
      ...pg,
      subitems: pg.subitems.map(si => ({ ...si, bgn_number: commonBgn })),
    })));
  }, [sameBgnAll, commonBgn]);

  const getGradesForMill = useCallback((millId) => {
    if (!millId) return grades;
    return millGradesMap[millId] || grades;
  }, [grades, millGradesMap]);

  const setField = (key, val) => setForm(f => ({ ...f, [key]: val }));

  // ── Party group handlers ─────────────────────────────────────────────────────
  const addPartyGroup = () => {
    if (partyGroups.length >= 4) return;
    setPartyGroups(prev => [...prev, emptyPartyGroup()]);
  };

  const removePartyGroup = (pgIdx) => {
    if (partyGroups.length <= 1) return;
    setPartyGroups(prev => prev.filter((_, i) => i !== pgIdx));
  };

  const updatePartyGroup = (pgIdx, key, val) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg : { ...pg, [key]: val }));
  };

  const handleBillToSelect = (pgIdx, _id, party) => {
    const linkedMills = mills.filter(m => m.linked_party_id === party.party_id);
    setPartyGroups(prev => prev.map((pg, i) => {
      if (i !== pgIdx) return pg;
      const updatedPg = {
        ...pg,
        bill_to_name: party.name,
        bill_to_address: party.address || '',
        bill_to_gst: party.gst || '',
      };
      if (isBroker && linkedMills.length > 0) {
        // Broker: auto-set the single linked mill (no mill column shown)
        const autoMill = linkedMills[0];
        updatedPg.subitems = pg.subitems.map(si => ({
          ...si,
          mill_id: autoMill.mill_id,
          mill_name: autoMill.name,
          grade_id: '',
          grade_name: '',
        }));
        loadMillGrades(autoMill.mill_id);
      } else if (!isBroker && linkedMills.length > 0) {
        // Non-broker: clear sub-items with mills not in the linked set
        const oldPartyId = partyMaster.find(p => p.name === pg.bill_to_name)?.party_id;
        if (oldPartyId !== party.party_id) {
          const validMillIds = new Set(linkedMills.map(m => m.mill_id));
          updatedPg.subitems = pg.subitems.map(si =>
            validMillIds.has(si.mill_id) ? si : { ...si, mill_id: '', mill_name: '', grade_id: '', grade_name: '' }
          );
        }
      }
      return updatedPg;
    }));
  };

  const handleShipToSelect = (pgIdx, _id, party) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg : {
      ...pg, ship_to_name: party.name, ship_to_address: party.address || '', ship_to_gst: party.gst || '',
    }));
  };

  const handleSameAsBillTo = (pgIdx) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg : {
      ...pg, ship_to_name: pg.bill_to_name, ship_to_address: pg.bill_to_address, ship_to_gst: pg.bill_to_gst,
    }));
  };

  const handleQuickAddBillTo = async (pgIdx, name) => {
    try {
      const res = await api.post('/masters/parties', { name });
      setPartyMaster(prev => [...prev, res.data]);
      handleBillToSelect(pgIdx, res.data.party_id, res.data);
    } catch (e) { showToast('error', 'Error creating party'); }
  };

  const handleQuickAddShipTo = async (pgIdx, name) => {
    try {
      const res = await api.post('/masters/parties', { name });
      setPartyMaster(prev => [...prev, res.data]);
      handleShipToSelect(pgIdx, res.data.party_id, res.data);
    } catch (e) { showToast('error', 'Error creating party'); }
  };

  const handleSavePartyToList = async (pgIdx, field) => {
    const pg = partyGroups[pgIdx];
    const name = field === 'bill_to' ? pg.bill_to_name : pg.ship_to_name;
    const address = field === 'bill_to' ? pg.bill_to_address : pg.ship_to_address;
    const gst = field === 'bill_to' ? pg.bill_to_gst : pg.ship_to_gst;
    if (!name?.trim()) return;
    if (partyMaster.find(p => p.name.toLowerCase() === name.toLowerCase())) {
      showToast('info', `"${name}" is already in the parties list`);
      return;
    }
    try {
      const res = await api.post('/masters/parties', { name: name.trim(), address: address || '', gst: gst || '' });
      setPartyMaster(prev => [...prev, res.data]);
      showToast('success', `"${res.data.name}" saved to parties list`);
    } catch (e) { showToast('error', 'Could not save party'); }
  };

  // ── Sub-item handlers ────────────────────────────────────────────────────────
  const addSubItem = (pgIdx) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg :
      pg.subitems.length >= 4 ? pg :
      { ...pg, subitems: [...pg.subitems, emptySubItem()] }
    ));
  };

  const removeSubItem = (pgIdx, siIdx) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg :
      pg.subitems.length <= 1 ? pg :
      { ...pg, subitems: pg.subitems.filter((_, j) => j !== siIdx) }
    ));
  };

  const updateSubItem = (pgIdx, siIdx, key, val) => {
    setPartyGroups(prev => prev.map((pg, i) => i !== pgIdx ? pg : {
      ...pg,
      subitems: pg.subitems.map((si, j) => j !== siIdx ? si : { ...si, [key]: val }),
    }));
  };

  const handleMillChange = async (pgIdx, siIdx, millId, mill) => {
    updateSubItem(pgIdx, siIdx, 'mill_id', millId);
    updateSubItem(pgIdx, siIdx, 'mill_name', mill?.name || '');
    updateSubItem(pgIdx, siIdx, 'grade_id', '');
    updateSubItem(pgIdx, siIdx, 'grade_name', '');
    await loadMillGrades(millId);
  };

  const handleGradeChange = (pgIdx, siIdx, gradeId, grade) => {
    updateSubItem(pgIdx, siIdx, 'grade_id', gradeId);
    updateSubItem(pgIdx, siIdx, 'grade_name', grade?.name || '');
  };

  // ── Truck & Location handlers ────────────────────────────────────────────────
  const handleTruckSelect = (truckId, truck) => {
    setForm(f => ({ ...f, truck_id: truckId, truck_no: truck.reg_no, driver_name: truck.driver_name || '' }));
  };

  const handleQuickAddTruck = async (regNo) => {
    try {
      const res = await api.post('/masters/trucks', { reg_no: regNo });
      setTrucks(prev => [...prev, res.data]);
      handleTruckSelect(res.data.truck_id, res.data);
    } catch (e) { showToast('error', 'Error creating truck'); }
  };

  const handleStateChange = (stateId, state) => {
    setForm(f => ({
      ...f, ship_to_state_id: stateId, ship_to_state_name: state?.name || '',
      ship_to_district_id: '', ship_to_district_name: '', ship_to_pincode_id: '', ship_to_pincode_code: '',
    }));
    setDistricts([]); setPincodes([]);
    loadDistricts(stateId);
  };

  const handleDistrictChange = (districtId, district) => {
    setForm(f => ({
      ...f, ship_to_district_id: districtId, ship_to_district_name: district?.name || '',
      ship_to_pincode_id: '', ship_to_pincode_code: '',
    }));
    setPincodes([]);
    loadPincodes(districtId);
  };

  const handlePincodeChange = (pincodeId, pincode) => {
    setForm(f => ({ ...f, ship_to_pincode_id: pincodeId, ship_to_pincode_code: pincode?.code || '' }));
  };

  // ── Truck Edit Request ───────────────────────────────────────────────────────
  const handleSubmitTruckEdit = async () => {
    if (!truckEditForm.new_truck_no) { showToast('error', 'Please enter a truck number'); return; }
    setSubmittingTruckEdit(true);
    try {
      await api.post(`/orders/${orderId}/request-truck-edit`, truckEditForm);
      setTruckEditModal(false);
      setTruckEditForm({ new_truck_id: '', new_truck_no: '', reason: '' });
      setHasPendingTruckEdit(true);
      showToast('success', 'Truck edit request submitted. Awaiting admin approval.');
    } catch (e) {
      showToast('error', e.response?.data?.detail || 'Failed to submit request');
    } finally { setSubmittingTruckEdit(false); }
  };

  // ── Build API payload ────────────────────────────────────────────────────────
  const buildPayload = () => {
    const processedItems = partyGroups.flatMap(pg =>
      pg.subitems
        .filter(si => si.mill_id || si.grade_id || parseFloat(si.quantity) > 0)
        .map(si => ({
          item_id: si.item_id,
          mill_id: si.mill_id,
          mill_name: si.mill_name,
          grade_id: si.grade_id,
          grade_name: si.grade_name,
          quantity: parseFloat(si.quantity) || 0,
          price: si.price ? parseFloat(si.price) : undefined,
          bgn_number: si.bgn_number || undefined,
          bill_to_name: pg.bill_to_name || undefined,
          bill_to_address: pg.bill_to_address || undefined,
          bill_to_gst: pg.bill_to_gst || undefined,
          ship_to_name: pg.ship_to_name || undefined,
          ship_to_address: pg.ship_to_address || undefined,
          ship_to_gst: pg.ship_to_gst || undefined,
        }))
    );
    return {
      ...form,
      bill_to_party_id: '',
      bill_to_name: '',
      bill_to_address: '',
      bill_to_gst: '',
      ship_to_name: '',
      ship_to_address: '',
      ship_to_gst: '',
      items: processedItems,
    };
  };

  const showToast = (type, msg) => {
    setToast({ type, msg });
    setTimeout(() => setToast(null), 4000);
  };

  const handleSaveDraft = async () => {
    setSaving(true); setError('');
    try {
      if (isEdit) {
        await api.put(`/orders/${orderId}`, buildPayload());
        showToast('success', 'Draft saved!');
        setTimeout(() => navigate('/dashboard'), 1000);
      } else {
        const res = await api.post('/orders/', buildPayload());
        showToast('success', 'Draft created!');
        setTimeout(() => navigate(`/orders/${res.data.order_id}/edit`), 1000);
      }
    } catch (e) {
      setError(e.response?.data?.detail || 'Error saving order');
    } finally { setSaving(false); }
  };

  const handleFinalize = async () => {
    if (!form.factory_id) { setError('Factory must be selected before finalizing'); return; }
    setSaving(true); setError('');
    try {
      if (isEdit) {
        await api.put(`/orders/${orderId}`, buildPayload());
        await api.post(`/orders/${orderId}/finalize`);
      } else {
        const res = await api.post('/orders/', buildPayload());
        await api.post(`/orders/${res.data.order_id}/finalize`);
      }
      showToast('success', 'Order finalized! DO number generated.');
      setTimeout(() => navigate('/dashboard'), 1200);
    } catch (e) {
      setError(e.response?.data?.detail || 'Error finalizing order');
    } finally { setSaving(false); }
  };

  if (loading) return (
    <div className="flex items-center justify-center py-20">
      <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
    </div>
  );

  const totalQty = partyGroups.reduce((sum, pg) =>
    sum + pg.subitems.reduce((s, si) => s + (parseFloat(si.quantity) || 0), 0), 0);
  const totalSubitems = partyGroups.reduce((sum, pg) => sum + pg.subitems.length, 0);

  // Broker on a finalized/cancelled order — read-only view
  const brokerReadOnly = isBroker && isEdit && orderStatus && !['DRAFT', null].includes(orderStatus);

  // Transport section JSX (shared between broker-top position and admin-bottom position)
  const transportContent = (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div>
        <Label className="labels">
          Truck / Vehicle No. {form.sell_order_flag && <span className="text-red-500">*</span>}
        </Label>
        <div className="mt-1">
          {brokerReadOnly ? (
            <div className="flex items-center gap-2">
              <Input
                value={form.truck_no || 'Not assigned'}
                disabled
                className="text-sm flex-1 bg-slate-50"
                data-testid="truck-readonly"
              />
              {['FINAL', 'MODIFIED'].includes(orderStatus) && (
                hasPendingTruckEdit ? (
                  <span className="text-xs text-amber-600 font-medium px-2 py-1.5 bg-amber-50 border border-amber-200 rounded whitespace-nowrap" data-testid="pending-truck-badge">
                    Edit Pending
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => setTruckEditModal(true)}
                    className="text-xs text-blue-600 hover:text-blue-800 border border-blue-300 hover:border-blue-500 px-2 py-1.5 rounded whitespace-nowrap transition-colors"
                    data-testid="request-truck-edit-btn"
                  >
                    Request Edit
                  </button>
                )
              )}
            </div>
          ) : (
            form.sell_order_flag ? (
              <Combobox
                items={trucks.map(t => ({ ...t, id: t.truck_id, name: t.reg_no }))}
                value={form.truck_id}
                onChange={handleTruckSelect}
                onQuickAdd={handleQuickAddTruck}
                canCreate
                placeholder="Search truck..."
                data-testid="truck-combobox"
              />
            ) : (
              <Input value="Self Collection" disabled className="text-sm" data-testid="truck-self-collection" />
            )
          )}
        </div>
      </div>
      <div>
        <Label className="labels">Driver Name</Label>
        <Input
          value={form.sell_order_flag ? form.driver_name : ''}
          onChange={e => setField('driver_name', e.target.value)}
          disabled={!form.sell_order_flag || brokerReadOnly}
          className="mt-1 text-sm"
          placeholder="Driver name"
          data-testid="driver-name-input"
        />
      </div>
    </div>
  );

  return (
    <div className="space-y-5 max-w-5xl" data-testid="billing-form-page">
      {/* Toast */}
      {toast && (
        <div className={`fixed top-4 right-4 z-50 flex items-center gap-3 px-4 py-3 rounded-lg shadow-lg text-sm font-medium
          ${toast.type === 'success' ? 'bg-green-600 text-white' : 'bg-red-600 text-white'}`}>
          <CheckCircle size={16} /> {toast.msg}
        </div>
      )}

      {/* Header */}
      <div className="flex items-center gap-4 flex-wrap">
        <button onClick={() => navigate(-1)} className="text-slate-400 hover:text-slate-700 transition-colors" data-testid="back-btn">
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-slate-900 font-['Manrope']">
            {isEdit ? 'Edit Order' : 'New Delivery Order'}
          </h1>
          <p className="text-slate-500 text-sm">Fill in the delivery order details below</p>
        </div>
        {brokerReadOnly && (
          <span className="px-2.5 py-1 bg-amber-50 text-amber-700 border border-amber-200 rounded text-xs font-semibold">
            View Only — Order {orderStatus}
          </span>
        )}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-md px-4 py-3 text-sm text-red-700 flex items-center gap-2" data-testid="form-error">
          <X size={14} /> {error}
        </div>
      )}

      {/* Section 1: Order Configuration */}
      <div className="form-section">
        <div className="form-section-title">Order Configuration</div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <div>
            <Label className="labels">Sell Order?</Label>
            <div className="flex items-center gap-3 mt-2">
              <Switch checked={form.sell_order_flag} onCheckedChange={v => setField('sell_order_flag', v)} disabled={brokerReadOnly} data-testid="sell-order-toggle" />
              <span className="text-sm text-slate-600">{form.sell_order_flag ? 'Yes — Truck Required' : 'No — Self Collection'}</span>
            </div>
          </div>
          <div>
            <Label className="labels">Factory / Consignor *</Label>
            <div className="mt-1">
              <Combobox
                items={factories.map(f => ({ ...f, id: f.factory_id }))}
                value={form.factory_id}
                onChange={(id) => setField('factory_id', id)}
                placeholder="Select factory..."
                disabled={brokerReadOnly}
                data-testid="factory-select"
              />
            </div>
          </div>
          {isSuperAdmin && (
            <div>
              <Label className="labels">Credit Order</Label>
              <div className="flex items-center gap-3 mt-2">
                <Checkbox checked={form.is_credit} onCheckedChange={v => setField('is_credit', v)} id="credit-checkbox" data-testid="credit-checkbox" />
                <label htmlFor="credit-checkbox" className="text-sm text-slate-600 cursor-pointer">Mark as credit order</label>
              </div>
            </div>
          )}
          {isAdminOrAbove && brokers.length > 0 && (
            <div>
              <Label className="labels">Assign to Broker</Label>
              <select
                value={form.assigned_to_broker_id || ''}
                onChange={e => setField('assigned_to_broker_id', e.target.value)}
                className="mt-1 w-full border border-slate-300 rounded-md px-3 py-2 text-sm bg-white focus:outline-none focus:ring-1 focus:ring-blue-500"
                data-testid="assign-broker-select"
              >
                <option value="">— Not assigned —</option>
                {brokers.map(b => <option key={b.user_id} value={b.user_id}>{b.name}</option>)}
              </select>
            </div>
          )}
        </div>
      </div>

      {/* Transport Details — Broker sees this BEFORE parties */}
      {isBroker && (
        <div className="form-section">
          <div className="form-section-title">Transport Details</div>
          {transportContent}
        </div>
      )}

      {/* Section 2: Parties & Items */}
      <div className="form-section">
        <div className="flex items-center justify-between mb-4">
          <div>
            <div className="form-section-title" style={{ marginBottom: 0, paddingBottom: 0, border: 'none' }}>
              Parties &amp; Items
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Up to <strong>4 parties</strong> per DO • Up to <strong>4 grades</strong> per party
              <span className="mx-2 text-slate-300">|</span>
              <span className="font-semibold text-slate-600">Total: {totalQty.toFixed(2)} Qtls</span>
            </p>
          </div>
          {isAdminOrAbove && totalSubitems > 1 && (
            <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer shrink-0">
              <Checkbox checked={sameBgnAll} onCheckedChange={setSameBgnAll} data-testid="same-bgn-toggle" />
              Same BGN for All
              {sameBgnAll && (
                <Input value={commonBgn} onChange={e => setCommonBgn(e.target.value)} placeholder="BGN #" className="w-28 text-xs" data-testid="common-bgn-input" />
              )}
            </label>
          )}
        </div>

        <div className="space-y-4">
          {partyGroups.map((pg, pgIdx) => (
            <PartyGroupCard
              key={pg.pg_id}
              pg={pg}
              pgIdx={pgIdx}
              totalGroups={partyGroups.length}
              isBroker={isBroker}
              sameBgnAll={sameBgnAll}
              mills={mills}
              partyMaster={partyMaster}
              getGradesForMill={getGradesForMill}
              onUpdatePg={(key, val) => updatePartyGroup(pgIdx, key, val)}
              onRemovePg={() => removePartyGroup(pgIdx)}
              onBillToSelect={(id, party) => handleBillToSelect(pgIdx, id, party)}
              onShipToSelect={(id, party) => handleShipToSelect(pgIdx, id, party)}
              onSameAsBillTo={() => handleSameAsBillTo(pgIdx)}
              onQuickAddBillTo={(name) => handleQuickAddBillTo(pgIdx, name)}
              onQuickAddShipTo={(name) => handleQuickAddShipTo(pgIdx, name)}
              onSaveBillToParty={() => handleSavePartyToList(pgIdx, 'bill_to')}
              onSaveShipToParty={() => handleSavePartyToList(pgIdx, 'ship_to')}
              onAddSubItem={() => addSubItem(pgIdx)}
              onRemoveSubItem={(siIdx) => removeSubItem(pgIdx, siIdx)}
              onUpdateSubItem={(siIdx, key, val) => updateSubItem(pgIdx, siIdx, key, val)}
              onMillChange={(siIdx, id, mill) => handleMillChange(pgIdx, siIdx, id, mill)}
              onGradeChange={(siIdx, id, grade) => handleGradeChange(pgIdx, siIdx, id, grade)}
            />
          ))}
        </div>

        {!brokerReadOnly && (partyGroups.length < 4 ? (
          <button onClick={addPartyGroup}
            className="mt-4 flex items-center gap-2 text-sm text-slate-600 hover:text-slate-800 border border-dashed border-slate-300 hover:border-slate-500 rounded-md px-4 py-2.5 w-full justify-center transition-colors"
            data-testid="add-party-btn">
            <Plus size={14} /> Add Party Row {partyGroups.length + 1}
          </button>
        ) : (
          <p className="mt-3 text-xs text-slate-400 text-center">Maximum 4 party rows per DO</p>
        ))}
      </div>

      {/* Section 3: Delivery Destination — hidden for Broker */}
      {!isBroker && (
        <div className="form-section">
          <div className="form-section-title">Delivery Destination</div>
          <p className="text-xs text-slate-400 mb-3">State / District / Pincode for the delivery route (printed on all rows in PDF)</p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <Label className="labels">State</Label>
              <div className="mt-1">
                <Combobox items={states.map(s => ({ ...s, id: s.state_id }))} value={form.ship_to_state_id} onChange={handleStateChange} placeholder="Select state..." data-testid="ship-state-combobox" />
              </div>
            </div>
            <div>
              <Label className="labels">District</Label>
              <div className="mt-1">
                <Combobox items={districts.map(d => ({ ...d, id: d.district_id }))} value={form.ship_to_district_id} onChange={handleDistrictChange} placeholder={form.ship_to_state_id ? 'Select district...' : 'Select state first'} disabled={!form.ship_to_state_id} data-testid="ship-district-combobox" />
              </div>
            </div>
            <div>
              <Label className="labels">Pincode</Label>
              <div className="mt-1">
                <Combobox items={pincodes.map(p => ({ ...p, id: p.pincode_id, name: p.code }))} value={form.ship_to_pincode_id} onChange={handlePincodeChange} placeholder={form.ship_to_district_id ? 'Select pincode...' : 'Select district first'} disabled={!form.ship_to_district_id} data-testid="ship-pincode-combobox" />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Section 4: Transport Details — Admin/SuperAdmin see it here */}
      {!isBroker && (
        <div className="form-section">
          <div className="form-section-title">Transport Details</div>
          {transportContent}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-3 pt-2 pb-4">
        {!brokerReadOnly && (
          <>
            <Button onClick={handleSaveDraft} disabled={saving} variant="outline" className="gap-2" data-testid="save-draft-btn">
              <Save size={15} /> {saving ? 'Saving...' : 'Save Draft'}
            </Button>
            {isAdminOrAbove && (
              <Button onClick={handleFinalize} disabled={saving} className="bg-blue-600 hover:bg-blue-700 text-white gap-2" data-testid="finalize-btn">
                <FileText size={15} /> {saving ? 'Processing...' : 'Finalize & Generate DO'}
              </Button>
            )}
          </>
        )}
        <button onClick={() => navigate(-1)} className="text-slate-500 hover:text-slate-700 text-sm ml-2" data-testid="cancel-form-btn">
          {brokerReadOnly ? 'Back to Dashboard' : 'Cancel'}
        </button>
      </div>

      {/* Truck Edit Request Modal */}
      {truckEditModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
             onClick={e => e.target === e.currentTarget && setTruckEditModal(false)}
             data-testid="truck-edit-modal">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-800">Request Truck Number Change</h3>
              <button onClick={() => setTruckEditModal(false)} className="text-slate-400 hover:text-slate-700">
                <X size={16} />
              </button>
            </div>
            <div className="px-5 py-4 space-y-4">
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">Current Truck</Label>
                <Input value={form.truck_no || 'Not assigned'} disabled className="text-sm bg-slate-50" />
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">Select Existing Truck</Label>
                <Combobox
                  items={trucks.map(t => ({ ...t, id: t.truck_id, name: t.reg_no }))}
                  value={truckEditForm.new_truck_id || ''}
                  onChange={(id, truck) => setTruckEditForm(f => ({ ...f, new_truck_id: id || '', new_truck_no: truck?.reg_no || '' }))}
                  placeholder="Select from existing trucks..."
                  data-testid="request-truck-combobox"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">
                  New Truck Number *
                  <span className="font-normal normal-case text-slate-400 ml-1">(or type directly)</span>
                </Label>
                <Input
                  value={truckEditForm.new_truck_no}
                  onChange={e => setTruckEditForm(f => ({ ...f, new_truck_no: e.target.value, new_truck_id: '' }))}
                  placeholder="e.g. HR26AK9999"
                  className="text-sm font-mono"
                  data-testid="request-truck-input"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">
                  Reason <span className="font-normal normal-case text-slate-400">(optional)</span>
                </Label>
                <Input
                  value={truckEditForm.reason}
                  onChange={e => setTruckEditForm(f => ({ ...f, reason: e.target.value }))}
                  placeholder="e.g. Original truck broke down"
                  className="text-sm"
                  data-testid="truck-edit-reason-input"
                />
              </div>
            </div>
            <div className="flex justify-end gap-3 px-5 py-4 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setTruckEditModal(false)}>Cancel</Button>
              <Button
                size="sm"
                onClick={handleSubmitTruckEdit}
                disabled={submittingTruckEdit || !truckEditForm.new_truck_no}
                className="bg-blue-600 hover:bg-blue-700 text-white"
                data-testid="submit-truck-edit-btn"
              >
                {submittingTruckEdit ? 'Submitting...' : 'Submit Request'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

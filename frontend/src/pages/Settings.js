import React, { useState, useEffect, useCallback } from 'react';
import { useAuth, api } from '../contexts/AuthContext';
import { Plus, Pencil, Trash2, X, Save, RefreshCw, Tags, Eye, EyeOff, KeyRound, Link2 } from 'lucide-react';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Badge } from '../components/ui/badge';
import { CrudTable, Modal, FormField } from '../components/SettingsComponents';

// ─── Settings Page ────────────────────────────────────────────────────────────
export default function Settings() {
  const { user } = useAuth();
  const isAdmin = ['SUPER_ADMIN', 'ADMIN'].includes(user?.role);
  const isSuperAdmin = user?.role === 'SUPER_ADMIN';

  // Data
  const [company, setCompany] = useState({});
  const [factories, setFactories] = useState([]);
  const [parties, setParties] = useState([]);
  const [mills, setMills] = useState([]);
  const [trucks, setTrucks] = useState([]);
  const [grades, setGrades] = useState([]);
  const [states, setStates] = useState([]);
  const [users, setUsers] = useState([]);

  // Modal state
  const [modal, setModal] = useState(null); // { type, item }
  const [form, setForm] = useState({});
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [millGradesModal, setMillGradesModal] = useState(null); // { mill, selected }
  const [userModal, setUserModal] = useState(false);
  const [userForm, setUserForm] = useState({ email: '', name: '', role: 'BROKER', password: '' });
  const [savingUser, setSavingUser] = useState(false);
  const [userModalError, setUserModalError] = useState('');
  const [pwModal, setPwModal] = useState(null); // { user_id, name }
  const [pwValue, setPwValue] = useState('');
  const [pwSaving, setPwSaving] = useState(false);
  const [pwError, setPwError] = useState('');
  const [showNewPw, setShowNewPw] = useState(false);
  const [linkedPartiesModal, setLinkedPartiesModal] = useState(null); // { user, selectedIds }
  const [savingLinkedParties, setSavingLinkedParties] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const reqs = [
        api.get('/masters/self-company'),
        api.get('/masters/factories'),
        api.get('/masters/parties'),
        api.get('/masters/mills'),
        api.get('/masters/trucks'),
        api.get('/masters/grades'),
        api.get('/locations/states'),
      ];
      if (isAdmin) reqs.push(api.get('/auth/users'));
      const results = await Promise.all(reqs);
      setCompany(results[0].data || {});
      setFactories(results[1].data || []);
      setParties(results[2].data || []);
      setMills(results[3].data || []);
      setTrucks(results[4].data || []);
      setGrades(results[5].data || []);
      setStates(results[6].data || []);
      if (isAdmin && results[7]) setUsers(results[7].data || []);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [isAdmin]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const openModal = (type, item = {}) => {
    setModal({ type, item });
    setForm({ ...item });
  };
  const closeModal = () => { setModal(null); setForm({}); };

  const handleSave = async () => {
    setSaving(true);
    try {
      const { type, item } = modal;
      const isNew = !item.id && !item.factory_id && !item.party_id && !item.mill_id && !item.truck_id && !item.grade_id && !item.company_id;

      if (type === 'company') {
        await api.put('/masters/self-company', form);
      } else if (type === 'factory') {
        if (item.factory_id) await api.put(`/masters/factories/${item.factory_id}`, form);
        else await api.post('/masters/factories', form);
      } else if (type === 'party') {
        if (item.party_id) await api.put(`/masters/parties/${item.party_id}`, form);
        else await api.post('/masters/parties', form);
      } else if (type === 'mill') {
        if (item.mill_id) await api.put(`/masters/mills/${item.mill_id}`, form);
        else await api.post('/masters/mills', form);
      } else if (type === 'truck') {
        if (item.truck_id) await api.put(`/masters/trucks/${item.truck_id}`, form);
        else await api.post('/masters/trucks', form);
      } else if (type === 'grade') {
        await api.post('/masters/grades', form);
      }
      closeModal();
      loadAll();
    } catch (e) {
      alert(e.response?.data?.detail || 'Error saving');
    } finally { setSaving(false); }
  };

  const handleDelete = async (type, idKey, id) => {
    // Execute directly - no blocking confirm dialog
    try {
      await api.delete(`/masters/${type}s/${id}`);
      loadAll();
    } catch (e) { alert(e.response?.data?.detail || 'Error deleting'); }
  };

  const handleMillGrades = async (mill) => {
    const res = await api.get(`/masters/mills/${mill.mill_id}/grades`);
    const sel = (res.data || []).map(g => g.grade_id);
    setMillGradesModal({ mill, selected: sel });
  };

  const saveMillGrades = async () => {
    if (!millGradesModal) return;
    setSaving(true);
    try {
      await api.put(`/masters/mills/${millGradesModal.mill.mill_id}/grades`, { grade_ids: millGradesModal.selected });
      setMillGradesModal(null);
    } catch (e) { alert('Error saving grades'); }
    finally { setSaving(false); }
  };

  const handleUserRole = async (userId, newRole) => {
    try {
      await api.patch(`/auth/users/${userId}/role`, { role: newRole });
      loadAll();
    } catch (e) { alert('Error updating role'); }
  };

  const handleToggleActive = async (userId) => {
    try {
      await api.patch(`/auth/users/${userId}/active`);
      loadAll();
    } catch (e) { alert('Error toggling user status'); }
  };

  const handleDeleteUser = async (userId) => {
    try {
      await api.delete(`/auth/users/${userId}`);
      loadAll();
    } catch (e) { alert(e.response?.data?.detail || 'Error deleting user'); }
  };

  const handleAddUser = async () => {
    if (!userForm.email) { setUserModalError('Email is required'); return; }
    setUserModalError('');
    setSavingUser(true);
    try {
      await api.post('/auth/users', userForm);
      setUserModal(false);
      setUserForm({ email: '', name: '', role: 'BROKER', password: '' });
      loadAll();
    } catch (e) {
      setUserModalError(e.response?.data?.detail || 'Error creating user');
    } finally { setSavingUser(false); }
  };

  const handleSetPassword = async () => {
    if (!pwValue || pwValue.length < 6) { setPwError('Password must be at least 6 characters'); return; }
    setPwError('');
    setPwSaving(true);
    try {
      await api.patch(`/auth/users/${pwModal.user_id}/password`, { password: pwValue });
      setPwModal(null);
      setPwValue('');
    } catch (e) {
      setPwError(e.response?.data?.detail || 'Error setting password');
    } finally { setPwSaving(false); }
  };

  const handleManageLinkedParties = (u) => {
    setLinkedPartiesModal({ user: u, selectedIds: u.linked_party_ids || [] });
  };

  const handleSaveLinkedParties = async () => {
    if (!linkedPartiesModal) return;
    setSavingLinkedParties(true);
    try {
      await api.patch(`/auth/users/${linkedPartiesModal.user.user_id}/linked-parties`, {
        party_ids: linkedPartiesModal.selectedIds,
      });
      setLinkedPartiesModal(null);
      loadAll();
    } catch (e) {
      alert(e.response?.data?.detail || 'Error saving linked parties');
    } finally { setSavingLinkedParties(false); }
  };

  const f = (key) => ({
    value: form[key] || '',
    onChange: e => setForm(prev => ({ ...prev, [key]: e.target.value })),
    className: 'text-sm w-full',
  });

  if (loading) return (
    <div className="flex items-center justify-center py-20">
      <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin" />
    </div>
  );

  return (
    <div className="space-y-5" data-testid="settings-page">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 font-['Manrope']">Settings</h1>
        <p className="text-slate-500 text-sm mt-0.5">Manage master data and configurations</p>
      </div>

      <Tabs defaultValue="company">
        <TabsList className="bg-slate-100 p-1 rounded-lg flex flex-wrap gap-1 h-auto">
          {['company', 'factories', 'parties', 'mills', 'trucks', 'grades', 'states', ...(isAdmin ? ['users'] : [])].map(tab => (
            <TabsTrigger key={tab} value={tab} className="capitalize text-xs px-3 py-1.5 rounded-md data-[state=active]:bg-white data-[state=active]:shadow-sm">
              {tab === 'company' ? 'Self Company' : tab}
            </TabsTrigger>
          ))}
        </TabsList>

        {/* Self Company */}
        <TabsContent value="company" className="mt-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-700">Self Company Details</h3>
              {isAdmin && <Button size="sm" onClick={() => openModal('company', company)} className="bg-blue-600 hover:bg-blue-700 text-white text-xs">
                <Pencil size={13} className="mr-1" /> Edit
              </Button>}
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              {[['Name', company.name], ['Short Code (DO Prefix)', company.short_code], ['Address', company.address], ['GSTIN', company.gst]].map(([l, v]) => (
                <div key={l}>
                  <div className="text-xs text-slate-400 font-semibold uppercase mb-0.5">{l}</div>
                  <div className="text-slate-800 font-medium">{v || '—'}</div>
                </div>
              ))}
            </div>
          </div>
        </TabsContent>

        {/* Factories */}
        <TabsContent value="factories" className="mt-4">
          <CrudTable
            title="Factories"
            items={factories.map(f => ({ ...f, id: f.factory_id }))}
            columns={[
              { key: 'name', label: 'Name' },
              { key: 'group_code', label: 'Group Code' },
              { key: 'unit_code', label: 'Unit Code' },
              { key: 'address', label: 'Address' },
            ]}
            canAdd={isAdmin} canEdit={isAdmin} canDelete={isSuperAdmin}
            onAdd={() => openModal('factory', {})}
            onEdit={item => openModal('factory', item)}
            onDelete={item => handleDelete('factory', 'factory_id', item.factory_id)}
          />
        </TabsContent>

        {/* Parties */}
        <TabsContent value="parties" className="mt-4">
          <CrudTable
            title="Parties"
            items={parties.map(p => ({ ...p, id: p.party_id }))}
            columns={[
              { key: 'name', label: 'Name' },
              { key: 'address', label: 'Address' },
              { key: 'gst', label: 'GSTIN' },
            ]}
            canAdd canEdit={isAdmin} canDelete={isAdmin}
            onAdd={() => openModal('party', {})}
            onEdit={item => openModal('party', item)}
            onDelete={item => handleDelete('party', 'party_id', item.party_id)}
          />
        </TabsContent>

        {/* Mills */}
        <TabsContent value="mills" className="mt-4">
          <CrudTable
            title="Mills"
            items={mills.map(m => ({ ...m, id: m.mill_id }))}
            columns={[
              { key: 'name', label: 'Name' },
              {
                key: 'linked_party_id',
                label: 'Linked Party',
                render: (item) => {
                  const p = parties.find(p => p.party_id === item.linked_party_id);
                  return p
                    ? <span className="px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-xs font-medium">{p.name}</span>
                    : <span className="text-slate-300 text-xs">—</span>;
                }
              },
              { key: 'address', label: 'Address' },
              { key: 'gst', label: 'GSTIN' },
            ]}
            canAdd={isAdmin} canEdit={isAdmin} canDelete={isSuperAdmin}
            onAdd={() => openModal('mill', {})}
            onEdit={item => openModal('mill', item)}
            onDelete={item => handleDelete('mill', 'mill_id', item.mill_id)}
            renderExtra={item => (
              <button onClick={() => handleMillGrades(item)}
                className="p-1.5 text-slate-400 hover:text-orange-600 rounded" title="Manage Grades">
                <Tags size={13} />
              </button>
            )}
          />
        </TabsContent>

        {/* Trucks */}
        <TabsContent value="trucks" className="mt-4">
          <CrudTable
            title="Trucks"
            items={trucks.map(t => ({ ...t, id: t.truck_id }))}
            columns={[
              { key: 'reg_no', label: 'Reg. No.', className: 'font-mono font-medium' },
              { key: 'driver_name', label: 'Driver Name' },
            ]}
            canAdd canEdit={isAdmin} canDelete={isAdmin}
            onAdd={() => openModal('truck', {})}
            onEdit={item => openModal('truck', item)}
            onDelete={item => handleDelete('truck', 'truck_id', item.truck_id)}
          />
        </TabsContent>

        {/* Grades */}
        <TabsContent value="grades" className="mt-4">
          <CrudTable
            title="Grades"
            items={grades.map(g => ({ ...g, id: g.grade_id }))}
            columns={[{ key: 'name', label: 'Grade Name' }]}
            canAdd={isAdmin} canEdit={false} canDelete={isSuperAdmin}
            onAdd={() => openModal('grade', {})}
            onEdit={() => {}}
            onDelete={item => handleDelete('grade', 'grade_id', item.grade_id)}
          />
        </TabsContent>

        {/* States */}
        <TabsContent value="states" className="mt-4">
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-700">States (Location Master)</h3>
            </div>
            <div className="p-4 flex flex-wrap gap-2">
              {states.map(s => (
                <span key={s.state_id} className="px-3 py-1 bg-slate-100 text-slate-700 rounded-full text-sm border border-slate-200">
                  {s.name}
                </span>
              ))}
              {states.length === 0 && <p className="text-slate-400 text-sm">No states seeded</p>}
            </div>
          </div>
        </TabsContent>

        {/* Users (Admin only) */}
        {isAdmin && (
          <TabsContent value="users" className="mt-4">
            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200">
                <h3 className="text-sm font-semibold text-slate-700">User Management</h3>
                {isSuperAdmin && (
                  <Button size="sm" onClick={() => { setUserForm({ email: '', name: '', role: 'BROKER', password: '' }); setUserModalError(''); setUserModal(true); }}
                    className="bg-blue-600 hover:bg-blue-700 text-white text-xs gap-1"
                    data-testid="add-user-btn">
                    <Plus size={13} /> Add User
                  </Button>
                )}
              </div>
              <div className="overflow-x-auto">
                <table className="w-full erp-table" data-testid="users-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Status</th>
                      {isAdmin && <th className="text-right">Actions</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {users.map(u => (
                      <tr key={u.user_id} data-testid={`user-row-${u.user_id}`}>
                        <td className="flex items-center gap-2">
                          {u.picture && <img src={u.picture} alt="" className="w-6 h-6 rounded-full" />}
                          <span className="font-medium text-slate-800">{u.name}</span>
                        </td>
                        <td className="text-slate-500 text-xs">{u.email}</td>
                        <td>
                          {isSuperAdmin ? (
                            <select value={u.role} onChange={e => handleUserRole(u.user_id, e.target.value)}
                              className="border border-slate-200 rounded px-2 py-1 text-xs bg-white"
                              data-testid={`user-role-${u.user_id}`}>
                              <option value="SUPER_ADMIN">Super Admin</option>
                              <option value="ADMIN">Admin</option>
                              <option value="BROKER">Broker</option>
                            </select>
                          ) : (
                            <span className="text-xs font-medium text-slate-600">{u.role}</span>
                          )}
                        </td>
                        <td>
                          <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${u.is_active ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-600'}`}>
                            {u.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        {isAdmin && (
                          <td className="text-right">
                            <div className="flex items-center justify-end gap-1">
                              {/* Manage Linked Parties — for Broker users (Admin + SuperAdmin) */}
                              {u.role === 'BROKER' && (
                                <button
                                  onClick={() => handleManageLinkedParties(u)}
                                  className="p-1.5 text-slate-400 hover:text-blue-600 rounded relative"
                                  data-testid={`manage-parties-${u.user_id}`}
                                  title="Manage Linked Parties"
                                >
                                  <Link2 size={13} />
                                  {(u.linked_party_ids?.length > 0) && (
                                    <span className="absolute -top-0.5 -right-0.5 w-3 h-3 bg-blue-500 text-white text-[8px] rounded-full flex items-center justify-center font-bold">
                                      {u.linked_party_ids.length}
                                    </span>
                                  )}
                                </button>
                              )}
                              {/* SuperAdmin-only actions */}
                              {isSuperAdmin && (
                                <>
                                  <button onClick={() => { setPwModal({ user_id: u.user_id, name: u.name }); setPwValue(''); setPwError(''); }}
                                    className="p-1.5 text-slate-400 hover:text-blue-600 rounded"
                                    data-testid={`set-pw-${u.user_id}`}
                                    title="Set Password">
                                    <KeyRound size={13} />
                                  </button>
                                  <button onClick={() => handleToggleActive(u.user_id)}
                                    className="text-xs text-slate-500 hover:text-slate-800 border border-slate-200 rounded px-2 py-1"
                                    data-testid={`toggle-active-${u.user_id}`}>
                                    {u.is_active ? 'Deactivate' : 'Activate'}
                                  </button>
                                  <button onClick={() => handleDeleteUser(u.user_id)}
                                    className="p-1.5 text-slate-400 hover:text-red-600 rounded"
                                    data-testid={`delete-user-${u.user_id}`}
                                    title="Delete user">
                                    <Trash2 size={13} />
                                  </button>
                                </>
                              )}
                            </div>
                          </td>
                        )}
                      </tr>
                    ))}
                    {users.length === 0 && (
                      <tr><td colSpan={5} className="py-8 text-center text-slate-400 text-sm">No users yet</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </TabsContent>
        )}
      </Tabs>

      {/* Add User Modal */}
      {userModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={e => e.target === e.currentTarget && setUserModal(false)}>
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-800">Add New User</h3>
              <button onClick={() => setUserModal(false)} className="text-slate-400 hover:text-slate-700"><X size={16} /></button>
            </div>
            <div className="px-5 py-4 space-y-4">
              {userModalError && (
                <div className="bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm text-red-700" data-testid="user-modal-error">
                  {userModalError}
                </div>
              )}
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">Full Name</Label>
                <Input
                  placeholder="e.g. Rahul Sharma"
                  value={userForm.name}
                  onChange={e => setUserForm(f => ({ ...f, name: e.target.value }))}
                  className="text-sm w-full"
                  data-testid="new-user-name-input"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">Email Address *</Label>
                <Input
                  type="email"
                  placeholder="e.g. rahul@company.com"
                  value={userForm.email}
                  onChange={e => setUserForm(f => ({ ...f, email: e.target.value }))}
                  className="text-sm w-full"
                  data-testid="new-user-email-input"
                />
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">Role *</Label>
                <select
                  value={userForm.role}
                  onChange={e => setUserForm(f => ({ ...f, role: e.target.value }))}
                  className="border border-slate-200 rounded-md px-3 py-2 text-sm bg-white w-full focus:outline-none focus:ring-2 focus:ring-blue-500"
                  data-testid="new-user-role-select"
                >
                  <option value="BROKER">Broker</option>
                  <option value="ADMIN">Admin</option>
                  <option value="SUPER_ADMIN">Super Admin</option>
                </select>
              </div>
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">
                  Password <span className="font-normal text-slate-400 normal-case">(optional — for email login)</span>
                </Label>
                <div className="relative">
                  <Input
                    type={showNewPw ? 'text' : 'password'}
                    placeholder="Min 6 characters"
                    value={userForm.password}
                    onChange={e => setUserForm(f => ({ ...f, password: e.target.value }))}
                    className="text-sm w-full pr-10"
                    data-testid="new-user-password-input"
                  />
                  <button type="button" onClick={() => setShowNewPw(s => !s)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600">
                    {showNewPw ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
                <p className="text-xs text-slate-400 mt-1">Set a password to allow email login. Leave blank for Google sign-in only.</p>
              </div>
            </div>
            <div className="flex justify-end gap-3 px-5 py-4 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setUserModal(false)}>Cancel</Button>
              <Button size="sm" onClick={handleAddUser} disabled={savingUser} className="bg-blue-600 hover:bg-blue-700 text-white"
                data-testid="save-user-btn">
                {savingUser ? 'Adding...' : 'Add User'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Set Password Modal */}
      {pwModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={e => e.target === e.currentTarget && setPwModal(null)}>
          <div className="bg-white rounded-lg shadow-xl w-full max-w-sm">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-800">Set Password — {pwModal.name}</h3>
              <button onClick={() => setPwModal(null)} className="text-slate-400 hover:text-slate-700"><X size={16} /></button>
            </div>
            <div className="px-5 py-4 space-y-3">
              {pwError && (
                <div className="bg-red-50 border border-red-200 rounded-md px-3 py-2 text-sm text-red-700">{pwError}</div>
              )}
              <div>
                <Label className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1 block">New Password</Label>
                <div className="relative">
                  <Input
                    type={showNewPw ? 'text' : 'password'}
                    placeholder="Min 6 characters"
                    value={pwValue}
                    onChange={e => setPwValue(e.target.value)}
                    className="text-sm w-full pr-10"
                    data-testid="set-pw-input"
                    autoFocus
                  />
                  <button type="button" onClick={() => setShowNewPw(s => !s)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600">
                    {showNewPw ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
                <p className="text-xs text-slate-400 mt-1">This user will be able to log in using this password.</p>
              </div>
            </div>
            <div className="flex justify-end gap-3 px-5 py-4 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setPwModal(null)}>Cancel</Button>
              <Button size="sm" onClick={handleSetPassword} disabled={pwSaving} className="bg-blue-600 hover:bg-blue-700 text-white"
                data-testid="save-pw-btn">
                {pwSaving ? 'Saving...' : 'Set Password'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Modal */}
      {modal && (
        <Modal title={`${modal.item.factory_id || modal.item.party_id || modal.item.mill_id || modal.item.truck_id || modal.item.company_id ? 'Edit' : 'New'} ${modal.type.charAt(0).toUpperCase() + modal.type.slice(1)}`}
          onClose={closeModal} onSave={handleSave} saving={saving}>
          {modal.type === 'company' && <>
            <FormField label="Company Name"><Input {...f('name')} /></FormField>
            <FormField label="Short Code (DO Prefix)"><Input {...f('short_code')} placeholder="IPS" /></FormField>
            <FormField label="Address"><Input {...f('address')} /></FormField>
            <FormField label="GSTIN"><Input {...f('gst')} className="font-mono text-sm w-full" /></FormField>
          </>}
          {modal.type === 'factory' && <>
            <FormField label="Factory Name"><Input {...f('name')} /></FormField>
            <div className="grid grid-cols-2 gap-3">
              <FormField label="Group Code"><Input {...f('group_code')} placeholder="BHL" /></FormField>
              <FormField label="Unit Code"><Input {...f('unit_code')} placeholder="GNG" /></FormField>
            </div>
            <FormField label="Address"><Input {...f('address')} /></FormField>
          </>}
          {modal.type === 'party' && <>
            <FormField label="Party Name"><Input {...f('name')} /></FormField>
            <FormField label="Address"><Input {...f('address')} /></FormField>
            <FormField label="GSTIN"><Input {...f('gst')} className="font-mono text-sm w-full" /></FormField>
          </>}
          {modal.type === 'mill' && <>
            <FormField label="Mill Name"><Input {...f('name')} /></FormField>
            <FormField label="Address"><Input {...f('address')} /></FormField>
            <FormField label="GSTIN"><Input {...f('gst')} className="font-mono text-sm w-full" /></FormField>
            <FormField label="Linked Party">
              <select
                value={form.linked_party_id || ''}
                onChange={e => setForm(prev => ({ ...prev, linked_party_id: e.target.value || null }))}
                className="border border-slate-300 rounded-md px-3 py-2 text-sm bg-white w-full focus:outline-none focus:ring-1 focus:ring-blue-500"
                data-testid="mill-linked-party-select"
              >
                <option value="">— No party linked —</option>
                {parties.map(p => (
                  <option key={p.party_id} value={p.party_id}>{p.name}</option>
                ))}
              </select>
              <p className="text-xs text-slate-400 mt-1">Linking a party filters this mill in the billing form when that party is selected.</p>
            </FormField>
          </>}
          {modal.type === 'truck' && <>
            <FormField label="Registration No."><Input {...f('reg_no')} className="font-mono text-sm w-full" placeholder="HR26AK1234" /></FormField>
            <FormField label="Driver Name"><Input {...f('driver_name')} /></FormField>
          </>}
          {modal.type === 'grade' && <>
            <FormField label="Grade Name"><Input {...f('name')} placeholder="M30, S30, OPC53..." /></FormField>
          </>}
        </Modal>
      )}

      {/* Mill Grades Modal */}
      {millGradesModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-800">Grades for: {millGradesModal.mill.name}</h3>
              <button onClick={() => setMillGradesModal(null)} className="text-slate-400 hover:text-slate-700"><X size={16} /></button>
            </div>
            <div className="px-5 py-4">
              <p className="text-xs text-slate-500 mb-3">Select which grades this mill supplies:</p>
              <div className="flex flex-wrap gap-2">
                {grades.map(g => {
                  const selected = millGradesModal.selected.includes(g.grade_id);
                  return (
                    <button key={g.grade_id}
                      onClick={() => setMillGradesModal(prev => ({
                        ...prev,
                        selected: selected
                          ? prev.selected.filter(id => id !== g.grade_id)
                          : [...prev.selected, g.grade_id]
                      }))}
                      className={`px-3 py-1.5 rounded-full text-sm font-medium border transition-colors
                        ${selected ? 'bg-blue-600 text-white border-blue-600' : 'bg-white text-slate-700 border-slate-300 hover:border-blue-400'}`}
                      data-testid={`grade-tag-${g.grade_id}`}
                    >
                      {g.name}
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="flex justify-end gap-3 px-5 py-4 border-t border-slate-100">
              <Button variant="outline" size="sm" onClick={() => setMillGradesModal(null)}>Cancel</Button>
              <Button size="sm" onClick={saveMillGrades} disabled={saving} className="bg-blue-600 hover:bg-blue-700 text-white">
                {saving ? 'Saving...' : 'Save Grades'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Linked Parties Modal */}
      {linkedPartiesModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
             onClick={e => e.target === e.currentTarget && setLinkedPartiesModal(null)}
             data-testid="linked-parties-modal">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-lg max-h-[80vh] flex flex-col">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 shrink-0">
              <div>
                <h3 className="text-sm font-semibold text-slate-800">
                  Linked Parties — {linkedPartiesModal.user.name}
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Select which parties this broker can see and bill for
                </p>
              </div>
              <button onClick={() => setLinkedPartiesModal(null)} className="text-slate-400 hover:text-slate-700">
                <X size={16} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-4">
              {parties.length === 0 ? (
                <p className="text-sm text-slate-400 text-center py-4">No parties in master data yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {parties.map(p => {
                    const isSelected = linkedPartiesModal.selectedIds.includes(p.party_id);
                    return (
                      <label
                        key={p.party_id}
                        className={`flex items-center gap-3 px-3 py-2.5 rounded-lg border cursor-pointer transition-colors
                          ${isSelected ? 'bg-blue-50 border-blue-200' : 'bg-white border-slate-200 hover:border-slate-300'}`}
                        data-testid={`party-option-${p.party_id}`}
                      >
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => {
                            setLinkedPartiesModal(prev => ({
                              ...prev,
                              selectedIds: isSelected
                                ? prev.selectedIds.filter(id => id !== p.party_id)
                                : [...prev.selectedIds, p.party_id],
                            }));
                          }}
                          className="w-4 h-4 rounded border-slate-300 text-blue-600"
                        />
                        <div className="flex-1 min-w-0">
                          <div className="text-sm font-medium text-slate-800">{p.name}</div>
                          {p.address && <div className="text-xs text-slate-400 truncate">{p.address}</div>}
                        </div>
                        {isSelected && (
                          <span className="text-xs text-blue-600 font-medium shrink-0">Linked</span>
                        )}
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
            <div className="flex items-center justify-between px-5 py-4 border-t border-slate-100 shrink-0">
              <span className="text-xs text-slate-500">
                {linkedPartiesModal.selectedIds.length} of {parties.length} parties selected
              </span>
              <div className="flex gap-3">
                <Button variant="outline" size="sm" onClick={() => setLinkedPartiesModal(null)}>Cancel</Button>
                <Button
                  size="sm"
                  onClick={handleSaveLinkedParties}
                  disabled={savingLinkedParties}
                  className="bg-blue-600 hover:bg-blue-700 text-white"
                  data-testid="save-linked-parties-btn"
                >
                  {savingLinkedParties ? 'Saving...' : 'Save Linked Parties'}
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

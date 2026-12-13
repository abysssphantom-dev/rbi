from __future__ import annotations


def get_households_view_script() -> str:
    return r"""
RBI.views.households = async function(root) {
  let state = { q: '', purok_id: '', households: [], puroks: [], inhabitants: [] };
  let searchTimer = null;

  const canEdit = () => RBI.user?.role === 'admin' || RBI.user?.role === 'staff';
  const isAdmin = () => RBI.user?.role === 'admin';

  async function load(keepFocusId = null) {
    const params = new URLSearchParams();
    if (state.q.trim()) params.set('q', state.q.trim());
    if (state.purok_id) params.set('purok_id', state.purok_id);
    const [hhRes, purRes, inhRes] = await Promise.all([
      RBI.api('/api/households?' + params.toString()),
      RBI.api('/api/puroks'),
      RBI.api('/api/inhabitants'),
    ]);
    state.households = hhRes.households || [];
    state.puroks = purRes.puroks || [];
    state.inhabitants = inhRes.inhabitants || [];
    render();
    if (keepFocusId) {
      const el = document.getElementById(keepFocusId);
      if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
    }
  }

  function openPurokModal(confirmId = null) {
    const rowsHtml = state.puroks.length ? state.puroks.map(p => {
      const hasHh = (p.household_count || 0) > 0;
      const isConfirm = String(confirmId) === String(p.id);
      return `
        <div class="detail-list-row">
          <div>
            <div style="font-weight:600;color:#0d2626">${RBI.esc(p.name)}</div>
            <div class="muted">${p.leader_name ? 'Leader: ' + RBI.esc(p.leader_name) + ' · ' : ''}${p.household_count || 0} household${(p.household_count || 0) === 1 ? '' : 's'}${p.description ? ' · ' + RBI.esc(p.description) : ''}</div>
          </div>
          <div class="flex items-center gap-2">
            ${isConfirm ? `
              <button type="button" class="icon-action-btn danger btn-purok-confirm" data-pid="${p.id}" data-pname="${RBI.esc(p.name)}" style="background:#e11d48;color:#fff">Confirm</button>
              <button type="button" class="icon-action-btn btn-purok-cancel">Cancel</button>
            ` : `
              <button type="button" class="icon-action-btn ${hasHh ? '' : 'danger'} btn-purok-del" data-pid="${p.id}" ${hasHh ? 'disabled title="Reassign linked households before deleting this Purok" style="opacity:0.45;cursor:not-allowed"' : ''}>Delete</button>
            `}
          </div>
        </div>
      `;
    }).join('') : '<div class="detail-list-row muted">No Puroks added yet.</div>';

    RBI.openModal('Manage Barangay Puroks', `
      <div class="grid" style="gap:16px">
        <form id="purok-form" class="grid" style="gap:12px">
          <div class="grid grid-2">
            <div><label class="field-label">Purok Name<span class="req-star">*</span></label><input name="name" class="input" required placeholder="e.g. Purok 1 - Casting" /></div>
            <div><label class="field-label">Purok Leader</label><input name="leader_name" class="input" /></div>
          </div>
          <div><label class="field-label">Zone Description</label><input name="description" class="input" /></div>
          <div style="display:flex;justify-content:flex-end">
            <button type="submit" class="btn btn-primary">${RBI_ICONS.plus} Add Purok</button>
          </div>
        </form>
        <div style="border-top:1px solid rgba(19,78,74,0.1);padding-top:14px">
          <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Registered Puroks (${state.puroks.length})</div>
          <div class="detail-list" style="max-height:240px;overflow-y:auto">${rowsHtml}</div>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Close</button>
        </div>
      </div>
    `, { maxWidth: 'lg' });

    document.getElementById('purok-form').onsubmit = async (ev) => {
      ev.preventDefault();
      try {
        const body = Object.fromEntries(new FormData(ev.target).entries());
        await RBI.api('/api/puroks', { method: 'POST', body });
        RBI.notify('Added ' + body.name + '.');
        await load();
        openPurokModal(null);
      } catch (err) {
        RBI.notify(err.message, 'error');
      }
    };
    document.querySelectorAll('.btn-purok-del').forEach(btn => {
      btn.onclick = () => openPurokModal(btn.dataset.pid);
    });
    document.querySelectorAll('.btn-purok-cancel').forEach(btn => {
      btn.onclick = () => openPurokModal(null);
    });
    document.querySelectorAll('.btn-purok-confirm').forEach(btn => {
      btn.onclick = async () => {
        try {
          await RBI.api('/api/puroks/' + btn.dataset.pid, { method: 'DELETE' });
          RBI.notify('Deleted ' + (btn.dataset.pname || 'Purok') + '.');
          if (String(state.purok_id) === String(btn.dataset.pid)) state.purok_id = '';
          await load();
          openPurokModal(null);
        } catch (err) {
          RBI.notify(err.message, 'error');
        }
      };
    });
  }

  function openForm(existing = null) {
    const h = existing || {
      purok_id: state.puroks[0]?.id || '',
      household_type: 'Nuclear / Single Family',
      household_unit: 'Single House',
      house_ownership: 'Owned',
      water_source: 'Level III (Piped)',
      toilet_facility: 'Water-Sealed',
      electricity: 1,
      status: 'active',
    };
    const living = [...(state.inhabitants || [])]
      .filter(i => i.residency_status !== 'Deceased')
      .sort((a, b) => {
        const aIn = existing && String(a.household_id) === String(existing.id) ? 0 : 1;
        const bIn = existing && String(b.household_id) === String(existing.id) ? 0 : 1;
        if (aIn !== bIn) return aIn - bIn;
        return `${a.last_name}, ${a.first_name}`.localeCompare(`${b.last_name}, ${b.first_name}`);
      });
    RBI.openModal(existing ? 'Edit Household Record' : 'Register New Household', `
      <form id="hh-form" class="grid" style="gap:14px">
        <div class="grid grid-3">
          <div><label class="field-label">Household Number (auto-generated if blank)</label><input name="household_number" class="input mono" ${existing ? 'disabled' : ''} placeholder="e.g. HH-01-005" value="${RBI.esc(h.household_number || '')}" /></div>
          <div><label class="field-label">Purok<span class="req-star">*</span></label><select name="purok_id" class="select" required><option value="">Select Purok</option>${state.puroks.map(p => `<option value="${p.id}" ${String(h.purok_id || '') === String(p.id) ? 'selected' : ''}>${RBI.esc(p.name)}</option>`).join('')}</select></div>
          <div><label class="field-label">Household Head</label><select name="head_inhabitant_id" class="select"><option value="">Auto (First Family Head)</option>${living.map(i => `<option value="${i.id}" ${String(h.head_inhabitant_id || '') === String(i.id) ? 'selected' : ''}>${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)})</option>`).join('')}</select></div>
        </div>
        <div class="grid grid-3">
          <div><label class="field-label">Household Name</label><input name="household_name" class="input" placeholder="e.g. Selot Residence" value="${RBI.esc(h.household_name || '')}" /></div>
          <div><label class="field-label">Household Type</label><select name="household_type" class="select">${['Nuclear / Single Family', 'Extended / Multi-Family', 'Single Person', 'Non-Related'].map(v => `<option value="${v}" ${(h.household_type || 'Nuclear / Single Family') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Household Unit</label><select name="household_unit" class="select">${['Single House', 'Duplex', 'Multi-Unit Residential', 'Apartment / Condo', 'Commercial / Mixed', 'Improvised'].map(v => `<option value="${v}" ${(h.household_unit || 'Single House') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
        </div>
        <div class="grid grid-3">
          <div style="grid-column:span 2"><label class="field-label">Street / Compound Address<span class="req-star">*</span></label><input name="address" class="input" required value="${RBI.esc(h.address || '')}" /></div>
          <div><label class="field-label">Monthly Income (PHP)</label><input name="monthly_income" type="number" min="0" step="0.01" class="input mono" placeholder="0.00" value="${RBI.esc(h.monthly_income || '')}" /></div>
        </div>
        <div class="grid grid-3">
          <div><label class="field-label">House Ownership</label><select name="house_ownership" class="select">${['Owned', 'Rented', 'Rent-Free with Consent', 'Amortizing'].map(v => `<option value="${v}" ${(h.house_ownership || 'Owned') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Water Source</label><select name="water_source" class="select">${['Level III (Piped)', 'Level II (Communal)', 'Level I (Deep Well)'].map(v => `<option value="${v}" ${(h.water_source || 'Level III (Piped)') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Toilet Facility</label><select name="toilet_facility" class="select">${['Water-Sealed', 'Shared Water-Sealed', 'Closed Pit'].map(v => `<option value="${v}" ${(h.toilet_facility || 'Water-Sealed') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <label class="check-label"><input type="checkbox" name="electricity" ${h.electricity ? 'checked' : ''} /> Connected to Electricity</label>
          <div style="width:160px">
            <select name="status" class="select">
              <option value="active" ${(h.status || 'active') === 'active' ? 'selected' : ''}>Active</option>
              <option value="vacant" ${h.status === 'vacant' ? 'selected' : ''}>Vacant</option>
              <option value="archived" ${h.status === 'archived' ? 'selected' : ''}>Archived</option>
            </select>
          </div>
        </div>
        <div><label class="field-label">Notes</label><input name="notes" class="input" value="${RBI.esc(h.notes || '')}" /></div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${RBI_ICONS.households} ${existing ? 'Save Changes' : 'Create Household'}</button>
        </div>
      </form>
    `, { maxWidth: 'xl' });

    document.getElementById('hh-form').onsubmit = async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const body = Object.fromEntries(fd.entries());
      body.purok_id = Number(body.purok_id);
      body.head_inhabitant_id = body.head_inhabitant_id ? Number(body.head_inhabitant_id) : null;
      body.monthly_income = Number(body.monthly_income) || 0;
      body.electricity = fd.get('electricity') === 'on';
      try {
        if (existing) {
          await RBI.api('/api/households/' + existing.id, { method: 'PUT', body });
          RBI.notify('Household record updated.');
        } else {
          const res = await RBI.api('/api/households', { method: 'POST', body });
          RBI.notify('Created household ' + (res.household_number || '') + '.');
        }
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message, 'error');
      }
    };
  }

  async function openDetailModal(id) {
    try {
      const detail = await RBI.api('/api/households/' + id);
      let activeTab = 'members';
      let famFilter = 'all';
      let assistScope = 'all';

      function renderDetailBody() {
        const hh = detail.household || {};
        const families = detail.families || [];
        const members = detail.members || [];
        const assistance = detail.assistance || [];
        const vax = detail.vaccinations || [];
        const filteredMembers = members.filter(m => famFilter === 'all' || String(m.family_id) === famFilter);

        let tabHtml = '';
        if (activeTab === 'members') {
          tabHtml = `
            <div class="grid" style="gap:18px">
              <div>
                <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Families in this Household (${families.length})</div>
                <div class="detail-list">
                  ${families.length ? families.map(f => {
                    const fm = members.filter(m => m.family_id === f.id);
                    const comp = RBI.classifyFamilyComposition(fm);
                    return `
                      <div class="detail-list-row">
                        <div><span class="mono" style="font-weight:600;color:#134e4a">${RBI.esc(f.family_code)}</span> · <strong>${RBI.esc(f.family_name)}</strong> · <span style="color:#0f766e;font-weight:500">${RBI.esc(comp)}</span></div>
                        <span class="muted">Head: ${RBI.esc(f.head_name || 'Unassigned')}</span>
                      </div>
                    `;
                  }).join('') : '<div class="detail-list-row muted">No families linked yet.</div>'}
                </div>
              </div>
              <div>
                <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div style="font-size:12px;font-weight:600;color:#334155">Household Members (${filteredMembers.length})</div>
                  ${families.length > 1 ? `
                    <div class="seg-bar">
                      <button type="button" class="seg-btn ${famFilter === 'all' ? 'active' : ''}" data-ff="all">All Families</button>
                      ${families.map(f => `<button type="button" class="seg-btn ${famFilter === String(f.id) ? 'active' : ''}" data-ff="${f.id}">${RBI.esc(f.family_code)}</button>`).join('')}
                    </div>
                  ` : ''}
                </div>
                <div class="table-wrap">
                  <table class="data-table" style="font-size:12.5px">
                    <thead><tr><th>RBI ID</th><th>Name</th><th>Family</th><th>Role</th><th>Sex / Age</th><th>Status</th></tr></thead>
                    <tbody>
                      ${filteredMembers.length ? filteredMembers.map(m => `
                        <tr>
                          <td class="mono">${RBI.esc(m.rbi_id)}</td>
                          <td style="font-weight:600;color:#0d2626">${RBI.esc(m.last_name)}, ${RBI.esc(m.first_name)}</td>
                          <td class="mono">${RBI.esc(m.family_code || '—')}</td>
                          <td>${RBI.esc(m.relationship_to_head || '')}</td>
                          <td class="mono">${RBI.esc(m.sex)} · ${RBI.esc(m.age ?? '')}</td>
                          <td>${RBI.esc(m.residency_status)}</td>
                        </tr>
                      `).join('') : '<tr><td colspan="6" class="muted">No members assigned.</td></tr>'}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          `;
        } else if (activeTab === 'assistance') {
          const resolveScope = a => a.beneficiary_scope || (a.inhabitant_id ? 'Resident' : a.family_id ? 'Family' : 'Household');
          const filteredAssist = assistance.filter(a => assistScope === 'all' || resolveScope(a) === assistScope);
          const countFor = sc => assistance.filter(a => resolveScope(a) === sc).length;
          tabHtml = `
            <div>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div style="font-size:12px;font-weight:600;color:#334155">Recorded Assistance & Relief History (${filteredAssist.length})</div>
                <div class="seg-bar">
                  <button type="button" class="seg-btn ${assistScope === 'all' ? 'active' : ''}" data-ascope="all">All (${assistance.length})</button>
                  <button type="button" class="seg-btn ${assistScope === 'Household' ? 'active' : ''}" data-ascope="Household">For Household (${countFor('Household')})</button>
                  <button type="button" class="seg-btn ${assistScope === 'Family' ? 'active' : ''}" data-ascope="Family">For Family (${countFor('Family')})</button>
                  <button type="button" class="seg-btn ${assistScope === 'Resident' ? 'active' : ''}" data-ascope="Resident">For Resident (${countFor('Resident')})</button>
                </div>
              </div>
              ${filteredAssist.length ? `
                <div class="table-wrap">
                  <table class="data-table" style="font-size:12.5px">
                    <thead><tr><th>Date</th><th>Program</th><th>Classification</th><th>For</th><th>Beneficiary</th><th>Aid Type</th><th class="text-right">Value</th></tr></thead>
                    <tbody>
                      ${filteredAssist.map(a => {
                        const sc = resolveScope(a);
                        const scLabel = sc === 'Household' ? 'For Household' : sc === 'Family' ? 'For Family' : 'For Resident';
                        const scColor = sc === 'Household' ? '#0f766e' : sc === 'Family' ? '#4338ca' : '#334155';
                        return `
                          <tr>
                            <td class="mono">${RBI.esc(a.date_given)}</td>
                            <td style="font-weight:600">${RBI.esc(a.program_title)}</td>
                            <td style="font-weight:600;color:${a.relief_category === 'Calamity-Related Relief' ? '#b45309' : '#0f766e'}">${RBI.esc(a.relief_category || 'Regular Program')}</td>
                            <td style="font-weight:600;color:${scColor};white-space:nowrap">${scLabel}</td>
                            <td>${RBI.esc(a.beneficiary_name || '')}</td>
                            <td>${RBI.esc(a.assistance_type || '')}</td>
                            <td class="text-right mono" style="font-weight:600;color:#134e4a">${RBI.esc(a.amount_or_value || '')}</td>
                          </tr>
                        `;
                      }).join('')}
                    </tbody>
                  </table>
                </div>
              ` : `<div class="detail-list"><div class="detail-list-row muted">${assistance.length ? 'No assistance records match the selected scope filter.' : 'No regular program or calamity-related relief disbursements recorded for this household yet.'}</div></div>`}
            </div>
          `;
        } else {
          tabHtml = detail.vaccinationRestricted ? `
            <div class="alert-amber flex items-center gap-3">
              <span style="width:18px;height:18px;display:inline-flex;flex-shrink:0">${RBI_ICONS.shieldCheck}</span>
              <div>
                <div style="font-weight:700">Protected Health Information (RBAC Restricted)</div>
                <div style="margin-top:2px">Vaccination records are accessible only to Barangay Administrators and Health Officers to safeguard resident health privacy.</div>
              </div>
            </div>
          ` : `
            <div>
              <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Household Member Vaccination Entries (${vax.length})</div>
              ${vax.length ? `
                <div class="table-wrap">
                  <table class="data-table" style="font-size:12.5px">
                    <thead><tr><th>Date</th><th>Resident</th><th>Vaccine & Dose</th><th>Facility / Lot</th><th>Next Due</th></tr></thead>
                    <tbody>
                      ${vax.map(v => `
                        <tr>
                          <td class="mono">${RBI.esc(v.date_administered)}</td>
                          <td><strong>${RBI.esc(v.inhabitant_name)}</strong><div class="muted mono">${RBI.esc(v.rbi_id)}</div></td>
                          <td style="font-weight:600;color:#134e4a">${RBI.esc(v.vaccine_name)} · ${RBI.esc(v.dose_number)}</td>
                          <td class="muted">${RBI.esc(v.facility || '—')} ${v.lot_number ? '· Lot ' + RBI.esc(v.lot_number) : ''}</td>
                          <td class="mono muted">${RBI.esc(v.next_due_date || '—')}</td>
                        </tr>
                      `).join('')}
                    </tbody>
                  </table>
                </div>
              ` : '<div class="detail-list"><div class="detail-list-row muted">No vaccination entries recorded for members of this household.</div></div>'}
            </div>
          `;
        }

        const hhType = hh.household_type || (families.length > 1 ? 'Extended / Multi-Family' : 'Nuclear / Single Family');
        const bodyHtml = `
          <div class="grid" style="gap:18px">
            <div class="grid grid-3" style="gap:14px;padding-bottom:14px;border-bottom:1px solid rgba(19,78,74,0.1);font-size:12px">
              <div><div class="muted">Household Head</div><div style="font-weight:600;color:#134e4a;margin-top:2px">${RBI.esc(hh.primary_head || 'Unassigned')}</div></div>
              <div><div class="muted">Household Type</div><div style="font-weight:600;color:#0f766e;margin-top:2px">${RBI.esc(hhType)}</div></div>
              <div><div class="muted">Families / Members</div><div class="mono" style="font-weight:600;color:#134e4a;margin-top:2px">${families.length} families · ${members.length} members</div></div>
              <div><div class="muted">Ownership</div><div style="font-weight:600;color:#0d2626;margin-top:2px">${RBI.esc(hh.house_ownership || '—')}</div></div>
              <div><div class="muted">Water Source</div><div style="font-weight:600;color:#0d2626;margin-top:2px">${RBI.esc(hh.water_source || '—')}</div></div>
              <div><div class="muted">Sanitation</div><div style="font-weight:600;color:#0d2626;margin-top:2px">${RBI.esc(hh.toilet_facility || '—')}</div></div>
            </div>
            <div class="seg-bar">
              <button type="button" class="seg-btn ${activeTab === 'members' ? 'active' : ''}" data-htab="members">${RBI_ICONS.families} Members & Families (${members.length})</button>
              <button type="button" class="seg-btn ${activeTab === 'assistance' ? 'active' : ''}" data-htab="assistance">${RBI_ICONS.assistance} Assistance History (${assistance.length})</button>
              <button type="button" class="seg-btn ${activeTab === 'vaccinations' ? 'active' : ''}" data-htab="vaccinations">${RBI_ICONS.health} Vaccination Entries (${detail.vaccinationRestricted ? 'Restricted' : vax.length})</button>
            </div>
            ${tabHtml}
            <div class="form-footer">
              <button type="button" class="btn btn-primary" id="hh-det-print">${RBI_ICONS.printer} Print Household Record (RBI Form A)</button>
            </div>
          </div>
        `;

        RBI.openModal('Household ' + (hh.household_number || ''), bodyHtml, {
          subtitle: `${hh.address || ''} · ${hh.purok_name || ''} · ${hhType}`,
          maxWidth: '3xl',
          maximizable: true,
        });
        document.querySelectorAll('[data-htab]').forEach(b => { b.onclick = () => { activeTab = b.dataset.htab; renderDetailBody(); }; });
        document.querySelectorAll('[data-ff]').forEach(b => { b.onclick = () => { famFilter = b.dataset.ff; renderDetailBody(); }; });
        document.querySelectorAll('[data-ascope]').forEach(b => { b.onclick = () => { assistScope = b.dataset.ascope; renderDetailBody(); }; });
        document.getElementById('hh-det-print').onclick = () => { RBI.closeModal(); RBI.openReport('form_a', { householdId: hh.id }); };
      }

      renderDetailBody();
    } catch (err) {
      RBI.notify(err.message, 'error');
    }
  }

  function render() {
    root.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h1 style="margin:0;font-size:24px;font-weight:700;letter-spacing:-0.02em">Household Management</h1>
          <p style="margin:3px 0 0;font-size:13.5px;color:#475569">Organize barangay dwellings by Purok, inspect multi-family occupancy, and print RBI Form A sheets.</p>
        </div>
        <div class="flex items-center gap-2">
          ${isAdmin() ? '<button type="button" class="btn btn-secondary" id="btn-add-purok">Manage Puroks</button>' : ''}
          ${canEdit() ? `<button type="button" class="btn btn-primary" id="btn-add-hh">${RBI_ICONS.plus} Add Household</button>` : ''}
        </div>
      </div>

      <div class="glass-card mb-4 flex flex-wrap items-center justify-between gap-3" style="padding:16px">
        <div class="flex flex-wrap items-center gap-3">
          <div style="width:240px">
            <select id="hh-purok" class="select">
              <option value="">All Puroks (${state.puroks.length})</option>
              ${state.puroks.map(p => `<option value="${p.id}" ${String(state.purok_id) === String(p.id) ? 'selected' : ''}>${RBI.esc(p.name)}</option>`).join('')}
            </select>
          </div>
          ${(state.purok_id || state.q) ? '<button type="button" id="hh-clear" style="border:none;background:none;color:#115e59;font-size:12px;font-weight:600;cursor:pointer">Clear filters</button>' : ''}
        </div>
        <div class="search-field-wrap" style="max-width:320px">
          ${RBI_ICONS.search}
          <input id="hh-q" class="input" placeholder="Search household no. or address..." value="${RBI.esc(state.q)}" />
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Household No.</th><th>Purok & Address</th><th>Household Head</th><th class="text-center" style="text-align:center">Families</th><th class="text-center" style="text-align:center">Active Members</th><th>Utilities</th><th class="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${state.households.length ? state.households.map(h => `
              <tr>
                <td class="mono" style="font-size:12px;font-weight:600;color:#134e4a;white-space:nowrap">${RBI.esc(h.household_number)}</td>
                <td>
                  <div style="font-weight:600;color:#0d2626">${RBI.esc(h.address || '')}</div>
                  <div class="muted">${RBI.esc(h.purok_name || '')} · ${RBI.esc(h.house_ownership || 'Owned')}${h.household_type ? ' · ' + RBI.esc(h.household_type) : ''}</div>
                </td>
                <td style="color:#334155">${RBI.esc(h.primary_head || '—')}</td>
                <td class="text-center mono" style="text-align:center">${h.family_count ?? 0}</td>
                <td class="text-center mono" style="text-align:center;font-weight:600;color:#134e4a">${h.member_count ?? 0}</td>
                <td style="font-size:12px;color:#475569">${RBI.esc(h.water_source || '')} · ${h.electricity ? 'Power' : 'No Power'}</td>
                <td class="text-right" style="white-space:nowrap">
                  <button type="button" class="icon-action-btn teal btn-det-hh" data-id="${h.id}" title="Show Household Details">${RBI_ICONS.eye} Details</button>
                  ${canEdit() ? `<button type="button" class="icon-action-btn btn-edit-hh" data-id="${h.id}" title="Edit Household">${RBI_ICONS.edit}</button>` : ''}
                  <button type="button" class="icon-action-btn btn-print-hh" data-id="${h.id}" title="Print Household Record (RBI Form A)">${RBI_ICONS.printer}</button>
                </td>
              </tr>
            `).join('') : '<tr><td colspan="7" class="muted" style="text-align:center;padding:34px">No households found in this Purok.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;

    document.getElementById('btn-add-purok')?.addEventListener('click', () => openPurokModal(null));
    document.getElementById('btn-add-hh')?.addEventListener('click', () => openForm(null));
    document.getElementById('hh-purok').onchange = (e) => { state.purok_id = e.target.value; load(); };
    document.getElementById('hh-q').oninput = (e) => {
      state.q = e.target.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => load('hh-q'), 200);
    };
    document.getElementById('hh-clear')?.addEventListener('click', () => { state.purok_id = ''; state.q = ''; load(); });
    root.querySelectorAll('.btn-det-hh').forEach(btn => { btn.onclick = () => openDetailModal(Number(btn.dataset.id)); });
    root.querySelectorAll('.btn-edit-hh').forEach(btn => {
      btn.onclick = () => {
        const found = state.households.find(x => String(x.id) === btn.dataset.id);
        if (found) openForm(found);
      };
    });
    root.querySelectorAll('.btn-print-hh').forEach(btn => {
      btn.onclick = () => RBI.openReport('form_a', { householdId: Number(btn.dataset.id) });
    });
  }

  await load();
};
"""

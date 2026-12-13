from __future__ import annotations


def get_assistance_view_script() -> str:
    return r"""
RBI.views.assistance = async function(root) {
  let state = {
    programs: [],
    records: [],
    inhabitants: [],
    families: [],
    households: [],
    programFilter: '',
    reliefCategoryFilter: '',
    scopeFilter: '',
    q: '',
    loading: true,
    confirmDeleteProgId: null,
  };
  let searchTimer = null;

  const canEdit = () => RBI.user?.role === 'admin' || RBI.user?.role === 'staff';

  async function load(keepFocusId = null) {
    state.loading = true;
    if (!keepFocusId) render();
    try {
      const params = new URLSearchParams();
      if (state.programFilter) params.set('program_id', state.programFilter);
      if (state.reliefCategoryFilter) params.set('relief_category', state.reliefCategoryFilter);
      if (state.scopeFilter) params.set('beneficiary_scope', state.scopeFilter);
      if (state.q.trim()) params.set('q', state.q.trim());

      const [pRes, rRes, iRes, fRes, hRes] = await Promise.all([
        RBI.api('/api/assistance/programs'),
        RBI.api('/api/assistance/records?' + params.toString()),
        RBI.api('/api/inhabitants'),
        RBI.api('/api/families'),
        RBI.api('/api/households'),
      ]);
      state.programs = pRes.programs || [];
      state.records = rRes.records || [];
      state.inhabitants = iRes.inhabitants || [];
      state.families = fRes.families || [];
      state.households = hRes.households || [];
    } catch (err) {
      RBI.notify(err.message || 'Failed to load assistance records.', 'error');
    } finally {
      state.loading = false;
      render();
      if (keepFocusId) {
        const el = document.getElementById(keepFocusId);
        if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
      }
    }
  }

  function openProgramModal() {
    const today = new Date().toISOString().slice(0, 10);
    RBI.openModal('Create Assistance Program', `
      <form id="prog-form" class="grid" style="gap:16px">
        <div>
          <label class="field-label">Program Title <span class="req-star">*</span></label>
          <input id="pr-title" type="text" class="input" required />
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Category <span class="req-star">*</span></label>
            <select id="pr-cat" class="select">
              <option value="Health &amp; Nutrition">Health &amp; Nutrition</option>
              <option value="Educational Support">Educational Support</option>
              <option value="Livelihood &amp; PWD">Livelihood &amp; PWD</option>
              <option value="Disaster Relief">Disaster Relief</option>
              <option value="Social Welfare" selected>Social Welfare</option>
            </select>
          </div>
          <div>
            <label class="field-label">Sponsor / Agency</label>
            <input id="pr-sponsor" type="text" class="input" value="Barangay LGU" />
          </div>
        </div>
        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Budget (PHP)</label>
            <input id="pr-budget" type="number" min="0" class="input" value="0" />
          </div>
          <div>
            <label class="field-label">Start Date <span class="req-star">*</span></label>
            <input id="pr-start" type="date" class="input" required value="${today}" />
          </div>
          <div>
            <label class="field-label">End Date</label>
            <input id="pr-end" type="date" class="input" />
          </div>
        </div>
        <div>
          <label class="field-label">Description</label>
          <textarea id="pr-desc" class="textarea" rows="2"></textarea>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Program</button>
        </div>
      </form>
    `, { maxWidth: 'lg' });

    document.getElementById('prog-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await RBI.api('/api/assistance/programs', {
          method: 'POST',
          body: {
            title: document.getElementById('pr-title').value.trim(),
            category: document.getElementById('pr-cat').value,
            sponsor: document.getElementById('pr-sponsor').value.trim(),
            budget: Number(document.getElementById('pr-budget').value) || 0,
            start_date: document.getElementById('pr-start').value,
            end_date: document.getElementById('pr-end').value,
            status: 'Active',
            description: document.getElementById('pr-desc').value.trim(),
          },
        });
        RBI.notify('Assistance program created.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to create program.', 'error');
      }
    };
  }

  function openRecordModal() {
    const today = new Date().toISOString().slice(0, 10);
    const defaultProg = state.programs[0] ? String(state.programs[0].id) : '';
    RBI.openModal('Record Community Assistance Release', `
      <form id="rec-form" class="grid" style="gap:16px">
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Assistance Program <span class="req-star">*</span></label>
            <select id="rc-prog" class="select" required>
              <option value="">Choose program...</option>
              ${state.programs.map(p => `<option value="${p.id}" ${String(p.id) === defaultProg ? 'selected' : ''}>${RBI.esc(p.title)}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="field-label">Relief Classification <span class="req-star">*</span></label>
            <select id="rc-relief" class="select" required>
              <option value="Regular Program">Regular Program</option>
              <option value="Calamity-Related Relief">Calamity-Related Relief</option>
            </select>
          </div>
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Assistance For <span class="req-star">*</span></label>
            <select id="rc-scope" class="select" required>
              <option value="Household" selected>For Household (Entire Household)</option>
              <option value="Family">For Family (Specific Family Only)</option>
              <option value="Resident">For Resident (Individual Resident)</option>
            </select>
          </div>
          <div id="rc-target-hh">
            <label class="field-label">Beneficiary Household <span class="req-star">*</span></label>
            <select id="rc-hh" class="select" required>
              <option value="">Choose household...</option>
              ${state.households.map(h => `<option value="${h.id}">${RBI.esc(h.household_number)}${h.household_name ? ' — ' + RBI.esc(h.household_name) : ''}${h.purok_name ? ' (' + RBI.esc(h.purok_name) + ')' : ''}</option>`).join('')}
            </select>
          </div>
          <div id="rc-target-fam" style="display:none">
            <label class="field-label">Beneficiary Family <span class="req-star">*</span></label>
            <select id="rc-fam" class="select">
              <option value="">Choose family...</option>
              ${state.families.map(f => `<option value="${f.id}">${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)}${f.household_number ? ' (' + RBI.esc(f.household_number) + ')' : ''}</option>`).join('')}
            </select>
          </div>
          <div id="rc-target-inh" style="display:none">
            <label class="field-label">Beneficiary Resident <span class="req-star">*</span></label>
            <select id="rc-inh" class="select">
              <option value="">Choose resident...</option>
              ${state.inhabitants.map(i => `<option value="${i.id}">${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)})</option>`).join('')}
            </select>
          </div>
        </div>
        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Assistance Type <span class="req-star">*</span></label>
            <input id="rc-type" type="text" class="input" required placeholder="e.g. Food Pack, Cash Aid" />
          </div>
          <div>
            <label class="field-label">Amount or Value <span class="req-star">*</span></label>
            <input id="rc-val" type="text" class="input" required placeholder="e.g. PHP 3,000" />
          </div>
          <div>
            <label class="field-label">Date Given <span class="req-star">*</span></label>
            <input id="rc-date" type="date" class="input" required value="${today}" />
          </div>
        </div>
        <div>
          <label class="field-label">Remarks</label>
          <input id="rc-remarks" type="text" class="input" />
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${RBI_ICONS.assistance} Record Release</button>
        </div>
      </form>
    `, { maxWidth: 'lg' });

    const scopeSel = document.getElementById('rc-scope');
    const hhWrap = document.getElementById('rc-target-hh');
    const famWrap = document.getElementById('rc-target-fam');
    const inhWrap = document.getElementById('rc-target-inh');
    const hhSel = document.getElementById('rc-hh');
    const famSel = document.getElementById('rc-fam');
    const inhSel = document.getElementById('rc-inh');

    function syncScopeTarget() {
      const sc = scopeSel.value;
      hhWrap.style.display = sc === 'Household' ? '' : 'none';
      famWrap.style.display = sc === 'Family' ? '' : 'none';
      inhWrap.style.display = sc === 'Resident' ? '' : 'none';
      hhSel.required = sc === 'Household';
      famSel.required = sc === 'Family';
      inhSel.required = sc === 'Resident';
    }
    scopeSel.onchange = syncScopeTarget;
    syncScopeTarget();

    document.getElementById('rec-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        const sc = scopeSel.value;
        await RBI.api('/api/assistance/records', {
          method: 'POST',
          body: {
            program_id: Number(document.getElementById('rc-prog').value),
            beneficiary_scope: sc,
            inhabitant_id: sc === 'Resident' && inhSel.value ? Number(inhSel.value) : null,
            family_id: sc === 'Family' && famSel.value ? Number(famSel.value) : null,
            household_id: sc === 'Household' && hhSel.value ? Number(hhSel.value) : null,
            assistance_type: document.getElementById('rc-type').value.trim(),
            relief_category: document.getElementById('rc-relief').value,
            amount_or_value: document.getElementById('rc-val').value.trim(),
            date_given: document.getElementById('rc-date').value,
            remarks: document.getElementById('rc-remarks').value.trim(),
          },
        });
        RBI.notify('Assistance distribution recorded.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to record assistance.', 'error');
      }
    };
  }

  async function deleteRecord(id) {
    try {
      await RBI.api('/api/assistance/records/' + id, { method: 'DELETE' });
      RBI.notify('Assistance entry removed.');
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Delete failed.', 'error');
    }
  }

  async function deleteProgram(id) {
    try {
      await RBI.api('/api/assistance/programs/' + id, { method: 'DELETE' });
      RBI.notify('Assistance program removed.');
      state.confirmDeleteProgId = null;
      if (state.programFilter === String(id)) {
        state.programFilter = '';
      }
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Failed to delete program.', 'error');
    }
  }

  function render() {
    const isAdmin = RBI.user?.role === 'admin';
    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1 class="page-title">Community Assistance</h1>
          <p class="page-sub">Track barangay welfare programs, beneficiaries, distribution dates, and aid history.</p>
        </div>
        ${canEdit() ? `
          <div class="flex items-center gap-2">
            <button class="btn btn-secondary" id="btn-new-prog">New Program</button>
            <button class="btn btn-primary" id="btn-new-rec">${RBI_ICONS.plus} Record Assistance</button>
          </div>
        ` : ''}
      </div>

      ${state.programs.length > 0 ? `
        <div class="grid grid-3" style="gap:16px">
          ${state.programs.map(p => `
            <div class="glass-card" style="padding:20px;display:flex;flex-direction:column;justify-content:space-between">
              <div>
                <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px">
                  <div style="font-size:12px;color:#64748b">${RBI.esc(p.category || '')} · ${RBI.esc(p.status || 'Active')}</div>
                  ${isAdmin ? (state.confirmDeleteProgId === p.id ? `
                    <div style="display:inline-flex;align-items:center;gap:4px;flex-shrink:0">
                      <button type="button" class="btn btn-sm" style="background:#dc2626;color:#ffffff;border:none;padding:3px 8px;font-size:11px" data-confirm-del-prog="${p.id}">Confirm</button>
                      <button type="button" class="btn btn-secondary btn-sm" style="padding:3px 8px;font-size:11px" data-cancel-del-prog="1">Cancel</button>
                    </div>
                  ` : `
                    <button type="button" class="icon-action-btn danger" data-del-prog="${p.id}" title="Delete Program" style="margin:-4px -4px 0 0;flex-shrink:0">${RBI_ICONS.trash}</button>
                  `) : ''}
                </div>
                <div style="font-size:15px;font-weight:700;color:#0d2626;margin-top:4px">${RBI.esc(p.title)}</div>
                <div style="font-size:12px;color:#475569;margin-top:8px;line-height:1.5">${RBI.esc(p.description || p.sponsor || '')}</div>
              </div>
              <div style="margin-top:16px;padding-top:12px;border-top:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between;font-size:12px">
                <span class="mono" style="color:#115e59;font-weight:700">PHP ${Number(p.budget || 0).toLocaleString()}</span>
                <span class="mono" style="color:#64748b">${Number(p.beneficiary_count || 0)} releases</span>
              </div>
            </div>
          `).join('')}
        </div>
      ` : ''}

      <div class="glass-card" style="padding:16px">
        <div class="flex flex-wrap gap-3">
          <div class="search-field-wrap" style="flex:1;min-width:220px">
            ${RBI_ICONS.search}
            <input id="aid-search" type="text" class="input" value="${RBI.esc(state.q)}" placeholder="Search beneficiary, program, or aid type..." />
          </div>
          <select id="aid-prog-filter" class="select" style="width:240px">
            <option value="">All Assistance Programs</option>
            ${state.programs.map(p => `<option value="${p.id}" ${String(p.id) === state.programFilter ? 'selected' : ''}>${RBI.esc(p.title)}</option>`).join('')}
          </select>
          <select id="aid-relief-filter" class="select" style="width:205px">
            <option value="">All Classifications</option>
            <option value="Regular Program" ${state.reliefCategoryFilter === 'Regular Program' ? 'selected' : ''}>Regular Program</option>
            <option value="Calamity-Related Relief" ${state.reliefCategoryFilter === 'Calamity-Related Relief' ? 'selected' : ''}>Calamity-Related Relief</option>
          </select>
          <select id="aid-scope-filter" class="select" style="width:185px">
            <option value="">All Recipients</option>
            <option value="Household" ${state.scopeFilter === 'Household' ? 'selected' : ''}>For Household</option>
            <option value="Family" ${state.scopeFilter === 'Family' ? 'selected' : ''}>For Family</option>
            <option value="Resident" ${state.scopeFilter === 'Resident' ? 'selected' : ''}>For Resident</option>
          </select>
        </div>
      </div>

      <div class="table-wrap">
        <div style="overflow-x:auto">
          <table class="tbl">
            <thead>
              <tr>
                <th style="padding-left:20px">Date Given</th>
                <th>Program</th>
                <th>Classification</th>
                <th>For</th>
                <th>Beneficiary</th>
                <th>Assistance Type</th>
                <th class="text-right">Amount / Value</th>
                <th>Remarks</th>
                ${isAdmin ? '<th class="text-right" style="padding-right:20px">Action</th>' : ''}
              </tr>
            </thead>
            <tbody>
              ${state.loading ? `
                <tr><td colspan="${isAdmin ? 9 : 8}" class="text-center text-muted" style="padding:36px">Loading assistance history...</td></tr>
              ` : state.records.length === 0 ? `
                <tr><td colspan="${isAdmin ? 9 : 8}" class="text-center text-muted" style="padding:36px">No assistance releases recorded.</td></tr>
              ` : state.records.map(r => {
                const scope = r.beneficiary_scope || (r.inhabitant_id ? 'Resident' : r.family_id ? 'Family' : 'Household');
                const scopeLabel = scope === 'Household' ? 'For Household' : scope === 'Family' ? 'For Family' : 'For Resident';
                const scopeColor = scope === 'Household' ? '#115e59' : scope === 'Family' ? '#4338ca' : '#334155';
                const title = scope === 'Household'
                  ? (r.household_number ? 'Household ' + r.household_number : 'Entire Household')
                  : scope === 'Family'
                    ? (r.family_name || r.family_code || 'Family')
                    : (r.inhabitant_name || 'Resident');
                const sub = scope === 'Household'
                  ? (r.household_number || '')
                  : scope === 'Family'
                    ? [r.family_code, r.household_number].filter(Boolean).join(' · ')
                    : [r.rbi_id, r.family_code, r.household_number].filter(Boolean).join(' · ');
                const isCalamity = r.relief_category === 'Calamity-Related Relief';
                return `
                  <tr>
                    <td class="mono" style="padding-left:20px;font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(r.date_given || '')}</td>
                    <td>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(r.program_title || '')}</div>
                      <div style="font-size:12px;color:#64748b">${RBI.esc(r.program_category || '')}</div>
                    </td>
                    <td style="font-size:12px;white-space:nowrap">
                      <span style="font-weight:600;color:${isCalamity ? '#92400e' : '#115e59'}">${RBI.esc(r.relief_category || 'Regular Program')}</span>
                    </td>
                    <td style="font-size:12px;white-space:nowrap">
                      <span style="font-weight:600;color:${scopeColor}">${scopeLabel}</span>
                    </td>
                    <td>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(title)}</div>
                      ${sub ? `<div class="mono" style="font-size:11px;color:#64748b">${RBI.esc(sub)}</div>` : ''}
                    </td>
                    <td style="color:#334155">${RBI.esc(r.assistance_type || '')}</td>
                    <td class="text-right mono" style="font-weight:700;color:#115e59;white-space:nowrap">${RBI.esc(r.amount_or_value || '')}</td>
                    <td style="font-size:12px;color:#475569">${RBI.esc(r.remarks || '—')}</td>
                    ${isAdmin ? `
                      <td class="text-right" style="padding-right:20px">
                        <button type="button" class="icon-action-btn danger" data-del-aid="${r.id}" title="Delete Entry">${RBI_ICONS.trash}</button>
                      </td>
                    ` : ''}
                  </tr>
                `;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    const npBtn = document.getElementById('btn-new-prog');
    if (npBtn) npBtn.onclick = openProgramModal;
    const nrBtn = document.getElementById('btn-new-rec');
    if (nrBtn) nrBtn.onclick = openRecordModal;

    const sInput = document.getElementById('aid-search');
    if (sInput) {
      sInput.oninput = (e) => {
        state.q = e.target.value;
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => load('aid-search'), 180);
      };
    }
    const pf = document.getElementById('aid-prog-filter');
    if (pf) pf.onchange = (e) => { state.programFilter = e.target.value; load(); };
    const rf = document.getElementById('aid-relief-filter');
    if (rf) rf.onchange = (e) => { state.reliefCategoryFilter = e.target.value; load(); };
    const sf = document.getElementById('aid-scope-filter');
    if (sf) sf.onchange = (e) => { state.scopeFilter = e.target.value; load(); };

    root.querySelectorAll('[data-del-aid]').forEach(btn => {
      btn.onclick = () => deleteRecord(Number(btn.dataset.delAid));
    });
    root.querySelectorAll('[data-del-prog]').forEach(btn => {
      btn.onclick = () => { state.confirmDeleteProgId = Number(btn.dataset.delProg); render(); };
    });
    root.querySelectorAll('[data-confirm-del-prog]').forEach(btn => {
      btn.onclick = () => deleteProgram(Number(btn.dataset.confirmDelProg));
    });
    root.querySelectorAll('[data-cancel-del-prog]').forEach(btn => {
      btn.onclick = () => { state.confirmDeleteProgId = null; render(); };
    });
  }

  await load();
};
"""
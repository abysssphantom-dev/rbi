from __future__ import annotations


def get_families_view_script() -> str:
    return r"""
RBI.views.families = async function(root) {
  let state = { q: '', purok_id: '', household_id: '', families: [], puroks: [], households: [], inhabitants: [] };
  let searchTimer = null;

  const canEdit = () => RBI.user?.role === 'admin' || RBI.user?.role === 'staff';

  async function load(keepFocusId = null) {
    const params = new URLSearchParams();
    if (state.q.trim()) params.set('q', state.q.trim());
    if (state.purok_id) params.set('purok_id', state.purok_id);
    if (state.household_id) params.set('household_id', state.household_id);
    const [fRes, pRes, hRes, iRes] = await Promise.all([
      RBI.api('/api/families?' + params.toString()),
      RBI.api('/api/puroks'),
      RBI.api('/api/households'),
      RBI.api('/api/inhabitants'),
    ]);
    state.families = fRes.families || [];
    state.puroks = pRes.puroks || [];
    state.households = hRes.households || [];
    state.inhabitants = iRes.inhabitants || [];
    render();
    if (keepFocusId) {
      const el = document.getElementById(keepFocusId);
      if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
    }
  }

  function openForm(existing = null) {
    const f = existing || { household_id: state.households[0]?.id || '', monthly_income: 0 };
    const living = state.inhabitants.filter(i => i.residency_status !== 'Deceased');
    RBI.openModal(existing ? 'Edit Family' : 'Create New Family', `
      <form id="fam-form" class="grid" style="gap:14px">
        <div>
          <label class="field-label">Family Name<span class="req-star">*</span></label>
          <input name="family_name" class="input" required placeholder="e.g. Santos-Diaz Nuclear Family" value="${RBI.esc(f.family_name || '')}" />
        </div>
        <div class="grid grid-2">
          <div>
            <label class="field-label">Household</label>
            <select name="household_id" class="select">
              <option value="">Unassigned</option>
              ${state.households.map(h => `<option value="${h.id}" ${String(f.household_id || '') === String(h.id) ? 'selected' : ''}>${RBI.esc(h.household_number)} · ${RBI.esc(h.address || '')}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="field-label">Family Head</label>
            <select name="head_inhabitant_id" class="select">
              <option value="">Select later</option>
              ${living.map(i => `<option value="${i.id}" ${String(f.head_inhabitant_id || '') === String(i.id) ? 'selected' : ''}>${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)})</option>`).join('')}
            </select>
          </div>
        </div>
        <div>
          <label class="field-label">Estimated Combined Monthly Income (PHP)</label>
          <input name="monthly_income" type="number" min="0" step="100" class="input mono" value="${RBI.esc(f.monthly_income ?? 0)}" />
        </div>
        <div>
          <label class="field-label">Notes</label>
          <input name="notes" class="input" value="${RBI.esc(f.notes || '')}" />
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? 'Save Family' : 'Create Family'}</button>
        </div>
      </form>
    `, { subtitle: 'Multiple families can be assigned to the same household compound.', maxWidth: 'lg' });

    document.getElementById('fam-form').onsubmit = async (ev) => {
      ev.preventDefault();
      const body = Object.fromEntries(new FormData(ev.target).entries());
      body.household_id = body.household_id ? Number(body.household_id) : null;
      body.head_inhabitant_id = body.head_inhabitant_id ? Number(body.head_inhabitant_id) : null;
      body.monthly_income = Number(body.monthly_income) || 0;
      try {
        if (existing) {
          await RBI.api('/api/families/' + existing.id, { method: 'PUT', body });
          RBI.notify('Family updated.');
        } else {
          const res = await RBI.api('/api/families', { method: 'POST', body });
          RBI.notify('Created family ' + (res.family_code || '') + '.');
        }
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message, 'error');
      }
    };
  }

  async function openMembersModal(familyId) {
    try {
      const detail = await RBI.api('/api/families/' + familyId);
      const fam = detail.family || {};
      const members = detail.members || [];
      const assistance = detail.assistance || [];
      const living = state.inhabitants.filter(i => i.residency_status !== 'Deceased');
      let assistScope = 'all';

      const resolveScope = a => a.beneficiary_scope || (a.inhabitant_id ? 'Resident' : a.family_id ? 'Family' : 'Household');

      function renderModalBody() {
        const filteredAssist = assistance.filter(a => assistScope === 'all' || resolveScope(a) === assistScope);
        RBI.openModal(`${fam.family_name || 'Family'} (${fam.family_code || ''})`, `
          <div class="grid" style="gap:18px">
            <div class="grid grid-4" style="padding-bottom:14px;border-bottom:1px solid rgba(19,78,74,0.1);font-size:12px">
              <div><div class="muted">Family Head</div><div style="font-weight:600;color:#0d2626;margin-top:2px">${RBI.esc(fam.head_name || 'Unassigned')}</div></div>
              <div><div class="muted">Household & Purok</div><div class="mono" style="font-weight:600;color:#0d2626;margin-top:2px">${RBI.esc(fam.household_number || 'Unassigned')}</div><div class="muted">${RBI.esc(fam.purok_name || '—')}</div></div>
              <div><div class="muted">Monthly Income</div><div class="mono" style="font-weight:600;color:#134e4a;margin-top:2px">PHP ${Number(fam.monthly_income || 0).toLocaleString()}</div></div>
              <div><div class="muted">Members</div><div class="mono" style="font-weight:600;color:#134e4a;margin-top:2px">${members.length} registered</div></div>
            </div>

            ${canEdit() ? `
              <form id="fam-assign-form" class="grid grid-12 items-end" style="gap:12px;padding-bottom:16px;border-bottom:1px solid rgba(19,78,74,0.1)">
                <div class="col-span-6">
                  <label class="field-label">Add / Reassign Resident</label>
                  <select name="inhabitant_id" class="select" required>
                    <option value="">Choose inhabitant...</option>
                    ${living.map(i => `<option value="${i.id}">${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)})</option>`).join('')}
                  </select>
                </div>
                <div style="grid-column:span 3">
                  <label class="field-label">Relationship to Head</label>
                  <select name="relationship_to_head" class="select">${RBI.relationshipOptionsHtml('Son')}</select>
                </div>
                <div style="grid-column:span 3">
                  <button type="submit" class="btn btn-primary" style="width:100%">${RBI_ICONS.userPlus} Assign</button>
                </div>
              </form>
            ` : ''}

            <div>
              <div class="flex items-center justify-between gap-2 mb-3" style="font-size:12px">
                <span style="font-weight:600;color:#334155">Family Members (${members.length})</span>
                <span style="font-weight:600;color:#115e59">Family Type: ${RBI.esc(RBI.classifyFamilyComposition(members))}</span>
              </div>
              <div class="detail-list">
                ${members.length ? members.map(m => `
                  <div class="detail-list-row">
                    <div>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(m.last_name)}, ${RBI.esc(m.first_name)}</div>
                      <div class="muted mono">${RBI.esc(m.rbi_id)} · ${RBI.esc(m.relationship_to_head)} · ${RBI.esc(m.sex)}, ${RBI.esc(m.age ?? '')} yrs · ${RBI.esc(m.residency_status)}</div>
                    </div>
                    ${canEdit() ? `<button type="button" class="icon-action-btn danger btn-unassign" data-iid="${m.id}">${RBI_ICONS.userMinus} Unassign</button>` : ''}
                  </div>
                `).join('') : '<div class="detail-list-row muted">No members assigned to this family yet.</div>'}
              </div>
            </div>

            <div>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                <span style="font-size:12px;font-weight:600;color:#334155">Assistance & Relief History (${filteredAssist.length})</span>
                ${assistance.length ? `
                  <div class="seg-bar">
                    <button type="button" class="seg-btn ${assistScope === 'all' ? 'active' : ''}" data-fascope="all">All</button>
                    <button type="button" class="seg-btn ${assistScope === 'Family' ? 'active' : ''}" data-fascope="Family">For Family</button>
                    <button type="button" class="seg-btn ${assistScope === 'Household' ? 'active' : ''}" data-fascope="Household">For Household</button>
                    <button type="button" class="seg-btn ${assistScope === 'Resident' ? 'active' : ''}" data-fascope="Resident">For Resident</button>
                  </div>
                ` : ''}
              </div>
              <div class="detail-list">
                ${filteredAssist.length ? filteredAssist.map(a => {
                  const sc = resolveScope(a);
                  const scLabel = sc === 'Household' ? 'For Household' : sc === 'Family' ? 'For Family' : 'For Resident';
                  const scColor = sc === 'Household' ? '#0f766e' : sc === 'Family' ? '#4338ca' : '#334155';
                  const relColor = a.relief_category === 'Calamity-Related Relief' ? '#b45309' : '#64748b';
                  return `
                    <div class="detail-list-row">
                      <div>
                        <div style="font-size:12px">
                          <strong style="color:#0d2626">${RBI.esc(a.program_title)}</strong>
                          <span style="color:#cbd5e1;margin:0 4px">·</span>
                          <span style="font-weight:600;color:${scColor}">${scLabel}</span>
                          <span style="color:#cbd5e1;margin:0 4px">·</span>
                          <span style="font-weight:600;color:${relColor}">${RBI.esc(a.relief_category || 'Regular Program')}</span>
                        </div>
                        <div class="muted">${RBI.esc(a.assistance_type)} · ${RBI.esc(a.amount_or_value)}${a.beneficiary_name ? ' · ' + RBI.esc(a.beneficiary_name) : ''}</div>
                      </div>
                      <span class="mono muted">${RBI.esc(a.date_given)}</span>
                    </div>
                  `;
                }).join('') : `<div class="detail-list-row muted">${assistance.length ? 'No assistance records match the selected scope filter.' : 'No assistance or relief disbursements recorded for this family or its household yet.'}</div>`}
              </div>
            </div>
          </div>
        `, {
          subtitle: fam.household_number ? `Household ${fam.household_number} · ${fam.purok_name || ''}` : 'No household assigned',
          maxWidth: '2xl',
        });

        document.querySelectorAll('[data-fascope]').forEach(btn => {
          btn.onclick = () => {
            assistScope = btn.dataset.fascope;
            renderModalBody();
          };
        });

        document.getElementById('fam-assign-form')?.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          const fd = new FormData(ev.target);
          const rel = String(fd.get('relationship_to_head') || 'Member');
          try {
            await RBI.api(`/api/families/${fam.id}/members`, {
              method: 'POST',
              body: {
                inhabitant_id: Number(fd.get('inhabitant_id')),
                relationship_to_head: rel,
                relationship_category: RBI.getRelationshipCategory(rel),
              },
            });
            RBI.notify('Member assigned to family.');
            await load();
            await openMembersModal(fam.id);
          } catch (err) {
            RBI.notify(err.message, 'error');
          }
        });

        document.querySelectorAll('.btn-unassign').forEach(btn => {
          btn.onclick = async () => {
            try {
              await RBI.api(`/api/families/${fam.id}/members/${btn.dataset.iid}`, { method: 'DELETE' });
              RBI.notify('Resident unassigned from family (profile preserved permanently).');
              await load();
              await openMembersModal(fam.id);
            } catch (err) {
              RBI.notify(err.message, 'error');
            }
          };
        });
      }

      renderModalBody();
    } catch (err) {
      RBI.notify(err.message, 'error');
    }
  }

  function render() {
    const filteredHH = state.purok_id
      ? state.households.filter(h => String(h.purok_id) === String(state.purok_id))
      : state.households;

    root.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h1 style="margin:0;font-size:24px;font-weight:700;letter-spacing:-0.02em">Family Management</h1>
          <p style="margin:3px 0 0;font-size:13.5px;color:#475569">Supports multiple independent families sharing a single household dwelling with designated heads.</p>
        </div>
        ${canEdit() ? `<button type="button" class="btn btn-primary" id="btn-add-fam">${RBI_ICONS.plus} Create Family</button>` : ''}
      </div>

      <div class="glass-card mb-4 grid grid-3" style="padding:16px;gap:12px">
        <div class="search-field-wrap">
          ${RBI_ICONS.search}
          <input id="fam-q" class="input" placeholder="Search family code, name, or household..." value="${RBI.esc(state.q)}" />
        </div>
        <select id="fam-purok" class="select">
          <option value="">All Puroks</option>
          ${state.puroks.map(p => `<option value="${p.id}" ${String(state.purok_id) === String(p.id) ? 'selected' : ''}>${RBI.esc(p.name)}</option>`).join('')}
        </select>
        <select id="fam-hh" class="select">
          <option value="">All Households</option>
          ${filteredHH.map(h => `<option value="${h.id}" ${String(state.household_id) === String(h.id) ? 'selected' : ''}>${RBI.esc(h.household_number)} · ${RBI.esc(h.purok_name || '')}</option>`).join('')}
        </select>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Family Code</th><th>Family Name</th><th>Family Head</th><th>Household & Purok</th><th class="text-right">Members</th><th class="text-right">Est. Monthly Income</th><th class="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${state.families.length ? state.families.map(f => `
              <tr>
                <td class="mono" style="font-size:12px;font-weight:600;color:#134e4a">${RBI.esc(f.family_code)}</td>
                <td>
                  <div style="font-weight:600;color:#0d2626">${RBI.esc(f.family_name)}</div>
                  ${f.notes ? `<div class="muted">${RBI.esc(f.notes)}</div>` : ''}
                </td>
                <td style="color:#334155">${RBI.esc(f.head_name || 'Unassigned')}</td>
                <td>
                  ${f.household_number
                    ? `<div class="mono" style="font-size:12px;color:#0d2626">${RBI.esc(f.household_number)}</div><div class="muted">${RBI.esc(f.purok_name || '')}</div>`
                    : '<span class="muted">No household</span>'}
                </td>
                <td class="text-right mono" style="font-weight:600;color:#134e4a">${f.member_count ?? 0}</td>
                <td class="text-right mono">PHP ${Number(f.monthly_income || 0).toLocaleString()}</td>
                <td class="text-right" style="white-space:nowrap">
                  <button type="button" class="icon-action-btn teal btn-det-fam" data-id="${f.id}">${RBI_ICONS.eye} Details</button>
                  ${canEdit() ? `<button type="button" class="icon-action-btn btn-edit-fam" data-id="${f.id}" title="Edit Family">${RBI_ICONS.edit}</button>` : ''}
                </td>
              </tr>
            `).join('') : '<tr><td colspan="7" class="muted" style="text-align:center;padding:34px">No families found.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;

    document.getElementById('btn-add-fam')?.addEventListener('click', () => openForm(null));
    document.getElementById('fam-q').oninput = (e) => {
      state.q = e.target.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => load('fam-q'), 200);
    };
    document.getElementById('fam-purok').onchange = (e) => { state.purok_id = e.target.value; state.household_id = ''; load(); };
    document.getElementById('fam-hh').onchange = (e) => { state.household_id = e.target.value; load(); };
    root.querySelectorAll('.btn-det-fam').forEach(btn => { btn.onclick = () => openMembersModal(Number(btn.dataset.id)); });
    root.querySelectorAll('.btn-edit-fam').forEach(btn => {
      btn.onclick = () => {
        const found = state.families.find(x => String(x.id) === btn.dataset.id);
        if (found) openForm(found);
      };
    });
  }

  await load();
};
"""

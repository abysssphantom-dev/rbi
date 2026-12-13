from __future__ import annotations


def get_transfers_view_script() -> str:
    return r"""
RBI.views.transfers = async function(root) {
  let state = {
    transfers: [],
    inhabitants: [],
    families: [],
    households: [],
    puroks: [],
    loading: true,
  };

  const canEdit = () => RBI.user?.role === 'admin' || RBI.user?.role === 'staff';

  async function load() {
    state.loading = true;
    render();
    try {
      const [tRes, iRes, fRes, hRes, pRes] = await Promise.all([
        RBI.api('/api/transfers'),
        RBI.api('/api/inhabitants'),
        RBI.api('/api/families'),
        RBI.api('/api/households'),
        RBI.api('/api/puroks'),
      ]);
      state.transfers = tRes.transfers || [];
      state.inhabitants = iRes.inhabitants || [];
      state.families = fRes.families || [];
      state.households = hRes.households || [];
      state.puroks = pRes.puroks || [];
    } catch (err) {
      RBI.notify(err.message || 'Failed to load transfers.', 'error');
    } finally {
      state.loading = false;
      render();
    }
  }

  function openTransferModal() {
    const today = new Date().toISOString().slice(0, 10);
    RBI.openModal('Record Resident, Family, or Household Transfer', `
      <form id="transfer-form" class="grid" style="gap:16px">
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Transfer Scope <span class="req-star">*</span></label>
            <select id="tr-type" class="select">
              <option value="resident">Individual Resident</option>
              <option value="family">Entire Family (all members)</option>
              <option value="household">Entire Household</option>
            </select>
          </div>
          <div>
            <label class="field-label">Transfer Date <span class="req-star">*</span></label>
            <input id="tr-date" type="date" class="input" required value="${today}" />
          </div>
        </div>

        <div>
          <label class="field-label" id="tr-subject-label">Select Resident <span class="req-star">*</span></label>
          <select id="tr-subject" class="select" required></select>
        </div>

        <div class="flex flex-wrap items-center gap-4" style="padding-top:4px">
          <label class="check-label">
            <input type="radio" name="tr_mode" id="tr-mode-internal" value="internal" checked />
            Internal Transfer (Within Barangay)
          </label>
          <label class="check-label">
            <input type="radio" name="tr_mode" id="tr-mode-external" value="external" />
            External Transfer Out (Preserve Archive)
          </label>
        </div>

        <div id="tr-destination-wrap"></div>

        <div>
          <label class="field-label">Reason for Transfer <span class="req-star">*</span></label>
          <input id="tr-reason" type="text" class="input" required placeholder="e.g. Marriage, employment relocation, house construction" />
        </div>

        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${RBI_ICONS.transfers} Confirm Transfer</button>
        </div>
      </form>
    `, {
      subtitle: 'Executes atomically in SQLite3 without deleting any resident profile.',
      maxWidth: 'xl',
    });

    const typeSel = document.getElementById('tr-type');
    const subjectLabel = document.getElementById('tr-subject-label');
    const subjectSel = document.getElementById('tr-subject');
    const destWrap = document.getElementById('tr-destination-wrap');
    const modeInternal = document.getElementById('tr-mode-internal');
    const modeExternal = document.getElementById('tr-mode-external');

    function populateSubjects() {
      const t = typeSel.value;
      subjectLabel.innerHTML = (t === 'resident' ? 'Select Resident' : t === 'family' ? 'Select Family' : 'Select Household') + ' <span class="req-star">*</span>';
      let opts = '<option value="">Choose record...</option>';
      if (t === 'resident') {
        opts += state.inhabitants
          .filter(i => i.residency_status !== 'Deceased')
          .map(i => `<option value="${i.id}">${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)}) — ${RBI.esc(i.household_number || 'Unassigned')}</option>`)
          .join('');
      } else if (t === 'family') {
        opts += state.families
          .map(f => `<option value="${f.id}">${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)} (${RBI.esc(f.household_number || 'No HH')})</option>`)
          .join('');
      } else {
        opts += state.households
          .map(h => `<option value="${h.id}">${RBI.esc(h.household_number)} · ${RBI.esc(h.address || '')} (${RBI.esc(h.purok_name || '')})</option>`)
          .join('');
      }
      subjectSel.innerHTML = opts;
    }

    function renderDestination() {
      const isExt = modeExternal.checked;
      const t = typeSel.value;
      if (isExt) {
        destWrap.innerHTML = `
          <div>
            <label class="field-label">External Destination (Barangay / City / Province) <span class="req-star">*</span></label>
            <input id="tr-ext-dest" type="text" class="input" required placeholder="e.g. Barangay Balibago, Santa Rosa, Laguna" />
          </div>
        `;
      } else if (t === 'household') {
        destWrap.innerHTML = `
          <div>
            <label class="field-label">Target Purok <span class="req-star">*</span></label>
            <select id="tr-to-purok" class="select" required>
              <option value="">Choose target Purok...</option>
              ${state.puroks.map(p => `<option value="${p.id}">${RBI.esc(p.name)}</option>`).join('')}
            </select>
          </div>
        `;
      } else {
        destWrap.innerHTML = `
          <div class="grid ${t === 'resident' ? 'grid-2' : ''}" style="gap:14px">
            <div>
              <label class="field-label">Target Household <span class="req-star">*</span></label>
              <select id="tr-to-hh" class="select" required>
                <option value="">Choose household...</option>
                ${state.households.map(h => `<option value="${h.id}">${RBI.esc(h.household_number)} · ${RBI.esc(h.purok_name || '')}</option>`).join('')}
              </select>
            </div>
            ${t === 'resident' ? `
              <div>
                <label class="field-label">Target Family (optional)</label>
                <select id="tr-to-fam" class="select">
                  <option value="">No specific family</option>
                  ${state.families.map(f => `<option value="${f.id}">${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)}</option>`).join('')}
                </select>
              </div>
            ` : ''}
          </div>
        `;
        const hhSel = document.getElementById('tr-to-hh');
        const famSel = document.getElementById('tr-to-fam');
        if (hhSel && famSel) {
          hhSel.onchange = () => {
            const hhId = hhSel.value;
            const list = hhId ? state.families.filter(f => String(f.household_id) === hhId) : state.families;
            famSel.innerHTML = '<option value="">No specific family</option>' +
              list.map(f => `<option value="${f.id}">${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)}</option>`).join('');
          };
        }
      }
    }

    populateSubjects();
    renderDestination();

    typeSel.onchange = () => {
      populateSubjects();
      renderDestination();
    };
    modeInternal.onchange = renderDestination;
    modeExternal.onchange = renderDestination;

    document.getElementById('transfer-form').onsubmit = async (e) => {
      e.preventDefault();
      const isExt = modeExternal.checked;
      const payload = {
        transfer_type: typeSel.value,
        subject_id: Number(subjectSel.value),
        is_external: isExt,
        to_household_id: document.getElementById('tr-to-hh')?.value ? Number(document.getElementById('tr-to-hh').value) : null,
        to_family_id: document.getElementById('tr-to-fam')?.value ? Number(document.getElementById('tr-to-fam').value) : null,
        to_purok_id: document.getElementById('tr-to-purok')?.value ? Number(document.getElementById('tr-to-purok').value) : null,
        destination_external: document.getElementById('tr-ext-dest')?.value?.trim() || '',
        reason: document.getElementById('tr-reason').value.trim(),
        transfer_date: document.getElementById('tr-date').value,
      };
      try {
        await RBI.api('/api/transfers', { method: 'POST', body: payload });
        RBI.notify('Transfer recorded and all resident profiles preserved.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Transfer failed.', 'error');
      }
    };
  }

  function render() {
    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1 class="page-title">Transfer Management</h1>
          <p class="page-sub">Relocate residents, entire families, or households internally or outside the barangay while permanently preserving historical records.</p>
        </div>
        ${canEdit() ? `<button class="btn btn-primary" id="btn-add-transfer">${RBI_ICONS.plus} Record Transfer</button>` : ''}
      </div>

      <div class="table-wrap">
        <div style="overflow-x:auto">
          <table class="tbl">
            <thead>
              <tr>
                <th style="padding-left:20px">Date</th>
                <th>Type</th>
                <th>Subject</th>
                <th>Origin</th>
                <th>Destination</th>
                <th style="padding-right:20px">Reason</th>
              </tr>
            </thead>
            <tbody>
              ${state.loading ? `
                <tr><td colspan="6" class="text-center text-muted" style="padding:36px">Loading transfer log...</td></tr>
              ` : state.transfers.length === 0 ? `
                <tr><td colspan="6" class="text-center text-muted" style="padding:36px">No transfer records found.</td></tr>
              ` : state.transfers.map(t => {
                const origin = [t.from_household_number, t.from_purok_name].filter(Boolean).join(' · ') || 'Unassigned';
                const destInternal = [t.to_household_number, t.to_purok_name].filter(Boolean).join(' · ') || 'Internal';
                return `
                  <tr>
                    <td class="mono" style="padding-left:20px;font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(t.transfer_date || '')}</td>
                    <td style="text-transform:capitalize;font-size:12px;font-weight:600;color:#115e59">${RBI.esc(t.transfer_type || '')}</td>
                    <td style="font-weight:600;color:#0d2626">${RBI.esc(t.subject_name || '')}</td>
                    <td style="font-size:12px;color:#475569">${RBI.esc(origin)}</td>
                    <td style="font-size:12px">
                      ${t.destination_external
                        ? `<span style="color:#92400e;font-weight:600">External: ${RBI.esc(t.destination_external)}</span>`
                        : `<span style="color:#065f46;font-weight:600">${RBI.esc(destInternal)}</span>`
                      }
                    </td>
                    <td style="padding-right:20px;font-size:12px;color:#475569">${RBI.esc(t.reason || '')}</td>
                  </tr>
                `;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    const addBtn = document.getElementById('btn-add-transfer');
    if (addBtn) addBtn.onclick = openTransferModal;
  }

  await load();
};
"""

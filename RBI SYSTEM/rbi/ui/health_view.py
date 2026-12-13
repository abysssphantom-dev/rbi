from __future__ import annotations


def get_health_view_script() -> str:
    return r"""
RBI.views.health = async function(root) {
  const authorized = RBI.user?.role === 'admin' || RBI.user?.role === 'health_officer';
  if (!authorized) {
    root.innerHTML = `
      <div class="glass-card" style="padding:40px;max-width:560px;margin:32px auto;text-align:center">
        <div style="width:48px;height:48px;border-radius:999px;background:#fffbeb;border:1px solid #fde68a;display:flex;align-items:center;justify-content:center;margin:0 auto 16px;color:#b45309">
          <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.lock}</span>
        </div>
        <h2 style="margin:0;font-size:18px;font-weight:700;color:#0d2626">Restricted Health Module</h2>
        <p style="font-size:13.5px;color:#475569;margin-top:8px;line-height:1.6">
          Resident vaccination records contain protected health information. Only accounts with the
          <strong style="color:#0d2626">Administrator</strong> or
          <strong style="color:#0d2626">Health Officer</strong> role may view or update this registry.
        </p>
      </div>
    `;
    return;
  }

  let state = { records: [], inhabitants: [], q: '', loading: true };
  let searchTimer = null;

  async function load(keepFocusId = null) {
    state.loading = true;
    if (!keepFocusId) render();
    try {
      const params = new URLSearchParams();
      if (state.q.trim()) params.set('q', state.q.trim());
      const [vRes, iRes] = await Promise.all([
        RBI.api('/api/vaccinations?' + params.toString()),
        RBI.api('/api/inhabitants'),
      ]);
      state.records = vRes.records || [];
      state.inhabitants = iRes.inhabitants || [];
    } catch (err) {
      RBI.notify(err.message || 'Failed to load health records.', 'error');
    } finally {
      state.loading = false;
      render();
      if (keepFocusId) {
        const el = document.getElementById(keepFocusId);
        if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
      }
    }
  }

  function openLogModal() {
    const today = new Date().toISOString().slice(0, 10);
    RBI.openModal('Log Resident Vaccination', `
      <form id="vax-form" class="grid" style="gap:16px">
        <div>
          <label class="field-label">Resident <span class="req-star">*</span></label>
          <select id="vx-inh" class="select" required>
            <option value="">Select resident...</option>
            ${state.inhabitants
              .filter(i => i.residency_status !== 'Deceased')
              .map(i => `<option value="${i.id}">${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} (${RBI.esc(i.rbi_id)})</option>`)
              .join('')}
          </select>
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Vaccine Name <span class="req-star">*</span></label>
            <input id="vx-name" type="text" class="input" required placeholder="e.g. Influenza Quadrivalent, Pneumococcal, MMR" />
          </div>
          <div>
            <label class="field-label">Dose Number <span class="req-star">*</span></label>
            <input id="vx-dose" type="text" class="input" required value="1st Dose" placeholder="e.g. 1st Dose, 2nd Dose, Booster" />
          </div>
        </div>
        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Date Administered <span class="req-star">*</span></label>
            <input id="vx-date" type="date" class="input" required value="${today}" />
          </div>
          <div>
            <label class="field-label">Next Due Date</label>
            <input id="vx-due" type="date" class="input" />
          </div>
          <div>
            <label class="field-label">Lot / Batch No.</label>
            <input id="vx-lot" type="text" class="input" />
          </div>
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Administered By</label>
            <input id="vx-by" type="text" class="input" value="${RBI.esc(RBI.user?.full_name || '')}" />
          </div>
          <div>
            <label class="field-label">Health Facility</label>
            <input id="vx-fac" type="text" class="input" value="Barangay Health Station" />
          </div>
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Adverse Reaction</label>
            <input id="vx-rx" type="text" class="input" value="None" />
          </div>
          <div>
            <label class="field-label">Remarks</label>
            <input id="vx-rem" type="text" class="input" />
          </div>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${RBI_ICONS.health} Save Vaccination Record</button>
        </div>
      </form>
    `, { maxWidth: 'xl' });

    document.getElementById('vax-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await RBI.api('/api/vaccinations', {
          method: 'POST',
          body: {
            inhabitant_id: Number(document.getElementById('vx-inh').value),
            vaccine_name: document.getElementById('vx-name').value.trim(),
            dose_number: document.getElementById('vx-dose').value.trim(),
            date_administered: document.getElementById('vx-date').value,
            next_due_date: document.getElementById('vx-due').value,
            lot_number: document.getElementById('vx-lot').value.trim(),
            administered_by: document.getElementById('vx-by').value.trim(),
            facility: document.getElementById('vx-fac').value.trim(),
            adverse_reaction: document.getElementById('vx-rx').value.trim(),
            remarks: document.getElementById('vx-rem').value.trim(),
          },
        });
        RBI.notify('Vaccination record saved.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Could not save vaccination record.', 'error');
      }
    };
  }

  async function handleDelete(id) {
    try {
      await RBI.api('/api/vaccinations/' + id, { method: 'DELETE' });
      RBI.notify('Vaccination record deleted.');
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Delete failed.', 'error');
    }
  }

  function render() {
    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1 class="page-title">Health &amp; Vaccination Registry</h1>
          <p class="page-sub" style="display:flex;align-items:center;gap:6px">
            <span style="width:15px;height:15px;color:#115e59;display:inline-flex;flex-shrink:0">${RBI_ICONS.shield}</span>
            Protected medical module restricted to Barangay Health Officers and Administrators.
          </p>
        </div>
        <button class="btn btn-primary" id="btn-log-vax">${RBI_ICONS.plus} Log Vaccination</button>
      </div>

      <div class="glass-card" style="padding:16px">
        <div class="search-field-wrap" style="max-width:440px">
          ${RBI_ICONS.search}
          <input id="vax-search" type="text" class="input" value="${RBI.esc(state.q)}" placeholder="Search resident name, RBI ID, or vaccine..." />
        </div>
      </div>

      <div class="table-wrap">
        <div style="overflow-x:auto">
          <table class="tbl">
            <thead>
              <tr>
                <th style="padding-left:20px">Date</th>
                <th>Resident</th>
                <th>Vaccine &amp; Dose</th>
                <th>Lot &amp; Facility</th>
                <th>Next Due</th>
                <th>Reaction</th>
                <th class="text-right" style="padding-right:20px">Action</th>
              </tr>
            </thead>
            <tbody>
              ${state.loading ? `
                <tr><td colspan="7" class="text-center text-muted" style="padding:36px">Loading protected health records...</td></tr>
              ` : state.records.length === 0 ? `
                <tr><td colspan="7" class="text-center text-muted" style="padding:36px">No vaccination records found.</td></tr>
              ` : state.records.map(r => `
                <tr>
                  <td class="mono" style="padding-left:20px;font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(r.date_administered || '')}</td>
                  <td>
                    <div style="font-weight:600;color:#0d2626">${RBI.esc(r.inhabitant_name || '')}</div>
                    <div class="mono" style="font-size:11px;color:#64748b">${RBI.esc(r.rbi_id || '')} · ${RBI.esc(r.purok_name || 'Unassigned')}</div>
                  </td>
                  <td>
                    <div style="font-weight:600;color:#115e59">${RBI.esc(r.vaccine_name || '')}</div>
                    <div style="font-size:12px;color:#64748b">${RBI.esc(r.dose_number || '')}</div>
                  </td>
                  <td style="font-size:12px;color:#475569">
                    <div>${RBI.esc(r.facility || '')}</div>
                    <div class="mono" style="color:#94a3b8">Lot: ${RBI.esc(r.lot_number || '—')}</div>
                  </td>
                  <td class="mono" style="font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(r.next_due_date || '—')}</td>
                  <td style="font-size:12px;color:#475569">${RBI.esc(r.adverse_reaction || 'None')}</td>
                  <td class="text-right" style="padding-right:20px">
                    <button type="button" class="icon-action-btn danger" data-del-vax="${r.id}" title="Delete Vaccination Record">${RBI_ICONS.trash}</button>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById('btn-log-vax').onclick = openLogModal;
    const sInput = document.getElementById('vax-search');
    if (sInput) {
      sInput.oninput = (e) => {
        state.q = e.target.value;
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => load('vax-search'), 180);
      };
    }
    root.querySelectorAll('[data-del-vax]').forEach(btn => {
      btn.onclick = () => handleDelete(Number(btn.dataset.delVax));
    });
  }

  await load();
};
"""

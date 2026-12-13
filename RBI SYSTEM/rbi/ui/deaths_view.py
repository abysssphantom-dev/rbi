from __future__ import annotations


def get_deaths_view_script() -> str:
    return r"""
RBI.views.deaths = async function(root) {
  let state = { records: [], inhabitants: [], filter: 'all', loading: true };

  async function load() {
    state.loading = true;
    render();
    try {
      const [dRes, iRes] = await Promise.all([
        RBI.api('/api/deaths?filter=' + encodeURIComponent(state.filter)),
        RBI.api('/api/inhabitants'),
      ]);
      state.records = dRes.records || [];
      state.inhabitants = iRes.inhabitants || [];
    } catch (err) {
      RBI.notify(err.message || 'Failed to load death registry.', 'error');
    } finally {
      state.loading = false;
      render();
    }
  }

  function openDeathModal() {
    const today = new Date().toISOString().slice(0, 10);
    RBI.openModal('Record Death Registry Entry', `
      <form id="death-form" class="grid" style="gap:16px">
        <div class="flex flex-wrap items-center gap-6">
          <label class="check-label">
            <input type="radio" name="d_scope" id="d-mode-res" value="res" checked />
            Registered Barangay Resident
          </label>
          <label class="check-label">
            <input type="radio" name="d_scope" id="d-mode-nonres" value="nonres" />
            Non-Resident Case
          </label>
        </div>

        <div>
          <label class="field-label">Deceased Type <span class="req-star">*</span></label>
          <select id="d-type" class="select" required>
            <option value="Mental">Mental</option>
            <option value="Physical" selected>Physical</option>
            <option value="Infectious">Infectious</option>
            <option value="Non-Infectious">Non-Infectious</option>
            <option value="Deficiency">Deficiency</option>
            <option value="Accidental / External">Accidental / External</option>
            <option value="Other">Other</option>
          </select>
        </div>

        <div id="d-subject-wrap"></div>

        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Date of Death <span class="req-star">*</span></label>
            <input id="d-date" type="date" class="input" required value="${today}" />
          </div>
          <div>
            <label class="field-label">Burial / Endorsement Permit No.</label>
            <input id="d-permit" type="text" class="input" placeholder="e.g. BP-2026-0210" />
          </div>
        </div>

        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Place of Death <span class="req-star">*</span></label>
            <input id="d-place" type="text" class="input" required />
          </div>
          <div>
            <label class="field-label">Cause of Death <span class="req-star">*</span></label>
            <input id="d-cause" type="text" class="input" required />
          </div>
        </div>

        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Informant Full Name <span class="req-star">*</span></label>
            <input id="d-inf-name" type="text" class="input" required />
          </div>
          <div>
            <label class="field-label">Relationship to Deceased</label>
            <input id="d-inf-rel" type="text" class="input" />
          </div>
        </div>

        <div>
          <label class="field-label">Remarks</label>
          <input id="d-remarks" type="text" class="input" />
        </div>

        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${RBI_ICONS.deaths} Save Death Record</button>
        </div>
      </form>
    `, {
      subtitle: 'For registered residents, their RBI profile is preserved permanently with status set to Deceased.',
      maxWidth: 'xl',
    });

    const modeRes = document.getElementById('d-mode-res');
    const modeNonRes = document.getElementById('d-mode-nonres');
    const wrap = document.getElementById('d-subject-wrap');

    function renderSubject() {
      if (modeRes.checked) {
        wrap.innerHTML = `
          <div>
            <label class="field-label">Inhabitant (Last Name, First Name | Birthdate | Mother's Maiden Name) <span class="req-star">*</span></label>
            <select id="d-inh" class="select" required>
              <option value="">Select Inhabitant...</option>
              ${state.inhabitants
                .filter(i => i.residency_status !== 'Deceased')
                .map(i => `<option value="${i.id}">${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)} | ${RBI.esc(i.birthdate || '')} | ${RBI.esc(i.mother_maiden_name || 'N/A')} (${RBI.esc(i.rbi_id)})</option>`)
                .join('')}
            </select>
          </div>
        `;
      } else {
        wrap.innerHTML = `
          <div class="grid grid-3" style="gap:14px">
            <div>
              <label class="field-label">Deceased Full Name <span class="req-star">*</span></label>
              <input id="d-name" type="text" class="input" required />
            </div>
            <div>
              <label class="field-label">Sex <span class="req-star">*</span></label>
              <select id="d-sex" class="select">
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </select>
            </div>
            <div>
              <label class="field-label">Birthdate</label>
              <input id="d-bdate" type="date" class="input" />
            </div>
          </div>
        `;
      }
    }

    renderSubject();
    modeRes.onchange = renderSubject;
    modeNonRes.onchange = renderSubject;

    document.getElementById('death-form').onsubmit = async (e) => {
      e.preventDefault();
      const isRes = modeRes.checked;
      const payload = {
        is_resident: isRes,
        deceased_type: document.getElementById('d-type').value,
        inhabitant_id: isRes && document.getElementById('d-inh')?.value ? Number(document.getElementById('d-inh').value) : null,
        deceased_name: isRes ? '' : (document.getElementById('d-name')?.value?.trim() || ''),
        sex: isRes ? 'Male' : (document.getElementById('d-sex')?.value || 'Male'),
        birthdate: isRes ? '' : (document.getElementById('d-bdate')?.value || ''),
        date_of_death: document.getElementById('d-date').value,
        burial_permit_no: document.getElementById('d-permit').value.trim(),
        place_of_death: document.getElementById('d-place').value.trim(),
        cause_of_death: document.getElementById('d-cause').value.trim(),
        informant_name: document.getElementById('d-inf-name').value.trim(),
        informant_relation: document.getElementById('d-inf-rel').value.trim(),
        remarks: document.getElementById('d-remarks').value.trim(),
      };
      try {
        await RBI.api('/api/deaths', { method: 'POST', body: payload });
        RBI.notify(
          isRes
            ? 'Death recorded. Resident status updated to Deceased with profile preserved.'
            : 'Non-resident death case logged.'
        );
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to record death entry.', 'error');
      }
    };
  }

  function render() {
    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1 class="page-title">Death Registry</h1>
          <p class="page-sub">Log deceased residents and non-resident cases. Resident profiles are never deleted and remain permanently archived.</p>
        </div>
        <button class="btn btn-primary" id="btn-add-death">${RBI_ICONS.plus} Record Death Case</button>
      </div>

      <div>
        <div class="seg-bar">
          ${[
            ['all', 'All Cases'],
            ['resident', 'Barangay Residents'],
            ['non_resident', 'Non-Resident Cases'],
          ].map(([val, label]) => `
            <button type="button" class="seg-btn ${state.filter === val ? 'teal-active' : ''}" data-dfilter="${val}">${label}</button>
          `).join('')}
        </div>
      </div>

      <div class="table-wrap">
        <div style="overflow-x:auto">
          <table class="tbl">
            <thead>
              <tr>
                <th style="padding-left:20px">Date of Death</th>
                <th>Deceased Name</th>
                <th>Classification</th>
                <th>Sex / Age</th>
                <th>Cause &amp; Place</th>
                <th>Informant</th>
                <th style="padding-right:20px">Burial Permit</th>
              </tr>
            </thead>
            <tbody>
              ${state.loading ? `
                <tr><td colspan="7" class="text-center text-muted" style="padding:36px">Loading death registry...</td></tr>
              ` : state.records.length === 0 ? `
                <tr><td colspan="7" class="text-center text-muted" style="padding:36px">No records in this category.</td></tr>
              ` : state.records.map(r => `
                <tr>
                  <td class="mono" style="padding-left:20px;font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(r.date_of_death || '')}</td>
                  <td>
                    <div style="font-weight:600;color:#0d2626">${RBI.esc(r.deceased_name || '')}</div>
                    ${r.rbi_id ? `<div class="mono" style="font-size:11px;color:#64748b">${RBI.esc(r.rbi_id)} (Archived)</div>` : ''}
                  </td>
                  <td style="font-size:12px">
                    <div style="font-weight:600;color:#115e59">${r.is_resident ? 'Barangay Resident' : 'Non-Resident'}</div>
                    ${r.deceased_type ? `<div style="color:#64748b">${RBI.esc(r.deceased_type)}</div>` : ''}
                  </td>
                  <td class="mono" style="font-size:12px;color:#334155;white-space:nowrap">${RBI.esc(r.sex || '')} · ${r.age_at_death ?? 0} yrs</td>
                  <td style="font-size:12px">
                    <div style="font-weight:600;color:#0d2626">${RBI.esc(r.cause_of_death || '')}</div>
                    <div style="color:#64748b">${RBI.esc(r.place_of_death || '')}</div>
                  </td>
                  <td style="font-size:12px;color:#334155">
                    ${RBI.esc(r.informant_name || '')}${r.informant_relation ? ` (${RBI.esc(r.informant_relation)})` : ''}
                  </td>
                  <td class="mono" style="padding-right:20px;font-size:12px;color:#475569">${RBI.esc(r.burial_permit_no || '—')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById('btn-add-death').onclick = openDeathModal;
    root.querySelectorAll('[data-dfilter]').forEach(btn => {
      btn.onclick = () => {
        state.filter = btn.dataset.dfilter;
        load();
      };
    });
  }

  await load();
};
"""

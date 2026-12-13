from __future__ import annotations


def get_barangay_info_view_script() -> str:
    return r"""
RBI.views.barangay = async function(root) {
  let state = {
    profile: null,
    officials: [],
    documents: [],
    editingStatements: false,
    saving: false,
  };

  const isAdmin = () => RBI.user?.role === 'admin';

  async function load() {
    try {
      const res = await RBI.api('/api/barangay');
      state.profile = res.profile || null;
      state.officials = res.officials || [];
      state.documents = res.documents || [];
      render();
    } catch (err) {
      RBI.notify(err.message || 'Failed to load barangay information.', 'error');
    }
  }

  function updateSidebarBrand(p) {
    if (!p) return;
    if (RBI.status?.barangay) {
      RBI.status.barangay.barangay_name = p.barangay_name;
      RBI.status.barangay.municipality_city = p.municipality_city;
      RBI.status.barangay.province = p.province;
    }
    const brandTitle = document.querySelector('.sidebar-brand-title');
    const brandSub = document.querySelector('.sidebar-brand-sub');
    if (brandTitle && p.barangay_name) brandTitle.textContent = p.barangay_name;
    if (brandSub) brandSub.textContent = (p.municipality_city || '') + (p.province ? ', ' + p.province : '');
  }

  function openEditProfileModal() {
    const p = state.profile;
    if (!p) return;
    RBI.openModal('Official Registry Profile & Form Signatories', `
      <form id="brgy-profile-form" class="grid" style="gap:16px">
        <div class="grid grid-4" style="gap:14px">
          <div>
            <label class="field-label">Barangay Name <span class="req-star">*</span></label>
            <input id="bp-name" type="text" class="input" required value="${RBI.esc(p.barangay_name || '')}" />
          </div>
          <div>
            <label class="field-label">Municipality / City <span class="req-star">*</span></label>
            <input id="bp-mun" type="text" class="input" required value="${RBI.esc(p.municipality_city || '')}" />
          </div>
          <div>
            <label class="field-label">Province</label>
            <input id="bp-prov" type="text" class="input" value="${RBI.esc(p.province || '')}" />
          </div>
          <div>
            <label class="field-label">Region</label>
            <input id="bp-reg" type="text" class="input" value="${RBI.esc(p.region || '')}" />
          </div>
        </div>

        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Punong Barangay (Form Signatory)</label>
            <input id="bp-capt" type="text" class="input" value="${RBI.esc(p.captain_name || '')}" />
          </div>
          <div>
            <label class="field-label">Barangay Secretary (RBI Certifier)</label>
            <input id="bp-sec" type="text" class="input" value="${RBI.esc(p.secretary_name || '')}" />
          </div>
          <div>
            <label class="field-label">Barangay Treasurer</label>
            <input id="bp-treas" type="text" class="input" value="${RBI.esc(p.treasurer_name || '')}" />
          </div>
        </div>

        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Barangay Office Contact</label>
            <input id="bp-contact" type="text" class="input" value="${RBI.esc(p.contact_number || '')}" />
          </div>
          <div>
            <label class="field-label">Official Email</label>
            <input id="bp-email" type="email" class="input" value="${RBI.esc(p.email || '')}" />
          </div>
          <div>
            <label class="field-label">ZIP Code</label>
            <input id="bp-zip" type="text" class="input" value="${RBI.esc(p.zip_code || '')}" />
          </div>
        </div>

        <div>
          <label class="field-label">Barangay Office Address</label>
          <input id="bp-addr" type="text" class="input" value="${RBI.esc(p.address || '')}" />
        </div>

        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary" id="btn-save-bp">${RBI_ICONS.save} Save Profile</button>
        </div>
      </form>
    `, {
      subtitle: 'Used in printable DILG RBI Forms A, B, and C headers and certification blocks.',
      maxWidth: '3xl',
    });

    document.getElementById('brgy-profile-form').onsubmit = async (e) => {
      e.preventDefault();
      const btn = document.getElementById('btn-save-bp');
      btn.disabled = true;
      btn.innerHTML = RBI_ICONS.save + ' Saving...';
      try {
        const updated = Object.assign({}, state.profile, {
          barangay_name: document.getElementById('bp-name').value.trim(),
          municipality_city: document.getElementById('bp-mun').value.trim(),
          province: document.getElementById('bp-prov').value.trim(),
          region: document.getElementById('bp-reg').value.trim(),
          captain_name: document.getElementById('bp-capt').value.trim(),
          secretary_name: document.getElementById('bp-sec').value.trim(),
          treasurer_name: document.getElementById('bp-treas').value.trim(),
          contact_number: document.getElementById('bp-contact').value.trim(),
          email: document.getElementById('bp-email').value.trim(),
          zip_code: document.getElementById('bp-zip').value.trim(),
          address: document.getElementById('bp-addr').value.trim(),
        });
        const res = await RBI.api('/api/barangay/profile', { method: 'PUT', body: updated });
        state.profile = res.profile || updated;
        updateSidebarBrand(state.profile);
        RBI.notify('Barangay profile saved.');
        RBI.closeModal();
        render();
      } catch (err) {
        RBI.notify(err.message || 'Could not save profile.', 'error');
        btn.disabled = false;
        btn.innerHTML = RBI_ICONS.save + ' Save Profile';
      }
    };
  }

  function openAddOfficialModal() {
    RBI.openModal('Add Barangay Official', `
      <form id="off-form" class="grid" style="gap:16px">
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Full Name <span class="req-star">*</span></label>
            <input id="of-name" type="text" class="input" required />
          </div>
          <div>
            <label class="field-label">Position <span class="req-star">*</span></label>
            <input id="of-pos" type="text" class="input" required value="Barangay Kagawad" />
          </div>
        </div>
        <div>
          <label class="field-label">Committee</label>
          <input id="of-comm" type="text" class="input" />
        </div>
        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Term Start</label>
            <input id="of-start" type="date" class="input" value="2023-11-30" />
          </div>
          <div>
            <label class="field-label">Term End</label>
            <input id="of-end" type="date" class="input" value="2026-11-30" />
          </div>
          <div>
            <label class="field-label">Contact Number</label>
            <input id="of-contact" type="text" class="input" />
          </div>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Official</button>
        </div>
      </form>
    `, { maxWidth: 'lg' });

    document.getElementById('off-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await RBI.api('/api/barangay/officials', {
          method: 'POST',
          body: {
            full_name: document.getElementById('of-name').value.trim(),
            position: document.getElementById('of-pos').value.trim(),
            committee: document.getElementById('of-comm').value.trim(),
            term_start: document.getElementById('of-start').value,
            term_end: document.getElementById('of-end').value,
            contact_number: document.getElementById('of-contact').value.trim(),
            status: 'Active',
          },
        });
        RBI.notify('Official added.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to add official.', 'error');
      }
    };
  }

  function openAddDocumentModal() {
    const today = new Date().toISOString().slice(0, 10);
    RBI.openModal('Log Supporting Document', `
      <form id="doc-form" class="grid" style="gap:16px">
        <div>
          <label class="field-label">Document Title <span class="req-star">*</span></label>
          <input id="dc-title" type="text" class="input" required />
        </div>
        <div class="grid grid-3" style="gap:14px">
          <div>
            <label class="field-label">Category</label>
            <select id="dc-cat" class="select">
              <option value="Resolution">Resolution</option>
              <option value="Ordinance">Ordinance</option>
              <option value="Memorandum">Memorandum</option>
              <option value="Certification">Certification</option>
            </select>
          </div>
          <div>
            <label class="field-label">Reference No. <span class="req-star">*</span></label>
            <input id="dc-ref" type="text" class="input" required />
          </div>
          <div>
            <label class="field-label">Issued Date</label>
            <input id="dc-date" type="date" class="input" value="${today}" />
          </div>
        </div>
        <div>
          <label class="field-label">Description</label>
          <textarea id="dc-desc" class="textarea" rows="2"></textarea>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Document</button>
        </div>
      </form>
    `, { maxWidth: 'lg' });

    document.getElementById('doc-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await RBI.api('/api/barangay/documents', {
          method: 'POST',
          body: {
            title: document.getElementById('dc-title').value.trim(),
            category: document.getElementById('dc-cat').value,
            reference_number: document.getElementById('dc-ref').value.trim(),
            issued_date: document.getElementById('dc-date').value,
            description: document.getElementById('dc-desc').value.trim(),
            file_name: '',
          },
        });
        RBI.notify('Supporting document logged.');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to log document.', 'error');
      }
    };
  }

  function render() {
    const p = state.profile;
    if (!p) {
      root.innerHTML = `<div class="glass-card text-center text-muted" style="padding:40px">Loading barangay profile...</div>`;
      return;
    }
    const admin = isAdmin();
    const addrWithZip = (p.address || '') + (p.zip_code && !(p.address || '').includes(p.zip_code) ? ' ' + p.zip_code : '');

    root.innerHTML = `
      <div class="grid" style="gap:16px">
        <div class="page-head" style="margin-bottom:0">
          <div>
            <h1 style="margin:0;font-size:20px;font-weight:700;letter-spacing:-0.02em;color:#0d2626">Barangay Information</h1>
            <p style="margin:2px 0 0;font-size:13px;color:#475569">Official profile, Mission, Vision, Core Values, council officials, and issuances for ${RBI.esc(p.barangay_name || 'Barangay Bayan')}.</p>
          </div>
          ${admin ? `<button type="button" class="btn btn-primary" id="btn-edit-brgy-profile">${RBI_ICONS.edit} Edit Profile</button>` : ''}
        </div>

        <div class="glass-teal-panel" style="padding:16px 20px;border-radius:16px;color:#fff;border:1px solid rgba(255,255,255,0.25);box-shadow:0 14px 34px -10px rgba(10,62,60,0.22)">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div class="flex items-center gap-3">
              <img src="/assets/barangay_seal.jpg" alt="${RBI.esc(p.barangay_name)} Seal" style="width:54px;height:54px;border-radius:999px;object-fit:cover;filter:drop-shadow(0 6px 14px rgba(0,0,0,0.26));flex-shrink:0" />
              <div>
                <div style="font-size:12px;color:#ccfbf1">Republic of the Philippines · ${RBI.esc(p.region || '')}</div>
                <div style="font-size:21px;font-weight:700;letter-spacing:-0.02em;color:#fff;line-height:1.25">${RBI.esc(p.barangay_name || '')}</div>
                <div style="font-size:13px;color:rgba(240,253,250,0.92)">${RBI.esc(p.municipality_city || '')}, ${RBI.esc(p.province || '')}</div>
              </div>
            </div>

            <div style="display:grid;grid-template-columns:repeat(2,auto);gap:4px 22px;font-size:12.5px;color:rgba(240,253,250,0.94)">
              <div style="grid-column:span 2;display:flex;align-items:center;gap:7px;font-size:13px">
                <span style="width:14px;height:14px;color:#99f6e4;display:inline-flex;flex-shrink:0">${RBI_ICONS.mapPin}</span>
                <span>${RBI.esc(addrWithZip)}</span>
              </div>
              <div class="mono" style="display:flex;align-items:center;gap:7px">
                <span style="width:14px;height:14px;color:#99f6e4;display:inline-flex;flex-shrink:0">${RBI_ICONS.phone}</span>
                <span>${RBI.esc(p.contact_number || '')}</span>
              </div>
              <div style="display:flex;align-items:center;gap:7px">
                <span style="width:14px;height:14px;color:#99f6e4;display:inline-flex;flex-shrink:0">${RBI_ICONS.mail}</span>
                <span>${RBI.esc(p.email || '')}</span>
              </div>
            </div>
          </div>
        </div>

        <div class="glass-card" style="padding:20px;display:grid;gap:16px">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div style="flex:1;min-width:240px">
              <div style="font-size:12px;font-weight:700;color:#115e59">About Us</div>
              <h3 style="margin:3px 0 0;font-size:17px;font-weight:700;color:#0d2626;line-height:1.3">${RBI.esc(p.seal_tagline || 'Serving with Integrity & Excellence')}</h3>
              <p style="margin:6px 0 0;font-size:13.5px;color:#475569;line-height:1.58">${RBI.esc(p.about_summary || '')}</p>
            </div>
            ${admin ? `
              <button type="button" class="btn btn-secondary btn-sm self-start" id="btn-toggle-stmt">
                ${RBI_ICONS.compass} ${state.editingStatements ? 'Close Editor' : 'Edit Mission & Vision'}
              </button>
            ` : ''}
          </div>

          ${state.editingStatements && admin ? `
            <form id="stmt-form" class="grid" style="gap:14px;padding-top:14px;border-top:1px solid rgba(19,78,74,0.1)">
              <div class="grid grid-2" style="gap:14px">
                <div>
                  <label class="field-label">Headline / Tagline</label>
                  <input id="st-tagline" type="text" class="input" value="${RBI.esc(p.seal_tagline || '')}" />
                </div>
                <div>
                  <label class="field-label">About Summary</label>
                  <input id="st-about" type="text" class="input" value="${RBI.esc(p.about_summary || '')}" />
                </div>
              </div>
              <div class="grid grid-3" style="gap:14px">
                <div>
                  <label class="field-label">Our Mission</label>
                  <textarea id="st-mission" class="textarea" rows="5">${RBI.esc(p.mission || '')}</textarea>
                </div>
                <div>
                  <label class="field-label">Our Vision</label>
                  <textarea id="st-vision" class="textarea" rows="5">${RBI.esc(p.vision || '')}</textarea>
                </div>
                <div>
                  <label class="field-label">Our Core Values</label>
                  <textarea id="st-values" class="textarea" rows="5">${RBI.esc(p.core_values || '')}</textarea>
                </div>
              </div>
              <div class="flex justify-end gap-3">
                <button type="button" class="btn btn-secondary" id="btn-cancel-stmt">Cancel</button>
                <button type="submit" class="btn btn-primary" id="btn-save-stmt">${RBI_ICONS.save} Save Statements</button>
              </div>
            </form>
          ` : `
            <div class="grid grid-3" style="gap:14px;padding-top:14px;border-top:1px solid rgba(19,78,74,0.1);align-items:stretch">
              <div class="mission-card">
                <div class="flex items-center gap-2">
                  <div class="mv-icon">${RBI_ICONS.flag}</div>
                  <h4 style="margin:0;font-size:14.5px;font-weight:700;color:#0b2424">Our Mission</h4>
                </div>
                <p style="margin:0;font-size:13.5px;color:#334155;line-height:1.55">${RBI.esc(p.mission || '')}</p>
              </div>
              <div class="vision-card">
                <div class="flex items-center gap-2">
                  <div class="mv-icon">${RBI_ICONS.eye}</div>
                  <h4 style="margin:0;font-size:14.5px;font-weight:700;color:#0b2424">Our Vision</h4>
                </div>
                <p style="margin:0;font-size:13.5px;color:#334155;line-height:1.55">${RBI.esc(p.vision || '')}</p>
              </div>
              <div class="values-card">
                <div class="flex items-center gap-2">
                  <div class="mv-icon">${RBI_ICONS.star}</div>
                  <h4 style="margin:0;font-size:14.5px;font-weight:700;color:#0b2424">Our Core Values</h4>
                </div>
                <p style="margin:0;font-size:13.5px;color:#334155;line-height:1.55">${RBI.esc(p.core_values || '')}</p>
              </div>
            </div>
          `}
        </div>

        <div class="table-wrap">
          <div class="card-head" style="padding:14px 20px">
            <div>
              <h2 style="margin:0;font-size:15.5px;font-weight:700;color:#0d2626">Barangay Officials &amp; Council</h2>
              <p style="margin:2px 0 0;font-size:12px;color:#64748b">Current roster of elected and appointed officers</p>
            </div>
            ${admin ? `<button type="button" class="btn btn-secondary btn-sm" id="btn-add-off">${RBI_ICONS.plus} Add Official</button>` : ''}
          </div>
          <div style="overflow-x:auto">
            <table class="tbl" style="font-size:13px">
              <thead>
                <tr>
                  <th style="padding-left:20px">Official Name</th>
                  <th>Position</th>
                  <th>Committee</th>
                  <th>Term</th>
                  <th>Contact</th>
                  ${admin ? '<th class="text-right" style="padding-right:20px">Action</th>' : ''}
                </tr>
              </thead>
              <tbody>
                ${state.officials.length === 0 ? `
                  <tr><td colspan="${admin ? 6 : 5}" class="text-center text-muted" style="padding:28px;font-size:13px">No barangay officials recorded yet.</td></tr>
                ` : state.officials.map(o => `
                  <tr>
                    <td style="padding-left:20px;font-weight:600;color:#0d2626;white-space:nowrap">${RBI.esc(o.full_name || '')}</td>
                    <td style="color:#115e59;font-weight:600;white-space:nowrap">${RBI.esc(o.position || '')}</td>
                    <td style="color:#475569">${RBI.esc(o.committee || '—')}</td>
                    <td class="mono" style="font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(o.term_start || '')} → ${RBI.esc(o.term_end || '')}</td>
                    <td class="mono" style="font-size:12px;color:#475569;white-space:nowrap">${RBI.esc(o.contact_number || '—')}</td>
                    ${admin ? `
                      <td class="text-right" style="padding-right:20px">
                        <button type="button" class="icon-action-btn danger" data-del-off="${o.id}" title="Remove Official">${RBI_ICONS.trash}</button>
                      </td>
                    ` : ''}
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <div class="table-wrap">
          <div class="card-head" style="padding:14px 20px">
            <div>
              <h2 style="margin:0;font-size:15.5px;font-weight:700;color:#0d2626">Supporting Documents &amp; Issuances</h2>
              <p style="margin:2px 0 0;font-size:12px;color:#64748b">Barangay ordinances, resolutions, and DILG circulars</p>
            </div>
            ${admin ? `<button type="button" class="btn btn-secondary btn-sm" id="btn-add-doc">${RBI_ICONS.fileText} Log Document</button>` : ''}
          </div>
          <div class="detail-list" style="border:none;border-radius:0;background:transparent">
            ${state.documents.length === 0 ? `
              <div style="padding:28px;text-align:center;color:#64748b;font-size:13px">No supporting documents logged yet.</div>
            ` : state.documents.map(d => `
              <div class="detail-list-row" style="padding:14px 20px;align-items:flex-start">
                <div style="min-width:0">
                  <div class="mono" style="font-size:12px;color:#64748b">${RBI.esc(d.reference_number || '')} · ${RBI.esc(d.category || '')} · ${RBI.esc(d.issued_date || '')}</div>
                  <div style="font-size:13.5px;font-weight:600;color:#0d2626;margin-top:2px;line-height:1.35">${RBI.esc(d.title || '')}</div>
                  ${d.description ? `<div style="font-size:12.5px;color:#475569;margin-top:3px;line-height:1.5">${RBI.esc(d.description)}</div>` : ''}
                </div>
                ${admin ? `<button type="button" class="icon-action-btn danger" data-del-doc="${d.id}" title="Remove Document">${RBI_ICONS.trash}</button>` : ''}
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    `;

    const editBtn = document.getElementById('btn-edit-brgy-profile');
    if (editBtn) editBtn.onclick = openEditProfileModal;

    const toggleStmt = document.getElementById('btn-toggle-stmt');
    if (toggleStmt) {
      toggleStmt.onclick = () => {
        state.editingStatements = !state.editingStatements;
        render();
      };
    }

    const cancelStmt = document.getElementById('btn-cancel-stmt');
    if (cancelStmt) {
      cancelStmt.onclick = () => {
        state.editingStatements = false;
        render();
      };
    }

    const stmtForm = document.getElementById('stmt-form');
    if (stmtForm) {
      stmtForm.onsubmit = async (e) => {
        e.preventDefault();
        const btn = document.getElementById('btn-save-stmt');
        btn.disabled = true;
        btn.innerHTML = RBI_ICONS.save + ' Saving...';
        try {
          const updated = Object.assign({}, state.profile, {
            seal_tagline: document.getElementById('st-tagline').value.trim(),
            about_summary: document.getElementById('st-about').value.trim(),
            mission: document.getElementById('st-mission').value.trim(),
            vision: document.getElementById('st-vision').value.trim(),
            core_values: document.getElementById('st-values').value.trim(),
          });
          const res = await RBI.api('/api/barangay/profile', { method: 'PUT', body: updated });
          state.profile = res.profile || updated;
          state.editingStatements = false;
          RBI.notify('Barangay profile saved.');
          render();
        } catch (err) {
          RBI.notify(err.message || 'Could not save profile.', 'error');
          btn.disabled = false;
          btn.innerHTML = RBI_ICONS.save + ' Save Statements';
        }
      };
    }

    const addOffBtn = document.getElementById('btn-add-off');
    if (addOffBtn) addOffBtn.onclick = openAddOfficialModal;

    const addDocBtn = document.getElementById('btn-add-doc');
    if (addDocBtn) addDocBtn.onclick = openAddDocumentModal;

    root.querySelectorAll('[data-del-off]').forEach(btn => {
      btn.onclick = async () => {
        try {
          await RBI.api('/api/barangay/officials/' + btn.dataset.delOff, { method: 'DELETE' });
          RBI.notify('Official removed.');
          await load();
        } catch (err) {
          RBI.notify(err.message || 'Failed to delete official.', 'error');
        }
      };
    });

    root.querySelectorAll('[data-del-doc]').forEach(btn => {
      btn.onclick = async () => {
        try {
          await RBI.api('/api/barangay/documents/' + btn.dataset.delDoc, { method: 'DELETE' });
          RBI.notify('Document removed.');
          await load();
        } catch (err) {
          RBI.notify(err.message || 'Failed to remove document.', 'error');
        }
      };
    });
  }

  await load();
};
"""

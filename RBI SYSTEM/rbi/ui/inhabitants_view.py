from __future__ import annotations


def get_inhabitants_view_script() -> str:
    return r"""
RBI.views.inhabitants = async function(root) {
  let state = {
    q: '', purok_id: '', household_id: '', family_id: '', sex: '', status: '', sector: '',
    list: [], puroks: [], households: [], families: [], loading: true,
  };
  let filterTimer = null;

  const canEdit = () => RBI.user?.role === 'admin' || RBI.user?.role === 'staff';

  async function load(keepFocusId = null) {
    const params = new URLSearchParams();
    if (state.q.trim()) params.set('q', state.q.trim());
    if (state.purok_id) params.set('purok_id', state.purok_id);
    if (state.household_id) params.set('household_id', state.household_id);
    if (state.family_id) params.set('family_id', state.family_id);
    if (state.sex) params.set('sex', state.sex);
    if (state.status) params.set('status', state.status);
    if (state.sector) params.set('sector', state.sector);
    const [inhRes, purRes, hhRes, famRes] = await Promise.all([
      RBI.api('/api/inhabitants?' + params.toString()),
      RBI.api('/api/puroks'),
      RBI.api('/api/households'),
      RBI.api('/api/families'),
    ]);
    state.list = inhRes.inhabitants || [];
    state.puroks = purRes.puroks || [];
    state.households = hhRes.households || [];
    state.families = famRes.families || [];
    state.loading = false;
    render();
    if (keepFocusId) {
      const el = document.getElementById(keepFocusId);
      if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
    }
  }

  function downloadTemplate() {
    const csv = 'LAST NAME,FIRST NAME,MIDDLE NAME,SUFFIX,BIRTH PLACE,BIRTHDATE (YYYY-MM-DD),SEX,CIVIL STATUS,CITIZENSHIP,PROFESSION/ OCCUPATION,CONTACT NUMBER,EMAIL ADDRESS,HIGHEST EDUCATIONAL ATTAINMENT\nVillanueva,Rafael,Cruz,,Marihatag Surigao del Sur,1990-05-14,Male,Married,Filipino,Electrician,0917-334-9001,rafael.villanueva@email.com,High School\nVillanueva,Grace,Peralta,,Marihatag Surigao del Sur,1992-08-21,Female,Married,Filipino,Baker,0917-334-9002,grace.villanueva@email.com,College\n';
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'rbi_inhabitants_template.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function openImportModal() {
    RBI.openModal('Import Inhabitants (CSV / Excel)', `
      <form id="csv-import-form" class="grid" style="gap:16px">
        <div class="glass-inset flex flex-wrap items-center justify-between gap-3" style="padding:14px 16px">
          <div style="font-size:12px;color:#475569;flex:1;min-width:240px">
            Required columns: <span class="mono" style="color:#0d2626">LAST NAME, FIRST NAME, BIRTHDATE (YYYY-MM-DD), SEX</span>
            <div style="font-size:11px;color:#64748b;margin-top:3px">Optional: MIDDLE NAME, SUFFIX, BIRTH PLACE, CIVIL STATUS, CITIZENSHIP, PROFESSION/ OCCUPATION, CONTACT NUMBER, EMAIL ADDRESS, HIGHEST EDUCATIONAL ATTAINMENT</div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <button type="button" class="btn btn-secondary btn-sm" id="btn-dl-tpl">${RBI_ICONS.download} Sample CSV</button>
            <label class="btn btn-secondary btn-sm" style="cursor:pointer">
              ${RBI_ICONS.upload} Choose File
              <input type="file" id="csv-file-input" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" class="hidden" />
            </label>
          </div>
        </div>
        <div>
          <label class="field-label">CSV / Spreadsheet Content</label>
          <textarea id="csv-text-area" class="textarea mono" rows="7" style="font-size:12px" placeholder="Upload a .csv or .xlsx file, or paste rows copied from Excel here..."></textarea>
        </div>
        <div id="csv-import-result" class="hidden"></div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Close</button>
          <button type="submit" class="btn btn-primary" id="btn-run-import">${RBI_ICONS.upload} Import Residents</button>
        </div>
      </form>
    `, { subtitle: 'Batch register Barangay Bayan residents from a CSV or Excel (.xlsx) spreadsheet.', maxWidth: '2xl' });

    document.getElementById('btn-dl-tpl').onclick = downloadTemplate;
    document.getElementById('csv-file-input').onchange = async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        if (f.name.toLowerCase().endsWith('.xlsx')) {
          const buf = await f.arrayBuffer();
          const bytes = new Uint8Array(buf);
          let bin = '';
          for (let k = 0; k < bytes.length; k++) bin += String.fromCharCode(bytes[k]);
          const res = await RBI.api('/api/import/xlsx-to-csv', { method: 'POST', body: { xlsxBase64: btoa(bin) } });
          document.getElementById('csv-text-area').value = String(res.csv || '');
        } else {
          const reader = new FileReader();
          reader.onload = () => { document.getElementById('csv-text-area').value = String(reader.result || ''); };
          reader.readAsText(f);
        }
      } catch (err) {
        RBI.notify(err.message || 'Unable to read spreadsheet file.', 'error');
      } finally {
        e.target.value = '';
      }
    };
    document.getElementById('csv-import-form').onsubmit = async (ev) => {
      ev.preventDefault();
      const csvText = document.getElementById('csv-text-area').value.trim();
      if (!csvText) return RBI.notify('Upload a CSV file or paste CSV rows first.', 'error');
      const btn = document.getElementById('btn-run-import');
      btn.disabled = true;
      try {
        const res = await RBI.api('/api/import/inhabitants', { method: 'POST', body: { csv: csvText } });
        const imp = res.importedCount ?? res.imported ?? 0;
        const skip = res.skippedCount ?? res.skipped ?? 0;
        const box = document.getElementById('csv-import-result');
        box.className = 'alert-emerald';
        box.innerHTML = `<div style="font-weight:600">Imported ${imp} resident(s)${skip ? ' · Skipped ' + skip + ' row(s)' : ''}.</div>`
          + ((res.errors || []).length ? `<ul style="margin:6px 0 0;padding-left:18px;color:#be123c">${res.errors.slice(0, 8).map(er => `<li>Row ${er.row}: ${RBI.esc(er.message)}</li>`).join('')}</ul>` : '');
        RBI.notify(`Imported ${imp} inhabitant(s)${skip ? ` (${skip} skipped)` : ''}.`);
        await load();
      } catch (err) {
        RBI.notify(err.message, 'error');
      } finally {
        btn.disabled = false;
      }
    };
  }

  async function openProfileModal(id) {
    try {
      const detail = await RBI.api('/api/inhabitants/' + id);
      const inh = detail.inhabitant || {};
      const title = `${inh.last_name || ''}, ${inh.first_name || ''}${inh.middle_name ? ' ' + inh.middle_name : ''}${inh.suffix ? ' ' + inh.suffix : ''}`;
      const subtitle = `${inh.rbi_id || ''} · ${inh.residency_status || ''} · ${inh.sex || ''}, ${inh.age ?? ''} yrs`;
      const sectors = [
        inh.is_senior ? 'Senior Citizen' : null,
        inh.is_pwd ? 'PWD' : null,
        inh.is_solo_parent ? 'Solo Parent' : null,
        inh.is_4ps ? '4Ps Beneficiary' : null,
        inh.is_ofw ? 'OFW' : null,
        inh.is_osc ? 'OSC (6–14)' : null,
        inh.is_osy ? 'OSY (15–24)' : null,
        inh.is_ip ? 'Indigenous People (IP)' : null,
      ].filter(Boolean);
      const parents = [inh.father_name, inh.mother_maiden_name].filter(Boolean).join(' / ');
      const transfers = detail.transfers || [];
      const assistance = detail.assistance || [];
      const vax = detail.vaccinations;

      RBI.openModal(title, `
        <div class="grid" style="gap:20px;max-width:1360px;margin:0 auto;font-size:13.5px">
          <div class="grid grid-4" style="gap:18px;padding-bottom:18px;border-bottom:1px solid rgba(19,78,74,0.1)">
            <div>
              <div class="muted">Birthdate & Place</div>
              <div class="mono" style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.birthdate || '—')} (${RBI.esc(inh.age ?? '—')} yrs)</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.place_of_birth || '—')}</div>
            </div>
            <div>
              <div class="muted">Civil Status & Citizenship</div>
              <div style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.civil_status || '—')} · ${RBI.esc(inh.citizenship || 'Filipino')}</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.religion || '—')}</div>
            </div>
            <div>
              <div class="muted">Household & Family</div>
              <div class="mono" style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.household_number || 'Unassigned')}${inh.family_code ? ' / ' + RBI.esc(inh.family_code) : ''}</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.purok_name || 'No Purok')} · ${RBI.esc(inh.relationship_to_head || 'Member')}</div>
            </div>
            <div>
              <div class="muted">Address</div>
              <div style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.household_address || 'Unassigned')}</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.family_name || 'No linked family')}</div>
            </div>
            <div>
              <div class="muted">Occupation & Education</div>
              <div style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.occupation || 'Unspecified')}</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.educational_attainment || '—')}</div>
            </div>
            <div>
              <div class="muted">Contact & Email</div>
              <div class="mono" style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.contact_number || '—')}</div>
              <div class="muted" style="margin-top:2px">${RBI.esc(inh.email || '—')}</div>
            </div>
            <div>
              <div class="muted">Voter, PhilSys & Health IDs</div>
              <div style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(inh.voter_status || '—')}${inh.resident_type ? ' · ' + RBI.esc(inh.resident_type) : ''}</div>
              <div class="muted mono" style="margin-top:2px">PhilSys: ${RBI.esc(inh.philsys_no || '—')} · Blood: ${RBI.esc(inh.blood_type || '—')}</div>
              <div class="muted mono" style="margin-top:2px">PhilHealth: ${RBI.esc(inh.philhealth_no || '—')}</div>
            </div>
            <div>
              <div class="muted">Sectors & Classifications</div>
              <div style="font-weight:600;color:#0d2626;margin-top:3px">${RBI.esc(sectors.length ? sectors.join(' · ') : 'General Population')}</div>
              ${parents ? `<div class="muted" style="margin-top:2px">Parents: ${RBI.esc(parents)}</div>` : ''}
            </div>
          </div>

          ${inh.notes ? `<div class="form-section-box" style="font-size:12.5px"><strong>Notes:</strong> ${RBI.esc(inh.notes)}</div>` : ''}

          ${detail.deathRecord ? `
            <div class="alert-rose">
              <div style="font-weight:700;margin-bottom:4px">Death Registry Entry (Profile Preserved)</div>
              <div>Date of Death: ${RBI.esc(detail.deathRecord.date_of_death)} · Cause: ${RBI.esc(detail.deathRecord.cause_of_death)} · Permit: ${RBI.esc(detail.deathRecord.burial_permit_no || '—')}</div>
            </div>
          ` : ''}

          <div class="grid grid-2" style="gap:20px">
            <div>
              <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Transfer History (${transfers.length})</div>
              <div class="detail-list">
                ${transfers.length ? transfers.map(t => `
                  <div class="detail-list-row">
                    <div>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(t.from_household_number || 'Unassigned')} &rarr; ${RBI.esc(t.destination_external || t.to_household_number || 'Relocated')}</div>
                      <div class="muted">${RBI.esc(t.reason || '')}</div>
                    </div>
                    <span class="mono muted">${RBI.esc(t.transfer_date || '')}</span>
                  </div>
                `).join('') : '<div class="detail-list-row muted">No transfer records logged.</div>'}
              </div>
            </div>
            <div>
              <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Community Assistance History (${assistance.length})</div>
              <div class="detail-list">
                ${assistance.length ? assistance.map(a => `
                  <div class="detail-list-row">
                    <div>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(a.program_title || '')}</div>
                      <div class="muted">${RBI.esc(a.relief_category || 'Regular Program')} · ${RBI.esc(a.assistance_type || '')} · ${RBI.esc(a.amount_or_value || '')}</div>
                    </div>
                    <span class="mono muted">${RBI.esc(a.date_given || '')}</span>
                  </div>
                `).join('') : '<div class="detail-list-row muted">No assistance distributions recorded.</div>'}
              </div>
            </div>
          </div>

          ${vax !== null ? `
            <div>
              <div style="font-size:12px;font-weight:600;color:#334155;margin-bottom:8px">Protected Vaccination Records (${vax.length})</div>
              <div class="detail-list">
                ${vax.length ? vax.map(v => `
                  <div class="detail-list-row">
                    <div>
                      <div style="font-weight:600;color:#0d2626">${RBI.esc(v.vaccine_name)} (${RBI.esc(v.dose_number)})</div>
                      <div class="muted">${RBI.esc(v.facility || '—')} · Lot ${RBI.esc(v.lot_number || '—')}</div>
                    </div>
                    <span class="mono muted">${RBI.esc(v.date_administered || '')}</span>
                  </div>
                `).join('') : '<div class="detail-list-row muted">No vaccination doses recorded.</div>'}
              </div>
            </div>
          ` : ''}

          <div class="form-footer">
            ${canEdit() ? `<button type="button" class="btn btn-secondary" id="prof-btn-edit">${RBI_ICONS.edit} Edit Resident Record</button>` : ''}
            <button type="button" class="btn btn-primary" id="prof-btn-print">${RBI_ICONS.printer} Open Printable RBI Form B</button>
          </div>
        </div>
      `, { subtitle, maxWidth: '3xl', maximizable: true, defaultMaximized: true });

      document.getElementById('prof-btn-edit')?.addEventListener('click', () => openFormModal(inh));
      document.getElementById('prof-btn-print').onclick = () => {
        RBI.closeModal();
        RBI.openReport('form_b', { inhabitantId: inh.id });
      };
    } catch (err) {
      RBI.notify(err.message, 'error');
    }
  }

  function openFormModal(existing = null) {
    const r = existing || {
      citizenship: 'Filipino', religion: 'Roman Catholic', civil_status: 'Single',
      sex: 'Male', resident_type: 'Permanent', voter_status: 'Registered',
      resident_voter: 'Yes', education_status: 'Graduate', educational_attainment: 'High School',
      relationship_to_head: 'Head', residency_status: 'Active',
    };
    let idDuplicate = false;
    let idCheckTimer = null;

    const buildFamOpts = (hhVal, selectedFam) => {
      const filtered = hhVal ? state.families.filter(f => String(f.household_id) === String(hhVal)) : state.families;
      return '<option value="">None</option>' + filtered.map(f =>
        `<option value="${f.id}" ${String(selectedFam || '') === String(f.id) ? 'selected' : ''}>${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)}</option>`
      ).join('');
    };

    const hhOpts = '<option value="">Unassigned</option>' + state.households.map(h =>
      `<option value="${h.id}" ${String(r.household_id || '') === String(h.id) ? 'selected' : ''}>${RBI.esc(h.household_number)} · ${RBI.esc(h.purok_name || '')}</option>`
    ).join('');

    RBI.openModal(
      existing ? 'Update Inhabitant Record' : 'Register New Barangay Inhabitant',
      `
      <form id="inh-form" class="grid" style="gap:16px">
        <div class="form-section-box flex flex-wrap items-center gap-3">
          <div style="width:240px;flex-shrink:0">
            <label class="field-label">Resident ID (Optional)</label>
            <input name="rbi_id" id="inh-rbi-id" class="input mono" ${existing ? 'disabled' : ''} placeholder="e.g. R-104 (blank = auto)" value="${RBI.esc(r.rbi_id || '')}" />
          </div>
          <div id="inh-id-status" style="font-size:12px;color:#64748b;flex:1;padding-top:14px">
            ${existing
              ? 'Resident ID is permanent once assigned.'
              : 'Leave blank to auto-generate an <span class="mono" style="color:#115e59">RBI-YYYY-XXXX</span> code, or type a custom ID for instant <span class="mono">O(1)</span> duplicate validation.'}
          </div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Last Name<span class="req-star">*</span></label><input name="last_name" class="input" required value="${RBI.esc(r.last_name || '')}" /></div>
          <div><label class="field-label">First Name<span class="req-star">*</span></label><input name="first_name" class="input" required value="${RBI.esc(r.first_name || '')}" /></div>
          <div><label class="field-label">Middle Name</label><input name="middle_name" class="input" value="${RBI.esc(r.middle_name || '')}" /></div>
          <div><label class="field-label">Suffix</label><input name="suffix" class="input" placeholder="Jr., III" value="${RBI.esc(r.suffix || '')}" /></div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">PhilSys Card No.</label><input name="philsys_no" class="input mono" placeholder="e.g. 1234-5678-9012-3456" value="${RBI.esc(r.philsys_no || '')}" /></div>
          <div><label class="field-label">Type of Resident</label><select name="resident_type" class="select">${['Permanent', 'Temporary', 'Native', 'Migrant', 'Boarder / Renter'].map(v => `<option value="${v}" ${(r.resident_type || 'Permanent') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Gender</label><select name="gender" class="select">${['', 'Male', 'Female', 'Lesbian', 'Gay', 'Bisexual', 'Transgender', 'Queer'].map(v => `<option value="${v}" ${(r.gender || '') === v ? 'selected' : ''}>${v || 'Not specified'}</option>`).join('')}</select></div>
          <div><label class="field-label">Religion</label><input name="religion" class="input" placeholder="e.g. Roman Catholic" value="${RBI.esc(r.religion || '')}" /></div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Birthdate<span class="req-star">*</span></label><input name="birthdate" type="date" class="input" required value="${RBI.esc(r.birthdate || '')}" /></div>
          <div><label class="field-label">Sex<span class="req-star">*</span></label><select name="sex" class="select"><option value="Male" ${r.sex !== 'Female' ? 'selected' : ''}>Male</option><option value="Female" ${r.sex === 'Female' ? 'selected' : ''}>Female</option></select></div>
          <div><label class="field-label">Civil Status</label><select name="civil_status" class="select">${['Single', 'Married', 'Widowed', 'Divorced', 'Separated', 'Live-in'].map(v => `<option value="${v}" ${(r.civil_status || 'Single') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Citizenship</label><select name="citizenship" class="select">${['Filipino', 'Dual Citizenship', 'Foreigner'].map(v => `<option value="${v}" ${(r.citizenship || 'Filipino') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Place of Birth</label><input name="place_of_birth" class="input" value="${RBI.esc(r.place_of_birth || '')}" /></div>
          <div><label class="field-label">Occupation</label><input name="occupation" class="input" value="${RBI.esc(r.occupation || '')}" /></div>
          <div><label class="field-label">Employment / Labor Status</label><select name="employment_status" class="select">${['', 'Labor/Employed', 'Unemployed', 'Student', 'Housewife', 'Retired', 'Not Applicable'].map(v => `<option value="${v}" ${(r.employment_status || '') === v ? 'selected' : ''}>${v || 'Auto / Unspecified'}</option>`).join('')}</select></div>
          <div><label class="field-label">Ethnicity (IP)</label><input name="ethnicity" class="input" placeholder="Leave blank if N/A" value="${RBI.esc(r.ethnicity || '')}" /></div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Highest Attainment</label><select name="educational_attainment" class="select">${['', 'Elementary', 'High School', 'College', 'Post Grad', 'Vocational'].map(v => `<option value="${v}" ${(r.educational_attainment || '') === v ? 'selected' : ''}>${v || 'Select attainment...'}</option>`).join('')}</select></div>
          <div><label class="field-label">Education Status</label><select name="education_status" class="select">${['', 'Graduate', 'Under Graduate'].map(v => `<option value="${v}" ${(r.education_status || '') === v ? 'selected' : ''}>${v || 'Unspecified'}</option>`).join('')}</select></div>
          <div><label class="field-label">Blood Type</label><select name="blood_type" class="select">${['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'].map(v => `<option value="${v}" ${(r.blood_type || '') === v ? 'selected' : ''}>${v || 'Select blood type...'}</option>`).join('')}</select></div>
          <div class="grid grid-2 items-end" style="gap:8px">
            <div><label class="field-label">Height (m)</label><input name="height_m" class="input" placeholder="1.65" value="${RBI.esc(r.height_m || '')}" /></div>
            <div><label class="field-label">Weight (kg)</label><input name="weight_kg" class="input" placeholder="60" value="${RBI.esc(r.weight_kg || '')}" /></div>
          </div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Mobile Number</label><input name="contact_number" class="input" value="${RBI.esc(r.contact_number || '')}" /></div>
          <div><label class="field-label">Telephone / Email</label><input name="email" type="email" class="input" placeholder="name@email.com" value="${RBI.esc(r.email || '')}" /></div>
          <div><label class="field-label">PhilHealth No.</label><input name="philhealth_no" class="input" value="${RBI.esc(r.philhealth_no || '')}" /></div>
          <div><label class="field-label">Complexion</label><input name="complexion" class="input" placeholder="e.g. Fair, Brown" value="${RBI.esc(r.complexion || '')}" /></div>
        </div>

        <div class="grid grid-4 items-end">
          <div><label class="field-label">Voter Status</label><select name="voter_status" class="select">${['Registered', 'Unregistered', 'SK Voter'].map(v => `<option value="${v}" ${(r.voter_status || 'Registered') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
          <div><label class="field-label">Resident Voter</label><select name="resident_voter" class="select"><option value="Yes" ${(r.resident_voter || 'Yes') === 'Yes' ? 'selected' : ''}>Yes</option><option value="No" ${r.resident_voter === 'No' ? 'selected' : ''}>No</option></select></div>
          <div><label class="field-label">Last Voted Year</label><input name="last_voted_year" class="input mono" placeholder="e.g. 2025" value="${RBI.esc(r.last_voted_year || '')}" /></div>
          <div><label class="field-label">Mother's Maiden Name</label><input name="mother_maiden_name" class="input" value="${RBI.esc(r.mother_maiden_name || '')}" /></div>
        </div>

        <div class="form-divider grid grid-4 items-start">
          <div><label class="field-label">Assigned Household</label><select name="household_id" id="inh-hh-sel" class="select">${hhOpts}</select></div>
          <div><label class="field-label">Assigned Family</label><select name="family_id" id="inh-fam-sel" class="select">${buildFamOpts(r.household_id || '', r.family_id || '')}</select></div>
          <div>
            <label class="field-label">Relationship to Head</label>
            <select name="relationship_to_head" id="inh-rel-sel" class="select">${RBI.relationshipOptionsHtml(r.relationship_to_head || 'Head')}</select>
          </div>
          <div><label class="field-label">Residency Status</label><select name="residency_status" class="select">${['Active', 'Unassigned', 'Transferred Out', 'Deceased'].map(v => `<option value="${v}" ${(r.residency_status || 'Active') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
        </div>

        <div class="flex flex-wrap" style="gap:18px;padding-top:4px">
          <label class="check-label"><input type="checkbox" name="is_senior" ${r.is_senior ? 'checked' : ''} /> Senior Citizen</label>
          <label class="check-label"><input type="checkbox" name="is_pwd" ${r.is_pwd ? 'checked' : ''} /> PWD</label>
          <label class="check-label"><input type="checkbox" name="is_solo_parent" ${r.is_solo_parent ? 'checked' : ''} /> Solo Parent</label>
          <label class="check-label"><input type="checkbox" name="is_4ps" ${r.is_4ps ? 'checked' : ''} /> 4Ps Beneficiary</label>
          <label class="check-label"><input type="checkbox" name="is_ofw" ${r.is_ofw ? 'checked' : ''} /> OFW</label>
          <label class="check-label"><input type="checkbox" name="is_osc" ${r.is_osc ? 'checked' : ''} /> OSC (6–14 yrs)</label>
          <label class="check-label"><input type="checkbox" name="is_osy" ${r.is_osy ? 'checked' : ''} /> OSY (15–24 yrs)</label>
          <label class="check-label"><input type="checkbox" name="is_ip" ${r.is_ip ? 'checked' : ''} /> Indigenous People (IP)</label>
        </div>

        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary" id="inh-submit-btn">${RBI_ICONS.userCheck} ${existing ? 'Save Changes' : 'Register Resident'}</button>
        </div>
      </form>
      `,
      { subtitle: 'All entries are stored permanently in SQLite3 with automatic RBI ID assignment.', maxWidth: '3xl' }
    );

    const hhSel = document.getElementById('inh-hh-sel');
    const famSel = document.getElementById('inh-fam-sel');
    hhSel.onchange = () => { famSel.innerHTML = buildFamOpts(hhSel.value, ''); };

    if (!existing) {
      const idInp = document.getElementById('inh-rbi-id');
      const idStatus = document.getElementById('inh-id-status');
      const submitBtn = document.getElementById('inh-submit-btn');
      idInp.oninput = () => {
        clearTimeout(idCheckTimer);
        const val = idInp.value.trim();
        if (!val) {
          idDuplicate = false;
          submitBtn.disabled = false;
          idStatus.innerHTML = 'Leave blank to auto-generate an <span class="mono" style="color:#115e59">RBI-YYYY-XXXX</span> code, or type a custom ID for instant <span class="mono">O(1)</span> duplicate validation.';
          return;
        }
        idStatus.textContent = 'Checking hash index...';
        idCheckTimer = setTimeout(async () => {
          try {
            const res = await RBI.api('/api/inhabitants/check-id?rbi_id=' + encodeURIComponent(val));
            idDuplicate = Boolean(res.exists);
            submitBtn.disabled = idDuplicate;
            if (idDuplicate) {
              idStatus.innerHTML = `<span style="color:#be123c;font-weight:600">Duplicate resident ID — already assigned to ${RBI.esc(res.existingName || 'another resident')}${res.existingHousehold ? ' (' + RBI.esc(res.existingHousehold) + ')' : ''}.</span>`;
            } else {
              idStatus.innerHTML = '<span style="color:#047857;font-weight:600">ID available (verified via O(1) hash lookup).</span>';
            }
          } catch (_) {
            idDuplicate = false;
            submitBtn.disabled = false;
          }
        }, 220);
      };
    }

    document.getElementById('inh-form').onsubmit = async (ev) => {
      ev.preventDefault();
      if (!existing && idDuplicate) {
        return RBI.notify('Duplicate resident ID. Please enter a unique ID or leave blank to auto-generate.', 'error');
      }
      const fd = new FormData(ev.target);
      const body = Object.fromEntries(fd.entries());
      body.is_senior = fd.get('is_senior') === 'on';
      body.is_pwd = fd.get('is_pwd') === 'on';
      body.is_solo_parent = fd.get('is_solo_parent') === 'on';
      body.is_4ps = fd.get('is_4ps') === 'on';
      body.is_ofw = fd.get('is_ofw') === 'on';
      body.is_osc = fd.get('is_osc') === 'on';
      body.is_osy = fd.get('is_osy') === 'on';
      body.is_ip = fd.get('is_ip') === 'on';
      body.relationship_category = RBI.getRelationshipCategory(body.relationship_to_head);
      body.household_id = body.household_id ? Number(body.household_id) : null;
      body.family_id = body.family_id ? Number(body.family_id) : null;
      if (existing || !String(body.rbi_id || '').trim()) delete body.rbi_id;
      try {
        if (existing) {
          await RBI.api('/api/inhabitants/' + existing.id, { method: 'PUT', body });
          RBI.notify('Inhabitant record updated.');
        } else {
          const res = await RBI.api('/api/inhabitants', { method: 'POST', body });
          RBI.notify('Registered resident ' + (res.rbi_id || '') + '.');
        }
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message, 'error');
      }
    };
  }

  function statusColor(s) {
    if (s === 'Active') return '#047857';
    if (s === 'Transferred Out') return '#b45309';
    if (s === 'Deceased') return '#be123c';
    return '#475569';
  }

  function openDeleteModal(r) {
    RBI.openModal('Delete Resident Record', `
      <div class="grid" style="gap:16px">
        <p style="margin:0;font-size:13.5px;color:#334155">
          Are you sure you want to permanently delete <strong>${RBI.esc(r.last_name)}, ${RBI.esc(r.first_name)}${r.middle_name ? ' ' + RBI.esc(r.middle_name) : ''}</strong>
          (<span class="mono" style="color:#115e59">${RBI.esc(r.rbi_id)}</span>)?
        </p>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="button" class="btn btn-danger" id="btn-confirm-del-inh">${RBI_ICONS.trash} Delete Record</button>
        </div>
      </div>
    `, { subtitle: 'Remove this inhabitant entry from the registry.', maxWidth: 'md' });
    document.getElementById('btn-confirm-del-inh').onclick = async () => {
      const btn = document.getElementById('btn-confirm-del-inh');
      btn.disabled = true;
      try {
        await RBI.api('/api/inhabitants/' + r.id, { method: 'DELETE' });
        RBI.notify(`Deleted ${r.rbi_id} (${r.last_name}, ${r.first_name}).`);
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to delete resident.', 'error');
        btn.disabled = false;
      }
    };
  }

  function openDeduplicateModal(dupCount) {
    RBI.openModal('Remove Duplicate Inhabitants', `
      <div class="grid" style="gap:16px">
        <p style="margin:0;font-size:13.5px;color:#334155">
          Detected <strong style="color:#be123c">${dupCount} duplicate record(s)</strong> sharing the exact same full name and birthdate.
          This will keep the earliest RBI ID for each person and delete the newer duplicate copies.
        </p>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="button" class="btn btn-danger" id="btn-confirm-dedup">${RBI_ICONS.trash} Remove ${dupCount} Duplicate(s)</button>
        </div>
      </div>
    `, { subtitle: 'Keep the earliest record for each resident and remove duplicate copies.', maxWidth: 'md' });
    document.getElementById('btn-confirm-dedup').onclick = async () => {
      const btn = document.getElementById('btn-confirm-dedup');
      btn.disabled = true;
      try {
        const res = await RBI.api('/api/inhabitants/deduplicate', { method: 'POST' });
        RBI.notify(`Removed ${res.removedCount} duplicate resident record(s)${res.skippedLinkedCount ? ' (' + res.skippedLinkedCount + ' skipped due to linked health/death records)' : ''}.`);
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to remove duplicates.', 'error');
        btn.disabled = false;
      }
    };
  }

  function render() {
    const filterHouseholds = state.purok_id
      ? state.households.filter(h => String(h.purok_id) === String(state.purok_id))
      : state.households;
    const filterFamilies = state.household_id
      ? state.families.filter(f => String(f.household_id) === String(state.household_id))
      : state.purok_id
        ? state.families.filter(f => filterHouseholds.some(h => h.id === f.household_id))
        : state.families;
    const hasFilters = Boolean(state.q || state.purok_id || state.household_id || state.family_id || state.sex || state.status || state.sector);
    const dupSeen = new Set();
    let dupCount = 0;
    for (const item of state.list) {
      const k = [item.last_name, item.first_name, item.middle_name || '', item.suffix || '', item.birthdate]
        .map(v => String(v || '').trim().toLowerCase()).join('|');
      if (dupSeen.has(k)) dupCount++;
      else dupSeen.add(k);
    }

    root.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h1 style="margin:0;font-size:24px;font-weight:700;letter-spacing:-0.02em">Inhabitant Registry</h1>
          <p style="margin:3px 0 0;font-size:13.5px;color:#475569">Filter residents by Purok, Household, Family, or sector and inspect complete resident details.</p>
        </div>
        ${canEdit() ? `
          <div class="flex flex-wrap items-center gap-2">
            ${dupCount > 0 ? `<button type="button" class="btn btn-danger btn-sm" id="btn-dedup-inh">${RBI_ICONS.trash} Remove Duplicates (${dupCount})</button>` : ''}
            <button type="button" class="btn btn-secondary" id="btn-import-csv">${RBI_ICONS.upload} Import CSV</button>
            <button type="button" class="btn btn-primary" id="btn-add-inh">${RBI_ICONS.plus} Register Inhabitant</button>
          </div>
        ` : ''}
      </div>

      <div class="glass-card mb-4" style="padding:16px">
        <div class="grid grid-4" style="gap:12px">
          <div class="search-field-wrap">
            ${RBI_ICONS.search}
            <input id="f-q" class="input" placeholder="Search RBI ID, name, address..." value="${RBI.esc(state.q)}" />
          </div>
          <select id="f-purok" class="select">
            <option value="">All Puroks</option>
            ${state.puroks.map(p => `<option value="${p.id}" ${String(state.purok_id) === String(p.id) ? 'selected' : ''}>${RBI.esc(p.name)}</option>`).join('')}
          </select>
          <select id="f-hh" class="select">
            <option value="">All Households</option>
            ${filterHouseholds.map(h => `<option value="${h.id}" ${String(state.household_id) === String(h.id) ? 'selected' : ''}>${RBI.esc(h.household_number)} · ${RBI.esc(h.address || '')}</option>`).join('')}
          </select>
          <select id="f-fam" class="select">
            <option value="">All Families</option>
            ${filterFamilies.map(f => `<option value="${f.id}" ${String(state.family_id) === String(f.id) ? 'selected' : ''}>${RBI.esc(f.family_code)} — ${RBI.esc(f.family_name)}</option>`).join('')}
          </select>
        </div>
        <div class="grid grid-4 items-center mt-3" style="gap:12px">
          <select id="f-sex" class="select">
            <option value="">All Sex</option>
            <option value="Male" ${state.sex === 'Male' ? 'selected' : ''}>Male</option>
            <option value="Female" ${state.sex === 'Female' ? 'selected' : ''}>Female</option>
          </select>
          <select id="f-status" class="select">
            <option value="">All Residency Status</option>
            ${['Active', 'Unassigned', 'Transferred Out', 'Deceased'].map(s => `<option value="${s}" ${state.status === s ? 'selected' : ''}>${s}</option>`).join('')}
          </select>
          <select id="f-sector" class="select">
            <option value="">All Sectors</option>
            <option value="voter" ${state.sector === 'voter' ? 'selected' : ''}>Registered Voters</option>
            <option value="senior" ${state.sector === 'senior' ? 'selected' : ''}>Senior Citizens</option>
            <option value="pwd" ${state.sector === 'pwd' ? 'selected' : ''}>PWD</option>
            <option value="solo_parent" ${state.sector === 'solo_parent' ? 'selected' : ''}>Solo Parents</option>
            <option value="4ps" ${state.sector === '4ps' ? 'selected' : ''}>4Ps Beneficiaries</option>
            <option value="ofw" ${state.sector === 'ofw' ? 'selected' : ''}>OFW</option>
          </select>
          <div class="text-right">
            ${hasFilters ? '<button type="button" id="btn-clear-f" style="border:none;background:none;color:#115e59;font-size:12px;font-weight:600;cursor:pointer">Clear all filters</button>' : ''}
          </div>
        </div>
      </div>

      <div class="table-wrap">
        <div class="card-head" style="padding:12px 20px;font-size:12px;color:#64748b">
          <span class="mono">${state.list.length} matching records</span>
          <span>Duplicate entries are automatically blocked on registration and import</span>
        </div>
        <table class="data-table">
          <thead>
            <tr>
              <th>RBI ID</th><th>Full Name</th><th>Sex / Age</th><th>Household & Purok</th><th>Sectors</th><th>Status</th><th class="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${state.list.length ? state.list.map(r => {
              const sectors = [
                r.is_senior ? 'Senior' : null, r.is_pwd ? 'PWD' : null,
                r.is_solo_parent ? 'Solo Parent' : null, r.is_4ps ? '4Ps' : null, r.is_ofw ? 'OFW' : null,
              ].filter(Boolean);
              const mid = r.middle_name ? r.middle_name[0] + '. ' : '';
              return `
                <tr>
                  <td class="mono" style="font-size:12px;color:#134e4a;white-space:nowrap">${RBI.esc(r.rbi_id)}</td>
                  <td>
                    <div style="font-weight:600;color:#0d2626">${RBI.esc(r.last_name)}, ${RBI.esc(r.first_name)} ${RBI.esc(mid)}${RBI.esc(r.suffix || '')}</div>
                    <div class="muted">${RBI.esc(r.civil_status || 'Single')} · ${RBI.esc(r.occupation || 'Unspecified')}</div>
                  </td>
                  <td class="mono" style="font-size:12px;white-space:nowrap">${RBI.esc(r.sex)} · ${RBI.esc(r.age ?? '')} yrs</td>
                  <td>
                    ${r.household_number
                      ? `<div class="mono" style="font-size:12px;font-weight:600;color:#0d2626">${RBI.esc(r.household_number)}${r.family_code ? ' / ' + RBI.esc(r.family_code) : ''}</div><div class="muted">${RBI.esc(r.purok_name || '')}</div>`
                      : '<span class="muted">Unassigned</span>'}
                  </td>
                  <td style="font-size:12px;color:#475569">${RBI.esc(sectors.length ? sectors.join(' · ') : (r.voter_status === 'Registered' ? 'Voter' : '—'))}</td>
                  <td style="font-size:12px;font-weight:600;color:${statusColor(r.residency_status)};white-space:nowrap">${RBI.esc(r.residency_status)}</td>
                  <td class="text-right" style="white-space:nowrap">
                    <button type="button" class="icon-action-btn teal btn-prof-inh" data-id="${r.id}" title="Show Resident Details">${RBI_ICONS.eye} Details</button>
                    ${canEdit() ? `<button type="button" class="icon-action-btn btn-edit-inh" data-id="${r.id}" title="Edit Record">${RBI_ICONS.edit}</button>` : ''}
                    <button type="button" class="icon-action-btn btn-print-inh" data-id="${r.id}" title="Print RBI Form B (Individual)">${RBI_ICONS.printer}</button>
                    ${canEdit() ? `<button type="button" class="icon-action-btn danger btn-del-inh" data-id="${r.id}" title="Delete Record">${RBI_ICONS.trash}</button>` : ''}
                  </td>
                </tr>
              `;
            }).join('') : '<tr><td colspan="7" class="muted" style="text-align:center;padding:34px">No inhabitant records match the current filters.</td></tr>'}
          </tbody>
        </table>
      </div>
    `;

    document.getElementById('btn-add-inh')?.addEventListener('click', () => openFormModal(null));
    document.getElementById('btn-import-csv')?.addEventListener('click', openImportModal);
    document.getElementById('btn-dedup-inh')?.addEventListener('click', () => openDeduplicateModal(dupCount));
    document.getElementById('f-q').oninput = (e) => {
      state.q = e.target.value;
      clearTimeout(filterTimer);
      filterTimer = setTimeout(() => load('f-q'), 200);
    };
    document.getElementById('f-purok').onchange = (e) => { state.purok_id = e.target.value; state.household_id = ''; state.family_id = ''; load(); };
    document.getElementById('f-hh').onchange = (e) => { state.household_id = e.target.value; state.family_id = ''; load(); };
    document.getElementById('f-fam').onchange = (e) => { state.family_id = e.target.value; load(); };
    document.getElementById('f-sex').onchange = (e) => { state.sex = e.target.value; load(); };
    document.getElementById('f-status').onchange = (e) => { state.status = e.target.value; load(); };
    document.getElementById('f-sector').onchange = (e) => { state.sector = e.target.value; load(); };
    document.getElementById('btn-clear-f')?.addEventListener('click', () => {
      state.q = ''; state.purok_id = ''; state.household_id = ''; state.family_id = ''; state.sex = ''; state.status = ''; state.sector = '';
      load();
    });
    root.querySelectorAll('.btn-prof-inh').forEach(btn => { btn.onclick = () => openProfileModal(Number(btn.dataset.id)); });
    root.querySelectorAll('.btn-edit-inh').forEach(btn => {
      btn.onclick = () => {
        const found = state.list.find(x => String(x.id) === btn.dataset.id);
        if (found) openFormModal(found);
      };
    });
    root.querySelectorAll('.btn-print-inh').forEach(btn => {
      btn.onclick = () => RBI.openReport('form_b', { inhabitantId: Number(btn.dataset.id) });
    });
    root.querySelectorAll('.btn-del-inh').forEach(btn => {
      btn.onclick = () => {
        const found = state.list.find(x => String(x.id) === btn.dataset.id);
        if (found) openDeleteModal(found);
      };
    });
  }

  await load();
};
"""

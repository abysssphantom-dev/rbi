from __future__ import annotations


def get_reports_view_script() -> str:
    return r"""
RBI.views.reports = async function(root) {
  const canViewVax = RBI.user?.role === 'admin' || RBI.user?.role === 'health_officer';
  const target = RBI.reportTarget || {};
  const initialFormMap = { A: 'A', B: 'B', C: 'C', form_a: 'A', form_b: 'B', form_c: 'C' };
  const initialTab = initialFormMap[target.form] || target.form || 'C';

  let state = {
    activeForm: initialTab,
    inhabitants: [],
    households: [],
    selectedHouseholdId: target.householdId ? String(target.householdId) : '',
    selectedInhabitantId: target.inhabitantId ? String(target.inhabitantId) : '',
    blankFormA: false,
    blankFormB: false,
    barangayProfile: null,
    semester: new Date().getMonth() < 6 ? '1st Semester' : '2nd Semester',
    reportYear: new Date().getFullYear(),
    listPurokId: '',
    youthMaxAge: 30,
    assistProgramId: '',
    assistCategory: '',
    vaccineFilter: '',
    exportingExcel: false,
    formAData: null,
    formBData: null,
    formCData: null,
    officialData: null,
  };

  function formatSlashDate(iso) {
    if (!iso) return '';
    const p = String(iso).split('-');
    if (p.length !== 3) return iso;
    return Number(p[1]) + '/' + Number(p[2]) + '/' + p[0];
  }

  function formatMmDdYyyy(iso) {
    if (!iso) return '';
    const p = String(iso).split('-');
    if (p.length !== 3) return iso;
    return p[1] + '/' + p[2] + '/' + p[0];
  }

  function stripPrefix(val, prefix) {
    if (!val) return '';
    const c = String(val).trim();
    if (c.toLowerCase().startsWith(prefix.toLowerCase())) return c.slice(prefix.length).trim();
    return c;
  }

  function formatRegionShort(reg) {
    if (!reg) return 'XIII-CARAGA';
    if (String(reg).toUpperCase().includes('XIII')) return 'XIII-CARAGA';
    return String(reg).toUpperCase();
  }

  function formatMemberIndicator(m) {
    const tags = [];
    if (m.employment_status) {
      const emp = String(m.employment_status).toUpperCase();
      if (emp === 'LABOR/EMPLOYED' || emp === 'UNEMPLOYED') tags.push(emp);
    } else {
      const occ = String(m.occupation || '').trim().toLowerCase();
      if (occ === 'unemployed') tags.push('UNEMPLOYED');
      else if (occ && !['student', 'housewife', 'none', 'n/a', 'retired'].includes(occ) && (m.age || 0) >= 15) {
        tags.push('LABOR/EMPLOYED');
      }
    }
    if (m.is_pwd) tags.push('PWD');
    if (m.is_ofw) tags.push('OFW');
    if (m.is_solo_parent) tags.push('SOLO PARENT');
    if (m.is_osy) tags.push('OSY');
    if (m.is_osc) tags.push('OSC');
    return tags.join(', ');
  }

  function eduMatch(att, targetLvl) {
    const a = String(att || '').toLowerCase();
    if (targetLvl === 'ELEMENTARY') return a.includes('elem');
    if (targetLvl === 'HIGH SCHOOL') return a.includes('high school') || a.includes('secondary') || a.includes('senior high') || a.includes('junior high');
    if (targetLvl === 'COLLEGE') return a.includes('college') || a.includes('bachelor');
    if (targetLvl === 'POST GRAD') return a.includes('post') || a.includes('master') || a.includes('doctor');
    if (targetLvl === 'VOCATIONAL') return a.includes('vocational') || a.includes('tesda') || a.includes('technical');
    return false;
  }

  function eduGradMatch(att, status, wantGrad) {
    const st = String(status || '').toLowerCase();
    const a = String(att || '').toLowerCase();
    if (wantGrad) {
      if (st === 'graduate') return true;
      if (st === 'under graduate' || st === 'undergraduate') return false;
      return a.includes('graduate') && !a.includes('under');
    }
    if (st === 'under graduate' || st === 'undergraduate') return true;
    return a.includes('level') || a.includes('under') || a.includes('student');
  }

  const todayFormatted = new Date().toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }).toUpperCase();

  const isOfficialList = () => ['senior_citizens', 'family_heads', 'households', 'youths', 'assistance', 'vaccinations'].includes(state.activeForm);

  async function loadSelectors() {
    try {
      const [iRes, hRes, bRes] = await Promise.all([
        RBI.api('/api/inhabitants'),
        RBI.api('/api/households'),
        RBI.api('/api/barangay').catch(() => ({ profile: null })),
      ]);
      state.inhabitants = iRes.inhabitants || [];
      state.households = hRes.households || [];
      state.barangayProfile = bRes?.profile || null;
      if (!state.selectedHouseholdId && state.households[0]) state.selectedHouseholdId = String(state.households[0].id);
      if (!state.selectedInhabitantId && state.inhabitants[0]) state.selectedInhabitantId = String(state.inhabitants[0].id);
    } catch (err) {
      RBI.notify(err.message || 'Failed to load selectors.', 'error');
    }
  }

  async function loadCurrentReport() {
    try {
      if (state.activeForm === 'A' && state.selectedHouseholdId) {
        state.formAData = await RBI.api('/api/reports/form-a/' + state.selectedHouseholdId);
      } else if (state.activeForm === 'B' && state.selectedInhabitantId) {
        state.formBData = await RBI.api('/api/reports/form-b/' + state.selectedInhabitantId);
      } else if (state.activeForm === 'C') {
        state.formCData = await RBI.api('/api/reports/form-c');
      } else if (isOfficialList()) {
        const qs = new URLSearchParams();
        if (state.listPurokId) qs.set('purok_id', state.listPurokId);
        qs.set('youth_max_age', String(state.youthMaxAge));
        if (state.assistProgramId) qs.set('program_id', state.assistProgramId);
        if (state.assistCategory) qs.set('relief_category', state.assistCategory);
        if (state.vaccineFilter) qs.set('vaccine', state.vaccineFilter);
        state.officialData = await RBI.api('/api/reports/official-lists?' + qs.toString());
      }
    } catch (err) {
      RBI.notify(err.message || 'Could not load report data.', 'error');
    }
    render();
  }

  function selectedPurokLabel() {
    if (!state.listPurokId) return 'All Puroks';
    const found = (state.officialData?.puroks || []).find(p => String(p.id) === state.listPurokId);
    return found?.name || 'Selected Purok';
  }

  function selectedProgramLabel() {
    if (!state.assistProgramId) return 'All Assistance Programs';
    const found = (state.officialData?.assistancePrograms || []).find(p => String(p.id) === state.assistProgramId);
    return found?.title || 'Selected Program';
  }

  function buildExcelSpec() {
    const stamp = new Date().toISOString().slice(0, 10);
    if (state.activeForm === 'A') {
      const isBlank = state.blankFormA || !state.formAData;
      const hh = isBlank ? {} : (state.formAData.household || {});
      const profA = state.formAData?.profile || state.barangayProfile || {};
      const rows = (isBlank ? [] : (state.formAData.members || [])).map((m, idx) => [
        idx + 1, m.rbi_id, m.last_name, m.first_name, m.middle_name || '', m.suffix || '',
        m.place_of_birth || '', m.birthdate, m.age, m.sex, m.civil_status, m.citizenship || 'Filipino',
        m.occupation || '', m.relationship_to_head || '', formatMemberIndicator(m),
      ]);
      return {
        filename: `RBI_Form_A_${hh.household_number || 'Blank'}_${stamp}.xlsx`,
        sheet_name: 'RBI Form A',
        title: `RBI FORM A — HOUSEHOLD ${hh.household_number || 'BLANK'} (${profA.barangay_name || 'Barangay Bayan'})`,
        subtitle: `Address: ${hh.address || ''} · ${hh.purok_name || ''} · Date: ${todayFormatted}`,
        headers: ['NO', 'RBI ID', 'LAST NAME', 'FIRST NAME', 'MIDDLE NAME', 'EXT', 'PLACE OF BIRTH', 'BIRTHDATE', 'AGE', 'SEX', 'CIVIL STATUS', 'CITIZENSHIP', 'OCCUPATION', 'RELATIONSHIP', 'INDICATORS'],
        rows,
        footer_note: `Total Household Members: ${rows.length}`,
      };
    }
    if (state.activeForm === 'B') {
      const isBlank = state.blankFormB || !state.formBData?.inhabitant;
      const i = isBlank ? null : state.formBData.inhabitant;
      const profB = state.formBData?.profile || state.barangayProfile || {};
      return {
        filename: `RBI_Form_B_${i?.rbi_id || 'Blank'}_${stamp}.xlsx`,
        sheet_name: 'RBI Form B',
        title: `RBI FORM B — INDIVIDUAL RECORD (${profB.barangay_name || 'Barangay Bayan'})`,
        subtitle: `RBI ID: ${i?.rbi_id || 'BLANK'} · Date: ${todayFormatted}`,
        headers: ['FIELD', 'VALUE'],
        rows: [
          ['RBI ID', i?.rbi_id || ''],
          ['PhilSys Card No.', i?.philsys_no || ''],
          ['Full Name', i ? `${i.last_name}, ${i.first_name} ${i.middle_name || ''} ${i.suffix || ''}`.trim() : ''],
          ['Birthdate', i?.birthdate || ''],
          ['Age', i?.age ?? ''],
          ['Place of Birth', i?.place_of_birth || ''],
          ['Sex', i?.sex || ''],
          ['Civil Status', i?.civil_status || ''],
          ['Citizenship', i ? (i.citizenship || 'Filipino') : ''],
          ['Religion', i?.religion || ''],
          ['Occupation', i?.occupation || ''],
          ['Educational Attainment', i?.educational_attainment || ''],
          ['Contact Number', i?.contact_number || ''],
          ['Household Number', i?.household_number || ''],
          ['Purok', i?.purok_name || ''],
          ['Address', i?.household_address || ''],
          ['Relationship to Head', i?.relationship_to_head || ''],
          ['Voter Status', i?.voter_status || ''],
          ['Residency Status', i?.residency_status || ''],
        ],
      };
    }
    if (state.activeForm === 'C' && state.formCData) {
      const rows = [];
      for (const b of state.formCData.ageBrackets || []) rows.push(['Age Distribution', b.label, b.male, b.female, b.total, b.remarks || '']);
      for (const s of state.formCData.sectors || []) rows.push(['Sectoral Group', s.label, s.male, s.female, s.total, s.remarks || '']);
      for (const c of state.formCData.civilStatus || []) rows.push(['Civil Status', c.label, c.male, c.female, c.total, c.remarks || '']);
      for (const cz of state.formCData.citizenship || []) rows.push(['Citizenship', cz.label, cz.male, cz.female, cz.total, cz.remarks || '']);
      return {
        filename: `RBI_Form_C_${state.semester.replace(/\s+/g, '_')}_${state.reportYear}_${stamp}.xlsx`,
        sheet_name: 'RBI Form C',
        title: `RBI FORM C — MONITORING REPORT (${state.formCData.profile?.barangay_name || 'Barangay Bayan'})`,
        subtitle: `${state.semester} ${state.reportYear} · Total Population: ${state.formCData.totals?.total_population ?? 0} · Households: ${state.formCData.totals?.households ?? 0} · Families: ${state.formCData.totals?.families ?? 0}`,
        headers: ['SECTION', 'INDICATOR', 'MALE', 'FEMALE', 'TOTAL', 'REMARKS'],
        rows,
      };
    }
    if (state.activeForm === 'senior_citizens' && state.officialData) {
      const list = state.officialData.seniorCitizens || [];
      return {
        filename: `Barangay_Bayan_List_of_Senior_Citizens_${stamp}.xlsx`,
        sheet_name: 'Senior Citizens',
        title: 'BARANGAY BAYAN — LIST OF SENIOR CITIZENS',
        subtitle: `Filter: ${selectedPurokLabel()} · Date: ${todayFormatted}`,
        headers: ['NO', 'COMPLETE NAME', 'BIRTHDATE', 'AGE', 'SEX', 'CIVIL STATUS', 'PUROK'],
        rows: list.map((r, i) => [i + 1, r.complete_name, r.birthdate, r.age, r.sex, r.civil_status, r.purok_name]),
        footer_note: `Total Senior Citizens: ${list.length}`,
      };
    }
    if (state.activeForm === 'family_heads' && state.officialData) {
      const list = state.officialData.familyHeads || [];
      return {
        filename: `Barangay_Bayan_List_of_Family_Heads_${stamp}.xlsx`,
        sheet_name: 'Family Heads',
        title: 'BARANGAY BAYAN — LIST OF FAMILY HEAD',
        subtitle: `Filter: ${selectedPurokLabel()} · Date: ${todayFormatted}`,
        headers: ['NO', 'NAME OF FAMILY HEAD', 'SPOUSE/LIVE-IN PARTNER/REMARKS', 'FAMILY TYPE', 'PUROK', 'BARANGAY'],
        rows: list.map((r, i) => [i + 1, r.head_name, r.spouse_or_remarks, r.composition, r.purok_name, r.barangay]),
        footer_note: `Total Family Heads: ${list.length}`,
      };
    }
    if (state.activeForm === 'households' && state.officialData) {
      const list = state.officialData.householdsList || [];
      return {
        filename: `Barangay_Bayan_List_of_Households_${stamp}.xlsx`,
        sheet_name: 'Households',
        title: 'BARANGAY BAYAN — LIST OF HOUSEHOLDS',
        subtitle: `Filter: ${selectedPurokLabel()} · Date: ${todayFormatted}`,
        headers: ['NO', 'HOUSEHOLD NO.', 'HOUSEHOLD HEAD / NAME', 'ADDRESS', 'TYPE / COMPOSITION', 'OWNERSHIP', 'FAMILIES', 'MEMBERS', 'PUROK', 'BARANGAY'],
        rows: list.map((r, i) => [i + 1, r.household_number, r.head_name, r.address, r.composition, r.house_ownership, r.family_count, r.member_count, r.purok_name, r.barangay]),
        footer_note: `Total Households: ${list.length}`,
      };
    }
    if (state.activeForm === 'youths' && state.officialData) {
      const list = state.officialData.youths || [];
      return {
        filename: `Barangay_Bayan_List_of_Youths_15-${state.youthMaxAge}_${stamp}.xlsx`,
        sheet_name: 'Youths',
        title: `BARANGAY BAYAN — LIST OF YOUTHS (AGES 15–${state.youthMaxAge})`,
        subtitle: `Filter: ${selectedPurokLabel()} · Date: ${todayFormatted}`,
        headers: ['NO', 'COMPLETE NAME', 'BIRTHDATE', 'AGE', 'SEX', 'CIVIL STATUS', 'CLASSIFICATION', 'PUROK'],
        rows: list.map((r, i) => [i + 1, r.complete_name, r.birthdate, r.age, r.sex, r.civil_status, r.classification, r.purok_name]),
        footer_note: `Total Youths: ${list.length}`,
      };
    }
    if (state.activeForm === 'assistance' && state.officialData) {
      const list = state.officialData.assistanceBeneficiaries || [];
      return {
        filename: `Barangay_Bayan_Community_Assistance_List_${stamp}.xlsx`,
        sheet_name: 'Community Assistance',
        title: 'BARANGAY BAYAN — LIST OF COMMUNITY ASSISTANCE BENEFICIARIES',
        subtitle: `Purok: ${selectedPurokLabel()} · Program: ${selectedProgramLabel()}${state.assistCategory ? ' · Category: ' + state.assistCategory : ''} · Date: ${todayFormatted}`,
        headers: ['NO', 'NAME OF BENEFICIARY', 'ASSISTANCE PROGRAM', 'ASSISTANCE PROVIDED', 'CATEGORY', 'AMOUNT / VALUE', 'DATE GIVEN', 'PUROK', 'BARANGAY'],
        rows: list.map((r, i) => [i + 1, r.beneficiary_name, r.program_title, r.assistance_type, r.relief_category, r.amount_or_value, r.date_given, r.purok_name, r.barangay]),
        footer_note: `Total Assistance Records: ${list.length}`,
      };
    }
    if (state.activeForm === 'vaccinations' && state.officialData && canViewVax) {
      const list = state.officialData.vaccinatedResidents || [];
      return {
        filename: `Barangay_Bayan_Vaccinated_Residents_${stamp}.xlsx`,
        sheet_name: 'Vaccinations',
        title: 'BARANGAY BAYAN — LIST OF VACCINATED RESIDENTS',
        subtitle: `Purok: ${selectedPurokLabel()} · Vaccine: ${state.vaccineFilter || 'All Vaccines'} · Date: ${todayFormatted}`,
        headers: ['NO', 'COMPLETE NAME', 'AGE', 'SEX', 'VACCINE NAME', 'DOSE', 'DATE ADMINISTERED', 'FACILITY / ADMINISTERED BY', 'PUROK', 'BARANGAY'],
        rows: list.map((r, i) => [i + 1, r.complete_name, r.age, r.sex, r.vaccine_name, r.dose_number, r.date_administered, [r.facility, r.administered_by].filter(Boolean).join(' · '), r.purok_name, r.barangay]),
        footer_note: `Total Vaccination Records: ${list.length}`,
      };
    }
    return null;
  }

  function renderOfficialHeader(title, subtitle) {
    const prof = state.officialData?.profile || {};
    return `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding-bottom:14px;border-bottom:2px solid #0f172a;margin-bottom:16px">
        <img src="/assets/barangay_seal.jpg" alt="Barangay Seal" style="width:62px;height:62px;border-radius:999px;object-fit:cover;flex-shrink:0" />
        <div style="text-align:center;flex:1">
          <div style="font-size:11px;font-weight:600;text-transform:uppercase;color:#334155">Republic of the Philippines</div>
          <div style="font-size:11px;color:#475569">${RBI.esc(prof.province || 'Province of Surigao del Sur')} · ${RBI.esc(prof.municipality_city || 'Municipality of Marihatag')}</div>
          <div style="font-size:14px;font-weight:800;text-transform:uppercase;color:#0f172a;margin-top:2px">${RBI.esc(prof.barangay_name || 'BARANGAY BAYAN')}</div>
          <div style="font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:0.04em;color:#0f766e;margin-top:6px">${RBI.esc(title)}</div>
          <div style="font-size:11px;color:#475569;margin-top:2px">${RBI.esc(subtitle)}</div>
        </div>
        <div style="width:62px;flex-shrink:0"></div>
      </div>
    `;
  }

  function renderSignatories(prof) {
    return `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:48px;margin-top:28px;font-size:12px">
        <div>
          <div style="color:#334155;margin-bottom:32px">Prepared &amp; Certified Correct by:</div>
          <div style="font-weight:800;text-transform:uppercase;border-bottom:1px solid #0f172a;padding-bottom:2px">${RBI.esc(prof?.secretary_name || 'GABRELITA S. COMILING')}</div>
          <div style="font-size:11px;color:#475569;margin-top:3px">Barangay Secretary</div>
        </div>
        <div>
          <div style="color:#334155;margin-bottom:32px">Noted &amp; Approved by:</div>
          <div style="font-weight:800;text-transform:uppercase;border-bottom:1px solid #0f172a;padding-bottom:2px">${RBI.esc(prof?.captain_name || 'FELIMON C. CUYNO, JR.')}</div>
          <div style="font-size:11px;color:#475569;margin-top:3px">Punong Barangay</div>
        </div>
      </div>
    `;
  }

  function renderFormA() {
    const d = state.formAData;
    const isBlank = state.blankFormA || !d;
    const rows = [];
    if (isBlank) {
      for (let k = 0; k < 15; k++) rows.push(null);
    } else {
      const groups = d.familyGroups || [];
      if (groups.length > 0) {
        groups.forEach((g, gIdx) => {
          if (gIdx > 0) rows.push(null);
          (g.members || []).forEach(m => rows.push(m));
        });
      } else {
        (d.members || []).forEach(m => rows.push(m));
      }
      while (rows.length < 15) rows.push(null);
    }
    const hh = isBlank ? {} : (d.household || {});
    const prof = d?.profile || state.barangayProfile || {};
    const headName = !isBlank && d?.headMember
      ? `${d.headMember.first_name} ${d.headMember.middle_name ? d.headMember.middle_name[0] + '. ' : ''}${d.headMember.last_name}`.toUpperCase()
      : '&nbsp;';
    const hhAddr = hh.purok_name || hh.address
      ? RBI.esc((hh.purok_name || '') + (hh.address ? ' — ' + hh.address : ''))
      : '&nbsp;';
    return `
      <div style="color:#0f172a">
        <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px">
          <div style="display:grid;grid-template-columns:180px 240px;row-gap:4px;font-size:11.5px">
            <span style="font-weight:600;color:#334155">REGION :</span>
            <span style="font-weight:700;border-bottom:1px solid #0f172a;text-transform:uppercase">${RBI.esc(formatRegionShort(prof.region))}</span>
            <span style="font-weight:600;color:#334155">PROVINCE:</span>
            <span style="font-weight:700;border-bottom:1px solid #0f172a;text-transform:uppercase">${RBI.esc(stripPrefix(prof.province, 'Province of ') || 'SURIGAO DEL SUR')}</span>
            <span style="font-weight:600;color:#334155">CITY/MUNICIPALITY:</span>
            <span style="font-weight:700;border-bottom:1px solid #0f172a;text-transform:uppercase">${RBI.esc(stripPrefix(prof.municipality_city, 'Municipality of ') || 'MARIHATAG')}</span>
            <span style="font-weight:600;color:#334155">BARANGAY :</span>
            <span style="font-weight:700;border-bottom:1px solid #0f172a;text-transform:uppercase">${RBI.esc(stripPrefix(prof.barangay_name, 'Barangay ') || 'BAYAN')}</span>
            <span style="font-weight:600;color:#334155">HOUSEHOLD ADDRESS :</span>
            <span style="font-weight:700;border-bottom:1px solid #0f172a;text-transform:uppercase">${hhAddr}</span>
            <span style="font-weight:600;color:#334155">NO. OF HOUSEHOLD MEMBERS:</span>
            <span class="mono" style="font-weight:700;text-align:center">${isBlank ? 0 : (d.members || []).length}</span>
          </div>
          <div style="display:flex;align-items:center;gap:12px">
            <div style="text-align:right">
              <div style="font-size:12px;font-weight:800;letter-spacing:0.04em;text-transform:uppercase">RBI FORM A</div>
              <div style="font-size:11px;color:#475569">Household Record of Barangay Inhabitants</div>
              <div class="mono" style="font-size:11px;color:#334155;margin-top:2px">HH No.: ${RBI.esc(hh.household_number || '—')}${!isBlank && (d.families || []).length > 1 ? ' · ' + d.families.length + ' Families' : ''}</div>
            </div>
            <img src="/assets/barangay_seal.jpg" alt="Seal" style="width:62px;height:62px;border-radius:999px;object-fit:cover;flex-shrink:0" />
          </div>
        </div>

        <div style="overflow-x:auto">
          <table style="width:100%;font-size:10.5px;border-collapse:collapse;border:1px solid #0f172a">
            <thead>
              <tr style="background:#b7d8a8;color:#0f172a;font-weight:700;text-align:center">
                <th colspan="4" style="border:1px solid #0f172a;padding:5px">NAME</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">PLACE OF BIRTH</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">DATE OF BIRTH</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">AGE</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">SEX</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">CIVIL STATUS</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">CITIZENSHIP</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px">OCCUPATION</th>
                <th rowspan="2" style="border:1px solid #0f172a;padding:5px;max-width:170px">Indicate if Labor/Employed, Unemployed, PWD, OFW, Solo Parent, Out of School Youth</th>
              </tr>
              <tr style="background:#d2e8c7;color:#0f172a;font-weight:700;text-align:center">
                <th style="border:1px solid #0f172a;padding:4px">LAST NAME</th>
                <th style="border:1px solid #0f172a;padding:4px">FIRST NAME</th>
                <th style="border:1px solid #0f172a;padding:4px">MIDDLE NAME</th>
                <th style="border:1px solid #0f172a;padding:4px">EXT</th>
              </tr>
            </thead>
            <tbody>
              ${rows.map(m => `
                <tr style="height:24px">
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-transform:uppercase;font-weight:600">${m ? RBI.esc(m.last_name) : '&nbsp;'}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-transform:uppercase">${m ? RBI.esc(m.first_name) : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-transform:uppercase">${m ? RBI.esc(m.middle_name || '') : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-align:center;text-transform:uppercase">${m ? RBI.esc(m.suffix || '') : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-transform:uppercase">${m ? RBI.esc(m.place_of_birth || '') : ''}</td>
                  <td class="mono" style="border:1px solid #0f172a;padding:4px 6px;text-align:center;white-space:nowrap">${m ? RBI.esc(formatSlashDate(m.birthdate)) : ''}</td>
                  <td class="mono" style="border:1px solid #0f172a;padding:4px 6px;text-align:center">${m ? RBI.esc(m.age) : ''}</td>
                  <td class="mono" style="border:1px solid #0f172a;padding:4px 6px;text-align:center">${m ? (m.sex === 'Female' ? 'F' : 'M') : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-align:center;text-transform:uppercase">${m ? RBI.esc(m.civil_status) : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-align:center;text-transform:uppercase">${m ? RBI.esc(m.citizenship || '') : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-transform:uppercase">${m ? RBI.esc(m.occupation || '') : ''}</td>
                  <td style="border:1px solid #0f172a;padding:4px 6px;text-align:center;text-transform:uppercase">${m ? RBI.esc(formatMemberIndicator(m)) : ''}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:28px;margin-top:24px;font-size:12px">
          <div>
            <div style="color:#334155;margin-bottom:30px">Prepared by:</div>
            <div style="font-weight:700;text-transform:uppercase;border-bottom:1px solid #0f172a;padding-bottom:2px;min-height:18px">${headName}</div>
            <div style="font-size:11px;color:#334155;margin-top:3px">Name of Household/Head Member</div>
          </div>
          <div>
            <div style="color:#334155;margin-bottom:30px">Certified Correct:</div>
            <div style="font-weight:700;text-transform:uppercase;border-bottom:1px solid #0f172a;padding-bottom:2px">${RBI.esc(prof.secretary_name || 'GABRELITA S. COMILING')}</div>
            <div style="font-size:11px;color:#334155;margin-top:3px">Barangay Secretary</div>
          </div>
          <div>
            <div style="color:#334155;margin-bottom:30px">Validated by:</div>
            <div style="font-weight:700;text-transform:uppercase;border-bottom:1px solid #0f172a;padding-bottom:2px">${RBI.esc(prof.captain_name || 'FELIMON C. CUYNO, JR.')}</div>
            <div style="font-size:11px;color:#334155;margin-top:3px">Punong Barangay</div>
          </div>
        </div>

        <p style="margin-top:16px;font-size:10.5px;font-style:italic;color:#9f1239;line-height:1.45">
          I hereby certify that the above information are true and correct to the best of my knowledge. I understand
          that for the Barangay to carry out its mandate pursuant to Section 394 (d)(6) of the Local Government Code
          of 1991, they must necessarily process my personal information for easy identification of inhabitants, as a
          tool in planning, and as an updated reference in the number of inhabitants of the Barangay. Therefore, I
          grant my consent and recognize the authority of the Barangay to process my personal information, subject to
          the provision of the Philippine Data Privacy Act of 2012.
        </p>
      </div>
    `;
  }

  function renderFormB() {
    const d = state.formBData;
    const isBlank = state.blankFormB || !d?.inhabitant;
    const i = isBlank ? null : d.inhabitant;
    const prof = d?.profile || state.barangayProfile || {};
    const addr = i ? [i.household_address, i.purok_name, prof.barangay_name].filter(Boolean).join(', ') : '';
    const box = (val, label, extraStyle = '') => `
      <div style="${extraStyle}">
        <div style="border:1px solid #0f172a;padding:7px 9px;min-height:32px;font-size:12px;font-weight:600;text-transform:uppercase">${val ? RBI.esc(val) : '&nbsp;'}</div>
        <div style="font-size:10.5px;text-align:center;color:#334155;margin-top:3px">${label}</div>
      </div>
    `;
    const checkBox = (checked, label) => `
      <span style="display:inline-flex;align-items:center;gap:6px">
        <span style="width:16px;height:16px;border:1px solid #0f172a;display:inline-flex;align-items:center;justify-content:center;font-weight:800;font-size:11px">${checked ? '✓' : ''}</span>
        <span>${label}</span>
      </span>
    `;
    return `
      <div style="color:#0f172a">
        <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:10px">
          <div style="font-size:12px;font-weight:700">RBI Form B <span style="font-style:italic;font-weight:400">(Revised 2024)</span></div>
          <img src="/assets/barangay_seal.jpg" alt="Seal" style="width:56px;height:56px;border-radius:999px;object-fit:cover;flex-shrink:0" />
        </div>
        <h2 style="text-align:center;font-size:16px;font-weight:800;letter-spacing:0.04em;text-transform:uppercase;margin:0 0 18px">INDIVIDUAL RECORDS OF BARANGAY INHABITANT</h2>

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px 32px;font-size:12px;margin-bottom:18px">
          <div style="display:flex;gap:8px"><span style="width:88px;font-weight:600">REGION</span><span>:</span><span style="flex:1;border-bottom:1px solid #0f172a;font-weight:700;text-transform:uppercase">${RBI.esc(formatRegionShort(prof.region))}</span></div>
          <div style="display:flex;gap:8px"><span style="width:88px;font-weight:600">CITY/MUN</span><span>:</span><span style="flex:1;border-bottom:1px solid #0f172a;font-weight:700;text-transform:uppercase">${RBI.esc(stripPrefix(prof.municipality_city, 'Municipality of ') || 'MARIHATAG')}</span></div>
          <div style="display:flex;gap:8px"><span style="width:88px;font-weight:600">PROVINCE</span><span>:</span><span style="flex:1;border-bottom:1px solid #0f172a;font-weight:700;text-transform:uppercase">${RBI.esc(stripPrefix(prof.province, 'Province of ') || 'SURIGAO DEL SUR')}</span></div>
          <div style="display:flex;gap:8px"><span style="width:88px;font-weight:600">BARANGAY</span><span>:</span><span style="flex:1;border-bottom:1px solid #0f172a;font-weight:700;text-transform:uppercase">${RBI.esc(stripPrefix(prof.barangay_name, 'Barangay ') || 'BAYAN')}</span></div>
        </div>

        <div style="border:2px solid #0f172a;padding:20px;display:grid;gap:16px">
          <h3 style="text-align:center;font-size:13.5px;font-weight:800;letter-spacing:0.04em;text-transform:uppercase;margin:0">PERSONAL INFORMATION</h3>

          <div style="max-width:260px">${box(i?.philsys_no, '(PhilSys Card No.)')}</div>

          <div style="display:grid;grid-template-columns:4fr 2fr 3fr 3fr;gap:10px">
            ${box(i?.last_name, '(Last Name)')}
            ${box(i?.suffix, '(Suffix, e.g., Jr., I, II, III)')}
            ${box(i?.first_name, '(First Name)')}
            ${box(i?.middle_name, '(Middle Name)')}
          </div>

          <div style="display:grid;grid-template-columns:2fr 4fr 1fr 2fr 3fr;gap:10px">
            ${box(i ? formatMmDdYyyy(i.birthdate) : '', '(Birth Date: mm/dd/yyyy)')}
            ${box(i?.place_of_birth, '(Birth Place)')}
            ${box(i ? (i.sex === 'Female' ? 'F' : 'M') : '', '(Sex)')}
            ${box(i?.civil_status, '(Civil Status)')}
            ${box(i?.religion, '(Religion)')}
          </div>

          <div style="display:grid;grid-template-columns:8fr 4fr;gap:10px">
            ${box(addr, '(Residence Address)')}
            ${box(i ? (i.citizenship || 'FILIPINO') : '', '(Citizenship)')}
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
            ${box(i?.occupation, '(Profession / Occupation)')}
            ${box(i?.contact_number || i?.telephone_number, '(Contact Number)')}
            ${box(i?.email, '(E-mail Address)')}
          </div>

          <div style="font-size:12px;display:grid;gap:10px;padding-top:4px">
            <div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px">
              <span style="font-weight:700">HIGHEST EDUCATIONAL ATTAINMENT:</span>
              ${['ELEMENTARY', 'HIGH SCHOOL', 'COLLEGE', 'POST GRAD', 'VOCATIONAL'].map(lvl => checkBox(i ? eduMatch(i.educational_attainment, lvl) : false, lvl)).join('')}
            </div>
            <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:22px">
              <span style="font-style:italic;color:#334155">Please specify:</span>
              ${checkBox(i ? eduGradMatch(i.educational_attainment, i.education_status, true) : false, 'Graduate')}
              ${checkBox(i ? eduGradMatch(i.educational_attainment, i.education_status, false) : false, 'Under Graduate')}
            </div>
          </div>

          <p style="font-size:11.5px;line-height:1.55;text-align:justify;margin:4px 0 0">
            I hereby certify that the above information is true and correct to the best of my knowledge. I understand
            that for the Barangay to carry out its mandate pursuant to Section 394 (d)(6) of the Local Government Code
            of 1991, they must necessarily process my personal information for easy identification of inhabitants, as
            a tool in planning, and as an updated reference in the number of inhabitants of the Barangay. Therefore, I
            grant my consent and recognize the authority of the Barangay to process my personal information, subject
            to the provision of the Philippine Data Privacy Act of 2012.
          </p>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:36px;padding-top:18px;font-size:12px;text-align:center">
            <div>
              <div class="mono" style="border-bottom:1px solid #0f172a;padding-bottom:4px">${i ? todayFormatted : '&nbsp;'}</div>
              <div style="color:#334155;margin-top:4px">Date Accomplished</div>
            </div>
            <div>
              <div style="border-bottom:1px solid #0f172a;padding-bottom:4px;font-weight:700;text-transform:uppercase">${i ? RBI.esc(i.first_name + ' ' + i.last_name) : '&nbsp;'}</div>
              <div style="color:#334155;margin-top:4px">Name/Signature of Person Accomplishing the Form</div>
            </div>
          </div>

          <div style="display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:20px;padding-top:12px;font-size:12px">
            <div style="width:240px">
              <div style="color:#334155;margin-bottom:36px">Attested By:</div>
              <div style="border-bottom:1px solid #0f172a;padding-bottom:2px;font-weight:700;text-transform:uppercase;text-align:center">${RBI.esc(prof.secretary_name || 'GABRELITA S. COMILING')}</div>
              <div style="text-align:center;font-weight:600;margin-top:4px">Barangay Secretary</div>
            </div>
            <div style="display:flex;align-items:center;gap:20px">
              <div style="text-align:center">
                <div style="width:92px;height:92px;border:1px solid #0f172a"></div>
                <div style="font-size:10.5px;margin-top:4px">Left Thumbmark</div>
              </div>
              <div style="text-align:center">
                <div style="width:92px;height:92px;border:1px solid #0f172a"></div>
                <div style="font-size:10.5px;margin-top:4px">Right Thumbmark</div>
              </div>
            </div>
          </div>

          <div style="padding-top:8px;font-size:12px">
            <div style="display:flex;align-items:center;gap:12px">
              <span style="font-weight:700">Household Number:</span>
              <div class="mono" style="border:1px solid #0f172a;padding:5px 12px;min-width:180px;font-weight:700">${i && i.household_number ? RBI.esc(i.household_number) : '&nbsp;'}</div>
            </div>
            <div style="font-size:11px;font-style:italic;color:#334155;margin-top:4px">Note: The household number shall be filled up by the Barangay Secretary.</div>
          </div>
        </div>
      </div>
    `;
  }

  function renderFormC() {
    const d = state.formCData;
    if (!d) return '<p style="text-align:center;color:#64748b;padding:32px">Loading RBI Form C...</p>';
    const prof = d.profile || {};
    const t = d.totals || {};
    const sectionRows = (heading, rows) => `
      <tr style="background:#e2e8f0;font-weight:700">
        <td colspan="5" style="border:1px solid #0f172a;padding:5px 8px;text-transform:uppercase">${heading}</td>
      </tr>
      ${(rows || []).map(r => `
        <tr>
          <td style="border:1px solid #0f172a;padding:4px 8px">${RBI.esc(r.label)}</td>
          <td class="mono" style="border:1px solid #0f172a;padding:4px 8px;text-align:right">${Number(r.male || 0)}</td>
          <td class="mono" style="border:1px solid #0f172a;padding:4px 8px;text-align:right">${Number(r.female || 0)}</td>
          <td class="mono" style="border:1px solid #0f172a;padding:4px 8px;text-align:right;font-weight:700">${Number(r.total || 0)}</td>
          <td style="border:1px solid #0f172a;padding:4px 8px;font-size:10.5px;color:#475569">${RBI.esc(r.remarks || '')}</td>
        </tr>
      `).join('')}
    `;
    return `
      <div style="color:#0f172a">
        <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:8px">
          <div style="font-size:12px;font-weight:700">RBI FORM C <span style="font-style:italic;font-weight:400">(Revised 2024)</span></div>
          <img src="/assets/barangay_seal.jpg" alt="Seal" style="width:56px;height:56px;border-radius:999px;object-fit:cover;flex-shrink:0" />
        </div>
        <div style="text-align:center;margin-bottom:14px">
          <h2 style="margin:0;font-size:14.5px;font-weight:800;letter-spacing:0.04em;text-transform:uppercase">MONITORING REPORT</h2>
          <div style="font-size:12px;font-weight:700">for ${RBI.esc(state.semester)} of CY ${state.reportYear}</div>
        </div>
        <div style="display:grid;grid-template-columns:200px 1fr;row-gap:3px;font-size:12px;margin-bottom:12px">
          <span>REGION :</span><span style="font-weight:700;text-transform:uppercase">${RBI.esc(formatRegionShort(prof.region))}</span>
          <span>CITY/MUNICIPALITY:</span><span style="font-weight:700;text-transform:uppercase">${RBI.esc(stripPrefix(prof.municipality_city, 'Municipality of ') || 'MARIHATAG')}</span>
          <span>BARANGAY:</span><span style="font-weight:700;text-transform:uppercase">${RBI.esc(stripPrefix(prof.barangay_name, 'Barangay ') || 'BAYAN')}</span>
        </div>
        <div style="display:grid;grid-template-columns:220px 100px;row-gap:3px;font-size:12px;margin-bottom:14px">
          <span>Total No. of Barangay Inhabitants:</span><span class="mono" style="font-weight:700;text-align:right">${Number(t.total_population || 0).toLocaleString()}</span>
          <span>Total No. of Households:</span><span class="mono" style="font-weight:700;text-align:right">${Number(t.households || 0).toLocaleString()}</span>
          <span>Total No. of Families:</span><span class="mono" style="font-weight:700;text-align:right">${Number(t.families || 0).toLocaleString()}</span>
        </div>

        <table style="width:100%;font-size:11.5px;border-collapse:collapse;border:1px solid #0f172a">
          <thead>
            <tr style="background:#b7d8a8;font-weight:700;text-align:center">
              <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left">INDICATORS</th>
              <th style="border:1px solid #0f172a;padding:6px 8px;width:80px">MALE</th>
              <th style="border:1px solid #0f172a;padding:6px 8px;width:80px">FEMALE</th>
              <th style="border:1px solid #0f172a;padding:6px 8px;width:80px">TOTAL</th>
              <th style="border:1px solid #0f172a;padding:6px 8px;text-align:left">REMARKS</th>
            </tr>
          </thead>
          <tbody>
            ${sectionRows('A. Population by Age Bracket', d.ageBrackets)}
            <tr style="background:#f8fafc;font-weight:800">
              <td style="border:1px solid #0f172a;padding:5px 8px">TOTAL POPULATION</td>
              <td class="mono" style="border:1px solid #0f172a;padding:5px 8px;text-align:right">${Number(t.male || 0)}</td>
              <td class="mono" style="border:1px solid #0f172a;padding:5px 8px;text-align:right">${Number(t.female || 0)}</td>
              <td class="mono" style="border:1px solid #0f172a;padding:5px 8px;text-align:right">${Number(t.total_population || 0)}</td>
              <td style="border:1px solid #0f172a;padding:5px 8px"></td>
            </tr>
            ${sectionRows('B. Population by Sector', d.sectors)}
            ${sectionRows('C. Civil Status', d.civilStatus)}
            ${sectionRows('D. Citizenship', d.citizenship)}
          </tbody>
        </table>

        ${renderSignatories(prof)}
      </div>
    `;
  }

  function renderOfficialList() {
    const d = state.officialData;
    if (!d) return '<p style="text-align:center;color:#64748b;padding:32px">Loading official masterlist...</p>';
    const tblStyle = 'width:100%;font-size:11.5px;border-collapse:collapse;border:1px solid #0f172a';
    const thStyle = 'border:1px solid #0f172a;padding:6px 8px;background:#e2e8f0;font-weight:700;text-align:left';
    const tdStyle = 'border:1px solid #0f172a;padding:5px 8px';

    if (state.activeForm === 'senior_citizens') {
      const list = d.seniorCitizens || [];
      return `
        ${renderOfficialHeader('LIST OF SENIOR CITIZENS', `Filter: ${selectedPurokLabel()} · Total: ${list.length} · As of ${todayFormatted}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:42px">NO</th><th style="${thStyle}">COMPLETE NAME</th><th style="${thStyle}">BIRTHDATE</th><th style="${thStyle}">AGE</th><th style="${thStyle}">SEX</th><th style="${thStyle}">CIVIL STATUS</th><th style="${thStyle}">PUROK</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.complete_name)}</td><td class="mono" style="${tdStyle}">${RBI.esc(r.birthdate)}</td><td class="mono" style="${tdStyle}">${r.age}</td><td style="${tdStyle}">${RBI.esc(r.sex)}</td><td style="${tdStyle}">${RBI.esc(r.civil_status)}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td></tr>`).join('') : `<tr><td colspan="7" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No senior citizens found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }

    if (state.activeForm === 'family_heads') {
      const list = d.familyHeads || [];
      return `
        ${renderOfficialHeader('LIST OF FAMILY HEADS', `Filter: ${selectedPurokLabel()} · Total: ${list.length} · As of ${todayFormatted}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:42px">NO</th><th style="${thStyle}">NAME OF FAMILY HEAD</th><th style="${thStyle}">SPOUSE / LIVE-IN PARTNER / REMARKS</th><th style="${thStyle}">FAMILY TYPE</th><th style="${thStyle}">PUROK</th><th style="${thStyle}">BARANGAY</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.head_name)}</td><td style="${tdStyle}">${RBI.esc(r.spouse_or_remarks)}</td><td style="${tdStyle}">${RBI.esc(r.composition)}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td><td style="${tdStyle}">${RBI.esc(r.barangay)}</td></tr>`).join('') : `<tr><td colspan="6" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No family heads found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }

    if (state.activeForm === 'households') {
      const list = d.householdsList || [];
      return `
        ${renderOfficialHeader('LIST OF HOUSEHOLDS', `Filter: ${selectedPurokLabel()} · Total: ${list.length} · As of ${todayFormatted}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:38px">NO</th><th style="${thStyle}">HOUSEHOLD NO.</th><th style="${thStyle}">HEAD / NAME</th><th style="${thStyle}">ADDRESS</th><th style="${thStyle}">COMPOSITION</th><th style="${thStyle}">OWNERSHIP</th><th style="${thStyle}">FAM</th><th style="${thStyle}">MEM</th><th style="${thStyle}">PUROK</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td class="mono" style="${tdStyle};font-weight:700">${RBI.esc(r.household_number)}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.head_name)}</td><td style="${tdStyle}">${RBI.esc(r.address)}</td><td style="${tdStyle}">${RBI.esc(r.composition)}</td><td style="${tdStyle}">${RBI.esc(r.house_ownership)}</td><td class="mono" style="${tdStyle};text-align:center">${r.family_count}</td><td class="mono" style="${tdStyle};text-align:center">${r.member_count}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td></tr>`).join('') : `<tr><td colspan="9" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No households found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }

    if (state.activeForm === 'youths') {
      const list = d.youths || [];
      return `
        ${renderOfficialHeader(`LIST OF YOUTHS (AGES 15–${state.youthMaxAge})`, `Filter: ${selectedPurokLabel()} · Total: ${list.length} · As of ${todayFormatted}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:42px">NO</th><th style="${thStyle}">COMPLETE NAME</th><th style="${thStyle}">BIRTHDATE</th><th style="${thStyle}">AGE</th><th style="${thStyle}">SEX</th><th style="${thStyle}">CIVIL STATUS</th><th style="${thStyle}">CLASSIFICATION</th><th style="${thStyle}">PUROK</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.complete_name)}</td><td class="mono" style="${tdStyle}">${RBI.esc(r.birthdate)}</td><td class="mono" style="${tdStyle}">${r.age}</td><td style="${tdStyle}">${RBI.esc(r.sex)}</td><td style="${tdStyle}">${RBI.esc(r.civil_status)}</td><td style="${tdStyle}">${RBI.esc(r.classification)}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td></tr>`).join('') : `<tr><td colspan="8" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No youth records found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }

    if (state.activeForm === 'assistance') {
      const list = d.assistanceBeneficiaries || [];
      return `
        ${renderOfficialHeader('LIST OF COMMUNITY ASSISTANCE BENEFICIARIES', `Purok: ${selectedPurokLabel()} · Program: ${selectedProgramLabel()}${state.assistCategory ? ' · ' + state.assistCategory : ''} · Total: ${list.length}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:38px">NO</th><th style="${thStyle}">BENEFICIARY</th><th style="${thStyle}">PROGRAM</th><th style="${thStyle}">ASSISTANCE PROVIDED</th><th style="${thStyle}">CATEGORY</th><th style="${thStyle}">AMOUNT / VALUE</th><th style="${thStyle}">DATE GIVEN</th><th style="${thStyle}">PUROK</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.beneficiary_name)}</td><td style="${tdStyle}">${RBI.esc(r.program_title)}</td><td style="${tdStyle}">${RBI.esc(r.assistance_type)}</td><td style="${tdStyle}">${RBI.esc(r.relief_category)}</td><td class="mono" style="${tdStyle}">${RBI.esc(r.amount_or_value)}</td><td class="mono" style="${tdStyle}">${RBI.esc(r.date_given)}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td></tr>`).join('') : `<tr><td colspan="8" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No community assistance beneficiaries found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }

    if (state.activeForm === 'vaccinations') {
      if (!canViewVax || !d.canViewVaccinations) {
        return '<p style="text-align:center;color:#92400e;padding:32px;font-weight:600">Restricted: Only Administrators and Health Officers may access vaccination lists.</p>';
      }
      const list = d.vaccinatedResidents || [];
      return `
        ${renderOfficialHeader('LIST OF VACCINATED RESIDENTS', `Purok: ${selectedPurokLabel()} · Vaccine: ${state.vaccineFilter || 'All Vaccines'} · Total: ${list.length}`)}
        <table style="${tblStyle}">
          <thead><tr><th style="${thStyle};width:38px">NO</th><th style="${thStyle}">COMPLETE NAME</th><th style="${thStyle}">AGE</th><th style="${thStyle}">SEX</th><th style="${thStyle}">VACCINE NAME</th><th style="${thStyle}">DOSE</th><th style="${thStyle}">DATE ADMINISTERED</th><th style="${thStyle}">FACILITY</th><th style="${thStyle}">PUROK</th></tr></thead>
          <tbody>
            ${list.length ? list.map((r, i) => `<tr><td class="mono" style="${tdStyle}">${i + 1}</td><td style="${tdStyle};font-weight:600">${RBI.esc(r.complete_name)}</td><td class="mono" style="${tdStyle}">${r.age}</td><td style="${tdStyle}">${RBI.esc(r.sex)}</td><td style="${tdStyle}">${RBI.esc(r.vaccine_name)}</td><td style="${tdStyle}">${RBI.esc(r.dose_number)}</td><td class="mono" style="${tdStyle}">${RBI.esc(r.date_administered)}</td><td style="${tdStyle}">${RBI.esc([r.facility, r.administered_by].filter(Boolean).join(' · '))}</td><td style="${tdStyle}">${RBI.esc(r.purok_name)}</td></tr>`).join('') : `<tr><td colspan="9" style="${tdStyle};text-align:center;color:#64748b;padding:24px">No vaccinated residents found for this filter.</td></tr>`}
          </tbody>
        </table>
        ${renderSignatories(d.profile)}
      `;
    }
    return '';
  }

  function render() {
    const reportTabs = [
      ['A', 'RBI Form A (Household)'],
      ['B', 'RBI Form B (Individual)'],
      ['C', 'RBI Form C (Monitoring)'],
      ['senior_citizens', 'List of Senior Citizens'],
      ['family_heads', 'List of Family Heads'],
      ['households', 'List of Households'],
      ['youths', 'List of Youths'],
      ['assistance', 'List of Assistance'],
      ...(canViewVax ? [['vaccinations', 'List of Vaccinations']] : []),
    ];
    const hasCovid = (state.officialData?.vaccineOptions || []).some(v => String(v).toLowerCase().includes('covid'));
    const wideSheet = ['A', 'households', 'assistance', 'vaccinations'].includes(state.activeForm);

    root.innerHTML = `
      <div class="grid" style="gap:20px">
        <div class="page-head no-print">
          <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#0d2626">Official RBI Forms &amp; Reports</h2>
            <p class="page-sub">DILG Revised 2024 RBI Forms A, B, and C plus official Barangay Bayan printable &amp; Excel-exportable masterlists.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button type="button" class="btn btn-secondary" id="btn-export-xlsx" ${state.exportingExcel ? 'disabled' : ''}>
              <span style="width:15px;height:15px;color:#047857;display:inline-flex">${RBI_ICONS.spreadsheet}</span>
              ${state.exportingExcel ? 'Exporting...' : 'Excel'}
            </button>
            <button type="button" class="btn btn-primary" onclick="window.print()">${RBI_ICONS.printer} Print Current Form</button>
          </div>
        </div>

        <div class="glass-card no-print" style="padding:16px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px">
          <div class="seg-bar" style="flex-wrap:wrap">
            ${reportTabs.map(([k, lbl]) => `
              <button type="button" class="seg-btn ${state.activeForm === k ? 'active' : ''}" data-rtab="${k}">${RBI.esc(lbl)}</button>
            `).join('')}
          </div>

          ${state.activeForm === 'A' ? `
            <div class="flex flex-wrap items-center gap-3">
              <select id="rep-hh-sel" class="select" style="min-width:260px;max-width:340px">
                ${state.households.length === 0
                  ? '<option value="">No households yet (Blank Form A)</option>'
                  : state.households.map(h => `<option value="${h.id}" ${String(h.id) === state.selectedHouseholdId ? 'selected' : ''}>${RBI.esc(h.household_number)} — ${RBI.esc(h.address || '')} (${RBI.esc(h.purok_name || '')})</option>`).join('')}
              </select>
              <label class="check-label" style="font-size:12px">
                <input type="checkbox" id="rep-blank-a" ${state.blankFormA || state.households.length === 0 ? 'checked' : ''} /> Blank Form A Sheet
              </label>
            </div>
          ` : ''}

          ${state.activeForm === 'B' ? `
            <div class="flex flex-wrap items-center gap-3">
              <select id="rep-inh-sel" class="select" style="min-width:260px;max-width:340px">
                ${state.inhabitants.length === 0
                  ? '<option value="">No inhabitants yet (Blank Form B)</option>'
                  : state.inhabitants.map(i => `<option value="${i.id}" ${String(i.id) === state.selectedInhabitantId ? 'selected' : ''}>${RBI.esc(i.rbi_id)} — ${RBI.esc(i.last_name)}, ${RBI.esc(i.first_name)}</option>`).join('')}
              </select>
              <label class="check-label" style="font-size:12px">
                <input type="checkbox" id="rep-blank-b" ${state.blankFormB || state.inhabitants.length === 0 ? 'checked' : ''} /> Blank Form B Sheet
              </label>
            </div>
          ` : ''}

          ${state.activeForm === 'C' ? `
            <div class="flex items-center gap-2">
              <select id="rep-sem-sel" class="select" style="width:160px">
                <option value="1st Semester" ${state.semester === '1st Semester' ? 'selected' : ''}>1st Semester</option>
                <option value="2nd Semester" ${state.semester === '2nd Semester' ? 'selected' : ''}>2nd Semester</option>
              </select>
              <input id="rep-year-inp" type="number" class="input mono" min="2020" max="2099" style="width:96px" value="${state.reportYear}" />
            </div>
          ` : ''}

          ${isOfficialList() ? `
            <div class="flex flex-wrap items-center gap-2">
              <select id="rep-purok-sel" class="select" style="width:190px">
                <option value="">All Puroks</option>
                ${(state.officialData?.puroks || []).map(p => `<option value="${p.id}" ${String(p.id) === state.listPurokId ? 'selected' : ''}>${RBI.esc(p.name)}</option>`).join('')}
              </select>
              ${state.activeForm === 'youths' ? `
                <select id="rep-youth-age" class="select" style="width:190px">
                  <option value="30" ${state.youthMaxAge === 30 ? 'selected' : ''}>Ages 15–30 (SK / KK)</option>
                  <option value="24" ${state.youthMaxAge === 24 ? 'selected' : ''}>Ages 15–24 (Core Youth)</option>
                </select>
              ` : ''}
              ${state.activeForm === 'assistance' ? `
                <select id="rep-prog-sel" class="select" style="width:220px">
                  <option value="">All Assistance Programs</option>
                  ${(state.officialData?.assistancePrograms || []).map(p => `<option value="${p.id}" ${String(p.id) === state.assistProgramId ? 'selected' : ''}>${RBI.esc(p.title)}</option>`).join('')}
                </select>
                <select id="rep-cat-sel" class="select" style="width:200px">
                  <option value="">All Relief Categories</option>
                  <option value="Regular Program" ${state.assistCategory === 'Regular Program' ? 'selected' : ''}>Regular Program</option>
                  <option value="Calamity-Related Relief" ${state.assistCategory === 'Calamity-Related Relief' ? 'selected' : ''}>Calamity-Related Relief</option>
                </select>
              ` : ''}
              ${state.activeForm === 'vaccinations' && canViewVax ? `
                <select id="rep-vax-sel" class="select" style="width:220px">
                  <option value="">All Vaccines</option>
                  ${hasCovid ? `<option value="COVID-19" ${state.vaccineFilter === 'COVID-19' ? 'selected' : ''}>COVID-19 (All Brands)</option>` : ''}
                  ${(state.officialData?.vaccineOptions || []).map(v => `<option value="${RBI.esc(v)}" ${state.vaccineFilter === v ? 'selected' : ''}>${RBI.esc(v)}</option>`).join('')}
                </select>
              ` : ''}
            </div>
          ` : ''}
        </div>

        <div class="print-sheet" style="max-width:${wideSheet ? '1280px' : '900px'};width:100%;margin:0 auto">
          ${state.activeForm === 'A' ? renderFormA() : state.activeForm === 'B' ? renderFormB() : state.activeForm === 'C' ? renderFormC() : renderOfficialList()}
        </div>
      </div>
    `;

    root.querySelectorAll('[data-rtab]').forEach(btn => {
      btn.onclick = () => {
        state.activeForm = btn.dataset.rtab;
        loadCurrentReport();
      };
    });

    const hhSel = document.getElementById('rep-hh-sel');
    if (hhSel) hhSel.onchange = (e) => { state.selectedHouseholdId = e.target.value; state.blankFormA = false; loadCurrentReport(); };
    const blankA = document.getElementById('rep-blank-a');
    if (blankA) blankA.onchange = (e) => { state.blankFormA = e.target.checked; render(); };

    const inhSel = document.getElementById('rep-inh-sel');
    if (inhSel) inhSel.onchange = (e) => { state.selectedInhabitantId = e.target.value; state.blankFormB = false; loadCurrentReport(); };
    const blankB = document.getElementById('rep-blank-b');
    if (blankB) blankB.onchange = (e) => { state.blankFormB = e.target.checked; render(); };

    const semSel = document.getElementById('rep-sem-sel');
    if (semSel) semSel.onchange = (e) => { state.semester = e.target.value; render(); };
    const yrInp = document.getElementById('rep-year-inp');
    if (yrInp) yrInp.onchange = (e) => { state.reportYear = Number(e.target.value) || new Date().getFullYear(); render(); };

    const pSel = document.getElementById('rep-purok-sel');
    if (pSel) pSel.onchange = (e) => { state.listPurokId = e.target.value; loadCurrentReport(); };
    const ySel = document.getElementById('rep-youth-age');
    if (ySel) ySel.onchange = (e) => { state.youthMaxAge = Number(e.target.value) === 24 ? 24 : 30; loadCurrentReport(); };
    const prSel = document.getElementById('rep-prog-sel');
    if (prSel) prSel.onchange = (e) => { state.assistProgramId = e.target.value; loadCurrentReport(); };
    const cSel = document.getElementById('rep-cat-sel');
    if (cSel) cSel.onchange = (e) => { state.assistCategory = e.target.value; loadCurrentReport(); };
    const vSel = document.getElementById('rep-vax-sel');
    if (vSel) vSel.onchange = (e) => { state.vaccineFilter = e.target.value; loadCurrentReport(); };

    document.getElementById('btn-export-xlsx').onclick = async () => {
      const spec = buildExcelSpec();
      if (!spec) return RBI.notify('Report data is still loading. Please try again in a moment.', 'error');
      state.exportingExcel = true;
      render();
      try {
        await RBI.download('/api/reports/excel', spec.filename, spec);
        RBI.notify('Exported filtered report to Excel (.xlsx).');
      } catch (err) {
        RBI.notify(err.message || 'Excel export failed.', 'error');
      } finally {
        state.exportingExcel = false;
        render();
      }
    };
  }

  await loadSelectors();
  await loadCurrentReport();
};
"""

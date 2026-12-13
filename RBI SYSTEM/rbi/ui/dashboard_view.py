from __future__ import annotations


def get_dashboard_view_script() -> str:
    return r"""
RBI.views.dashboard = async function(root) {
  const PRESET_BRACKETS = {
    standard: [
      { id: 'b1', label: '0-5', min: 0, max: 5 },
      { id: 'b2', label: '6-17', min: 6, max: 17 },
      { id: 'b3', label: '18-35', min: 18, max: 35 },
      { id: 'b4', label: '36-59', min: 36, max: 59 },
      { id: 'b5', label: '60+', min: 60, max: null },
    ],
    decade: [
      { id: 'd1', label: '0-9', min: 0, max: 9 },
      { id: 'd2', label: '10-19', min: 10, max: 19 },
      { id: 'd3', label: '20-29', min: 20, max: 29 },
      { id: 'd4', label: '30-39', min: 30, max: 39 },
      { id: 'd5', label: '40-49', min: 40, max: 49 },
      { id: 'd6', label: '50-59', min: 50, max: 59 },
      { id: 'd7', label: '60+', min: 60, max: null },
    ],
    lifestage: [
      { id: 'l1', label: '0-12 Child', min: 0, max: 12 },
      { id: 'l2', label: '13-19 Youth', min: 13, max: 19 },
      { id: 'l3', label: '20-39 Adult', min: 20, max: 39 },
      { id: 'l4', label: '40-59 Mid', min: 40, max: 59 },
      { id: 'l5', label: '60+ Senior', min: 60, max: null },
    ],
  };

  let state = {
    data: null,
    showMale: true,
    showFemale: true,
    editingBrackets: false,
    brackets: PRESET_BRACKETS.standard.map(b => ({ ...b })),
  };

  async function load() {
    root.innerHTML = '<div class="glass-card muted">Loading Barangay Overview...</div>';
    try {
      state.data = await RBI.api('/api/dashboard');
      render();
    } catch (e) {
      root.innerHTML = `<div class="glass-card" style="color:#be123c">${RBI.esc(e.message)}</div>`;
    }
  }

  function renderPurokBarChart(puroks) {
    if (!puroks.length) return '<div class="muted" style="padding:48px 0;text-align:center">No purok data yet.</div>';
    const angled = puroks.length > 6;
    const w = 560, h = angled ? 268 : 234, padL = 42, padR = 16, padT = 16, padB = angled ? 78 : 42;
    const plotW = w - padL - padR, plotH = h - padT - padB;
    const maxVal = Math.max(4, ...puroks.map(p => Math.max(p.residents || 0, p.households || 0)));
    const groupW = plotW / puroks.length;
    const barW = Math.min(24, Math.max(6, (groupW - 10) / 2));

    let grid = '';
    for (let i = 0; i <= 4; i++) {
      const val = Math.round((maxVal * i) / 4);
      const y = padT + plotH - (plotH * i) / 4;
      grid += `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="${i === 0 ? 'rgba(15,118,110,0.22)' : 'rgba(15,118,110,0.12)'}" ${i === 0 ? '' : 'stroke-dasharray="3 3"'} />`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#475569" font-family="var(--font-mono)">${val}</text>`;
    }

    let bars = '';
    puroks.forEach((p, idx) => {
      const cx = padL + idx * groupW + groupW / 2;
      const rH = ((p.residents || 0) / maxVal) * plotH;
      const hH = ((p.households || 0) / maxVal) * plotH;
      const fullLabel = String(p.name || '').replace(/^Purok\s+/i, '').trim() || String(p.name || '');
      const displayLabel = fullLabel.length > 14 ? `${fullLabel.slice(0, 13)}…` : fullLabel;
      bars += `<rect x="${cx - barW - 1.5}" y="${padT + plotH - rH}" width="${barW}" height="${Math.max(0, rH)}" rx="4" fill="#0f766e"><title>${RBI.esc(p.name)} — Active Residents: ${p.residents || 0}</title></rect>`;
      bars += `<rect x="${cx + 1.5}" y="${padT + plotH - hH}" width="${barW}" height="${Math.max(0, hH)}" rx="4" fill="#10b981"><title>${RBI.esc(p.name)} — Households: ${p.households || 0}</title></rect>`;
      if (angled) {
        const lx = cx + 2;
        const ly = padT + plotH + 12;
        bars += `<text x="${lx}" y="${ly}" text-anchor="end" font-size="10.5" font-weight="500" fill="#334155" transform="rotate(-40 ${lx} ${ly})">${RBI.esc(displayLabel)}<title>${RBI.esc(p.name)}</title></text>`;
      } else {
        bars += `<text x="${cx}" y="${padT + plotH + 18}" text-anchor="middle" font-size="11" font-weight="500" fill="#334155">${RBI.esc(displayLabel)}</text>`;
      }
    });

    return `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:${angled ? 275 : 245}px;display:block">
        ${grid}${bars}
      </svg>
      <div style="display:flex;gap:16px;justify-content:center;font-size:11.5px;color:#475569;margin-top:4px">
        <span style="display:inline-flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:3px;background:#0f766e;display:inline-block"></span>Active Residents</span>
        <span style="display:inline-flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:3px;background:#10b981;display:inline-block"></span>Households</span>
      </div>
    `;
  }

  function renderAgeBarsAndDonut(totals, demographics) {
    const rows = state.brackets.map(b => {
      let male = 0, female = 0;
      for (const p of demographics) {
        const okMin = p.age >= b.min;
        const okMax = b.max === null ? true : p.age <= b.max;
        if (okMin && okMax) {
          if (p.sex === 'Male') male++;
          else female++;
        }
      }
      return { group: b.label, male, female };
    });

    const maxBar = Math.max(4, ...rows.map(r => Math.max(state.showMale ? r.male : 0, state.showFemale ? r.female : 0)));
    const barsHtml = rows.map(r => {
      const mW = Math.round(((state.showMale ? r.male : 0) / maxBar) * 100);
      const fW = Math.round(((state.showFemale ? r.female : 0) / maxBar) * 100);
      return `
        <div style="display:grid;grid-template-columns:68px 1fr;gap:10px;align-items:center;margin-bottom:10px">
          <div style="font-size:11.5px;color:#334155;text-align:right;white-space:nowrap">${RBI.esc(r.group)}</div>
          <div style="display:flex;flex-direction:column;gap:3px">
            ${state.showMale ? `<div style="display:flex;align-items:center;gap:6px"><div style="height:8px;width:${mW}%;min-width:${r.male ? 4 : 0}px;background:#0f766e;border-radius:0 4px 4px 0"></div><span class="mono" style="font-size:10.5px;color:#475569">${r.male}</span></div>` : ''}
            ${state.showFemale ? `<div style="display:flex;align-items:center;gap:6px"><div style="height:8px;width:${fW}%;min-width:${r.female ? 4 : 0}px;background:#e11d48;border-radius:0 4px 4px 0"></div><span class="mono" style="font-size:10.5px;color:#475569">${r.female}</span></div>` : ''}
          </div>
        </div>
      `;
    }).join('');

    const totalPop = totals.activePopulation || 0;
    const activeCount = (state.showMale ? totals.male : 0) + (state.showFemale ? totals.female : 0);
    const pct = totalPop > 0 ? Math.round((activeCount / totalPop) * 100) : 0;
    const summaryLabel = state.showMale && !state.showFemale
      ? 'Total Male Residents'
      : !state.showMale && state.showFemale
        ? 'Total Female Residents'
        : 'Total Active Residents';
    const centerLabel = state.showMale && !state.showFemale ? 'Total Male' : !state.showMale && state.showFemale ? 'Total Female' : 'Total Active';
    const centerColor = state.showMale && !state.showFemale ? '#115e59' : !state.showMale && state.showFemale ? '#be123c' : '#0d2626';

    const radius = 56, circ = 2 * Math.PI * radius;
    const denom = Math.max(1, activeCount);
    const maleFrac = state.showMale ? (totals.male / denom) : 0;
    const femaleFrac = state.showFemale ? (totals.female / denom) : 0;
    const maleDash = maleFrac * circ;
    const femaleDash = femaleFrac * circ;

    const donutHtml = `
      <div style="display:flex;flex-direction:column;align-items:center">
        <div style="position:relative;width:156px;height:156px">
          <svg viewBox="0 0 156 156" style="width:156px;height:156px;transform:rotate(-90deg)">
            <circle cx="78" cy="78" r="${radius}" fill="none" stroke="rgba(15,118,110,0.12)" stroke-width="20" />
            ${activeCount > 0 && state.showMale ? `<circle cx="78" cy="78" r="${radius}" fill="none" stroke="#0f766e" stroke-width="20" stroke-dasharray="${maleDash} ${circ}" stroke-dashoffset="0" />` : ''}
            ${activeCount > 0 && state.showFemale ? `<circle cx="78" cy="78" r="${radius}" fill="none" stroke="#e11d48" stroke-width="20" stroke-dasharray="${femaleDash} ${circ}" stroke-dashoffset="${-maleDash}" />` : ''}
          </svg>
          <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center">
            <div class="mono" style="font-size:24px;font-weight:700;color:${centerColor}">${activeCount.toLocaleString()}</div>
            <div style="font-size:10.5px;color:#64748b">${centerLabel}</div>
          </div>
        </div>
        <div class="glass-inset" style="padding:8px 14px;width:100%;text-align:center;margin-top:8px">
          <div style="font-size:12px;font-weight:600;color:${centerColor}">${summaryLabel}: <span class="mono">${activeCount.toLocaleString()}</span></div>
          <div class="mono" style="font-size:11px;color:#64748b;margin-top:2px">${pct}% of ${totalPop.toLocaleString()} active residents</div>
        </div>
      </div>
    `;

    return `
      <div style="display:grid;grid-template-columns:1.25fr 0.95fr;gap:16px;align-items:center">
        <div>${barsHtml}</div>
        <div>${donutHtml}</div>
      </div>
    `;
  }

  function render() {
    const d = state.data;
    const t = d.totals || {};
    const puroks = d.purokBreakdown || [];
    const activity = d.recentActivity || [];
    const demographics = d.activeDemographics || [];

    const kpis = [
      { label: 'Active Population', val: t.activePopulation ?? 0, meta: `${t.male ?? 0} Male · ${t.female ?? 0} Female`, target: 'inhabitants' },
      { label: 'Active Households', val: t.households ?? 0, meta: `${t.puroks ?? 0} Puroks organized`, target: 'households' },
      { label: 'Registered Families', val: t.families ?? 0, meta: `${t.totalProfiles ?? 0} total preserved profiles`, target: 'families' },
      { label: 'Assistance Releases', val: t.assistanceDistributed ?? 0, meta: `${t.activePrograms ?? 0} active community programs`, target: 'assistance' },
    ];

    const sectors = [
      { label: 'Registered Voters', val: t.voters ?? 0 },
      { label: 'Senior Citizens', val: t.seniors ?? 0 },
      { label: '4Ps Beneficiaries', val: t.fourPs ?? 0 },
      { label: 'Solo Parents', val: t.soloParents ?? 0 },
      { label: 'PWD Residents', val: t.pwds ?? 0 },
      { label: 'Preserved Archive', val: (t.transferredOut ?? 0) + (t.deceasedResidents ?? 0) },
    ];

    root.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h1 style="margin:0;font-size:24px;font-weight:700;letter-spacing:-0.015em">Barangay Overview</h1>
          <div style="font-size:13.5px;color:#475569;margin-top:2px">Demographic Statistics, Purok Distribution, and Registry Activity.</div>
        </div>
        <button type="button" class="btn btn-secondary" id="dash-refresh">
          <span style="width:15px;height:15px;display:inline-flex">${RBI_ICONS.refresh}</span>
          <span>Refresh Data</span>
        </button>
      </div>

      <div class="grid grid-4 mb-4">
        ${kpis.map(k => `
          <button type="button" class="glass-surface glass-interactive kpi-card" onclick="RBI.navigate('${k.target}')">
            <div class="flex items-center justify-between">
              <span class="kpi-label">${RBI.esc(k.label)}</span>
              <span style="width:14px;height:14px;color:#0f766e;display:inline-flex;opacity:0.65">${RBI_ICONS.arrowRight}</span>
            </div>
            <div class="kpi-value">${Number(k.val).toLocaleString()}</div>
            <div style="font-size:12px;color:#64748b;margin-top:8px">${RBI.esc(k.meta)}</div>
          </button>
        `).join('')}
      </div>

      <div class="glass-surface sector-strip mb-4">
        ${sectors.map(s => `
          <div class="sector-cell">
            <div style="font-size:12px;color:#64748b">${RBI.esc(s.label)}</div>
            <div class="mono" style="font-size:20px;font-weight:600;color:#134e4a;margin-top:2px">${Number(s.val).toLocaleString()}</div>
          </div>
        `).join('')}
      </div>

      <div class="grid grid-12 mb-4" style="gap:20px">
        <div class="glass-surface col-span-6" style="padding:22px">
          <div style="margin-bottom:14px">
            <h2 style="margin:0;font-size:16px;font-weight:600">Population & Households by Purok</h2>
            <div style="font-size:12px;color:#64748b;margin-top:2px">Active inhabitants and registered households per barangay zone</div>
          </div>
          ${renderPurokBarChart(puroks)}
        </div>

        <div class="glass-surface col-span-6" style="padding:22px">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h2 style="margin:0;font-size:16px;font-weight:600">Age Bracket & Sex Distribution</h2>
              <div style="font-size:12px;color:#64748b;margin-top:2px">Click Male or Female to toggle live totals, or switch age bracket presets</div>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" id="toggle-male" class="sex-toggle ${state.showMale ? '' : 'off'}">
                <span style="width:10px;height:10px;border-radius:2px;background:${state.showMale ? '#0f766e' : '#94a3b8'};display:inline-block"></span>
                <span>Male</span><span class="mono">${t.male ?? 0}</span>
              </button>
              <button type="button" id="toggle-female" class="sex-toggle female ${state.showFemale ? '' : 'off'}">
                <span style="width:10px;height:10px;border-radius:2px;background:${state.showFemale ? '#e11d48' : '#94a3b8'};display:inline-block"></span>
                <span>Female</span><span class="mono">${t.female ?? 0}</span>
              </button>
              <button type="button" id="toggle-brackets" class="btn btn-secondary btn-sm">
                <span style="width:13px;height:13px;display:inline-flex">${RBI_ICONS.sliders}</span>
                <span>${state.editingBrackets ? 'Done' : 'Edit Brackets'}</span>
              </button>
            </div>
          </div>

          ${state.editingBrackets ? `
            <div class="glass-inset mb-3" style="padding:10px 12px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px">
              <span style="font-size:11.5px;color:#64748b;font-weight:500">Presets:</span>
              <div class="flex gap-2">
                <button type="button" class="btn btn-secondary btn-sm" data-preset="standard">Standard RBI</button>
                <button type="button" class="btn btn-secondary btn-sm" data-preset="decade">10-Year</button>
                <button type="button" class="btn btn-secondary btn-sm" data-preset="lifestage">Life Stages</button>
              </div>
            </div>
          ` : ''}

          ${renderAgeBarsAndDonut(t, demographics)}
        </div>
      </div>

      <div class="grid grid-12" style="gap:20px">
        <div class="glass-surface col-span-7" style="overflow:hidden">
          <div style="padding:16px 22px;border-bottom:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between">
            <h2 style="margin:0;font-size:16px;font-weight:600">Purok Summary Table</h2>
            <button type="button" style="background:none;border:none;font-size:12px;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit" onclick="RBI.settingsTab='reports';RBI.navigate('settings')">Open RBI Form C</button>
          </div>
          <div style="overflow-x:auto">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Purok</th>
                  <th>Leader</th>
                  <th style="text-align:center">Households</th>
                  <th style="text-align:center">Families</th>
                  <th style="text-align:center">Residents</th>
                </tr>
              </thead>
              <tbody>
                ${puroks.length ? puroks.map(p => `
                  <tr>
                    <td style="font-weight:500;color:#0d2626">${RBI.esc(p.name)}</td>
                    <td style="color:#475569">${RBI.esc(p.leader_name || '—')}</td>
                    <td class="mono" style="text-align:center">${p.households ?? 0}</td>
                    <td class="mono" style="text-align:center">${p.families ?? 0}</td>
                    <td class="mono" style="text-align:center;font-weight:600;color:#134e4a">${p.residents ?? 0}</td>
                  </tr>
                `).join('') : '<tr><td colspan="5" class="muted">No puroks recorded yet.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>

        <div class="glass-surface col-span-5" style="overflow:hidden">
          <div style="padding:16px 22px;border-bottom:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between">
            <h2 style="margin:0;font-size:16px;font-weight:600">Recent System Activity</h2>
            <button type="button" style="background:none;border:none;font-size:12px;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit" onclick="RBI.navigate('transfers')">View Transfers</button>
          </div>
          <div style="max-height:290px;overflow-y:auto">
            ${activity.length ? activity.map(log => `
              <div style="padding:12px 22px;border-bottom:1px solid rgba(19,78,74,0.08);font-size:12px">
                <div class="flex items-center justify-between gap-2">
                  <span style="font-weight:600;color:#0d2626">${RBI.esc(log.module || '')}</span>
                  <span class="mono" style="color:#94a3b8">${RBI.esc(String(log.created_at || '').slice(0, 16))}</span>
                </div>
                <div style="color:#475569;margin-top:3px">${RBI.esc(log.details || '')}</div>
                <div style="color:#94a3b8;margin-top:2px">${RBI.esc(log.username || '')} · ${RBI.esc(log.action || '')}</div>
              </div>
            `).join('') : '<div class="muted" style="padding:20px 22px">No system activity recorded yet.</div>'}
          </div>
        </div>
      </div>
    `;

    document.getElementById('dash-refresh').onclick = load;
    document.getElementById('toggle-male').onclick = () => {
      if (state.showMale && !state.showFemale) state.showFemale = true;
      else state.showMale = !state.showMale;
      render();
    };
    document.getElementById('toggle-female').onclick = () => {
      if (state.showFemale && !state.showMale) state.showMale = true;
      else state.showFemale = !state.showFemale;
      render();
    };
    document.getElementById('toggle-brackets').onclick = () => {
      state.editingBrackets = !state.editingBrackets;
      render();
    };
    root.querySelectorAll('[data-preset]').forEach(btn => {
      btn.onclick = () => {
        state.brackets = PRESET_BRACKETS[btn.dataset.preset].map(b => ({ ...b }));
        render();
      };
    });
  }

  await load();
};
"""

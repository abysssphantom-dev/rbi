from __future__ import annotations


def get_settings_view_script() -> str:
    return r"""
RBI.views.settings = async function(root) {
  const isAdmin = RBI.user?.role === 'admin';
  const tabs = [
    { key: 'general', label: 'General', icon: RBI_ICONS.sliders },
    { key: 'reports', label: 'RBI Forms & Reports', icon: RBI_ICONS.printer },
    ...(isAdmin ? [{ key: 'users', label: 'Users & Audit', icon: RBI_ICONS.shieldCheck }] : []),
    { key: 'backup', label: 'Backup & Desktop', icon: RBI_ICONS.database },
  ];

  let activeTab = tabs.some(t => t.key === RBI.settingsTab) ? RBI.settingsTab : 'general';
  RBI.settingsTab = activeTab;

  const brgy = RBI.status?.barangay || {
    barangay_name: 'Barangay Bayan',
    municipality_city: 'Municipality of Marihatag',
    province: 'Province of Surigao del Sur',
  };

  const roleLabel = RBI.user?.role === 'admin'
    ? 'Barangay Administrator'
    : RBI.user?.role === 'health_officer'
      ? 'Health Officer'
      : 'Staff';

  function renderGeneral(bodyEl) {
    bodyEl.innerHTML = `
      <div class="grid" style="gap:20px">
        <div class="grid grid-2" style="gap:18px">
          <button type="button" class="glass-card glass-interactive" id="set-go-profile" style="padding:22px;text-align:left;cursor:pointer;width:100%">
            <div class="flex items-start justify-between gap-4">
              <div class="flex items-center gap-3">
                <div style="width:40px;height:40px;border-radius:12px;background:rgba(15,118,110,0.1);color:#115e59;display:flex;align-items:center;justify-content:center;flex-shrink:0">
                  <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.user}</span>
                </div>
                <div>
                  <div style="font-size:15.5px;font-weight:700;color:#0d2626">Account &amp; Security</div>
                  <div style="font-size:12px;color:#64748b;margin-top:2px">${RBI.esc(RBI.user?.full_name || '')} (${roleLabel})</div>
                </div>
              </div>
              <span style="width:16px;height:16px;color:#0f766e;opacity:0.7;display:inline-flex">${RBI_ICONS.arrowRight}</span>
            </div>
            <p style="margin:12px 0 0;font-size:12.5px;color:#475569;line-height:1.55">
              Update your display name, change your sign-in password, and review your role permissions.
            </p>
          </button>

          <button type="button" class="glass-card glass-interactive" id="set-go-brgy" style="padding:22px;text-align:left;cursor:pointer;width:100%">
            <div class="flex items-start justify-between gap-4">
              <div class="flex items-center gap-3">
                <div style="width:40px;height:40px;border-radius:12px;background:rgba(5,150,105,0.1);color:#065f46;display:flex;align-items:center;justify-content:center;flex-shrink:0">
                  <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.barangay}</span>
                </div>
                <div>
                  <div style="font-size:15.5px;font-weight:700;color:#0d2626">Barangay Profile &amp; Signatories</div>
                  <div style="font-size:12px;color:#64748b;margin-top:2px">${RBI.esc(brgy.barangay_name || 'Barangay Bayan')}</div>
                </div>
              </div>
              <span style="width:16px;height:16px;color:#0f766e;opacity:0.7;display:inline-flex">${RBI_ICONS.arrowRight}</span>
            </div>
            <p style="margin:12px 0 0;font-size:12.5px;color:#475569;line-height:1.55">
              Configure official barangay header details, Punong Barangay &amp; Secretary signatories, Mission/Vision, and Council roster.
            </p>
          </button>

          <button type="button" class="glass-card glass-interactive" id="set-go-reports" style="padding:22px;text-align:left;cursor:pointer;width:100%">
            <div class="flex items-start justify-between gap-4">
              <div class="flex items-center gap-3">
                <div style="width:40px;height:40px;border-radius:12px;background:rgba(14,116,144,0.1);color:#155e75;display:flex;align-items:center;justify-content:center;flex-shrink:0">
                  <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.printer}</span>
                </div>
                <div>
                  <div style="font-size:15.5px;font-weight:700;color:#0d2626">RBI Forms &amp; Official Reports</div>
                  <div style="font-size:12px;color:#64748b;margin-top:2px">A4 printable forms, masterlists &amp; Excel export</div>
                </div>
              </div>
              <span style="width:16px;height:16px;color:#0f766e;opacity:0.7;display:inline-flex">${RBI_ICONS.arrowRight}</span>
            </div>
            <p style="margin:12px 0 0;font-size:12.5px;color:#475569;line-height:1.55">
              Preview, print, or export to Excel: RBI Forms A, B, and C plus Senior Citizens, Family Heads, Households, Youths, Community Assistance, and Vaccination lists.
            </p>
          </button>

          <button type="button" class="glass-card glass-interactive" id="set-go-fourth" style="padding:22px;text-align:left;cursor:pointer;width:100%">
            <div class="flex items-start justify-between gap-4">
              <div class="flex items-center gap-3">
                <div style="width:40px;height:40px;border-radius:12px;background:rgba(15,118,110,0.1);color:#115e59;display:flex;align-items:center;justify-content:center;flex-shrink:0">
                  <span style="width:20px;height:20px;display:inline-flex">${isAdmin ? RBI_ICONS.shieldCheck : RBI_ICONS.database}</span>
                </div>
                <div>
                  <div style="font-size:15.5px;font-weight:700;color:#0d2626">${isAdmin ? 'User Accounts &amp; Audit Trail' : 'Backup &amp; Desktop Package'}</div>
                  <div style="font-size:12px;color:#64748b;margin-top:2px">${isAdmin ? 'Role-based access &amp; activity log' : 'SQLite3 snapshots &amp; Python rbi app'}</div>
                </div>
              </div>
              <span style="width:16px;height:16px;color:#0f766e;opacity:0.7;display:inline-flex">${RBI_ICONS.arrowRight}</span>
            </div>
            <p style="margin:12px 0 0;font-size:12.5px;color:#475569;line-height:1.55">
              ${isAdmin
                ? 'Manage Administrator, Staff, and Health Officer accounts and inspect permanent security audit logs.'
                : 'Create database backups, restore snapshots, or download the modular Python desktop package.'}
            </p>
          </button>
        </div>

        <div class="glass-card" style="padding:22px;display:grid;gap:16px">
          <div class="flex items-center gap-2" style="padding-bottom:12px;border-bottom:1px solid rgba(19,78,74,0.1)">
            <span style="width:16px;height:16px;color:#0f766e;display:inline-flex">${RBI_ICONS.hardDrive}</span>
            <h3 style="margin:0;font-size:15.5px;font-weight:700;color:#0d2626">System &amp; Database Configuration</h3>
          </div>
          <div class="grid grid-4" style="gap:14px;font-size:12px">
            <div class="glass-inset" style="padding:14px">
              <div style="color:#64748b">Barangay Jurisdiction</div>
              <div style="font-weight:700;color:#0d2626;margin-top:4px">${RBI.esc(brgy.barangay_name || 'Barangay Bayan')}</div>
              <div style="color:#64748b;margin-top:2px">${RBI.esc(brgy.municipality_city || 'Municipality of Marihatag')}</div>
            </div>
            <div class="glass-inset" style="padding:14px">
              <div style="color:#64748b">Storage Engine</div>
              <div class="mono" style="font-weight:700;color:#0d2626;margin-top:4px">SQLite3 (WAL Mode)</div>
              <div style="color:#64748b;margin-top:2px">Permanent archival preservation</div>
            </div>
            <div class="glass-inset" style="padding:14px">
              <div style="color:#64748b">Health Privacy Policy</div>
              <div style="font-weight:700;color:#115e59;margin-top:4px">Role-Restricted (RBAC)</div>
              <div style="color:#64748b;margin-top:2px">Admin &amp; Health Officer only</div>
            </div>
            <div class="glass-inset" style="padding:14px">
              <div style="color:#64748b">Export Protection</div>
              <div style="font-weight:700;color:#0d2626;margin-top:4px">UTF-8 CSV + Formula Guard</div>
              <div style="color:#64748b;margin-top:2px">Filtered preview enabled</div>
            </div>
          </div>
        </div>
      </div>
    `;

    document.getElementById('set-go-profile').onclick = () => RBI.navigate('profile');
    document.getElementById('set-go-brgy').onclick = () => RBI.navigate('barangay');
    document.getElementById('set-go-reports').onclick = () => switchTab('reports');
    document.getElementById('set-go-fourth').onclick = () => switchTab(isAdmin ? 'users' : 'backup');
  }

  async function switchTab(tab) {
    activeTab = tab;
    RBI.settingsTab = tab;
    await render();
  }

  async function render() {
    root.innerHTML = `
      <div class="page-head no-print">
        <div>
          <h1 class="page-title">Settings</h1>
          <p class="page-sub">System preferences, account &amp; access control, official DILG RBI Forms A/B/C, and SQLite3 backup &amp; recovery.</p>
        </div>
        <div class="seg-bar">
          ${tabs.map(t => `
            <button type="button" class="seg-btn ${activeTab === t.key ? 'teal-active' : ''}" data-stab="${t.key}">
              <span style="width:14px;height:14px;display:inline-flex">${t.icon}</span>
              ${RBI.esc(t.label)}
            </button>
          `).join('')}
        </div>
      </div>
      <div id="settings-body"></div>
    `;

    root.querySelectorAll('[data-stab]').forEach(btn => {
      btn.onclick = () => switchTab(btn.dataset.stab);
    });

    const bodyEl = document.getElementById('settings-body');
    if (activeTab === 'general') renderGeneral(bodyEl);
    else if (activeTab === 'reports' && RBI.views.reports) await RBI.views.reports(bodyEl);
    else if (activeTab === 'users' && RBI.views.usersAudit) await RBI.views.usersAudit(bodyEl);
    else if (activeTab === 'backup' && RBI.views.backup) await RBI.views.backup(bodyEl);
  }

  await render();
};
"""

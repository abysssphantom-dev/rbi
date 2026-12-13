from __future__ import annotations


def get_profile_view_script() -> str:
    return r"""
RBI.views.profile = async function(root) {
  let state = {
    detail: null,
    loading: true,
    activitySearch: '',
    saving: false,
  };

  function formatDateTime(val) {
    if (!val) return '—';
    const norm = String(val).includes('T') ? val : String(val).replace(' ', 'T') + 'Z';
    const d = new Date(norm);
    if (Number.isNaN(d.getTime())) return val;
    return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function formatShortDate(val) {
    if (!val) return '—';
    const norm = String(val).includes('T') ? val : String(val).replace(' ', 'T') + 'Z';
    const d = new Date(norm);
    if (Number.isNaN(d.getTime())) return val;
    return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
  }

  async function load() {
    state.loading = true;
    render();
    try {
      state.detail = await RBI.api('/api/auth/me/profile');
    } catch (err) {
      RBI.notify(err.message || 'Unable to load account activity.', 'error');
    } finally {
      state.loading = false;
      render();
    }
  }

  function render() {
    const account = state.detail?.user || RBI.user || {};
    const stats = state.detail?.stats || { totalActions: 0, lastLoginAt: null };
    const brgy = RBI.status?.barangay || {
      barangay_name: 'Barangay Bayan',
      municipality_city: 'Municipality of Marihatag',
      province: 'Province of Surigao del Sur',
    };
    const roleLabel = account.role === 'admin'
      ? 'Barangay Administrator'
      : account.role === 'health_officer'
        ? 'Health & Immunization Officer'
        : 'Barangay Registry Staff';

    const permissions = account.role === 'admin'
      ? [
          'Full access to Inhabitants, Households, Families, and Transfers',
          'Authorized access to restricted Health & Vaccination records',
          'Manage Barangay Information, Officials, Users, Audit Logs, and Backups',
          'Generate official DILG RBI Forms A, B, and C and export datasets',
        ]
      : account.role === 'health_officer'
        ? [
            'View resident directory, households, and barangay demographics',
            'Full access to restricted Health & Vaccination records and exports',
            'Generate official DILG RBI Forms A, B, and C',
          ]
        : [
            'Create and update Inhabitants, Households, Families, Transfers, and Community Aid',
            'Import and export non-restricted registry records',
            'Generate official DILG RBI Forms A, B, and C',
          ];

    const quickLinks = [
      { key: 'inhabitants', label: 'Inhabitant Registry', desc: 'Search, register, and update residents', icon: RBI_ICONS.userCheck },
      { key: 'households', label: 'Households', desc: 'Inspect dwellings, families, and aid history', icon: RBI_ICONS.households },
      { key: 'families', label: 'Families', desc: 'Manage multi-family household groupings', icon: RBI_ICONS.families },
      { key: 'assistance', label: 'Community Aid', desc: 'Log regular programs & calamity relief', icon: RBI_ICONS.assistance },
      ...(account.role === 'admin' || account.role === 'health_officer'
        ? [{ key: 'health', label: 'Health & Vaccines', desc: 'Protected immunization logs & schedules', icon: RBI_ICONS.health }]
        : []),
      { key: 'barangay', label: 'Barangay Info', desc: 'Officials, council, mission & documents', icon: RBI_ICONS.barangay },
    ];

    const initials = String(account.full_name || account.username || '')
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map(p => p[0].toUpperCase())
      .join('');

    const term = state.activitySearch.trim().toLowerCase();
    const logs = (state.detail?.recentActivity || []).filter(item => {
      if (!term) return true;
      return (item.action || '').toLowerCase().includes(term) ||
        (item.module || '').toLowerCase().includes(term) ||
        (item.details || '').toLowerCase().includes(term) ||
        String(item.target_id || '').toLowerCase().includes(term);
    });

    root.innerHTML = `
      <div class="page-head">
        <div>
          <h1 class="page-title">My Profile</h1>
          <p class="page-sub">Account identity, security credentials, role access, and activity log for ${RBI.esc(brgy.barangay_name)}.</p>
        </div>
        <div class="flex items-center gap-2">
          <button type="button" class="btn btn-secondary" id="prof-go-settings">${RBI_ICONS.settings} Settings</button>
          <button type="button" class="btn btn-secondary" id="prof-sign-out">${RBI_ICONS.logout} Sign Out</button>
        </div>
      </div>

      <div class="glass-card" style="padding:24px;display:grid;gap:20px">
        <div class="flex flex-wrap items-center justify-between gap-4">
          <div class="flex items-center gap-4">
            <div style="width:62px;height:62px;border-radius:16px;background:linear-gradient(135deg,#0d9488,#059669);color:#fff;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:700;box-shadow:inset 0 1px 0 rgba(255,255,255,0.35),0 8px 20px rgba(15,118,110,0.28);flex-shrink:0">
              ${initials || RBI_ICONS.user}
            </div>
            <div>
              <h2 style="margin:0;font-size:20px;font-weight:700;color:#0d2626">${RBI.esc(account.full_name || '')}</h2>
              <div style="font-size:12px;color:#475569;margin-top:4px;display:flex;flex-wrap:wrap;gap:6px;align-items:center">
                <span style="font-weight:600;color:#115e59">${roleLabel}</span>
                <span>·</span>
                <span>Username: <span class="mono" style="color:#0d2626">${RBI.esc(account.username || '')}</span></span>
                <span>·</span>
                <span>${RBI.esc(brgy.barangay_name)}, ${RBI.esc(brgy.municipality_city)}, ${RBI.esc(brgy.province)}</span>
              </div>
            </div>
          </div>
          <div class="text-right" style="font-size:12px">
            <div style="color:#64748b">Account Status</div>
            <div style="font-weight:700;color:#047857;text-transform:capitalize;margin-top:2px">${RBI.esc(account.status || 'Active')}</div>
          </div>
        </div>

        <div class="grid grid-4" style="gap:16px;padding-top:18px;border-top:1px solid rgba(19,78,74,0.1);font-size:12px">
          <div>
            <div style="color:#64748b">Access Tier</div>
            <div style="font-size:13.5px;font-weight:700;color:#0d2626;margin-top:4px">${roleLabel}</div>
          </div>
          <div>
            <div style="color:#64748b">Account Created</div>
            <div class="mono" style="font-size:13.5px;font-weight:700;color:#0d2626;margin-top:4px">${RBI.esc(formatShortDate(account.created_at))}</div>
          </div>
          <div>
            <div style="color:#64748b">Last Sign-In</div>
            <div class="mono" style="font-size:13.5px;font-weight:700;color:#0d2626;margin-top:4px">${RBI.esc(formatDateTime(stats.lastLoginAt))}</div>
          </div>
          <div>
            <div style="color:#64748b">Logged Audit Actions</div>
            <div class="mono" style="font-size:13.5px;font-weight:700;color:#115e59;margin-top:4px">${state.loading ? '—' : Number(stats.totalActions || 0).toLocaleString()}</div>
          </div>
        </div>
      </div>

      <div class="grid grid-2" style="gap:20px;align-items:stretch">
        <form id="prof-form" class="glass-card" style="padding:24px;display:flex;flex-direction:column;justify-content:space-between;gap:20px">
          <div class="grid" style="gap:16px">
            <div style="padding-bottom:12px;border-bottom:1px solid rgba(19,78,74,0.1)">
              <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Account Details &amp; Security</h3>
              <p style="margin:3px 0 0;font-size:12px;color:#64748b">Update your display name or rotate your sign-in password. Changes take effect immediately.</p>
            </div>
            <div class="grid grid-2" style="gap:14px">
              <div>
                <label class="field-label">Display / Full Name <span class="req-star">*</span></label>
                <input id="pf-fullname" type="text" class="input" required value="${RBI.esc(account.full_name || '')}" />
              </div>
              <div>
                <label class="field-label">Username</label>
                <input type="text" class="input mono" disabled style="opacity:0.7;cursor:not-allowed" value="${RBI.esc(account.username || '')}" />
              </div>
            </div>

            <div style="padding-top:14px;border-top:1px solid rgba(19,78,74,0.1);display:grid;gap:14px">
              <div style="font-size:12px;font-weight:700;color:#115e59">Change Password (Optional)</div>
              <div>
                <label class="field-label">Current Password</label>
                <div class="pw-wrap">
                  <input id="pf-cur-pw" type="password" class="input" placeholder="Required only when changing password" autocomplete="current-password" />
                  <button type="button" class="pw-eye-btn" id="pf-cur-eye" aria-label="Show current password">${RBI_ICONS.eye}</button>
                </div>
              </div>
              <div class="grid grid-2" style="gap:14px">
                <div>
                  <label class="field-label">New Password</label>
                  <div class="pw-wrap">
                    <input id="pf-new-pw" type="password" class="input" minlength="8" placeholder="Minimum 8 characters" autocomplete="new-password" />
                    <button type="button" class="pw-eye-btn" id="pf-new-eye" aria-label="Show new password">${RBI_ICONS.eye}</button>
                  </div>
                </div>
                <div>
                  <label class="field-label">Confirm New Password</label>
                  <div class="pw-wrap">
                    <input id="pf-cfm-pw" type="password" class="input" minlength="8" placeholder="Re-enter new password" autocomplete="new-password" />
                    <button type="button" class="pw-eye-btn" id="pf-cfm-eye" aria-label="Show confirm password">${RBI_ICONS.eye}</button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3" style="padding-top:14px;border-top:1px solid rgba(19,78,74,0.1)">
            <span class="mono" style="font-size:11.5px;color:#64748b">Last updated: ${RBI.esc(formatDateTime(account.updated_at))}</span>
            <button type="submit" class="btn btn-primary" id="btn-save-prof" ${state.saving ? 'disabled' : ''}>
              ${RBI_ICONS.save} ${state.saving ? 'Saving...' : 'Save Profile Changes'}
            </button>
          </div>
        </form>

        <div class="glass-card" style="padding:24px;display:flex;flex-direction:column;justify-content:space-between;gap:20px">
          <div class="grid" style="gap:14px">
            <div class="flex items-center gap-2" style="padding-bottom:12px;border-bottom:1px solid rgba(19,78,74,0.1)">
              <span style="width:16px;height:16px;color:#0f766e;display:inline-flex">${RBI_ICONS.shieldCheck}</span>
              <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Role Permissions</h3>
            </div>
            <p style="margin:0;font-size:12.5px;color:#475569;line-height:1.55">
              Signed in as <strong style="color:#0d2626">${roleLabel}</strong>. All create, update, transfer, and export actions are recorded permanently in the barangay audit trail.
            </p>
            <ul style="margin:0;padding:0;list-style:none;display:grid;gap:8px;font-size:12.5px;color:#334155">
              ${permissions.map(perm => `<li style="display:flex;gap:8px"><span style="color:#0f766e;font-weight:700">—</span><span>${RBI.esc(perm)}</span></li>`).join('')}
            </ul>
          </div>

          <div style="padding-top:14px;border-top:1px solid rgba(19,78,74,0.1);display:grid;gap:10px">
            <div style="font-size:12px;font-weight:700;color:#334155">Authorized Modules</div>
            <div class="grid grid-2" style="gap:8px">
              ${quickLinks.map(l => `
                <button type="button" data-qmod="${l.key}" style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-radius:12px;background:rgba(255,255,255,0.65);border:1px solid rgba(19,78,74,0.12);text-align:left;cursor:pointer">
                  <div style="display:flex;align-items:center;gap:10px;min-width:0">
                    <span style="width:16px;height:16px;color:#0f766e;display:inline-flex;flex-shrink:0">${l.icon}</span>
                    <div style="min-width:0">
                      <div style="font-size:12px;font-weight:700;color:#0d2626;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${RBI.esc(l.label)}</div>
                      <div style="font-size:11px;color:#64748b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${RBI.esc(l.desc)}</div>
                    </div>
                  </div>
                  <span style="width:14px;height:14px;color:#94a3b8;display:inline-flex;flex-shrink:0">${RBI_ICONS.arrowRight}</span>
                </button>
              `).join('')}
            </div>
          </div>
        </div>
      </div>

      <div class="table-wrap">
        <div class="card-head">
          <div>
            <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Your Recent Activity</h3>
            <p style="margin:2px 0 0;font-size:12px;color:#64748b">Latest 20 actions logged under <span class="mono" style="color:#115e59">${RBI.esc(account.username || '')}</span>.</p>
          </div>
          <div class="flex items-center gap-2">
            <div class="search-field-wrap" style="width:240px">
              ${RBI_ICONS.search}
              <input id="pf-act-search" type="text" class="input" value="${RBI.esc(state.activitySearch)}" placeholder="Filter activity..." />
            </div>
            <button type="button" class="btn btn-secondary btn-sm" id="btn-ref-act">${RBI_ICONS.refresh} Refresh</button>
          </div>
        </div>
        <div style="overflow-x:auto">
          <table class="tbl">
            <thead>
              <tr>
                <th style="padding-left:20px">Timestamp</th>
                <th>Action</th>
                <th>Module</th>
                <th>Target</th>
                <th style="padding-right:20px">Details</th>
              </tr>
            </thead>
            <tbody>
              ${state.loading ? `
                <tr><td colspan="5" class="text-center text-muted" style="padding:32px">Loading account activity...</td></tr>
              ` : logs.length === 0 ? `
                <tr><td colspan="5" class="text-center text-muted" style="padding:32px">${state.activitySearch ? 'No activity entries match your filter.' : 'No logged activity recorded yet for this account.'}</td></tr>
              ` : logs.map(l => `
                <tr>
                  <td class="mono" style="padding-left:20px;font-size:11.5px;color:#475569;white-space:nowrap">${RBI.esc(formatDateTime(l.created_at))}</td>
                  <td class="mono" style="font-size:11.5px;font-weight:700;color:#115e59;white-space:nowrap">${RBI.esc(l.action || '')}</td>
                  <td style="font-size:12px;color:#334155;white-space:nowrap">${RBI.esc(l.module || '')}</td>
                  <td class="mono" style="font-size:11.5px;color:#475569;white-space:nowrap">${RBI.esc(l.target_id || '—')}</td>
                  <td style="padding-right:20px;font-size:12px;color:#334155">${RBI.esc(l.details || '—')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    RBI.bindPwToggle('pf-cur-pw', 'pf-cur-eye');
    RBI.bindPwToggle('pf-new-pw', 'pf-new-eye');
    RBI.bindPwToggle('pf-cfm-pw', 'pf-cfm-eye');

    document.getElementById('prof-go-settings').onclick = () => RBI.navigate('settings');
    document.getElementById('prof-sign-out').onclick = () => RBI.logout(true);
    document.getElementById('btn-ref-act').onclick = () => load();

    const actSearch = document.getElementById('pf-act-search');
    if (actSearch) {
      actSearch.oninput = (e) => {
        state.activitySearch = e.target.value;
        render();
        const el = document.getElementById('pf-act-search');
        if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) {} }
      };
    }

    root.querySelectorAll('[data-qmod]').forEach(btn => {
      btn.onclick = () => RBI.navigate(btn.dataset.qmod);
    });

    document.getElementById('prof-form').onsubmit = async (ev) => {
      ev.preventDefault();
      const fullName = document.getElementById('pf-fullname').value.trim();
      const curPw = document.getElementById('pf-cur-pw').value;
      const newPw = document.getElementById('pf-new-pw').value;
      const cfmPw = document.getElementById('pf-cfm-pw').value;
      if (newPw && newPw.length < 8) {
        RBI.notify('New password must be at least 8 characters.', 'error');
        return;
      }
      if (newPw && newPw !== cfmPw) {
        RBI.notify('New password and confirmation do not match.', 'error');
        return;
      }
      state.saving = true;
      render();
      try {
        const res = await RBI.api('/api/auth/me', {
          method: 'PUT',
          body: {
            full_name: fullName,
            current_password: curPw || undefined,
            new_password: newPw || undefined,
          },
        });
        if (res.token && res.user) {
          RBI.token = res.token;
          RBI.user = res.user;
          localStorage.setItem('rbi_token', res.token);
          const nameEl = document.getElementById('sb-user-name');
          const topBtn = document.getElementById('top-profile-btn');
          if (nameEl) nameEl.textContent = res.user.full_name;
          if (topBtn) topBtn.textContent = res.user.full_name;
        }
        RBI.notify(newPw ? 'Profile and password updated.' : 'Profile details saved.');
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Unable to update profile.', 'error');
      } finally {
        state.saving = false;
        render();
      }
    };
  }

  await load();
};
"""

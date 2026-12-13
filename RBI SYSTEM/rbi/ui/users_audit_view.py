from __future__ import annotations


def get_users_audit_view_script() -> str:
    return r"""
RBI.views.usersAudit = async function(root) {
  if (RBI.user?.role !== 'admin') {
    root.innerHTML = `
      <div class="glass-card" style="padding:40px;max-width:540px;margin:28px auto;text-align:center">
        <div style="width:42px;height:42px;border-radius:999px;background:#fffbeb;border:1px solid #fde68a;display:flex;align-items:center;justify-content:center;margin:0 auto 12px;color:#b45309">
          <span style="width:18px;height:18px;display:inline-flex">${RBI_ICONS.lock}</span>
        </div>
        <h2 style="margin:0;font-size:17px;font-weight:700;color:#0d2626">Administrator Access Required</h2>
        <p style="font-size:13.5px;color:#475569;margin-top:8px">User account management and system audit logs are restricted to Barangay Administrators.</p>
      </div>
    `;
    return;
  }

  let state = { users: [], logs: [], moduleFilter: '' };

  function roleLabel(r) {
    if (r === 'admin') return 'Administrator';
    if (r === 'health_officer') return 'Health Officer';
    return 'Barangay Staff';
  }

  async function load() {
    try {
      const logUrl = state.moduleFilter
        ? '/api/audit-logs?module=' + encodeURIComponent(state.moduleFilter)
        : '/api/audit-logs';
      const [uRes, lRes] = await Promise.all([
        RBI.api('/api/users'),
        RBI.api(logUrl),
      ]);
      state.users = uRes.users || [];
      state.logs = lRes.logs || [];
      render();
    } catch (err) {
      RBI.notify(err.message || 'Failed to load user management data.', 'error');
    }
  }

  function openCreateModal() {
    RBI.openModal('Create User Account', `
      <form id="create-user-form" class="grid" style="gap:16px">
        <div>
          <label class="field-label">Username <span class="req-star">*</span></label>
          <input id="cu-username" type="text" class="input" required minlength="3" />
        </div>
        <div>
          <label class="field-label">Full Name <span class="req-star">*</span></label>
          <input id="cu-fullname" type="text" class="input" required />
        </div>
        <div>
          <label class="field-label">Role <span class="req-star">*</span></label>
          <select id="cu-role" class="select">
            <option value="staff">Barangay Staff</option>
            <option value="health_officer">Health Officer (Vaccination Access)</option>
            <option value="admin">Administrator</option>
          </select>
        </div>
        <div>
          <label class="field-label">Password (min. 8 characters) <span class="req-star">*</span></label>
          <div class="pw-wrap">
            <input id="cu-password" type="password" class="input" required minlength="8" />
            <button type="button" class="pw-eye-btn" id="cu-pw-toggle" aria-label="Show password">${RBI_ICONS.eye}</button>
          </div>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Create Account</button>
        </div>
      </form>
    `, { maxWidth: 'md' });

    RBI.bindPwToggle('cu-password', 'cu-pw-toggle');

    document.getElementById('create-user-form').onsubmit = async (e) => {
      e.preventDefault();
      const payload = {
        username: document.getElementById('cu-username').value.trim(),
        full_name: document.getElementById('cu-fullname').value.trim(),
        role: document.getElementById('cu-role').value,
        password: document.getElementById('cu-password').value,
      };
      try {
        await RBI.api('/api/users', { method: 'POST', body: payload });
        RBI.notify('Created ' + payload.role + ' account "' + payload.username + '".');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Failed to create user.', 'error');
      }
    };
  }

  function openManageModal(u) {
    RBI.openModal('Manage ' + u.username, `
      <form id="edit-user-form" class="grid" style="gap:16px">
        <div>
          <label class="field-label">Full Name <span class="req-star">*</span></label>
          <input id="eu-fullname" type="text" class="input" required value="${RBI.esc(u.full_name || '')}" />
        </div>
        <div class="grid grid-2" style="gap:14px">
          <div>
            <label class="field-label">Role</label>
            <select id="eu-role" class="select">
              <option value="staff" ${u.role === 'staff' ? 'selected' : ''}>Barangay Staff</option>
              <option value="health_officer" ${u.role === 'health_officer' ? 'selected' : ''}>Health Officer</option>
              <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Administrator</option>
            </select>
          </div>
          <div>
            <label class="field-label">Account Status</label>
            <select id="eu-status" class="select">
              <option value="active" ${u.status === 'active' ? 'selected' : ''}>Active</option>
              <option value="inactive" ${u.status !== 'active' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
        </div>
        <div>
          <label class="field-label">Reset Password (leave blank to keep current)</label>
          <div class="pw-wrap">
            <input id="eu-password" type="password" class="input" minlength="8" placeholder="Optional new password" />
            <button type="button" class="pw-eye-btn" id="eu-pw-toggle" aria-label="Show password">${RBI_ICONS.eye}</button>
          </div>
        </div>
        <div class="form-footer">
          <button type="button" class="btn btn-secondary" onclick="RBI.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Changes</button>
        </div>
      </form>
    `, { maxWidth: 'md' });

    RBI.bindPwToggle('eu-password', 'eu-pw-toggle');

    document.getElementById('edit-user-form').onsubmit = async (e) => {
      e.preventDefault();
      try {
        await RBI.api('/api/users/' + u.id, {
          method: 'PUT',
          body: {
            full_name: document.getElementById('eu-fullname').value.trim(),
            role: document.getElementById('eu-role').value,
            status: document.getElementById('eu-status').value,
            password: document.getElementById('eu-password').value,
          },
        });
        RBI.notify('Updated account "' + u.username + '".');
        RBI.closeModal();
        await load();
      } catch (err) {
        RBI.notify(err.message || 'Update failed.', 'error');
      }
    };
  }

  function render() {
    const modules = [
      '', 'Authentication', 'Users', 'Inhabitants', 'Households', 'Families',
      'Transfers', 'Community Assistance', 'Health & Vaccination', 'Death Registry', 'Backup & Recovery',
    ];
    root.innerHTML = `
      <div class="grid" style="gap:20px">
        <div class="page-head">
          <div>
            <h2 style="margin:0;font-size:22px;font-weight:700;color:#0d2626">Users, Roles &amp; Audit Logs</h2>
            <p class="page-sub">Manage Barangay Administrator, Staff, and Health Officer credentials with scrypt hashing and full activity auditing.</p>
          </div>
          <button type="button" class="btn btn-primary" id="btn-add-user">${RBI_ICONS.plus} Add User Account</button>
        </div>

        <div class="glass-card" style="padding:20px">
          <div class="grid grid-3" style="gap:20px;font-size:12px">
            <div>
              <div style="font-weight:700;color:#115e59">Administrator</div>
              <p style="margin:4px 0 0;color:#475569;line-height:1.55">Full access across all 13 modules, including User Management, Audit Logs, SQLite Backup/Restore, Barangay Profile, and Health records.</p>
            </div>
            <div>
              <div style="font-weight:700;color:#115e59">Barangay Staff</div>
              <p style="margin:4px 0 0;color:#475569;line-height:1.55">Manages Inhabitants, Households, Families, Transfers, Community Assistance, Death Registry, Reports, and CSV Import/Export. Blocked from Health &amp; Admin controls.</p>
            </div>
            <div>
              <div style="font-weight:700;color:#115e59">Health Officer</div>
              <p style="margin:4px 0 0;color:#475569;line-height:1.55">Authorized to manage protected Vaccination Records, log Death Registry cases, and review resident profiles and demographic reports.</p>
            </div>
          </div>
        </div>

        <div class="table-wrap">
          <div class="card-head">
            <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Registered Accounts (${state.users.length})</h3>
          </div>
          <div style="overflow-x:auto">
            <table class="tbl">
              <thead>
                <tr>
                  <th style="padding-left:20px">Username</th>
                  <th>Full Name</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th class="text-right" style="padding-right:20px">Action</th>
                </tr>
              </thead>
              <tbody>
                ${state.users.map(u => `
                  <tr>
                    <td class="mono" style="padding-left:20px;font-size:12px;font-weight:700;color:#115e59">${RBI.esc(u.username)}</td>
                    <td style="font-weight:600;color:#0d2626">${RBI.esc(u.full_name)}</td>
                    <td style="font-size:12px;color:#334155">${roleLabel(u.role)}</td>
                    <td style="font-size:12px;font-weight:600;color:${u.status === 'active' ? '#047857' : '#be123c'}">${u.status === 'active' ? 'Active' : 'Inactive'}</td>
                    <td class="mono" style="font-size:12px;color:#64748b">${RBI.esc((u.created_at || '').slice(0, 10))}</td>
                    <td class="text-right" style="padding-right:20px">
                      <button type="button" class="btn btn-secondary btn-sm" data-manage-user="${u.id}">
                        <span style="width:14px;height:14px;display:inline-flex">${RBI_ICONS.userCog}</span> Manage
                      </button>
                    </td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <div class="table-wrap">
          <div class="card-head">
            <div class="flex items-center gap-2">
              <span style="width:16px;height:16px;color:#115e59;display:inline-flex">${RBI_ICONS.shield}</span>
              <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Security &amp; Activity Audit Log</h3>
            </div>
            <select id="audit-mod-filter" class="select" style="width:210px">
              ${modules.map(m => `<option value="${RBI.esc(m)}" ${state.moduleFilter === m ? 'selected' : ''}>${m || 'All Modules'}</option>`).join('')}
            </select>
          </div>
          <div style="overflow-x:auto;max-height:384px;overflow-y:auto">
            <table class="tbl">
              <thead>
                <tr>
                  <th style="padding-left:20px">Timestamp</th>
                  <th>User</th>
                  <th>Module</th>
                  <th>Action</th>
                  <th style="padding-right:20px">Details</th>
                </tr>
              </thead>
              <tbody>
                ${state.logs.length === 0 ? `
                  <tr><td colspan="5" class="text-center text-muted" style="padding:28px">No audit entries found.</td></tr>
                ` : state.logs.map(l => `
                  <tr>
                    <td class="mono" style="padding-left:20px;font-size:11.5px;color:#64748b;white-space:nowrap">${RBI.esc(l.created_at || '')}</td>
                    <td class="mono" style="font-size:11.5px;font-weight:600;color:#115e59">${RBI.esc(l.username || '')}</td>
                    <td style="font-size:12px;color:#334155">${RBI.esc(l.module || '')}</td>
                    <td class="mono" style="font-size:11.5px;color:#334155">${RBI.esc(l.action || '')}</td>
                    <td style="padding-right:20px;font-size:12px;color:#475569">${RBI.esc(l.details || '')}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById('btn-add-user').onclick = openCreateModal;
    document.getElementById('audit-mod-filter').onchange = (e) => {
      state.moduleFilter = e.target.value;
      load();
    };
    root.querySelectorAll('[data-manage-user]').forEach(btn => {
      btn.onclick = () => {
        const u = state.users.find(x => String(x.id) === btn.dataset.manageUser);
        if (u) openManageModal(u);
      };
    });
  }

  await load();
};
"""

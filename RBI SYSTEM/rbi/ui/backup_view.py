from __future__ import annotations


def get_backup_view_script() -> str:
    return r"""
RBI.views.backup = async function(root) {
  const isAdmin = RBI.user?.role === 'admin';
  let state = {
    backups: [],
    activeDb: null,
    label: 'scheduled',
    busy: false,
    confirmRestore: null,
  };

  function formatBytes(bytes) {
    const n = Number(bytes || 0);
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
    return (n / (1024 * 1024)).toFixed(2) + ' MB';
  }

  async function load() {
    if (!isAdmin) {
      render();
      return;
    }
    try {
      const res = await RBI.api('/api/backups');
      state.backups = res.backups || [];
      state.activeDb = res.activeDatabase || null;
      render();
    } catch (err) {
      RBI.notify(err.message || 'Failed to load backup list.', 'error');
    }
  }

  async function createSnapshot() {
    state.busy = true;
    render();
    try {
      const res = await RBI.api('/api/backups', { method: 'POST', body: { label: state.label } });
      RBI.notify('Created SQLite3 backup snapshot: ' + res.filename);
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Backup failed.', 'error');
    } finally {
      state.busy = false;
      render();
    }
  }

  async function restoreSnapshot(filename) {
    state.busy = true;
    render();
    try {
      const res = await RBI.api('/api/backups/' + encodeURIComponent(filename) + '/restore', { method: 'POST' });
      RBI.notify('Database restored from ' + filename + '. Pre-restore copy saved as ' + res.safetyBackup + '.');
      state.confirmRestore = null;
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Restore failed.', 'error');
    } finally {
      state.busy = false;
      render();
    }
  }

  async function uploadRestore(file) {
    if (!file) return;
    state.busy = true;
    render();
    try {
      const buf = await file.arrayBuffer();
      const headers = { 'Content-Type': 'application/octet-stream' };
      if (RBI.token) headers['Authorization'] = 'Bearer ' + RBI.token;
      const res = await fetch('/api/backups/upload-restore', {
        method: 'POST',
        headers,
        body: buf,
      });
      const text = await res.text();
      let data = {};
      try { data = text ? JSON.parse(text) : {}; } catch (_) { data = { error: text }; }
      if (!res.ok) throw new Error(data.error || ('Restore failed (' + res.status + ')'));
      RBI.notify('Database restored from ' + file.name + '. Safety copy: ' + data.safetyBackup);
      await load();
    } catch (err) {
      RBI.notify(err.message || 'Upload restore failed.', 'error');
    } finally {
      state.busy = false;
      render();
    }
  }

  function render() {
    root.innerHTML = `
      <div class="grid" style="gap:20px">
        <div>
          <h2 style="margin:0;font-size:21px;font-weight:700;color:#0d2626">Backup, Recovery &amp; Desktop Package</h2>
          <p class="page-sub">Create live SQLite3 snapshots, restore verified backups with automatic pre-restore safety copies, or download the Python/PyCharm <span class="mono">RBI SYSTEM</span> desktop package.</p>
        </div>

        <div class="glass-card" style="padding:22px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px">
          <div class="flex items-start gap-4" style="max-width:680px">
            <div style="width:44px;height:44px;border-radius:12px;background:rgba(15,118,110,0.1);border:1px solid rgba(15,118,110,0.2);display:flex;align-items:center;justify-content:center;color:#115e59;flex-shrink:0">
              <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.package}</span>
            </div>
            <div>
              <h3 style="margin:0;font-size:15.5px;font-weight:700;color:#0d2626">100% Pure Python (<span class="mono">.py</span>) Editable Desktop Package (<span class="mono">RBI SYSTEM/rbi</span>)</h3>
              <p style="margin:6px 0 0;font-size:12px;color:#475569;line-height:1.55">
                Every backend service and UI screen is exported as a clean, editable <span class="mono">.py</span> file
                (<span class="mono">ui/dashboard_view.py</span>, <span class="mono">ui/auth_view.py</span>,
                <span class="mono">ui/inhabitants_view.py</span>, <span class="mono">ui/reports_view.py</span>,
                <span class="mono">python_server.py</span>, <span class="mono">services/*.py</span>,
                <span class="mono">database/db_manager.py</span>) — zero compiled bundles. Extract
                <span class="mono">RBI SYSTEM.zip</span>, open <span class="mono">rbi</span> in
                <strong>PyCharm</strong> or <strong>VS Code</strong>, and run <span class="mono">main.py</span>.
              </p>
            </div>
          </div>
          <button type="button" class="btn btn-primary" id="btn-dl-py-zip">${RBI_ICONS.download} Download Pure Python (.zip)</button>
        </div>

        ${!isAdmin ? `
          <div class="glass-card" style="padding:32px;text-align:center">
            <div style="width:36px;height:36px;border-radius:999px;background:#fffbeb;border:1px solid #fde68a;display:flex;align-items:center;justify-content:center;margin:0 auto 10px;color:#b45309">
              <span style="width:16px;height:16px;display:inline-flex">${RBI_ICONS.lock}</span>
            </div>
            <p style="margin:0;font-size:14px;font-weight:600;color:#0d2626">Database Backup &amp; Restore requires Administrator access.</p>
          </div>
        ` : `
          <div class="glass-card" style="padding:22px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px">
            <div class="flex items-center gap-4">
              <div style="width:44px;height:44px;border-radius:12px;background:rgba(5,150,105,0.1);border:1px solid rgba(5,150,105,0.2);display:flex;align-items:center;justify-content:center;color:#065f46;flex-shrink:0">
                <span style="width:20px;height:20px;display:inline-flex">${RBI_ICONS.database}</span>
              </div>
              <div>
                <div style="font-size:12px;color:#64748b">Active SQLite3 Database</div>
                <div class="mono" style="font-size:15.5px;font-weight:700;color:#0d2626">${RBI.esc(state.activeDb?.filename || 'rbi.db')}</div>
                <div class="mono" style="font-size:11.5px;color:#64748b">
                  ${state.activeDb
                    ? formatBytes(state.activeDb.sizeBytes) + (state.activeDb.updatedAt ? ' · Updated ' + state.activeDb.updatedAt.slice(0, 19).replace('T', ' ') : '')
                    : 'Checking...'}
                </div>
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-3">
              <input id="bk-label" type="text" class="input" style="width:176px" value="${RBI.esc(state.label)}" placeholder="Snapshot label" />
              <button type="button" class="btn btn-primary" id="btn-create-snap" ${state.busy ? 'disabled' : ''}>
                ${RBI_ICONS.database} ${state.busy ? 'Working...' : 'Create Backup Snapshot'}
              </button>
              <label class="btn btn-secondary" style="cursor:pointer">
                ${RBI_ICONS.upload} Restore .db File
                <input type="file" id="bk-upload-input" accept=".db,.sqlite,.sqlite3" class="hidden" />
              </label>
            </div>
          </div>

          <div class="table-wrap">
            <div class="card-head">
              <h3 style="margin:0;font-size:16px;font-weight:700;color:#0d2626">Saved Database Snapshots (${state.backups.length})</h3>
            </div>
            <div style="overflow-x:auto">
              <table class="tbl">
                <thead>
                  <tr>
                    <th style="padding-left:20px">Backup Filename</th>
                    <th class="text-right">Size</th>
                    <th>Created</th>
                    <th class="text-right" style="padding-right:20px">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  ${state.backups.length === 0 ? `
                    <tr><td colspan="4" class="text-center text-muted" style="padding:36px">No snapshots created yet. Click “Create Backup Snapshot” to store a point-in-time SQLite3 backup.</td></tr>
                  ` : state.backups.map(b => `
                    <tr>
                      <td class="mono" style="padding-left:20px;font-size:12px;font-weight:600;color:#0d2626">${RBI.esc(b.filename)}</td>
                      <td class="text-right mono" style="font-size:12px;color:#475569">${formatBytes(b.sizeBytes)}</td>
                      <td class="mono" style="font-size:12px;color:#64748b">${RBI.esc((b.createdAt || '').slice(0, 19).replace('T', ' '))}</td>
                      <td class="text-right" style="padding-right:20px;white-space:nowrap">
                        <div style="display:inline-flex;align-items:center;gap:8px">
                          <button type="button" class="btn btn-secondary btn-sm" data-dl-bk="${RBI.esc(b.filename)}">
                            ${RBI_ICONS.download} Download
                          </button>
                          ${state.confirmRestore === b.filename ? `
                            <button type="button" class="btn btn-danger btn-sm" data-confirm-restore="${RBI.esc(b.filename)}" ${state.busy ? 'disabled' : ''}>Confirm Restore</button>
                            <button type="button" class="btn btn-secondary btn-sm" id="btn-cancel-restore">Cancel</button>
                          ` : `
                            <button type="button" class="btn btn-secondary btn-sm" style="color:#92400e" data-ask-restore="${RBI.esc(b.filename)}">
                              ${RBI_ICONS.rotateCcw} Restore
                            </button>
                          `}
                        </div>
                      </td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          </div>
        `}
      </div>
    `;

    document.getElementById('btn-dl-py-zip').onclick = async () => {
      try {
        await RBI.download('/api/desktop-package/download', 'RBI SYSTEM.zip');
        RBI.notify('Downloaded Pure Python Editable Package (RBI SYSTEM.zip).');
      } catch (err) {
        RBI.notify(err.message || 'Could not download desktop package.', 'error');
      }
    };

    const lblInput = document.getElementById('bk-label');
    if (lblInput) lblInput.oninput = (e) => { state.label = e.target.value; };

    const createBtn = document.getElementById('btn-create-snap');
    if (createBtn) createBtn.onclick = createSnapshot;

    const upInput = document.getElementById('bk-upload-input');
    if (upInput) {
      upInput.onchange = (e) => {
        const f = e.target.files?.[0];
        if (f) uploadRestore(f);
        e.target.value = '';
      };
    }

    root.querySelectorAll('[data-dl-bk]').forEach(btn => {
      btn.onclick = async () => {
        const fn = btn.dataset.dlBk;
        try {
          await RBI.download('/api/backups/' + encodeURIComponent(fn) + '/download', fn);
        } catch (err) {
          RBI.notify(err.message || 'Download failed.', 'error');
        }
      };
    });

    root.querySelectorAll('[data-ask-restore]').forEach(btn => {
      btn.onclick = () => {
        state.confirmRestore = btn.dataset.askRestore;
        render();
      };
    });

    root.querySelectorAll('[data-confirm-restore]').forEach(btn => {
      btn.onclick = () => restoreSnapshot(btn.dataset.confirmRestore);
    });

    const cancelRest = document.getElementById('btn-cancel-restore');
    if (cancelRest) {
      cancelRest.onclick = () => {
        state.confirmRestore = null;
        render();
      };
    }
  }

  await load();
};
"""

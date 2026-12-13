from __future__ import annotations


def get_auth_view_script() -> str:
    return r"""
RBI.views.auth = function(root) {
  let mode = RBI.status?.needsSetup ? 'signup' : 'login';
  let errorMsg = '';
  let infoMsg = '';
  let savedUser = RBI.status?.needsSetup ? 'admin' : '';

  const EYE_SHOW = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>';
  const EYE_HIDE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" y1="2" x2="22" y2="22"/></svg>';

  function pwInput(name, placeholder, autocomplete, minLen = '') {
    const minAttr = minLen ? `minlength="${minLen}"` : '';
    return `
      <div style="position:relative">
        <input name="${name}" type="password" class="input" style="padding-right:36px" required ${minAttr} placeholder="${placeholder}" autocomplete="${autocomplete}" />
        <button type="button" class="pw-eye-btn" aria-label="Show password" style="position:absolute;right:8px;top:50%;transform:translateY(-50%);background:none;border:none;padding:4px;color:#64748b;cursor:pointer;display:inline-flex;align-items:center">${EYE_SHOW}</button>
      </div>
    `;
  }

  function bindEyeToggles() {
    root.querySelectorAll('.pw-eye-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const input = btn.previousElementSibling;
        if (!input) return;
        const showing = input.type === 'text';
        input.type = showing ? 'password' : 'text';
        btn.innerHTML = showing ? EYE_SHOW : EYE_HIDE;
        btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
      });
    });
  }

  function render() {
    const brgy = RBI.status?.barangay || {
      barangay_name: 'Barangay Bayan',
      municipality_city: 'Municipality of Marihatag',
      province: 'Province of Surigao del Sur',
    };
    const needsSetup = Boolean(RBI.status?.needsSetup);

    let rightHtml = '';
    if (mode === 'signup') {
      rightHtml = `
        <div style="font-size:12px;font-weight:600;color:#115e59;margin-bottom:8px">${needsSetup ? 'First-Run Administrator Setup' : 'Create Personnel Account'}</div>
        <h3 style="margin:0 0 8px;font-size:24px;font-weight:700">${needsSetup ? 'Claim Administrator Account' : 'Sign Up for RBI System'}</h3>
        <p style="margin:0 0 20px;font-size:13.5px;color:#475569;line-height:1.5">
          ${needsSetup
            ? 'Create the initial Barangay Administrator account to begin managing resident and household records.'
            : 'Register a Barangay Staff account. Administrators can upgrade roles under Settings.'}
        </p>
        <form id="auth-form" class="grid" style="gap:13px">
          <div>
            <label class="field-label">${needsSetup ? 'Administrator Username' : 'Username'} <span style="color:#e11d48">*</span></label>
            <input name="username" class="input" required value="${RBI.esc(savedUser)}" placeholder="${needsSetup ? 'e.g. admin' : 'e.g. jdelacruz'}" autocomplete="username" />
          </div>
          <div>
            <label class="field-label">Full Name <span style="color:#e11d48">*</span></label>
            <input name="full_name" class="input" required value="${needsSetup ? 'Barangay Administrator' : ''}" placeholder="e.g. Gabrelita S. Comiling" />
          </div>
          <div class="grid grid-2" style="gap:12px">
            <div>
              <label class="field-label">Password (min. 8) <span style="color:#e11d48">*</span></label>
              ${pwInput('password', 'Min. 8 chars', 'new-password', '8')}
            </div>
            <div>
              <label class="field-label">Confirm Password <span style="color:#e11d48">*</span></label>
              ${pwInput('confirm_password', 'Re-enter', 'new-password', '8')}
            </div>
          </div>
          ${errorMsg ? `<div style="padding:10px 12px;border-radius:10px;background:#fff1f2;border:1px solid #fecdd3;color:#be123c;font-size:12px;font-weight:500">${RBI.esc(errorMsg)}</div>` : ''}
          <button type="submit" class="btn btn-primary" style="width:100%;padding:10px 16px">${needsSetup ? 'Create Administrator & Enter RBI' : 'Sign Up & Enter RBI'}</button>
        </form>
        ${!needsSetup ? `
          <div style="margin-top:20px;padding-top:16px;border-top:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between;font-size:12px;color:#475569">
            <span>Already have an account?</span>
            <button type="button" id="btn-to-login" style="background:none;border:none;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit;font-size:12px">← Back to Sign In</button>
          </div>
        ` : ''}
      `;
    } else if (mode === 'forgot') {
      rightHtml = `
        <div style="font-size:12px;font-weight:600;color:#115e59;margin-bottom:8px">Account Recovery</div>
        <h3 style="margin:0 0 8px;font-size:24px;font-weight:700">Forgot Password</h3>
        <p style="margin:0 0 20px;font-size:13.5px;color:#475569;line-height:1.5">
          Enter your username and administrator verification password to set a new password.
        </p>
        <form id="auth-form" class="grid" style="gap:13px">
          <div>
            <label class="field-label">Username <span style="color:#e11d48">*</span></label>
            <input name="username" class="input" required value="${RBI.esc(savedUser)}" placeholder="Enter your username" autocomplete="username" />
          </div>
          <div>
            <label class="field-label">Administrator Password <span style="color:#e11d48">*</span></label>
            ${pwInput('admin_password', 'Verified by Barangay Administrator', 'off')}
          </div>
          <div class="grid grid-2" style="gap:12px">
            <div>
              <label class="field-label">New Password <span style="color:#e11d48">*</span></label>
              ${pwInput('new_password', 'Min. 8 chars', 'new-password', '8')}
            </div>
            <div>
              <label class="field-label">Confirm Password <span style="color:#e11d48">*</span></label>
              ${pwInput('confirm_password', 'Re-enter', 'new-password', '8')}
            </div>
          </div>
          ${errorMsg ? `<div style="padding:10px 12px;border-radius:10px;background:#fff1f2;border:1px solid #fecdd3;color:#be123c;font-size:12px;font-weight:500">${RBI.esc(errorMsg)}</div>` : ''}
          <button type="submit" class="btn btn-primary" style="width:100%;padding:10px 16px">Reset Password</button>
        </form>
        <div style="margin-top:20px;padding-top:16px;border-top:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between;font-size:12px">
          <button type="button" id="btn-to-login" style="background:none;border:none;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit;font-size:12px">← Back to Sign In</button>
          <button type="button" id="btn-to-signup" style="background:none;border:none;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit;font-size:12px">Back to Sign Up</button>
        </div>
      `;
    } else {
      rightHtml = `
        <div style="font-size:12px;font-weight:600;color:#115e59;margin-bottom:8px">Authorized Personnel Only</div>
        <h3 style="margin:0 0 8px;font-size:24px;font-weight:700">Sign in to RBI System</h3>
        <p style="margin:0 0 22px;font-size:13.5px;color:#475569">
          Enter your barangay account credentials to access resident and household records.
        </p>
        ${infoMsg ? `<div style="padding:10px 12px;margin-bottom:14px;border-radius:10px;background:#ecfdf5;border:1px solid #a7f3d0;color:#065f46;font-size:12px;font-weight:500">${RBI.esc(infoMsg)}</div>` : ''}
        <form id="auth-form" class="grid" style="gap:14px">
          <div>
            <label class="field-label">Username <span style="color:#e11d48">*</span></label>
            <input name="username" class="input" required value="${RBI.esc(savedUser)}" placeholder="Enter username" autocomplete="username" />
          </div>
          <div>
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
              <label style="font-size:12px;font-weight:500;color:#334155">Password <span style="color:#e11d48">*</span></label>
              <button type="button" id="btn-forgot" style="background:none;border:none;font-size:12px;font-weight:600;color:#115e59;cursor:pointer;padding:0;font-family:inherit">Forgot password?</button>
            </div>
            ${pwInput('password', 'Enter password', 'current-password')}
          </div>
          ${errorMsg ? `<div style="padding:10px 12px;border-radius:10px;background:#fff1f2;border:1px solid #fecdd3;color:#be123c;font-size:12px;font-weight:500">${RBI.esc(errorMsg)}</div>` : ''}
          <button type="submit" class="btn btn-primary" style="width:100%;padding:10px 16px">Sign In</button>
        </form>
        <div style="margin-top:20px;padding-top:16px;border-top:1px solid rgba(19,78,74,0.1);display:flex;align-items:center;justify-content:space-between;font-size:12px;color:#475569">
          <span>Need a staff account?</span>
          <button type="button" id="btn-to-signup" style="background:none;border:none;font-weight:600;color:#115e59;cursor:pointer;font-family:inherit;font-size:12px">← Back to Sign Up</button>
        </div>
      `;
    }

    root.innerHTML = `
      <div class="auth-wrap">
        <div class="glass-surface auth-split">
          <div class="glass-teal-panel auth-left" style="justify-content:center">
            <div>
              <div style="display:flex;align-items:center;gap:16px;margin-bottom:32px">
                <img src="/assets/barangay_seal.jpg" alt="${RBI.esc(brgy.barangay_name)} Seal" style="width:64px;height:64px;object-fit:contain;border-radius:50%;filter:drop-shadow(0 4px 14px rgba(0,0,0,0.28))" />
                <div>
                  <div style="font-size:12px;color:#ccfbf1;font-weight:500">Republic of the Philippines</div>
                  <h1 style="margin:2px 0;font-size:20px;font-weight:700;color:#ffffff">${RBI.esc(brgy.barangay_name)}</h1>
                  <div style="font-size:12px;color:rgba(204,251,241,0.9)">${RBI.esc(brgy.municipality_city)}, ${RBI.esc(brgy.province)}</div>
                </div>
              </div>
              <h2 style="margin:0 0 14px;font-size:30px;font-weight:700;line-height:1.18;color:#ffffff">Records of Barangay Inhabitants</h2>
              <p style="margin:0;font-size:14px;color:rgba(240,253,250,0.9);line-height:1.65;max-width:410px">
                Centralized household record updating, multi-family registry, community assistance tracking, protected health vaccination records, and official RBI Forms A, B, and C.
              </p>
            </div>
          </div>

          <div class="auth-right">
            <div style="max-width:360px;width:100%;margin:0 auto">${rightHtml}</div>
          </div>
        </div>
      </div>
    `;

    bindEyeToggles();

    document.getElementById('btn-forgot')?.addEventListener('click', () => {
      savedUser = document.querySelector('#auth-form input[name="username"]')?.value || savedUser;
      mode = 'forgot'; errorMsg = ''; infoMsg = ''; render();
    });
    document.getElementById('btn-to-signup')?.addEventListener('click', () => {
      mode = 'signup'; errorMsg = ''; infoMsg = ''; render();
    });
    document.getElementById('btn-to-login')?.addEventListener('click', () => {
      mode = 'login'; errorMsg = ''; infoMsg = ''; render();
    });

    document.getElementById('auth-form')?.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      errorMsg = '';
      infoMsg = '';
      const data = Object.fromEntries(new FormData(ev.target).entries());
      savedUser = data.username || '';
      try {
        if (mode === 'login') {
          const res = await RBI.api('/api/auth/login', { method: 'POST', body: data });
          RBI.setSession(res.token, res.user);
        } else if (mode === 'signup') {
          if (data.password !== data.confirm_password) {
            errorMsg = 'Passwords do not match.';
            render();
            return;
          }
          const endpoint = needsSetup ? '/api/auth/bootstrap' : '/api/auth/register';
          const res = await RBI.api(endpoint, { method: 'POST', body: data });
          RBI.setSession(res.token, res.user);
        } else {
          if (data.new_password !== data.confirm_password) {
            errorMsg = 'New passwords do not match.';
            render();
            return;
          }
          const res = await RBI.api('/api/auth/forgot-password', { method: 'POST', body: data });
          mode = 'login';
          infoMsg = res.message || 'Password reset successfully. You can now sign in.';
          render();
        }
      } catch (e) {
        errorMsg = e.message;
        render();
      }
    });
  }

  render();
};
"""
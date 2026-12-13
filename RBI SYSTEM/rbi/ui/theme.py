from __future__ import annotations

THEME_TOKENS = {
    "font_display": "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
    "font_sans": "'Public Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
    "font_mono": "'JetBrains Mono', ui-monospace, SFMono-Regular, Consolas, monospace",
    "bg_color": "#d6eceb",
    "ink_primary": "#0b2424",
    "ink_heading": "#0d2626",
    "ink_secondary": "#334155",
    "ink_muted": "#64748b",
    "accent": "#0f766e",
    "accent_light": "#0d9488",
    "female_rose": "#e11d48",
    "emerald": "#10b981",
}


def get_theme_css() -> str:
    t = THEME_TOKENS
    return f"""
:root {{
  --font-display: {t["font_display"]};
  --font-sans: {t["font_sans"]};
  --font-mono: {t["font_mono"]};
  --ink-primary: {t["ink_primary"]};
  --ink-heading: {t["ink_heading"]};
  --ink-secondary: {t["ink_secondary"]};
  --ink-muted: {t["ink_muted"]};
  --accent: {t["accent"]};
  --accent-light: {t["accent_light"]};
  --female-rose: {t["female_rose"]};
  --emerald: {t["emerald"]};
}}

* {{ box-sizing: border-box; }}

html, body {{
  margin: 0;
  padding: 0;
  min-height: 100%;
  font-family: var(--font-sans);
  background-color: {t["bg_color"]};
  background-image:
    radial-gradient(ellipse 64% 56% at 6% 8%, rgba(13, 148, 136, 0.34) 0%, rgba(20, 184, 166, 0.14) 38%, transparent 64%),
    radial-gradient(ellipse 58% 52% at 94% 6%, rgba(14, 165, 233, 0.28) 0%, rgba(56, 189, 248, 0.12) 40%, transparent 62%),
    radial-gradient(ellipse 62% 58% at 84% 90%, rgba(16, 185, 129, 0.30) 0%, rgba(52, 211, 153, 0.12) 42%, transparent 66%),
    radial-gradient(ellipse 52% 48% at 14% 88%, rgba(6, 182, 212, 0.26) 0%, transparent 60%),
    radial-gradient(circle at 50% 42%, rgba(255, 255, 255, 0.72) 0%, transparent 58%),
    linear-gradient(135deg, #d8efee 0%, #ebf7f7 46%, #d2e9ee 100%);
  background-attachment: fixed;
  color: var(--ink-primary);
  -webkit-font-smoothing: antialiased;
}}

h1, h2, h3, h4 {{
  font-family: var(--font-display);
  text-wrap: balance;
  color: var(--ink-heading);
}}

.hidden {{ display: none !important; }}
.tabular-nums {{ font-variant-numeric: tabular-nums; }}
.mono {{ font-family: var(--font-mono); font-variant-numeric: tabular-nums; }}
.muted, .text-muted {{ color: var(--ink-muted); font-size: 12.5px; }}
svg {{ display: block; flex-shrink: 0; }}
span > svg {{ width: 100%; height: 100%; }}

.glass-surface, .glass-card, .glass-panel {{
  background: linear-gradient(
    142deg,
    rgba(255, 255, 255, 0.64) 0%,
    rgba(248, 254, 253, 0.42) 48%,
    rgba(232, 249, 248, 0.54) 100%
  );
  backdrop-filter: blur(28px) saturate(210%);
  -webkit-backdrop-filter: blur(28px) saturate(210%);
  border: 1px solid rgba(255, 255, 255, 0.84);
  border-radius: 16px;
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 0.96),
    inset 1px 0 0 rgba(255, 255, 255, 0.62),
    inset 0 -1px 0 rgba(13, 148, 136, 0.14),
    0 14px 38px -10px rgba(10, 62, 60, 0.12),
    0 2px 8px rgba(10, 62, 60, 0.05);
}}

.glass-card {{
  padding: 20px;
}}

.glass-interactive {{
  transition: transform 200ms cubic-bezier(0.16, 1, 0.3, 1),
    box-shadow 200ms cubic-bezier(0.16, 1, 0.3, 1),
    background 200ms ease,
    border-color 200ms ease;
}}

.glass-interactive:hover {{
  transform: translateY(-2px);
  background: linear-gradient(
    142deg,
    rgba(255, 255, 255, 0.80) 0%,
    rgba(246, 253, 253, 0.58) 52%,
    rgba(236, 251, 250, 0.68) 100%
  );
  border-color: rgba(255, 255, 255, 0.96);
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 1),
    inset 1px 0 0 rgba(255, 255, 255, 0.78),
    inset 0 -1px 0 rgba(13, 148, 136, 0.18),
    0 20px 42px -10px rgba(10, 74, 70, 0.16),
    0 4px 12px rgba(10, 62, 60, 0.06);
}}

.glass-teal-panel {{
  background:
    radial-gradient(circle at 14% 12%, rgba(94, 234, 212, 0.28) 0%, transparent 48%),
    radial-gradient(circle at 88% 84%, rgba(52, 211, 153, 0.22) 0%, transparent 52%),
    linear-gradient(
      145deg,
      rgba(13, 94, 88, 0.86) 0%,
      rgba(15, 118, 110, 0.80) 52%,
      rgba(6, 95, 70, 0.84) 100%
    );
  backdrop-filter: blur(26px) saturate(190%);
  -webkit-backdrop-filter: blur(26px) saturate(190%);
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 0.34),
    inset 0 -1px 0 rgba(6, 78, 59, 0.35);
}}

.glass-inset {{
  background: linear-gradient(145deg, rgba(255, 255, 255, 0.52) 0%, rgba(240, 251, 250, 0.34) 100%);
  backdrop-filter: blur(18px) saturate(180%);
  -webkit-backdrop-filter: blur(18px) saturate(180%);
  border: 1px solid rgba(255, 255, 255, 0.78);
  border-radius: 12px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.88),
    inset 0 -1px 0 rgba(13, 148, 136, 0.08),
    0 2px 10px rgba(10, 62, 60, 0.04);
}}

.glass-modal {{
  background: linear-gradient(
    150deg,
    rgba(255, 255, 255, 0.88) 0%,
    rgba(244, 253, 252, 0.80) 55%,
    rgba(235, 250, 249, 0.86) 100%
  );
  backdrop-filter: blur(32px) saturate(210%);
  -webkit-backdrop-filter: blur(32px) saturate(210%);
  border: 1px solid rgba(255, 255, 255, 0.92);
  border-radius: 14px;
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 1),
    inset 0 -1px 0 rgba(13, 148, 136, 0.14),
    0 28px 68px -12px rgba(10, 48, 46, 0.24),
    0 8px 22px rgba(10, 48, 46, 0.08);
}}

.app-shell {{
  display: flex;
  min-height: 100vh;
}}

.sidebar {{
  width: 256px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  height: 100vh;
  position: sticky;
  top: 0;
  z-index: 40;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.68) 0%,
    rgba(238, 251, 250, 0.48) 60%,
    rgba(232, 248, 249, 0.56) 100%
  );
  backdrop-filter: blur(30px) saturate(215%);
  -webkit-backdrop-filter: blur(30px) saturate(215%);
  border-right: 1px solid rgba(255, 255, 255, 0.84);
  box-shadow:
    inset -1px 0 0 rgba(13, 148, 136, 0.12),
    inset 1px 0 0 rgba(255, 255, 255, 0.72),
    8px 0 32px rgba(10, 62, 60, 0.06);
}}

.brand-box {{
  display: flex;
  align-items: center;
  gap: 12px;
  height: 68px;
  padding: 0 20px;
  border-bottom: 1px solid rgba(19, 78, 74, 0.1);
  flex-shrink: 0;
}}

.brand-seal {{
  width: 40px;
  height: 40px;
  object-fit: contain;
  border-radius: 50%;
  filter: drop-shadow(0 2px 6px rgba(13, 62, 60, 0.18));
  flex-shrink: 0;
}}

.brand-title {{
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-heading);
  line-height: 1.2;
}}

.brand-sub {{
  font-size: 11px;
  color: #475569;
  margin-top: 1px;
}}

.sidebar-nav {{
  flex: 1;
  overflow-y: auto;
  padding: 16px 12px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}}

.nav-group-label {{
  font-size: 11px;
  font-weight: 600;
  color: #64748b;
  padding: 0 12px 6px;
}}

.nav-list {{
  display: flex;
  flex-direction: column;
  gap: 2px;
}}

.nav-btn {{
  width: 100%;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  color: #334155;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  white-space: nowrap;
  transition: all 160ms ease;
}}

.nav-btn svg {{
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  color: rgba(17, 94, 89, 0.78);
}}

.nav-btn:hover {{
  background: rgba(255, 255, 255, 0.55);
  color: var(--ink-heading);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
}}

.nav-btn.active {{
  background: linear-gradient(135deg, rgba(13, 148, 136, 0.92) 0%, rgba(15, 118, 110, 0.94) 100%);
  border: 1px solid rgba(255, 255, 255, 0.32);
  color: #ffffff;
  font-weight: 500;
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 0.42),
    inset 0 -1px 0 rgba(10, 62, 60, 0.25),
    0 8px 20px -4px rgba(13, 118, 110, 0.34);
}}

.nav-btn.active svg {{
  color: #ffffff;
}}

.sidebar-account {{
  padding: 12px;
  border-top: 1px solid rgba(19, 78, 74, 0.1);
  position: relative;
  flex-shrink: 0;
}}

.account-trigger {{
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.78);
  background: rgba(255, 255, 255, 0.52);
  cursor: pointer;
  text-align: left;
  transition: all 150ms ease;
}}

.account-trigger:hover {{
  background: rgba(255, 255, 255, 0.85);
  border-color: rgba(15, 118, 110, 0.25);
}}

.avatar-badge {{
  width: 32px;
  height: 32px;
  border-radius: 999px;
  background: linear-gradient(135deg, #0d9488, #059669);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

.account-popover {{
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: calc(100% + 4px);
  padding: 6px;
  z-index: 60;
}}

.pop-item {{
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border: none;
  border-radius: 8px;
  background: transparent;
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-heading);
  cursor: pointer;
  text-align: left;
}}

.pop-item:hover {{ background: rgba(15, 118, 110, 0.1); }}
.pop-item.danger {{ color: #be123c; }}
.pop-item.danger:hover {{ background: #fff1f2; }}

.main-area {{
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}}

.topbar {{
  position: sticky;
  top: 0;
  z-index: 25;
  height: 68px;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  flex-shrink: 0;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.66) 0%, rgba(242, 252, 251, 0.46) 100%);
  backdrop-filter: blur(28px) saturate(210%);
  -webkit-backdrop-filter: blur(28px) saturate(210%);
  border-bottom: 1px solid rgba(255, 255, 255, 0.82);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    inset 0 -1px 0 rgba(13, 148, 136, 0.12),
    0 6px 24px rgba(10, 62, 60, 0.06);
}}

.search-wrap {{
  position: relative;
  flex: 1;
  max-width: 460px;
}}

.search-input {{
  width: 100%;
  padding: 8px 14px 8px 36px;
  font-family: inherit;
  font-size: 13px;
  color: var(--ink-primary);
  background: rgba(255, 255, 255, 0.62);
  border: 1px solid rgba(255, 255, 255, 0.85);
  border-radius: 12px;
  box-shadow: inset 0 1px 2px rgba(13, 62, 60, 0.06), 0 1px 0 rgba(255, 255, 255, 0.75);
  outline: none;
  transition: all 160ms ease;
}}

.search-input:focus {{
  background: rgba(255, 255, 255, 0.92);
  border-color: rgba(15, 118, 110, 0.55);
  box-shadow: 0 0 0 3px rgba(20, 184, 166, 0.2);
}}

.search-dropdown {{
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  padding: 8px;
  max-height: 360px;
  overflow-y: auto;
  z-index: 60;
}}

.profile-circle-btn {{
  width: 36px;
  height: 36px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.9);
  background: rgba(255, 255, 255, 0.76);
  color: #134e4a;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95), 0 2px 10px rgba(15, 118, 110, 0.1);
  cursor: pointer;
  transition: all 150ms ease;
}}

.profile-circle-btn:hover {{ background: #ffffff; }}
.profile-circle-btn.active {{
  background: linear-gradient(180deg, #0d9488, #0f766e);
  color: #ffffff;
  border-color: rgba(255, 255, 255, 0.35);
}}

.page-body {{
  padding: 24px 32px 44px;
  max-width: 1440px;
  width: 100%;
  margin: 0 auto;
}}

.page-head {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}}

.page-title {{
  margin: 0;
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink-heading);
  line-height: 1.25;
}}

.page-sub {{
  margin: 3px 0 0;
  font-size: 13px;
  color: #475569;
  line-height: 1.45;
}}

.btn {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 8px 15px;
  border-radius: 12px;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 500;
  line-height: 1.25;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  align-self: center;
  transition: all 160ms ease;
  text-decoration: none;
}}

.btn svg {{
  width: 15px;
  height: 15px;
  flex-shrink: 0;
}}

.btn-primary {{
  color: #ffffff;
  background: linear-gradient(180deg, rgba(20, 184, 166, 0.95) 0%, rgba(15, 118, 110, 0.95) 100%);
  border: 1px solid rgba(255, 255, 255, 0.30);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.42), 0 6px 18px -3px rgba(13, 118, 110, 0.34);
}}

.btn-primary:hover {{
  background: linear-gradient(180deg, #14b8a6 0%, #115e59 100%);
}}

.btn-secondary {{
  color: #042f2e;
  background: rgba(255, 255, 255, 0.56);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.86);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.96), 0 4px 14px rgba(13, 74, 70, 0.09);
}}

.btn-secondary:hover {{
  background: rgba(255, 255, 255, 0.88);
}}

.btn-danger {{
  background: #fff1f2;
  color: #be123c;
  border: 1px solid #fecdd3;
}}

.btn-danger:hover {{ background: #ffe4e6; }}

.btn-sm {{
  padding: 6px 12px;
  font-size: 12px;
  border-radius: 10px;
}}

.btn-sm svg {{
  width: 14px;
  height: 14px;
}}

.input, .select, .textarea {{
  width: 100%;
  padding: 8px 12px;
  font-family: inherit;
  font-size: 13.5px;
  color: #0b2424;
  background: rgba(255, 255, 255, 0.58);
  backdrop-filter: blur(18px);
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 12px;
  box-shadow: inset 0 1px 2px rgba(13, 62, 60, 0.06), 0 1px 0 rgba(255, 255, 255, 0.72);
  outline: none;
  transition: all 150ms ease;
}}

.input:focus, .select:focus, .textarea:focus {{
  background: rgba(255, 255, 255, 0.92);
  border-color: rgba(13, 148, 136, 0.65);
  box-shadow: 0 0 0 3px rgba(20, 184, 166, 0.22);
}}

.field-label {{
  display: block;
  font-size: 12px;
  font-weight: 500;
  color: #334155;
  margin-bottom: 6px;
}}

.grid {{ display: grid; gap: 16px; }}
.grid-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
.grid-3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
.grid-4 {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
.grid-6 {{ grid-template-columns: repeat(6, minmax(0, 1fr)); }}
.grid-12 {{ grid-template-columns: repeat(12, minmax(0, 1fr)); }}
.col-span-5 {{ grid-column: span 5 / span 5; }}
.col-span-6 {{ grid-column: span 6 / span 6; }}
.col-span-7 {{ grid-column: span 7 / span 7; }}
.items-end {{ align-items: end; }}

.kpi-card {{
  padding: 20px;
  text-align: left;
  cursor: pointer;
  width: 100%;
  font-family: inherit;
}}

.kpi-value {{
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 30px;
  font-weight: 700;
  color: var(--ink-heading);
  margin-top: 8px;
  line-height: 1.1;
}}

.kpi-label {{
  font-size: 12px;
  font-weight: 500;
  color: #475569;
}}

.sector-strip {{
  padding: 16px 24px;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 16px;
}}

.sector-cell {{
  padding-left: 16px;
  border-left: 1px solid rgba(19, 78, 74, 0.1);
}}

.sector-cell:first-child {{
  padding-left: 0;
  border-left: none;
}}

.table-wrap {{
  width: 100%;
  overflow-x: auto;
  border-radius: 16px;
  background: linear-gradient(142deg, rgba(255, 255, 255, 0.64) 0%, rgba(248, 254, 253, 0.44) 50%, rgba(232, 249, 248, 0.56) 100%);
  backdrop-filter: blur(24px) saturate(200%);
  border: 1px solid rgba(255, 255, 255, 0.84);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.94), 0 12px 32px -10px rgba(10, 62, 60, 0.10);
}}

table.data-table, table.tbl {{
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}}

table.data-table th, table.tbl th {{
  text-align: left;
  padding: 11px 16px;
  font-size: 12px;
  font-weight: 500;
  color: #64748b;
  background: rgba(255, 255, 255, 0.38);
  border-bottom: 1px solid rgba(19, 78, 74, 0.1);
  white-space: nowrap;
}}

table.data-table td, table.tbl td {{
  padding: 10px 16px;
  border-bottom: 1px solid rgba(19, 78, 74, 0.08);
  vertical-align: middle;
}}

table.data-table th.text-right, table.tbl th.text-right,
table.data-table td.text-right, table.tbl td.text-right {{
  text-align: right;
}}

table.data-table tbody tr:last-child td, table.tbl tbody tr:last-child td {{ border-bottom: none; }}
table.data-table tbody tr:hover, table.tbl tbody tr:hover {{ background: rgba(255, 255, 255, 0.46); }}

.badge {{
  display: inline-block;
  font-size: 12px;
  font-weight: 600;
}}

.badge-teal {{ color: #0f766e; }}
.badge-blue {{ color: #1d4ed8; }}
.badge-amber {{ color: #b45309; }}
.badge-red {{ color: #be123c; }}
.badge-slate {{ color: #475569; }}

.modal-backdrop {{
  position: fixed;
  inset: 0;
  background: rgba(4, 47, 46, 0.36);
  backdrop-filter: blur(5px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 100;
  overflow-y: auto;
}}

.modal-box {{
  width: 100%;
  max-width: 680px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 0;
  margin: auto;
}}

.modal-box.modal-md {{ max-width: 460px; }}
.modal-box.modal-lg {{ max-width: 560px; }}
.modal-box.modal-xl {{ max-width: 680px; }}
.modal-box.modal-2xl {{ max-width: 780px; }}
.modal-box.modal-3xl {{ max-width: 920px; }}
.modal-box.maximized {{
  max-width: none;
  height: calc(100vh - 32px);
  max-height: none;
}}

.modal-head {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 24px;
  border-bottom: 1px solid rgba(19, 78, 74, 0.1);
  flex-shrink: 0;
}}

.modal-body-pad {{
  padding: 22px 24px 24px;
  overflow-y: auto;
  flex: 1;
}}

.modal-icon-btn {{
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #64748b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 150ms ease;
}}

.modal-icon-btn:hover {{
  background: rgba(19, 78, 74, 0.08);
  color: #0d2626;
}}

.modal-icon-btn svg {{ width: 16px; height: 16px; }}

.req-star {{ color: #e11d48; margin-left: 2px; }}

.form-section-box {{
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(4, 47, 46, 0.03);
  border: 1px solid rgba(19, 78, 74, 0.1);
}}

.form-divider {{
  padding-top: 16px;
  border-top: 1px solid rgba(19, 78, 74, 0.1);
}}

.form-footer {{
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding-top: 16px;
  border-top: 1px solid rgba(19, 78, 74, 0.1);
}}

.check-label {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  color: #334155;
  cursor: pointer;
}}

.check-label input {{
  accent-color: #0f766e;
  width: 15px;
  height: 15px;
  cursor: pointer;
}}

.search-field-wrap {{
  position: relative;
  width: 100%;
}}

.search-field-wrap svg {{
  position: absolute;
  left: 11px;
  top: 50%;
  transform: translateY(-50%);
  width: 15px;
  height: 15px;
  color: #94a3b8;
  pointer-events: none;
}}

.search-field-wrap .input {{
  padding-left: 34px;
}}

.icon-action-btn {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 9px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #475569;
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 140ms ease;
}}

.icon-action-btn:hover {{
  background: rgba(19, 78, 74, 0.07);
  color: #0f766e;
}}

.icon-action-btn.teal {{ color: #134e4a; }}
.icon-action-btn.danger:hover {{ background: #fff1f2; color: #be123c; }}
.icon-action-btn.amber {{ color: #b45309; }}
.icon-action-btn.amber:hover {{ background: #fffbeb; }}
.icon-action-btn svg {{ width: 15px; height: 15px; }}

.seg-bar {{
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 14px;
  background: rgba(4, 47, 46, 0.05);
  border: 1px solid rgba(19, 78, 74, 0.1);
}}

.seg-btn {{
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 13px;
  border-radius: 10px;
  border: none;
  background: transparent;
  color: #475569;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: all 150ms ease;
}}

.seg-btn:hover {{ color: #0d2626; background: rgba(255, 255, 255, 0.6); }}
.seg-btn.active {{
  background: #ffffff;
  color: #042f2e;
  box-shadow: 0 1px 4px rgba(10, 62, 60, 0.1);
}}

.seg-btn.teal-active {{
  background: linear-gradient(180deg, #0d9488, #0f766e);
  color: #ffffff;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28), 0 4px 12px rgba(15, 118, 110, 0.22);
}}

.seg-btn svg {{ width: 14px; height: 14px; }}

.btn-ghost-white {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 12px;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: #ffffff;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.32);
  backdrop-filter: blur(10px);
  cursor: pointer;
  transition: background 150ms ease;
}}

.btn-ghost-white:hover {{ background: rgba(255, 255, 255, 0.26); }}
.btn-ghost-white svg {{ width: 14px; height: 14px; }}

.card-head {{
  padding: 16px 22px;
  border-bottom: 1px solid rgba(19, 78, 74, 0.1);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}}

.detail-list {{
  border: 1px solid rgba(19, 78, 74, 0.1);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.54);
  overflow: hidden;
}}

.detail-list-row {{
  padding: 10px 16px;
  border-bottom: 1px solid rgba(19, 78, 74, 0.08);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 12.5px;
}}

.detail-list-row:last-child {{ border-bottom: none; }}

.mission-card {{
  border-radius: 14px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.78), rgba(240, 253, 250, 0.50), rgba(207, 250, 254, 0.42));
  border: 1px solid rgba(255, 255, 255, 0.88);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.96), 0 10px 24px -10px rgba(13, 118, 110, 0.14);
}}

.vision-card {{
  border-radius: 14px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.78), rgba(236, 253, 245, 0.50), rgba(204, 251, 241, 0.42));
  border: 1px solid rgba(255, 255, 255, 0.88);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.96), 0 10px 24px -10px rgba(16, 135, 100, 0.14);
}}

.values-card {{
  border-radius: 14px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.78), rgba(255, 251, 235, 0.50), rgba(255, 237, 213, 0.38));
  border: 1px solid rgba(255, 255, 255, 0.88);
  box-shadow: inset 0 1.5px 0 rgba(255, 255, 255, 0.96), 0 10px 24px -10px rgba(180, 108, 24, 0.12);
}}

.mv-icon {{
  width: 32px;
  height: 32px;
  border-radius: 9px;
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}

.mv-icon svg {{ width: 16px; height: 16px; }}
.mission-card .mv-icon {{ background: linear-gradient(135deg, rgba(20, 184, 166, 0.2), rgba(6, 182, 212, 0.24)); color: #115e59; }}
.vision-card .mv-icon {{ background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(20, 184, 166, 0.24)); color: #065f46; }}
.values-card .mv-icon {{ background: linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(251, 146, 60, 0.24)); color: #92400e; }}

.brgy-bottom-grid {{
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
  gap: 16px;
  align-items: start;
}}

@media (max-width: 1180px) {{
  .brgy-bottom-grid {{ grid-template-columns: 1fr; }}
}}

.pw-wrap {{
  position: relative;
  display: flex;
  align-items: center;
}}

.pw-wrap .input {{
  padding-right: 40px;
}}

input[type="password"]::-ms-reveal,
input[type="password"]::-ms-clear {{
  display: none;
}}

.pw-eye-btn {{
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #64748b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
}}

.pw-eye-btn:hover {{
  color: #0f766e;
  background: rgba(15, 118, 110, 0.08);
}}

.pw-eye-btn svg {{ width: 16px; height: 16px; }}

.alert-amber {{
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(255, 251, 235, 0.82);
  border: 1px solid rgba(180, 83, 9, 0.22);
  color: #78350f;
  font-size: 12.5px;
}}

.alert-rose {{
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(255, 241, 242, 0.82);
  border: 1px solid #fecdd3;
  color: #881337;
  font-size: 12.5px;
}}

.alert-emerald {{
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(236, 253, 245, 0.82);
  border: 1px solid #a7f3d0;
  color: #065f46;
  font-size: 12.5px;
}}

.toast-stack {{
  position: fixed;
  right: 20px;
  bottom: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  z-index: 200;
}}

.toast {{
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-radius: 12px;
  font-size: 13.5px;
  font-weight: 500;
  color: #042f2e;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(19, 78, 74, 0.15);
  box-shadow: 0 10px 25px rgba(10, 48, 46, 0.14);
}}

.toast.error {{
  background: rgba(255, 241, 242, 0.96);
  border-color: #fecdd3;
  color: #9f1239;
}}

.auth-wrap {{
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}}

.auth-split {{
  width: 100%;
  max-width: 1024px;
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  border-radius: 24px;
  overflow: hidden;
}}

.auth-left {{
  grid-column: span 6 / span 6;
  padding: 40px;
  color: #ffffff;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}}

.auth-right {{
  grid-column: span 6 / span 6;
  padding: 40px;
  background: rgba(255, 255, 255, 0.52);
  backdrop-filter: blur(28px);
  display: flex;
  flex-direction: column;
  justify-content: center;
}}

.flex {{ display: flex; }}
.flex-wrap {{ flex-wrap: wrap; }}
.items-center {{ align-items: center; }}
.items-start {{ align-items: flex-start; }}
.self-start {{ align-self: flex-start; }}
.justify-between {{ justify-content: space-between; }}
.justify-end {{ justify-content: flex-end; }}
.shrink-0 {{ flex-shrink: 0; }}
.min-w-0 {{ min-width: 0; }}
.gap-2 {{ gap: 8px; }}
.gap-3 {{ gap: 12px; }}
.gap-4 {{ gap: 16px; }}
.gap-6 {{ gap: 24px; }}
.mt-2 {{ margin-top: 8px; }}
.mt-3 {{ margin-top: 12px; }}
.mt-4 {{ margin-top: 16px; }}
.mb-3 {{ margin-bottom: 12px; }}
.mb-4 {{ margin-bottom: 20px; }}
.text-right {{ text-align: right; }}
.text-center {{ text-align: center; }}

.tab-bar {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}}

.tab-btn {{
  padding: 7px 14px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.84);
  background: rgba(255, 255, 255, 0.55);
  color: #334155;
  font-family: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 150ms ease;
}}

.tab-btn:hover {{ background: rgba(255, 255, 255, 0.85); color: #0d2626; }}
.tab-btn.active {{
  background: linear-gradient(135deg, rgba(13, 148, 136, 0.94), rgba(15, 118, 110, 0.96));
  color: #ffffff;
  border-color: rgba(255, 255, 255, 0.32);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35), 0 6px 16px -4px rgba(13, 118, 110, 0.3);
}}

.sex-toggle {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  font-size: 12px;
  font-weight: 500;
  border-radius: 10px;
  border: 1px solid rgba(15, 118, 110, 0.32);
  background: rgba(15, 118, 110, 0.1);
  color: #042f2e;
  cursor: pointer;
  font-family: inherit;
}}

.sex-toggle.female {{
  border-color: rgba(225, 29, 72, 0.35);
  background: rgba(225, 29, 72, 0.08);
  color: #881337;
}}

.sex-toggle.off {{
  border-color: rgba(148, 163, 184, 0.5);
  background: rgba(255, 255, 255, 0.42);
  color: #94a3b8;
  text-decoration: line-through;
  opacity: 0.75;
}}

.print-sheet {{
  background: #ffffff;
  color: #000000;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
  padding: 24px;
}}

.print-sheet table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  margin-top: 12px;
}}

.print-sheet th, .print-sheet td {{
  border: 1px solid #334155;
  padding: 6px 8px;
  text-align: left;
}}

.print-sheet th {{
  background: #d8ead0;
  font-weight: 700;
}}

@media (max-width: 1024px) {{
  .sidebar {{ display: none; }}
  .auth-left, .auth-right {{ grid-column: span 12 / span 12; }}
  .col-span-5, .col-span-6, .col-span-7 {{ grid-column: span 12 / span 12; }}
  .grid-4 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .sector-strip {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
}}

@media print {{
  body {{ background: #ffffff !important; background-image: none !important; color: #000000 !important; }}
  .no-print, .sidebar, .topbar, .toast-stack, .modal-backdrop {{ display: none !important; }}
  .page-body {{ padding: 0 !important; max-width: none !important; }}
  .print-sheet {{ border: none !important; padding: 0 !important; box-shadow: none !important; }}
}}
"""

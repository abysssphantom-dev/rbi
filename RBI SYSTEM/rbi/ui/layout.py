from __future__ import annotations

import json

from ui.theme import get_theme_css

NAV_SECTIONS = [
    (
        "Core Registry",
        [
            ("dashboard", "Dashboard"),
            ("inhabitants", "Inhabitants"),
            ("households", "Households"),
            ("families", "Families"),
        ],
    ),
    (
        "Community & Health",
        [
            ("transfers", "Transfers"),
            ("assistance", "Community Aid"),
            ("health", "Health & Vaccines"),
            ("deaths", "Death Registry"),
        ],
    ),
    (
        "Administration",
        [
            ("barangay", "Barangay Info"),
            ("settings", "Settings"),
        ],
    ),
]


def get_layout_script() -> str:
    return r"""
const RBI_ICONS = {
  dashboard: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></svg>',
  inhabitants: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><polyline points="16 11 18 13 22 9"/></svg>',
  households: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
  families: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  transfers: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m16 3 4 4-4 4"/><path d="M20 7H4"/><path d="m8 21-4-4 4-4"/><path d="M4 17h16"/></svg>',
  assistance: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
  health: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 2 4 4"/><path d="m17 7 3-3"/><path d="M19 9 8.7 19.3c-1 1-2.5 1-3.4 0l-.6-.6c-1-1-1-2.5 0-3.4L15 5"/><path d="m9 11 4 4"/><path d="m5 19-3 3"/><path d="m14 4 6 6"/></svg>',
  deaths: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M12 18s-3.5-2.1-3.5-4.4a2 2 0 0 1 3.5-1.3 2 2 0 0 1 3.5 1.3C15.5 15.9 12 18 12 18z"/></svg>',
  barangay: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/><path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/></svg>',
  settings: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  user: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="10" r="3"/><path d="M7 20.662V19a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v1.662"/></svg>',
  logout: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>',
  search: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
  chevronUp: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>',
  refresh: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>',
  arrowRight: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
  sliders: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="21" y1="4" x2="14" y2="4"/><line x1="10" y1="4" x2="3" y2="4"/><line x1="21" y1="12" x2="12" y2="12"/><line x1="8" y1="12" x2="3" y2="12"/><line x1="21" y1="20" x2="16" y2="20"/><line x1="12" y1="20" x2="3" y2="20"/><line x1="14" y1="2" x2="14" y2="6"/><line x1="8" y1="10" x2="8" y2="14"/><line x1="16" y1="18" x2="16" y2="22"/></svg>',
  plus: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
  eye: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
  eyeOff: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" y1="2" x2="22" y2="22"/></svg>',
  edit: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>',
  printer: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>',
  trash: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
  upload: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
  download: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
  x: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
  maximize: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>',
  minimize: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="14" y1="10" x2="21" y2="3"/><line x1="3" y1="21" x2="10" y2="14"/></svg>',
  userCheck: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><polyline points="17 11 19 13 23 9"/></svg>',
  userPlus: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>',
  userMinus: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="23" y1="11" x2="17" y2="11"/></svg>',
  lock: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
  shield: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
  shieldCheck: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
  database: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>',
  package: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 9.4 7.55 4.24"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.29 7 12 12 20.71 7"/><line x1="12" y1="22" x2="12" y2="12"/></svg>',
  rotateCcw: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/></svg>',
  save: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>',
  compass: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
  flag: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>',
  star: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  mapPin: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>',
  phone: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
  mail: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>',
  fileText: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
  hardDrive: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="12" x2="2" y2="12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><line x1="6" y1="16" x2="6.01" y2="16"/><line x1="10" y1="16" x2="10.01" y2="16"/></svg>',
  userCog: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="7" r="4"/><path d="M3 21v-2a4 4 0 0 1 4-4h4"/><circle cx="19" cy="17" r="2"/><path d="M19 13v2m0 4v2m3.46-5-1.73 1m-3.46 2-1.73 1m0-4 1.73 1m3.46 2 1.73 1"/></svg>',
  spreadsheet: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M8 13h2"/><path d="M8 17h2"/><path d="M14 13h2"/><path d="M14 17h2"/></svg>',
};

const RBI = {
  token: localStorage.getItem('rbi_token') || '',
  user: null,
  status: null,
  activeView: 'dashboard',
  settingsTab: 'general',
  reportTarget: { form: 'form_c', inhabitantId: null, householdId: null },
  views: {},
  _searchTimer: null,

  RELATIONSHIP_OPTIONS: [
    { value: 'Head', category: 'Nuclear' },
    { value: 'Spouse', category: 'Nuclear' },
    { value: 'Son', category: 'Nuclear' },
    { value: 'Daughter', category: 'Nuclear' },
    { value: 'Child', category: 'Nuclear' },
    { value: 'Father', category: 'Extended' },
    { value: 'Mother', category: 'Extended' },
    { value: 'Sibling', category: 'Extended' },
    { value: 'Grandchild', category: 'Extended' },
    { value: 'Grandson', category: 'Extended' },
    { value: 'Granddaughter', category: 'Extended' },
    { value: 'In-Law', category: 'Extended' },
    { value: 'Relative', category: 'Extended' },
    { value: 'Househelper', category: 'Non-Relative' },
    { value: 'Boarder', category: 'Non-Relative' },
    { value: 'Tenant', category: 'Non-Relative' },
    { value: 'Non-Relative', category: 'Non-Relative' },
  ],

  getRelationshipCategory(rel) {
    const clean = String(rel || '').trim().toLowerCase();
    const match = this.RELATIONSHIP_OPTIONS.find(o => o.value.toLowerCase() === clean);
    if (match) return match.category;
    if (['father', 'mother', 'parent', 'sibling', 'grandchild', 'grandson', 'granddaughter', 'in-law', 'relative', 'uncle', 'aunt', 'nephew', 'niece', 'cousin'].includes(clean)) return 'Extended';
    if (['househelper', 'boarder', 'tenant', 'non-relative', 'helper', 'lodger'].includes(clean)) return 'Non-Relative';
    return 'Nuclear';
  },

  classifyFamilyComposition(members) {
    if (!members || !members.length) return 'Unclassified';
    if (members.length === 1) return 'One-Person';
    let hasExt = false;
    let hasNr = false;
    for (const m of members) {
      const cat = m.relationship_category || this.getRelationshipCategory(m.relationship_to_head);
      if (cat === 'Extended') hasExt = true;
      if (cat === 'Non-Relative') hasNr = true;
    }
    if (hasExt && hasNr) return 'Extended + Non-Relative';
    if (hasExt) return 'Extended';
    if (hasNr) return 'Nuclear + Non-Relative';
    return 'Nuclear';
  },

  relationshipOptionsHtml(selectedVal) {
    let html = this.RELATIONSHIP_OPTIONS.map(o =>
      `<option value="${o.value}" ${selectedVal === o.value ? 'selected' : ''}>${o.value}</option>`
    ).join('');
    if (selectedVal && !this.RELATIONSHIP_OPTIONS.some(o => o.value === selectedVal)) {
      html += `<option value="${this.esc(selectedVal)}" selected>${this.esc(selectedVal)}</option>`;
    }
    return html;
  },

  openReport(formType, opts = {}) {
    this.reportTarget = {
      form: formType,
      inhabitantId: opts.inhabitantId || null,
      householdId: opts.householdId || null,
    };
    this.settingsTab = 'reports';
    this.navigate('settings');
  },

  bindPwToggle(inputId, btnId) {
    const inp = document.getElementById(inputId);
    const btn = document.getElementById(btnId);
    if (!inp || !btn) return;
    btn.onclick = () => {
      const show = inp.type === 'password';
      inp.type = show ? 'text' : 'password';
      btn.innerHTML = show ? RBI_ICONS.eyeOff : RBI_ICONS.eye;
      btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    };
  },

  esc(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  },

  roleLabel(role) {
    if (role === 'admin') return 'Administrator';
    if (role === 'health_officer') return 'Health Officer';
    return 'Staff';
  },

  viewLabel(id) {
    if (id === 'profile') return 'My Profile';
    for (const [, items] of window.RBI_NAV_SECTIONS) {
      for (const [k, label] of items) {
        if (k === id) return label;
      }
    }
    return 'Dashboard';
  },

  notify(msg, type = 'ok') {
    const stack = document.getElementById('toast-stack');
    const el = document.createElement('div');
    el.className = 'toast' + (type === 'error' ? ' error' : '');
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  },

  async api(path, opts = {}) {
    const headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    if (this.token) headers['Authorization'] = 'Bearer ' + this.token;
    const res = await fetch(path, {
      method: opts.method || 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
    const text = await res.text();
    let data = {};
    try { data = text ? JSON.parse(text) : {}; } catch (_) { data = { error: text }; }
    if (!res.ok) {
      if (res.status === 401 && path !== '/api/auth/login') {
        this.logout(false);
      }
      throw new Error(data.error || ('Request failed (' + res.status + ')'));
    }
    return data;
  },

  async download(path, filename, postBody = null) {
    const headers = {};
    if (this.token) headers['Authorization'] = 'Bearer ' + this.token;
    const opts = { method: postBody ? 'POST' : 'GET', headers };
    if (postBody) {
      headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(postBody);
    }
    const res = await fetch(path, opts);
    if (!res.ok) {
      let msg = 'Download failed';
      try { const j = await res.json(); msg = j.error || msg; } catch (_) {}
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  openModal(title, bodyHtml, opts = {}) {
    const sizeCls = opts.maxWidth ? ('modal-' + opts.maxWidth) : 'modal-xl';
    const maxCls = opts.defaultMaximized ? ' maximized' : '';
    const subtitleHtml = opts.subtitle ? `<p style="margin:3px 0 0;font-size:12px;color:#475569">${this.esc(opts.subtitle)}</p>` : '';
    const root = document.getElementById('modal-root');
    root.innerHTML = `
      <div class="modal-backdrop no-print" id="rbi-modal-bg" onclick="if(event.target===this)RBI.closeModal()">
        <div class="glass-modal modal-box ${sizeCls}${maxCls}" id="rbi-modal-box">
          <div class="modal-head">
            <div style="min-width:0">
              <h3 style="margin:0;font-size:17px;font-weight:700;color:#0d2626">${this.esc(title)}</h3>
              ${subtitleHtml}
            </div>
            <div class="flex items-center gap-2" style="flex-shrink:0">
              ${opts.maximizable ? `<button type="button" class="modal-icon-btn" id="rbi-modal-max" title="Toggle Maximize">${opts.defaultMaximized ? RBI_ICONS.minimize : RBI_ICONS.maximize}</button>` : ''}
              <button type="button" class="modal-icon-btn" aria-label="Close dialog" onclick="RBI.closeModal()">${RBI_ICONS.x}</button>
            </div>
          </div>
          <div class="modal-body-pad">${bodyHtml}</div>
        </div>
      </div>`;
    const maxBtn = document.getElementById('rbi-modal-max');
    if (maxBtn) {
      maxBtn.onclick = () => {
        const box = document.getElementById('rbi-modal-box');
        const isMax = box.classList.toggle('maximized');
        maxBtn.innerHTML = isMax ? RBI_ICONS.minimize : RBI_ICONS.maximize;
      };
    }
    this._escHandler = (e) => { if (e.key === 'Escape') this.closeModal(); };
    window.addEventListener('keydown', this._escHandler);
  },

  closeModal() {
    document.getElementById('modal-root').innerHTML = '';
    if (this._escHandler) {
      window.removeEventListener('keydown', this._escHandler);
      this._escHandler = null;
    }
  },

  setSession(token, user) {
    this.token = token;
    this.user = user;
    localStorage.setItem('rbi_token', token);
    this.notify('Welcome, ' + user.full_name + '.');
    this.renderApp();
  },

  logout(showMsg = true) {
    this.token = '';
    this.user = null;
    localStorage.removeItem('rbi_token');
    if (showMsg) this.notify('Signed out.');
    this.renderApp();
  },

  navigate(viewId) {
    this.activeView = viewId;
    this.renderShell();
  },

  bindInlineSearch() {
    const input = document.getElementById('top-global-search');
    const drop = document.getElementById('top-search-dropdown');
    if (!input || !drop) return;

    input.addEventListener('input', () => {
      clearTimeout(this._searchTimer);
      const q = input.value.trim();
      if (q.length < 2) {
        drop.classList.add('hidden');
        drop.innerHTML = '';
        return;
      }
      this._searchTimer = setTimeout(async () => {
        try {
          const data = await this.api('/api/search?q=' + encodeURIComponent(q));
          const inh = data.inhabitants || [];
          const hhs = data.households || [];
          const fams = data.families || [];
          let html = '';
          if (inh.length) {
            html += '<div style="font-size:11px;font-weight:600;color:#64748b;padding:4px 8px">Inhabitants</div>'
              + inh.slice(0, 5).map(r => `<button type="button" class="pop-item" onclick="RBI.navigate('inhabitants')"><span class="mono" style="color:#0f766e">${this.esc(r.rbi_id)}</span><span>${this.esc(r.last_name)}, ${this.esc(r.first_name)}</span></button>`).join('');
          }
          if (hhs.length) {
            html += '<div style="font-size:11px;font-weight:600;color:#64748b;padding:4px 8px">Households</div>'
              + hhs.slice(0, 4).map(h => `<button type="button" class="pop-item" onclick="RBI.navigate('households')"><span class="mono" style="color:#0f766e">${this.esc(h.household_number || h.household_code || '')}</span><span>${this.esc(h.purok_name || '')}</span></button>`).join('');
          }
          if (fams.length) {
            html += '<div style="font-size:11px;font-weight:600;color:#64748b;padding:4px 8px">Families</div>'
              + fams.slice(0, 4).map(f => `<button type="button" class="pop-item" onclick="RBI.navigate('families')"><span class="mono" style="color:#0f766e">${this.esc(f.family_code)}</span><span>${this.esc(f.family_name)}</span></button>`).join('');
          }
          drop.innerHTML = html || '<div class="muted" style="padding:10px">No matching records found.</div>';
          drop.classList.remove('hidden');
        } catch (_) {
          drop.classList.add('hidden');
        }
      }, 220);
    });

    document.addEventListener('click', (ev) => {
      if (!drop.contains(ev.target) && ev.target !== input) {
        drop.classList.add('hidden');
      }
    });
  },

  renderShell() {
    const app = document.getElementById('app-root');
    const brgy = this.status?.barangay || { barangay_name: 'Barangay Bayan', municipality_city: 'Municipality of Marihatag', province: 'Province of Surigao del Sur' };
    const role = this.user?.role || 'staff';
    const roleText = this.roleLabel(role);

    const navHtml = window.RBI_NAV_SECTIONS.map(([group, items]) => {
      const filtered = items.filter(([id]) => !(id === 'health' && role === 'staff'));
      if (!filtered.length) return '';
      return `<div><div class="nav-group-label">${this.esc(group)}</div><div class="nav-list">`
        + filtered.map(([id, label]) => `
          <button type="button" class="nav-btn ${this.activeView === id ? 'active' : ''}" onclick="RBI.navigate('${id}')">
            ${RBI_ICONS[id] || ''}
            <span>${this.esc(label)}</span>
          </button>
        `).join('') + '</div></div>';
    }).join('');

    app.innerHTML = `
      <div class="app-shell">
        <aside class="sidebar no-print">
          <div class="brand-box">
            <img src="/assets/barangay_seal.jpg" alt="Barangay Seal" class="brand-seal" />
            <div style="min-width:0">
              <div class="brand-title">RBI System</div>
              <div class="brand-sub">${this.esc(brgy.barangay_name)}</div>
            </div>
          </div>

          <nav class="sidebar-nav">${navHtml}</nav>

          <div class="sidebar-account" id="sidebar-account-box">
            <div class="glass-modal account-popover hidden" id="sidebar-account-pop">
              <button type="button" class="pop-item" onclick="RBI.navigate('profile')">
                <span style="width:16px;height:16px;color:#0f766e;display:inline-flex">${RBI_ICONS.user}</span>
                <span>Profile</span>
              </button>
              <button type="button" class="pop-item danger" onclick="RBI.logout()">
                <span style="width:16px;height:16px;display:inline-flex">${RBI_ICONS.logout}</span>
                <span>Sign Out</span>
              </button>
            </div>
            <button type="button" class="account-trigger" id="sidebar-account-btn">
              <div class="flex items-center gap-2" style="min-width:0">
                <div class="avatar-badge"><span style="width:18px;height:18px;display:inline-flex">${RBI_ICONS.user}</span></div>
                <div style="min-width:0">
                  <div style="font-size:12px;font-weight:600;color:#0d2626;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${this.esc(this.user.full_name)}</div>
                  <div style="font-size:11px;color:#64748b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${this.esc(roleText)} · ${this.esc(this.user.username)}</div>
                </div>
              </div>
              <span style="width:14px;height:14px;color:#94a3b8;display:inline-flex;flex-shrink:0">${RBI_ICONS.chevronUp}</span>
            </button>
          </div>
        </aside>

        <div class="main-area">
          <header class="topbar no-print">
            <div class="flex items-center gap-2" style="font-size:13.5px;min-width:0;flex-shrink:0">
              <span style="color:#64748b;white-space:nowrap">${this.esc(brgy.barangay_name)}</span>
              <span style="color:#cbd5e1">/</span>
              <span style="font-weight:600;color:#0d2626;white-space:nowrap">${this.esc(this.viewLabel(this.activeView))}</span>
            </div>

            <div class="search-wrap">
              <span style="position:absolute;left:11px;top:50%;transform:translateY(-50%);width:15px;height:15px;color:#64748b;pointer-events:none;display:inline-flex">${RBI_ICONS.search}</span>
              <input id="top-global-search" class="search-input" placeholder="Search inhabitants, RBI ID, households, families..." autocomplete="off" />
              <div id="top-search-dropdown" class="glass-modal search-dropdown hidden"></div>
            </div>

            <div class="flex items-center gap-3" style="font-size:12px;color:#475569;flex-shrink:0">
              <span style="white-space:nowrap">${this.esc(brgy.municipality_city)}, ${this.esc(brgy.province)}</span>
              <button type="button" class="profile-circle-btn ${this.activeView === 'profile' ? 'active' : ''}" title="${this.esc(this.user.full_name)}" onclick="RBI.navigate('profile')">
                <span style="width:18px;height:18px;display:inline-flex">${RBI_ICONS.user}</span>
              </button>
            </div>
          </header>

          <main id="view-root" class="page-body"></main>
        </div>
      </div>
    `;

    const accBtn = document.getElementById('sidebar-account-btn');
    const accPop = document.getElementById('sidebar-account-pop');
    const accBox = document.getElementById('sidebar-account-box');
    accBtn?.addEventListener('click', (e) => {
      e.stopPropagation();
      accPop?.classList.toggle('hidden');
    });
    accBox?.addEventListener('mouseenter', () => accPop?.classList.remove('hidden'));
    accBox?.addEventListener('mouseleave', () => accPop?.classList.add('hidden'));

    this.bindInlineSearch();
    const renderer = this.views[this.activeView] || this.views.dashboard;
    if (renderer) renderer(document.getElementById('view-root'));
  },

  async renderApp() {
    const app = document.getElementById('app-root');
    try {
      this.status = await this.api('/api/auth/status');
    } catch (_) {
      this.status = { needsSetup: false, barangay: { barangay_name: 'Barangay Bayan', municipality_city: 'Municipality of Marihatag', province: 'Province of Surigao del Sur' } };
    }
    if (this.token && !this.user) {
      try {
        const me = await this.api('/api/auth/me');
        this.user = me.user;
      } catch (_) {
        this.token = '';
        localStorage.removeItem('rbi_token');
      }
    }
    if (!this.user) {
      this.views.auth(app);
      return;
    }
    this.renderShell();
  },
};

window.addEventListener('DOMContentLoaded', () => RBI.renderApp());
"""


def render_html_document(view_scripts: list[str]) -> str:
    nav_json = json.dumps(NAV_SECTIONS)
    css = get_theme_css()
    core_js = get_layout_script()
    joined_views = "\n\n".join(view_scripts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Records of Barangay Inhabitants (RBI) — Barangay Bayan</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>{css}</style>
</head>
<body>
  <div id="app-root"></div>
  <div id="modal-root"></div>
  <div id="toast-stack" class="toast-stack no-print"></div>
  <script>window.RBI_NAV_SECTIONS = {nav_json};</script>
  <script>{core_js}</script>
  <script>{joined_views}</script>
</body>
</html>
"""

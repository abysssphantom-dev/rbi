from __future__ import annotations

import importlib

from ui import (
    assistance_view,
    auth_view,
    backup_view,
    barangay_info_view,
    dashboard_view,
    deaths_view,
    families_view,
    health_view,
    households_view,
    inhabitants_view,
    layout,
    profile_view,
    reports_view,
    settings_view,
    theme,
    transfers_view,
    users_audit_view,
)

UI_MODULES = [
    theme,
    layout,
    auth_view,
    dashboard_view,
    inhabitants_view,
    households_view,
    families_view,
    transfers_view,
    health_view,
    assistance_view,
    deaths_view,
    reports_view,
    barangay_info_view,
    settings_view,
    users_audit_view,
    backup_view,
    profile_view,
]


def render_app_html(hot_reload: bool = True) -> str:
    if hot_reload:
        for mod in UI_MODULES:
            importlib.reload(mod)

    view_scripts = [
        auth_view.get_auth_view_script(),
        dashboard_view.get_dashboard_view_script(),
        inhabitants_view.get_inhabitants_view_script(),
        households_view.get_households_view_script(),
        families_view.get_families_view_script(),
        transfers_view.get_transfers_view_script(),
        health_view.get_health_view_script(),
        assistance_view.get_assistance_view_script(),
        deaths_view.get_deaths_view_script(),
        reports_view.get_reports_view_script(),
        barangay_info_view.get_barangay_info_view_script(),
        settings_view.get_settings_view_script(),
        users_audit_view.get_users_audit_view_script(),
        backup_view.get_backup_view_script(),
        profile_view.get_profile_view_script(),
    ]
    return layout.render_html_document(view_scripts)

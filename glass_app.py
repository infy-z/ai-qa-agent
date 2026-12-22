#!/usr/bin/env python3
"""
AI QA Agent — Liquid Glass workspace UI (v0.7 Blueprint Workspace, Flet).

Futuristic iOS-style frosted-glass interface built with Flet
(https://github.com/flet-dev/flet, Apache-2.0). The audit engine lives
in auditor.py; this file is only the window around it. The Tkinter UI
(desktop_app.py) remains as a zero-dependency fallback.

Run from source:  python3 glass_app.py        (needs: pip install flet)
Self-test:        python3 glass_app.py --self-test   (offline, no GUI)
"""
import argparse
import sys
import threading
import webbrowser
from pathlib import Path

import auditor
from desktop_app import (MAX_PAGES_CHOICES, default_output_dir,
                         export_reports, self_test)

APP_NAME = "AI QA Agent"

# Light liquid-glass palette: cream / white-blue, translucent white cards.
INK = "#14213d"
MUTED = "#5b6b8c"
GLASS = "#a6ffffff"          # ~65% white
GLASS_STRONG = "#c2ffffff"   # ~76% white
GLASS_BORDER = "#99ffffff"
ACCENT = "#4f46e5"
ACCENT2 = "#06b6d4"

CATEGORY_META = {
    "Bugs": ("BUG_REPORT", "#ef4444"),
    "SEO": ("SEARCH", "#4f46e5"),
    "GEO/AEO": ("AUTO_AWESOME", "#a855f7"),
    "Fonts": ("FONT_DOWNLOAD", "#ec4899"),
    "Performance": ("SPEED", "#f59e0b"),
    "Mobile": ("PHONE_IPHONE", "#06b6d4"),
    "Accessibility": ("ACCESSIBILITY_NEW", "#22c55e"),
    "Security": ("SHIELD", "#0ea5e9"),
}
SEVERITY_META = {
    "critical": ("#dc2626", "#fee2e2"),
    "major": ("#d97706", "#fef3c7"),
    "minor": ("#64748b", "#e2e8f0"),
    "info": ("#2563eb", "#dbeafe"),
}


def score_colour(score):
    return "#16a34a" if score >= 80 else "#d97706" if score >= 50 else "#dc2626"


def score_label(score):
    return ("Excellent" if score >= 90 else "Good" if score >= 80 else
            "Needs work" if score >= 50 else "Critical attention needed")


def category_status(items):
    """(label, colour) for a category card from its issues."""
    sevs = {i["severity"] for i in items}
    if "critical" in sevs:
        return "Critical", "#dc2626"
    if "major" in sevs:
        return "Needs fix", "#d97706"
    if items and sevs != {"info"}:
        return "Minor", "#64748b"
    return "Clean", "#16a34a"


def fix_hint(issue):
    """Short plain-English next step for common issue types."""
    msg = issue["message"].lower()
    hints = [
        ("broken link", "Fix the URL or remove the link."),
        ("anchor", "Point the link to an existing section id."),
        ("mixed content", "Load this asset over https:// instead of http://."),
        ("duplicate id", "Give each element a unique id."),
        ("font-display", "Add font-display: swap so text shows immediately."),
        ("woff2", "Serve fonts as woff2 for smaller, faster files."),
        ("alt", "Add short descriptive alt text to the image."),
        ("meta description", "Add a 120–160 character meta description."),
        ("title", "Give the page a unique, descriptive title (30–60 chars)."),
        ("https", "Install an SSL certificate and redirect http to https."),
        ("viewport", "Add a responsive viewport meta tag."),
        ("render-blocking", "Defer/async the script or inline critical CSS."),
        ("compression", "Enable gzip or Brotli on the server."),
        ("cache", "Add Cache-Control headers for static assets."),
        ("oversized", "Resize/compress the image to its display size."),
        ("h1", "Use exactly one clear H1 heading per page."),
        ("label", "Connect a <label> to this input."),
        ("canonical", "Add a canonical link tag."),
        ("sitemap", "Publish a sitemap.xml and link it in robots.txt."),
        ("robots", "Publish a robots.txt file."),
        ("console error", "Open browser DevTools console and fix the JS error."),
    ]
    for key, hint in hints:
        if key in msg:
            return hint
    return ""


def filter_issues(issues, query="", category="All categories",
                  severity="All severities", status="All statuses"):
    """Filter enriched issues by search text / category / severity."""
    q = (query or "").strip().lower()
    out = []
    for i in issues or []:
        if category not in ("All categories", "", None) \
                and i.get("category") != category:
            continue
        if severity not in ("All severities", "", None) \
                and i.get("severity") != severity.lower():
            continue
        if status not in ("All statuses", "", None) \
                and i.get("status") != status.lower():
            continue
        if q:
            hay = " ".join(str(i.get(k, "")) for k in
                           ("id", "message", "category", "severity",
                            "page_url", "code_snippet", "ruleId",
                            "status", "fingerprint")).lower()
            loc = i.get("location") or {}
            hay += " " + " ".join(str(v) for v in loc.values()).lower()
            if q not in hay:
                continue
        out.append(i)
    return out


def contact_card_data(result=None):
    """Contact links for UI (pre-filled when a result exists)."""
    if result:
        return result.get("contact") or auditor.contact_links(
            result.get("final_url", ""), result.get("score"),
            result.get("issues"))
    return auditor.contact_links()


def main(page):
    import flet as ft

    page.title = f"{APP_NAME} v{auditor.VERSION}"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#eef4ff"
    page.padding = 0
    page.window.width = 1180
    page.window.height = 820
    page.window.min_width = 860
    page.window.min_height = 620

    state = {"result": None, "running": False, "view": "Audit"}
    cancel_event = threading.Event()

    # ------------------------------------------------------------ helpers
    def glass(content, padding=22, radius=28, expand=None, col=None):
        return ft.Container(
            content=content, padding=ft.Padding.all(padding),
            bgcolor=GLASS, blur=ft.Blur(24, 24, ft.BlurStyle.NORMAL),
            border=ft.Border.all(1.2, GLASS_BORDER),
            border_radius=radius,
            shadow=ft.BoxShadow(blur_radius=36, spread_radius=-6,
                                color="#2e4a7a33",
                                offset=ft.Offset(0, 14)),
            expand=expand, col=col)

    def chip(text, fg, bg):
        return ft.Container(
            content=ft.Text(text, size=11, weight=ft.FontWeight.BOLD,
                            color=fg),
            bgcolor=bg, border_radius=999,
            padding=ft.Padding(left=10, top=4, right=10, bottom=4))

    def show_dialog(title, message):
        dlg = ft.AlertDialog(
            modal=True, title=ft.Text(title, weight=ft.FontWeight.BOLD),
            content=ft.Text(message), bgcolor="#f8fbff",
            shape=ft.RoundedRectangleBorder(radius=24),
            actions=[ft.FilledButton(
                "OK", on_click=lambda e: page.pop_dialog())])
        page.show_dialog(dlg)

    # ------------------------------------------------------------ header
    url_field = ft.TextField(
        value="https://example.com", hint_text="https://your-website.com",
        prefix_icon=ft.Icons.LANGUAGE, text_size=16, expand=True,
        border_radius=999, filled=True, fill_color=GLASS_STRONG,
        border_color=GLASS_BORDER, focused_border_color=ACCENT,
        content_padding=ft.Padding(left=20, top=16, right=20, bottom=16),
        on_submit=lambda e: start_audit())
    pages_dropdown = ft.Dropdown(
        value=MAX_PAGES_CHOICES[3][0], width=196, border_radius=999,
        filled=True, fill_color=GLASS_STRONG, border_color=GLASS_BORDER,
        options=[ft.DropdownOption(key=label, text=label)
                 for label, _ in MAX_PAGES_CHOICES])
    preset_dropdown = ft.Dropdown(
        value="Standard", width=150, border_radius=999,
        filled=True, fill_color=GLASS_STRONG, border_color=GLASS_BORDER,
        options=[ft.DropdownOption(key=v, text=v) for v in
                 ("Quick", "Standard", "Deep", "Custom")],
        on_select=lambda e: update_scope())
    scope_text = ft.Text("", size=12, color=MUTED)
    cancel_button = ft.OutlinedButton(
        "Cancel", icon=ft.Icons.CANCEL, visible=False,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=999)),
        on_click=lambda e: cancel_event.set())
    run_button = ft.FilledButton(
        "Run Audit", icon=ft.Icons.PLAY_ARROW, height=54, width=170,
        bgcolor=ACCENT, color="#ffffff",
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=999),
                             elevation=8),
        on_click=lambda e: start_audit())
    progress = ft.ProgressBar(value=0, bar_height=8, color=ACCENT,
                              bgcolor="#dbeafe", border_radius=999,
                              visible=False)
    status = ft.Text("Paste a website address and press Run Audit.",
                     size=13, color=MUTED)

    header = glass(ft.Column([
        ft.Row([
            ft.Container(
                content=ft.Icon(ft.Icons.AUTO_AWESOME, color="#ffffff",
                                size=26),
                width=52, height=52, border_radius=16, alignment=ft.Alignment(0, 0),
                gradient=ft.LinearGradient(
                    begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                    colors=[ACCENT, ACCENT2])),
            ft.Column([
                ft.Text(APP_NAME, size=28, weight=ft.FontWeight.BOLD,
                        color=INK),
                ft.Text("Check any website like a QA engineer — bugs, SEO, "
                        "fonts, speed, mobile & security at a glance.",
                        size=13, color=MUTED),
            ], spacing=2, expand=True),
            chip(f"v{auditor.VERSION} · Blueprint Workspace", ACCENT, "#e0e7ff"),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=16),
        ft.Row([url_field, preset_dropdown, pages_dropdown, run_button, cancel_button], spacing=12),
        scope_text,
        progress, status,
    ], spacing=16))

    # ------------------------------------------------------------ results
    results = ft.Column(spacing=18,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    open_button = ft.FilledButton(
        "Open Full Report", icon=ft.Icons.OPEN_IN_NEW, disabled=True,
        bgcolor=ACCENT, color="#ffffff",
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=999)),
        on_click=lambda e: open_report())
    export_button = ft.OutlinedButton(
        "Export Report", icon=ft.Icons.DOWNLOAD, disabled=True,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=999)),
        on_click=lambda e: export_report())
    actions = ft.Row([open_button, export_button], spacing=12,
                     visible=False)

    def placeholder():
        return glass(ft.Column([
            ft.Icon(ft.Icons.SEARCH, size=44, color=ACCENT),
            ft.Text("Your audit will appear here", size=20,
                    weight=ft.FontWeight.BOLD, color=INK),
            ft.Text("Score ring, category glass cards and every issue with "
                    "exact code location and fix steps — all at a glance. "
                    f"Need fixes? {auditor.CONTACT['email']} · "
                    f"{auditor.CONTACT['mobile']}",
                    size=13, color=MUTED, text_align=ft.TextAlign.CENTER),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10),
            padding=36)

    results.controls = [placeholder()]

    # ------------------------------------------------------------ actions
    def open_report():
        if state["result"]:
            webbrowser.open(Path(state["result"]["report_paths"]["html"])
                            .resolve().as_uri())

    async def _export_async():
        picker = ft.FilePicker()
        page.services.append(picker)
        page.update()
        path = await picker.get_directory_path(
            dialog_title="Choose a folder to save the report in")
        if path and state["result"]:
            copied = export_reports(state["result"]["report_paths"], path)
            show_dialog(APP_NAME, "Report saved:\n" + "\n".join(copied)
                        if copied else "No report files were found.")

    def export_report():
        if state["result"]:
            page.run_task(_export_async)

    def update_scope():
        max_pages = dict(MAX_PAGES_CHOICES).get(pages_dropdown.value, 10)
        cancel_event.clear()
        scope_text.value = (
            f"Scope preview: {preset_dropdown.value} preset · homepage + "
            f"up to {max_pages} inner page(s) · same-host crawl · "
            "read-only (no login, no form submission) · deterministic "
            "mode, no AI key needed")
        page.update()

    def set_running(running, message=None, fraction=None):
        state["running"] = running
        run_button.disabled = running
        cancel_button.visible = running
        progress.visible = running
        if fraction is not None:
            progress.value = max(0.0, min(1.0, fraction))
        if message:
            status.value = message
        page.update()

    def start_audit():
        if state["running"]:
            return
        url = (url_field.value or "").strip()
        if not url:
            show_dialog(APP_NAME, "Please type a website address first, "
                                  "e.g. https://example.com")
            return
        max_pages = dict(MAX_PAGES_CHOICES).get(pages_dropdown.value, 10)
        cancel_event.clear()
        open_button.disabled = export_button.disabled = True
        actions.visible = False
        set_running(True, f"Auditing {url} …", 0.02)

        def worker():
            try:
                from urllib.parse import urlparse as _up
                result = auditor.run_audit(
                    url, max_pages=max_pages,
                    out_dir=str(default_output_dir(url)),
                    preset=preset_dropdown.value,
                    project={"name": _up(url if "://" in url else
                                         "https://" + url).netloc or url,
                             "url": url},
                    cancel_event=cancel_event,
                    progress_callback=lambda msg, frac: set_running(
                        True, msg, frac))
                state["result"] = result
                show_result(result)
            except auditor.AuditError as e:
                set_running(False, "Could not run the audit.", 0)
                show_dialog(APP_NAME, str(e))
            except Exception as e:  # never crash the window
                set_running(False, "Could not run the audit.", 0)
                show_dialog(APP_NAME,
                            f"Something went wrong ({type(e).__name__}: "
                            f"{e}). Please check the address and try again.")

        threading.Thread(target=worker, daemon=True).start()

    async def _copy_async(text):
        try:
            clipboard = ft.Clipboard()
            page.services.append(clipboard)
            page.update()
            await clipboard.set(text)
            status.value = "Issue detail copied to clipboard."
        except Exception:
            status.value = "Copy is not available in this window."
        page.update()

    def issue_row(issue):
        fg, bg = SEVERITY_META.get(issue["severity"], SEVERITY_META["minor"])
        hint = fix_hint(issue)
        loc = issue.get("location") or {}
        detail_controls = []
        if issue.get("page_url"):
            detail_controls.append(ft.Text(
                f"Page: {issue['page_url']}", size=12, color=MUTED,
                selectable=True))
        where = " ".join(x for x in (loc.get("element"),
                                     loc.get("selector")) if x)
        if where or loc.get("value"):
            detail_controls.append(ft.Text(
                f"Exact location: {where} {loc.get('attribute', '')}="
                f"{loc.get('value', '')}".strip(), size=12, color=INK,
                selectable=True))
        if issue.get("code_snippet"):
            detail_controls.append(ft.Container(
                content=ft.Text(issue["code_snippet"], size=12,
                                color="#e0f2fe", selectable=True,
                                font_family="monospace"),
                bgcolor="#14213d", border_radius=14,
                padding=ft.Padding.all(12)))
        if issue.get("evidence"):
            detail_controls.append(ft.Text(
                "Evidence: " + ", ".join(
                    f"{k}={v}" for k, v in issue["evidence"].items()),
                size=12, color=MUTED, selectable=True))
        if issue.get("why_it_matters"):
            detail_controls.append(ft.Text(
                f"Why it matters: {issue['why_it_matters']}", size=12,
                color=INK))
        for n, step in enumerate(issue.get("fix_steps") or [], 1):
            detail_controls.append(ft.Text(f"Fix {n}: {step}", size=12,
                                           color=INK))
        if hint and not issue.get("fix_steps"):
            detail_controls.append(ft.Text(f"Fix: {hint}", size=12,
                                           color=MUTED))
        if issue.get("ruleId"):
            detail_controls.append(ft.Text(
                f"Rule {issue['ruleId']} v{issue.get('ruleVersion','')} · "
                f"Status: {issue.get('status','')} · Confidence: "
                f"{issue.get('confidence','')}"
                + (f" · WCAG {issue['wcag']}" if issue.get("wcag") else "")
                + f" · Fingerprint {issue.get('fingerprint','')}",
                size=12, color=MUTED, selectable=True))
            detail_controls.append(ft.Text(
                f"Expected: {issue.get('expected','')}", size=12, color=INK))
            detail_controls.append(ft.Text(
                f"Observed: {issue.get('observed','')}", size=12, color=INK))
        if issue.get("effort") or issue.get("impact"):
            detail_controls.append(ft.Text(
                f"Effort: {issue.get('effort', '')} · Impact: "
                f"{issue.get('impact', '')}", size=12, color=MUTED))
        detail_controls.append(ft.OutlinedButton(
            "Copy detail", icon=ft.Icons.CONTENT_COPY,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=999)),
            on_click=lambda e, i=issue: page.run_task(
                _copy_async, auditor.issue_detail_text(i))))
        return ft.Container(
            content=ft.Column([
                ft.Row([chip(issue["severity"].upper(), fg, bg),
                        ft.Text(f"{issue.get('id', '')} "
                                f"{issue['message']}", size=13,
                                color=INK, expand=True, selectable=True)],
                       spacing=10,
                       vertical_alignment=ft.CrossAxisAlignment.START),
                ft.ExpansionTile(
                    title=ft.Text("Exact location, code & fix", size=12,
                                  color=ACCENT,
                                  weight=ft.FontWeight.BOLD),
                    controls=detail_controls,
                    controls_padding=ft.Padding.all(6)),
            ], spacing=4),
            bgcolor="#8cffffff", border_radius=16,
            padding=ft.Padding(left=14, top=10, right=14, bottom=10))

    def category_card(category, items):
        icon_name, colour = CATEGORY_META.get(category, ("INFO", ACCENT))
        label, status_colour = category_status(items)
        real = [i for i in items if i["severity"] != "info"]
        card = glass(ft.Column([
            ft.Row([
                ft.Container(
                    content=ft.Icon(getattr(ft.Icons, icon_name),
                                    color="#ffffff", size=20),
                    width=40, height=40, border_radius=13,
                    alignment=ft.Alignment(0, 0), bgcolor=colour),
                ft.Column([
                    ft.Text(category, size=16, weight=ft.FontWeight.BOLD,
                            color=INK),
                    ft.Text(f"{len(real)} issue(s)" if real else "No issues",
                            size=12, color=MUTED),
                ], spacing=1, expand=True),
                chip(label, status_colour, "#ffffffcc"),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ], spacing=8), padding=18, radius=24,
            col={"xs": 12, "sm": 6, "md": 4, "lg": 3})
        if items:
            card.content.controls.append(ft.ExpansionTile(
                title=ft.Text(f"View {len(items)} detail(s)", size=13,
                              color=ACCENT, weight=ft.FontWeight.BOLD),
                controls=[issue_row(i) for i in sorted(
                    items,
                    key=lambda i: auditor._SEV_ORDER.get(i["severity"], 9))],
                controls_padding=ft.Padding.all(6)))
        return card

    def contact_card(result=None):
        c = contact_card_data(result)
        return glass(ft.Column([
            ft.Text("Get these bugs fixed", size=22,
                    weight=ft.FontWeight.BOLD, color=INK,
                    text_align=ft.TextAlign.CENTER),
            ft.Text(f"{c['name']} — {c['role']}", size=14, color=INK,
                    text_align=ft.TextAlign.CENTER),
            ft.Text(f"{c['email']} · {c['mobile']}", size=13,
                    color=MUTED, text_align=ft.TextAlign.CENTER,
                    selectable=True),
            ft.Text(c["pricing"], size=13, color=MUTED,
                    text_align=ft.TextAlign.CENTER),
            ft.Row([
                ft.FilledButton(
                    "Email Md", icon=ft.Icons.EMAIL, bgcolor=ACCENT,
                    color="#ffffff",
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=999)),
                    on_click=lambda e: webbrowser.open(c["mailto"])),
                ft.OutlinedButton(
                    f"Call {c['mobile']}", icon=ft.Icons.CALL,
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=999)),
                    on_click=lambda e: webbrowser.open(c["tel"])),
                ft.FilledButton(
                    "WhatsApp", icon=ft.Icons.CHAT, bgcolor="#16a34a",
                    color="#ffffff",
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=999)),
                    on_click=lambda e: webbrowser.open(
                        c["whatsapp_url"])),
            ], spacing=12, alignment=ft.MainAxisAlignment.CENTER,
                wrap=True),
        ], spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=24)

    def show_result(result):
        score = result["score"]
        colour = score_colour(score)
        counts = result["counts"]
        by_cat = result.get("issues_by_category") or {}
        sev_counts = {s: sum(1 for i in result["issues"]
                             if i["severity"] == s)
                      for s in ("critical", "major", "minor", "info")}
        ring = ft.Stack([
            ft.ProgressRing(value=score / 100, width=150, height=150,
                            stroke_width=13, color=colour,
                            bgcolor="#e2e8f0"),
            ft.Container(
                content=ft.Column([
                    ft.Text(str(score), size=46,
                            weight=ft.FontWeight.BOLD, color=colour),
                    ft.Text("/ 100", size=13, color=MUTED),
                ], spacing=0,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                width=150, height=150, alignment=ft.Alignment(0, 0)),
        ], width=150, height=150)
        summary = glass(ft.Row([
            ring,
            ft.Column([
                ft.Text(score_label(score), size=24,
                        weight=ft.FontWeight.BOLD, color=INK),
                ft.Text(result["final_url"], size=14, color=ACCENT),
                ft.Text(result.get("title") or "", size=13, color=MUTED),
                ft.Row([
                    chip(f"{sev_counts['critical']} critical",
                         *SEVERITY_META["critical"]),
                    chip(f"{sev_counts['major']} major",
                         *SEVERITY_META["major"]),
                    chip(f"{sev_counts['minor']} minor",
                         *SEVERITY_META["minor"]),
                    chip(f"{sev_counts['info']} info",
                         *SEVERITY_META["info"]),
                ], spacing=8, wrap=True),
                ft.Text(f"HTTP {result['status']} · loaded in "
                        f"{result['load_ms']} ms · "
                        f"{len(result.get('pages') or [])} inner page(s) · "
                        f"{counts['broken_links']} broken link(s) · "
                        f"{counts['images']} images · {counts['forms']} "
                        f"forms", size=12, color=MUTED),
            ], spacing=8, expand=True),
        ], spacing=24, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        count_text = ft.Text("", size=12, color=MUTED)
        cards_row = ft.ResponsiveRow([], spacing=16, run_spacing=16)

        def render_cards():
            filtered = filter_issues(
                result["issues"], search_field.value,
                category_filter.value, severity_filter.value,
                status_filter.value)
            grouped = {cat: [i for i in filtered
                             if i["category"] == cat]
                       for cat in auditor.CATEGORIES}
            count_text.value = (
                f"Showing {len(filtered)} of {len(result['issues'])} "
                "issue(s) — expand any issue for exact location, "
                "code & fix.")
            cards_row.controls = [
                category_card(cat, grouped.get(cat) or [])
                for cat in auditor.CATEGORIES]
            page.update()

        search_field = ft.TextField(
            hint_text="Search issues (code, URL, keyword)…",
            prefix_icon=ft.Icons.SEARCH, border_radius=999,
            filled=True, fill_color=GLASS_STRONG,
            border_color=GLASS_BORDER,
            on_change=lambda e: render_cards(),
            col={"xs": 12, "md": 6})
        category_filter = ft.Dropdown(
            value="All categories", border_radius=999,
            filled=True, fill_color=GLASS_STRONG,
            border_color=GLASS_BORDER,
            options=[ft.DropdownOption(key="All categories",
                                       text="All categories")] +
            [ft.DropdownOption(key=cat, text=cat)
             for cat in auditor.CATEGORIES],
            on_select=lambda e: render_cards(),
            col={"xs": 6, "md": 3})
        severity_filter = ft.Dropdown(
            value="All severities", border_radius=999,
            filled=True, fill_color=GLASS_STRONG,
            border_color=GLASS_BORDER,
            options=[ft.DropdownOption(key=v, text=v) for v in
                     ("All severities", "Critical", "Major", "Minor",
                      "Info")],
            on_select=lambda e: render_cards(),
            col={"xs": 6, "md": 3})
        status_filter = ft.Dropdown(
            value="All statuses", border_radius=999,
            filled=True, fill_color=GLASS_STRONG,
            border_color=GLASS_BORDER,
            options=[ft.DropdownOption(key=v, text=v) for v in
                     ("All statuses", "Confirmed", "Candidate",
                      "Intermittent", "Inconclusive")],
            on_select=lambda e: render_cards(),
            col={"xs": 6, "md": 3})
        filters = glass(ft.ResponsiveRow(
            [search_field, category_filter, severity_filter,
             status_filter],
            spacing=12, run_spacing=12), padding=16, radius=24)
        render_cards()
        cov = result.get("coverage") or {}
        ch = (result.get("changes") or {}).get("summary") or {}
        plat = result.get("platform") or {}
        workspace_card = glass(ft.Column([
            ft.Text("Workspace · coverage & changes", size=18,
                    weight=ft.FontWeight.BOLD, color=INK),
            ft.Text(
                f"Platform: {plat.get('platform','-')} "
                f"({plat.get('confidence','')}) · "
                f"Pages crawled: {cov.get('pages_crawled','?')} · "
                f"Rendering: {cov.get('rendering','')} · "
                f"Severe confirmed: "
                f"{cov.get('severe_confirmed_failures',0)}",
                size=12, color=MUTED),
            ft.Text(
                (f"Changes since last run — new {ch.get('new',0)}, "
                 f"still present {ch.get('still_present',0)}, resolved "
                 f"{ch.get('resolved',0)}, intermittent "
                 f"{ch.get('intermittent',0)}, inconclusive "
                 f"{ch.get('inconclusive',0)}"
                 if ch else
                 "First recorded run for this project — re-run later "
                 "to see new / still-present / resolved changes."),
                size=12, color=INK),
            ft.Text(
                "Skipped checks are listed in the report with reasons "
                "and never counted as passed. Journeys, AI connectors "
                "and Search Console are roadmap — deterministic mode "
                "needs no AI key.", size=12, color=MUTED),
        ], spacing=6), padding=18, radius=24)
        results.controls = [summary, workspace_card, filters,
                            count_text, cards_row, contact_card(result)]
        open_button.disabled = export_button.disabled = False
        actions.visible = True
        set_running(False,
                    "Audit complete. Full report saved to "
                    f"{result['report_paths']['html']}", 1.0)

    # ------------------------------------------------------------ page
    background = ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
            colors=["#fff7ed", "#eef4ff", "#e0f2fe", "#ede9fe"]))
    footer = ft.Text(
        f"Built by {auditor.CONTACT['name']} · "
        f"{auditor.CONTACT['email']} · {auditor.CONTACT['mobile']} · "
        f"{auditor.CONTACT['pricing']}",
        size=12, color=MUTED, text_align=ft.TextAlign.CENTER,
        selectable=True)
    audit_view = ft.Column([header, results, actions, footer], spacing=18,
                           horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                           scroll=ft.ScrollMode.AUTO, expand=True)
    view_host = ft.Container(content=audit_view, expand=True)

    def simple_view(title, body_lines, extra=None):
        controls = [ft.Text(title, size=26, weight=ft.FontWeight.BOLD,
                            color=INK)]
        controls += [ft.Text(t, size=13, color=MUTED) for t in body_lines]
        if extra:
            controls += extra
        return ft.Column([glass(ft.Column(controls, spacing=10))],
                         spacing=18, scroll=ft.ScrollMode.AUTO, expand=True)

    def projects_view():
        lines = []
        try:
            from ai_qa import Store
            store = Store()
            projects = store.list_projects()
            store.close()
            if not projects:
                lines = ["No projects yet. Run an audit — a project is "
                         "created automatically and every run is saved "
                         "to local SQLite history."]
            for pr in projects:
                lines.append(
                    f"{pr['name']} — {pr['url']} · preset "
                    f"{pr.get('preset') or 'Standard'} · last score "
                    f"{pr.get('last_score') if pr.get('last_score') is not None else '-'}"
                    f" · open findings {pr.get('open_findings', 0)} · "
                    f"last run {pr.get('last_run_at') or '-'}")
        except Exception as e:
            lines = [f"Workspace history unavailable ({type(e).__name__})."]
        return simple_view("Projects", lines + [
            "Recheck: open Audit, run the same site again — findings are "
            "compared by fingerprint into new / still present / "
            "resolved (only after a comparable recheck) / inconclusive."])

    def settings_view():
        c = contact_card_data(state.get("result"))
        return simple_view("Settings", [
            "Deterministic mode: ON — full audit with no AI key. "
            "AI connectors (OpenAI/Anthropic/Gemini/Ollama) are roadmap; "
            "credentials would go to the OS credential store, never logs.",
            "Integrations: Google Search Console, PageSpeed field data "
            "and Ahrefs are roadmap optional connectors — not connected.",
            "Notifications: roadmap, opt-in only. Nothing is emailed "
            "automatically.",
            f"Contact Md: {c['email']} · {c['mobile']} · {c['pricing']}",
            f"Workspace history: ~/AI-QA-Agent-Reports/workspace.db "
            "(local SQLite, no secrets stored)."],
            extra=[contact_card(state.get("result"))])

    def show_view(name):
        state["view"] = name
        if name == "Projects":
            view_host.content = projects_view()
        elif name == "Settings":
            view_host.content = settings_view()
        elif name in ("Journeys", "Integrations"):
            view_host.content = simple_view(name + " — roadmap", [
                "Not available yet, and never marked as passed. "
                "Journeys need reviewed steps + test data (Phase 4); "
                "integrations need your own account/API access. "
                "The deterministic audit works fully without them."])
        elif name == "Reports":
            view_host.content = simple_view("Reports", [
                "HTML / Markdown / JSON reports save under "
                "~/AI-QA-Agent-Reports/<domain>/ after each audit, "
                "with coverage, changes, manual-review tasks and "
                "Md's contact card.",
                "Use Open Full Report / Export Report on the Audit "
                "view after a run."])
        else:  # Audit / Findings share the workbench
            view_host.content = audit_view
        page.update()

    nav_items = [("Audit", "PLAY_ARROW"), ("Projects", "FOLDER"),
                 ("Findings", "BUG_REPORT"), ("Reports", "DESCRIPTION"),
                 ("Journeys", "ROUTE"), ("Integrations", "EXTENSION"),
                 ("Settings", "SETTINGS")]
    sidebar = glass(ft.Column(
        [ft.Text("Workspace", size=16, weight=ft.FontWeight.BOLD,
                 color=INK)] +
        [ft.OutlinedButton(
            name + (" (roadmap)" if name in ("Journeys", "Integrations")
                    else ""),
            icon=getattr(ft.Icons, icon),
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=999)),
            on_click=lambda e, n=name: show_view(n))
         for name, icon in nav_items] +
        [ft.Text("Deterministic mode\nNo AI key needed", size=11,
                 color=MUTED)], spacing=10), padding=16, radius=24)
    layout = ft.Row([ft.Container(content=sidebar, width=210),
                     view_host], spacing=18, expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.START)
    page.add(ft.Stack([
        background,
        ft.Container(content=layout, expand=True,
                     padding=ft.Padding(left=22, top=22, right=22,
                                        bottom=22)),
    ], expand=True))
    update_scope()
    page.update()


def run_app():
    import flet as ft
    ft.run(main)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=f"{APP_NAME} Liquid Glass UI")
    ap.add_argument("--self-test", action="store_true",
                    help="Run an offline engine check and exit (no GUI)")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test())
    run_app()

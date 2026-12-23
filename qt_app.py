#!/usr/bin/env python3
"""
AI QA Agent — PySide6 (Qt Widgets) workspace UI (v0.8).

Default desktop window from v0.8: a professional Qt Widgets workbench
(sidebar navigation, findings table + detail pane, projects/history)
with a Liquid Glass QSS theme, reusing the exact same audit engine
(auditor.py + ai_qa/) and SQLite workspace as the Flet UI. The Flet
window (glass_app.py) stays as a fallback for one release
(`python desktop_app.py --flet`); the Tkinter window remains the
zero-dependency fallback (`--tkinter`).

Qt modules used: QtCore, QtGui, QtWidgets only (PySide6-Essentials,
LGPLv3). No GPL-only Qt add-on modules are imported or bundled — see
docs/QT-LGPL-COMPLIANCE.md.

Run from source:  python3 qt_app.py          (needs PySide6-Essentials)
Self-test:        python3 qt_app.py --self-test   (offline, no GUI)
Screenshot:       python3 qt_app.py --screenshot out.png
                  [--run-url https://example.com]
"""
import argparse
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import auditor
from desktop_app import (MAX_PAGES_CHOICES, default_output_dir,
                         export_reports, self_test)
from glass_app import category_status, filter_issues, score_colour, \
    score_label

APP_NAME = "AI QA Agent"
INK = "#14213d"
MUTED = "#5b6b8c"
ACCENT = "#4f46e5"
CATEGORY_COLOURS = {
    "Bugs": "#ef4444", "SEO": "#4f46e5", "GEO/AEO": "#a855f7",
    "Fonts": "#ec4899", "Performance": "#f59e0b", "Mobile": "#06b6d4",
    "Accessibility": "#22c55e", "Security": "#0ea5e9",
}
SEVERITY_COLOURS = {"critical": "#dc2626", "major": "#d97706",
                    "minor": "#64748b", "info": "#2563eb"}
NAV_ITEMS = ("Audit", "Projects", "Findings", "Reports",
             "Journeys (roadmap)", "Integrations (roadmap)", "Settings")

GLASS_QSS = """
QMainWindow { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
  stop:0 #fff7ed, stop:0.45 #eef4ff, stop:0.8 #e0f2fe, stop:1 #ede9fe); }
QWidget { color: #14213d; font-size: 13px; }
QFrame#card, QFrame#sidebar {
  background: rgba(255,255,255,0.62);
  border: 1px solid rgba(255,255,255,0.92); border-radius: 20px; }
QLabel#title { font-size: 24px; font-weight: 800; color: #14213d; }
QLabel#h2 { font-size: 17px; font-weight: 700; color: #14213d; }
QLabel#sub { color: #5b6b8c; font-size: 12px; }
QLabel#cardTitle { font-weight: 700; font-size: 14px; }
QLabel#chip { background: #e0e7ff; color: #4f46e5; border-radius: 10px;
  padding: 3px 10px; font-weight: 700; font-size: 11px; }
QListWidget#nav { background: transparent; border: none; font-size: 14px; }
QListWidget#nav::item { padding: 9px 12px; border-radius: 12px; }
QListWidget#nav::item:selected { background: rgba(79,70,229,0.16);
  color: #312e81; font-weight: 700; }
QListWidget#nav::item:hover { background: rgba(79,70,229,0.08); }
QLineEdit, QComboBox {
  background: rgba(255,255,255,0.85); border: 1px solid #d9def5;
  border-radius: 16px; padding: 9px 14px; font-size: 14px; }
QLineEdit:focus, QComboBox:focus { border: 2px solid #4f46e5; }
QPushButton {
  background: rgba(255,255,255,0.8); border: 1px solid #d9def5;
  border-radius: 16px; padding: 9px 16px; font-weight: 600; }
QPushButton:hover { background: rgba(255,255,255,0.95); }
QPushButton:disabled { color: #94a3b8; }
QPushButton#run {
  background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #4f46e5, stop:1 #06b6d4);
  color: white; border: none; font-size: 15px; font-weight: 800;
  padding: 12px 26px; }
QPushButton#run:disabled { background: #a5b4fc; }
QPushButton#whatsapp { background: #16a34a; color: white; border: none; }
QProgressBar { background: #dbeafe; border: none; border-radius: 5px;
  height: 9px; text-align: center; color: transparent; }
QProgressBar::chunk { border-radius: 5px;
  background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #4f46e5, stop:1 #06b6d4); }
QTableWidget { background: rgba(255,255,255,0.55); border: none;
  border-radius: 14px; gridline-color: rgba(148,163,184,0.25); }
QTableWidget::item { padding: 5px 7px; }
QTableWidget::item:selected { background: rgba(79,70,229,0.16);
  color: #14213d; }
QHeaderView::section { background: rgba(238,242,255,0.95); border: none;
  padding: 7px; font-weight: 700; color: #3730a3; }
QTextEdit#detail { background: rgba(20,33,61,0.96); color: #dbeafe;
  border: none; border-radius: 14px; font-family: monospace;
  font-size: 12.5px; padding: 12px; }
QTextEdit#plain { background: rgba(255,255,255,0.55); border: none;
  border-radius: 14px; padding: 12px; }
QSplitter::handle { background: transparent; width: 8px; }
"""


def issue_detail_rich(issue):
    """Full deep detail for the Qt detail pane (code/evidence/fix)."""
    lines = [auditor.issue_detail_text(issue)]
    if issue.get("ruleId"):
        lines.append(
            f"Rule {issue['ruleId']} v{issue.get('ruleVersion', '')} · "
            f"Status: {issue.get('status', '')} · Confidence: "
            f"{issue.get('confidence', '')}"
            + (f" · WCAG {issue['wcag']}" if issue.get("wcag") else "")
            + f" · Fingerprint {issue.get('fingerprint', '')}")
        lines.append(f"Expected: {issue.get('expected', '')}")
        lines.append(f"Observed: {issue.get('observed', '')}")
        for n, step in enumerate(issue.get("reproduction_steps") or [], 1):
            lines.append(f"Reproduce {n}: {step}")
    return "\n".join(lines)


def build_window():
    """Create (but do not exec) the main window. Imported lazily so
    --self-test and unit tests never need a display."""
    from PySide6.QtCore import (QObject, QRunnable, QRectF, Qt,
                                QThreadPool, Signal)
    from PySide6.QtGui import QColor, QFont, QPainter, QPen
    from PySide6.QtWidgets import (
        QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
        QLineEdit, QListWidget, QMainWindow, QMessageBox, QProgressBar,
        QPushButton, QSplitter, QStackedWidget, QTableWidget,
        QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget)

    class ScoreRing(QWidget):
        def __init__(self):
            super().__init__()
            self.score = None
            self.setFixedSize(150, 150)
            self.setAccessibleName("Health score ring")

        def set_score(self, score):
            self.score = score
            self.update()

        def paintEvent(self, _event):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            rect = QRectF(12, 12, 126, 126)
            p.setPen(QPen(QColor(226, 232, 240), 13, Qt.SolidLine,
                          Qt.RoundCap))
            p.drawArc(rect, 0, 360 * 16)
            if self.score is not None:
                p.setPen(QPen(QColor(score_colour(self.score)), 13,
                              Qt.SolidLine, Qt.RoundCap))
                p.drawArc(rect, 90 * 16,
                          -int(360 * 16 * self.score / 100))
                p.setPen(QColor(INK))
                p.setFont(QFont("Sans", 36, QFont.Bold))
                p.drawText(rect, Qt.AlignCenter, str(self.score))
                p.setFont(QFont("Sans", 11))
                p.setPen(QColor(MUTED))
                p.drawText(QRectF(12, 104, 126, 20), Qt.AlignCenter,
                           "/ 100")
            else:
                p.setPen(QColor(MUTED))
                p.setFont(QFont("Sans", 13, QFont.Bold))
                p.drawText(rect, Qt.AlignCenter, "No audit\nyet")

    class WorkerSignals(QObject):
        progress = Signal(str, float)
        done = Signal(object)
        error = Signal(str)

    class AuditWorker(QRunnable):
        """Runs the engine on QThreadPool; UI thread never blocks."""

        def __init__(self, url, max_pages, preset, cancel_event):
            super().__init__()
            self.signals = WorkerSignals()
            self.url, self.max_pages, self.preset = url, max_pages, preset
            self.cancel_event = cancel_event

        def run(self):
            try:
                domain = urlparse(
                    self.url if "://" in self.url
                    else "https://" + self.url).netloc
                result = auditor.run_audit(
                    self.url, max_pages=self.max_pages,
                    out_dir=str(default_output_dir(self.url)),
                    preset=self.preset,
                    project={"name": domain or self.url, "url": self.url},
                    cancel_event=self.cancel_event,
                    progress_callback=lambda msg, frac:
                        self.signals.progress.emit(msg, frac))
                self.signals.done.emit(result)
            except auditor.AuditError as e:
                self.signals.error.emit(str(e))
            except Exception as e:  # never crash the window
                self.signals.error.emit(
                    f"Something went wrong ({type(e).__name__}: {e}). "
                    "Please check the address and try again.")

    def card():
        f = QFrame()
        f.setObjectName("card")
        return f

    def label(text, name=None, wrap=True):
        lab = QLabel(text)
        if name:
            lab.setObjectName(name)
        lab.setWordWrap(wrap)
        return lab

    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(
                f"{APP_NAME} v{auditor.VERSION} — Qt Workspace")
            self.resize(1320, 900)
            self.setMinimumSize(920, 640)
            self.setStyleSheet(GLASS_QSS)
            self.result = None
            self.running = False
            self.cancel_event = threading.Event()
            self.pool = QThreadPool.globalInstance()
            self._filtered = []

            # ---------------- sidebar ----------------
            sidebar = QFrame()
            sidebar.setObjectName("sidebar")
            sidebar.setFixedWidth(232)
            sl = QVBoxLayout(sidebar)
            sl.setContentsMargins(16, 18, 16, 16)
            sl.setSpacing(10)
            logo = label("◆  AI QA Agent", "h2")
            sl.addWidget(logo)
            sl.addWidget(label(f"v{auditor.VERSION} · PySide6 (Qt)",
                               "sub"))
            self.nav = QListWidget()
            self.nav.setObjectName("nav")
            self.nav.addItems(list(NAV_ITEMS))
            self.nav.setAccessibleName("Workspace navigation")
            self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.nav.currentRowChanged.connect(self.show_view)
            sl.addWidget(self.nav, 1)
            sl.addWidget(label("Deterministic mode\nNo AI key needed",
                               "sub"))
            sl.addWidget(label(
                f"{auditor.CONTACT['email']}\n"
                f"{auditor.CONTACT['mobile']}", "sub"))

            self.stack = QStackedWidget()
            self.stack.addWidget(self._audit_view())       # 0 Audit
            self.stack.addWidget(self._projects_view())    # 1 Projects
            self.stack.addWidget(self._findings_hint())    # 2 Findings
            self.stack.addWidget(self._simple_view(
                "Reports",
                "HTML / Markdown / JSON reports save under "
                "~/AI-QA-Agent-Reports/<domain>/ after each audit, with "
                "coverage, changes, manual-review tasks and Md's "
                "contact card.\n\nUse Open Full Report / Export Report "
                "on the Audit view after a run."))          # 3 Reports
            self.stack.addWidget(self._simple_view(
                "Journeys — roadmap",
                "Not available yet, and never marked as passed. "
                "Journeys need reviewed steps + test data (Phase 4). "
                "The deterministic audit works fully without them."))
            self.stack.addWidget(self._simple_view(
                "Integrations — roadmap",
                "Google Search Console, PageSpeed field data, Ahrefs "
                "and AI connectors (OpenAI/Anthropic/Gemini/Ollama) "
                "are planned optional connectors — not connected. "
                "Credentials would go to the OS credential store, "
                "never logs. Deterministic mode needs no AI key."))
            self.stack.addWidget(self._settings_view())    # 6 Settings

            root = QWidget()
            rl = QHBoxLayout(root)
            rl.setContentsMargins(16, 16, 16, 16)
            rl.setSpacing(14)
            rl.addWidget(sidebar)
            rl.addWidget(self.stack, 1)
            self.setCentralWidget(root)
            self.nav.setCurrentRow(0)
            self._update_scope()

        # ---------------- views ----------------
        def _audit_view(self):
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setContentsMargins(2, 2, 2, 2)
            lay.setSpacing(12)

            head = card()
            hl = QVBoxLayout(head)
            hl.setContentsMargins(20, 16, 20, 16)
            hl.setSpacing(10)
            title_row = QHBoxLayout()
            titles = QVBoxLayout()
            titles.addWidget(label(APP_NAME, "title"))
            titles.addWidget(label(
                "Check any website like a QA engineer — bugs, SEO, "
                "fonts, speed, mobile & security at a glance.", "sub"))
            title_row.addLayout(titles, 1)
            chip = label(f"v{auditor.VERSION} · Qt Workspace", "chip",
                         wrap=False)
            title_row.addWidget(chip, 0, Qt.AlignTop)
            hl.addLayout(title_row)

            row = QHBoxLayout()
            row.setSpacing(10)
            self.url_field = QLineEdit("https://example.com")
            self.url_field.setPlaceholderText("https://your-website.com")
            self.url_field.setAccessibleName("Website address")
            self.url_field.returnPressed.connect(self.start_audit)
            self.preset_box = QComboBox()
            self.preset_box.addItems(
                ["Quick", "Standard", "Deep", "Custom"])
            self.preset_box.setCurrentText("Standard")
            self.preset_box.setAccessibleName("Audit preset")
            self.preset_box.currentTextChanged.connect(
                lambda _t: self._update_scope())
            self.pages_box = QComboBox()
            self.pages_box.addItems([c[0] for c in MAX_PAGES_CHOICES])
            self.pages_box.setCurrentIndex(3)
            self.pages_box.setAccessibleName("Pages to check")
            self.pages_box.currentTextChanged.connect(
                lambda _t: self._update_scope())
            self.run_button = QPushButton("▶  Run Audit")
            self.run_button.setObjectName("run")
            self.run_button.clicked.connect(self.start_audit)
            self.cancel_button = QPushButton("Cancel")
            self.cancel_button.setVisible(False)
            self.cancel_button.clicked.connect(self.cancel_event.set)
            row.addWidget(self.url_field, 1)
            row.addWidget(self.preset_box)
            row.addWidget(self.pages_box)
            row.addWidget(self.run_button)
            row.addWidget(self.cancel_button)
            hl.addLayout(row)
            self.scope_label = label("", "sub")
            hl.addWidget(self.scope_label)
            self.progress = QProgressBar()
            self.progress.setRange(0, 100)
            self.progress.setVisible(False)
            hl.addWidget(self.progress)
            self.status_label = label(
                "Paste a website address and press Run Audit.", "sub")
            hl.addWidget(self.status_label)
            lay.addWidget(head)

            # score + category cards
            mid = QHBoxLayout()
            mid.setSpacing(12)
            score_card = card()
            scl = QHBoxLayout(score_card)
            scl.setContentsMargins(16, 12, 16, 12)
            self.ring = ScoreRing()
            scl.addWidget(self.ring)
            info = QVBoxLayout()
            self.score_title = label("Your audit will appear here", "h2")
            self.score_meta = label(
                "Score ring, category cards and every issue with exact "
                "code location and fix steps.", "sub")
            self.sev_label = label("", "sub")
            info.addWidget(self.score_title)
            info.addWidget(self.score_meta)
            info.addWidget(self.sev_label)
            info.addStretch()
            scl.addLayout(info, 1)
            mid.addWidget(score_card, 3)

            grid_host = QWidget()
            grid = QGridLayout(grid_host)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(10)
            self.category_labels = {}
            for i, cat in enumerate(auditor.CATEGORIES):
                c = card()
                cl = QVBoxLayout(c)
                cl.setContentsMargins(14, 10, 14, 10)
                cl.setSpacing(2)
                top = QHBoxLayout()
                dot = QLabel("●")
                dot.setStyleSheet(
                    f"color:{CATEGORY_COLOURS[cat]}; font-size:15px;")
                top.addWidget(dot)
                top.addWidget(label(cat, "cardTitle"))
                top.addStretch()
                cl.addLayout(top)
                sub = label("—", "sub")
                cl.addWidget(sub)
                self.category_labels[cat] = sub
                grid.addWidget(c, i // 4, i % 4)
            mid.addWidget(grid_host, 5)
            lay.addLayout(mid)

            # filters
            frow = QHBoxLayout()
            frow.setSpacing(10)
            self.search_field = QLineEdit()
            self.search_field.setPlaceholderText(
                "Search issues (code, URL, keyword)…")
            self.search_field.setAccessibleName("Search issues")
            self.search_field.textChanged.connect(
                lambda _t: self._render_findings())
            self.category_filter = QComboBox()
            self.category_filter.addItems(
                ["All categories"] + list(auditor.CATEGORIES))
            self.severity_filter = QComboBox()
            self.severity_filter.addItems(
                ["All severities", "Critical", "Major", "Minor", "Info"])
            self.status_filter = QComboBox()
            self.status_filter.addItems(
                ["All statuses", "Confirmed", "Candidate",
                 "Intermittent", "Inconclusive"])
            for box in (self.category_filter, self.severity_filter,
                        self.status_filter):
                box.currentTextChanged.connect(
                    lambda _t: self._render_findings())
            frow.addWidget(self.search_field, 2)
            frow.addWidget(self.category_filter, 1)
            frow.addWidget(self.severity_filter, 1)
            frow.addWidget(self.status_filter, 1)
            lay.addLayout(frow)
            self.count_label = label("", "sub")
            lay.addWidget(self.count_label)

            # findings table + detail pane
            split = QSplitter(Qt.Horizontal)
            self.table = QTableWidget(0, 5)
            self.table.setHorizontalHeaderLabels(
                ["Rule", "Severity", "Category", "Finding", "Status"])
            self.table.setSelectionBehavior(QTableWidget.SelectRows)
            self.table.setSelectionMode(QTableWidget.SingleSelection)
            self.table.setEditTriggers(QTableWidget.NoEditTriggers)
            self.table.setSortingEnabled(True)
            self.table.verticalHeader().setVisible(False)
            self.table.setAccessibleName("Findings table")
            header = self.table.horizontalHeader()
            header.setStretchLastSection(False)
            self.table.setColumnWidth(0, 92)
            self.table.setColumnWidth(1, 92)
            self.table.setColumnWidth(2, 118)
            self.table.setColumnWidth(4, 104)
            header.setSectionResizeMode(3, header.ResizeMode.Stretch)
            self.table.itemSelectionChanged.connect(self._show_detail)
            self.detail = QTextEdit()
            self.detail.setObjectName("detail")
            self.detail.setReadOnly(True)
            self.detail.setAccessibleName("Issue detail")
            self.detail.setPlainText(
                "Select a finding to see its exact page, element, code "
                "snippet, evidence, why it matters and fix steps.")
            split.addWidget(self.table)
            split.addWidget(self.detail)
            split.setSizes([700, 460])
            split.setMinimumHeight(190)
            lay.addWidget(split, 1)

            self.coverage_label = label("", "sub")
            lay.addWidget(self.coverage_label)

            # actions + contact footer
            arow = QHBoxLayout()
            arow.setSpacing(10)
            self.open_button = QPushButton("Open Full Report")
            self.open_button.setEnabled(False)
            self.open_button.clicked.connect(self.open_report)
            self.export_button = QPushButton("Export Report")
            self.export_button.setEnabled(False)
            self.export_button.clicked.connect(self.export_report)
            self.copy_button = QPushButton("Copy issue detail")
            self.copy_button.setEnabled(False)
            self.copy_button.clicked.connect(self.copy_detail)
            arow.addWidget(self.open_button)
            arow.addWidget(self.export_button)
            arow.addWidget(self.copy_button)
            arow.addStretch()
            lay.addLayout(arow)
            lay.addWidget(self._contact_card())
            return page

        def _contact_card(self):
            c = auditor.contact_links()
            box = card()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(18, 8, 18, 8)
            lay.setSpacing(4)
            title = label("Get these bugs fixed", "h2")
            title.setAlignment(Qt.AlignCenter)
            lay.addWidget(title)
            who = label(
                f"{c['name']} — {c['role']} · {c['email']} · "
                f"{c['mobile']}", "sub")
            who.setAlignment(Qt.AlignCenter)
            who.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(who)
            price = label(c["pricing"], "sub")
            price.setAlignment(Qt.AlignCenter)
            lay.addWidget(price)
            row = QHBoxLayout()
            row.setSpacing(10)
            self.email_button = QPushButton("✉  Email Md")
            self.email_button.clicked.connect(
                lambda: self._open_contact("mailto"))
            self.call_button = QPushButton(f"📞  Call {c['mobile']}")
            self.call_button.clicked.connect(
                lambda: self._open_contact("tel"))
            self.wa_button = QPushButton("💬  WhatsApp")
            self.wa_button.setObjectName("whatsapp")
            self.wa_button.clicked.connect(
                lambda: self._open_contact("whatsapp_url"))
            row.addStretch()
            row.addWidget(self.email_button)
            row.addWidget(self.call_button)
            row.addWidget(self.wa_button)
            row.addStretch()
            lay.addLayout(row)
            return box

        def _open_contact(self, key):
            result = self.result or {}
            links = auditor.contact_links(
                result.get("final_url", ""), result.get("score"),
                result.get("issues"))
            webbrowser.open(links[key])

        def _projects_view(self):
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setSpacing(12)
            lay.addWidget(label("Projects", "title"))
            lay.addWidget(label(
                "Every audit is saved to the local SQLite workspace. "
                "Double-click a project to load its URL; re-running "
                "compares findings by fingerprint (new / still "
                "present / resolved only after a comparable recheck).",
                "sub"))
            self.projects_table = QTableWidget(0, 5)
            self.projects_table.setHorizontalHeaderLabels(
                ["Project", "URL", "Last score", "Open findings",
                 "Last run"])
            self.projects_table.setSelectionBehavior(
                QTableWidget.SelectRows)
            self.projects_table.setEditTriggers(
                QTableWidget.NoEditTriggers)
            self.projects_table.verticalHeader().setVisible(False)
            self.projects_table.horizontalHeader() \
                .setStretchLastSection(True)
            self.projects_table.cellDoubleClicked.connect(
                self._load_project)
            lay.addWidget(self.projects_table, 1)
            refresh = QPushButton("Refresh projects")
            refresh.clicked.connect(self._refresh_projects)
            lay.addWidget(refresh)
            self._refresh_projects()
            return page

        def _refresh_projects(self):
            projects = []
            try:
                from ai_qa import Store
                store = Store()
                projects = store.list_projects()
                store.close()
            except Exception:
                projects = []
            self._projects = projects
            self.projects_table.setRowCount(len(projects))
            for r, pr in enumerate(projects):
                values = [pr.get("name", ""), pr.get("url", ""),
                          "-" if pr.get("last_score") is None
                          else str(pr["last_score"]),
                          str(pr.get("open_findings", 0)),
                          pr.get("last_run_at") or "-"]
                for c, val in enumerate(values):
                    self.projects_table.setItem(
                        r, c, QTableWidgetItem(str(val)))

        def _load_project(self, row, _col):
            if 0 <= row < len(getattr(self, "_projects", [])):
                self.url_field.setText(self._projects[row].get("url", ""))
                self.nav.setCurrentRow(0)

        def _findings_hint(self):
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setSpacing(12)
            lay.addWidget(label("Findings", "title"))
            lay.addWidget(label(
                "The findings workbench lives on the Audit view: "
                "search/filter by keyword, category, severity and "
                "status, then select any row for exact location, code "
                "snippet, evidence and fix steps.", "sub"))
            go = QPushButton("Open findings workbench")
            go.clicked.connect(lambda: self.nav.setCurrentRow(0))
            lay.addWidget(go)
            lay.addStretch()
            return page

        def _simple_view(self, title, body):
            page = QWidget()
            lay = QVBoxLayout(page)
            lay.setSpacing(12)
            lay.addWidget(label(title, "title"))
            box = card()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 16, 20, 16)
            bl.addWidget(label(body))
            lay.addWidget(box)
            lay.addStretch()
            return page

        def _settings_view(self):
            c = auditor.contact_links()
            return self._simple_view(
                "Settings",
                "Deterministic mode: ON — full audit with no AI key.\n"
                "UI: PySide6 (Qt Widgets) Liquid Glass theme; Flet UI "
                "kept as fallback for one release "
                "(python desktop_app.py --flet), Tkinter as "
                "zero-dependency fallback (--tkinter).\n"
                "Qt licence: PySide6-Essentials under LGPLv3; only "
                "QtCore/QtGui/QtWidgets used, no GPL-only modules. "
                "See docs/QT-LGPL-COMPLIANCE.md.\n"
                "Workspace history: ~/AI-QA-Agent-Reports/workspace.db "
                "(local SQLite, no secrets stored).\n"
                "Notifications: roadmap, opt-in only. Nothing is "
                "emailed automatically.\n"
                f"Contact Md: {c['email']} · {c['mobile']} · "
                f"{c['pricing']}")

        def show_view(self, row):
            if row == 1:
                self._refresh_projects()
            self.stack.setCurrentIndex(row)

        # ---------------- audit actions ----------------
        def _max_pages(self):
            return dict(MAX_PAGES_CHOICES).get(
                self.pages_box.currentText(), 10)

        def _update_scope(self):
            self.scope_label.setText(
                f"Scope preview: {self.preset_box.currentText()} "
                f"preset · homepage + up to {self._max_pages()} inner "
                "page(s) · same-host crawl · read-only (no login, no "
                "form submission) · deterministic mode, no AI key "
                "needed")

        def start_audit(self):
            if self.running:
                return
            url = self.url_field.text().strip()
            if not url:
                QMessageBox.information(
                    self, APP_NAME,
                    "Please type a website address first, "
                    "e.g. https://example.com")
                return
            self.running = True
            self.cancel_event.clear()
            self.run_button.setEnabled(False)
            self.cancel_button.setVisible(True)
            self.open_button.setEnabled(False)
            self.export_button.setEnabled(False)
            self.progress.setVisible(True)
            self.progress.setValue(2)
            self.status_label.setText(f"Auditing {url} …")
            worker = AuditWorker(url, self._max_pages(),
                                 self.preset_box.currentText(),
                                 self.cancel_event)
            worker.signals.progress.connect(self._on_progress)
            worker.signals.done.connect(self._on_done)
            worker.signals.error.connect(self._on_error)
            self._worker = worker  # keep signals alive
            self.pool.start(worker)

        def _on_progress(self, message, fraction):
            self.status_label.setText(message)
            self.progress.setValue(int(max(0.0, min(1.0, fraction)) * 100))

        def _finish_running(self, message):
            self.running = False
            self.run_button.setEnabled(True)
            self.cancel_button.setVisible(False)
            self.progress.setVisible(False)
            self.status_label.setText(message)

        def _on_error(self, message):
            self._finish_running("Could not run the audit.")
            QMessageBox.warning(self, APP_NAME, message)

        def _on_done(self, result):
            self.result = result
            self.show_result(result)
            self._finish_running(
                "Audit complete. Full report saved to "
                f"{result['report_paths']['html']}")
            self._refresh_projects()

        def show_result(self, result):
            self.result = result
            score = result["score"]
            self.ring.set_score(score)
            counts = result["counts"]
            sev = {s: sum(1 for i in result["issues"]
                          if i["severity"] == s)
                   for s in ("critical", "major", "minor", "info")}
            self.score_title.setText(
                f"{score_label(score)} — {score}/100")
            self.score_meta.setText(
                f"{result['final_url']}\n{result.get('title') or ''}\n"
                f"HTTP {result['status']} · loaded in "
                f"{result['load_ms']} ms · "
                f"{len(result.get('pages') or [])} inner page(s) · "
                f"{counts['broken_links']} broken link(s) · "
                f"{counts['images']} images · {counts['forms']} forms")
            self.sev_label.setText(
                f"{sev['critical']} critical · {sev['major']} major · "
                f"{sev['minor']} minor · {sev['info']} info")
            by_cat = result.get("issues_by_category") or {}
            for cat in auditor.CATEGORIES:
                items = by_cat.get(cat) or []
                real = [i for i in items if i["severity"] != "info"]
                status, _colour = category_status(items)
                self.category_labels[cat].setText(
                    f"{len(real)} issue(s) · {status}" if real
                    else f"No issues · {status}")
            cov = result.get("coverage") or {}
            ch = (result.get("changes") or {}).get("summary") or {}
            plat = result.get("platform") or {}
            changes = (
                f"Changes since last run — new {ch.get('new', 0)}, "
                f"still present {ch.get('still_present', 0)}, resolved "
                f"{ch.get('resolved', 0)}, intermittent "
                f"{ch.get('intermittent', 0)}, inconclusive "
                f"{ch.get('inconclusive', 0)}."
                if ch else
                "First recorded run for this project — re-run later "
                "to see new / still-present / resolved changes.")
            self.coverage_label.setText(
                f"Workspace · Platform: {plat.get('platform', '-')} "
                f"({plat.get('confidence', '')}) · Pages crawled: "
                f"{cov.get('pages_crawled', '?')} · Rendering: "
                f"{cov.get('rendering', '')} · Severe confirmed: "
                f"{cov.get('severe_confirmed_failures', 0)}. {changes} "
                "Skipped checks are listed in the report with reasons "
                "and never counted as passed.")
            self.open_button.setEnabled(True)
            self.export_button.setEnabled(True)
            self._render_findings()

        def _render_findings(self):
            if not self.result:
                return
            filtered = filter_issues(
                self.result["issues"], self.search_field.text(),
                self.category_filter.currentText(),
                self.severity_filter.currentText(),
                self.status_filter.currentText())
            filtered = sorted(
                filtered,
                key=lambda i: auditor._SEV_ORDER.get(i["severity"], 9))
            self._filtered = filtered
            self.count_label.setText(
                f"Showing {len(filtered)} of "
                f"{len(self.result['issues'])} issue(s) — select any "
                "row for exact location, code & fix.")
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(filtered))
            for r, issue in enumerate(filtered):
                values = [issue.get("ruleId") or issue.get("id", ""),
                          issue["severity"].upper(),
                          issue["category"], issue["message"],
                          issue.get("status", "")]
                for c, val in enumerate(values):
                    item = QTableWidgetItem(str(val))
                    if c == 1:
                        item.setForeground(QColor(
                            SEVERITY_COLOURS.get(issue["severity"],
                                                 MUTED)))
                        item.setFont(QFont("Sans", 12, QFont.Bold))
                    if c == 0:
                        from PySide6.QtCore import Qt as _Qt
                        item.setData(_Qt.UserRole, r)
                    self.table.setItem(r, c, item)
            self.table.setSortingEnabled(True)
            if filtered:
                self.table.selectRow(0)
            else:
                self.detail.setPlainText(
                    "No issues match the current filters.")
                self.copy_button.setEnabled(False)

        def _selected_issue(self):
            row = self.table.currentRow()
            item = self.table.item(row, 0) if row >= 0 else None
            if item is not None:
                from PySide6.QtCore import Qt as _Qt
                idx = item.data(_Qt.UserRole)
                if isinstance(idx, int) and 0 <= idx < len(self._filtered):
                    return self._filtered[idx]
            return None

        def _show_detail(self):
            issue = self._selected_issue()
            if issue:
                self.detail.setPlainText(issue_detail_rich(issue))
                self.copy_button.setEnabled(True)

        def copy_detail(self):
            issue = self._selected_issue()
            if issue:
                from PySide6.QtWidgets import QApplication
                QApplication.clipboard().setText(
                    issue_detail_rich(issue))
                self.status_label.setText(
                    "Issue detail copied to clipboard.")

        def open_report(self):
            if self.result:
                webbrowser.open(
                    Path(self.result["report_paths"]["html"])
                    .resolve().as_uri())

        def export_report(self):
            if not self.result:
                return
            folder = QFileDialog.getExistingDirectory(
                self, "Choose a folder to save the report in")
            if folder:
                copied = export_reports(
                    self.result["report_paths"], folder)
                QMessageBox.information(
                    self, APP_NAME,
                    "Report saved:\n" + "\n".join(copied)
                    if copied else "No report files were found.")

    return MainWindow()


def run_app(argv=None, screenshot=None, run_url=None):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication(argv or sys.argv)
    app.setApplicationName(APP_NAME)
    window = build_window()
    window.show()
    if run_url:
        window.url_field.setText(run_url)
        QTimer.singleShot(250, window.start_audit)
        # Poll for completion, then screenshot/quit (verification mode).
        def _check():
            if not window.running and window.result:
                print(f"QT-AUDIT-OK score={window.result['score']} "
                      f"issues={len(window.result['issues'])} "
                      f"url={window.result['final_url']}")
                if screenshot:
                    window.grab().save(screenshot)
                    print(f"screenshot={screenshot}")
                app.quit()
            elif not window.running and not window.result:
                QTimer.singleShot(400, _check)
            else:
                QTimer.singleShot(400, _check)
        QTimer.singleShot(900, _check)
    elif screenshot:
        def _grab():
            window.grab().save(screenshot)
            print(f"screenshot={screenshot}")
            app.quit()
        QTimer.singleShot(700, _grab)
    return app.exec()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description=f"{APP_NAME} PySide6 (Qt Widgets) UI")
    ap.add_argument("--self-test", action="store_true",
                    help="Run an offline engine check and exit (no GUI)")
    ap.add_argument("--screenshot", metavar="PATH",
                    help="Render the window, save a PNG, exit")
    ap.add_argument("--run-url", metavar="URL",
                    help="Run a real audit on URL, then exit "
                         "(with --screenshot, captures the result)")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test())
    sys.exit(run_app(screenshot=args.screenshot, run_url=args.run_url))

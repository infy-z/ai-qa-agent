#!/usr/bin/env python3
"""
AI QA Agent — Desktop App (v0.8)

One-click website audit for non-technical users. The default window is
the PySide6 (Qt Widgets) workspace (qt_app.py); the Flet Liquid Glass
UI (glass_app.py, --flet) stays as fallback for one release and this
Tkinter window is the zero-dependency fallback (--tkinter). The audit
engine lives in auditor.py; these files are only windows around it.

Run from source:   python3 desktop_app.py
Self-test (no GUI): python3 desktop_app.py --self-test
Packaged builds (PyInstaller, see ai-qa-agent.spec) bundle this file as
the entry point; auditor.py is included as a module.
"""
import argparse
import queue
import shutil
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

import auditor

APP_NAME = "AI QA Agent"
CATEGORY_ORDER = auditor.CATEGORIES  # Bugs, SEO, GEO/AEO, Fonts, ...
SEVERITY_COLOURS = {"critical": "#c0392b", "major": "#d97706",
                    "minor": "#666666", "info": "#2563eb"}
MAX_PAGES_CHOICES = [("Homepage only", 0), ("Up to 3 pages", 3),
                     ("Up to 5 pages", 5), ("Up to 10 pages", 10),
                     ("Up to 20 pages", 20)]


def default_output_dir(url):
    """Where reports go: ~/AI-QA-Agent-Reports/<domain> (writable anywhere,
    unlike the app folder when packaged)."""
    from urllib.parse import urlparse
    domain = urlparse(url if "://" in url else "https://" + url).netloc
    return Path.home() / "AI-QA-Agent-Reports" / (domain or "site")


def export_reports(report_paths, destination):
    """Copy HTML/MD/JSON reports into destination. Returns copied paths."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    copied = []
    for key in ("html", "md", "json"):
        src = report_paths.get(key)
        if src and Path(src).is_file():
            target = destination / Path(src).name
            shutil.copyfile(src, target)
            copied.append(str(target))
    return copied


def self_test():
    """Offline check: audit a local HTML fixture, verify the engine and
    report generation work end to end. Prints OK, no GUI, no network."""
    fixture = """<!doctype html><html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Self Test Fixture Page For AI QA Agent</title>
<meta name="description" content="A tiny offline fixture used by the
desktop app self test to verify the audit engine works end to end.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700&display=swap">
</head><body><h1>Hello</h1><p>Fixture.</p>
<a href="#missing-section">Broken anchor</a>
<img src="IMG_1234.jpg">
</body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "index.html"
        page.write_text(fixture, encoding="utf-8")
        result = auditor.run_audit(str(page), max_pages=0,
                                   out_dir=str(Path(tmp) / "report"))
        assert isinstance(result["score"], int), "score missing"
        assert result["title"].startswith("Self Test Fixture"), \
            f"title parsing failed: {result['title']!r}"
        categories = {i["category"] for i in result["issues"]}
        assert "Bugs" in categories, "broken-anchor check did not fire"
        for path in result["report_paths"].values():
            assert Path(path).is_file(), f"report not generated: {path}"
        # 403 bot-protection classification (Shopify-style auth redirect)
        sev, _ = auditor.classify_link_status(
            "https://shop.example.com/customer_authentication/redirect", 403)
        assert sev == "info", "bot-protected 403 must not be a broken link"
    print(f"OK - AI QA Agent v{auditor.VERSION} desktop self-test passed "
          f"(score {result['score']}/100 on offline fixture, "
          f"{len(result['issues'])} issues, reports generated)")
    return 0


class AuditApp:
    """Tkinter window. Importing this module never creates a window;
    the GUI is built only when main() runs."""

    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.result = None
        self.events = queue.Queue()
        root.title(f"{APP_NAME} v{auditor.VERSION}")
        root.minsize(760, 560)
        self._build_widgets()
        self.root.after(100, self._poll_events)

    # ------------------------------------------------------------ layout
    def _build_widgets(self):
        tk, ttk = self.tk, self.ttk
        pad = {"padx": 12, "pady": 6}
        frame = ttk.Frame(self.root)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Check any website like a QA engineer",
                  font=("TkDefaultFont", 15, "bold")).pack(
                      anchor="w", **pad)
        ttk.Label(frame, text="Paste a website address and press Run Audit. "
                              "You get a health score and a plain-English "
                              "list of problems.").pack(anchor="w", padx=12)

        row = ttk.Frame(frame)
        row.pack(fill="x", **pad)
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(row, textvariable=self.url_var,
                                   font=("TkDefaultFont", 12))
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.insert(0, "https://example.com")
        self.url_entry.bind("<Return>", lambda _e: self.start_audit())
        self.run_button = ttk.Button(row, text="▶  Run Audit",
                                     command=self.start_audit)
        self.run_button.pack(side="right")

        row2 = ttk.Frame(frame)
        row2.pack(fill="x", padx=12)
        ttk.Label(row2, text="Pages to check:").pack(side="left")
        self.pages_var = tk.StringVar(value=MAX_PAGES_CHOICES[3][0])
        ttk.Combobox(row2, textvariable=self.pages_var, state="readonly",
                     width=16,
                     values=[label for label, _ in MAX_PAGES_CHOICES]
                     ).pack(side="left", padx=6)
        self.open_button = ttk.Button(row2, text="Open Full Report",
                                      command=self.open_report,
                                      state="disabled")
        self.open_button.pack(side="right", padx=(6, 0))
        self.export_button = ttk.Button(row2, text="Save / Export Report…",
                                        command=self.export_report,
                                        state="disabled")
        self.export_button.pack(side="right")

        self.progress = ttk.Progressbar(frame, mode="determinate",
                                        maximum=100)
        self.progress.pack(fill="x", **pad)
        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(frame, textvariable=self.status_var).pack(anchor="w",
                                                            padx=12)

        score_row = ttk.Frame(frame)
        score_row.pack(fill="x", padx=12, pady=(4, 0))
        self.score_var = tk.StringVar(value="")
        self.score_label = tk.Label(score_row, textvariable=self.score_var,
                                    font=("TkDefaultFont", 30, "bold"))
        self.score_label.pack(side="left")
        self.summary_var = tk.StringVar(value="")
        ttk.Label(score_row, textvariable=self.summary_var,
                  wraplength=520, justify="left").pack(
                      side="left", padx=12, anchor="w")

        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(tree_frame, columns=("severity", "issue"),
                                 show="tree headings")
        self.tree.heading("#0", text="Category")
        self.tree.heading("severity", text="Severity")
        self.tree.heading("issue", text="Issue")
        self.tree.column("#0", width=170, stretch=False)
        self.tree.column("severity", width=90, stretch=False)
        self.tree.column("issue", width=560)
        for sev, colour in SEVERITY_COLOURS.items():
            self.tree.tag_configure(sev, foreground=colour)
        self.tree.tag_configure("category",
                                font=("TkDefaultFont", 10, "bold"))
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ------------------------------------------------------------ actions
    def _max_pages(self):
        return dict(MAX_PAGES_CHOICES).get(self.pages_var.get(), 10)

    def start_audit(self):
        url = self.url_var.get().strip()
        if not url:
            self._show_error("Please type a website address first, "
                             "e.g. https://example.com")
            return
        self.run_button.configure(state="disabled")
        self.open_button.configure(state="disabled")
        self.export_button.configure(state="disabled")
        self.score_var.set("")
        self.summary_var.set("")
        self.tree.delete(*self.tree.get_children())
        self.progress.configure(value=0)
        self.status_var.set(f"Auditing {url} ...")
        max_pages = self._max_pages()

        def worker():
            try:
                result = auditor.run_audit(
                    url, max_pages=max_pages,
                    out_dir=str(default_output_dir(url)),
                    progress_callback=lambda msg, frac: self.events.put(
                        ("progress", msg, frac)))
                self.events.put(("done", result))
            except auditor.AuditError as e:
                self.events.put(("error", str(e)))
            except Exception as e:  # never crash the window
                self.events.put(("error",
                                 f"Something went wrong ({type(e).__name__}: "
                                 f"{e}). Please check the address and "
                                 "try again."))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    _, message, fraction = event
                    self.status_var.set(message)
                    if fraction is not None:
                        self.progress.configure(
                            value=max(0, min(100, fraction * 100)))
                elif event[0] == "done":
                    self._show_result(event[1])
                elif event[0] == "error":
                    self._show_error(event[1])
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _show_error(self, message):
        from tkinter import messagebox
        self.status_var.set("Could not run the audit.")
        self.progress.configure(value=0)
        self.run_button.configure(state="normal")
        messagebox.showerror(APP_NAME, message)

    def _show_result(self, result):
        self.result = result
        self.run_button.configure(state="normal")
        self.open_button.configure(state="normal")
        self.export_button.configure(state="normal")
        self.progress.configure(value=100)
        score = result["score"]
        colour = ("#15803d" if score >= 80 else
                  "#d97706" if score >= 50 else "#c0392b")
        self.score_label.configure(foreground=colour)
        self.score_var.set(f"{score}/100")
        counts = result["counts"]
        real = [i for i in result["issues"] if i["severity"] != "info"]
        self.summary_var.set(
            f"{result['final_url']}\n"
            f"{len(real)} issue(s) · {len(result.get('pages') or [])} inner "
            f"page(s) crawled · {counts['broken_links']} broken link(s) · "
            f"loaded in {result['load_ms']} ms")
        self.status_var.set("Audit complete. Full report saved to "
                            f"{result['report_paths']['html']}")
        by_category = result.get("issues_by_category") or {}
        if not result["issues"]:
            self.tree.insert("", "end", text="✅ No issues found",
                             values=("", "This pass found no problems."))
        for category in CATEGORY_ORDER:
            items = by_category.get(category) or []
            if not items:
                continue
            parent = self.tree.insert(
                "", "end", text=f"{category} ({len(items)})",
                values=("", ""), tags=("category",), open=True)
            for issue in sorted(
                    items,
                    key=lambda i: auditor._SEV_ORDER.get(i["severity"], 9)):
                self.tree.insert(parent, "end", text="",
                                 values=(issue["severity"].upper(),
                                         issue["message"]),
                                 tags=(issue["severity"],))

    def open_report(self):
        if self.result:
            webbrowser.open(Path(
                self.result["report_paths"]["html"]).resolve().as_uri())

    def export_report(self):
        if not self.result:
            return
        from tkinter import filedialog, messagebox
        destination = filedialog.askdirectory(
            title="Choose a folder to save the report in")
        if not destination:
            return
        copied = export_reports(self.result["report_paths"], destination)
        messagebox.showinfo(
            APP_NAME,
            "Report saved:\n" + "\n".join(copied) if copied
            else "No report files were found to copy.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=f"{APP_NAME} desktop app")
    ap.add_argument("--self-test", action="store_true",
                    help="Run an offline engine check and exit (no GUI)")
    ap.add_argument("--tkinter", action="store_true",
                    help="Use the classic Tkinter UI instead of Qt")
    ap.add_argument("--flet", action="store_true",
                    help="Use the Flet Liquid Glass UI (v0.7 fallback)")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.flet and not args.tkinter:
        try:
            import glass_app
            glass_app.run_app()
            return 0
        except ImportError:
            print("Flet is not installed; opening the classic UI. "
                  "For the Liquid Glass UI: pip install flet",
                  file=sys.stderr)
    if not args.tkinter and not args.flet:
        try:
            import qt_app
            return qt_app.run_app()
        except ImportError:
            print("PySide6 is not installed; opening the classic UI. "
                  "For the Qt workspace: pip install PySide6-Essentials",
                  file=sys.stderr)
    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter is not available in this Python install. "
              "Use the CLI instead: python3 auditor.py https://example.com",
              file=sys.stderr)
        return 2
    root = tk.Tk()
    AuditApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

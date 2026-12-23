# ✨ AI QA Agent v0.8.0 — PySide6 Qt Workspace

**Audit any website like a QA engineer — bugs, technical SEO, fonts &
performance, with the exact code location of every issue, project
history and verified rechecks.** Free desktop app for Windows, macOS
and Linux. No command line, no Python, no signup, **no AI key needed**
(deterministic mode).

Paste a website address, pick Quick/Standard/Deep, press **Run Audit**,
and read the score ring + category glass cards at a glance. Every
finding shows rule ID, status, confidence, expected vs observed, exact
page/element/code snippet, evidence and fix steps. Re-run later to see
what is new, still present, or **resolved — verified by recheck**.

## ⬇️ Download

| Your system | File | How to run |
|---|---|---|
| 🪟 Windows | `AI-QA-Agent-Windows.zip` | Unzip, open the folder, double-click `AI-QA-Agent.exe`. SmartScreen? **More info → Run anyway** (unsigned) |
| 🍎 macOS | `AI-QA-Agent-macOS.zip` | Unzip, open the app. Blocked? **System Settings → Privacy & Security → Open Anyway** |
| 🐧 Linux | `AI-QA-Agent-Linux.tar.gz` | Extract, then run `AI-QA-Agent/AI-QA-Agent` |

> 🍎 **macOS may appear shortly after Windows/Linux.** GitHub currently
> has a shortage of hosted Mac build machines, so Mac builds queue and
> can be cancelled before starting (this is why v0.5–v0.7 have no
> macOS file — the upload method was never the problem). Our workflow
> now pins `macos-15`, automatically falls back to `macos-15-intel`
> (runs on Apple Silicon via Rosetta), and auto-retries capacity
> cancellations. The macOS file attaches to this same release as soon
> as a Mac machine picks the job up. Full research:
> `docs/MACOS-BUILD-RESEARCH.md` in the repo.

## 🆕 What's new in v0.8.0

- **PySide6 (Qt Widgets) workspace UI** — the framework Md chose after
  a prototype comparison (Qt vs wxPython vs Flet): professional
  workbench, Qt Designer drag-and-drop future, battle-tested
  HiDPI/accessibility, Liquid Glass look kept
- **Findings table + detail pane** — sortable rule/severity/category/
  finding/status table; select any row for exact location, code
  snippet, evidence, why, fix steps; search/filter; copy detail
- **Projects/history in-app** — SQLite projects table, double-click
  to load; lifecycle/recheck/coverage unchanged from v0.7
- **Never freezes** — QThreadPool audit workers, live progress, cancel
- **Fallbacks kept one release** — Flet UI (`--flet`), Tkinter
  (`--tkinter`); engine/reports unchanged
- **Onedir packaging + LGPL compliance** — PySide6-Essentials only
  (QtCore/QtGui/QtWidgets), no GPL-only Qt modules, replaceable Qt
  libraries, attribution bundled (`docs/QT-LGPL-COMPLIANCE.md`)
- **macOS workflow fix** — macos-15 pin, Intel second attempt, capped
  auto-retry, tests on Linux only, pip cache (see note above)
- **81 offline tests** incl. Qt UI smoke tests; verified example.com
  audit through the Qt UI: 69/100, 20 issues

## 🧩 Features (complete list in README)

Bugs · technical SEO · GEO/AEO · fonts · performance · mobile ·
accessibility · security · exact code locations · projects/history ·
finding lifecycle + verified rechecks · coverage honesty · platform
packs · HTML/Markdown/JSON reports · contact Md in-app.

## 📬 Get these bugs fixed

**Md Zahid — AI QA & Technical SEO**
📧 zahidmd248@gmail.com · 📞 +91 9315102817 ·
💬 https://wa.me/919315102817
Done-for-you audit/fix from **₹4,999** · Monitoring **₹2,999/month**.

## ⬆️ Upgrading

Download the new file for your system and replace the old app.
Older versions stay downloadable:
https://github.com/infy-z/ai-qa-agent/releases
Full details: CHANGELOG.md, README.md, docs/QT-LGPL-COMPLIANCE.md,
docs/MACOS-BUILD-RESEARCH.md.

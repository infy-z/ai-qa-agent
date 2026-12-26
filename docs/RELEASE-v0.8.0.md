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
| 🍎 **macOS — Apple Silicon** (M1/M2/M3/M4) | `AI-QA-Agent-macOS-AppleSilicon.zip` | Unzip, open the app. Blocked? **System Settings → Privacy & Security → Open Anyway** |
| 🍎 **macOS — Intel** | `AI-QA-Agent-macOS-Intel.zip` | Unzip, open the app. Blocked? **System Settings → Privacy & Security → Open Anyway** |
| 🐧 Linux | `AI-QA-Agent-Linux.tar.gz` | Extract, then run `AI-QA-Agent/AI-QA-Agent` |

> 🍎 **Two macOS packages — Intel and Apple Silicon.** This release
> builds **both** architectures as separate, clearly named downloads:
> `AI-QA-Agent-macOS-AppleSilicon.zip` (arm64, for M1/M2/M3/M4 Macs)
> and `AI-QA-Agent-macOS-Intel.zip` (x86_64, for Intel Macs). Each is
> built on a matching Mac machine and architecture-verified in CI.
>
> **Which Mac file do I need?** Apple menu  → **About This Mac** →
> **Chip**: if it says **Apple M1/M2/M3/M4** (or later) download
> **Apple Silicon**; if it says **Intel** download **Intel**.
> (The Intel build can also run on Apple Silicon through Rosetta,
> but the native Apple Silicon build is faster — use that one.)
>
> The macOS files may appear shortly after Windows/Linux: GitHub
> currently has a shortage of hosted Mac build machines, so Mac
> builds queue and can be cancelled before starting (this is why
> v0.5–v0.7 have no macOS file — the upload method was never the
> problem). Our workflow auto-retries capacity cancellations for
> either/both Mac jobs, and each macOS file attaches to this same
> release as soon as its Mac machine picks the job up. Full
> research: `docs/MACOS-BUILD-RESEARCH.md` in the repo.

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
- **macOS Intel + Apple Silicon packages** — two always-on Mac jobs
  (`macos-15` arm64 → `AI-QA-Agent-macOS-AppleSilicon.zip`,
  `macos-15-intel` x86_64 → `AI-QA-Agent-macOS-Intel.zip`),
  architecture-verified, capped auto-retry for either/both,
  tests on Linux only, pip cache (see note above)
- **81 offline tests** incl. Qt UI smoke tests; verified example.com
  audit through the Qt UI: 69/100, 20 issues

## 🧩 Features (complete list in README)

Bugs · technical SEO · GEO/AEO · fonts · performance · mobile ·
accessibility · security · exact code locations · projects/history ·
finding lifecycle + verified rechecks · coverage reporting · platform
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

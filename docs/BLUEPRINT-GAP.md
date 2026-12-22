# Blueprint Gap Analysis — Phase 0 Inventory (v0.7.0)

Blueprint: `AI-QA-Product-Blueprint.md` (Md, 2026-12-22). This document
maps the actual repository to the blueprint, records the architecture
decision, and states honestly what v0.7.0 implements vs what is roadmap.
**Unsupported checks are never marked as passed** — they appear as
skipped with a reason in every report's coverage section.

## Inventory (before v0.7.0)

| Component | State at v0.6.0 |
|---|---|
| Audit engine | `auditor.py` (~2,900 lines, stdlib only): crawl, links, bugs, technical SEO, GEO/AEO, fonts, performance, mobile, accessibility basics, security headers, deep issue detail (exact location/snippet/evidence/why/fix), contact links |
| Desktop UI | `glass_app.py` (Flet 1.1.4 Liquid Glass), `desktop_app.py` Tkinter fallback |
| Reports | HTML (glass) / Markdown / JSON, contact card |
| Packaging | `flet pack` + GitHub Actions Windows/macOS/Linux, versioned releases |
| Tests | 61 offline unit tests |
| Persistence | None (reports on disk only) |
| Projects/history/lifecycle | None |
| Rule IDs/coverage counts | None (severity/category only) |

## Architecture decision

Blueprint §3 prefers TypeScript/React/Fastify/Tauri **but** says retain
existing languages where they already work and avoid rewriting working
components without demonstrated need (§14.7). The Python engine + Flet
desktop app already ships on Windows/macOS/Linux, so v0.7.0 keeps that
stack and implements the blueprint's structure as Python modules:

```
ai_qa/
  contracts.py      presets, lifecycle, fingerprints, manual tasks
  crawl.py          allowed hosts, scope preview
  rules.py          rule registry (ID/version/rationale/applicability)
  findings.py       grouping, lifecycle summary, run comparison
  persistence.py    SQLite projects/runs/findings/occurrences
  platform.py       Shopify/WordPress/static/SPA detection + packs
  accessibility.py  WCAG-mapped static checks (contrast, targets, labels)
  coverage.py       checked/passed/failed/skipped/inconclusive
  reports.py        coverage/changes/manual-task report sections
auditor.py          engine + CLI (compatibility entry point)
glass_app.py        Liquid Glass workspace UI
desktop_app.py      classic Tkinter fallback
```

## Gap table

| Blueprint section | Before | v0.7.0 (this release) | Roadmap |
|---|---|---|---|
| §2 Principles: deterministic, confirmed vs suspected vs skipped | Partial | ✅ status candidate/confirmed, confidence, skipped list with reasons | — |
| §5 Pipeline: project → discovery → rules → persist → recheck | Audit only | ✅ projects, presets, scope preview, cancel, SQLite persist, recheck comparison | Scheduler, template prioritisation |
| §6 Verification/evidence/lifecycle/fingerprint | Deep detail only | ✅ ruleId/version, expected/observed, reproduction steps, fingerprint, lifecycle candidate/confirmed/intermittent/resolved/accepted/inconclusive, occurrence grouping | Screenshot/trace evidence store |
| §7 Discovery/navigation | Crawl + broken links/anchors/redirects | ✅ + coverage/exclusions visible | Sitemap-vs-discovered diff view |
| §7 Functional browser QA | Console errors if Playwright | ⚠️ unchanged, marked skipped when unavailable | Journeys, forms with test data (Phase 4) |
| §7 Responsive/visual | Markup/CSS mobile checks | ⚠️ + coverage honesty | Viewport rendering, visual baselines (Phase 4) |
| §7 Accessibility | Alt/labels/H1/buttons | ✅ + WCAG mapping, inline contrast, touch-target hints, placeholder-only labels, manual-review tasks | axe-core/browser checks, keyboard traversal |
| §7 Performance | Static weight/blocking/compression/TTFB | ✅ + coverage/skipped CWV honesty | Lighthouse lab + field data connector |
| §7 Technical SEO | Deep (v0.6) | ✅ + rule IDs, platform packs | Rendered-vs-server HTML diff |
| §7 GEO/local | Schema/FAQ/llms.txt | ✅ unchanged + coverage | Citation monitoring via permitted sources (Phase 7) |
| §7 Shopify/WordPress/Static/SPA | None | ✅ deterministic detection + static packs (product schema/cart link/variant hint; PHP warnings/generator/permalinks; relative assets/favicon; SPA empty-HTML warning) | Cart/checkout/variant journeys with test config (Phase 5) |
| §8/§24 UI workspace | Single audit screen | ✅ left nav Projects/Audit/Findings/Reports/Journeys(roadmap)/Integrations(roadmap)/Settings, presets + scope preview + cancel, findings filter incl. status, coverage/changes card, empty/loading/error states | Trend charts, split finding detail, dark theme |
| §9 API/persistence | None | ✅ SQLite local (projects/runs/findings/occurrences), schema-versioned JSON (`schema_version: 2.0`) | HTTP API, hosted Postgres, job queue |
| §10/§23 Notifications | Contact card only | ⚠️ unchanged, opt-in roadmap stated in Settings | Email digests, thresholds, quiet hours |
| §11/§16 AI connectors | None (deterministic) | ✅ deterministic mode explicit; connectors shown as roadmap, no key needed | OpenAI/Anthropic/Gemini/Ollama adapters with OS credential store |
| §17 Browser matrix | Playwright Chromium optional | ⚠️ coverage states browsers/viewports actually used | Firefox/WebKit, emulation matrix |
| §19 Search connectors | None | ⚠️ shown skipped/roadmap in coverage + Settings | GSC, PageSpeed field data, Ahrefs (own access) |
| §20 Scoring/coverage | Score + category caps | ✅ per-category checked/passed/failed/skipped/inconclusive, severe confirmed shown separately, skipped excluded from denominators | Versioned scoring weights UI |
| §22 Optimal rechecks | Re-run whole audit | ✅ fingerprint comparison; resolved only after comparable recheck; inconclusive when page not comparable; intermittent on regression | Affected-pages-only recheck, scheduling |
| §12 Roadmap phases | Phases 0–1 partial | ✅ Phase 0 + Phase 1 reliable audit + Phase 2 breadth foundations + Phase 3 recheck/lifecycle foundations + Phase 5 static platform packs | Phases 3 (scheduling/notifications), 4 (journeys), 6 (clean-machine install tests), 7 (AI search insights) |
| §13 Quality gates | 61 unit tests | ✅ 73 tests incl. seeded-defect fixture recheck, persistence lifecycle, coverage, platform, presets | Browser matrix, benchmarks, e2e UI tests |

## Limitations (honest)

- Static HTTP/HTML audit by default: no rendered DOM, no Core Web
  Vitals, no keyboard/screen-reader verification — all listed as
  skipped/manual tasks, never passed.
- Location = page + element/selector + exact snippet; server source
  line numbers are unknowable from outside.
- Sampling caps (links, redirects, sitemap URLs) keep audits fast;
  coverage counts show what was actually checked.
- App is unsigned (~108 MB Flutter bundle): SmartScreen/Gatekeeper
  click-through documented in README.
- No AI key, account, or external service is required; nothing is
  uploaded. Read-only GET browsing only.

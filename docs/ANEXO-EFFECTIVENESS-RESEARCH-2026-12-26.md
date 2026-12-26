# Anexo - Debug Agent — Effectiveness Research
**Date:** 2026-12-26 · **Version audited:** v1.0.0 · **Repo:** github.com/infy-z/anexo-debug-agent
**Method:** 3 parallel agents — competitor/market (web, Dec 2026), technical codebase audit (read-only, file evidence), UX/onboarding/growth. Evidence-based, no hype.

## Executive Summary
Anexo does **not** win replacing Sentry/Datadog/PostHog in production (always-on cloud, 3am alerts, team history). It can win a narrower wedge: **local/staging/pre-prod debugging, privacy/air-gapped/client-site work, coding-agent context via MCP, spike-proof cost, BYOK any-model** — beside Sentry/PostHog free tier, not instead of it.

**Hard truth from codebase audit:** today Anexo is closer to a static-HTML website checker in a Tauri shell + well-tested but unwired Rust libraries, than the agentic workspace README claims. Live attach, BYOK sending, delivery, `.debugpack`/PDF, source-map symbolication, EWMA regression, Drain clustering of real logs, PID monitoring, anexo-cli are library-only/one-shot/absent in shipped UI. Worse, 3 P0 packaging bugs may break clean-machine use (below). Effectiveness is capped by **wiring + claim drift**, not missing algorithms.

UX blockers: unsigned binaries (SmartScreen/Gatekeeper), 107–159MB, no screenshot/GIF/demo above fold, 4-mode choice paralysis, MIT license (anyone can fork/sell — monetize services/convenience/new pro features, never gate existing code).

Fastest money: **services first** (₹4,999 done-for-you audit / ₹2,999/mo monitoring), product license second. No cloud = no natural subscription hook yet.

## Top 10 Ranked Improvements
| # | Improvement | Impact/Effort | Version |
|---|---|---|---|
|1|Fix P0 packaging: `list_projects` spawns system Python on unbundled shim (`src-tauri/src/lib.rs:101-127`, `tauri.conf.json:50-55`); CI PyInstaller bypasses spec, may omit `auditor`/`ai_qa` (`.github/workflows/release-desktop.yml:233-272`, smoke only --healthcheck); Playwright `chromium.launch()` no executable_path needs downloaded Chromium skipped in packaging (`auditor.py:584-620`) vs deps check verifying system Chrome never passed. Add packaged e2e smoke on clean fixture.|Critical / S|v1.1.0 hotfix|
|2|Make claims true: wire or relabel/hide attach, BYOK-send, delivery, debugpack/PDF, CLI, EWMA/Drain, SQLite WAL. BYOK currently stores key+preview, never sends; delivery plain-HTTP only, no TLS.|High / S relabel, M-L wire|v1.1.0|
|3|Remove SEO/GEO/font legacy checks at source, scrub before persist. Currently relabelled `Bugs`, written to report.json/SQLite pre-scrub (`auditor.py:2538-2620`). One redactor at export/persist (exports currently unredacted despite toggle).|High / M|v1.1.0|
|4|60-second demo mode + plain first screen: bundled broken page/log, 3 planted bugs, "See Anexo work"; one question URL/log/program, advanced modes deferred. Screenshot/GIF/60-90s video in README top, SHA256 checksums.|High / S-M|v1.1.0|
|5|Wire what exists: NDJSON sidecar supervisor, OTLP/MCP buffers → Telemetry UI (currently OTLP lines never appear, MCP get_findings reads empty buffer), `stack.rs` multi-lang parser.|High / M|v1.2.0|
|6|Real browser capture: console stack/location, pageerror, request/response/failure+timing/HAR, websockets, storage, multi-viewport, CWV, Playwright trace. Currently homepage only, console text first-5 truncated, static HTML treated as rendered truth (SPA false positives).|High / M-L|v1.2.0|
|7|Source maps end-to-end: discovery, VLQ decode, sourcesContent, open file/line, git blame correlation. Currently resolver always None.|High / M|v1.2.0|
|8|Sign builds + auto-updater: Apple Developer $99/yr notarize; SignPath Foundation free OSS for Windows (India ineligible for Azure Trusted Signing individual; OV ~$129-209/yr fallback). Tauri updater signed latest.json.|High / M (ops)|v1.2.0|
|9|Security hardening local servers: auth token, Origin/Host validation (DNS rebinding risk), real JSON parser, OTLP protobuf+gzip+metrics or clear rejection (real exporters default protobuf → garbage). MCP richer tools populated for Claude Code/Cursor one-click config.|High / M|v1.2.0|
|10|Root-cause with evidence: temporal/trace/change correlation, confidence, ruled-out hypotheses; fix clustering (404+500 merged, numbers stripped), EWMA over stored history not progress messages; score/coverage reporting (duplicate caps, passed=registry-failed). Session replay (rrweb) + authenticated journeys later.|Med-High / M-L|v2.0.0|

## Market Reality
- Free is competitor: PostHog 100k exceptions/mo free, Better Stack 100k free, Sentry 5k/1 user, Rollbar 5k. Paid entry: Rollbar $9/mo, GlitchTip $15, Sentry Team $26/mo, LogRocket $83-292 (replay), Datadog $46/traced host.
- AI root-cause pricing collapsing: Sentry Seer $40/contributor → usage $5 credit included Dec 2026; Datadog Bits ~$4-6.50/investigation; Cleric $700/mo entry; Resolve/Traversal enterprise.
- Users pay for: reliable capture/grouping/alerting, fix context (stack/breadcrumbs/source maps/release), team triage integrations, correlated signals, on-call, replay, AI saved senior time, compliance. Anexo covers parts of context/correlation/AI/cost-predictability only.
- MCP not moat alone (Sentry/BetterStack/Rollbar have it; Chrome DevTools MCP 56k stars). Defensible combo: desktop zero-ops + OTLP + clustering/EWMA + BYOK root-cause + local MCP + offline.
Sources: sentry.io/pricing, posthog.com/pricing, fixter.dev/blog/error-tracking-for-small-teams, fixter.dev/blog/datadog-pricing, agentpedia.codes/blog/best-ai-sre-incident-agents, axiobench.com/observability-industry-statistics

## What NOT to Build
Cloud observability platform / Datadog alternative / autonomous SRE / prod alerting-on-call; session-replay-first product (LogRocket/PostHog); mobile crash (Bugsnag); SEO/GEO/font scope (separate product); gating MIT features; cloud/team SaaS before 50+ active local users ask; ads; cold Product Hunt; Lemon Squeezy (signups closed, stopping 2027 per 2026 sources).

## Monetization Path
1. **Services now:** ₹4,999 audit, ₹2,999/mo monitoring, later ₹9,999 deep audit+fix verification. Razorpay/UPI for India.
2. **Pro license later:** $39 one-time launch $29 / ₹1,499 India PPP, or $49-99/yr solo test range anchored vs Rollbar $9/Sentry $26 — signed builds, auto-update, priority support, new pro features (team report sharing, regression history). Dodo Payments MoR 4%+40c (Indian individuals, UPI, license keys) for global; Polar/Paddle alternatives. Verify fees before committing.
3. **Team/open-core only if adoption:** $15-49/seat/mo, SSO/audit/self-hosted.
Note: niche pre-audience tool won't make license revenue month 1-3; services can in week 1-4 with outreach.

## 30-60-90 Day Roadmap
**Days 0-30 (v1.1 truth+demo):** Fix 3 P0 packaging bugs + packaged e2e, relabel unwired claims, remove legacy scope pre-persist, one redactor, demo mode, README screenshot/GIF/video/checksums/FAQ/known-limits, GitHub topics, Apple $99 + SignPath application, landing page services CTA, outreach 20-30 QA/founders with free sample finding.
**Days 31-60 (v1.2 wired debugger):** NDJSON supervisor, telemetry UI streaming, stack+source maps, real browser network/console/HAR, server auth + OTLP protobuf/gzip, MCP one-click configs, signing+updater shipped, DEV/DevHunt/awesome-list/winget/Homebrew tap/Reddit value posts, fix top friction from feedback. CI: actually run Python 89 + Rust anexo-core tests (currently excluded), fuzz parsers.
**Days 61-90 (validate willingness-to-pay):** Show HN after demo+signing, Dodo license page, timed test vs paste-logs-into-agent, 10 indie devs using MCP twice/week?, pre-pay test $49-99/yr, decide v2.0 scope (replay/journeys/correlation) only from user demand. Every release versioned, old kept, static banner only.

## Validation Questions
Will 10 devs install beside Sentry/PostHog free and use MCP twice/week? Does root-cause beat paste-into-Claude/Cursor timed? Will anyone pre-pay? Which segment pays for privacy (agency/fintech/health/AI-agent builders)? 2-minute setup for Next.js/FastAPI/Node with no OTel today?

### Sources (UX/growth)
10xdevrel.atharvashah.com/playbooks/developer-onboarding · pmsynapse.in/blog/time-to-value-devtools-onboarding-aha · swapfire.co/guides/product-hunt-vs-hacker-news · dev.to/edgrows/where-to-launch-a-developer-tool-in-2027 · costgoat.com/compare/code-signing · signpath.org/terms.html · whatsthestack.com/insights/merchant-of-record-for-india-founders · indie.pi3.in/tools/payments · indiegrowth.app/guides/pricing-an-indie-app

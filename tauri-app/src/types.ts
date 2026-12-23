export const PRODUCT = { name: "DebugAgent", tagline: "AI Debugging Workspace", formerly: "AI QA Agent" } as const;
export interface Issue { severity: string; category: string; message: string;
  page_url?: string; ruleId?: string; location?: Record<string, unknown>;
  evidence?: unknown; why?: string; fix_steps?: string[]; code_snippet?: string;
  expected?: string; observed?: string; reproduction_steps?: string[]; [k: string]: unknown; }
export interface AuditResult { score: number; final_url: string; status: number; title?: string;
  load_ms?: number; ttfb_ms?: number; issues: Issue[]; counts?: Record<string, number>;
  deep?: Record<string, any>; browser?: { console_errors?: string[]; browser_error?: string; screenshot?: string };
  pages_crawled?: { url: string; load_ms?: number }[]; telemetry?: any; audited_at?: string; }
export interface Provider { kind: string; model: string; base_url?: string | null; has_key: boolean; }
export const CATEGORIES = ["Bugs","Console","Network","Performance","Mobile","Accessibility","Security"];
// Debugging pivot 2026-12-23: marketing-audit categories removed from product;
// Python engine checks deprecated/hidden by sidecar filter, not deleted.
export const CONTACT = { name: "Md Zahid", email: "zahidmd248@gmail.com", mobile: "+91 9315102817" };
export const demoResult: AuditResult = {
  score: 69, final_url: "https://example.com/", status: 200, title: "Example Domain",
  load_ms: 313, ttfb_ms: 313, audited_at: new Date().toISOString(),
  counts: { links: 1, links_checked: 1, broken_links: 0, images: 0, forms: 0, buttons: 0 },
  browser: { console_errors: ["Failed to load resource: robots.txt 404 (demo evidence)"] },
  deep: { performance: { page_weight_sampled_bytes: 577000, request_estimate: 12, dom_elements: 128, compression: "gzip" },
          scripts: 3, stylesheets: 2 },
  pages_crawled: [{ url: "https://example.com/", load_ms: 313 }, { url: "https://example.com/about", load_ms: 840 }],
  issues: [
    { severity: "major", category: "Console", message: "Console error: checkout handler threw TypeError", page_url: "https://example.com/",
      why: "Users cannot complete checkout.", fix_steps: ["Open stack trace", "Fix null cart state", "Add regression test"],
      code_snippet: "at checkout (app.min.js:1:4821)", reproduction_steps: ["Open page", "Click checkout", "Observe console error"] },
    { severity: "minor", category: "Performance", message: "Large image hero.png (1.8 MB)", page_url: "https://example.com/",
      why: "Slow mobile load.", fix_steps: ["Convert to WebP", "Resize to display size"] },
    { severity: "minor", category: "Accessibility", message: "Image missing alt text", page_url: "https://example.com/" },
  ],
  telemetry: { log_events: [{ severity: "info", source: "audit", message: "Homepage loaded" },
                            { severity: "error", source: "console", message: "GET /robots.txt 404" }],
               clusters: [{ fingerprint: "get <url> <num>", count: 1, example: "GET /robots.txt 404" }] },
};

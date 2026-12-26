import { describe, expect, it } from "vitest";
import { CATEGORIES, CONTACT, MODES, PRODUCT, SCREENS, demoResult } from "./types";

describe("Anexo v1.1 frontend contracts", () => {
  it("is Anexo - Debug Agent v1.1.1 by Md Zahid / Fyntirix", () => {
    expect(PRODUCT.name).toBe("Anexo - Debug Agent");
    expect(PRODUCT.version).toBe("1.1.1");
    expect(PRODUCT.creator).toBe("Md Zahid");
    expect(PRODUCT.studio).toBe("Fyntirix");
  });
  it("has the Obsidian working screens after Boot", () => {
    expect([...SCREENS]).toEqual(["Launchpad", "Diagnostics", "Telemetry", "Reports", "Capabilities", "About"]);
  });
  it("has exactly the four Launchpad session modes", () => {
    expect(MODES.map(m => m.id)).toEqual(["web", "attach", "software", "logs"]);
  });
  it("labels unwired Live Attach as Preview, never as working", () => {
    const attach = MODES.find(m => m.id === "attach")!;
    expect(attach.label).toContain("Preview");
    expect(attach.hint).toContain("not wired");
  });
  it("has debugging categories only, nothing marketing-audit", () => {
    expect([...CATEGORIES]).toEqual(["Bugs", "Console", "Network", "Performance", "Mobile", "Accessibility", "Security"]);
  });
  it("shows Md contact approved for public display", () => {
    expect(CONTACT.email).toBe("zahidmd248@gmail.com");
    expect(CONTACT.mobile).toBe("+91 9315102817");
  });
  it("demo result carries debugging evidence", () => {
    expect(demoResult.browser?.console_errors?.length).toBeGreaterThan(0);
    expect(demoResult.telemetry.clusters.length).toBeGreaterThan(0);
    expect(demoResult.issues[0].reproduction_steps?.length).toBeGreaterThan(0);
  });
});

import { missingRequired } from "./api";
describe("dependency banner logic", () => {
  it("flags only missing required deps, not optional", () => {
    const r: any = { web_capture_ready: false, os: "linux", deps: [
      { id: "sidecar", status: "ok" }, { id: "browser", status: "missing" },
      { id: "python", status: "optional-missing" }] };
    expect(missingRequired(r).map((d: any) => d.id)).toEqual(["browser"]);
    expect(missingRequired(null)).toEqual([]);
  });
});

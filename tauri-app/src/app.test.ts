import { describe, expect, it } from "vitest";
import { CATEGORIES, CONTACT, demoResult } from "./types";

describe("tauri ui contracts", () => {
  it("has debugging categories only", () => {
    expect(CATEGORIES).toContain("Console");
    expect(CATEGORIES).not.toContain("SEO");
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

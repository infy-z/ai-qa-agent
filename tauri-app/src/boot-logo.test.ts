// No @types/node in this project (tsconfig types: vitest only); vitest
// runs these in Node, so the imports are real at test time.
// @ts-ignore -- node:fs types unavailable
import { readFileSync } from "node:fs";
// @ts-ignore -- node:path types unavailable
import { dirname, join } from "node:path";
// @ts-ignore -- node:url types unavailable
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

/* Regression guard for the v1.1.1 boot-logo bug: the boot screen used a
   1600px WebP from public/, which WebKitGTK (Linux) often cannot decode
   (broken-image icon) and which was only discovered after the JS bundle
   ran. The logo must stay a small bundled PNG, preloaded in index.html,
   and boot must not block on the sidecar/Python dependency probes. */
const here = dirname(fileURLToPath(import.meta.url));
const appTsx = readFileSync(join(here, "App.tsx"), "utf8");
const indexHtml = readFileSync(join(here, "..", "index.html"), "utf8");

describe("boot logo asset", () => {
  it("is a small PNG bundled under public/assets", () => {
    const png = readFileSync(join(here, "..", "public", "assets", "anexo-logo.png"));
    expect([...png.subarray(0, 8)]).toEqual(
      [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a],
    );
    // IHDR width/height: 176px = 2x the largest on-screen use (88px).
    expect(png.readUInt32BE(16)).toBe(176);
    expect(png.readUInt32BE(20)).toBe(176);
    expect(png.length).toBeLessThan(40_000);
  });

  it("is preloaded and shown by the pre-React splash in index.html", () => {
    expect(indexHtml).toContain('rel="preload" as="image"');
    expect(indexHtml).toContain('href="/assets/anexo-logo.png"');
    expect(indexHtml).toContain('id="boot-splash"');
    expect(indexHtml).toContain('src="/assets/anexo-logo.png"');
  });

  it("never references the old WebP logo in the frontend", () => {
    expect(appTsx).not.toMatch(/["']\/anexo-logo\.webp/);
    expect(indexHtml).not.toMatch(/["']\/anexo-logo\.webp/);
    expect(appTsx).toContain('const LOGO_SRC = "/assets/anexo-logo.png"');
  });

  it("boot does not await the dependency/provider probes", () => {
    expect(appTsx).not.toMatch(/await Promise\.all\(\[listProjects\(\), dependencyCheck/);
    expect(appTsx).toContain("void dependencyCheck().then(setDeps)");
    expect(appTsx).toContain("const proj = await listProjects()");
  });
});

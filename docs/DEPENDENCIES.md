# Anexo system check — bundled vs your system

On startup (and in Capabilities → System check, with Re-check) Anexo checks:

| Dependency | Bundled? | Needed for | If missing |
|---|---|---|---|
| Python capture sidecar (`anexo-sidecar`, PyInstaller onefile, Playwright driver inside) | **Yes** — Tauri `externalBin`, built per platform in CI (`build-sidecar.sh` / `.ps1`) | Web capture, live attach | Banner + reinstall guidance; package was built wrong |
| Chrome / Edge / Brave / Arc / Chromium | **No** — never downloaded | Web capture, live attach | Banner with install link per OS; set `ANEXO_BROWSER` for custom path |
| System Python 3 | No | Dev fallback only | Optional note; not needed with bundled sidecar |
| Playwright for system Python | Driver bundled in sidecar | Dev fallback only | Optional note (`pip install playwright`) |

Software/PID, log tail, OTLP :4318 and MCP :4319 work with none of the above.
That is why packages were ~6 MB before: the sidecar was built in CI but
`externalBin` was missing from `tauri.conf.json`, so it never shipped.
With the sidecar bundled, expect a materially larger package.

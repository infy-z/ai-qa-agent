# Contributing to Anexo — Debug Agent

Thanks for helping improve Anexo. Anexo is a local-first AI debugging
tool for websites, web applications and software, built by Md Zahid
(Fyntirix) with Doom.

## Ground rules

- **Debugging only.** SEO/GEO/font marketing-audit features do not belong
  in this repo; that is a separate later product.
- **Local-first.** No mandatory cloud backend, no telemetry phoning home,
  local servers bind `127.0.0.1` only.
- **Accuracy in results.** Skipped checks are reported as skipped, never
  counted as passed; a finding is resolved only after a comparable recheck.
- **Secrets stay secret.** BYOK keys live in the OS keychain; payloads are
  redacted and previewed before leaving the machine.
- **Every release stays downloadable.** Never delete or overwrite an old
  release's assets; ship improvements as a new version.

## Setup

Prerequisites: Node 22, Rust (stable), Python 3.12.

```bash
npm --prefix tauri-app ci
python3 tauri-app/scripts/generate-icons.py
npm --prefix tauri-app run tauri dev
```

## Checks (same gates as CI)

```bash
npm --prefix tauri-app run typecheck --if-present
npm --prefix tauri-app run lint --if-present
npm --prefix tauri-app test
cargo fmt --all --manifest-path tauri-app/src-tauri/Cargo.toml -- --check
cargo clippy --workspace --all-targets --manifest-path tauri-app/src-tauri/Cargo.toml -- -D warnings
cargo test --workspace --manifest-path tauri-app/src-tauri/Cargo.toml
```

## Platforms & packaging

Four platforms, one package each — do not add Linux `.deb`/`.rpm`/tarball
targets:

| Platform | Package | Runner |
|---|---|---|
| Windows x64 | NSIS `.exe` (+ `.msi`) | `windows-latest` |
| macOS Apple Silicon | `aarch64.dmg` | native ARM64 runner |
| macOS Intel | `x64.dmg` | `macos-15-intel` |
| Linux x64 | **single `.AppImage`** (`--bundles appimage`) | `ubuntu-22.04` |

Releases are cut by pushing a `v*.*.*` tag; see
`.github/workflows/release-desktop.yml`. Verify a release's assets with
`tauri-app/scripts/verify-release-assets.sh` before calling it complete —
all four platforms must be present, and Linux must be exactly one AppImage.

## Pull requests

1. Branch from the current development branch: `git checkout -b feature/my-fix`
2. Keep the change scoped; update README/CHANGELOG/docs when behaviour,
   packaging or platform support changes.
3. Run the checks above and describe what you verified in the PR.

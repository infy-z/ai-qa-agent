# Commit the v0.8 workflow files via Chrome (2 minutes)

Why: the GitHub App Muse uses has no `workflows` permission, so
pushing `.github/workflows/*` through the API returns
`403 Resource not accessible by integration` (verified 2026-12-23).
The v0.8 code is already pushed (commits `9d0952b`, `891aed9`);
only these two workflow files remain, ready locally at:

- `.github/workflows/build-desktop.yml` (replace existing)
- `.github/workflows/auto-retry-macos.yml` (new file)

## Steps (Md's Chrome, signed in to GitHub as infy-z)

1. Open https://github.com/infy-z/ai-qa-agent/blob/main/.github/workflows/build-desktop.yml
2. Click the pencil (Edit) icon, select all, delete, and paste the
   full contents of the local `build-desktop.yml`.
3. Commit message: `v0.8.0: PySide6 Qt build + macOS runner fix`
   — **the `v0.8.0` in the message is what triggers the release**:
   Windows/Linux attach to the v0.8.0 Release with notes from
   `docs/RELEASE-v0.8.0.md`, and the macOS job (macos-15, then
   macos-15-intel fallback) appends `AI-QA-Agent-macOS.zip` to the
   same release when a Mac machine picks it up.
4. Then create the second file: repo → Add file → Create new file →
   name `.github/workflows/auto-retry-macos.yml`, paste the local
   file contents, commit message:
   `Add capped auto-retry for macOS runner-capacity cancellations`
   (no version string needed for this one).

## Verify (Doom does this after the commit)

1. Actions tab → "Build Desktop App" run for the v0.8.0 commit:
   Test (Linux) → Build windows/ubuntu → Build macos-15.
2. macOS job leaves **Queued** and shows steps running = a Mac
   machine was assigned (capacity fix working). If it cancels with
   "not acquired by Runner", the Intel fallback job starts, and the
   auto-retry workflow re-runs failed jobs after 5 minutes
   (max 6 attempts).
3. Release page https://github.com/infy-z/ai-qa-agent/releases/tag/v0.8.0
   shows `AI-QA-Agent-Windows.zip`, `AI-QA-Agent-Linux.tar.gz`, and
   `AI-QA-Agent-macOS.zip` with sizes. Only then is macOS "fixed".
4. If GitHub Mac capacity stays unusable after retries: Codemagic
   free macOS minutes fallback (needs Md's signup; token entered in
   Codemagic secrets, never in chat) — see
   `docs/MACOS-BUILD-RESEARCH.md` §3(f).

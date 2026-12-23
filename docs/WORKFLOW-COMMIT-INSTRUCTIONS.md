# Commit the v0.8 workflow files via Chrome (2 minutes)

Why: the GitHub App Muse uses has no `workflows` permission, so
pushing `.github/workflows/*` through the API returns
`403 Resource not accessible by integration` (verified 2026-12-23).
The v0.8 code/docs are already pushed; only these two workflow
files remain, ready locally at:

- `.github/workflows/build-desktop.yml` (replace existing)
- `.github/workflows/auto-retry-macos.yml` (new file)

What the new workflow builds — **both Mac architectures, always,
as separate clearly named packages** (Md's requirement):

| Job | Runner | Architecture | Release asset |
|---|---|---|---|
| Build macOS (Apple Silicon arm64) | `macos-15` | arm64 | `AI-QA-Agent-macOS-AppleSilicon.zip` |
| Build macOS (Intel x86_64) | `macos-15-intel` | x86_64 | `AI-QA-Agent-macOS-Intel.zip` |

Each Mac job verifies its architecture (`uname -m` + `file` on the
built binary) and fails if wrong; fail-fast is off so one Mac pool
never blocks the other. The auto-retry workflow re-runs
capacity-cancelled jobs (either/both Mac jobs, capped at 6
attempts). Each asset appends to the Release without overwriting
its name/notes. Windows/Linux are unchanged.

## Steps (Md's Chrome, signed in to GitHub as infy-z)

1. Open https://github.com/infy-z/ai-qa-agent/blob/main/.github/workflows/build-desktop.yml
2. Click the pencil (Edit) icon, select all, delete, and paste the
   full contents of the local `build-desktop.yml`.
3. Commit message: `v0.8.0: PySide6 Qt build + macOS Intel and Apple Silicon packages`
   — **the `v0.8.0` in the message is what triggers the release**:
   Windows/Linux attach to the v0.8.0 Release with notes from
   `docs/RELEASE-v0.8.0.md` (which clearly lists both macOS Intel
   and macOS Apple Silicon packages and which Mac each is for), and
   the two macOS jobs append `AI-QA-Agent-macOS-AppleSilicon.zip`
   and `AI-QA-Agent-macOS-Intel.zip` to the same release.
4. Then create the second file: repo → Add file → Create new file →
   name `.github/workflows/auto-retry-macos.yml`, paste the local
   file contents, commit message:
   `Add capped auto-retry for macOS runner-capacity cancellations`
   (no version string needed for this one).

## Verify (Doom does this after the commit)

1. Actions tab → "Build Desktop App" run for the v0.8.0 commit:
   Test (Linux) → Build windows/ubuntu → Build macOS (Apple Silicon
   arm64) **and** Build macOS (Intel x86_64).
2. Each macOS job leaves **Queued** and shows steps running = a Mac
   machine was assigned; its "Verify runner architecture" and
   "Verify built binary architecture" steps pass with the right
   arch. If a job cancels with "not acquired by Runner", the
   auto-retry workflow re-runs failed jobs after 5 minutes
   (max 6 attempts).
3. Release page https://github.com/infy-z/ai-qa-agent/releases/tag/v0.8.0
   shows `AI-QA-Agent-Windows.zip`, `AI-QA-Agent-Linux.tar.gz`,
   **`AI-QA-Agent-macOS-AppleSilicon.zip`** and
   **`AI-QA-Agent-macOS-Intel.zip`** with sizes. Only then are the
   macOS downloads "fixed" — do not claim either exists before
   seeing it on the release.
4. If GitHub Mac capacity stays unusable after retries: Codemagic
   free macOS minutes fallback (needs Md's signup; token entered in
   Codemagic secrets, never in chat) — see
   `docs/MACOS-BUILD-RESEARCH.md` §3(f).

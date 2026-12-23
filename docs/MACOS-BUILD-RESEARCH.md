# macOS Build/Upload Research — AI QA Agent

Date: 2026-12-23 (IST)
Repo: https://github.com/infy-z/ai-qa-agent
Status: research only — no workflow edited, nothing pushed.

## 1. Verdict (root cause)

**The macOS package is not failing to upload. It is failing to start building.**

GitHub never assigns a Mac machine to our macOS job. The job sits in
**Queued** for about 15 minutes, then GitHub cancels it before a single step
runs, with:

```text
The job was not acquired by Runner of type hosted even after multiple attempts
Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times.
```

This is a GitHub-side shortage of hosted macOS (Apple Silicon / arm64)
runners, reported by many projects since early November 2026. It is **not**
caused by our file size, the `.app` bundle format, authentication, or the
upload destination. Evidence:

- v0.4.0 macOS zip (9.81 MB) built and attached to the Release successfully
  with exactly the same method — proving the pipeline itself works.
- v0.5.0 / v0.6.0 / v0.7.0: Windows (68.9 MB) and Linux (60.6 MB) jobs start
  immediately, succeed, and attach to the Release. Only the macOS job never
  gets a machine. If size/auth/upload were the problem, Windows/Linux assets
  would fail too, and the macOS job would fail *during* a step — instead it
  is cancelled with **zero steps run and no runner assigned**.
- Public reports describe the identical pattern since early Nov 2026:
  macOS jobs queue ~15 minutes, then cancel with the same two annotations;
  a runner-images maintainer confirmed jobs "are cancelled because no
  machine becomes available in time", a capacity problem, not an image
  fault. GitHub staff reportedly said more Macs are planned for January and
  service should return to normal over Jan–Feb 2027 (roughly, public repos).
  Sources: [capacity-constraints analysis](https://feedsmonitor.com/article/macos-jobs-stuck-behind-capacity-constraints-on-github-actions-what-f0b65e8685),
  [MacBuildCloud guide](https://macbuildcloud.com/guides/github-actions-macos-jobs-cancelled/),
  [SuperCI explainer, 22 Dec 2026](https://superci.dev/blog/job-was-not-acquired-by-runner-of-type-hosted),
  [example issue with queue data](https://github.com/RobertHabrich/dcmkit/issues/339).
- GitHub's own limits doc only warns that during high demand macOS jobs
  "may take longer to start"; the ~15-minute cancel is observed behaviour,
  not a documented setting. Raising `timeout-minutes` does **not** help —
  that clock starts only after a machine is assigned.

### Checking Md's provided information against our case

| Claim | True in general? | Our case |
|---|---|---|
| Git push rejects files >100 MB (warn >50 MB) | Yes — GitHub blocks >100 MiB in normal git history, browser upload ≤25 MiB | **Not our problem.** We never commit binaries to git. |
| `.app` is a folder; drag-drop upload chokes | Yes for manual uploads | **Not our problem.** CI zips the `.app` with `ditto -c -k --keepParent` before upload. |
| Auth: password vs PAT/SSH | Yes for terminal pushes | **Not our problem.** Actions uses the built-in `GITHUB_TOKEN` with `contents: write`; Windows/Linux assets attach with it. |
| Wrong upload spot; use Releases | Correct advice | **Already done.** Assets attach to GitHub Releases via `softprops/action-gh-release`. |
| Zip first, then upload | Correct advice | **Already done** (`AI-QA-Agent-macOS.zip`). |

Release-asset limits confirm size is a non-issue: each release asset may be
**under 2 GiB**, up to 1,000 assets per release, no total-size/bandwidth
limit. Our macOS zip would be roughly 60–110 MB — about 5% of the limit.
Sources: [GitHub file-size limits summary](https://invishosting.com/blog/github-file-size-limit),
[release asset limit](https://fast.io/resources/github-release-file-size-limit/).

## 2. Current workflow (verified locally)

`.github/workflows/build-desktop.yml`:

- Matrix `windows-latest` / `macos-latest` / `ubuntu-latest`,
  `fail-fast: false` (good — one OS failing does not cancel the others).
- Each job: checkout → Python 3.12 → pip install → unit tests →
  self-test → `flet pack desktop_app.py -n AI-QA-Agent -y` →
  package (macOS: `ditto` zip of `.app`) → upload artifact →
  attach to Release when commit message contains the version.
- `macos-latest` currently resolves to **macOS 26 on arm64** (3 vCPU M1,
  7 GB). Standard labels today: `macos-latest` / `macos-26` / `macos-15`
  (arm64), `macos-15-intel` / `macos-26-intel` (Intel x86_64, 4 vCPU,
  14 GB). `macos-14` was fully unsupported from 2 Nov 2026 and `macos-13`
  retired 4 Dec 2025 — **do not pin those**.
  Source: [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

Architecture consequence: a build on an arm64 runner produces an
**arm64-only** app (Apple Silicon Macs only; Intel Macs cannot run it —
Rosetta translates x86_64 → arm64, never the reverse). A build on an Intel
runner produces an x86_64 app that runs natively on Intel Macs and via
Rosetta 2 on Apple Silicon. Flet's own `flet build macos` can make a
universal bundle, but we use `flet pack` (PyInstaller), which builds for
the host architecture; PyInstaller `--target-arch universal2` needs every
native dependency to ship universal2 wheels, which must be verified per
dependency. Sources: [Flet macOS packaging](https://flet.dev/docs/publish/macos/),
[PyInstaller bootloader/arch notes](https://pyinstaller.org/en/v6.17.0/bootloader-building.html).

## 3. Options evaluated

### (a) Pin a different runner label
- `macos-15` (arm64): some users reported getting a runner immediately
  after switching from `macos-latest`; others hit the same error. Same
  hardware pool, different image queue — cheap to try, not guaranteed.
- `macos-15-intel` (x86_64): a different pool, sometimes also affected.
  Bonus: x86_64 app also runs on Apple Silicon via Rosetta, so one asset
  covers both Mac types (slightly slower on Apple Silicon). Intel labels
  are being retired long-term (after macOS 15 image retirement, ~2027).
- `macos-14` / `macos-13`: **gone** — never use.
- Larger runners `macos-latest-xlarge` (M2 Pro, $0.102/min) /
  `macos-latest-large` (Intel, $0.077/min): GitHub says these pools have
  headroom, **but** they require an organization on GitHub Team or
  Enterprise Cloud with a payment method, and are billed even in public
  repos. Md's repo is a personal account — not available without moving
  the repo to a paid org. Not recommended now.
  Sources: [larger runners guide](https://superci.dev/blog/github-actions-larger-runners),
  [macOS runner pricing](https://macci.dev/blog/github-actions-macos-pricing).

### (b) Split macOS into its own job/workflow
Recommended. Windows/Linux release should never wait on, or be marked
failed by, the scarce Mac pool. A separate macOS job (or workflow) can be
retried independently and attaches its asset to the same Release when it
eventually succeeds. Also: run the full test suite only on Linux; the
macOS job only needs build + self-test, reducing Mac minutes demanded.

### (c) Automatic retry
Two layers, both free:
1. **In-workflow second attempt job**: a `build-macos-retry` job with
   `needs: build-macos` and `if: always() && needs.build-macos.result != 'success'`
   on the alternate label (`macos-15-intel`). If the first job is cancelled
   for capacity, the retry queues on a different pool automatically.
2. **Auto re-run workflow**: a small `workflow_run`-triggered workflow with
   `permissions: actions: write` that calls
   `gh run rerun <id> --failed` when the build workflow concludes in
   failure, capped by `run_attempt` (e.g. max 6 attempts, then stop and
   notify). Re-runs are allowed up to 30 days / 50 re-runs per run and
   reuse the original commit. Add a sleep/backoff between attempts so we
   do not hammer the queue. Sources:
   [re-run failed jobs guide](https://feedsmonitor.com/article/how-to-re-run-only-the-failed-jobs-in-github-actions-web-cli-and-api-8dc15a9c03),
   [auto-retry workflow example](https://softwarefordays.com/post/github-actions-auto-retry/).
   Caution: cap attempts and only retry when the failure annotation matches
   runner-acquisition/cancelled, otherwise real code failures loop.

### (d) Reduce build time/size
Does not fix runner acquisition (job never starts), but good hygiene:
cache pip downloads (`actions/setup-python` cache), skip full tests on
macOS, keep one-file pack. Asset size (~60–110 MB) is far below the 2 GiB
release limit, so size reduction is optional polish, not a fix.

### (e) Self-hosted runner
Needs an actual Mac running the GitHub runner agent — Md has a Windows PC
and iPhone, no Mac. Buying/renting a Mac mini solely for this is not
justified while free options exist. Revisit only if macOS sales demand it.
Note: a self-hosted job can queue up to 24 hours instead of being
cancelled at ~15 minutes.

### (f) Alternative CI with macOS, upload asset to GitHub Release
Best fallback if GitHub capacity stays bad:
- **Codemagic**: 500 free macOS M2 minutes/month for individuals
  (some listings say 250 — verify at signup), then $0.095/min; Flutter-
  friendly, 1 concurrent build. Our build takes ~2–5 min, so free tier
  covers many releases. Needs account signup by Md; a GitHub token with
  contents write stored as a Codemagic secret to upload the zip to the
  Release (`gh release upload vX.Y.Z AI-QA-Agent-macOS.zip --clobber`).
- **CircleCI**: free credits exist but macOS executors burn credits fast
  (~200 credits/min); more setup.
- **Azure Pipelines**: 1 free hosted job / 1,800 min, but free grant needs
  a linked Azure subscription and new public projects are being retired.
- **Buildkite**: bring-your-own machines — no Mac, no help.
Sources: [free CI tiers compared](https://cicdcalculator.com/free-ci-cd-platforms),
[Codemagic vs others](https://usebugradar.com/blogs/bitrise-alternatives).

### (g) Cross-building from Linux/Windows
**Not possible** for our stack. PyInstaller is not a cross-compiler: a
macOS `.app` must be built on macOS; `flet build macos` likewise runs on
macOS only. The Windows PC cannot produce the Mac package.
Sources: [PyInstaller macOS packaging notes](https://vmarm.com/en/blog/articles/pyinstaller-macos-remote-build.html),
[Flet macOS packaging](https://flet.dev/docs/publish/macos/).

### (h) Signing / notarization / dmg / pkg
Not the current blocker. Unsigned zip works with the documented
Privacy & Security → Open Anyway step. Long-term, Apple Developer Program
($99/year) enables Developer ID signing + notarization so Gatekeeper
opens the app without warnings — worth it when selling to normal users,
and a signed `.dmg` looks more professional than a zip. Secrets
(certificate `.p12`, app-specific password) must live in CI secrets, never
in the repo. Source: [signing/notarization cost guide](https://macbase.app/blog/is-apple-developer-program-worth-it).

## 4. Recommended solution plan (ranked)

### Immediate (free, do first)
1. Change macOS label `macos-latest` → **`macos-15`** and split macOS
   into its own job with an automatic **second attempt on
   `macos-15-intel`** if the first does not succeed. The Intel fallback
   asset also runs on Apple Silicon via Rosetta, so users are covered
   either way; note architecture in release notes.
2. macOS job: build + self-test only (full tests stay on Linux), pip cache on.
3. Add the capped auto-retry workflow (max ~6 attempts with backoff) so a
   capacity-cancelled macOS job re-queues itself without Md clicking.
4. Keep releasing Windows/Linux immediately; macOS asset attaches to the
   same Release whenever its job succeeds. Release notes should say
   "macOS build may appear shortly after Windows/Linux" until capacity
   normalizes (expected Jan–Feb 2027 per GitHub staff reports).

Exact YAML diff (ready to apply — main agent/Md decide; workflow edits go
through Md's Chrome because the GitHub App lacks workflows permission):

```diff
     strategy:
       fail-fast: false
       matrix:
         include:
           - os: windows-latest
             artifact: AI-QA-Agent-Windows
-          - os: macos-latest
-            artifact: AI-QA-Agent-macOS
           - os: ubuntu-latest
             artifact: AI-QA-Agent-Linux
+  build-macos:
+    name: Build (macos-15)
+    runs-on: macos-15
+    steps: &macos-steps
+      - uses: actions/checkout@v4
+      - uses: actions/setup-python@v5
+        with:
+          python-version: "3.12"
+          cache: pip
+      - run: |
+          python -m pip install --upgrade pip
+          pip install -r requirements-dev.txt
+      - run: python desktop_app.py --self-test && python glass_app.py --self-test
+      - run: flet pack desktop_app.py -n AI-QA-Agent -y
+      - name: Package macOS app
+        shell: bash
+        run: |
+          mkdir -p release-assets
+          if [ -d "dist/AI-QA-Agent.app" ]; then
+            ditto -c -k --keepParent "dist/AI-QA-Agent.app" \
+              "release-assets/AI-QA-Agent-macOS.zip"
+          else
+            tar -czf "release-assets/AI-QA-Agent-macOS.tar.gz" \
+              -C dist AI-QA-Agent
+          fi
+          ls -la release-assets
+      - uses: actions/upload-artifact@v4
+        with:
+          name: AI-QA-Agent-macOS
+          path: release-assets/*
+          if-no-files-found: error
+      - name: Attach binary to GitHub Release
+        if: startsWith(github.ref, 'refs/tags/v') || contains(github.event.head_commit.message, 'v0.7.0')
+        uses: softprops/action-gh-release@v2
+        with:
+          tag_name: ${{ startsWith(github.ref, 'refs/tags/v') && github.ref_name || 'v0.7.0' }}
+          files: release-assets/*
+          fail_on_unmatched_files: true
+  build-macos-retry:
+    name: Build (macos-15-intel fallback)
+    needs: build-macos
+    if: always() && needs.build-macos.result != 'success'
+    runs-on: macos-15-intel
+    steps: *macos-steps
```

Notes on the diff: YAML anchors (`&macos-steps` / `*macos-steps`) are
supported by GitHub Actions. The retry job's release step must not
overwrite release notes — `softprops/action-gh-release` with only
`tag_name` + `files` appends the asset to the existing release. Verify
the version string in the `if:`/tag for each release as today. Also add
`concurrency` cancel-in-progress for non-release pushes so superseded
runs stop competing for scarce Mac runners.

Auto-retry workflow sketch (`.github/workflows/auto-retry-macos.yml`):

```yaml
name: Auto-retry macOS build
on:
  workflow_run:
    workflows: ["Build Desktop App"]
    types: [completed]
permissions:
  actions: write
jobs:
  retry:
    if: >
      github.event.workflow_run.conclusion == 'failure' &&
      github.event.workflow_run.run_attempt < 6
    runs-on: ubuntu-latest
    steps:
      - name: Wait, then re-run failed jobs
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          sleep 300
          gh run rerun ${{ github.event.workflow_run.id }} --failed \
            --repo ${{ github.repository }}
```

Risk: retrying genuine code failures — mitigate by checking job
annotations for "not acquired by Runner" before re-running, and the
attempt cap. Test on a manual dispatch before relying on it.

### Fallback (if GitHub Mac capacity stays unusable)
Codemagic free macOS minutes build the zip; upload to the GitHub Release
with a fine-grained token (contents: write, this repo only) stored in
Codemagic secrets. Requires Md to create the Codemagic account and token
— never share the token in chat; enter it in Codemagic's secret UI.

### Long-term
- Apple Developer Program ($99/yr): Developer ID sign + notarize +
  staple, ship signed `.dmg`; removes Gatekeeper friction for customers.
- Universal build: test `flet build macos` (universal by default) or
  PyInstaller `--target-arch universal2` once every native dependency is
  verified universal; until then label assets by architecture
  (`-macOS-arm64.zip` / `-macOS-intel.zip`) or ship the Intel/Rosetta one.
- Revisit larger runners only if repo moves to a paid org.

## 5. How to verify the fix

1. Trigger workflow (manual dispatch or release commit).
2. Actions tab: macOS job leaves Queued and shows steps running
   (runner assigned) — that alone proves capacity was the issue.
3. Release page: `AI-QA-Agent-macOS.zip` appears in Assets with size;
   download it, unzip, confirm `AI-QA-Agent.app` inside.
4. On any Mac: open app (Open Anyway if unsigned), run an audit.
   Check architecture: `file AI-QA-Agent.app/Contents/MacOS/*` shows
   arm64 (macos-15) or x86_64 (Intel fallback).

## 6. Bottom line for Md

Our upload method was already correct — zip, Releases, token auth, far
under size limits, and it worked for v0.4.0. GitHub simply has too few
Mac machines right now and cancels our macOS job before it starts. The
fix is to ask for a Mac in smarter ways: pin `macos-15`, auto-fallback to
the Intel pool, auto-retry with backoff, and keep Codemagic as a free
backup. No file-size, `.app`, or password change will help, because none
of those were ever the problem.

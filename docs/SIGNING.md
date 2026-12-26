# Windows code signing & SmartScreen — Anexo Debug Agent

Status (2026-12-26): **unsigned**. Windows SmartScreen shows
“Windows protected your PC / Unknown publisher” because the MSI/NSIS
installers carry no Authenticode signature. CI hooks for three signing
lanes are wired in `.github/workflows/release-desktop.yml` and stay
**off** until Md selects one — unsigned builds are unchanged.

## Decision summary for Md (individual developer, India)

| Route | Eligible? | Cost | Publisher shown | Verdict |
|---|---|---|---|---|
| **SignPath Foundation (free OSS)** | Plausibly — see risks below; acceptance is discretionary | ₹0 | `SignPath Foundation` | **Try first** |
| Azure Artifact Signing (ex-Trusted Signing) | **No** — individuals only in US/Canada; organisations only in US, Canada, EU, UK, AU, NZ, JP, KR, SG, CH, NO, IL. India is in neither list | $9.99/mo Basic (moot) | — | Dead end for Md; hook kept only if an eligible organisation ever exists |
| SSL.com IV cert + eSigner cloud | Yes — individual-validated, worldwide | $129/yr cert + $180/yr eSigner Tier 1 = **$309/yr** (~₹27,800 at ₹90/$) | Md's legal name | **Paid fallback**, CI-friendly, no token |
| Sectigo OV via Indian reseller (token) | Yes — firms & individuals | ₹26,999/yr + ₹7,999 token, +18% GST ≈ **₹41,298 first year** (indicative) | Legal name / firm | Token cannot sign on GitHub-hosted runners; local/self-hosted only |
| DigiCert OV + KeyLocker cloud HSM (India) | Yes | ₹57,999/yr +18% GST ≈ **₹68,439/yr** (indicative) | Legal name / firm | CI-capable but ~2.5× SSL.com |
| EV certificate (any CA) | Organisations only | ₹34,999/yr + token + GST ≈ ₹50,738 (Sectigo, indicative) | Organisation | **Do not buy for SmartScreen** — see reputation below |

Sources: [SignPath Foundation conditions](https://signpath.org/terms.html) ·
[Microsoft Artifact Signing quickstart](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart) ·
[Microsoft SmartScreen reputation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) ·
[Microsoft code signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) ·
[SSL.com eSigner vs token](https://www.ssl.com/guide/esigner-vs-hardware-token/) ·
[Sectigo OV in India](https://xcellhost.cloud/imported-sectigo-code-signing.html) ·
[DigiCert in India](https://xcellhost.cloud/imported-code-signing-certificates.html).
Prices checked 2026-12-26; reseller prices are indicative, excl. GST.

## SmartScreen reputation — what signing does and does not fix

- Signing replaces **Unknown publisher** with the verified publisher
  name immediately. It does **not** instantly remove the
  “unrecognized app” warning: reputation accumulates per file hash and
  per signing certificate as clean downloads/installs accumulate.
- Since 2024, **EV no longer grants instant SmartScreen bypass**;
  OV, EV, Azure and SignPath certificates all build reputation the
  same way. Never pay the EV premium for SmartScreen.
- Unsigned files rebuild reputation from zero on **every** release
  (new hash, no certificate). Signing every release with the **same**
  identity lets publisher reputation carry forward — so pick one lane
  and stay on it; switching certificates resets the clock.
- There is no manual whitelisting. The only instant-trust route is
  Microsoft Store distribution (Microsoft-signed MSIX), which needs
  separate MSIX packaging + Store review — not wired here.
- Self-signed certificates are treated like unsigned. Do not use one.

## MSI vs NSIS

Tauri builds both; the Windows zip currently contains both installers
plus the loose exe. Keep both, but promote **NSIS
(`*-setup.exe`, `installMode: currentUser`) as the primary download**:
per-user install, no admin prompt, smaller, in-place upgrades.
**MSI** is for enterprise/GPO/silent (`/qn`) deployment and asks for
admin. SmartScreen treats both identically — what matters is that
*both are signed with the same certificate*. Each file signed counts
separately against eSigner/Azure quotas (this workflow signs MSI +
NSIS + loose exe, plus the sidecar on Azure/eSigner lanes = 4
signings/release; eSigner Tier 1's 240/yr is ample).
Future UX improvement (not in this change): ship the NSIS setup.exe
as a direct release asset instead of only inside the zip.

## Route 1 — SignPath Foundation (free, try first)

### Eligibility vs Anexo

Passes on paper: MIT (OSI-approved, no dual licensing), public repo,
actively maintained, already released (v1.0/v1.1) in the MSI/NSIS form
to be signed, documented download page (README/releases), own
binaries built on GitHub-hosted runners, local-first privacy story,
installers provide uninstall.

Real risks — acceptance is a human, discretionary decision:

1. **Project reputation.** SignPath requires “a certain verifiable
   reputation” for executable programs and may reject a brand-new
   (Dec 2026), low-download project. Biggest rejection risk; growing
   stars/downloads/releases first improves odds.
2. **“No hacking tools” clause.** Software must not identify/exploit
   vulnerabilities or circumvent security; security-diagnosis tools
   that scan for exploitable weaknesses are explicitly excluded.
   Anexo is a *development/testing debugger* (console/network capture,
   PID snapshot, command runner) — scanning artifacts during
   development/testing is explicitly allowed. Frame the application
   exactly that way; do not market Anexo as a security/vulnerability
   scanner, or this clause can kill it.
3. **No proprietary components.** Disclose bundled third-party parts
   (Playwright driver, Python runtime, WebView2 download bootstrapper)
   if asked; upstream unsigned binaries may be included in a signed
   installer, but proprietary code of the maintainer may not.
4. **Commercial plans.** A future closed-source/dual-licensed edition
   would break eligibility. Selling support/services around the MIT
   code does not.
5. Publisher will read **SignPath Foundation**, not Md/Fyntirix, and
   **every release needs manual approval** by a named approver in
   SignPath before signing completes (CI waits up to 1 hour).

### Exact steps for Md

1. Enable **MFA on GitHub** (required for all team members, GitHub +
   SignPath).
2. Add the **Code signing policy** section below to the README
   (project home page) and link it from release notes/download page —
   required *before* applying.
3. Apply at `signpath.org/apply` (free OSS / Foundation plan):
   repo `https://github.com/infy-z/anexo-debug-agent`, MIT licence,
   description as a local-first debugging tool for websites/web apps/
   software, maintainer identity. This creates a SignPath account and
   requires accepting their Code of Conduct — Md must do this himself.
4. If approved: install the **SignPath GitHub App** on the repo; in
   SignPath enable the **GitHub.com trusted build system** and link it
   to the project ([SignPath GitHub docs](https://docs.signpath.io/trusted-build-systems/github)).
5. In SignPath create: project (slug e.g. `anexo-debug-agent`),
   signing policy (slug e.g. `release-signing`) using the Foundation
   certificate with **manual approval**, artifact configuration (slug
   e.g. `windows-installers`) that Authenticode-signs the `.msi`,
   `*-setup.exe` and main `.exe` in the uploaded artifact, with file
   metadata restrictions enforcing product name `Anexo Debug Agent`
   and one product version per build. Assign Authors/Reviewers/
   Approvers (Md as approver).
6. Create a least-privilege SignPath CI user with **submitter**
   permission on that policy; generate its API token.
7. In GitHub repo **Settings → Secrets and variables → Actions** set:
   - Secret: `SIGNPATH_API_TOKEN`
   - Variables: `ANEXO_SIGNING_PROVIDER=signpath`,
     `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`,
     `SIGNPATH_SIGNING_POLICY_SLUG`,
     `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG`
8. Cut a release; when CI submits the signing request, **approve it
   in SignPath promptly** (CI waits ≤1 h). Verify the downloaded
   installer's Properties → Digital Signatures shows
   `SignPath Foundation`, and SmartScreen shows that publisher.

### Code signing policy (paste into README before applying)

> ## Code signing policy
>
> Free code signing provided by [SignPath.io](https://about.signpath.io),
> certificate by [SignPath Foundation](https://signpath.org).
>
> - Committers and reviewers: Md Zahid ([@infy-z](https://github.com/infy-z))
> - Approvers: Md Zahid ([@infy-z](https://github.com/infy-z))
> - Privacy policy: This program will not transfer any information to
>   other networked systems unless specifically requested by the user
>   or the person installing or operating it.

## Route 2 — SSL.com IV + eSigner (paid fallback, ~$309/yr)

1. Buy **IV (Individual Validated) Code Signing** at SSL.com
   ($129/yr list; longer terms cheaper per year, but certificates are
   reissued — max validity is now ~458 days). Identity validation uses
   government photo ID; publisher name = Md's legal name.
2. Enrol the certificate in **eSigner** cloud signing (Tier 1:
   $20/mo or $180/yr for 240 signings/yr) instead of a YubiKey token
   ($379, and a token cannot be plugged into GitHub-hosted runners).
   Save the **TOTP secret** shown at enrolment — it is required for
   CI automation and cannot be recovered casually.
3. Set GitHub secrets `ES_USERNAME`, `ES_PASSWORD`,
   `ES_CREDENTIAL_ID`, `ES_TOTP_SECRET` and variable
   `ANEXO_SIGNING_PROVIDER=esigner`
   ([SSL.com GitHub Actions guide](https://www.ssl.com/how-to/cloud-code-signing-integration-with-github-actions/)).
4. First signed run: confirm the `sslcom/esigner-codesign@develop`
   action's output layout (workflow copies signed files back from
   `signed-installers/` / `signed-sidecar/`, and the verify step fails
   the release if any signature is not `Valid`). Pin the action to a
   reviewed commit SHA once it works — `@develop` is a moving branch.

## Route 3 — Azure Artifact Signing (not eligible from India)

Kept wired (`ANEXO_SIGNING_PROVIDER=azure`, or legacy behaviour: Azure
secrets present with no provider variable) only in case an eligible
organisation ever signs Anexo. Individual developers must be in the
US/Canada and organisations in the listed countries — an Indian
individual/organisation cannot get a Public Trust certificate, so do
not spend the $9.99/mo or create a foreign shell entity for this.
If ever used: paid Azure subscription (no free/trial), Artifact
Signing account + identity validation + certificate profile, app
registration with *Artifact Signing Certificate Profile Signer* role,
secrets `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`,
`AZURE_SIGNING_ENDPOINT`, `AZURE_SIGNING_ACCOUNT`,
`AZURE_SIGNING_CERT_PROFILE`. Prefer OIDC federated credentials over
the client secret if this lane is ever activated.

## How the CI hooks work

`release-desktop.yml`, Windows job only, selected by repo variable
`ANEXO_SIGNING_PROVIDER` (`signpath` | `azure` | `esigner` | unset):

- **Unset + no Azure secrets → unsigned**, identical to before, with a
  warning annotation. Nothing breaks without a certificate.
- **Lane selected but secrets/vars incomplete → fail early** with the
  missing names, instead of silently shipping unsigned.
- Azure/eSigner sign the **sidecar before bundling** (so the copy
  inside the installer is signed), then the **MSI + NSIS + loose main
  exe after `tauri build`**, copied back over the bundle output before
  packaging. (Previously only the sidecar was signed — invisible to
  SmartScreen, which judges the installer the user runs.)
- SignPath uploads the unsigned MSI/NSIS/main exe as a GitHub artifact,
  submits it via `signpath/github-action-submit-signing-request@v3`,
  waits for manual approval, and copies the signed files back.
  The sidecar/main-exe copies *inside* the installers remain unsigned
  on this lane; SmartScreen/UAC judge the signed installer.
- A verify step runs `Get-AuthenticodeSignature` on every signed file
  and **fails the release if any is not `Valid`**, printing the
  publisher subject to the job summary.
- `tauri.conf.json` `bundle.windows` now sets `digestAlgorithm:
  sha256`, a DigiCert `timestampUrl`, and NSIS `installMode:
  currentUser`. Without a thumbprint/`signCommand` these are inert
  (builds stay unsigned); they take effect if Tauri-native signing is
  ever configured. Timestamping matters: it keeps signatures valid
  after the certificate expires.

Known limits: post-build signing cannot sign the main-exe copy inside
the MSI/NSIS (only Tauri `signCommand` during bundling could, via a
cloud signer CLI — future work if inner-exe signing is ever required);
macOS signing/notarisation is separate (Apple Developer Program,
$99/yr) and unchanged here.

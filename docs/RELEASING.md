# Publishing Moon Cheese on GitHub — maintainer reference

Official repository: https://github.com/DrRavenholm/Moon-Cheese-UAP-Detector

## Public repository versus public release

A **public repository can contain published prereleases** while v1.0 is under test. These are anonymously downloadable if published (not drafts). GitHub's **latest stable** endpoint does not select prereleases; the bootstrap's `--prerelease TAG` option selects one by exact tag instead.

Changing a repository from private to public exposes the existing Git history, branches, tags and release assets. **Audit them before changing visibility**, particularly for sensitive local settings or historical developer artefacts. Inspect historical files as well as the current branch; do not unintentionally republish removed development-only material.

## Repository Code tab

Before **any public release**, including a prerelease, the repository should contain:

- Complete corresponding application source code for the version, including its real `install.sh`, under the applicable GPLv3 licence. A starter documentation ZIP is not a substitute.
- [`LICENSE`](../LICENSE), the appropriate third-party notices and current README and documentation.
- `moon-cheese-install.sh` at the repository root for the public one-line installer.

Do **not** commit production credentials, private tokens, home IPs, SQLite user databases, personal media, development test reports, oversized unused artwork or `UPLOAD_INSTRUCTIONS.txt`.

## One canonical release source

For each authorised version, build **one versioned complete `.tar.gz`** from one source tree. The archive contains both the install/runtime files and **every GitHub Code source/documentation file**. Its internal `SHA256SUMS` lists all files except itself. Publish one separate external `SHA256SUMS` for the compressed archive. Do not generate a different GitHub source ZIP: there must be no separate source set to drift out of sync.

To publish, extract **that exact release archive** on the PC. In the GitHub **Code** tab, upload the *contents* of the extracted version directory, preserving relative paths, in batches of at most 100 files; `uap/` can be one batch and the other top-level files/folders another. Commit the complete source **before** creating the version tag, and verify that the tag matches that commit. Then upload **only** the versioned `.tar.gz` and the external `SHA256SUMS` to GitHub Releases. Never upload the `.tar.gz` into the Code tab, the internal checksum as an additional Release asset, or unrelated development reports, test folders, `UPLOAD_INSTRUCTIONS.txt`, credentials or local deployment data.

## GitHub Release format and verification

For any **authorised stable version** (for example `v1.0.1.10`):

1. Extract the complete source-and-installer archive and upload its contents to the repository **Code** tab in batches (no more than 100 files per batch), preserving directories. Commit the complete source first.
2. Draft a GitHub Release. Create the version tag from the **updated source commit** and select an ordinary stable release; use the prerelease checkbox only for explicitly authorised prereleases.
3. Upload **only** the matching `moon-cheese-uap-detector-vX.Y.Z.tar.gz` and external `SHA256SUMS` to release assets. Do not upload standalone source ZIPs or tests.
4. Test an update and same-version repair on a controlled Pi before announcing hardware acceptance; verify administrator authentication, camera/recording continuity, and preservation of configuration, user accounts, photographs and data.

The normal stable installer is:

```bash
curl -fsSL https://raw.githubusercontent.com/DrRavenholm/Moon-Cheese-UAP-Detector/main/moon-cheese-install.sh | sudo bash
```

Retrieve the **original** generated credentials with `sudo uapctl credentials`; this cannot recover a later password change.

## Release acceptance steps

1. Confirm the release version and feature scope were explicitly authorised.
2. Check internal/external SHA256 checksums, installation-script validation and safe archive extraction.
3. Confirm that the published source commit and tag correspond to the exact installer archive, under GPLv3 with appropriate third-party notices and no credentials.
4. Perform Raspberry Pi acceptance checks for the features changed in that version. Label offline-only checks accurately; simulated ASTAP or camera responses are **not** hardware proof.
5. Confirm that stable and Repair channels preserve recordings, databases, users, passwords, installed astronomical data and configured network services.

## Integrity and security

The bootstrap validates GitHub's SHA-256 digest and checks archive structure before delegating to `install.sh`. The paired external checksum file and internal package checksums remain required release artefacts. These checks protect integrity but are not a substitute for publisher identity verification. Complete corresponding GPLv3 source and third-party notices must be present under the tag. This static review is not an independent penetration test; evaluate production deployment security before wide distribution.

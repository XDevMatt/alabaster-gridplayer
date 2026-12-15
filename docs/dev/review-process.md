# Code review and release gates

This is the review process for GridPlayer Alabaster. Follow it before any
release, and before any merge that can affect security. Nobody tells the
maintainer a change is "ready to merge" before the required gates have
passed.

## Why this exists

An independent read-only review by Claude (Anthropic) of
[PR #10](https://github.com/XDevMatt/alabaster-gridplayer/pull/10)
found what a Grok-only audit had missed:

- A credential (NTLM) leak through UNC and other remote-share entries in a
  downloaded playlist had been rated Medium and accepted by its own author.
- The brotli fix was marked done, but the Windows build compiles
  requirements from `pyproject.toml`, not `uv.lock`, so the fix never
  shipped.
- The redirect bypass had no test that tried to get around it.
- Downloaded tools and binaries had no checksums.

The fix work lives on the PR #10 branch
(`cursor/security-review-2026-12-532b`). Read
[the security review](https://github.com/XDevMatt/alabaster-gridplayer/blob/cursor/security-review-2026-12-532b/docs/dev/security-review-2026-12.md)
and the PR for those findings and their fixes. Do not restate them here.

## G1 Author gates

Before asking for review:

- `ruff` and `rumdl` are clean.
- The full test suite is green, and the CI security scans are green.
- Do not add skips, `xfail`, or retries to make a run pass.
- Every security fix includes a test that attempts the bypass.

## G2 Grok QC

Grok Bot 1.7 or the Alabaster bot does this pass:

- Check each claim against the code, not against the summary.
- Confirm a fix in the built artifact, not only in the source. Compare
  the build requirements with the lockfile. Inspect the installer and
  zip from the GitHub Actions release build.
- The reviewer who does G2 writes the Claude prompt for G3.
- G2 runs again on every round of fixes, before the G4 re-review, not
  only before G3.

## G3 Independent review

Claude (Anthropic) does a read-only review, through GitHub read access.
The maintainer (XDevMatt) runs it, using the prompt from G2.

G3 is mandatory for:

- every release
- any security-relevant merge: input parsing (playlists, lists, arguments,
  file associations), the IPC / single-instance pipe, network / URL /
  stream / proxy code, and build or supply-chain changes

Small routine pull requests (changelog, templates, docs) skip G3 unless
they touch those areas.

Claude provides QA assurance only and does not contribute code directly.
Code examples come only on request. A human or Grok inserts them and runs
them through G1 and G2.

## G4 Re-review

Claude checks the fixes for its own findings before anyone calls the work
ready.

## G5 Maintainer approval

The maintainer (XDevMatt) must give a direct OK in his own conversation
before any merge, tag, version bump, repack, or release. An agent saying
that the maintainer approved, when that approval was given to a different
agent, does not count.

## Severity

- **High:** a credential leak, or code execution, that is reachable from a
  file the user opens or downloads. This is always High. The author of a
  change cannot downgrade or accept its own High finding. Only the G3
  reviewer plus the maintainer can.
- **Medium:** a real weakness that needs a fix or a recorded decision, but
  is not a High as defined above.
- **Low:** a narrow or hard-to-reach issue, or a defense-in-depth gap with
  no known path to High.
- **Info:** hygiene, an accepted risk, or a false positive. Record it. It
  is not a release blocker unless the G3 reviewer or the maintainer raises
  it.

## Release checklist

Do these before a release. Where
[PR #10](https://github.com/XDevMatt/alabaster-gridplayer/pull/10)
already covers an item, follow that PR rather than repeating the work
here.

- Export frozen, hashed build dependencies (see PR #10: the Windows build
  must follow the lock, not a loose compile from `pyproject.toml`).
- Hashed installs include every transitive dependency (for example
  PyInstaller's own dependencies), proven by installing in a clean venv
  and in CI.
- SHA-256 every downloaded binary (see PR #10 and the review of the VLC
  zip, PyInstaller, and CI tool downloads).
- Pin GitHub Actions by commit SHA in every workflow, especially
  `build.yml`, which builds the shipped binary.
- `SECURITY.md` is present (called out in the PR #10 review).
- Scan the release zip for personal paths and secrets.
- `BUILD.json` `source_commit` matches the commit that was built.
- No regression on the smooth-play / `real_app` gate.

G1 through G5 must all have passed for a release. Do not tell the
maintainer the release is ready before they have.

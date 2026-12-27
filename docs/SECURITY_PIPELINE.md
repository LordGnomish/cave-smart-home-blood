# Public security pipeline scope

Exact reviewed baseline: `0973308d77cc9c3e2733f3e72004a44abe54b10e`. Existing CI is unchanged.

- GitHub-hosted Ubuntu 26.04, no home runner, secrets, production endpoints, or model weights.
- Gitleaks full history and worktree: immutable GHCR digest; redacted output; failures block.
- Local tracked regular UTF-8 source size, sensitive paths, and dependency admission guard. This narrow guard supplements, not replaces, Gitleaks.
- Documentation-only main: no executable source or dependency manifest currently exists. Runtime source introduction fails closed until an appropriate compiler, native tests and dependency policy are reviewed. Python guard tooling is not a Blood SAST claim.
- SCA: no application dependency scan claim. New supported dependency manifests or changed declared Python/build requirements must update the lock and vulnerability audit policy. Native compiler/container/system dependencies are not assessed by the source gate.
- DAST: not applicable (no HTTP server/test target); synthetic stdio tests are not DAST. No live device tests.
- On canonical main push only after source gates pass: exact source archive + CycloneDX Syft source inventory + checksums + GitHub provenance attestation. This is not a runtime SBOM, release signing or production deployment.
- Native static analysis, dependency audit and artifact provenance must be added to actual pinned compiler/build lanes before production eligibility.
- First hosted run must verify scanner execution, rule compatibility, source inventory and signed attestations. No claim of execution until observed.

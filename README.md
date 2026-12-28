# cave-smart-home-blood

Cave Smart Home Blood is an independent, local-first declarative home
coordinator experiment in Blood. Its goal is to represent typed observations,
deterministic policy and safe, inspectable proposals without depending on an
AI service or Internet connectivity. The independently implemented Rattle
track and Python reference are [cave-smart-home](https://github.com/LordGnomish/cave-smart-home).
Neither codebase imports the other.

**Research, not a released controller.** The native research candidate is tracked on [draft #1](https://github.com/LordGnomish/cave-smart-home-blood/pull/1). The previously documented default branch contained only documentation. Earlier draft revisions have native synthetic test evidence, but there is no installed device integration, actual device control, production deployment, complete Rattle/reference equivalence or installer.

- [Build and test](docs/build-and-test.md): exact reviewed draft, pinned
  compiler, commands, CI evidence and limitations.
- [Architecture](docs/architecture.md): data, policy, trust and writer boundaries.
- [Contributing adapters](CONTRIBUTING.md): fictional fixtures and native
  conformance evidence.

## Native CI

GitHub-hosted Ubuntu 26.04 only. Blood v0.0.23 archive pinned by official release SHA-256; Clang identity, check, lint, native test counts and binary hashes retained as CI evidence. Compiler smoke and application-native gates are deliberately separate. Missing reviewed native application source/tests is HOLD, never a successful product test.

## Review acceptance

Shared immutable fixture IDs and exact expected outputs, independent reference comparison, deterministic failure/negative/mutation tests, complete native discovery and execution, no skips/refusals, scoped proofs, repeatable compile/runtime/RSS/artifact size measurements on identical inputs. Dependency inventory/SBOM, vulnerability/license checks and upgrade/rollback workflow remain separate required follow-ups. No production operation or runner access from this project; do not use unaudited Blood TLS/crypto. Current development status: native research candidate; application parity not established.

## Verified research status

| Capability / evidence | State |
| --- | --- |
| Native compiler and application checks | Blood 0.0.23; 906/906 declared application tests passed in [hosted native CI](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770460), zero failed/skipped/refused. |
| Reconciliation, config admission, snapshot/receipt and inert proposal logic | Bounded candidate native contracts on #1. Not universal proof, installed policy or complete reference parity. |
| Hue, JUDO, Zehnder, indoor/environment observations | Narrow native data contracts and synthetic tests; no certified physical model/firmware coverage. |
| Hue direct reader | Distinct production-candidate and loopback fixture binaries on #1; no-config candidate returns unknown; 14/14 pinned native loopback chains passed. Not a real bridge connection. |
| Local TLS client API | 5/5 actual native reader → synthetic TLS service → client contract fixtures passed in hosted CI. Not a deployed endpoint or physical phone/device session. |
| Room projection and read-only MCP | Synthetic native CLI/contracts; no privileged production server or actuator authority. |
| Energy/charging, actual writes, controller transition, hard safety | Separate domain/acceptance gates; existing controls are not replaced. |

The result above is tied to exact draft head
`984d646547a54029d3f18c6685e5dd694d43212b` and the
[application-native job](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770460/job/161174418509).
These are historical results for that exact earlier revision, not acceptance of an integrated candidate. Fresh exact-head CI is required.
No compatibility list or performance claim should be inferred.

## Try it safely

There is no released executable. To inspect or reproduce the native research,
use [build and test](docs/build-and-test.md) for the exact draft checkout and
its official pinned Blood compiler. Run in a disposable, isolated
development environment or on the public GitHub-hosted CI. The reference
quickstart lives in the separate Rattle project and is not a Blood test.

The native research workflow separately verifies compiler smoke, check/lint,
application native discovery and execution, CLI fixture outputs, bounded
foreign-interface probes, binary hashes and selected read-only loopback
chains. It fails if the reviewed application source or expected counts are
absent. Public CI uses GitHub-hosted Ubuntu 26.04, not a home runner.

## Safety and license

Private deployment config, keys, identities, network layout and household
data are external to this public tree. Never run experimental artifacts with
live device credentials. A native device or local controller retains its
interlocks and manual fallback. The policy core has no AI/cloud requirement.

Blood is an experimental toolchain; its upstream ownership/FFI and TLS/crypto
limitations must not be hidden. The conditional native reader relies on an
explicit C/OpenSSL/libcurl boundary, not the experimental Blood crypto/TLS.
Signed provenance, audited dependencies, SBOM/vulnerability/license checks,
clean build reproduction, cross-language comparison and independent
operational acceptance remain required before release. The native draft
includes an Apache-2.0 candidate LICENSE; the earlier documentation-only main had no LICENSE file. Follow the actual license and dependency notices at the exact reviewed
revision rather than assuming release terms. The integrated research candidate retains the draft LICENSE.

The project accepts narrow, independently reviewed community adapter
contributions. See [CONTRIBUTING](CONTRIBUTING.md).

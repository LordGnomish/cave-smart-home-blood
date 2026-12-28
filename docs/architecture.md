# Architecture — Blood research track

**Status (2026-12-27):** default branch is documentation-only; native code is
under separate [draft #1](https://github.com/LordGnomish/cave-smart-home-blood/pull/1).
The [build and test guide](build-and-test.md) records independent native
synthetic evidence. There is no live deployment.

## Goal and boundaries

Cave is a deterministic, model-independent home supervisor. The Rattle/Python
project defines a parallel implementation and reference fixtures, not a
runtime dependency. The intended transition from existing automation and
energy services is scenario-by-scenario, with old controllers authoritative
until an independently verified sole writer and rollback path exists.
Do not start a second controller for an existing loop.

```text
External explicit configuration (private, never committed)
                 |
           strict admission + binding
                 |
     typed source snapshots -> observation projection
                 |                       |
                 |                 read-only API/MCP -> web/iOS/AI
                 v
        deterministic policy -> inert proposal / refusal
                 |
    future owner-gated application and sole writer (absent)
                 |
    existing controls and vendor safety / manual fallback
```

- **External configuration:** stable resource/binding/capability identity,
  versions, explicit controller ownership and strict shape/size/type/uniqueness.
  Deployment identities and credentials are not part of public examples.
- **Observed state:** normalize values and units, preserve immutable source
  identity and original capture time/sequence, distinguish valid zero from
  missing/unknown/stale/unsupported/conflicting. Independently validate
  identity, profile and freshness; never fabricate timestamp or source truth.
- **Pure policy:** compute deterministic preview/hold/refusal or an inert
  proposal. Unknown dependencies or manual/safety/maintenance hold block an
  unsafe proposal. Keep desired state separate from measured evidence.
- **Read-only consumers:** typed fixtures and CLI/MCP projections support
  inspection and explanation only. A model or mobile client cannot bypass
  authorization, command a target, or manufacture a successful result.
- **Future writer:** requires sole-writer arbitration, authenticated current
  authority, fresh re-read before dispatch, atomic generation/lease/fence
  validation, durable audit and idempotence, uncertain-outcome observation,
  verified physical readback, manual fallback and rollback.

## Candidate native implementation

All paths in this table refer to source on the exact native draft, not main.

| Layer | Source / evidence |
| --- | --- |
| Policy, config, receipt, runtime composition, command-line fixtures | [main.blood](https://github.com/LordGnomish/cave-smart-home-blood/blob/984d646547a54029d3f18c6685e5dd694d43212b/main.blood), `package.blood`, versioned `fixtures/`. 906 native application cases executed with zero skips/refusals in the reviewed CI; bounded not exhaustive equivalence. |
| Room projection and synthetic client envelope | [research-room-client.md](https://github.com/LordGnomish/cave-smart-home-blood/blob/984d646547a54029d3f18c6685e5dd694d43212b/docs/research-room-client.md); CLI projection, not a physical sensor or a network server. |
| Native observation and conditional proposals | Hue, JUDO, Zehnder and environment contracts, [Hue receipt](https://github.com/LordGnomish/cave-smart-home-blood/blob/984d646547a54029d3f18c6685e5dd694d43212b/docs/hue-runtime-receipt.md), [Zehnder receipt](https://github.com/LordGnomish/cave-smart-home-blood/blob/984d646547a54029d3f18c6685e5dd694d43212b/docs/zehnder-runtime-receipt.md); explicit external trust/current authority conditions. |
| Read-only native transport boundary | `research/hue_direct/`, `research/hue-runtime-native/`, separate production-candidate and loopback fixture packages. C/libcurl/OpenSSL/Jansson path only; no native Blood TLS or crypto trust claim. |
| Native client API fixture | `research/hue-runtime-api/`: local TLS service + bounded launcher + native loopback reader + exact synthetic output. Checks authorization, pinned bridge identity and failure suppression; not installed service code. |
| Foreign ABI/storage research | Isolated SQLite capability probe and C boundary; no durable production controller guarantee. |

## Direct Hue candidate versus loopback fixture

The candidate reader receives a protected external binding and trust
material through a directory descriptor, admits an authenticated expected
bridge identity before attaching an application header, bounds acquisition
and decodes the narrowly selected read resources. The native policy consumes
only normalized, validated observables; malformed or unavailable input
suppresses usable values. No write operation is enabled in the reader.

The loopback fixture links a separate synthetic acquisition path. Synthetic
TLS tests exercise a controlled certificate and resource responses without
a real bridge. The client API fixture separately exercises a local TLS
request, a read-only service token, a bounded launcher and the fixture
binary. Its native result is not proof of a real certificate, credential
lifecycle, stable production service, actual iOS connection or physical
actuator behavior.

## Release and operational acceptance

| Gate | Required before claiming field support |
| --- | --- |
| Native toolchain and reproducibility | Exact source, compiler provenance/hash, complete discovery and execution, no skips/refusals, matching independent reference fixtures, mutation/negative and repeatability evidence. |
| Foreign interface and dependencies | Audit FFI, dependency trust, SBOM, license/security checks, test timeout/failure/cleanup and separate provenance for release binaries. Do not rely on unaudited toolchain crypto/TLS. |
| Local/offline behavior | WAN/AI/client loss, restart, stale/out-of-order and missing observations; deterministic policy unaffected. Essential device controls keep manual operation regardless of Cave. |
| Physical pilot | Independently verified installed model/firmware and official interface; isolated read-only tests first, bounded authorization, no simultaneous writer, documented rollback and physical readback. |
| Product maturity | External config and adapter contracts, stable client API, independently validated capability matrix, repeatable build and supported release process. |

The tests and fixtures described here establish research behavior for specific
inputs. They do not prove physical safety or authorize a production change.

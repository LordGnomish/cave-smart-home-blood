# Build and test — Blood track

## Scope and evidence

Main has documentation only. The reviewed native code is on
[draft #1](https://github.com/LordGnomish/cave-smart-home-blood/pull/1).
The following commands describe the audited native workflow at exact head
`984d646547a54029d3f18c6685e5dd694d43212b`; the active branch may move.
Nothing here requires access to actual home devices or credentials.

| Exact evidence | Result |
| --- | --- |
| [Hosted native run 52123770460](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770460), [application-native job](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770460/job/161174418509) | Blood 0.0.23; 906 expected/picked/executed/passed, 0 failed/skipped/refused; check/lint/build and CLI fixture gates passed. Compiler smoke is a separately successful job. |
| Same job, native read chain | 14/14 pinned-binding loopback reader chains passed. Candidate without a configuration descriptor returned unknown. |
| Same job, local TLS API | 5/5 actual native reader-to-client API fixtures passed: on, off, malformed third resource, incorrect client token, incorrect bridge identity. |
| [C Hue transport](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770463) and [isolated SQLite probe](https://github.com/LordGnomish/cave-smart-home-blood/actions/runs/52123770442) | Separate successful conditional research jobs, not production tests. |

This is hosted CI evidence inspected at the listed revision; a desktop or
different Linux distribution was not independently certified. The published
CI workflow is the authoritative reproduction entry point:
[research-blood-native.yml](https://github.com/LordGnomish/cave-smart-home-blood/blob/984d646547a54029d3f18c6685e5dd694d43212b/.github/workflows/research-blood-native.yml).
Review a new commit and its actual test logs before carrying these results
forward. No release/prod/device certification or universal formal proof.

## 1. Research prerequisites and source checkout

Use a disposable x86-64 Ubuntu 26.04 research environment, preferably the
existing public GitHub-hosted CI. Never register or use a home-network
runner. Clang >=16, curl, tar, sha256sum, Python 3, OpenSSL and system
development packages for Jansson, libcurl/OpenSSL and OpenSSL are required.
The hosted workflow installs `libjansson-dev libcurl4-openssl-dev libssl-dev`
with apt. The native ELF is distribution-linked; one inspected build
requires GLIBC_2.42, so an older system is not presumed compatible.
Do not attempt to replace system glibc or use a production host for a build.

```sh
git clone https://github.com/LordGnomish/cave-smart-home-blood.git
cd cave-smart-home-blood
git checkout --detach 984d646547a54029d3f18c6685e5dd694d43212b
```

Compiler source/bootstrap acquisition is an online preparation step; once
tooling and dependencies are available the tests use synthetic local inputs.
The repository does not provide a complete offline toolchain distribution or
a released installer.

## 2. Pinned compiler and native application

These are the relevant commands used by the hosted job, with a scratch work
directory instead of the CI evidence path. They assume the prerequisites
above are already satisfied.

```sh
set -euo pipefail
test "$(uname -m)" = x86_64
work=$(mktemp -d)
mkdir -p "$work/toolchain" "$work/evidence"
export BLOOD_TOOLCHAIN=local
export BLOOD_CACHE_DIR="$work/cache"
export BLOOD_CC=$(command -v clang)
export NO_COLOR=1
version=$("$BLOOD_CC" -dumpversion)
test "${version%%.*}" -ge 16
archive="$work/blood-0.0.23-linux-x86_64.tar.gz"
curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
  --max-time 180 --output "$archive" \
  https://github.com/anomalyco/blood/releases/download/v0.0.23/blood-0.0.23-linux-x86_64.tar.gz
printf '%s  %s\n' 22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a "$archive" | sha256sum --check
tar --extract --gzip --file "$archive" --directory "$work/toolchain" --no-same-owner --no-same-permissions
blood="$work/toolchain/blood"
test -x "$blood"
"$blood" --version
sha256sum "$blood"
"$blood" pkg lock
"$blood" check
"$blood" lint
"$blood" test main.blood --engine native | tee "$work/evidence/native-tests.txt"
"$blood" build experiment.main --release -o "$work/evidence/program"
python3 scripts/check_room_client.py "$work/evidence/program" blood
python3 scripts/check_shadow_cli.py "$work/evidence/program"
```

The [official v0.0.23 release](https://github.com/anomalyco/blood/releases/tag/v0.0.23)
is pinned by the archive digest checked in CI. The run verifies
`expected-native-tests.txt` against the parsed summary of actual native execution.
For this source, expected/picked/executed/passed are 906; failed/skipped/refused
must be zero. Do not equate compiler smoke or reference Python tests with
native application acceptance. The recorded CI job also runs the other
native/CLI/ABI fixture gates, not just this subset.

The native executable above is a synthetic CLI, not an installed daemon or an
actuator. Room projection fixtures preserve typed values/absence; no real
household input is required.

## 3. Native Hue and local API loopback chain

The workflow builds two separate runtime-reader packages. Both use a
conditional C/libcurl/OpenSSL/Jansson boundary rather than Blood's unaudited
crypto/TLS. Only the deliberate **fixture** binary belongs in loopback tests.
Never supply real keys, device identity, address or configuration to this
research harness.

Continue in the same shell and at the same exact draft source root:

```sh
evidence="$work/evidence"
for variant in production fixture; do
  rd="$work/runtime-$variant"
  mkdir -p "$rd"
  cp research/hue_direct/hue_{binding,acquire,app_key,direct,wire,runtime_read}.c "$rd/"
  cp research/hue_direct/hue_{binding,acquire,app_key,wire,runtime_read}.h "$rd/"
  cp research/hue_direct/hue_native_fixture_link.c "$rd/"
  cp research/hue-runtime-native/main.blood.txt "$rd/main.blood"
  cp "research/hue-runtime-native/$variant.package.blood.txt" "$rd/package.blood"
  (cd "$rd"; "$blood" check; "$blood" lint; "$blood" build hue_runtime_probe.main --release -o "$evidence/hue-runtime-$variant")
  sha256sum "$evidence/hue-runtime-$variant"
done
test "$("$evidence/hue-runtime-production")" = '{"reported_power_class":0,"brightness_usable":false,"mode":"read_only"}'
python3 research/hue_direct/test_hue_chain.py "$evidence/hue-runtime-fixture" --native-runtime
if cmp -s "$evidence/hue-runtime-production" "$evidence/hue-runtime-fixture"; then
  exit 1
fi
"$BLOOD_CC" -std=c17 -O2 -Wall -Wextra -Werror research/hue-runtime-api/launch.c -o "$work/hue-native-api-launch"
python3 -E research/hue-runtime-api/test_native_api.py "$evidence/hue-runtime-fixture" "$work/hue-native-api-launch"
```

Expected summaries: `14/14 native pinned-binding runtime read chains passed`
and `5/5 native reader to client API TLS fixture`. The latter uses a synthetic
service token and client verification of the synthetic TLS service certificate, a bounded launcher and the
loopback fixture, not real equipment. Each test checks the actual typed native
output and denial/no-request boundaries. These commands were observed in the
successful hosted job; no real-device authorization, write API, installed
service, private endpoint access, physical iOS test or production cutover
follows from that result.

## 4. Contribution and release

See [CONTRIBUTING](../CONTRIBUTING.md) and [architecture](architecture.md).
Document exact revisions/toolchain, fixture hashes and actual test logs.
Independent conformance against equivalent Rattle/reference fixture semantics,
negative/mutation coverage, fully reproducible compiler/build, provenance,
SBOM/license/vulnerability checks and upgrade/rollback remain release
acceptance tasks. Do not publish installed-device compatibility before
separate physical commissioning and sole-writer/manual fallback validation.

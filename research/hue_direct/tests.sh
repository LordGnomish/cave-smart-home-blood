#!/usr/bin/env bash
# Builds and runs all tests of the Hue transport: plain, or checked with the memory and UB checkers.
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:-}"
if [ "$#" -ne 1 ] || { [ "$mode" != "plain" ] && [ "$mode" != "checked" ]; }; then
  echo "usage: bash research/hue_direct/tests.sh {plain|checked}" >&2
  exit 2
fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

flags=("-std=c11" "-O2" "-Wall" "-Wextra")
if [ "$mode" = "plain" ]; then
  flags+=("-Werror")
else
  # GCC warns unreliably together with the checkers; plain has seen the warnings already.
  flags+=("-fsanitize=address,undefined" "-fno-sanitize-recover=all" "-fno-omit-frame-pointer" "-g")
  export ASAN_OPTIONS="exitcode=99" UBSAN_OPTIONS="exitcode=99"
fi

read -r -a curl_cflags <<< "$(pkg-config --cflags "libcurl")"
read -r -a curl_libs <<< "$(pkg-config --libs "libcurl" "openssl" "jansson")"
read -r -a curl_jansson_cflags <<< "$(pkg-config --cflags "libcurl" "jansson")"
read -r -a jansson_flags <<< "$(pkg-config --cflags --libs "jansson")"
read -r -a jansson_cflags <<< "$(pkg-config --cflags "jansson")"
read -r -a openssl_cflags <<< "$(pkg-config --cflags "openssl")"
read -r -a all_flags <<< "$(pkg-config --cflags --libs "libcurl" "openssl" "jansson")"

# build NAME [cc words...] makes the program "$work/NAME".
build() {
  local name="$1"
  shift
  cc "${flags[@]}" "$@" -o "$work/$name"
}

# nm writes a file first: nm | grep can hide a hit under pipefail.
no_test_names() {
  local object="$1" source="$2" pattern="$3"
  nm "$work/$object" > "$work/$object.nm"
  if grep -Eq "$pattern" "$work/$object.nm"; then
    echo "test-only name in $source (object $object)" >&2
    exit 1
  fi
}

if [ "$mode" = "checked" ]; then
  build "test_checkers" "test_checkers.c"
  "$work/test_checkers"
  for way in "outside" "too big" "lost"; do
    "$work/test_checkers" "$way" && ended=0 || ended=$?
    if [ "$ended" -ne 99 ]; then
      echo "no checker has noticed: $way" >&2
      exit 1
    fi
  done
fi

pkg-config --modversion "libcurl"
build "hue-direct.o" "${curl_cflags[@]}" "-c" "hue_direct.c"
no_test_names "hue-direct.o" "hue_direct.c" 'cave_hue_http_(fixture|set_light_fixture)'
build "hue-direct-test" "${curl_cflags[@]}" "test_hue_client.c" "${curl_libs[@]}"
build "hue-no-key-test" "-Wpedantic" "hue_no_key_fixture.c" "-lssl" "-lcrypto"
timeout "90" python3 test_hue_tls.py "$work/hue-direct-test" "$work/hue-no-key-test"

pkg-config --modversion "jansson"
build "hue-wire-test" "hue_wire.c" "test_hue_wire.c" "${jansson_flags[@]}" "-lm"
"$work/hue-wire-test"

build "hue-chain-test" "${curl_jansson_cflags[@]}" "-DCAVE_HUE_FIXTURE_TEST" "test_hue_chain.c" "hue_direct.c" "hue_acquire.c" "hue_app_key.c" "hue_wire.c" "${curl_libs[@]}" "-lm"
build "hue-acquire.o" "-c" "hue_acquire.c"
no_test_names "hue-acquire.o" "hue_acquire.c" 'cave_hue_acquire_fixture'
timeout "90" python3 test_hue_chain.py "$work/hue-chain-test"

build "hue-key.o" "-c" "hue_app_key.c"
no_test_names "hue-key.o" "hue_app_key.c" 'cave_hue_key_test_hook'
build "hue-key-test" "-DCAVE_HUE_KEY_TEST" "hue_app_key.c" "test_hue_app_key.c"
timeout "10" "$work/hue-key-test"

build "hue-intent-test" "hue_intent.c" "test_hue_intent.c" "${jansson_flags[@]}"
timeout "10" "$work/hue-intent-test"

build "hue-binding.o" "${jansson_cflags[@]}" "-c" "hue_binding.c"
no_test_names "hue-binding.o" "hue_binding.c" 'cave_hue_binding_test_hook'
build "hue-binding-test" "-DCAVE_HUE_BINDING_TEST" "hue_binding.c" "test_hue_binding.c" "${jansson_flags[@]}"
timeout "10" "$work/hue-binding-test"

build "hue-runtime-read.o" "${openssl_cflags[@]}" "-c" "hue_runtime_read.c"
no_test_names "hue-runtime-read.o" "hue_runtime_read.c" 'cave_hue_runtime_fixture_packed'
build "hue-runtime-read-test" "-DCAVE_HUE_FIXTURE_TEST" "test_hue_runtime_read.c" "hue_runtime_read.c" "hue_binding.c" "hue_acquire.c" "hue_app_key.c" "hue_direct.c" "hue_wire.c" "${all_flags[@]}" "-lm"
timeout "90" python3 test_hue_chain.py "$work/hue-runtime-read-test" "--runtime"

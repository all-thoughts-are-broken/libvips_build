#!/usr/bin/env bash
# Prove that a consumer binary linked against the SDK is really static.
#
# Usage: verify_static.sh <executable> <sdk-dir>
#
# The authoritative check is the absence of a PT_INTERP program header and of
# NEEDED entries: a dynamically linked ELF always has both, a fully static one
# has neither.  ldd/file output is only printed for the log, because their
# wording depends on the locale.
set -euo pipefail

exe=${1:?usage: verify_static.sh <executable> <sdk-dir>}
sdk=${2:?usage: verify_static.sh <executable> <sdk-dir>}

if [ ! -f "$exe" ]; then
  echo "executable not found: $exe" >&2
  exit 1
fi
if [ ! -d "$sdk" ]; then
  echo "SDK directory not found: $sdk" >&2
  exit 1
fi

echo "=== file ==="
file "$exe"

echo "=== ldd ==="
ldd "$exe" 2>&1 || true

echo "=== program headers ==="
readelf -lW "$exe" | sed -n '1,20p'

if readelf -lW "$exe" | grep -q 'INTERP'; then
  echo "NOT STATIC: $exe has a PT_INTERP header (it is a dynamically linked ELF)" >&2
  exit 1
fi
echo "OK: no PT_INTERP header"

if readelf -dW "$exe" 2>/dev/null | grep -q 'NEEDED'; then
  echo "NOT STATIC: $exe has NEEDED entries in its dynamic section" >&2
  readelf -dW "$exe" >&2
  exit 1
fi
echo "OK: no NEEDED entries"

shipped_so=$(find "$sdk" \( -name '*.so' -o -name '*.so.*' \) -print -quit)
if [ -n "$shipped_so" ]; then
  echo "SDK contains shared objects, e.g. $shipped_so" >&2
  exit 1
fi
echo "OK: the SDK ships no shared objects"

archives=$(find "$sdk/lib" -maxdepth 1 -name '*.a' | wc -l)
echo "OK: SDK provides $archives static archives"

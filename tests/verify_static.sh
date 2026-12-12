#!/usr/bin/env bash
# Prove that a consumer binary linked against the SDK is really static.
#
# Usage: verify_static.sh <executable> <sdk-dir> [--expect fully-static|system-only]
#
#   fully-static  (default) the binary must be a statically linked ELF: no
#                 PT_INTERP header and no NEEDED entries at all.
#   system-only   the binary may link the C/C++ runtime (libc, libm, libstdc++,
#                 libgcc_s, ...) but nothing from libvips or its dependencies.
#
# The authoritative check is the ELF itself; ldd/file output is only printed for
# the log because their wording depends on the locale.
set -euo pipefail

exe=""
sdk=""
expect="fully-static"

while [ $# -gt 0 ]; do
  case "$1" in
    --expect) expect=${2:?--expect needs a value}; shift 2 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) if [ -z "$exe" ]; then exe=$1; elif [ -z "$sdk" ]; then sdk=$1; else echo "unexpected argument: $1" >&2; exit 2; fi; shift ;;
  esac
done

if [ -z "$exe" ] || [ -z "$sdk" ]; then
  echo "usage: verify_static.sh <executable> <sdk-dir> [--expect fully-static|system-only]" >&2
  exit 2
fi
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

has_interp=no
if readelf -lW "$exe" | grep -q 'INTERP'; then
  has_interp=yes
fi

needed=$(readelf -dW "$exe" 2>/dev/null | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' || true)
if [ -n "$needed" ]; then
  echo "=== NEEDED ==="
  echo "$needed"
fi

case "$expect" in
  fully-static)
    if [ "$has_interp" = yes ]; then
      echo "NOT STATIC: $exe has a PT_INTERP header (dynamically linked ELF)" >&2
      exit 1
    fi
    echo "OK: no PT_INTERP header"
    if [ -n "$needed" ]; then
      echo "NOT STATIC: $exe has NEEDED entries" >&2
      exit 1
    fi
    echo "OK: no NEEDED entries"
    ;;
  system-only)
    if [ "$has_interp" = no ]; then
      echo "expected a dynamically linked binary, but $exe has no PT_INTERP" >&2
      exit 1
    fi
    if [ -z "$needed" ]; then
      echo "expected the system runtime to be linked, but $exe has no NEEDED entries" >&2
      exit 1
    fi
    allowed='^(libc\.so\.6|libm\.so\.6|libpthread\.so\.0|libdl\.so\.2|librt\.so\.1|libstdc\+\+\.so\.6|libgcc_s\.so\.1|ld-linux[-a-z0-9]*\.so\.[0-9]+)$'
    violations=$(echo "$needed" | grep -Ev "$allowed" || true)
    if [ -n "$violations" ]; then
      echo "NOT SELF-CONTAINED: $exe needs libraries outside the C/C++ runtime:" >&2
      echo "$violations" >&2
      exit 1
    fi
    echo "OK: only the C/C++ runtime is linked dynamically"
    ;;
  *)
    echo "unknown --expect value: $expect" >&2
    exit 2
    ;;
esac

shipped_so=$(find "$sdk" \( -name '*.so' -o -name '*.so.*' \) -print -quit)
if [ -n "$shipped_so" ]; then
  echo "SDK contains shared objects, e.g. $shipped_so" >&2
  exit 1
fi
echo "OK: the SDK ships no shared objects"

archives=$(find "$sdk/lib" -maxdepth 1 -name '*.a' | wc -l)
echo "OK: SDK provides $archives static archives"

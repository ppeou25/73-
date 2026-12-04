#!/usr/bin/env bash
set -euo pipefail

: "${ANDROIDNDK:?ANDROIDNDK must point to the installed Android NDK}"
LLVM_PREBUILT="$ANDROIDNDK/toolchains/llvm/prebuilt/linux-x86_64"

if [[ ! -d "$LLVM_PREBUILT" ]]; then
  echo "ERROR: LLVM prebuilt directory not found: $LLVM_PREBUILT" >&2
  exit 1
fi

# NDK r25b stores Clang runtime libraries under lib64/clang, while the
# current python-for-android libthorvg recipe searches lib/clang.
# Provide a compatibility alias without copying or modifying NDK binaries.
if [[ ! -e "$LLVM_PREBUILT/lib" && -d "$LLVM_PREBUILT/lib64" ]]; then
  ln -s lib64 "$LLVM_PREBUILT/lib"
fi

for arch in aarch64 arm; do
  matches=("$LLVM_PREBUILT"/lib/clang/*/lib/linux/"$arch"/libomp.so)
  if [[ ! -f "${matches[0]}" ]]; then
    echo "ERROR: libomp.so not found for $arch under $LLVM_PREBUILT/lib/clang" >&2
    find "$LLVM_PREBUILT" -type f -name libomp.so -print || true
    exit 1
  fi
  echo "Found $arch OpenMP runtime: ${matches[0]}"
done
#!/usr/bin/env bash
set -euo pipefail

: "${ANDROIDNDK:?ANDROIDNDK must point to the installed Android NDK}"
LLVM_PREBUILT="$ANDROIDNDK/toolchains/llvm/prebuilt/linux-x86_64"

if [[ ! -d "$LLVM_PREBUILT" ]]; then
  echo "ERROR: LLVM prebuilt directory not found: $LLVM_PREBUILT" >&2
  exit 1
fi

# Some NDK releases keep Clang runtime libraries under lib64/clang,
# while python-for-android's libthorvg recipe searches lib/clang.
# Mirror only the libomp.so paths with symlinks; do not copy or alter NDK binaries.
if [[ -d "$LLVM_PREBUILT/lib64/clang" ]]; then
  while IFS= read -r source; do
    relative_path="${source#${LLVM_PREBUILT}/lib64/}"
    target="$LLVM_PREBUILT/lib/$relative_path"
    mkdir -p "$(dirname "$target")"
    if [[ ! -e "$target" && ! -L "$target" ]]; then
      ln -s "$source" "$target"
    fi
  done < <(find "$LLVM_PREBUILT/lib64/clang" -type f -path '*/lib/linux/*/libomp.so')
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

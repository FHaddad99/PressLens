#!/bin/sh
set -eu
src="${1:-sources}"
if [ "$(uname -s)" = Darwin ]; then
    sdk="$(xcrun --show-sdk-path)"
    build() { clang++ -isysroot "$sdk" -O3 -std=c++17 -dynamiclib "$@"; }
    ext=dylib
else
    build() { c++ -O3 -std=c++17 -shared -fPIC "$@"; }
    ext=so
fi
build "$src/grid.cpp" "$src/original_reach.cpp" -o "grid_reference.$ext"
build "$src/kernel.cpp" -o "kernel_reference.$ext"
build "$src/grid_fast.cpp" -o "grid_fast.$ext"
build "$src/kernel_cached.cpp" -o "kernel_fast.$ext"

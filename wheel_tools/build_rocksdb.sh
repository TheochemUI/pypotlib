#!/usr/bin/env bash
# Builds RocksDB for the wheels:
#
#   build_rocksdb.sh PREFIX
#
# installs the shared library, the headers and the pkg-config file in PREFIX.
# The compression libraries are left out: an entry of the cache is one energy
# and the forces, and the wheels would have to contain them too.
set -euo pipefail

prefix=$1
commit=3f56cbf410d680da46af16e6f19ab10da52be2f5 # v11.14.0

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git init --quiet "$work/rocksdb"
git -C "$work/rocksdb" fetch --quiet --depth 1 \
    https://github.com/facebook/rocksdb.git "$commit"
git -C "$work/rocksdb" checkout --quiet FETCH_HEAD

# PORTABLE=1 is the baseline of the architecture, not the processor used here.
cmake -S "$work/rocksdb" -B "$work/build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$prefix" \
    -DCMAKE_INSTALL_LIBDIR=lib \
    -DCMAKE_INSTALL_NAME_DIR="$prefix/lib" \
    -DPORTABLE=1 \
    -DFAIL_ON_WARNINGS=OFF \
    -DWITH_GFLAGS=OFF \
    -DWITH_LIBURING=OFF \
    -DWITH_BENCHMARK_TOOLS=OFF \
    -DWITH_CORE_TOOLS=OFF \
    -DWITH_TOOLS=OFF

# Without the static library, which would compile every file a second time and
# is part of the component with the headers.
jobs=$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN)
cmake --build "$work/build" --parallel "$jobs" --target rocksdb-shared
cmake --install "$work/build" --component runtime
mkdir -p "$prefix/include" "$prefix/lib/pkgconfig"
cp -R "$work/rocksdb/include/rocksdb" "$prefix/include/"
cp "$work/build/rocksdb.pc" "$prefix/lib/pkgconfig/"

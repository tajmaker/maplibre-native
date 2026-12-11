#!/usr/bin/env bash
# Two exact builds, only the new fixtures. No previous test or sweep.
set -euo pipefail
evidence="$(cd "$(dirname "$0")" && pwd)"
upstream="$(realpath "$1")"
results="$(realpath -m "$2")"
mkdir -p "$results"
cd "$upstream"
test "$(git rev-parse HEAD)" = c7a04219e7f3466fa2e8c7537f47974c446a4d75
test "$(git rev-parse HEAD^{tree})" = 5b330df808f765b05d22765f2b5c6b0044c69166
test -z "$(git status --porcelain)"
git submodule status --recursive > "$results/submodules.log"
! grep -E '^[+U-]' "$results/submodules.log"
git apply --index --check "$evidence/frozen.patch"
git apply --index "$evidence/frozen.patch"
test "$(git write-tree)" = 00042387d5e4ffeb1b18c5108ca71252dbbef6a2
git write-tree > "$results/frozen-tree.txt"
cmake --preset linux-opengl -DMLN_WITH_WAYLAND=OFF -DMLN_WITH_X11=ON -DMLN_CREATE_AMALGAMATION=OFF -DCMAKE_BUILD_TYPE=Release 2>&1 | tee "$results/configure.log"
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/frozen-build.log"
renderer="$upstream/build-linux-opengl/bin/mbgl-render"
export LIBGL_ALWAYS_SOFTWARE=1
sha256sum "$renderer" > "$results/frozen-binary.sha256"
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/edge_probe.py" render "$renderer" "$results/frozen"
git apply --index --check "$evidence/endpoint-experiment.patch"
git apply --index "$evidence/endpoint-experiment.patch"
git diff --cached --check
test "$(git write-tree)" = 42404f19a7d0aec6515227af2c21940209c0658a
git write-tree > "$results/trial-tree.txt"
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/trial-build.log"
sha256sum "$renderer" > "$results/trial-binary.sha256"
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/edge_probe.py" render "$renderer" "$results/trial"
python3 "$evidence/edge_probe.py" compare "$results/frozen" "$results/trial" | tee "$results/edge-measurements.log"

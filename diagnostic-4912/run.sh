#!/usr/bin/env bash
# Run in a fresh, private clone; harness directory must lie outside upstream.
set -euo pipefail
evidence="$(cd "$(dirname "$0")" && pwd)"
upstream="$(realpath "$1")"
results="$(realpath -m "$2")"
mkdir -p "$results"
cd "$upstream"
test "$(git rev-parse HEAD)" = c7a04219e7f3466fa2e8c7537f47974c446a4d75
test "$(git rev-parse HEAD^{tree})" = 5b330df808f765b05d22765f2b5c6b0044c69166
git rev-parse HEAD HEAD^{tree} | tee "$results/source.log"
test -z "$(git status --porcelain)"
git submodule status --recursive > "$results/submodules.log"
! grep -E '^[+U-]' "$results/submodules.log"
cmake --preset linux-opengl -DMLN_WITH_WAYLAND=OFF -DMLN_WITH_X11=ON -DMLN_CREATE_AMALGAMATION=OFF -DCMAKE_BUILD_TYPE=Release 2>&1 | tee "$results/configure.log"
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/baseline-build.log"
renderer="$upstream/build-linux-opengl/bin/mbgl-render"
sha256sum "$renderer" > "$results/baseline-binary.sha256"
export LIBGL_ALWAYS_SOFTWARE=1
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/collision_probe.py" render "$renderer" "$results/baseline"
git apply --check "$evidence/candidate.patch"
git apply --index "$evidence/candidate.patch"
git diff --cached --check
test "$(git write-tree)" = 00042387d5e4ffeb1b18c5108ca71252dbbef6a2
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/candidate-build.log"
sha256sum "$renderer" > "$results/candidate-binary.sha256"
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/collision_probe.py" render "$renderer" "$results/candidate"
python3 "$evidence/collision_probe.py" compare "$results/baseline" "$results/candidate" | tee "$results/collision-measurements.log"

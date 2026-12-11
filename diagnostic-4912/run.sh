#!/usr/bin/env bash
set -euo pipefail
evidence="$(cd "$(dirname "$0")" && pwd)"
results="$(realpath -m "$2")"
mkdir -p "$results"
cd "$1"
test "$(git rev-parse HEAD)" = c7a04219e7f3466fa2e8c7537f47974c446a4d75
test "$(git rev-parse HEAD^{tree})" = 5b330df808f765b05d22765f2b5c6b0044c69166
test -z "$(git status --porcelain)"
git submodule status --recursive > "$results/submodules.log"
! grep -E '^[+U-]' "$results/submodules.log"
git apply --check --index "$evidence/candidate.patch"
git apply --index "$evidence/candidate.patch"
test "$(git write-tree)" = 00042387d5e4ffeb1b18c5108ca71252dbbef6a2
git write-tree | tee "$results/frozen-tree.txt"
git apply --check --index "$evidence/collision-trace.patch"
git apply --index "$evidence/collision-trace.patch"
git diff --cached --check
git write-tree | tee "$results/instrumented-tree.txt"
cmake --preset linux-opengl -DMLN_WITH_WAYLAND=OFF -DMLN_WITH_X11=ON -DMLN_CREATE_AMALGAMATION=OFF -DCMAKE_BUILD_TYPE=Release 2>&1 | tee "$results/configure.log"
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/build.log"
export LIBGL_ALWAYS_SOFTWARE=1
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/collision_probe_one.py" render "$PWD/build-linux-opengl/bin/mbgl-render" "$results/single-fixture"
for variant in red blue pair; do
  name="far-0.052-$variant"
  grep 'DIAG4912' "$results/single-fixture/$name.log" > "$results/$name.trace"
  grep -q 'DIAG4912 placed' "$results/$name.trace"
done
tail -n 15 "$results/far-0.052-pair.trace"
echo DIAGNOSTIC_TRACE_CAPTURED

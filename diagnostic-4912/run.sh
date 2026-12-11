#!/usr/bin/env bash
# One corrected build. Frozen renders are reused from the prior actual artifact.
set -euo pipefail
evidence="$(cd "$(dirname "$0")" && pwd)"
upstream="$(realpath "$1")"
results="$(realpath -m "$2")"
mkdir -p "$results/frozen"
cd "$upstream"
test "$(git rev-parse HEAD)" = c7a04219e7f3466fa2e8c7537f47974c446a4d75
test "$(git rev-parse HEAD^{tree})" = 5b330df808f765b05d22765f2b5c6b0044c69166
test -z "$(git status --porcelain)"
git submodule status --recursive > "$results/submodules.log"
! grep -E '^[+U-]' "$results/submodules.log"
git apply --index "$evidence/frozen.patch"
test "$(git write-tree)" = 00042387d5e4ffeb1b18c5108ca71252dbbef6a2
git write-tree > "$results/frozen-tree.txt"
git apply --index --check "$evidence/endpoint-experiment.patch"
git apply --index "$evidence/endpoint-experiment.patch"
git diff --cached --check
test "$(cat "$evidence/experiment-tree.txt")" = 42404f19a7d0aec6515227af2c21940209c0658a
test "$(git write-tree)" = 42404f19a7d0aec6515227af2c21940209c0658a
git write-tree > "$results/experiment-tree.txt"
cmake --preset linux-opengl -DMLN_WITH_WAYLAND=OFF -DMLN_WITH_X11=ON -DMLN_CREATE_AMALGAMATION=OFF -DCMAKE_BUILD_TYPE=Release 2>&1 | tee "$results/configure.log"
cmake --build build-linux-opengl --target mbgl-render --parallel 2 2>&1 | tee "$results/build.log"
renderer="$upstream/build-linux-opengl/bin/mbgl-render"
sha256sum "$renderer" > "$results/experiment-binary.sha256"
base64 --decode "$evidence/frozen-collision.b64" > "$results/frozen-collision-sample.zip"
echo "ef5c3b76994f989376d8f4adc3f19ce7205959453ea5ec020cd484eeb901667d  $results/frozen-collision-sample.zip" | sha256sum -c -
python3 - "$results/frozen-collision-sample.zip" "$results/frozen" <<'PY'
import sys, pathlib, zipfile
z=zipfile.ZipFile(sys.argv[1]); dest=pathlib.Path(sys.argv[2])
for case in ['near-0.030','near-0.050','far-0.052','far-0.080']:
    for variant in ['red','blue','pair']:
        name=f'{case}-{variant}.png'
        (dest/name).write_bytes(z.read('candidate/'+name))
PY
export LIBGL_ALWAYS_SOFTWARE=1
xvfb-run -a -s '-screen 0 1280x1024x24 -nolisten tcp' python3 "$evidence/endpoint_probe.py" render "$renderer" "$results/revised"
python3 "$evidence/endpoint_probe.py" compare "$results/frozen" "$results/revised" | tee "$results/measurements.log"

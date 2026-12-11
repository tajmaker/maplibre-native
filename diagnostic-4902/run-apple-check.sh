#!/usr/bin/env bash
set -euo pipefail
source_tree="$(cd "$1" && pwd)"
mode="$2"
here="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
for platform in ios macos; do
  echo "=== $platform $mode ==="
  python3 - "$source_tree/platform/$platform/src/MLNMapView.mm" "$tmp/extracted-helper.inc" <<'PY'
import re,sys
from pathlib import Path
source=Path(sys.argv[1]).read_text()
matches=re.findall(r'^mln::util::UnitBezier MLNUnitBezierForMediaTimingFunction\(CAMediaTimingFunction \*function\) \{\n.*?^\}',source,re.M|re.S)
assert len(matches)==1
Path(sys.argv[2]).write_text(matches[0]+'\n')
print(matches[0])
PY
  xcrun --sdk macosx clang++ -std=c++17 -fobjc-arc -Wall -Wextra -Werror \
    -I"$source_tree/include" -I"$tmp" -framework Foundation -framework QuartzCore \
    "$here/check.mm" -o "$tmp/check"
  "$tmp/check" "$mode"
done

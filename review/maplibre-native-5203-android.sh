#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$GITHUB_WORKSPACE/diagnostics"
out="$GITHUB_WORKSPACE/diagnostics"
cd "$GITHUB_WORKSPACE/source/platform/android"
adb logcat -c
result=0
./gradlew --no-daemon --max-workers=3 -Pmaplibre.abis=x86_64 -PtestBuildType=debug \
  :MapLibreAndroidTestApp:connectedOpenglDebugAndroidTest \
  -Pandroid.testInstrumentationRunnerArguments.class=org.maplibre.android.maps.RevalidatedEmptyTileTest \
  2>&1 | tee "$out/gradle-test.log" || result=$?
adb logcat -d -v threadtime > "$out/android.log"
grep -F 'EmptyTile5203' "$out/android.log"
export GRADLE_TEST_EXIT="$result"
python3 - <<'PY'
import os
from pathlib import Path
import xml.etree.ElementTree as ET

test_name = "idleAfterConditionalNotModifiedOnExpiredEmptyVectorTile"
test_class = "org.maplibre.android.maps.RevalidatedEmptyTileTest"
files = Path("MapLibreAndroidTestApp/build/outputs/androidTest-results").rglob("*.xml")
cases = [case for path in files for case in ET.parse(path).iter("testcase")]
assert len(cases) == 1, f"Expected one actual instrumentation result, got {len(cases)}"
case = cases[0]
assert case.get("classname") == test_class and case.get("name") == test_name, case.attrib
assert case.find("skipped") is None and case.find("error") is None, ET.tostring(case)
failure = case.find("failure")
exit_code = int(os.environ["GRADLE_TEST_EXIT"])
if os.environ["VERSION_UNDER_TEST"] == "upstream":
    assert exit_code != 0 and failure is not None, "Upstream did not reproduce"
    assert "MAPLIBRE_5203: No idle after revalidated empty vector tile" in ET.tostring(failure, encoding="unicode")
    print("Upstream reproduced the precise map-idle failure after revalidation")
else:
    assert exit_code == 0 and failure is None, ET.tostring(case)
    print("Candidate became idle after revalidation")
PY

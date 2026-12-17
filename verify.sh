#!/bin/sh
# Read-only check: verify resource replacements and runtime patches
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
ROOT=${DEADLINE_ROOT:-/Applications/Thinkbox/Deadline10}
PY="$ROOT/Resources/python3/python"
echo "== Resources"
"$PY" -I "$SRC/tools/apply_resources.py" --root "$ROOT" --check
echo "== UI references"
"$PY" -I "$SRC/tools/patch_ui_refs.py" --root "$ROOT" --check
echo "== Runtime patches"
SP="$ROOT/Resources/python3/Frameworks/Python.framework/Versions/Current/lib/python3.10/site-packages"
[ -d "$SP" ] || SP=$(find "$ROOT/Resources/python3/Frameworks/Python.framework/Versions" -type d -name site-packages | head -1)
for f in deadline_hidpi.py sitecustomize.py; do
  [ -f "$SP/$f" ] && echo "  $f ok" || echo "  $f missing"
done
echo "== Icons"
for f in DeadlineMonitor.icns DeadlineWorker.icns DeadlineMonitorIcon.png DeadlineWorkerTray.png; do
  [ -f "$ROOT/Resources/$f" ] && echo "  $f ok" || echo "  $f missing"
done

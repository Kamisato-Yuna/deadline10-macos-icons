#!/bin/sh
# 只读核对：资源是否已是替换后的版本、运行时补丁是否就位
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
ROOT=${DEADLINE_ROOT:-/Applications/Thinkbox/Deadline10}
PY="$ROOT/Resources/python3/python"
echo "== 资源"
"$PY" -I "$SRC/tools/apply_resources.py" --root "$ROOT" --check
echo "== UI 引用"
"$PY" -I "$SRC/tools/patch_ui_refs.py" --root "$ROOT" --check
echo "== 运行时补丁"
SP="$ROOT/Resources/python3/Frameworks/Python.framework/Versions/Current/lib/python3.10/site-packages"
[ -d "$SP" ] || SP=$(find "$ROOT/Resources/python3/Frameworks/Python.framework/Versions" -type d -name site-packages | head -1)
for f in deadline_hidpi.py sitecustomize.py; do
  [ -f "$SP/$f" ] && echo "  $f ok" || echo "  $f 缺失"
done
echo "== 图标"
for f in DeadlineMonitor.icns DeadlineWorker.icns DeadlineMonitorIcon.png DeadlineWorkerTray.png; do
  [ -f "$ROOT/Resources/$f" ] && echo "  $f ok" || echo "  $f 缺失"
done

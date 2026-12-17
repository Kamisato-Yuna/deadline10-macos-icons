#!/bin/sh
# Deadline 10 外观替换包 —— 安装/升级后重跑
#   sudo sh install.sh [--root /Applications/Thinkbox/Deadline10]
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
ROOT=${DEADLINE_ROOT:-/Applications/Thinkbox/Deadline10}
while [ $# -gt 0 ]; do
  case "$1" in
    --root) ROOT=$2; shift 2 ;;
    *) echo "未知参数: $1"; exit 2 ;;
  esac
done
[ "$(id -u)" = 0 ] || [ "${SKIP_ROOT_CHECK:-0}" = 1 ] || { echo "请用 sudo 运行"; exit 1; }
[ -d "$ROOT/Resources/python3/UI" ] || { echo "找不到 Deadline 客户端: $ROOT"; exit 1; }

RES="$ROOT/Resources"
UI="$RES/python3/UI"
PY="$RES/python3/python"
SP="$RES/python3/Frameworks/Python.framework/Versions/Current/lib/python3.10/site-packages"
[ -d "$SP" ] || SP=$(find "$RES/python3/Frameworks/Python.framework/Versions" -type d -name site-packages | head -1)
[ -d "$SP" ] || { echo "找不到 site-packages"; exit 1; }

STAMP=$(date +%Y%m%d-%H%M%S)
BAK="$ROOT/.deadline-appearance-backup/$STAMP"
mkdir -p "$BAK"

echo "== 1/4 应用图标（icns / Dock PNG / 菜单栏）"
for f in "$RES/DeadlineMonitor.icns" "$RES/DeadlineLauncher.icns" "$RES/DeadlineWorker.icns" \
         "$RES/DeadlineMonitorIcon.png" "$RES/DeadlineWorkerIcon.png" "$RES/DeadlineLauncherIcon.png" \
         "$RES/DeadlineWorkerTray.png" "$RES/DeadlineLauncherTray.png"; do
  [ -f "$f" ] && { mkdir -p "$BAK/$(dirname "${f#$ROOT/}")"; cp -p "$f" "$BAK/${f#$ROOT/}"; }
done
install -m 644 "$SRC/icons/monitor.icns" "$RES/DeadlineMonitor.icns"
install -m 644 "$SRC/icons/launcher.icns" "$RES/DeadlineLauncher.icns"
install -m 644 "$SRC/icons/worker.icns" "$RES/DeadlineWorker.icns"
install -m 644 "$SRC/icons/monitor-icon.png" "$RES/DeadlineMonitorIcon.png"
install -m 644 "$SRC/icons/worker-icon.png" "$RES/DeadlineWorkerIcon.png"
install -m 644 "$SRC/icons/launcher-icon.png" "$RES/DeadlineLauncherIcon.png"
install -m 644 "$SRC/icons/worker-tray.png" "$RES/DeadlineWorkerTray.png"
install -m 644 "$SRC/icons/launcher-tray.png" "$RES/DeadlineLauncherTray.png"
save_one() {  # save_one <abs file> —— 备份到与本轮相同的 stamp
  [ -f "$1" ] && { mkdir -p "$BAK/$(dirname "${1#$ROOT/}")"; cp -p "$1" "$BAK/${1#$ROOT/}"; }
}
for app in DeadlineMonitor10 DeadlineWorker10 DeadlineLauncher10; do
  [ -d "$ROOT/$app.app/Contents/Resources" ] && {
    case $app in
      DeadlineMonitor10) save_one "$ROOT/$app.app/Contents/Resources/DeadlineMonitor.icns" ;;
      DeadlineWorker10)  save_one "$ROOT/$app.app/Contents/Resources/DeadlineWorker.icns" ;;
      DeadlineLauncher10) save_one "$ROOT/$app.app/Contents/Resources/DeadlineLauncher.icns"; save_one "$ROOT/$app.app/Contents/Resources/DeadlineWorker.icns" ;;
    esac
  }
done
for app in DeadlineMonitor10 DeadlineWorker10 DeadlineLauncher10; do
  [ -d "$ROOT/$app.app/Contents/Resources" ] && {
    case $app in
      DeadlineMonitor10) install -m 644 "$SRC/icons/monitor.icns" "$ROOT/$app.app/Contents/Resources/DeadlineMonitor.icns" ;;
      DeadlineWorker10)  install -m 644 "$SRC/icons/worker.icns"  "$ROOT/$app.app/Contents/Resources/DeadlineWorker.icns" ;;
      DeadlineLauncher10) for n in DeadlineLauncher.icns DeadlineWorker.icns; do
            [ -f "$ROOT/$app.app/Contents/Resources/$n" ] && install -m 644 "$SRC/icons/$( [ "$n" = DeadlineLauncher.icns ] && echo launcher || echo worker).icns" "$ROOT/$app.app/Contents/Resources/$n"; done ;;
    esac
  }
done

echo "== 2/4 Qt 资源图标（按名字重放，未匹配条目会跳过）"
"$PY" -I "$SRC/tools/apply_resources.py" --root "$ROOT" --backup-stamp "$STAMP"
"$PY" -I "$SRC/tools/patch_ui_refs.py" --root "$ROOT" --backup-stamp "$STAMP"

echo "== 3/4 运行时渲染补丁（HiDPI / 菜单 / 进度条 / 按钮）"
[ -f "$SP/sitecustomize.py" ] && cp -p "$SP/sitecustomize.py" "$BAK/sitecustomize.py"
[ -f "$SP/deadline_hidpi.py" ] && cp -p "$SP/deadline_hidpi.py" "$BAK/deadline_hidpi.py"
install -m 644 "$SRC/runtime/deadline_hidpi.py" "$SP/deadline_hidpi.py"
install -m 644 "$SRC/runtime/sitecustomize.py" "$SP/sitecustomize.py"

echo "== 4/4 刷新系统图标缓存"
if [ "${SKIP_SYSTEM_REFRESH:-0}" != 1 ]; then
  touch "$ROOT"/*.app 2>/dev/null || true
  rm -rf /Library/Caches/com.apple.iconservices.store 2>/dev/null || true
  killall Dock 2>/dev/null || true
fi

HAD_SITECUSTOMIZE=0; [ -f "$BAK/sitecustomize.py" ] && HAD_SITECUSTOMIZE=1
cat > "$BAK/install-info.txt" <<EOF
date=$STAMP
had_sitecustomize=$HAD_SITECUSTOMIZE
root=$ROOT
sp=$SP
EOF
echo
echo "完成。备份在 $BAK"
echo "请重启 DeadlineMonitor10 / DeadlineWorker10 / DeadlineLauncher10 生效。"
echo "关闭运行时补丁: 设置环境变量 DEADLINE_NO_HIDPI_FIX=1，或删 $SP/sitecustomize.py"

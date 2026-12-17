#!/bin/sh
# 还原上一次 install.sh 做的全部替换
set -e
ROOT=${DEADLINE_ROOT:-/Applications/Thinkbox/Deadline10}
[ "$(id -u)" = 0 ] || [ "${SKIP_ROOT_CHECK:-0}" = 1 ] || { echo "请用 sudo 运行"; exit 1; }
BAKROOT="$ROOT/.deadline-appearance-backup"
[ -d "$BAKROOT" ] || { echo "没有备份目录"; exit 1; }
STAMP=
for s in $(ls "$BAKROOT" | sort -r); do
  if [ -f "$BAKROOT/$s/install-info.txt" ]; then STAMP=$s; break; fi
done
[ -n "$STAMP" ] || { echo "找不到 install-info.txt"; exit 1; }
echo "使用备份: $STAMP"
SP=$(sed -n 's/^sp=//p' "$BAKROOT/$STAMP/install-info.txt" 2>/dev/null)
if [ -n "$SP" ]; then
  rm -f "$SP/deadline_hidpi.py"
  [ -f "$BAKROOT/$STAMP/sitecustomize.py" ] && cp -p "$BAKROOT/$STAMP/sitecustomize.py" "$SP/sitecustomize.py"
fi
( cd "$BAKROOT/$STAMP" && find . -type f ! -name install-info.txt ! -name sitecustomize.py | while read f; do
    rel=${f#./}
    [ -f "$ROOT/$rel" ] && cp -p "$f" "$ROOT/$rel"
  done )
if [ "${SKIP_SYSTEM_REFRESH:-0}" != 1 ]; then
  rm -rf /Library/Caches/com.apple.iconservices.store 2>/dev/null || true
  killall Dock 2>/dev/null || true
fi
echo "已还原。请重启 Deadline 各程序。"

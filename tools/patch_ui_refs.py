#!/usr/bin/env python3
"""把 UI pyc 里对资源名的引用改到新名字（.png→.svg），并把 Dock/托盘图标指向磁盘 PNG。

按名字重放、不依赖偏移；目标版本里没有的引用自动跳过。
"""
import argparse
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcc import pyc_replace_strings, pyc_strings

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build_fn(root):
    res = os.path.join(root, 'Resources')
    man = json.load(open(os.path.join(HERE, 'manifest.json')))
    renamed = sorted({os.path.basename(it['from'])[:-4]
                      for items in man['files'].values() for it in items
                      if it['from'] != it['to']})
    pat = (re.compile(rb'(?<![A-Za-z0-9_])(' +
                      b'|'.join(re.escape(n.encode()) for n in renamed) + rb')\.png')
           if renamed else None)
    dock = {
        ':/DeadlineUI/Icons/Deadline_Monitor_48.ico': os.path.join(res, 'DeadlineMonitorIcon.png'),
        ':/DeadlineUI/Icons/Deadline_Worker_48.ico': os.path.join(res, 'DeadlineWorkerIcon.png'),
        ':/DeadlineUI/Icons/Deadline_Launcher.ico': os.path.join(res, 'DeadlineLauncherIcon.png'),
        ':/DeadlineUI/Icons/Deadline_Launcher_48.ico': os.path.join(res, 'DeadlineLauncherTray.png'),
    }

    def fn(s):
        if s in dock:
            return dock[s]
        if pat is None or '.png' not in s:
            return None
        b = s.encode()
        nb = pat.sub(lambda m: m.group(1) + b'.svg', b)
        return nb.decode() if nb != b else None
    return fn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/Applications/Thinkbox/Deadline10')
    ap.add_argument('--check', action='store_true', help='只统计将改动的文件数')
    ap.add_argument('--backup-stamp', default=None, help='一次安装共用一个备份目录')
    args = ap.parse_args()
    ui = os.path.join(args.root, 'Resources', 'python3', 'UI')
    fn = build_fn(args.root)
    stamp = getattr(args, 'backup_stamp', None) or time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(args.root, '.deadline-appearance-backup', stamp, 'Resources', 'python3', 'UI')
    changed = []
    for dp, _, fs in os.walk(ui):
        if os.path.basename(dp) == 'Resources':
            continue
        for f in fs:
            if not f.endswith('.pyc'):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, ui)
            if args.check:
                try:
                    hit = any(fn(s) not in (None, s) for s in pyc_strings(p))
                except Exception:
                    hit = False
                if hit:
                    changed.append(rel)
                continue
            tmp = p + '.new'
            shutil.copy2(p, tmp)
            if pyc_replace_strings(tmp, fn):
                changed.append(rel)
                os.makedirs(os.path.join(bak, os.path.dirname(rel)), exist_ok=True)
                shutil.copy2(p, os.path.join(bak, rel))
                os.replace(tmp, p)
            else:
                os.unlink(tmp)
    print(('would patch' if args.check else 'patched'), len(changed), 'pyc')
    for r in changed[:10]:
        print('  ', r)
    if changed and not args.check:
        print('backup:', bak)


if __name__ == '__main__':
    main()

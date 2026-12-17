#!/usr/bin/env python3
"""把 manifest.json 里的替换/改名应用到客户端资源 pyc。"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcc import Rcc

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATHS = {
    'ThinkboxResources.pyc': 'Resources/python3/UI/ThinkboxUI/Resources/ThinkboxResources.pyc',
    'DeadlineResources.pyc': 'Resources/python3/UI/DeadlineUI/Resources/DeadlineResources.pyc',
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='/Applications/Thinkbox/Deadline10')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--backup-stamp', default=None, help='一次安装共用一个备份目录')
    args = ap.parse_args()
    man = json.load(open(os.path.join(HERE, 'manifest.json')))
    stamp = getattr(args, 'backup_stamp', None) or time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(args.root, '.deadline-appearance-backup', stamp)
    total = 0
    for res_name, items in man['files'].items():
        path = os.path.join(args.root, PATHS[res_name])
        if not os.path.exists(path):
            print('缺少资源文件，跳过:', path)
            continue
        r = Rcc(path)
        have = set(r.names_of())
        cur = {e['name']: e['payload'] for e in r.entries}
        change = {}
        missing = []
        for it in items:
            if it['from'] not in have:
                if it['to'] in have:
                    continue                      # 已经应用过
                missing.append(it['from'])
                continue
            payload = open(os.path.join(HERE, 'assets', it['asset']), 'rb').read()
            assert hashlib.sha256(payload).hexdigest() == it['sha256']
            if it['to'] == it['from'] and cur.get(it['from']) == payload:
                continue                          # 已经替换过
            change[it['from']] = (it['to'], payload)
        if not change:
            print(res_name, '已是最新（%d 条未匹配）' % len(missing))
            continue
        if args.check:
            print(res_name, '将改', len(change), '条，未匹配', len(missing))
            total += len(change)
            continue
        out = r.rewrite(change)
        bdir = os.path.join(bak, os.path.dirname(PATHS[res_name]))
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(path, os.path.join(bdir, res_name))
        open(path, 'wb').write(out)
        # 回读校验
        r2 = Rcc(path)
        have2 = {e['name']: e['payload'] for e in r2.entries}
        bad = [k for k, (nk, pl) in change.items()
               if have2.get(nk) != pl or (nk != k and k in have2)]
        print(res_name, '改', len(change), '条，未匹配', len(missing), '校验异常', len(bad))
        if missing[:5]:
            print('  未匹配示例:', missing[:5])
        total += len(change)
    print('完成，共改', total, '条' if args.check else '条；备份 ' + bak)


if __name__ == '__main__':
    main()

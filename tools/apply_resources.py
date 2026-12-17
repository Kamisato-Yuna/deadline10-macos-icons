#!/usr/bin/env python3
"""Apply replacements and renames from manifest.json to client resource pyc files."""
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
    ap.add_argument('--backup-stamp', default=None, help='Use one backup directory per install')
    args = ap.parse_args()
    man = json.load(open(os.path.join(HERE, 'manifest.json')))
    stamp = getattr(args, 'backup_stamp', None) or time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(args.root, '.deadline-appearance-backup', stamp)
    total = 0
    for res_name, items in man['files'].items():
        path = os.path.join(args.root, PATHS[res_name])
        if not os.path.exists(path):
            print('Resource file not found; skipping:', path)
            continue
        r = Rcc(path)
        have = set(r.names_of())
        cur = {e['name']: e['payload'] for e in r.entries}
        change = {}
        missing = []
        for it in items:
            if it['from'] not in have:
                if it['to'] in have:
                    continue                      # Already applied
                missing.append(it['from'])
                continue
            payload = open(os.path.join(HERE, 'assets', it['asset']), 'rb').read()
            assert hashlib.sha256(payload).hexdigest() == it['sha256']
            if it['to'] == it['from'] and cur.get(it['from']) == payload:
                continue                          # Already replaced
            change[it['from']] = (it['to'], payload)
        if not change:
            print(res_name, 'Up to date (%d unmatched)' % len(missing))
            continue
        if args.check:
            print(res_name, 'Would change', len(change), 'entries; unmatched', len(missing))
            total += len(change)
            continue
        out = r.rewrite(change)
        bdir = os.path.join(bak, os.path.dirname(PATHS[res_name]))
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(path, os.path.join(bdir, res_name))
        open(path, 'wb').write(out)
        # Read-back verification
        r2 = Rcc(path)
        have2 = {e['name']: e['payload'] for e in r2.entries}
        bad = [k for k, (nk, pl) in change.items()
               if have2.get(nk) != pl or (nk != k and k in have2)]
        print(res_name, 'Changed', len(change), 'unmatched', len(missing), 'errors', len(bad))
        if missing[:5]:
            print('  Unmatched examples:', missing[:5])
        total += len(change)
    print('Done: changed', total, 'entries' if args.check else 'entries; backup ' + bak)


if __name__ == '__main__':
    main()

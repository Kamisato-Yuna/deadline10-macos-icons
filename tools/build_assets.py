#!/usr/bin/env python3
"""One-time: build assets/ and manifest.json from original and edited resources for packaging."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcc import Rcc

PAIRS = [
    ('ThinkboxResources.pyc',
     os.environ.get('ORIG_THINKBOX_PYC', '/path/to/orig-ThinkboxResources.pyc'),
     '/Applications/Thinkbox/Deadline10/Resources/python3/UI/ThinkboxUI/Resources/ThinkboxResources.pyc'),
    ('DeadlineResources.pyc',
     os.environ.get('ORIG_DEADLINE_PYC', '/path/to/orig-DeadlineResources.pyc'),
     '/Applications/Thinkbox/Deadline10/Resources/python3/UI/DeadlineUI/Resources/DeadlineResources.pyc'),
]

MANIFEST = {'format': 1, 'files': {}}

for res_name, orig, cur in PAIRS:
    a = {e['name']: e['payload'] for e in Rcc(orig).entries}
    b = {e['name']: e['payload'] for e in Rcc(cur).entries}
    key = res_name.split('.')[0].lower()
    adir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', key)
    os.makedirs(adir, exist_ok=True)
    items = []
    for name in sorted(b):
        if name in a:
            if a[name] != b[name]:
                items.append({'from': name, 'to': name, 'asset': None, 'payload': b[name]})
        else:
            stem, _, ext = name.rpartition('.')
            src = stem + '.png'
            if src in a and ext == 'svg':
                items.append({'from': src, 'to': name, 'asset': None, 'payload': b[name]})
            else:
                raise SystemExit('Unmatched new entry: %s' % name)
    for it in items:
        digest = hashlib.sha256(it.pop('payload')).hexdigest()
        rel = os.path.join(key, digest[:16] + '.bin')
        dst = os.path.join(os.path.dirname(adir), rel)
        if not os.path.exists(dst):
            cnt = b[it['to']]
            open(dst, 'wb').write(cnt)
        it['asset'] = rel
        it['sha256'] = digest
    MANIFEST['files'][res_name] = items
    print(res_name, 'items', len(items))

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'manifest.json')
json.dump(MANIFEST, open(out, 'w'), indent=1, sort_keys=True)
print('manifest ->', out)

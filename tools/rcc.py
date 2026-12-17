"""pyrcc5 生成的 Qt 资源 pyc 读写（Python 3.10，Deadline 自带解释器运行）。

只做两件事：按名字替换/改名的文件条目、重建 pyc。
不依赖任何偏移常量；目录树结构原样保留。
"""
import marshal
import struct
import zlib


def _qhash(s):
    h = 0
    for ch in s:
        h = (h << 4) + ord(ch)
        h ^= (h & 0xF0000000) >> 23
        h &= 0x0FFFFFFF
    return h


class Rcc:
    def __init__(self, path):
        self.path = path
        raw = open(path, 'rb').read()
        self.header = raw[:16]
        self.co = marshal.loads(raw[16:])
        self._locate()
        self.entries = self._walk()

    # ---- 解析 -------------------------------------------------------------
    def _locate(self):
        consts = list(self.co.co_consts)
        cand = [i for i, x in enumerate(consts)
                if isinstance(x, bytes) and 6 <= len(x) <= 1 << 20]
        names_i = None
        trees = []
        for ni in cand:
            blob = consts[ni]
            ln = struct.unpack('>H', blob[:2])[0]
            if not (2 <= ln <= 200 and len(blob) >= 6 + ln * 2):
                continue
            try:
                s = blob[6:6 + ln * 2].decode('utf-16-be')
            except Exception:
                continue
            if not s or any(ord(c) < 32 for c in s):
                continue
            found = []
            for i, x in enumerate(consts):
                if i == ni or not isinstance(x, bytes) or len(x) < 14:
                    continue
                for rec in (14, 22):
                    if len(x) % rec == 0 and self._tree_ok(x, rec, blob):
                        found.append((i, rec, x))
                        break
            if found:
                names_i, trees = ni, found
                break
        if names_i is None:
            raise RuntimeError('无法识别资源结构: %s' % self.path)
        used = {names_i} | {t[0] for t in trees}
        size, data_i = -1, None
        for i, x in enumerate(consts):
            if i in used or not isinstance(x, bytes):
                continue
            if len(x) > size:
                size, data_i = len(x), i
        if data_i is None:
            raise RuntimeError('无法定位资源数据: %s' % self.path)
        self.names_i, self.names = names_i, consts[names_i]
        self.data_i, self.data = data_i, consts[data_i]
        self.trees = trees
        _, self.rec, self.tree = min(trees, key=lambda t: t[1])

    @staticmethod
    def _tree_ok(b, rec, names):
        n = len(b) // rec
        if n == 0 or len(names) < 6:
            return False
        for i in range(min(n, 40)):
            off = struct.unpack('>I', b[i * rec:i * rec + 4])[0]
            if off + 6 > len(names):
                return False
            ln = struct.unpack('>H', names[off:off + 2])[0]
            if off + 6 + ln * 2 > len(names):
                return False
        return True

    def name_at(self, off):
        ln = struct.unpack('>H', self.names[off:off + 2])[0]
        return self.names[off + 6:off + 6 + ln * 2].decode('utf-16-be')

    def _walk(self):
        out = []
        seen = set()

        def walk(idx, prefix):
            o = idx * self.rec
            noff, flags = struct.unpack('>IH', self.tree[o:o + 6])
            a, b = struct.unpack('>II', self.tree[o + 6:o + 14])
            name = self.name_at(noff)
            if flags & 2:
                if idx in seen:
                    return
                seen.add(idx)
                for j in range(a):
                    walk(b + j, prefix + name + '/')
            else:
                ln = struct.unpack('>I', self.data[b:b + 4])[0]
                payload = self.data[b + 4:b + 4 + ln]
                if flags & 1:
                    payload = zlib.decompress(payload[4:])
                out.append(dict(node=idx, name=prefix + name, leaf=name, flags=flags, payload=payload))
        walk(0, '')
        return out

    # ---- 写回 -------------------------------------------------------------
    def rewrite(self, change):
        """change: {旧全名: (新全名或 None, 新数据或 None)}，None 表示保持不变。"""
        names = bytearray(self.names)
        added = {}

        def add_name(s):
            if s in added:
                return added[s]
            enc = s.encode('utf-16-be')
            off = len(names)
            names.extend(struct.pack('>HI', len(s), _qhash(s)))
            names.extend(enc)
            added[s] = off
            return off

        trees = [(i, rec, bytearray(buf)) for i, rec, buf in self.trees]
        data = bytearray()
        cur = 0
        for e in self.entries:
            new_name, payload = change.get(e['name'], (None, None))
            if payload is None:
                payload = e['payload']
            if new_name is None:
                new_name = e['name']
            if new_name == e['name']:
                noff = struct.unpack('>I', self.trees[0][2][e['node'] * self.rec:e['node'] * self.rec + 4])[0]
            else:
                noff = add_name(new_name.rsplit('/', 1)[-1])
            off = cur
            data.extend(struct.pack('>I', len(payload)))
            data.extend(payload)
            cur = len(data)
            for _, rec, buf in trees:
                o = e['node'] * rec
                struct.pack_into('>I', buf, o, noff)
                struct.pack_into('>H', buf, o + 4, 0)
                struct.pack_into('>I', buf, o + 10, off)

        consts = list(self.co.co_consts)
        consts[self.names_i] = bytes(names)
        consts[self.data_i] = bytes(data)
        for (i, rec, buf) in trees:
            consts[i] = bytes(buf)
        co = self.co.replace(co_consts=tuple(consts))
        return self.header + marshal.dumps(co)

    def names_of(self):
        return [e['name'] for e in self.entries]


def pyc_strings(path):
    """递归取出 pyc 里所有 str 常量（用于 UI 引用改写）。"""
    raw = open(path, 'rb').read()
    co = marshal.loads(raw[16:])
    out = []

    def walk(c):
        for k in c.co_consts:
            if isinstance(k, str):
                out.append(k)
            elif hasattr(k, 'co_consts') and hasattr(k, 'co_code'):
                walk(k)
    walk(co)
    return out


def pyc_replace_strings(path, mapping):
    """按字符串常量整体替换；mapping: {old: new} 或 callable(old)->new|None。返回是否改动。"""
    fn = mapping if callable(mapping) else (lambda s: mapping.get(s))
    raw = open(path, 'rb').read()
    co = marshal.loads(raw[16:])
    changed = [False]

    def walk(c):
        cs = []
        hit = False
        for k in c.co_consts:
            if isinstance(k, str):
                nk = fn(k)
                if nk is not None and nk != k:
                    cs.append(nk)
                    hit = True
                    continue
            elif hasattr(k, 'co_consts') and hasattr(k, 'co_code'):
                nk = walk(k)
                if nk != k:
                    cs.append(nk)
                    hit = True
                    continue
            cs.append(k)
        if not hit:
            return c
        changed[0] = True
        return c.replace(co_consts=tuple(cs))

    co2 = walk(co)
    if not changed[0]:
        return False
    open(path, 'wb').write(raw[:16] + marshal.dumps(co2))
    return True

# -*- coding: utf-8 -*-
"""PILL.BIG 묶음 읽기(2026-12-13) — 머리: u32 개수 + 항목 12 B(해시 u32, 크기 u32, 오프셋 u32 바이트).
  python tools/pill.py list        → 목록(해시 크기 오프셋 매직)
  python tools/pill.py dump        → work/pill/<번호>_<해시>.bin"""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIG = os.path.join(ROOT, 'work', 'disc0', 'KAIN', 'PILL.BIG')


def entries(d=None):
    d = d or open(BIG, 'rb').read()
    n = struct.unpack_from('<I', d, 0)[0]
    return [struct.unpack_from('<3I', d, 4 + i * 12) for i in range(n)]


if __name__ == '__main__':
    d = open(BIG, 'rb').read(); E = entries(d)
    if sys.argv[1] == 'list':
        for i, (h, s, o) in enumerate(E):
            print('%4d %08x %8d %9x %s' % (i, h, s, o, d[o:o + 8].hex()))
    else:
        out = os.path.join(ROOT, 'work', 'pill'); os.makedirs(out, exist_ok=True)
        for i, (h, s, o) in enumerate(E):
            open(os.path.join(out, '%04d_%08x.bin' % (i, h)), 'wb').write(d[o:o + s])

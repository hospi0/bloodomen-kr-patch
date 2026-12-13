# -*- coding: utf-8 -*-
"""SLUS_000.27 안 주소 참조(lui+addiu/ori/lw 등 하위 16비트) 찾기.  python tools/xref.py 0x80011ca8"""
import struct, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = open(os.path.join(ROOT, 'work', 'disc0', 'SLUS_000.27'), 'rb').read(); B = 0x80010000 - 0x800
for a in sys.argv[1:]:
    t = int(a, 16); lo = t & 0xffff; hi = (t >> 16) + (lo >= 0x8000)
    for o in range(0x800, len(d) - 4, 4):
        w = struct.unpack_from('<I', d, o)[0]
        if (w & 0xffff) == lo and (w >> 26) in (8, 9, 13, 32, 33, 35, 36, 37, 40, 41, 43):
            for k in range(1, 12):
                w2 = struct.unpack_from('<I', d, o - 4 * k)[0]
                if (w2 >> 26) == 15 and (w2 & 0xffff) == hi:
                    print(a, '참조', hex(o + B)); break

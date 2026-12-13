# -*- coding: utf-8 -*-
"""PILL.BIG 안 VAG(VAGp 머리 48 B, 율 = 머리 +0x10 BE) → work/voice/vag/<이름>.wav (2026-12-13)"""
import os, sys, wave, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from fag_dump import spu, items
if __name__ == '__main__':
    od = os.path.join(ROOT, 'work', 'voice', 'vag'); os.makedirs(od, exist_ok=True)
    for n, d in items(('.VAG',)):
        if d[:4] != b'VAGp': print('머리 다름', n, d[:8]); continue
        r = struct.unpack_from('>I', d, 0x10)[0]; pcm = spu(d[0x30:])
        w = wave.open(os.path.join(od, n[:-4] + '.wav'), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(r); w.writeframes(pcm.tobytes()); w.close()
        print(n, r, '%.2fs' % (len(pcm) / r))

# -*- coding: utf-8 -*-
"""PILL.BIG 음성 FAG(AV####·DES##) → WAV(2026-12-13).
형식: 머리 없는 SPU ADPCM 16 B 블록(첫 블록 0) · 끝 = 플래그 bit0 블록 · 2 KB 채움.
속도: 재생 함수 0x8005ac3c(a0=번호, a1=1 AV / 2 DES / 0 SONG.VAG) 가 0x80059184(a1=피치) 에 0x400 → 11,025 Hz 모노.
  python tools/fag_dump.py  → work/voice/fag/<이름>.wav"""
import os, sys, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RATE = 11025
F = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]


def spu(b):
    out = []; s1 = s2 = 0
    for i in range(0, len(b) - 15, 16):
        sh, fl = b[i] & 15, min(b[i] >> 4, 4); f0, f1 = F[fl]
        for j in range(28):
            n = (b[i + 2 + j // 2] >> (4 * (j & 1))) & 15
            if n >= 8: n -= 16
            v = ((n << 12) >> sh) + ((s1 * f0 + s2 * f1 + 32) >> 6)
            v = max(-32768, min(32767, v)); out.append(v); s2, s1 = s1, v
        if b[i + 1] & 1 and i > 0: break
    return np.array(out, '<i2')


def items(pat=('.FAG',)):
    for l in open(os.path.join(ROOT, 'data', 'pill_names.tsv'), encoding='utf-8'):
        i, h, s, n = l.rstrip('\n').split('\t')
        if n.endswith(pat):
            yield n, open(os.path.join(ROOT, 'work', 'pill', '%04d_%s.bin' % (int(i), h)), 'rb').read()


if __name__ == '__main__':
    od = os.path.join(ROOT, 'work', 'voice', 'fag'); os.makedirs(od, exist_ok=True); tot = 0
    for n, d in items():
        pcm = spu(d); tot += len(pcm) / RATE
        w = wave.open(os.path.join(od, n.replace('.FAG', '.wav')), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(pcm.tobytes()); w.close()
    print('합계 %.1f 분' % (tot / 60))

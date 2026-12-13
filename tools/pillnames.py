# -*- coding: utf-8 -*-
"""PILL.BIG 해시 → 이름 찾기(2026-12-13). 해시 = 'GAME/'+이름 대문자, \\ / → ':', 4바이트 LE XOR (0x80059fd0).
실행 파일의 이름 문자열 + 숫자 자리 바꿔 넣기로 후보 생성 → data/pill_names.tsv"""
import os, re, struct, itertools
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pill


def H(name):
    s = (b'GAME/' + name.encode()).upper().replace(b'\\', b':').replace(b'/', b':')
    s += b'\0' * ((-len(s)) % 4); h = 0
    for i in range(0, len(s), 4): h ^= struct.unpack_from('<I', s, i)[0]
    return h


if __name__ == '__main__':
    E = pill.entries(); hs = {h: i for i, (h, s, o) in enumerate(E)}
    d = open(os.path.join(ROOT, 'work', 'disc0', 'SLUS_000.27'), 'rb').read()
    names = set(m.group().decode() for m in re.finditer(rb'[A-Za-z0-9_/\\]{2,}\.[A-Z0-9]{3}', d))
    names |= {n[5:] for n in names if n.startswith('GAME/')}
    exts = sorted({n.rsplit('.', 1)[1] for n in names} | {'TIM', 'VAG', 'FAG', 'CMP', 'SDR', 'CTM', 'SHA', 'SHD', 'SDP', 'SDT', 'ALL', 'RAW', 'TXT', 'BIN', 'DAT', 'VH', 'VB', 'SEQ'})
    found = {}
    for n in sorted(names):
        if H(n) in hs: found[H(n)] = n
        m = list(re.finditer(r'\d+', n))
        if not m: continue
        g = m[-1]; w = len(g.group())
        stems = {n[:g.start()]}
        for st in stems:
            for e in exts:
                for k in range(10 ** min(w, 5)):
                    c = '%s%0*d%s.%s' % (st, w, k, n[g.end():].rsplit('.', 1)[0], e)
                    if H(c) in hs: found[H(c)] = c
    out = open(os.path.join(ROOT, 'data', 'pill_names.tsv'), 'w', encoding='utf-8')
    for i, (h, s, o) in enumerate(E):
        out.write('%d\t%08x\t%d\t%s\n' % (i, h, s, found.get(h, '')))
    print(len(found), '/', len(E))

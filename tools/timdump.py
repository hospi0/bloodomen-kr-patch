# -*- coding: utf-8 -*-
"""PILL.BIG 안 TIM(매직 0x10) 전부 PNG 로 → work/gfx/<번호>_<이름>.png + 목록 work/gfx/tims.tsv (2026-12-13)"""
import os, struct
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)


def tim_img(d):
    if struct.unpack_from('<I', d, 0)[0] != 0x10: return None
    fl = struct.unpack_from('<I', d, 4)[0]; p = 8; clut = None
    if fl & 8:
        sz, cx, cy, cw, ch = struct.unpack_from('<IHHHH', d, p)
        clut = np.frombuffer(d, '<u2', cw * ch, p + 12).reshape(ch, cw); p += sz
    sz, ix, iy, iw, ih = struct.unpack_from('<IHHHH', d, p); b = d[p + 12:p + 12 + iw * ih * 2]
    if len(b) < iw * ih * 2: return None
    bpp = fl & 3
    if bpp == 0:
        a = np.frombuffer(b, np.uint8).reshape(ih, iw * 2); idx = np.stack([a & 15, a >> 4], -1).reshape(ih, iw * 4)
        c = clut[0][idx]
    elif bpp == 1:
        idx = np.frombuffer(b, np.uint8).reshape(ih, iw * 2); c = clut[0][idx]
    elif bpp == 2:
        c = np.frombuffer(b, '<u2').reshape(ih, iw)
    else: return None
    c = c.astype(np.uint32)
    rgb = np.stack([(c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3], -1).astype(np.uint8)
    return Image.fromarray(rgb), (bpp, ix, iy, iw, ih, None if clut is None else clut.shape)


if __name__ == '__main__':
    od = os.path.join(ROOT, 'work', 'gfx'); os.makedirs(od, exist_ok=True); out = []
    for l in open(os.path.join(ROOT, 'data', 'pill_names.tsv'), encoding='utf-8'):
        i, h, s, n = l.rstrip('\n').split('\t')
        d = open(os.path.join(ROOT, 'work', 'pill', '%04d_%s.bin' % (int(i), h)), 'rb').read()
        try: r = tim_img(d)
        except Exception as e: r = None
        if not r: continue
        im, info = r; nm = '%04d_%s' % (int(i), n or h); im.save(os.path.join(od, nm + '.png'))
        out.append('%s\t%d\t%d\t%s' % (nm, im.width, im.height, info))
    open(os.path.join(od, 'tims.tsv'), 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(len(out))

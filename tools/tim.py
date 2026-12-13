# -*- coding: utf-8 -*-
"""PS1 TIM 그림 읽기/쓰기 (킹스 필드 1 은 글자가 전부 TIM 에 구워져 있다)

  python tools/tim.py info <파일>            # 머리 정보
  python tools/tim.py png  <파일> <출력.png>  # 그림으로 보기

## 규약
```
0x00 u32 0x10            매직
0x04 u32 flag            하위 2비트 = 0:4bpp 1:8bpp 2:16bpp / bit3(0x08) = CLUT 있음
CLUT 블록(있으면)  u32 크기 · u16 x,y,w,h · u16 색 w*h개 (BGR555, bit15=STP)
그림 블록          u32 크기 · u16 x,y,w,h · 화소 (w 는 «VRAM 16비트 칸» 수)
   4bpp 이면 가로 화소 = w*4, 한 바이트에 두 화소(낮은 니블이 왼쪽)
```
킹스 필드 1: 대사·간판·메뉴가 전부 **256x256 4bpp**(파일 32,832 또는 33,312 B).
크기가 고정이라 같은 자리에 되쓰면 ISO 재구성이 필요 없다.
"""
import os, struct, sys


class Tim:
    def __init__(self, data):
        self.raw = bytes(data)
        magic, self.flag = struct.unpack_from('<II', self.raw, 0)
        assert magic == 0x10, 'TIM 이 아니다'
        p = 8
        self.clut = None
        self.clut_off = None
        if self.flag & 8:
            sz, cx, cy, cw, ch = struct.unpack_from('<IHHHH', self.raw, p)
            self.clut_off = p + 12
            self.clut_dim = (cx, cy, cw, ch)
            self.clut = [struct.unpack_from('<H', self.raw, p + 12 + 2 * i)[0] for i in range(cw * ch)]
            p += sz
        sz, ix, iy, iw, ih = struct.unpack_from('<IHHHH', self.raw, p)
        self.img_off = p + 12
        self.img_dim = (ix, iy, iw, ih)
        self.bpp = {0: 4, 1: 8, 2: 16}[self.flag & 3]
        self.w = iw * (4 if self.bpp == 4 else 2 if self.bpp == 8 else 1)
        self.h = ih
        self.stride = iw * 2

    def px(self, x, y):
        if self.bpp == 4:
            b = self.raw[self.img_off + y * self.stride + x // 2]
            return (b & 0xF) if x % 2 == 0 else (b >> 4)
        return self.raw[self.img_off + y * self.stride + x]

    def set_px(self, buf, x, y, v):
        if self.bpp == 4:
            o = self.img_off + y * self.stride + x // 2
            b = buf[o]
            buf[o] = (b & 0xF0) | (v & 0xF) if x % 2 == 0 else (b & 0x0F) | ((v & 0xF) << 4)
        else:
            buf[self.img_off + y * self.stride + x] = v & 0xFF

    def rgb(self, idx):
        c = self.clut[idx]
        return ((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3)

    def to_png(self, path, scale=1):
        from PIL import Image
        im = Image.new('RGB', (self.w, self.h))
        o = im.load()
        for y in range(self.h):
            for x in range(self.w):
                o[x, y] = self.rgb(self.px(x, y))
        if scale > 1:
            im = im.resize((self.w * scale, self.h * scale), Image.NEAREST)
        im.save(path)

    def hist(self):
        """색 번호별 화소 수"""
        h = {}
        for y in range(self.h):
            for x in range(self.w):
                v = self.px(x, y)
                h[v] = h.get(v, 0) + 1
        return h


def main(argv):
    if not argv:
        print(__doc__)
        return
    cmd = argv[0]
    t = Tim(open(argv[1], 'rb').read())
    if cmd == 'info':
        print('%s: %dbpp %dx%d · CLUT %s · 그림 오프셋 0x%X · %d B'
              % (os.path.basename(argv[1]), t.bpp, t.w, t.h,
                 len(t.clut) if t.clut else 0, t.img_off, len(t.raw)))
        if t.clut:
            print('  CLUT:', ' '.join('%d:%02X%02X%02X' % ((i,) + t.rgb(i)) for i in range(min(16, len(t.clut)))))
        h = sorted(t.hist().items(), key=lambda kv: -kv[1])
        print('  색 분포:', ' '.join('%d=%d' % kv for kv in h[:8]))
    elif cmd == 'png':
        t.to_png(argv[2], int(argv[3]) if len(argv) > 3 else 1)
        print('->', argv[2])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1:])

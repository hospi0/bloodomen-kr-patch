# -*- coding: utf-8 -*-
r"""끝 화면(게임 오버·승리·통계·칭호) 한글화(2026-12-13, docs §15·§17).
  표 0x80091950(30 B 칸) 첫 바이트 '1' = 큰 글꼴 CRDLARGE.TIM(PILL 553, 빨강) · '0' = 작은 CRDSMALL.TIM(554, 흰색).
  ⛔ 'END' 뒤 제작진 롤은 손대지 않는다(바뀐 바이트가 롤 칸에 없음을 검사).
  글자 = 1 바이트 번호(글꼴마다 따로): 그리기 0x8006fbcc 색인 = 번호−0x21,
    큰: 10열 24×22 칸, 빈 줄 6~10(색인 60~109 → 번호 0x5D~0x8E) / 작은: 12열 21×18, 빈 줄 6~13(색인 72~167 → 0x69~0xC8)
    빼는 번호: 0x63·0x73(줄 함수가 로고로 그림) · 0x84·0x94(색인 0x63·0x73 = 글자 함수의 로고 특례).
  폭표: 원래 0x80091877(큰 +0 · 작은 +0x3a · 글꼴2 +0x74, 0x5A 까지만, 뒤는 롤 표) → 새 표 B=0x800956DF(상주부 뒤 빈자리,
    큰 B+c · 작은 B+0xA8+c · 글꼴2 B+0x150+c, B+0x21 = 0x80095700 ~ B+0x1AA ≤ 0x8009588F). 원래 ASCII 폭은 그대로 복사.
  python tools/end_kr.py   → 미리보기 work/preview/end_kr.png"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from tim import Tim

FONT = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
EXE = os.path.join(ROOT, 'work', 'disc0', 'SLUS_000.27')
TBL, ROW, END_ROW = 0x80091950, 30, 13           # 13 = 'END'(그 뒤 롤)
OLDW = 0x80091877
B = 0x800956DF
OFF = {1: 0, 0: 0xA8, 2: 0x150}                  # 글꼴 → 폭표 띄움(1 큰 · 0 작은 · 2 글꼴2)
OLD_OFF = {1: 0, 0: 0x3A, 2: 0x74}
PILL_NO = {1: 553, 0: 554}
PILL_FILE = {553: '0553_0f196d39.bin', 554: '0554_040a612f.bin'}
CELL = {1: (24, 22, 10), 0: (21, 18, 12)}
CODES = {1: [c for c in range(0x5D, 0x8F) if c not in (0x63, 0x73, 0x84)],
         0: [c for c in range(0x69, 0xC9) if c not in (0x73, 0x84, 0x94)]}
SIZE = {1: 16, 0: 13}                            # 한글 높이(px) — 원래 대문자 15 / 13
STROKE = {1: 1, 0: 0}                          # 4배 그림 획 보탬(작은 글꼴은 뭉개져 0)
COLOR = {1: (248, 32, 32), 0: (248, 248, 248)}   # 원본 몸통 밝은 단색

# 표 줄(번호 → 한글) — 큰 글꼴
ROWS = {0: '그대는', 1: '죽었다', 3: '살육', 5: '식사', 7: '난도질', 9: '비밀', 11: '명성'}
# (주소, 원문, 한글, 글꼴)
STRS = [
    (0x800A8144, b'YOU ARE', '그대는', 1),
    (0x80012170, b'VICTORIOUS', '승리했다', 1),
    (0x8001219C, b'YOU HAVE', '그대는', 1),
    (0x800121A8, b'PERISHED', '죽었다', 1),
    (0x800A814C, b'WHELP', '애송이', 0),
    (0x800A8154, b'GIMP', '얼간이', 0),
    (0x800A815C, b'BRIDE', '신부', 0),
    (0x800A8164, b'PRINCE', '왕자', 0),
    (0x800A816C, b'COUNT', '백작', 0),
    (0x800A8174, b'BARON', '남작', 0),
    (0x800A817C, b'SAINT', '성인', 0),
    (0x800A8188, b'NONE', '없음', 0),
    (0x800121C4, b'PRINCESS', '공주', 0),
    (0x800121D0, b'BLOOD HUNTER', '피의 사냥꾼', 0),
    (0x800121E0, b'OVERLORD', '대군주', 0),
    (0x800121EC, b'DEVOURER OF WORLDS', '세계를 삼키는 자', 0),
]
# 폭표를 읽는 명령(원래 낱말 → 새 명령)
ASM = [
    (0x800701D8, 'andi $a1, $a1, 0x3a', 'andi $a1, $a1, 0xa8'),
    (0x800701E4, 'addiu $v0, $v0, 0x1877', 'addiu $v0, $v0, 0x56df'),
    (0x8006FA20, 'ori $s3, $zero, 0x74', 'ori $s3, $zero, 0x150'),
    (0x8006FA34, 'ori $s3, $zero, 0x3a', 'ori $s3, $zero, 0xa8'),
    (0x8006FA74, 'addiu $v0, $v0, 0x1877', 'addiu $v0, $v0, 0x56df'),
]


def a2o(a): return a - 0x80010000 + 0x800


def asm(src, base):
    import keystone
    ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
    return bytes(ks.asm('.set noreorder\n.set noat\n' + src, base)[0])


def charset():
    """글꼴마다 쓰는 음절 → 번호"""
    need = {0: [], 1: []}
    for t in ROWS.values():
        need[1] += [c for c in t if c != ' ']
    for _, _, t, f in STRS:
        need[f] += [c for c in t if c != ' ']
    cmap = {}
    for f in (0, 1):
        u = sorted(set(need[f]))
        assert len(u) <= len(CODES[f]), ('글꼴 칸 모자람', f, len(u))
        cmap[f] = dict(zip(u, CODES[f]))
    return cmap


def enc(t, f, cmap):
    return bytes(0x20 if c == ' ' else cmap[f][c] for c in t)


def glyph(ch, f):
    """4배로 그려 줄인 덮임 비율(셀 크기, 왼쪽 맞춤·아래 기준) → (덮임, 잉크 폭)"""
    cw, chh, _ = CELL[f]; S = 4
    top = 2                                       # 원래 대문자 윗선 y 2
    h = SIZE[f]
    size = h * S
    font = ImageFont.truetype(FONT, size)
    # 한글 몸 높이가 h 가 되게 크기 맞춤
    for _ in range(6):
        bb = font.getbbox('한')
        hh = bb[3] - bb[1]
        size = int(round(size * h * S / hh)); font = ImageFont.truetype(FONT, size)
    im = Image.new('L', (cw * S * 2, chh * S * 2), 0)
    d = ImageDraw.Draw(im)
    bb = font.getbbox(ch)
    ref = font.getbbox('한')
    d.text((-bb[0] + S, top * S - ref[1]), ch, font=font, fill=255, stroke_width=STROKE[f], stroke_fill=255)
    a = np.asarray(im, np.float32).reshape(chh * 2, S, cw * 2, S).mean((1, 3)) / 255.0
    a = a[:chh, :]
    xs = np.nonzero(a.max(0) > 0.12)[0]
    w = int(xs.max()) + 1
    assert w <= cw, ('글자가 칸보다 넓음', ch, w)
    assert (a[:, cw:] <= 0.12).all() and (a[chh - 1:, :] <= 0.12).all() if a.shape[0] >= chh else True
    return a[:, :cw], w


def nearest_index(pal, used, rgb):
    best = None
    for k in used:
        d = sum((int(pal[k][i]) - rgb[i]) ** 2 for i in range(3))
        if best is None or d < best[0]: best = (d, k)
    return best[1]


def build_tims(cmap):
    """{PILL 번호: 새 TIM 바이트}, {글꼴: {번호: 폭}}"""
    out, widths = {}, {0: {}, 1: {}}
    for f in (1, 0):
        no = PILL_NO[f]; d = open(os.path.join(ROOT, 'work', 'pill', PILL_FILE[no]), 'rb').read()
        t = Tim(d); raw = bytearray(d)
        img = np.frombuffer(d[t.img_off:t.img_off + 65536], np.uint8).reshape(256, 256)
        vals, cnt = np.unique(img, return_counts=True); bg = int(vals[cnt.argmax()])
        used = [int(v) for v in vals if v != bg]
        pal = [t.rgb(k) for k in range(256)]
        cw, chh, cols = CELL[f]
        for ch, code in cmap[f].items():
            i = code - 0x21; r, c = divmod(i, cols); x0, y0 = c * cw, r * chh
            assert y0 + chh <= 256 and (img[y0:y0 + chh, x0:x0 + cw] == bg).all(), ('빈 칸 아님', f, hex(code))
            a, w = glyph(ch, f)
            for y in range(chh):
                for x in range(cw):
                    v = a[y, x]
                    k = bg if v <= 0.12 else nearest_index(pal, used, tuple(int(cc * min(1.0, v)) for cc in COLOR[f]))
                    raw[t.img_off + (y0 + y) * 256 + x0 + x] = k
            widths[f][code] = w
        out[no] = bytes(raw); assert len(out[no]) == len(d)
    return out, widths


def patch_exe(exe, cmap, widths):
    exe = bytearray(exe); orig = bytes(exe)
    # 표 줄
    for r, t in ROWS.items():
        a = TBL + r * ROW; o = a2o(a)
        assert exe[o] == ord('1') and r < END_ROW
        old = orig[o + 1:o + ROW].split(b'\0')[0]; e = enc(t, 1, cmap)
        assert len(e) <= len(old), (r, t)
        exe[o + 1:o + 1 + len(old) + 1] = e + bytes(len(old) + 1 - len(e))
    # 문자열 칸
    for a, old, t, f in STRS:
        o = a2o(a); assert orig[o:o + len(old) + 1] == old + b'\0', ('원문 다름', hex(a))
        e = enc(t, f, cmap); assert len(e) <= len(old), t
        exe[o:o + len(old) + 1] = e + bytes(len(old) + 1 - len(e))
    # 새 폭표
    for f in (1, 0, 2):
        for c in range(0x21, 0x5B):
            o = a2o(B + OFF[f] + c); assert exe[o] == 0
            exe[o] = orig[a2o(OLDW + OLD_OFF[f] + c)]
        for c, w in widths.get(f, {}).items():
            o = a2o(B + OFF[f] + c); assert exe[o] == 0 and B + OFF[f] + c <= 0x8009588F; exe[o] = w
    # 폭표 읽는 명령
    for a, old, new in ASM:
        o = a2o(a); assert orig[o:o + 4] == asm(old, a), ('명령 원본 다름', hex(a))
        exe[o:o + 4] = asm(new, a)
    # 롤 칸(‘END’ 뒤) 안 바뀜
    ro = a2o(TBL + END_ROW * ROW)
    assert exe[ro:ro + 0x2000] == orig[ro:ro + 0x2000], '제작진 롤 바뀜'
    return bytes(exe)


def build(exe):
    cmap = charset()
    tims, widths = build_tims(cmap)
    return patch_exe(exe, cmap, widths), tims, cmap, widths


def preview(path):
    exe0 = open(EXE, 'rb').read()
    exe, tims, cmap, widths = build(exe0)
    fonts = {}
    for f in (1, 0):
        t = Tim(tims[PILL_NO[f]]); img = np.frombuffer(t.raw[t.img_off:t.img_off + 65536], np.uint8).reshape(256, 256)
        pal = np.array([t.rgb(k) for k in range(256)], np.uint8); vals, cnt = np.unique(img, return_counts=True)
        fonts[f] = (img, pal, int(vals[cnt.argmax()]))
    W = lambda f, c: exe[a2o(B + OFF[f] + c)]

    def draw(canvas, s, y):
        f = 1 if s[:1] == b'1' else 0; s = s[1:]
        img, pal, bg = fonts[f]; cw, chh, cols = CELL[f]
        tot = sum(5 if c == 0x20 else W(f, c) + 1 for c in s); x = (320 - tot) // 2
        for c in s:
            if c == 0x20: x += 5; continue
            r, cc = divmod(c - 0x21, cols); cell = img[r * chh:(r + 1) * chh, cc * cw:(cc + 1) * cw]
            sub = canvas[y:y + chh, x:x + cw]; cell = cell[:sub.shape[0], :sub.shape[1]]; m = cell != bg
            sub[m] = pal[cell][m]
            x += W(f, c) + 1
        return chh

    def screen(lines):
        cv = np.zeros((240, 320, 3), np.uint8); cv[:] = (20, 30, 34); y = 4
        for s in lines: y += draw(cv, s, y)
        return cv
    row = lambda r: exe[a2o(TBL + r * ROW):a2o(TBL + r * ROW) + ROW].split(b'\0')[0]
    s = lambda a: exe[a2o(a):a2o(a) + 24].split(b'\0')[0]
    over = [row(r) for r in range(13)]
    over[4] = b'0 12'; over[6] = b'0 345'; over[8] = b'0 67'; over[10] = b'0 8' + s(0x800A8190); over[12] = b'0 ' + s(0x800A814C)
    vic = list(over); vic[0] = b'1' + s(0x800A8144); vic[1] = b'1' + s(0x80012170); vic[12] = b'0 ' + s(0x800121EC)
    titles = [b'0' + s(a) for a, _, _, f in STRS if f == 0]
    shots = [screen(over), screen(vic), screen(titles)]
    big = np.hstack([np.pad(x, ((0, 0), (0, 6), (0, 0))) for x in shots])
    Image.fromarray(big).resize((big.shape[1] * 3, big.shape[0] * 3), Image.NEAREST).save(path)
    print('미리보기', path)
    print('큰 글꼴', len(cmap[1]), '자 · 작은 글꼴', len(cmap[0]), '자')


if __name__ == '__main__':
    preview(os.path.join(ROOT, 'work', 'preview', 'end_kr.png'))

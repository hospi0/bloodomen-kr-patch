# -*- coding: utf-8 -*-
"""음성 자막 묶음 만들기(2026-12-13) — 번역 TSV(이름\\t한글) → 클립마다 덩이(섹터 맞춤) + 색인.
덩이 형식(LE, 모듈 src/sub.c 와 짝):
  'KSC1', u16 키(종류×1000+번호), u16 0   ← 비동기로 받은 자료 확인용
  u16 쪽 수, u16 글자 수
  글자 그림 글자 수 × 16행 u16(MSB = 왼쪽, 1열 비움 = 테두리 자리, 위 1행 비움)
  쪽마다 u16 t0, t1(VSync 틱), 줄 수 / 줄마다 u16 폭, n / 글자마다 u16 그림 번호, 줄 안 x(−1 부터, s16)
글꼴 = 갈무리11 BDF 화소 그대로(feedback_galmuri_use_bdf_pixels). 줄 폭 228 화소(가운데 x 120 — HUD 패널 x 240~ 피함), 쪽당 2줄.
쪽 시간 = 클립 길이를 쪽 글자 수 비율로(나중에 받아쓰기 구간으로 바꿀 수 있음).
  python tools/subpack.py work/tr/ko_voice_poc.tsv   → 검사 + 미리보기 work/preview/sub_<이름>.png"""
import os, sys, wave, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.bdf'
LINE_W = 228; MAXL = 3; FPS = 60
MIN_TAIL = 0.45      # 쪽 나눔 뒤 가장 짧은 쪽이 줄 폭의 이 비율보다 짧으면 실패(꼬리 낱말 홀로 금지 — 하스피 12-13)
LINE_W_INV = 188     # DES·INV 는 인벤토리 아이템 패널(x 124~316, 매 회 다시 그려짐) 안에 → 폭 188
CENTER = 120          # 오른쪽 HUD 패널이 x 240 부터(실기 12-13 «우측메뉴에 가림») → 놀이 화면 0~239 가운데
KIND = {'AV': 1, 'DES': 2, 'INV': 3}
# ★전 프로젝트 규칙: 문장부호 뒤 공백 1칸 무조건 삭제(feedback_no_space_after_punct 표준 목록) — 줄 나눔은 공백 기준으로 먼저, 줄마다 지운 폭으로 그림
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
import re as _re


def squeeze(t):
    return _re.sub('([' + _re.escape(PUNCT) + '])[ 　](?![ 　])', r'\1', t)
PUNCT_NOSPACE = '.,!?…'


def load_font(path=FONT):
    G = {}; enc = None; rows = None; meta = {}
    for line in open(path, encoding='latin1'):
        line = line.rstrip('\r\n')
        if rows is not None:
            if line.startswith('ENDCHAR'):
                G[enc] = (bbx, dw, rows); rows = None
            else: rows.append(int(line, 16) if line.strip() else 0)
            continue
        k = line.split(' ', 1)[0]
        if k == 'ENCODING': enc = int(line.split()[1])
        elif k == 'BBX': bbx = tuple(int(x) for x in line.split()[1:5])
        elif k == 'DWIDTH': dw = int(line.split()[1])
        elif k == 'BITMAP': rows = []
        elif k == 'FONT_ASCENT': meta['ascent'] = int(line.split()[1])
    return G, meta


_F = None


def font():
    global _F
    if _F is None: _F = load_font()
    return _F


def glyph16(ch):
    """16행 u16: 위 1행 비움(top = ascent − h − yoff − 2), 왼쪽 1열 비움."""
    G, meta = font()
    if ord(ch) not in G: raise KeyError('글꼴에 없는 글자 %r (U+%04X)' % (ch, ord(ch)))
    (w, h, xo, yo), dw, rows = G[ord(ch)]
    top = meta['ascent'] - h - yo - 2
    out = [0] * 16; nb = (w + 7) // 8 * 8
    for i, v in enumerate(rows):
        y = top + i
        if not 0 <= y < 15: raise ValueError('글자 높이 넘침 %r 행 %d' % (ch, y))
        for x in range(w):
            if (v >> (nb - 1 - x)) & 1:
                xx = 1 + xo + x
                assert 0 <= xx < 15, (ch, xx)
                out[y] |= 0x8000 >> xx
    return out, dw


def width(s):
    return sum(glyph16(c)[1] for c in s)


def wrap(text, lw=None):
    lw = lw or LINE_W
    """낱말(띄어쓰기) 단위로 줄 폭 LINE_W 안. 낱말 하나가 넘치면 오류."""
    words = text.split(' '); lines = []; cur = ''
    for w_ in words:
        t = (cur + ' ' + w_) if cur else w_
        if width(t) <= lw: cur = t
        else:
            if not cur: raise ValueError('낱말이 줄보다 김: ' + w_)
            lines.append(cur); cur = w_
    if cur: lines.append(cur)
    return lines


def balanced(words, lw, n):
    """낱말 목록을 n 줄로 — 가장 긴 줄을 최소로(DP). 넘치면 None."""
    W = [width(w) for w in words]; sp = width(' '); N = len(words)
    def seg(i, j): return sum(W[i:j]) + sp * (j - i - 1)
    INF = 10 ** 9; best = {}
    def f(i, k):
        if (i, k) in best: return best[(i, k)]
        if k == 1:
            r = (seg(i, N), [N]) if seg(i, N) <= lw else (INF, None)
        else:
            r = (INF, None)
            for j in range(i + 1, N - k + 2):
                w_ = seg(i, j)
                if w_ > lw: break
                m, cut = f(j, k - 1)
                if cut is not None and max(w_, m) < r[0]: r = (max(w_, m), [j] + cut)
        best[(i, k)] = r; return r
    m, cuts = f(0, n)
    if cuts is None: return None
    out = []; i = 0
    for j in cuts: out.append(' '.join(words[i:j])); i = j
    return out


def lines_of(text, lw):
    """최소 줄 수로, 줄 길이는 고르게."""
    words = text.split(' ')
    n = len(wrap(text, lw))
    return balanced(words, lw, n) or wrap(text, lw)


def split_even(text, lw, k):
    """긴 문장을 k 쪽으로 — 쉼표 뒤 자리를 우선, 쪽 폭(글자 수)이 고르게."""
    words = text.split(' '); W = [width(w) + width(' ') for w in words]; tot = sum(W)
    cuts = []; acc = 0; target = tot / k; i = 0
    for part in range(1, k):
        goal = target * part
        cand = [j for j in range(1, len(words)) if j not in cuts and (not cuts or j > cuts[-1])]
        def cost(j):
            pos = sum(W[:j]); pen = abs(pos - goal)
            return pen * (0.6 if words[j - 1].endswith((',', '…')) else 1.0)
        j = min(cand, key=cost); cuts.append(j)
    out = []; i = 0
    for j in cuts + [len(words)]: out.append(' '.join(words[i:j])); i = j
    return out


def pages_of(text, lw=None):
    """쪽 나눔: 문장을 앞쪽에 이어 붙이다가 MAXL 줄을 넘으면 새 쪽. 한 문장이 MAXL 줄을 넘으면 고르게 k 쪽으로.
    끝으로 가장 짧은 쪽이 MIN_TAIL 보다 짧으면 앞쪽과 합쳐 고르게 다시 나눔 — 그래도 짧으면 실패."""
    import re, math
    lw = lw or LINE_W
    sents = [s for s in re.split(r'(?<=[.!?…])\s+', text.strip()) if s]
    texts = []; cur = ''
    for s in sents:
        t = (cur + ' ' + s) if cur else s
        if len(wrap(t, lw)) <= MAXL: cur = t; continue
        if cur: texts.append(cur); cur = ''
        if len(wrap(s, lw)) <= MAXL: cur = s; continue
        k = math.ceil(len(wrap(s, lw)) / MAXL)
        while True:
            parts = split_even(s, lw, k)
            if all(len(wrap(p, lw)) <= MAXL for p in parts): break
            k += 1
        texts += parts[:-1]; cur = parts[-1]
    if cur: texts.append(cur)
    # 짧은 꼬리 쪽: 이웃과 합쳐 고르게 다시
    changed = True
    while changed and len(texts) > 1:
        changed = False
        for i, t in enumerate(texts):
            if width(t) < MIN_TAIL * lw:
                j = i - 1 if i > 0 else i + 1
                a_, b_ = sorted((i, j)); both = texts[a_] + ' ' + texts[b_]
                k = 1 if len(wrap(both, lw)) <= MAXL else 2
                parts = [both] if k == 1 else split_even(both, lw, 2)
                if all(len(wrap(p, lw)) <= MAXL for p in parts) and (k == 1 or min(width(p) for p in parts) >= MIN_TAIL * lw):
                    texts[a_:b_ + 1] = parts; changed = True; break
    for t in texts:
        if len(texts) > 1 and width(t) < MIN_TAIL * lw: raise ValueError('짧은 꼬리 쪽: %r' % t)
    return [lines_of(t, lw) for t in texts]


def duration(name):
    sub = 'vag' if name.startswith('INV') else 'fag'
    w = wave.open(os.path.join(ROOT, 'work', 'voice', sub, name + '.wav'))
    return w.getnframes() / w.getframerate()


_TIMES = None


def speech_times(name):
    """work/voice/fag_times.json(낱말 시각 받아쓰기) → (글자 비율→시각 함수, 첫 말 시작, 마지막 말 끝) 또는 None"""
    global _TIMES
    import json
    if _TIMES is None:
        p = os.path.join(ROOT, 'work', 'voice', 'fag_times.json')
        _TIMES = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    r = _TIMES.get(name)
    if not r or not r['sents']: return None
    pts = []; acc = 0
    for txt, a, b in r['sents']:
        n = max(1, len(txt)); pts.append((acc, a)); acc += n; pts.append((acc, b))
    tot = acc
    def f(frac):
        x = frac * tot
        for (x0, t0), (x1, t1) in zip(pts, pts[1:]):
            if x0 <= x <= x1: return t0 + (t1 - t0) * ((x - x0) / (x1 - x0) if x1 > x0 else 1)
        return pts[-1][1]
    return f, r['sents'][0][1], r['sents'][-1][2]


def key_of(name):
    for p, k in KIND.items():
        if name.startswith(p) and name[len(p):].isdigit(): return k * 1000 + int(name[len(p):])
    raise ValueError(name)


def chunk(name, text):
    for c in text:
        if c != ' ' and ord(c) < 0x20: raise ValueError('제어 문자')
    lw = LINE_W_INV if name.startswith(('DES', 'INV')) else LINE_W
    pages = pages_of(text, lw)
    dur = duration(name); tail = 0.4 if not name.startswith('INV') else 0.8
    weights = [max(1, sum(len(l.replace(' ', '')) for l in p)) for p in pages]
    tot = sum(weights)
    tm = speech_times(name)
    if tm:                                   # 실제 말한 시각: 원문 글자 비율 → 낱말 시각(쉬는 구간 반영)
        f, t_first, t_last = tm
        times = []; acc = 0
        for i, wgt in enumerate(weights):
            a = acc / tot; acc += wgt; b = acc / tot
            t0 = 0.0 if i == 0 else times[-1][1]
            t1 = f(b) if i < len(weights) - 1 else max(t_last + 0.5, f(b))
            times.append((t0, max(t1, t0 + 1.2)))
        times[-1] = (times[-1][0], max(times[-1][1], min(dur + tail, t_last + 1.0)))
    else:
        t = 0.0; times = []
        for wgt in weights:
            t1 = t + dur * wgt / tot; times.append((t, t1)); t = t1
        times[-1] = (times[-1][0], times[-1][1] + tail)
    glyphs = []; gidx = {}
    body = b''
    for (t0, t1), p in zip(times, pages):
        body += struct.pack('<3H', int(t0 * FPS), int(t1 * FPS), len(p))
        for line in p:
            line = squeeze(line)
            lw_ = width(line); x = -1                       # 줄 안 상대 x(모듈이 가운데 cx − 폭/2 더함)
            items = []
            for c in line:
                g, dw = glyph16(c)
                if c != ' ':
                    k = tuple(g)
                    if k not in gidx: gidx[k] = len(glyphs); glyphs.append(g)
                    items.append((gidx[k], x))
                x += dw
            body += struct.pack('<2H', lw_, len(items)) + b''.join(struct.pack('<Hh', gi, xx) for gi, xx in items)
    assert len(glyphs) < 65536
    b = b'KSC1' + struct.pack('<2H', key_of(name), 0) + struct.pack('<2H', len(pages), len(glyphs)) + b''.join(struct.pack('<16H', *g) for g in glyphs) + body
    return b, pages, times


def preview(name, b, out):
    """모듈 compose 를 그대로 흉내(테두리 8방향 → 몸통) — 덩이 바이트에서 다시 읽어 그림."""
    from PIL import Image
    assert b[:4] == b'KSC1'; b = b[8:]
    np_, ng = struct.unpack_from('<2H', b, 0); G = [struct.unpack_from('<16H', b, 4 + 32 * i) for i in range(ng)]
    q = 4 + 32 * ng; ims = []
    for p in range(np_):
        t0, t1, nl = struct.unpack_from('<3H', b, q); q += 6
        img = [[0] * 320 for _ in range(16 * nl)]
        lines = []
        for l in range(nl):
            lw_, n = struct.unpack_from('<2H', b, q); q += 4
            x0 = CENTER - lw_ // 2
            lines.append([(g_, x_ + x0) for g_, x_ in (struct.unpack_from('<Hh', b, q + 4 * k) for k in range(n))]); q += 4 * n
        for l, its in enumerate(lines):
            for v, offs in ((1, [(dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]), (2, [(0, 0)])):
                for gi, x0 in its:
                    for dx, dy in offs:
                        for y in range(16):
                            r = G[gi][y]
                            for x in range(16):
                                if r & (0x8000 >> x):
                                    X, Y = x0 + x + dx, y + dy
                                    if 0 <= X < 320 and 0 <= Y < 16 and (v == 2 or img[l * 16 + Y][X] == 0): img[l * 16 + Y][X] = v
        im = Image.new('RGB', (320, 16 * nl + 4), (60, 90, 60))
        pal = {1: (33, 33, 33), 2: (255, 255, 255)}
        for y, row in enumerate(img):
            for x, v in enumerate(row):
                if v: im.putpixel((x, y + 2), pal[v])
        ims.append((im, t0, t1))
    H = sum(i.height + 12 for i, _, _ in ims)
    from PIL import ImageDraw
    o = Image.new('RGB', (320, H), (0, 0, 0)); y = 0; d = ImageDraw.Draw(o)
    for im, t0, t1 in ims:
        d.text((2, y), '%s  %.2f~%.2fs' % (name, t0 / FPS, t1 / FPS), fill=(255, 255, 0)); o.paste(im, (0, y + 12)); y += im.height + 12
    o.resize((o.width * 3, o.height * 3), Image.NEAREST).save(out)


def chunks_of(tsv):
    """이름 → 덩이(섹터 맞춤)"""
    out = {}
    for name, text in [l.rstrip('\n').split('\t', 1) for l in open(tsv, encoding='utf-8') if l.strip()]:
        b = chunk(name, text)[0]; out[name] = b + b'\0' * (-len(b) % 2048)
    return out


def build_pack(tsv):
    rows = [l.rstrip('\n').split('\t', 1) for l in open(tsv, encoding='utf-8') if l.strip()]
    pack = b''; index = []
    for name, text in rows:
        b, pages, times = chunk(name, text)
        ns = (len(b) + 2047) // 2048
        index.append((key_of(name), len(pack) // 2048, ns))
        pack += b + b'\0' * (ns * 2048 - len(b))
    return pack, index, rows


if __name__ == '__main__':
    tsv = sys.argv[1]
    od = os.path.join(ROOT, 'work', 'preview'); os.makedirs(od, exist_ok=True)
    for name, text in [l.rstrip('\n').split('\t', 1) for l in open(tsv, encoding='utf-8') if l.strip()]:
        b, pages, times = chunk(name, text)
        print('%-7s %5.1fs 쪽 %d 덩이 %5d B (%d 섹터) 글자 %d' % (name, duration(name), len(pages), len(b), (len(b) + 2047) // 2048, struct.unpack_from('<H', b, 10)[0]))
        for (t0, t1), p in zip(times, pages): print('   %5.2f~%5.2f  %s' % (t0, t1, ' / '.join(p)))
        preview(name, b, os.path.join(od, 'sub_%s.png' % name))

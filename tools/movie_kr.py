# -*- coding: utf-8 -*-
r"""동영상(STR) 한글 자막 굽기(2026-12-13) — data/movie_ko.tsv → work/movie/kr/<이름>.str
  ① ffmpeg psxstr 로 풀기(320×240, 15 fps) → 아래쪽에 한글(나눔고딕 Bold 4배 AA + 검은 테두리) 2줄까지 그림
  ② psxavenc strcd(MDEC v2, XA 37.8 kHz 스테레오 4비트, 파일1·채널1, 2배속) 로 다시 인코드
     ★프레임 수 = 원본과 같게(실행 파일 0x81bf4 프레임 수 표 — ACT1 2284 등). psxavenc 는 1~2장 모자라게 나와서 끝 프레임 복제(tpad)로 맞춤
     ★원본 섹터 수 넘으면 실패
  ③ 영상 섹터 서브모드를 원본처럼 0x42(실시간|영상)로
  디스크 쓰기는 build.py(원래 자리, 헤더·EDC/ECC 다시 계산, 남는 섹터는 빈 Form 2)
  python tools/movie_kr.py preview [이름…]   → work/movie/pv_<이름>.png(자막 뜬 프레임 모음)
  python tools/movie_kr.py build [이름…]"""
import os, sys, subprocess, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FF = r'C:/claude/utils/ps1/ffmpeg.exe'; ENC = r'C:/claude/utils/ps1/psxavenc.exe'
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
W, H, FPS = 320, 240, 15
SIZE = 15; LINE_W = 300; LH = 17; BOTTOM = 232
STR = os.path.join(ROOT, 'work', 'str'); OUT = os.path.join(ROOT, 'work', 'movie', 'kr')
PUNCT = '.,!?…'


def load():
    subs = {}
    for l in open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        n, a, b, t = l.rstrip('\n').split('\t')
        for p in PUNCT: t = t.replace(p + '  ', p + ' ')
        subs.setdefault(n, []).append((float(a), float(b), t.strip()))
    return subs


_f = None
def font():
    global _f
    if _f is None: _f = ImageFont.truetype(FONT, SIZE * 4)
    return _f


def tw(s): return font().getlength(s) / 4


def wrap(t):
    """낱말 단위 균형 줄바꿈(꼬리 낱말 혼자 남기지 않게) → 줄 목록"""
    ws = t.split(' '); n = len(ws)
    best = None
    def lines_for(k):        # 줄 수 k 로 폭 균형 나누기(DP)
        import functools
        @functools.lru_cache(None)
        def f(i, k):
            if k == 1:
                w = tw(' '.join(ws[i:]))
                return (w * w if w <= LINE_W else 1e18, [n])
            r = (1e18, None)
            for j in range(i + 1, n - k + 2):
                w = tw(' '.join(ws[i:j]))
                if w > LINE_W: break
                c, cut = f(j, k - 1)
                if w * w + c < r[0]: r = (w * w + c, [j] + cut)
            return r
        c, cut = f(0, k)
        if cut is None or c >= 1e18: return None
        out = []; i = 0
        for j in cut: out.append(' '.join(ws[i:j])); i = j
        return out
    for k in range(1, 9):
        r = lines_for(k)
        if r: return r
    raise SystemExit('줄 폭 넘침: ' + t)


def pages(a, b, t):
    """2줄 넘으면 쪽 나눔 — 쪽 시간은 글자 수 비율"""
    ls = wrap(t)
    if len(ls) <= 2: return [(a, b, ls)]
    k = (len(ls) + 1) // 2; groups = [ls[i * len(ls) // k:(i + 1) * len(ls) // k] for i in range(k)]
    tot = sum(len(''.join(g)) for g in groups); out = []; t0 = a
    for g in groups:
        t1 = t0 + (b - a) * len(''.join(g)) / tot; out.append((t0, t1, g)); t0 = t1
    return out


def draw(fr, lines):
    S = 4; im = Image.new('L', (W * S, H * S), 0); d = ImageDraw.Draw(im); f = font()
    y0 = BOTTOM - LH * len(lines)
    for k, l in enumerate(lines):
        x = (W * S - f.getlength(l)) / 2; d.text((x, (y0 + k * LH) * S), l, font=f, fill=255)
    a = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    o = np.clip(cv2.GaussianBlur(cv2.dilate(a, np.ones((3, 3), np.uint8)), (3, 3), 0.7) * 2.0, 0, 1)   # 검은 테두리
    out = fr.astype(np.float32) * (1 - o[..., None] * 0.9)
    out = out * (1 - a[..., None]) + 245 * a[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def frames_of(path):
    """STR 영상 섹터의 프레임 번호 개수"""
    d = open(path, 'rb').read(); fr = set()
    for i in range(len(d) // 2352):
        s = d[i * 2352:(i + 1) * 2352]
        if not s[18] & 0x04 and s[24:28] == bytes.fromhex('60010180'): fr.add(struct.unpack_from('<I', s, 32)[0])
    return len(fr)


def cue_at(cs, i):
    t = i / FPS
    for a, b, ls in cs:
        if a <= t < b: return ls
    return None


def preview(names):
    subs = load()
    for n in names or sorted(subs):
        cs = [p for a, b, t in subs[n] for p in pages(a, b, t)]
        tiles = []
        for a, b, ls in cs:
            i = int((a + b) / 2 * FPS)
            p = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', os.path.join(STR, n + '.STR'), '-map', '0:v',
                                '-vf', 'select=eq(n\\,%d)' % i, '-vframes', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
            fr = np.frombuffer(p.stdout[:W * H * 3], np.uint8).reshape(H, W, 3)
            tiles.append(Image.fromarray(draw(fr, ls)).resize((W * 2, H * 2), Image.NEAREST))
        cols = 3; rows = (len(tiles) + cols - 1) // cols
        sh = Image.new('RGB', (cols * W * 2, rows * H * 2), (255, 0, 255))
        for k, t in enumerate(tiles): sh.paste(t, ((k % cols) * W * 2, (k // cols) * H * 2))
        sh.save(os.path.join(ROOT, 'work', 'movie', 'pv_%s.png' % n)); print(n, len(cs), '쪽 →', 'work/movie/pv_%s.png' % n)


def build(names):
    subs = load(); os.makedirs(OUT, exist_ok=True)
    for n in names or sorted(subs):
        if not names and os.path.exists(os.path.join(OUT, n + '.str')): continue
        src = os.path.join(STR, n + '.STR'); cs = [p for a, b, t in subs[n] for p in pages(a, b, t)]
        nf0 = frames_of(src); ns0 = os.path.getsize(src) // 2352
        wav = os.path.join(OUT, n + '.wav'); raw = os.path.join(OUT, n + '.rgb')
        subprocess.run([FF, '-y', '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', src, '-map', '0:a', '-c:a', 'pcm_s16le', '-ar', '37800', '-ac', '2',
                        '-af', 'apad=pad_dur=10', wav], check=True)
        p = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', src, '-map', '0:v', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
        frs = np.frombuffer(p.stdout, np.uint8); frs = frs[:len(frs) // (W * H * 3) * W * H * 3].reshape(-1, H, W, 3)
        with open(raw, 'wb') as fo:
            for i, fr in enumerate(frs):
                ls = cue_at(cs, i); fo.write((draw(fr, ls) if ls else fr).tobytes())
        dst = os.path.join(OUT, n + '.str'); ok = False
        pads = [0, 1, 2, 3, 4, 6, 8]; k = 0
        while k < len(pads):                                # +n = 끝 프레임 n장 복제, -n = 끝 n장 자름
            pad = pads[k]; k += 1
            mkv = os.path.join(OUT, n + '.mkv')
            subprocess.run([FF, '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-framerate', str(FPS),
                            '-i', raw, '-i', wav, '-vf', ('tpad=stop_mode=clone:stop=%d' % pad) if pad >= 0 else ('trim=end_frame=%d' % (len(frs) + pad)), '-c:v', 'ffv1', '-c:a', 'pcm_s16le', '-shortest', mkv], check=True)
            subprocess.run([ENC, '-q', '-t', 'strcd', '-v', 'v2', '-f', '37800', '-b', '4', '-c', '2', '-F', '1', '-C', '1', '-s', '%dx%d' % (W, H),
                            '-r', str(FPS), '-x', '2', mkv, dst], check=True)
            nf = frames_of(dst)
            if nf >= nf0: ok = True; break
        assert ok, (n, '프레임 수 못 맞춤', nf, nf0)
        d = bytearray(open(dst, 'rb').read()); ns = len(d) // 2352
        cut = 0
        for i in range(ns):                                   # 원본보다 많은 끝 프레임 = 영상 섹터를 빈 채움 섹터로(게임은 표 장수까지만)
            o = i * 2352
            if not d[o + 18] & 0x04 and d[o + 24:o + 28] == bytes.fromhex('60010180') and struct.unpack_from('<I', d, o + 32)[0] > nf0:
                d[o + 16:o + 24] = bytes([1, 0, 0, 0, 1, 0, 0, 0]); d[o + 24:o + 2352] = bytes(2328); cut += 1
        nf = nf0 if cut else nf
        def keep_video(i):
            o = i * 2352
            return not d[o + 18] & 0x04 and d[o + 24:o + 28] == bytes.fromhex('60010180')
        while not keep_video(ns - 1): ns -= 1; del d[ns * 2352:]   # 마지막 영상 섹터 뒤(빈 섹터·영상 끝난 뒤 소리)는 걷어 냄
        assert ns <= ns0, (n, '원본보다 큼', ns, ns0)
        for i in range(ns):                                   # 영상 섹터 서브모드 = 원본처럼 0x42
            o = i * 2352
            if d[o + 24:o + 28] == bytes.fromhex('60010180') and not d[o + 18] & 0x04:
                d[o + 18] = d[o + 22] = (d[o + 18] & 0x81) | 0x42
        open(dst, 'wb').write(d)
        for f in (wav, raw, mkv): os.remove(f)
        print('%-8s 프레임 %d = 원본 · %d / %d 섹터 · 자막 %d쪽 (끝 복제 %d · 넘친 섹터 비움 %d)' % (n, nf, ns, ns0, len(cs), pad, cut))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'preview'
    {'preview': preview, 'build': build}[cmd](sys.argv[2:])

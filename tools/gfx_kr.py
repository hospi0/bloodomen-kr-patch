# -*- coding: utf-8 -*-
r"""메뉴 그림 글자(TIM) 한글화(2026-12-13).
  표 SPEC: TIM 이름 → [(x0, y0, x1, y1, '한글', 색 계열), …]   색 계열 'gold'(금색·베이지) / 'white'(흰·은색) / 'red'
  ① 상자 안 «글자 색» 화소 + 둘레 1~2px(그림자·테두리)를 OpenCV inpaint 로 바탕 메움(feedback_graphic_erase_text_only)
  ② 원래 글자의 위→아래 색(음영)·가장 어두운 그림자 색을 재서, 나눔명조 ExtraBold 를 4배로 그려 줄여(AA) 합성(feedback_preview_high_res)
  ③ 16bpp 는 그대로(검정 0x0000 = 투명 → 0x0421), 8bpp 는 원래 팔레트에서 가까운 색
  python tools/gfx_kr.py [이름…]   → 미리보기 work/gfxkr/pv_<이름>.png (위 원본·아래 한글, 3배) + work/gfxkr/<번호>.bin(새 TIM)"""
import os, sys, struct
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\claude\utils\font\nanum-myeongjo\NanumMyeongjoExtraBold.ttf'
FONT_SMALL = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'   # 줄 높이 14px 미만(대화 상자 본문) — 작은 명조는 뭉개짐
OUT = os.path.join(ROOT, 'work', 'gfxkr')
STROKE = 2                                   # 4배 그림 획 두께 보탬(작은 명조가 가늘어 흐려짐)

SPEC = {
    'HIOPTION.TIM': [
        (99, 79, 222, 95, '세계 지도', 'gold'),
        (99, 103, 222, 119, '어둠의 일기', 'gold'),
        (123, 129, 196, 145, '상태', 'gold'),
        (103, 152, 219, 168, '불러오기', 'gold'),
        (47, 178, 155, 194, '조작', 'gold'),
        (176, 178, 260, 194, '음량', 'gold'),
        (90, 203, 174, 219, '제작진', 'gold'),
        (183, 202, 230, 218, '나가기', 'gold'),
        (95, 10, 226, 31, '옵션', 'banner'),
    ],
}
SPEC['LOOPTION.TIM'] = SPEC['HIOPTION.TIM']
LP = 11                                     # 대화 상자 본문 줄 간격 상한
YN = [(24, 105, 67, 126, '예', 'gold'), (134, 105, 173, 126, '아니요', 'gold'), (1, 143, 42, 162, '예', 'gold'), (48, 143, 89, 162, '아니요', 'gold')]
NC = lambda y: [(49, y, 150, y + 16, '새 카드', 'gold'), (64, y + 25, 138, y + 41, '취소', 'gold')]
SPEC.update({
    '6e09021c': [(28, 30, 172, 64, '메모리 카드가 두 장\n있습니다. 어느 카드를\n쓰시겠습니까?', 'white', LP),
                 (27, 83, 95, 99, '카드 1', 'gold'), (104, 83, 172, 99, '카드 2', 'gold'), (63, 108, 139, 124, '취소', 'gold'),
                 (2, 146, 72, 162, '카드 1', 'gold'), (2, 168, 72, 183, '카드 2', 'gold'), (4, 191, 82, 206, '취소', 'gold')],
    '6b09021c': [(37, 46, 168, 78, '메모리 카드가\n없습니다. 다른 카드를\n넣으시겠습니까?', 'white', LP)] + NC(126) +
                [(6, 186, 106, 201, '새 카드', 'gold'), (6, 209, 84, 225, '취소', 'gold')],
    '6f14784f': [(28, 43, 168, 66, '이 물건들에 피를\n바치겠는가, 케인?', 'white', LP)] + YN,
    '6f14784e': [(35, 42, 163, 82, '케인의 영묘로\n피신하겠는가?', 'white', LP)] + YN,
    '6809021c': [(35, 32, 168, 66, '이 카드는 포맷되지\n않았습니다.\n포맷하시겠습니까?', 'white', LP)] + YN,
    '6909021c': [(38, 30, 160, 86, '포맷하면 이 카드의\n내용이 모두\n지워집니다.\n계속하시겠습니까?', 'white', LP)] + YN,
    '6f09021c': [(28, 24, 172, 92, '메모리 카드가\n꽉 찼습니다. 저장된\n게임을 덮어쓰거나\n새 카드를\n넣으시겠습니까?', 'white', LP),
                 (46, 99, 160, 115, '덮어쓰기', 'gold'), (50, 124, 148, 140, '새 카드', 'gold'), (65, 148, 139, 164, '취소', 'gold'),
                 (6, 184, 112, 200, '덮어쓰기', 'gold'), (6, 208, 106, 224, '새 카드', 'gold'), (6, 233, 82, 249, '취소', 'gold')],
    '6c09021c': [(22, 60, 176, 88, '이 칸을\n지우시겠습니까?', 'white', LP),
                 (24, 146, 67, 168, '예', 'gold'), (134, 146, 173, 168, '아니요', 'gold'), (1, 182, 42, 201, '예', 'gold'), (48, 182, 89, 201, '아니요', 'gold')],
    '6d09021c': [(62, 28, 136, 50, '저장', 'banner'), (52, 74, 95, 96, '예', 'gold'), (107, 74, 148, 96, '아니요', 'gold'),
                 (0, 150, 40, 170, '아니요', 'gold'), (0, 175, 40, 195, '예', 'gold')],
    '6209021c': [(22, 37, 178, 90, '이 메모리 카드는\n손상되어 읽을 수\n없습니다. 새 카드를\n넣으시겠습니까?', 'white', LP)] + NC(124) +
                [(6, 185, 106, 201, '새 카드', 'gold'), (6, 207, 84, 225, '취소', 'gold')],
    '6309021c': [(26, 35, 172, 94, '블러드 오멘:\n레거시 오브 케인\n게임이 없습니다.\n다른 카드를\n넣으시겠습니까?', 'white', LP),
                 (44, 124, 150, 141, '새 카드', 'gold'), (58, 148, 137, 166, '취소', 'gold'),
                 (2, 182, 105, 198, '새 카드', 'gold'), (2, 208, 84, 225, '취소', 'gold')],
    '6f14784b': [(30, 42, 168, 82, '저장 데이터가\n손상되어 불러올 수\n없습니다.', 'white', LP),
                 (74, 106, 128, 126, '나가기', 'gold'), (2, 142, 52, 158, '나가기', 'gold')],
    '6f14784d': [(36, 40, 165, 78, '이 저장 게임을\n덮어쓰시겠습니까?', 'white', LP)] + YN,
    '6f14784c': [(8, 8, 62, 28, '일시 정지', 'white')],
    '7f140f01': [(31, 3, 96, 20, '주문', 'gold')],
    '7e140f01': [(20, 2, 108, 21, '아이템', 'gold')],
    '7d140f01': [(31, 3, 96, 20, '변신', 'gold')],
    'HICONFIG.TIM': [(75, 9, 245, 32, '조작', 'banner'), (84, 89, 162, 108, '공격', 'gold'), (58, 115, 162, 133, '마법 사용', 'gold'),
                     (84, 140, 161, 158, '행동', 'gold'), (98, 165, 162, 182, '변신', 'gold'), (118, 190, 161, 206, '나가기', 'gold')],
    'HIVOLUME.TIM': [(90, 9, 230, 32, '음량', 'banner'), (125, 79, 194, 98, '효과음', 'gold'), (130, 139, 192, 156, '음악', 'gold'),
                     (138, 198, 182, 213, '나가기', 'gold')],
    'HIVIDEO.TIM': [(100, 198, 148, 217, '나가기', 'gold')],
    'NEWDEL.TIM': [(68, 8, 250, 33, '덮어쓰기', 'banner'), (238, 203, 287, 223, '나가기', 'gold')],
    'NEWLOAD.TIM': [(68, 8, 250, 33, '불러오기', 'banner'), (238, 203, 287, 223, '나가기', 'gold')],
    'NEWSAVE.TIM': [(68, 8, 250, 33, '저장', 'banner'), (238, 203, 287, 223, '나가기', 'gold')],
    'STARTUP2.TIM': [(98, 98, 222, 115, '게임 시작', 'gold'), (115, 128, 204, 147, '옵션', 'gold'), (120, 158, 201, 177, '미리 보기', 'gold')],
    'STARTUP3.TIM': [(98, 2, 222, 20, '게임 시작', 'gold'), (115, 26, 207, 45, '옵션', 'gold'), (118, 51, 202, 70, '미리 보기', 'gold')],
    'STATUS.TIM': [(40, 57, 136, 72, '살육', 'white', None, 'r'), (40, 79, 136, 94, '식사', 'white', None, 'r'),
                   (40, 102, 136, 117, '난도질', 'white', None, 'r'), (40, 125, 136, 140, '비밀', 'white', None, 'r'),
                   (40, 146, 136, 161, '플레이 시간', 'white', None, 'r'), (40, 168, 136, 183, '명성', 'white', None, 'r'),
                   (168, 146, 206, 160, '일', 'goldk'), (216, 146, 270, 160, '시간', 'goldk')],
    'PRESTIGE.TIM': [(2, y0, 131, y1, t, 'white') for y0, y1, t in
                     ((1, 13, '애송이'), (18, 30, '얼간이'), (33, 45, '공주'), (50, 62, '신부'), (66, 78, '왕자'), (82, 94, '피의 사냥꾼'),
                      (98, 110, '백작'), (113, 125, '남작'), (129, 141, '대군주'), (145, 157, '성인'), (161, 174, '세계를 삼키는 자'))],
    'WAITING.TIM': [(5, 4, 215, 34, '메모리 카드 칸을 읽는 중\n잠시 기다려 주십시오', 'gold'), (38, 41, 182, 71, '메모리 카드\n포맷 중', 'gold'),
                    (4, 85, 84, 102, '지우는 중', 'gold'), (96, 85, 214, 102, '불러왔습니다', 'gold'),
                    (8, 123, 84, 141, '저장 중', 'gold'), (100, 123, 212, 141, '저장했습니다', 'gold'), (4, 160, 84, 179, '불러오는 중', 'gold')],
    'SLOTSTUF.TIM': [(28, 1, 62, 13, '일', 'gold'), (78, 1, 124, 13, '시간', 'gold'), (28, 14, 62, 26, '일', 'gold'), (78, 14, 124, 26, '시간', 'gold'),
                     (28, 56, 97, 70, '빈 칸', 'gold'), (28, 70, 97, 84, '빈 칸', 'gold'), (10, 84, 112, 98, '사용 중', 'gold'), (10, 98, 112, 112, '사용 중', 'gold'),
                     (2, 127, 50, 145, '나가기', 'gold'), (57, 127, 106, 145, '나가기', 'gold')],
})
for k in ('CONFIG', 'VOLUME', 'VIDEO'): SPEC['LO%s.TIM' % k] = SPEC['HI%s.TIM' % k]
SPEC['MAPNEW0.TIM'] = [(224, 74, 280, 89, '다크 에덴', 'map'), (394, 59, 494, 74, '네메시스의 땅', 'map'),
                       (41, 124, 119, 150, '누프랩터의\n은신처', 'map'), (199, 104, 263, 141, '노스고스의\n예언자', 'map'),
                       (119, 159, 201, 174, '말렉의 요새', 'map'), (376, 146, 434, 191, '인형장이\n엘제비어', 'map')]
SPEC['MAPNEW1.TIM'] = [(229, 16, 326, 31, '보라도르의 저택', 'map'), (316, 67, 414, 84, '아베르누스 대성당', 'map'),
                       (166, 120, 263, 135, '노스고스의 기둥', 'map'), (321, 159, 403, 174, '빌렌도르프 시', 'map')]


def entries():
    out = {}
    for l in open(os.path.join(ROOT, 'data', 'pill_names.tsv'), encoding='utf-8'):
        i, h, s, n = l.rstrip('\n').split('\t')
        out[n or h] = (int(i), h)
    return out


class Tim:
    def __init__(self, d):
        self.d = bytearray(d)
        self.flag = struct.unpack_from('<I', d, 4)[0]; p = 8; self.clut = None
        if self.flag & 8:
            sz, cx, cy, cw, ch = struct.unpack_from('<IHHHH', d, p)
            self.clut_off = p + 12; self.clut = np.frombuffer(d, '<u2', cw * ch, p + 12).reshape(ch, cw)[0].copy(); p += sz
        sz, ix, iy, iw, ih = struct.unpack_from('<IHHHH', d, p)
        self.pix_off = p + 12; self.bpp = self.flag & 3; self.iw, self.ih = iw, ih
        if self.bpp == 2: self.px = np.frombuffer(d, '<u2', iw * ih, self.pix_off).reshape(ih, iw).copy()
        elif self.bpp == 1: self.px = np.frombuffer(d, np.uint8, iw * 2 * ih, self.pix_off).reshape(ih, iw * 2).copy()
        else: raise ValueError('4bpp 아직')

    def rgb(self):
        c = (self.px if self.bpp == 2 else self.clut[self.px]).astype(np.int32)
        return np.stack([(c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3], -1)

    def put_rgb(self, rgb, region):
        x0, y0, x1, y1 = region
        c = rgb[y0:y1, x0:x1].astype(np.int32)
        v = ((c[..., 0] >> 3) | ((c[..., 1] >> 3) << 5) | ((c[..., 2] >> 3) << 10)).astype(np.uint16)
        same = (self.rgb()[y0:y1, x0:x1] == c).all(-1)              # 안 바뀐 화소는 원래 값 그대로
        if self.bpp == 2:
            old = self.px[y0:y1, x0:x1]
            v = np.where(v == 0, np.where(old == 0, 0, 0x8000), v | (old & 0x8000))   # 검정 = 불투명 검정 0x8000(원래 투명 0 자리만 투명)
            self.px[y0:y1, x0:x1] = np.where(same, old, v)
        else:
            pal = self.clut.astype(np.int32); used = np.unique(self.px); used = used[self.clut[used] != 0]   # 투명(0x0000) 색은 새로 안 씀
            prgb = np.stack([(pal & 31) << 3, ((pal >> 5) & 31) << 3, ((pal >> 10) & 31) << 3], -1)[used]
            q = c.reshape(-1, 1, 3) - prgb[None]
            idx = used[np.argmin((q * q).sum(2), 1)].reshape(c.shape[:2])
            old = self.px[y0:y1, x0:x1]
            self.px[y0:y1, x0:x1] = np.where(same, old, idx.astype(np.uint8))

    def bytes(self):
        d = bytearray(self.d); b = self.px.astype('<u2' if self.bpp == 2 else np.uint8).tobytes()
        d[self.pix_off:self.pix_off + len(b)] = b
        return bytes(d)


def text_mask(rgb, box, kind, core=False):
    if kind == 'banner': kind = 'white'
    x0, y0, x1, y1 = box
    a = rgb[y0:y1, x0:x1]; r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = (r * 3 + g * 6 + b) / 10
    if kind == 'gold': m = (r > 70) & (r > b + 18) & (r >= g) & (g > r * 0.4)      # 빨강(테두리)은 글자 아님
    elif kind == 'goldk': m = (r > 30) & (r > b + 10)              # 검은 바탕 위 어두운 금색
    elif kind == 'white': m = (lum > 95) & (np.abs(r - b) < 70) & (g > r * 0.55) & (b - r < 20)
    elif kind == 'cream': m = (lum > 120) & (r >= g) & (g >= b - 10) & (r - b < 110)
    elif kind in ('dark', 'map'): m = (lum < 70)
    else: m = (r > 120) & (r > g + 50)
    if core: return m.astype(np.uint8)
    # 원래 글자의 어두운 그림자·테두리: 글자 가까이(3px)에서 판 중간 밝기의 60% 보다 어두운 화소
    near = cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    base = np.median(lum[~m]) if (~m).any() else lum.mean()
    orange = (r > b + 30) & (r > 50) & (r >= g)
    if kind == 'gold':                                    # 단추: 획 + 1px 안 갈색 그림자만(넓게 잡으면 테두리 색 끌어와 얼룩 — 하스피 12-13)
        n1 = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        return (m | (n1 & (r > b + 8))).astype(np.uint8)
    m = m | (near & (lum < base * 0.6)) | (near & (lum > base * 1.25))
    redbg = (~m).any() and np.median(r[~m]) > np.median(b[~m]) + 30     # 붉은 바탕이면 주황 판정 안 함(바탕을 먹음)
    if not redbg: m = m | (near & orange)
    return m.astype(np.uint8)


def fill_rows(sub, mm):
    """줄마다 왼쪽·오른쪽 바깥 화소 사이를 이어 메움(붉은 띠처럼 가로로 고른 바탕)"""
    out = sub.copy(); H, W = mm.shape
    for y in range(H):
        xs = np.nonzero(mm[y])[0]
        if not len(xs): continue
        bg = sub[y][mm[y] == 0]
        if not len(bg): continue
        out[y, mm[y] > 0] = np.median(bg, 0)
    return out


def _geom(text, w, h, lp):
    S = 4; lines = text.split('\n'); n = len(lines); lh = h * S / n
    if lp: lh = min(lh, lp * S)
    return S, lines, n, lh


def fits(text, w, h, lp, size, small):
    S, lines, n, lh = _geom(text, w, h, lp)
    f = ImageFont.truetype(FONT_SMALL if small else FONT, size)
    tw = max(f.getbbox(l)[2] - f.getbbox(l)[0] for l in lines); cap = f.getbbox('한')
    return tw <= (w - 2) * S and cap[3] - cap[1] <= lh - S


def fit(text, w, h, lp):
    """상자에 맞는 가장 큰 (크기, 고딕 여부) — 13px 아래로 줄면 고딕(작은 명조는 뭉개짐)"""
    S, lines, n, lh = _geom(text, w, h, lp)
    for small in (lh < 14 * S, True):
        size = int(lh * 0.95)
        while size >= 8 and not fits(text, w, h, lp, size, small): size -= 1
        if small or size >= 13 * S: return size, small
    return size, True


def render(text, w, h, colors, shadow, lp=None, align='c', force=None):
    """4배로 그려 줄임 → (RGBA w×h). colors = 위→아래 글자색 목록, shadow = 그림자 색(+1,+1). force = (크기, 고딕) — 화면 안 같은 종류 통일"""
    S, lines, n, lh = _geom(text, w, h, lp)
    top = (h * S - lh * n) / 2
    size, small = force or fit(text, w, h, lp)
    ff = FONT_SMALL if small else FONT; sw = 0 if small else STROKE
    f = ImageFont.truetype(ff, size); bbs = [f.getbbox(l) for l in lines]; cap = f.getbbox('한'); th = cap[3] - cap[1]
    mask = Image.new('L', (w * S, h * S), 0); d = ImageDraw.Draw(mask)
    for k, (l, bb) in enumerate(zip(lines, bbs)):
        ox = ((w * S - (bb[2] - bb[0])) // 2 if align == 'c' else (w * S - (bb[2] - bb[0]) - 3 * S if align == 'r' else 3 * S)) - bb[0]; oy = int(top + k * lh + (lh - th) / 2) - cap[1]
        d.text((ox, oy), l, font=f, fill=255, stroke_width=sw, stroke_fill=255)
    m = np.asarray(mask.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    sh = np.zeros_like(m); sh[1:, 1:] = m[:-1, :-1]
    grad = np.array([colors[min(len(colors) - 1, int(y * len(colors) / h))] for y in range(h)], np.float32)[:, None, :]
    return m, sh, grad, np.array(shadow, np.float32)


UNIFY = True
CUR = ''
PAD = {'SLOTSTUF.TIM': 0}                   # 칸이 위아래로 붙은 그림은 여백 없이(빨간 테두리 침범 — 하스피 12-13)
NOUNIFY = {'PRESTIGE.TIM'}                  # 한 번에 하나만 보이는 칭호


def unify(jobs):
    """화면 안 같은 종류(금색 단추·흰 본문·띠 제목·지명)는 가장 작은 크기 하나로(하스피 12-13 «글자크기도 제각각»)"""
    grp = {}
    for j, job in enumerate(jobs):
        tb, text, lp, kind = job[1], job[2], job[5], job[8]
        key = ({'goldk': 'gold'}.get(kind, kind), lp, text.count('\n') > 0 and kind != 'white', tb[3] - tb[1]) if UNIFY else j   # 같은 종류·같은 높이끼리
        grp.setdefault(key, []).append(j)
    force = {}
    for key, js in grp.items():
        size = min(fit(jobs[j][2], jobs[j][1][2] - jobs[j][1][0], jobs[j][1][3] - jobs[j][1][1], jobs[j][5])[0] for j in js)
        small = size < 13 * 4 or any(fit(jobs[j][2], jobs[j][1][2] - jobs[j][1][0], jobs[j][1][3] - jobs[j][1][1], jobs[j][5])[1] for j in js)
        while size > 8 and not all(fits(jobs[j][2], jobs[j][1][2] - jobs[j][1][0], jobs[j][1][3] - jobs[j][1][1], jobs[j][5], size, small) for j in js): size -= 1
        for j in js: force[j] = (size, small)
    return force


def apply(tim, items):
    """두 단계: ① 모든 상자의 옛 글자를 지우고 색을 잰다 ② 지운 바탕 위에 한글을 쓴다
    (붙은 상자를 차례로 하면 아래 상자 지우기가 위 상자의 새 글자를 깎는다)"""
    rgb0 = tim.rgb().astype(np.float32); rgb = rgb0.copy(); jobs = []
    for it in items:
        x0, y0, x1, y1, text, kind = it[:6]; lp = it[6] if len(it) > 6 else None; al = it[7] if len(it) > 7 else 'c'
        p = PAD.get(CUR, 2)
        box = (max(0, x0 - p), max(0, y0 - p), min(rgb.shape[1], x1 + p), min(rgb.shape[0], y1 + p))
        m = text_mask(rgb0.astype(np.int32), box, kind)
        mc = text_mask(rgb0.astype(np.int32), box, kind, core=True)
        sub = rgb0[box[1]:box[3], box[0]:box[2]]
        rows = []
        for yy in range(sub.shape[0]):
            sel = mc[yy] > 0
            if sel.sum() >= 2:
                px = sub[yy][sel]; L = px.sum(1); rows.append(px[L >= np.percentile(L, 75 if kind in ('white', 'banner') else 50)].mean(0))
        colors = rows if rows else [[220, 180, 90]]
        k = max(1, len(colors) // 6); colors = [np.mean(colors[i:i + k], 0) for i in range(0, len(colors), k)]
        dark = np.percentile(sub.reshape(-1, 3).sum(1), 8); shadow = sub.reshape(-1, 3)[sub.reshape(-1, 3).sum(1) <= dark].mean(0) * 0.6
        mm = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2 if kind == 'goldk' else 1)
        cur = rgb[box[1]:box[3], box[0]:box[2]]
        if kind == 'map':                                # 지도 지명: 옛 글자 획 + 그 밝은 테두리를 지워 주변 그림으로 메움(배경판 없음 — 하스피 12-13)
            L = sub.sum(2); halo = sub[L >= np.percentile(L, 85)].mean(0)
            light = (L >= halo.sum() * 0.75).astype(np.uint8)
            dark = (L < 3 * 70)
            letters = (dark & (cv2.dilate(light, np.ones((5, 5), np.uint8)) > 0)).astype(np.uint8)
            ink = sub[letters > 0].mean(0) if letters.any() else np.array([40, 25, 10.])
            rim = (light > 0) & (cv2.dilate(letters, np.ones((5, 5), np.uint8)) > 0)
            mm = cv2.dilate((letters | rim).astype(np.uint8), np.ones((3, 3), np.uint8))
            # 지운 자리 = 위·아래·옆 «실제 그림 조각» 옮겨 오기(inpaint 는 숲·산 무늬가 번져 얼룩) — 테두리 고리가 가장 잘 맞는 자리
            H, W = rgb0.shape[:2]; bx0, by0, bx1, by1 = box; hh, ww = by1 - by0, bx1 - bx0
            ring = (cv2.dilate(mm, np.ones((5, 5), np.uint8)) > 0) & (mm == 0)
            best = None
            for dy in list(range(-3 * hh, -hh + 1, 2)) + list(range(hh, 3 * hh + 1, 2)) + [0]:
                for dx in range(-60, 61, 4):
                    if dy == 0 and abs(dx) < ww: continue
                    sy, sx = by0 + dy, bx0 + dx
                    if sy < 0 or sx < 0 or sy + hh > H or sx + ww > W: continue
                    src = rgb0[sy:sy + hh, sx:sx + ww]
                    Ls = src.sum(2); lab = (Ls < 210) & (cv2.dilate((Ls >= halo.sum() * 0.75).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
                    cost = ((src[ring] - sub[ring]) ** 2).sum() / max(1, ring.sum()) + 4000 * lab[mm > 0].mean()
                    if best is None or cost < best[0]: best = (cost, sy, sx)
            _, sy, sx = best; src = rgb0[sy:sy + hh, sx:sx + ww]
            cur[mm > 0] = src[mm > 0]
            halo = np.array([240, 236, 220], np.float32)   # 흰 테두리
            jobs.append((box, (x0, y0, x1, y1), text, [ink], halo, lp, al, 'map', kind)); continue
        if kind in ('banner', 'goldk'):                  # 가로로 고른 바탕(띠·검은 막대) = 줄 중앙값
            clean = fill_rows(sub, mm)
        else:
            bgr = np.ascontiguousarray(sub[..., ::-1].astype(np.uint8))
            clean = cv2.inpaint(bgr, mm * 255, 4, cv2.INPAINT_TELEA)[..., ::-1].astype(np.float32)
        cur[mm > 0] = clean[mm > 0]                      # 지운 자리만 바꿈(겹친 상자의 바깥 화소는 그대로)
        jobs.append((box, (x0, y0, x1, y1), text, colors, shadow, lp, al, '', kind))
    force = unify(jobs)
    for j, (box, tb, text, colors, shadow, lp, al, mode, kind) in enumerate(jobs):   # 쓰기는 원래 상자 안에서만(붙은 칸 침범 금지)
        cur = rgb[tb[1]:tb[3], tb[0]:tb[2]]; hh, ww = cur.shape[:2]
        a, sh, grad, sc = render(text, ww, hh, colors, shadow, lp, al, force[j])
        if mode == 'map':                                # 밝은 테두리(3×3 최댓값) 먼저, 그 위에 어두운 글자
            halo = np.clip(cv2.GaussianBlur(cv2.dilate(a, np.ones((3, 3), np.uint8)), (3, 3), 0.8) * 1.8, 0, 1)   # 조금 두껍고 부드러운 흰 테두리
            out = cur * (1 - halo[..., None]) + shadow * halo[..., None]
            rgb[tb[1]:tb[3], tb[0]:tb[2]] = out * (1 - a[..., None]) + colors[0] * a[..., None]; continue
        out = cur * (1 - sh[..., None] * 0.9) + sc * (sh[..., None] * 0.9)
        rgb[tb[1]:tb[3], tb[0]:tb[2]] = out * (1 - a[..., None]) + grad[:hh, :, :] * a[..., None]
    q = np.clip(rgb, 0, 255).astype(np.uint8)
    for job in jobs: tim.put_rgb(q, job[0])
    return tim


def lines(nm, kind, minh=5):
    E = entries(); i, h = E[nm]
    t = Tim(open(os.path.join(ROOT, 'work', 'pill', '%04d_%s.bin' % (i, h)), 'rb').read()); rgb = t.rgb()
    H, W = rgb.shape[:2]
    m = text_mask(rgb, (0, 0, W, H), kind)
    k = cv2.dilate(m, np.ones((3, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(k)
    bx = sorted([tuple(int(v) for v in st[j][:4]) for j in range(1, n) if st[j][3] >= minh and st[j][4] >= 30], key=lambda b: (b[1], b[0]))
    pv = Image.fromarray(rgb.astype(np.uint8)).resize((W * 3, H * 3), Image.NEAREST); d = ImageDraw.Draw(pv)
    for j, (x, y, w, hh) in enumerate(bx):
        d.rectangle([x * 3, y * 3, (x + w) * 3, (y + hh) * 3], outline=(255, 0, 255)); d.text((x * 3 + 2, y * 3 + 1), str(j), fill=(0, 255, 0))
        print(j, (x, y, x + w, y + hh))
    pv.save(os.path.join(OUT, 'ln_%s.png' % nm.replace('.TIM', '')))


def auto_boxes(rgb, kind, hmin=6, hmax=22, gap=9, para=False):
    """글자 덩이 → 줄 상자(같은 줄 가까운 덩이 합침) → para 면 줄들을 문단 하나로"""
    H, W = rgb.shape[:2]
    m = text_mask(rgb, (0, 0, W, H), kind) if kind != 'white' else None
    if kind == 'white':
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]; lum = (r * 3 + g * 6 + b) / 10
        m = ((lum > 150) & (np.abs(r - b) < 50)).astype(np.uint8)
    else:
        a = rgb.astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
        m = ((r > 110) & (r > b + 35) & (g > 60)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    cs = [[int(st[j][0]), int(st[j][1]), int(st[j][0] + st[j][2]), int(st[j][1] + st[j][3])] for j in range(1, n)
          if hmin <= st[j][3] <= hmax and st[j][2] <= 40 and st[j][4] >= 6]
    cs.sort()
    out = []
    for c in cs:
        for o in out:
            if c[1] < o[3] - 2 and c[3] > o[1] + 2 and c[0] - o[2] <= gap and o[0] - c[2] <= gap:
                o[:] = [min(o[0], c[0]), min(o[1], c[1]), max(o[2], c[2]), max(o[3], c[3])]; break
        else: out.append(list(c))
    out = [o for o in out if o[2] - o[0] >= 14]
    if para and out:
        out.sort(key=lambda o: o[1]); P = [out[0][:]]
        for o in out[1:]:
            p = P[-1]
            if o[1] - p[3] <= 5 and o[0] < p[2] and o[2] > p[0]: p[:] = [min(p[0], o[0]), p[1], max(p[2], o[2]), max(p[3], o[3])]
            else: P.append(o[:])
        out = P
    return sorted([tuple(o) for o in out], key=lambda o: (o[1], o[0]))


def build_all():
    """빌드용: {PILL 번호: 새 TIM 바이트} — 크기는 원본과 같아야"""
    E = entries(); out = {}
    for nm, items in SPEC.items():
        i, h = E[nm]; d = open(os.path.join(ROOT, 'work', 'pill', '%04d_%s.bin' % (i, h)), 'rb').read()
        global UNIFY, CUR; UNIFY = nm not in NOUNIFY; CUR = nm
        b = apply(Tim(d), items).bytes(); assert len(b) == len(d), nm; out[i] = b
    return out


def main(names):
    os.makedirs(OUT, exist_ok=True); E = entries()
    for nm in (names or list(SPEC)):
        i, h = E[nm]
        d = open(os.path.join(ROOT, 'work', 'pill', '%04d_%s.bin' % (i, h)), 'rb').read()
        t0 = Tim(d); before = t0.rgb().astype(np.uint8)
        global UNIFY, CUR; UNIFY = nm not in NOUNIFY; CUR = nm
        t = apply(Tim(d), SPEC[nm]); after = t.rgb().astype(np.uint8)
        open(os.path.join(OUT, '%04d.bin' % i), 'wb').write(t.bytes())
        H, W = before.shape[:2]
        pv = Image.new('RGB', (W * 3, H * 6 + 6), (255, 0, 255))
        pv.paste(Image.fromarray(before).resize((W * 3, H * 3), Image.NEAREST), (0, 0))
        pv.paste(Image.fromarray(after).resize((W * 3, H * 3), Image.NEAREST), (0, H * 3 + 6))
        pv.save(os.path.join(OUT, 'pv_%s.png' % nm.replace('.TIM', '')))
        print(nm, '→', os.path.join(OUT, 'pv_%s.png' % nm.replace('.TIM', '')))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--lines']: lines(sys.argv[2], sys.argv[3])
    else: main(sys.argv[1:])

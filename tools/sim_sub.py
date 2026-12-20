# -*- coding: utf-8 -*-
"""음성 자막 흉내 검산(2026-12-13, 4차 구조) — 스테이트 RAM·VRAM + 패치 실행 파일 + 재배치 PILL + 모듈을 unicorn 으로.
흐름: 훅 자리 원본으로 되돌림(실기 스테이트엔 옛 시험판 훅이 남아 있음) → 0x800599A4 의 T_BOOT(모듈 읽기 → init 이 훅 7곳 심기)
      → 실제 게임 함수 입구(0x8005AC3C·0x80054054·0x8007EAF4·0x8007F6D8·0x8007F74C·0x8007F924·0x8001ABE4)를 불러
        트램펄린 → 모듈 → 원래 함수 셋째 명령으로 이어지는지(a0~a3·ra·sp·v0·s 레지스터) 확인.
가로채기: PILL 읽기·탐색·동기 읽기(부팅) · CD 대기열 요청/진행 · DrawOTag 본체 0x8007F6E0(목록 기록) · LoadImage(VRAM 흉내) · DrawSync · FlushCache.
그림: 목록을 GPU 흉내(E5·VRAM 복사 0x80·SPRT 0x65)로 VRAM 에 그려 화면을 만들고 위치·지움 검사 → work/preview/sim_<이름>_<쪽>.png
  python tools/sim_sub.py <스테이트 폴더> <이름>     (예: slot1_field AV0038 / real3_inv INV37)
  python tools/sim_sub.py edge"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn import mips_const as MC
from unicorn.mips_const import *
import build, subpack, build_mod
import numpy as np

RET = 0x80000100
JR = 0x80000200
P = lambda a: a & 0x1FFFFFFF
DISPENV = 0x801FD000                 # 흉내용 DISPENV 자리
GAME_ENV = 0x800F0000 - 0x784C       # 게임 버퍼 구조(필드 스테이트 실측)
HOOK_SITES = {0x8005AC3C: 0x8005AC44, 0x80054054: 0x8005405C, 0x8007EAF4: 0x8007EAFC, 0x8007F6D8: 0x8007F6E0,
              0x8007F74C: 0x8007F754, 0x8007F924: 0x8007F92C, 0x8001ABE4: 0x8001ABEC}
_ART = None


def art():
    global _ART
    if _ART is None: _ART = build.main([os.path.join(ROOT, 'work', 'tr', 'ko_voice.tsv')], write=False)
    return _ART


def R(k): return getattr(MC, 'UC_MIPS_REG_' + k.upper())


class Sim:
    def __init__(self, state):
        a = art(); self.art = a
        self.u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN)
        self.u.mem_map(0, 0x200000); self.u.mem_map(0x1F800000, 0x2000)
        ram = bytearray(open(os.path.join(ROOT, 'work', 'state', state, 'ram.bin'), 'rb').read())
        e, e0 = a['exe'], open(os.path.join(ROOT, 'work', 'disc0', 'SLUS_000.27'), 'rb').read()
        self.e0 = e0
        for i in range(0x800, len(e)):
            if e[i] != e0[i]: ram[0x10000 + i - 0x800] = e[i]
        for adr in list(HOOK_SITES) + [0x8007F678] + list(range(build.STUB, build.STUB_END, 4)):     # 옛 시험판 흔적 지움
            o = adr - 0x80010000 + 0x800; ram[0x10000 + o - 0x800:0x10000 + o - 0x800 + 8] = e[o:o + 8]
        ram[0x1F6C00:0x1FD800] = bytes(0x6C00)
        ram[0x19FF00:0x19FF00 + 47808] = bytes(47808)          # 빌린 RAM(원래 게임에선 0 — 실기 스테이트엔 옛 판 흔적)
        self.u.mem_write(0, bytes(ram)); self.u.mem_write(P(JR), b'\x08\x00\xe0\x03' + b'\0' * 4)
        self.u.mem_write(0x1F801814, struct.pack('<I', 0x1480240D))     # GPUSTAT: 텍스처 페이지 0x0D·dfe
        self.vram = np.frombuffer(open(os.path.join(ROOT, 'work', 'state', state, 'vram.bin'), 'rb').read(), '<u2').reshape(512, 1024).copy()
        self.vram0 = self.vram.copy()
        self.seek = None; self.qpend = None; self.qslot = 0; self.reads = []; self.draws = []; self.loads = []; self.stores = []; self.syncs = 0; self.flushed = 0
        self.cmds = []; self.stop_at = RET
        self.u.hook_add(UC_HOOK_CODE, self.hook)

    def r(self, reg): return self.u.reg_read(reg)
    def w32(self, a, v): self.u.mem_write(P(a), struct.pack('<I', v & 0xFFFFFFFF))
    def r32(self, a): return struct.unpack('<I', self.u.mem_read(P(a), 4))[0]

    def ret(self, v=0):
        self.u.reg_write(UC_MIPS_REG_V0, v); self.u.reg_write(UC_MIPS_REG_PC, JR)

    def hook(self, uc, addr, size, _):
        addr |= 0x80000000
        if addr == self.stop_at: uc.emu_stop(); return
        if addr == 0x800599C0: self.ret(); return
        if addr == 0x80083264: self.flushed += 1; self.ret(); return
        if addr == 0x8007F174: self.syncs += 1; self.ret(); return
        if addr == 0x8005A1C0: self.seek = self.r(UC_MIPS_REG_A0); self.ret(); return
        if addr == 0x8005A4BC:
            n, buf = self.r(UC_MIPS_REG_A0), self.r(UC_MIPS_REG_A1)
            lba = build.PILL_LBA + self.seek // 2048
            assert lba == self.art['mod_lba'] and buf == 0x801F6C00 and self.r(UC_MIPS_REG_A2) == 0x80, ('부팅 읽기', lba, hex(buf))
            m = self.art['mod'] + b'\0' * (-len(self.art['mod']) % 2048)
            uc.mem_write(P(buf), m[:n * 2048]); self.reads.append((lba, n)); self.ret(); return
        if addr == 0x80059410:
            if self.qpend:
                buf, data = self.qpend; uc.mem_write(P(buf), data); self.qpend = None
                self.w32(0x800B57C4 + 28 * self.qslot, 0)
            self.ret(); return
        if addr == 0x80059638:
            off, buf, n = self.r(UC_MIPS_REG_A0), self.r(UC_MIPS_REG_A1), self.r(UC_MIPS_REG_A2); pl = self.art['pill']
            assert off % 2048 == 0 and off + n * 2048 <= len(pl), '대기열 요청이 PILL 밖'
            self.qslot = self.r32(0x800A7C6C)
            self.w32(0x800B57B8 + 28 * self.qslot + 4, buf); self.w32(0x800B57C4 + 28 * self.qslot, 1)
            self.qpend = (buf, pl[off:off + n * 2048]); self.reads.append((build.PILL_LBA + off // 2048, n)); self.ret(self.qslot); return
        if addr == 0x8007F6E0: self.draws.append(self.r(UC_MIPS_REG_A0)); self.gpu(self.r(UC_MIPS_REG_A0)); self.ret(); return
        if addr == 0x8007F400:
            rp, dp = self.r(UC_MIPS_REG_A0), self.r(UC_MIPS_REG_A1)
            x, y, w, h = struct.unpack('<4h', uc.mem_read(P(rp), 8))
            uc.mem_write(P(dp), self.vram[y:y + h, x:x + w].astype('<u2').tobytes()); self.stores.append((x, y, w, h)); self.ret(); return
        if addr == 0x8007F39C:
            rp, dp = self.r(UC_MIPS_REG_A0), self.r(UC_MIPS_REG_A1)
            x, y, w, h = struct.unpack('<4h', uc.mem_read(P(rp), 8))
            self.vram[y:y + h, x:x + w] = np.frombuffer(bytes(uc.mem_read(P(dp), w * h * 2)), '<u2').reshape(h, w)
            self.loads.append((x, y, w, h)); self.ret(); return

    # ---- GPU 흉내(우리 목록만): E5 · 0x80 복사 · 0x65 SPRT
    def gpu(self, p):
        if p == 0x800F0000: return                       # 게임 OT(흉내 안 함)
        ofs = (0, 0); self.cmds = []; tp = (896, 0)
        while True:
            tag = self.r32(p); n = tag >> 24; ws = [self.r32(p + 4 + 4 * i) for i in range(n)]; i = 0
            while i < n:
                c = ws[i] >> 24; self.cmds.append(ws[i])
                if c == 0xE5: ofs = (ws[i] & 0x7FF, (ws[i] >> 11) & 0x7FF); i += 1
                elif c == 0xE1: tp = ((ws[i] & 15) * 64, ((ws[i] >> 4) & 1) * 256); i += 1
                elif c == 0x80:
                    sy, sx = ws[i + 1] >> 16, ws[i + 1] & 0xFFFF; dy, dx = ws[i + 2] >> 16, ws[i + 2] & 0xFFFF; h, w = ws[i + 3] >> 16, ws[i + 3] & 0xFFFF
                    self.vram[dy:dy + h, dx:dx + w] = self.vram[sy:sy + h, sx:sx + w].copy(); self.cmds += ws[i + 1:i + 4]; i += 4
                elif c == 0x65:
                    y, x = ws[i + 1] >> 16, ws[i + 1] & 0xFFFF; clut = ws[i + 2] >> 16; v = (ws[i + 2] >> 8) & 0xFF; u = ws[i + 2] & 0xFF
                    h, w = ws[i + 3] >> 16, ws[i + 3] & 0xFFFF; cx, cy = (clut & 0x3F) * 16, clut >> 6; pal = self.vram[cy, cx:cx + 16].copy()
                    for yy in range(h):
                        row = self.vram[tp[1] + v + yy, tp[0]:tp[0] + 64]
                        for xx in range(w):
                            idx = (int(row[(u + xx) // 4]) >> (4 * ((u + xx) % 4))) & 15; col = int(pal[idx])
                            if col: self.vram[ofs[1] + y + yy, ofs[0] + x + xx] = col
                    self.cmds += ws[i + 1:i + 4]; i += 4
                else: i += 1
            nxt = tag & 0xFFFFFF
            if nxt == 0xFFFFFF: return
            p = 0x80000000 | nxt

    def shot(self, x0, path):
        from PIL import Image
        v = self.vram[0:240, x0:x0 + 320].astype(np.uint32)
        Image.fromarray(np.stack([(v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3], -1).astype(np.uint8)).resize((960, 720), Image.NEAREST).save(path)

    def enter(self, site, regs=None, ra=0x80013984):
        """게임 함수 입구 site 부터 원래 셋째 명령(HOOK_SITES)까지 실행 — 레지스터 보존 검사"""
        vals = dict(a0=0, a1=0, a2=0x2222, a3=0x3333); vals.update(regs or {})
        for k, v in vals.items(): self.u.reg_write(R(k), v & 0xFFFFFFFF)
        self.u.reg_write(UC_MIPS_REG_RA, ra); self.u.reg_write(UC_MIPS_REG_SP, 0x801FFE00)
        keep = ('s0', 's1', 's2', 's7', 'fp', 'gp')
        for k in keep: self.u.reg_write(R(k), 0x11110000 + R(k))
        self.stop_at = HOOK_SITES[site]; self.u.emu_start(site, 0, count=3_000_000)
        assert self.r(UC_MIPS_REG_PC) | 0x80000000 == HOOK_SITES[site], ('이어지는 자리', hex(self.r(UC_MIPS_REG_PC)))
        for k, v in vals.items():
            if site == 0x80054054 and k == 'a1': continue
            assert self.r(R(k)) == v & 0xFFFFFFFF, ('레지스터', k, hex(site))
        assert self.r(UC_MIPS_REG_RA) == ra
        for k in keep: assert self.r(R(k)) == 0x11110000 + R(k), ('s 레지스터', k)
        # 옮긴 명령의 효과(스택)
        if site == 0x8005AC3C: assert self.r(UC_MIPS_REG_SP) == 0x801FFE00 - 0x80 and self.r32(0x801FFE00 - 0x80 + 0x60) == 0x11110000 + R('s0')
        elif site == 0x8007F74C: assert self.r(UC_MIPS_REG_SP) == 0x801FFE00 - 0x20 and self.r32(0x801FFE00 - 0x20 + 0x18) == 0x11110000 + R('s2')
        elif site == 0x8007F924: assert self.r(UC_MIPS_REG_SP) == 0x801FFE00 - 0x28 and self.r32(0x801FFE00 - 0x28 + 0x10) == 0x11110000 + R('s0')
        else: assert self.r(UC_MIPS_REG_SP) == 0x801FFE00
        return self

    def boot(self):
        sym = self.art['sym']
        self.u.reg_write(UC_MIPS_REG_RA, RET); self.u.reg_write(UC_MIPS_REG_SP, 0x801FFE00); self.stop_at = RET
        self.u.emu_start(sym['T_BOOT'], 0, count=2_000_000)
        assert self.r32(0x801F6C00) == build.MAGIC and self.flushed == 1, '모듈 적재·init'
        self.sym = build_mod.symbols()
        for site in HOOK_SITES:
            assert self.r32(site) >> 26 == 2 and self.r32(site + 4) == 0, ('훅 안 심김', hex(site))
        self.u.reg_write(UC_MIPS_REG_RA, RET); self.stop_at = RET; self.u.emu_start(self.sym['init'], 0, count=100000)   # 다시 불려도 안전
        assert all(self.r32(s) >> 26 == 2 for s in HOOK_SITES)
        self.w32(DISPENV, 0x00000000); self.w32(DISPENV + 4, 0x00F00140)
        return self

    def env(self, e=GAME_ENV): self.enter(0x8007F74C, {'a0': e}); assert self.r32(self.sym['env_ptr']) == e
    def disp(self, x=0):
        self.w32(DISPENV, x); self.enter(0x8007F924, {'a0': DISPENV}); assert self.r32(self.sym['disp_ptr']) == DISPENV
    def game_ot(self): self.enter(0x8007F6D8, {'a0': 0x800F0000}); assert self.r32(self.sym['lastot']) == self.r32(0x80095384)
    def vs(self, a0=0): self.enter(0x8007EAF4, {'a0': a0}); assert self.r(UC_MIPS_REG_V0) == self.r32(0x8009538C)
    def pad(self): self.enter(0x8001ABE4); assert self.r(UC_MIPS_REG_V0) == self.r32(0x800A7BF4)
    def tick(self, k=1): self.w32(0x80095384, self.r32(0x80095384) + k)


def tr_text(name):
    return [l.split('\t', 1)[1].rstrip('\n') for l in open(os.path.join(ROOT, 'work', 'tr', 'ko_voice.tsv'), encoding='utf-8') if l.startswith(name + '\t')][0]


def main(state, name, where=''):
    s = Sim(state).boot(); os.makedirs(os.path.join(ROOT, 'work', 'preview'), exist_ok=True)
    kind = subpack.KIND[''.join(c for c in name if c.isalpha())]; idn = int(''.join(c for c in name if c.isdigit()))
    inv = kind == 3 or where == 'inv'
    s.env(); s.disp(0)
    LV = bytes((i * 37 + 11) & 0xFF | 1 for i in range(7760))             # 12-20: 큰 지역 = 0x8019FF00 에 레벨 자료(실기 «모르타니우스 뒤 자막 없음»)
    if not inv: s.u.mem_write(P(0x8019FF00), LV)
    if inv: s.w32(s.sym['lastot'], s.r32(0x80095384) - 100); s.tick(10)          # 정지 화면(PutDispEnv 안 부름)
    nread = len(s.reads)
    frame = (lambda: s.pad()) if inv else (lambda: (s.game_ot(), s.vs(0)))
    if kind != 3:
        s.enter(0x8005AC3C, {'a0': idn, 'a1': kind}); assert len(s.reads) == nread, '음성 시작 훅에서 읽음'
        s.w32(0x800A7EB4, idn); s.w32(0x800A7D64, kind); s.w32(0x800A7E3C, 0); s.w32(0x800A7E30, 1)
        s.w32(0x800A7E28, 1); s.w32(0x800A7E24, 1); s.w32(0x800A7E1C, 1); s.w32(0x800A7C68, 0); s.w32(0x800B57C4, 0)
        for k in range(3):
            s.tick(30); nd = len(s.draws); frame(); assert len(s.draws) == nd, '소리 전 그림'
        assert len(s.reads) == nread, '펌프 기다리는 중에 요청'
        s.w32(0x800A7E1C, 2); s.tick(); frame(); assert len(s.reads) == nread + 1, '펌프 첫 조각 뒤 요청 안 함'
        s.w32(0x800A7E30, 0); s.tick(); frame()                    # 키온 → 대기열 진행(도착)
    if kind == 3:
        s.enter(0x80054054, {'a0': idn}); assert s.r(UC_MIPS_REG_A1) == idn and s.r(UC_MIPS_REG_V0) == 0x51EB0000
    if kind == 3:
        s.w32(0x800B57C4 + 28 * s.r32(0x800A7C68), 0)
        s.tick(); s.pad(); s.tick(); s.pad()
    print('덩이 읽기', s.reads[-1])
    b, pages, times = subpack.chunk(name, tr_text(name))
    t0 = s.r32(s.sym['t_start']) if 't_start' in s.sym else s.r32(0x80095384)
    for pi, (a, z) in enumerate(times):
        s.w32(0x80095384, t0 + int(a * 60) + 4); nload = len(s.loads); nd = len(s.draws)
        if inv:
            s.vs(0); assert len(s.draws) == nd, '인벤토리 VSync 에서 그림'
            s.pad(); assert len(s.draws) == nd + 2, '인벤토리 패드에서 두 버퍼에 안 그림'
            assert s.cmds[0] >> 24 == 0xE3 and s.cmds[2] >> 24 == 0xE5 and any(c >> 24 == 0x65 for c in s.cmds)
            z1 = [c for c in s.cmds if c >> 24 == 0xE1][-1]; assert (z1 & 0x7FF) == (0x1480240D & 0x7FF), hex(z1)
        else:
            s.game_ot(); s.vs(0); assert len(s.draws) == nd + 1, '게임 화면 VSync 에서 안 그림'
            nd2 = len(s.draws); s.pad(); assert len(s.draws) == nd2, '게임 화면에서 패드 쪽이 그림'
        assert (s.vram[0:97, 896:936] == s.vram0[0:97, 896:936]).all(), '빌린 VRAM 안 돌려줌'      # 필드도 빌렸다 돌려줌(12-13 HUD 찌꺼기)
        if not inv:
            nl_ = s.r32(s.sym['cur_lines']); ld = s.loads[nload:]
            assert ld == [(896, 96, 16, 1)] + [(896, l * 32, 40, 32) for l in range(nl_) for _ in (0, 1)] + [(896, 96, 16, 1)], ld
            assert bytes(s.u.mem_read(P(0x8019FF00), 7760)) == LV, '필드가 게임 RAM 0x8019FF00 을 건드림'
        s.shot(0, os.path.join(ROOT, 'work', 'preview', 'sim_%s_%d.png' % (name, pi)))
        diff = np.argwhere(s.vram[0:240, 0:320] != s.vram0[0:240, 0:320])
        cx = 220 if inv else 120; mid = (diff[:, 1].min() + diff[:, 1].max()) / 2
        assert abs(mid - cx) <= 3, ('가운데', mid)
        if inv:
            assert diff[:, 0].min() >= 84 and diff[:, 0].max() <= 134 and diff[:, 1].min() >= 124 and diff[:, 1].max() <= 316, ('석상 아래 밖', diff.min(0), diff.max(0))
            assert (s.vram[0:240, 320:640] != s.vram0[0:240, 320:640]).any(), '버퍼 B 에 안 그림'
        else: assert diff[:, 0].max() < 236
        nl = len(s.loads); s.tick(); (s.pad() if inv else (s.game_ot(), s.vs(0))); assert inv or len(s.loads) == nl + 2 + 2 * s.r32(s.sym['cur_lines']), '필드: 프레임마다 올리고 돌려줘야 함'
    s.w32(0x80095384, t0 + int(times[-1][1] * 60) + 5); nd = len(s.draws)
    if inv:
        s.pad()
        dd = np.argwhere(s.vram[0:240, 0:320] != s.vram0[0:240, 0:320])
        assert not len(dd), ('끝난 뒤 자국 남음', dd.min(0), dd.max(0), len(dd))
        s.tick(); n2 = len(s.draws); s.pad(); assert len(s.draws) == n2, '끝난 뒤에도 그림'
        assert not any(s.u.mem_read(P(0x8019FF00), (4096 + 194 * 50) * 2)), '빌린 RAM 안 비움'
        assert (s.vram == s.vram0).all(), 'VRAM 어딘가 남음'
    else:
        s.game_ot(); s.vs(0); assert len(s.draws) == nd, '끝난 뒤에도 그림'
    print('%s %s 쪽 %d 전부 OK' % (state, name, len(pages)))


def edge(state='slot1_field'):
    s = Sim(state)
    for site in HOOK_SITES:          # 적재 전: 실행 파일엔 부팅 훅만, 훅 자리는 원본
        assert s.r32(site) == struct.unpack_from('<I', s.e0, site - 0x80010000 + 0x800)[0]
    s.boot(); s.env(); s.disp(0)
    n = len(s.reads); s.enter(0x8005AC3C, {'a0': 1, 'a1': 1})                       # 번역 없는 음성
    s.w32(0x800A7EB4, 1); s.w32(0x800A7D64, 1); s.w32(0x800A7E3C, 0); s.w32(0x800A7E30, 0)
    s.tick(); s.game_ot(); nd = len(s.draws); s.vs(0); assert len(s.draws) == nd and len(s.reads) == n
    s.enter(0x8005AC3C, {'a0': 1, 'a1': 0})                                         # SONG 무시
    s.w32(0x800A7E28, 0); s.w32(0x800B57C4, 0); s.w32(0x800A7C68, 0)               # AV0039 칸 빼앗김 → 다시
    s.enter(0x8005AC3C, {'a0': 39, 'a1': 1}); s.w32(0x800A7EB4, 39); s.w32(0x800A7E30, 0)
    n = len(s.reads); s.tick(); s.game_ot(); s.vs(0); assert len(s.reads) == n + 1
    s.qpend = None; s.w32(0x800B57BC, 0x801C8A0C); s.w32(0x800B57C4, 0)
    s.tick(); s.game_ot(); s.vs(0); s.tick(); s.game_ot(); s.vs(0); assert len(s.reads) == n + 2, '빼앗긴 뒤 다시 요청 안 함'
    s.tick(); s.game_ot(); s.vs(0)                                                   # 도착 확인 프레임
    s.tick(); s.game_ot(); nd = len(s.draws); s.vs(0); assert len(s.draws) == nd + 1, '다시 받은 뒤 안 그림'
    s.w32(0x800A7E3C, 1); s.tick(31); s.game_ot(); nd = len(s.draws); s.vs(0); assert len(s.draws) == nd, '멈춤 뒤 그림'
    s.enter(0x8005AC3C, {'a0': 39, 'a1': 1}); s.w32(0x800A7E3C, 0); s.w32(0x800B57C4, 0)   # VSync(-1) 무시
    s.tick(); s.game_ot(); s.vs(0); s.tick(); s.game_ot(); s.vs(0); nd = len(s.draws); s.vs(-1); assert len(s.draws) == nd
    s.enter(0x8005AC3C, {'a0': 304, 'a1': 1}); s.w32(0x800A7EB4, 304); s.w32(0x800A7E28, 1); s.w32(0x800A7E24, 1); s.w32(0x800A7E1C, 0); s.w32(0x800B57C4, 0)
    n = len(s.reads); s.tick(); s.game_ot(); s.vs(0); s.tick(); s.game_ot(); s.vs(0); assert len(s.reads) == n, '펌프 차례에 끼어듦'
    s.w32(0x800A7E1C, 3); s.tick(); s.game_ot(); s.vs(0); assert len(s.reads) == n + 1
    s.tick(); s.game_ot(); s.vs(0); assert not any(c >> 24 == 0x80 for c in s.cmds), '게임 화면에서 VRAM 복사'
    # 필드 멈칫(프레임 3틱 넘게 밀림): 주 루프 VSync 는 그림, 주 루프 PutDispEnv·패드 읽기는 인벤토리로 안 봄(실기 12-13 HUD 깜빡임)
    for k in range(3): s.tick(); s.game_ot(); s.vs(0)
    s.tick(6); nd = len(s.draws); s.enter(0x8007EAF4, {'a0': 0}, ra=0x80013988); assert len(s.draws) == nd + 1, '밀린 필드 프레임 안 그림'
    s.tick(); nd = len(s.draws); s.w32(DISPENV, 0); s.enter(0x8007F924, {'a0': DISPENV}, ra=0x800139A8)
    s.enter(0x8001ABE4, ra=0x800265CC); assert len(s.draws) == nd, '밀린 필드 프레임을 인벤토리로 봄'
    nd = len(s.draws); s.tick(); s.enter(0x8001ABE4); assert len(s.draws) > nd, '인벤토리 패드 읽기에서 안 그림(대조군)'
    print('경계 검사 전부 OK')


if __name__ == '__main__':
    if sys.argv[1:2] == ['edge']: edge(*sys.argv[2:])
    else: main(*sys.argv[1:])

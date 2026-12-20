# -*- coding: utf-8 -*-
"""블러드 오멘(PS1 USA) 한글 빌더(2026-12-13) — 음성 자막(1단계).
  python tools/build.py [번역 tsv …] [--dry]   → work/build/Blood Omen - Legacy of Kain (USA).bin/.cue
원본(읽기만) → 사본에:
  ① 실행 파일: 상주부 T_BOOT 0x80095694(디버그 글꼴 자료 자리, ≤ 508 B) + PILL 초기화 0x800599A4 jal T_BOOT 하나
     — T_BOOT 가 모듈(0x801F6C00)을 읽고 init() 이 나머지 훅 7곳을 실행 중에 심음(src/sub.c hooks, 원본 낱말 확인)
  ② PILL.BIG 다시 배치: 자막 덩이를 그 음성 파일 바로 뒤에(헤드 이동 최소 — 실기 «음성나올때 멈칫»), 머리 표 오프셋 고침
  ③ PILLFIN.STR → 디스크 끝(디렉터리 고침), 그 뒤 모듈. PVD 볼륨 크기 늘림"""
import os, sys, struct, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import cdecc, subpack, build_mod, gfx_kr, end_kr
import keystone

SRC = r'D:\hospi\My Documents\한글패치\PS1\ps\Blood Omen - Legacy of Kain (USA)\Blood Omen - Legacy of Kain (USA).bin'   # 12-20: C:\claude\roms 사본은 12-17 정리로 지워짐 → D: 원본(읽기만)
SRC_MD5 = '9515b7c88e003088cdfd818daf9231fc'
NAME = 'Blood Omen - Legacy of Kain (USA)'
SEC = 2352
EXE_LBA, EXE_SIZE = 24, 626688
PILL_LBA = 178560
STUB, STUB_END = 0x80095694, 0x80095700          # 그 뒤 0x80095700~0x8009588F = 끝 화면 폭표(tools/end_kr.py)
MOD_BASE = build_mod.BASE
MAGIC = 0x4255534B
DRAWOTAG = 0x8007F6D8      # libgpu DrawOTag(훅 안 함 — 모듈이 직접 부름)


def a2o(a):
    return a - 0x80010000 + 0x800


def asm(src, base):
    ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
    b, _ = ks.asm('.set noreorder\n.set noat\n' + src, base)
    return bytes(b)


def hi_lo(v):
    lo = v & 0xFFFF; hi = ((v >> 16) + (1 if lo >= 0x8000 else 0)) & 0xFFFF
    return hi, lo - (0x10000 if lo >= 0x8000 else 0)


def stubs(mod_off, mod_nsec):
    """상주부 = 적재기 T_BOOT 하나(PILL 초기화 0x800599A4 의 jal 대신): 원래 PILL 읽기 → 모듈 읽기 → 마법값 맞으면 모듈 init()(훅 심기).
    나머지 훅·트램펄린은 전부 모듈 안(src/tramp.S) — 상주부 자리(508 B) 넘침 해결(실기 3차)."""
    mh, ml = hi_lo(MOD_BASE); oh, ol = hi_lo(mod_off)
    # 0x8005A1C0(오프셋) 탐색 → 0x8005A4BC(섹터 수, 버퍼, 0x80) 동기 읽기 — 부팅 때 한 번
    code = asm('addiu $sp, $sp, -24\n sw $ra, 16($sp)\n jal 0x800599c0\n nop\n'
               'lui $a0, 0x%x\n jal 0x8005a1c0\n addiu $a0, $a0, %d\n'
               'addiu $a0, $zero, %d\n addiu $a2, $zero, 0x80\n lui $a1, 0x%x\n jal 0x8005a4bc\n addiu $a1, $a1, %d\n'
               'lui $t0, 0x%x\n addiu $t0, $t0, %d\n lw $t1, 0($t0)\n lui $t2, 0x4255\n ori $t2, $t2, 0x534b\n'
               'bne $t1, $t2, skip\n nop\n lw $t1, 4($t0)\n nop\n jalr $t1\n nop\nskip:\n'
               'lw $ra, 16($sp)\n addiu $sp, $sp, 24\n jr $ra\n nop\n' % (oh, ol, mod_nsec, mh, ml, mh, ml), STUB)
    assert STUB + len(code) <= STUB_END
    bad = build_mod.hazards(code, STUB)[0]; assert not bad, bad
    return code, {'T_BOOT': STUB}


HOOKS = [  # 실행 파일에 직접 쓰는 건 부팅 훅 하나뿐(나머지는 모듈 init 이 실행 중에 심음)
    (0x800599A4, '7066010c', lambda s: 'jal 0x%x' % s['T_BOOT']),
]


def patch_exe(exe, blob, sym):
    exe = bytearray(exe)
    o = a2o(STUB); assert exe[o:o + len(blob)] == bytes(len(blob)), '상주부 자리가 0 이 아님'
    exe[o:o + len(blob)] = blob
    for a, orig, new in HOOKS:
        ob = bytes.fromhex(orig); nb = asm(new(sym), a); o = a2o(a)
        assert exe[o:o + len(ob)] == ob, ('훅 원본 불일치', hex(a))
        assert len(nb) == len(ob)
        exe[o:o + len(nb)] = nb
    return bytes(exe)


def write_sector(img, lba, data2048):
    p = lba * SEC; sec = bytearray(img[p:p + SEC]); sec[24:24 + 2048] = data2048
    cdecc.fix_any(sec, lba); img[p:p + SEC] = sec


def new_sector(lba, data2048, last):
    sec = bytearray(SEC); sec[1:11] = b'\xff' * 10
    sub = bytes([0, 0, 0x89 if last else 0x08, 0]); sec[16:20] = sub; sec[20:24] = sub
    sec[24:24 + len(data2048)] = data2048
    cdecc.set_header(sec, lba); cdecc.fix_sector(sec)
    return bytes(sec)


PILL_SIZE = 113647616
PILLFIN_LBA, PILLFIN_SIZE = 234052, 12892160


def pill_names():
    return [l.rstrip('\n').split('\t')[3] for l in open(os.path.join(ROOT, 'data', 'pill_names.tsv'), encoding='utf-8')]


def relayout_pill(pill, chunks, repl={}):
    """PILL.BIG 다시 배치 — 자막 덩이를 그 음성 파일(FAG·INV VAG) 바로 뒤에 끼움(음성 첫 조각 읽은 자리 옆 → 탐색 거의 없음, 실기 12-13 «음성나올때 멈칫»).
    머리 = u32 개수 + (해시, 크기, 오프셋) × n, 0x7000 까지. 파일은 2 KB 정렬로 틈 없이. 돌려줌: 새 PILL, {이름: 덩이 오프셋}"""
    n = struct.unpack_from('<I', pill, 0)[0]
    E = [list(struct.unpack_from('<3I', pill, 4 + 12 * i)) for i in range(n)]
    names = pill_names(); assert len(names) == n
    order = sorted(range(n), key=lambda i: E[i][2]); first = E[order[0]][2]
    out = bytearray(pill[:first]); where = {}; used = set()
    for i in order:
        h, sz, off = E[i]; pad = (sz + 2047) // 2048 * 2048
        assert pill[off + sz:off + pad] == bytes(pad - sz)
        E[i][2] = len(out)
        if i in repl: assert len(repl[i]) == sz, names[i]; out += repl[i] + bytes(pad - sz)     # 한글 그림(같은 크기)
        else: out += pill[off:off + pad]
        nm = names[i][:-4] if names[i].endswith(('.FAG', '.VAG')) else None
        if nm in chunks and (names[i].endswith('.FAG') or nm.startswith('INV')):
            where[nm] = len(out); out += chunks[nm]; used.add(nm)
    assert used == set(chunks), ('PILL 에 없는 클립', set(chunks) - used)
    for i in range(n): struct.pack_into('<3I', out, 4 + 12 * i, *E[i])
    # 검산: 모든 파일 내용 그대로
    for i in range(n):
        h, sz, off = struct.unpack_from('<3I', pill, 4 + 12 * i); o2 = E[i][2]
        assert out[o2:o2 + sz] == (repl[i] if i in repl else pill[off:off + sz]), ('내용 다름', names[i])
    return bytes(out), where


def fix_dir(img, path, lba=None, size=None):
    parts = path.strip('/').split('/')
    pvd = 16 * SEC + 24; dl = struct.unpack_from('<I', img, pvd + 158)[0]; dsz = struct.unpack_from('<I', img, pvd + 166)[0]
    for k, part in enumerate(parts):
        found = None
        for sn in range((dsz + 2047) // 2048):
            base = (dl + sn) * SEC + 24; j = 0
            while j < 2048:
                L = img[base + j]
                if L == 0: break
                nm = bytes(img[base + j + 33:base + j + 33 + img[base + j + 32]]).decode('latin1').split(';')[0]
                if nm == part: found = (base + j, dl + sn); break
                j += L
            if found: break
        assert found, path
        p, secl = found
        if k < len(parts) - 1:
            dl = struct.unpack_from('<I', img, p + 2)[0]; dsz = struct.unpack_from('<I', img, p + 10)[0]; continue
        if lba is not None: struct.pack_into('<I', img, p + 2, lba); struct.pack_into('>I', img, p + 6, lba)
        if size is not None: struct.pack_into('<I', img, p + 10, size); struct.pack_into('>I', img, p + 14, size)
        sec = bytearray(img[secl * SEC:(secl + 1) * SEC]); cdecc.fix_any(sec); img[secl * SEC:(secl + 1) * SEC] = sec
        return struct.unpack_from('<I', img, p + 2)[0], struct.unpack_from('<I', img, p + 10)[0]


def put_movies(img, src):
    """자막 구운 STR(work/movie/kr) → 원래 자리. 헤더 MSF·EDC/ECC 다시 계산, 마지막 섹터 EOF(원본처럼),
    남는 섹터 = 원본 채움 섹터 모양(파일1·채널0·서브모드 0, 0 자료). 돌려줌: [(lba, 섹터 수)]"""
    import glob
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'movie', 'kr', '*.str'))):
        nm = os.path.basename(p)[:-4].upper(); lba, size = fix_dir(img, '/KAIN/%s.STR' % nm)
        n0 = (size + 2047) // 2048; d = open(p, 'rb').read(); ns = len(d) // SEC; assert ns <= n0, nm
        for i in range(n0):
            if i < ns:
                sec = bytearray(d[i * SEC:(i + 1) * SEC])
                if i == ns - 1: sec[18] |= 0x80; sec[22] |= 0x80
            else:
                sec = bytearray(SEC); sec[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'; sec[16:24] = bytes([1, 0, 0, 0, 1, 0, 0, 0])
            cdecc.set_header(sec, lba + i); cdecc.fix_any(sec, lba + i); img[(lba + i) * SEC:(lba + i + 1) * SEC] = sec
        out.append((lba, n0))
    return out


def main(tsvs, write=True):
    src = open(SRC, 'rb').read()
    assert hashlib.md5(src).hexdigest() == SRC_MD5, '원본 md5 다름'
    img = bytearray(src); nsec0 = len(img) // SEC
    chunks = {}
    for t in tsvs:
        c = subpack.chunks_of(t); assert not set(c) & set(chunks), '중복 클립'; chunks.update(c)
    # PILL.BIG 다시 배치
    pill = b''.join(src[(PILL_LBA + i) * SEC + 24:(PILL_LBA + i) * SEC + 2072] for i in range(PILL_SIZE // 2048))
    gfx = gfx_kr.build_all()
    end_cmap = end_kr.charset(); end_tims, end_w = end_kr.build_tims(end_cmap)   # 끝 화면 글꼴 TIM(553·554)
    assert not set(end_tims) & set(gfx); gfx.update(end_tims)
    pill2, where = relayout_pill(pill, chunks, gfx)
    pn = len(pill2) // 2048; assert pn <= (PILLFIN_LBA - PILL_LBA) + PILLFIN_SIZE // 2048, 'PILL 넘침'
    index = [(subpack.key_of(nm), off // 2048, len(chunks[nm]) // 2048) for nm, off in where.items()]
    assert all(s < 65536 for _, s, _ in index)
    # 끝에 붙일 것: PILLFIN.STR(옮김) → 모듈
    fin_ns = (PILLFIN_SIZE + 2047) // 2048; FIN_LBA = nsec0; MOD_LBA = FIN_LBA + fin_ns
    mod = build_mod.build(index); mod_ns = (len(mod) + 2047) // 2048
    blob, sym = stubs((MOD_LBA - PILL_LBA) * 2048, mod_ns)
    # 실행 파일
    exe = b''.join(src[(EXE_LBA + i) * SEC + 24:(EXE_LBA + i) * SEC + 2072] for i in range(EXE_SIZE // 2048))
    exe2 = patch_exe(exe, blob, sym)
    exe2 = end_kr.patch_exe(exe2, end_cmap, end_w)                              # 끝 화면 문구·폭표
    for i in range(EXE_SIZE // 2048):
        if exe2[i * 2048:(i + 1) * 2048] != exe[i * 2048:(i + 1) * 2048]: write_sector(img, EXE_LBA + i, exe2[i * 2048:(i + 1) * 2048])
    # PILL 섹터 다시 만들기(서브헤더 08, 마지막 89 — 원본과 같은 규칙, 바뀌지 않은 앞부분은 원본과 바이트 같아야)
    same = 0
    for i in range(pn):
        sec = new_sector(PILL_LBA + i, pill2[i * 2048:(i + 1) * 2048], i == pn - 1)
        if i < PILL_SIZE // 2048 - 1 and pill2[i * 2048:(i + 1) * 2048] == pill[i * 2048:(i + 1) * 2048]:
            assert sec == src[(PILL_LBA + i) * SEC:(PILL_LBA + i + 1) * SEC], ('섹터 생성 규칙이 원본과 다름', PILL_LBA + i); same += 1
        img[(PILL_LBA + i) * SEC:(PILL_LBA + i + 1) * SEC] = sec
    # 옛 PILLFIN 자리 남는 섹터는 0 자료로(서브헤더 08)
    for l in range(PILL_LBA + pn, PILLFIN_LBA + fin_ns):
        img[l * SEC:(l + 1) * SEC] = new_sector(l, bytes(2048), False)
    # PILLFIN.STR → 끝(헤더만 새 위치 — EDC/ECC 는 헤더 빼고 계산)
    for k in range(fin_ns):
        sec = bytearray(src[(PILLFIN_LBA + k) * SEC:(PILLFIN_LBA + k + 1) * SEC]); cdecc.set_header(sec, FIN_LBA + k); img += sec
    data = mod + b'\0' * (mod_ns * 2048 - len(mod))
    for i in range(mod_ns): img += new_sector(MOD_LBA + i, data[i * 2048:(i + 1) * 2048], i == mod_ns - 1)
    movies = put_movies(img, src)
    # 디렉터리·PVD
    fix_dir(img, '/KAIN/PILL.BIG', size=len(pill2)); fix_dir(img, '/KAIN/PILLFIN.STR', lba=FIN_LBA)
    p = 16 * SEC + 24; v = len(img) // SEC
    pvd = bytearray(img[p:p + 2048]); struct.pack_into('<I', pvd, 80, v); struct.pack_into('>I', pvd, 84, v); write_sector(img, 16, bytes(pvd))
    # 검산: 옮긴 PILLFIN 내용 그대로, 바뀐 원본 섹터 범위
    for k in range(0, fin_ns, 997):
        assert img[(FIN_LBA + k) * SEC + 16:(FIN_LBA + k + 1) * SEC] == src[(PILLFIN_LBA + k) * SEC + 16:(PILLFIN_LBA + k + 1) * SEC]
    changed = [l for l in range(nsec0) if img[l * SEC:(l + 1) * SEC] != src[l * SEC:(l + 1) * SEC]]
    assert all(l == 16 or EXE_LBA <= l < EXE_LBA + EXE_SIZE // 2048 or PILL_LBA <= l < PILLFIN_LBA + fin_ns or l < 24 or any(a <= l < a + n for a, n in movies) for l in changed)
    print('상주부 %d B %s' % (len(blob), {k: hex(v) for k, v in sym.items()}))
    print('모듈 %d B (%d 섹터, LBA %d) · PILL %d → %d 섹터(앞 %d 섹터 원본 같음) · 덩이 %d · PILLFIN → LBA %d · 바뀐 원본 섹터 %d개'
          % (len(mod), mod_ns, MOD_LBA, PILL_SIZE // 2048, pn, same, len(index), FIN_LBA, len(changed)) + ' · 그림 %d장 · 동영상 %d개' % (len(gfx), len(movies)))
    art = dict(exe=exe2, mod=mod, pill=pill2, index=index, sym=sym, mod_lba=MOD_LBA)
    if not write: return art
    od = os.path.join(ROOT, 'work', 'build'); os.makedirs(od, exist_ok=True)
    out = os.path.join(od, NAME + '.bin'); open(out, 'wb').write(img)
    open(os.path.join(od, NAME + '.cue'), 'w').write('FILE "%s.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n' % NAME)
    print('출력', out, hashlib.md5(img).hexdigest())
    return art


if __name__ == '__main__':
    a = sys.argv[1:]; dry = '--dry' in a; a = [x for x in a if x != '--dry']
    main(a or [os.path.join(ROOT, 'work', 'tr', 'ko_voice.tsv')], write=not dry)

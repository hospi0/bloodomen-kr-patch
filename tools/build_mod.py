# -*- coding: utf-8 -*-
"""자막 모듈 빌드(2026-12-13): src/sub.c + 자막 색인 C → zig clang(mips1) → ld.lld → 평판 바이너리.
  build(index, packoff, orig_draw, env_var) → bytes (0x801F6C00 적재)
검산: 마법값·크기 상한·로드 지연·HI/LO 위험·gp 사용 0·외부 기호 0."""
import os, struct, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ZIG = r'C:\claude\utils\zig-x86_64-windows-0.17.0\zig.exe'
BASE = 0x801F6C00; LIMIT = 0x801FE400   # 스택 가장 깊은 흔적 0x801FF241(스테이트 47장, 12-20 재확인) — 여유 3.6 KB · 12-20 필드·표지판·인벤토리·지도 VRAM 떠 두기 fbak 모듈 안
CFLAGS = ['-target', 'mipsel-freestanding-none', '-mcpu=mips1', '-Os', '-fno-pic', '-mno-abicalls', '-G0',
          '-ffreestanding', '-fno-builtin', '-fomit-frame-pointer', '-mno-check-zero-division', '-Wall', '-Werror=implicit-function-declaration']


def hazards(code, base):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN); md.detail = True
    ins = [i for i in md.disasm(code, base)]
    bad = []
    for a, b in zip(ins, ins[1:]):
        if a.mnemonic in ('lw', 'lh', 'lhu', 'lb', 'lbu', 'lwl', 'lwr'):
            rt = a.op_str.split(',')[0].strip()
            ops = b.op_str.replace('(', ',').replace(')', '').split(',')
            src = [o.strip() for o in ops[1:]] if b.mnemonic not in ('sw', 'sh', 'sb', 'beq', 'bne', 'jr', 'jalr', 'mult', 'multu', 'div', 'divu', 'mthi', 'mtlo') and not b.mnemonic.startswith('b') else [o.strip() for o in ops]
            if b.mnemonic in ('lwl', 'lwr') and b.op_str.split(',')[0].strip() == rt: continue
            if rt in src: bad.append('%08x %s %s / %s %s' % (a.address, a.mnemonic, a.op_str, b.mnemonic, b.op_str))
        if a.mnemonic in ('mfhi', 'mflo'):
            for c in ins[ins.index(a) + 1:ins.index(a) + 3]:
                if c.mnemonic in ('mult', 'multu', 'div', 'divu', 'mthi', 'mtlo'): bad.append('HI/LO %08x' % a.address)
        if '$gp' in a.op_str: bad.append('gp %08x %s %s' % (a.address, a.mnemonic, a.op_str))
    return bad, len(ins) * 4


def elf_sec(path, name):
    d = open(path, 'rb').read()
    shoff = struct.unpack_from('<I', d, 0x20)[0]; n = struct.unpack_from('<H', d, 0x30)[0]; si = struct.unpack_from('<H', d, 0x32)[0]
    S = [struct.unpack_from('<10I', d, shoff + i * 40) for i in range(n)]; st = S[si][4]
    for x in S:
        if d[st + x[0]:d.index(b'\0', st + x[0])].decode() == name: return x[3], x[5]
    raise KeyError(name)


def build(index):
    idx = sorted(index)
    src = '#include "%s"\n' % os.path.join(ROOT, 'src', 'sub.c').replace(chr(92), '/')
    assert all(k < 0x4000 and 1 <= n <= 3 for k, _, n in idx)   # 12-20: 항목 4 B(키 14비트 + 섹터 수 2비트, 섹터) — 모듈 자리 마련
    src += 'const IDX sub_index[] = {\n' + ''.join('  {%d, %d},\n' % (k | (n << 14), sc) for k, sc, n in idx) + '};\n'
    src += 'const u32 sub_count = %d;\n' % len(idx)
    od = os.path.join(ROOT, 'work', 'mod'); os.makedirs(od, exist_ok=True)
    cf = os.path.join(od, 'sub_all.c'); open(cf, 'w').write(src)
    o = os.path.join(od, 'sub.o'); ot = os.path.join(od, 'tramp.o'); elf = os.path.join(od, 'sub.elf'); binf = os.path.join(od, 'sub.bin')
    subprocess.run([ZIG, 'clang'] + CFLAGS + ['-c', cf, '-o', o], check=True)
    subprocess.run([ZIG, 'clang', '-target', 'mipsel-freestanding-none', '-mcpu=mips1', '-fno-pic', '-mno-abicalls', '-G0',
                    '-c', os.path.join(ROOT, 'src', 'tramp.S'), '-o', ot], check=True)
    subprocess.run([ZIG, 'ld.lld', '-T', os.path.join(ROOT, 'src', 'link.ld'), '--no-undefined', '-o', elf, o, ot], check=True)
    subprocess.run([ZIG, 'objcopy', '-O', 'binary', elf, binf], check=True)
    b = open(binf, 'rb').read()
    assert struct.unpack_from('<I', b, 0)[0] == 0x4255534B and b[-4:] == b'SEND', '모듈 머리/끝 표식'
    assert BASE + len(b) <= LIMIT, ('모듈 넘침', hex(BASE + len(b)))
    tva, tsz = elf_sec(elf, '.text')
    bad, n = hazards(b[tva - BASE:tva - BASE + tsz], tva)
    assert not bad, bad
    return b


def symbols():
    """work/mod/sub.elf 기호 → 주소(흉내기용)"""
    d = open(os.path.join(ROOT, 'work', 'mod', 'sub.elf'), 'rb').read()
    shoff = struct.unpack_from('<I', d, 0x20)[0]; n = struct.unpack_from('<H', d, 0x30)[0]
    S = [struct.unpack_from('<10I', d, shoff + i * 40) for i in range(n)]
    sy = [s for s in S if s[1] == 2][0]; st = S[sy[6]]; out = {}
    for o in range(sy[4], sy[4] + sy[5], 16):
        nm, val = struct.unpack_from('<II', d, o)
        name = d[st[4] + nm:d.index(b'\0', st[4] + nm)].decode()
        if name: out[name] = val
    return out


if __name__ == '__main__':
    b = build([(1304, 0, 1)])
    print('모듈 %d B, 끝 0x%08X' % (len(b), BASE + len(b)))

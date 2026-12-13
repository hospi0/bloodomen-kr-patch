# -*- coding: utf-8 -*-
"""SLUS_000.27 전체를 낱말(4 B)마다 역어셈해 work/exe.asm 으로 (못 푸는 낱말은 .word)"""
import os, capstone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = open(os.path.join(ROOT, 'work', 'disc0', 'SLUS_000.27'), 'rb').read()
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
with open(os.path.join(ROOT, 'work', 'exe.asm'), 'w') as f:
    for o in range(0x800, len(d), 4):
        a = 0x80010000 + o - 0x800; r = list(md.disasm(d[o:o + 4], a))
        f.write('%08x  %s\n' % (a, (r[0].mnemonic + ' ' + r[0].op_str) if r else '.word 0x%08x' % int.from_bytes(d[o:o+4], 'little')))

# -*- coding: utf-8 -*-
"""음성 자막 번역 TSV 내보내기(2026-12-13) — my files/tsv/bloodomen_voice_NNN.tsv (UTF-8, 18 KB 단위, 머리줄 포함)
열: 번호 · 위치(클립 이름·길이) · EN(받아쓰기 large-v3) · KO(이미 있는 번역)
  python tools/export_tsv.py"""
import os, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 18 * 1024


def rd(p): return [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, p), encoding='utf-8') if l.strip()]


def rows():
    ko = {r[0]: r[1] for r in rd('work/tr/ko_voice.tsv')}
    out = []
    for r in rd('work/voice/fag_asr.tsv'): out.append((r[0], float(r[1]), r[4]))
    for r in rd('work/voice/vag_asr.tsv'):
        if r[0].startswith('INV'): out.append((r[0], float(r[1]), r[4]))
    order = {'AV': 0, 'DES': 1, 'INV': 2}
    out.sort(key=lambda x: (order[''.join(c for c in x[0] if c.isalpha())], x[0]))
    return [(n, '%s (%.1f초)' % (n, d), en, ko.get(n, '')) for n, d, en in out]


def main():
    od = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(od, exist_ok=True)
    for f in glob.glob(os.path.join(od, 'bloodomen_voice_*.tsv')): os.remove(f)
    head = '번호\t위치\tEN\tKO\n'; cur = head; k = 0; files = []
    for i, (n, pos, en, ko) in enumerate(rows(), 1):
        line = '%05d\t%s\t%s\t%s\n' % (i, pos, en, ko)
        if len((cur + line).encode('utf-8')) > LIMIT:
            k += 1; files.append(cur); cur = head
        cur += line
    files.append(cur)
    for j, c in enumerate(files, 1):
        open(os.path.join(od, 'bloodomen_voice_%03d.tsv' % j), 'w', encoding='utf-8', newline='\n').write(c)
    print(len(files), '개 파일', sum(c.count('\n') - 1 for c in files), '줄 →', od)


if __name__ == '__main__':
    main()

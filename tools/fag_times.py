# -*- coding: utf-8 -*-
r"""음성 클립 문장별 시각(2026-12-13) — large-v3 낱말 시각으로 영어 문장(. ! ? 끝) 시작·끝 → work/voice/fag_times.json
쪽 시간을 글자 수 비율 대신 실제 말한 시각으로 맞추는 데 씀(tools/subpack.py).
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/fag_times.py"""
import os, sys, glob, json, re
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from fag_asr import load16
from faster_whisper import WhisperModel


def main():
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    out = os.path.join(ROOT, 'work', 'voice', 'fag_times.json')
    res = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
    files = sorted(glob.glob(os.path.join(ROOT, 'work', 'voice', 'fag', '*.wav'))) + sorted(glob.glob(os.path.join(ROOT, 'work', 'voice', 'vag', 'INV*.wav')))
    for p in files:
        n = os.path.basename(p)[:-4]
        if n in res: continue
        a = load16(p)
        seg, _ = wm.transcribe(a, language='en', beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
        words = [(w.word, w.start, w.end) for s in seg for w in (s.words or [])]
        sents = []; cur = []
        for w in words:
            cur.append(w)
            if re.search(r'[.!?]["\']?\s*$', w[0]):
                sents.append((''.join(x[0] for x in cur).strip(), cur[0][1], cur[-1][2])); cur = []
        if cur: sents.append((''.join(x[0] for x in cur).strip(), cur[0][1], cur[-1][2]))
        res[n] = {'dur': len(a) / 16000, 'sents': sents}
        json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
        print(n, len(sents))


if __name__ == '__main__':
    main()

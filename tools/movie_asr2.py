# -*- coding: utf-8 -*-
r"""동영상 받아쓰기 2차(2026-12-13) — VAD 끔·앞 문맥 안 씀(빠진 구간 메우기). work/movie/<이름>_vocals.npy 재사용 → work/movie/asr2.json"""
import os, sys, json
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
from faster_whisper import WhisperModel
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from movie_asr import PROMPT
wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
od = os.path.join(ROOT, 'work', 'movie'); out = os.path.join(od, 'asr2.json')
res = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
for n in sys.argv[1:]:
    v = np.load(os.path.join(od, n + '_vocals.npy'))
    t = np.arange(int(len(v) * 16000 / 44100)) * 44100 / 16000
    v16 = np.interp(t, np.arange(len(v)), v).astype(np.float32)
    seg, _ = wm.transcribe(v16, language='en', beam_size=5, initial_prompt=PROMPT, vad_filter=False, condition_on_previous_text=False, word_timestamps=True)
    res[n] = [[round(s.start, 2), round(s.end, 2), s.text.strip(), [[w.word, round(w.start, 2), round(w.end, 2)] for w in (s.words or [])]] for s in seg]
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('##', n)
    for s in res[n]: print('  %6.2f %6.2f %s' % (s[0], s[1], s[2]))

# -*- coding: utf-8 -*-
r"""동영상(STR) 소리 받아쓰기(2026-12-13) — ffmpeg psxstr → 44.1 kHz 스테레오 → demucs htdemucs 목소리 → large-v3(구간·낱말 시각)
  → work/movie/asr.json {이름: [[시작, 끝, 영문], …]}
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/movie_asr.py [이름…]"""
import os, sys, glob, json, subprocess
import numpy as np, torch
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FF = r'C:/claude/utils/ps1/ffmpeg.exe'
from demucs.pretrained import get_model
from demucs.apply import apply_model
from faster_whisper import WhisperModel
PROMPT = ('Blood Omen: Legacy of Kain. Kain, Nosgoth, Pillars, Circle of Nine, Ariel, Mortanius, Nupraptor, Malek, Bane, DeJoule, '
          'Azimuth, Anarcrothe, Moebius, Vorador, Elzevir, Sarafan, Nemesis, William the Just, King Ottmar, Willendorf, Avernus, Coorhagen.')


def pcm(path, rate, ch):
    p = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', path, '-map', '0:a', '-ac', str(ch), '-ar', str(rate),
                        '-f', 's16le', '-'], stdout=subprocess.PIPE)
    return np.frombuffer(p.stdout, '<i2').astype(np.float32) / 32768


def main(names):
    dm = get_model('htdemucs'); dm.eval()
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    od = os.path.join(ROOT, 'work', 'movie'); os.makedirs(od, exist_ok=True)
    out = os.path.join(od, 'asr.json'); res = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
    files = sorted(glob.glob(os.path.join(ROOT, 'work', 'str', '*.STR')))
    for p in files:
        n = os.path.basename(p)[:-4]
        if (names and n not in names) or n in res: continue
        st = pcm(p, 44100, 2).reshape(-1, 2).T
        x = torch.from_numpy(st.copy())[None]
        with torch.no_grad(): s = apply_model(dm, x, device='cpu', progress=False)[0]
        v = s[dm.sources.index('vocals')].mean(0).numpy()
        np.save(os.path.join(od, n + '_vocals.npy'), v.astype(np.float32))
        t = np.arange(int(len(v) * 16000 / 44100)) * 44100 / 16000
        v16 = np.interp(t, np.arange(len(v)), v).astype(np.float32)
        seg, _ = wm.transcribe(v16, language='en', beam_size=5, initial_prompt=PROMPT, vad_filter=True, word_timestamps=True)
        res[n] = [[round(sg.start, 2), round(sg.end, 2), sg.text.strip(), [[w.word, round(w.start, 2), round(w.end, 2)] for w in (sg.words or [])]] for sg in seg]
        json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
        print(n, len(res[n]), ' / '.join(r[2] for r in res[n])[:150])


if __name__ == '__main__':
    main(sys.argv[1:])

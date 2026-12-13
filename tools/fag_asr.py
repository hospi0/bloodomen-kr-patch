# -*- coding: utf-8 -*-
r"""음성 FAG 412개 받아쓰기(2026-12-13) — work/voice/fag/*.wav(11,025 Hz) → 16 kHz → demucs htdemucs 목소리 → large-v3(고유명사 프롬프트·VAD)
  → work/voice/fag_asr.tsv (이름  초  vrms  rrms  영문)
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/fag_asr.py [fag|vag]"""
import os, sys, glob, wave
import numpy as np, torch
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from demucs.pretrained import get_model
from demucs.apply import apply_model
from faster_whisper import WhisperModel
PROMPT = ('Blood Omen: Legacy of Kain. Kain, Nosgoth, Pillars of Nosgoth, Circle of Nine, Ariel, Mortanius, Nupraptor, Malek, '
          'Bane, DeJoule, Azimuth, Anarcrothe, Moebius, Vorador, Elzevir, Lord Vorador, Sarafan, Vasserbunde, Ward, '
          'Dark Eden, Coorhagen, Avernus, Nachtholm, Steinchencroe, Uschtenheim, Willendorf, Ostmark, King Ottmar, '
          'William the Just, Nemesis, Legion, Soul Reaver, Flay, Implode, Energy Bolt, Heart of Darkness, Ironarmor.')


def load16(p):
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
    t = np.arange(int(len(a) * 16000 / 11025)) * 11025 / 16000
    return np.interp(t, np.arange(len(a)), a).astype(np.float32)


def main():
    dm = get_model('htdemucs'); dm.eval()
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    sub = sys.argv[1] if len(sys.argv) > 1 else 'fag'   # fag | vag
    out = os.path.join(ROOT, 'work', 'voice', sub + '_asr.tsv'); done = set()
    if os.path.exists(out): done = {l.split('\t')[0] for l in open(out, encoding='utf-8')}
    f = open(out, 'a', encoding='utf-8')
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'voice', sub, '*.wav'))):
        n = os.path.basename(p)[:-4]
        if n in done: continue
        a = load16(p)
        # demucs 는 44.1 kHz 스테레오 — 16k→44.1k 보간
        t = np.arange(int(len(a) * 44100 / 16000)) * 16000 / 44100
        x = torch.from_numpy(np.interp(t, np.arange(len(a)), a).astype(np.float32))[None].repeat(2, 1)[None]
        with torch.no_grad(): s = apply_model(dm, x, device='cpu', progress=False)[0]
        v = s[dm.sources.index('vocals')].mean(0).cpu().numpy()
        t = np.arange(int(len(v) * 16000 / 44100)) * 44100 / 16000
        v16 = np.interp(t, np.arange(len(v)), v).astype(np.float32)
        seg, info = wm.transcribe(v16, language='en', beam_size=5, initial_prompt=PROMPT, vad_filter=True)
        txt = ' '.join(s.text.strip() for s in seg)
        f.write('%s\t%.1f\t%.4f\t%.4f\t%s\n' % (n, len(a) / 16000, float(np.sqrt((v16 ** 2).mean())), float(np.sqrt((a ** 2).mean())), txt)); f.flush()
        print(n, txt[:80])


if __name__ == '__main__':
    main()

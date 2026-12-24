"""Soft sound cues. The peak of every sound is found in the file, so the loudest moment lands on the picture.
    from cues import Cues
    C = Cues('sfx/'); C.swell('whoosh', 6.5, -14); C.hit('boom', 6.8, -11); C.tap('stamp', 6.8, -13); C.save('mix.json', dur=57.6, vo='voice.wav', music=[...], duck=[...])
Everything has a fade in and a low-pass. What irritates is the first 10 ms and the hiss, not the loudness."""
import json, os, subprocess, numpy as np
def load(f): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32)
class Cues:
    def __init__(s, sfxdir='sfx/'): s.dir, s.c, s.pk = sfxdir, [], {}
    def peak(s, f):
        if f not in s.pk: x = load(os.path.join(s.dir, f+'.mp3')); e = np.convolve(x**2, np.ones(160)/160, 'same'); s.pk[f] = round(float(np.argmax(e))/8000, 3)
        return s.pk[f]
    def add(s, f, t, gain, rate=1., **k): s.c.append(dict(dict(f=f, t=t, gain=gain, rate=rate), **({} if 'src_in' in k else {'src_peak': s.peak(f)/rate}), **k)); return s
    def swell(s, f, t, gain=-15, pan=0, rate=.85): """a big camera move. t = the middle of the move, where it is fastest"""; return s.add(f, t, gain, rate, pre=.8, dur=1.7, fade_in=.6, fade_out=.75, lp=2600, pan=pan)
    def air(s, f, t, gain=-18, pan=0, rate=.75): """a small move or something passing the lens"""; return s.add(f, t, gain, rate, pre=.45, dur=1.2, fade_in=.3, fade_out=.55, lp=3400, pan=pan)
    def hit(s, f, t, gain=-10, rate=1.): """low boom under a big word. At most one every 3 s"""; return s.add(f, t, gain, rate, pre=.16/rate, dur=3.2, fade_in=.03, fade_out=1.6, lp=1800)
    def tap(s, f, t, gain=-15, pan=0, rate=.9): """stamp, page, click"""; return s.add(f, t, gain, rate, pre=.03, dur=.3, fade_in=.006, fade_out=.15, lp=3200, pan=pan)
    def bed(s, f, t, dur, gain=-22, src=0., pan=0): """fire, wind, birds, room"""; return s.add(f, t, gain, src_in=src, dur=dur, fade_in=min(1.2, dur/4), fade_out=min(1.2, dur/4), lp=5000, pan=pan)
    def save(s, out, dur, vo, music=(), duck=None): json.dump(dict(dur=dur, vo=dict(f=vo, t=0, gain=0), sfxdir=s.dir, sfx=s.c, music=list(music), duck=duck or [[0, 11], [dur, 11]]), open(out, 'w'), indent=0); p, b = density(s.c, dur); print(f'{len(s.c)} cues, {p:.0f} a minute, busiest second {b}')
def density(c, dur): t = [x['t'] for x in c]; return len(t)/dur*60, max([sum(1 for q in t if a <= q < a+1) for a in t] or [0])
def attack(f):
    """how hard the hardest sounds start: mean of the 5 steepest rises in 10 ms, in dB, only where the sound ends up loud"""
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32); d = 20*np.log10(np.sqrt((x[:len(x)//480*480].reshape(-1, 480)**2).mean(1))+1e-6); p = d.max(); r = np.where(d[1:] > p-20, d[1:]-np.maximum(d[:-1], p-40), 0); return round(float(np.sort(r)[-5:].mean()), 1)

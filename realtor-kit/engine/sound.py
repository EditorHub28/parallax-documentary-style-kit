#!/usr/bin/env python3
"""sound.py <project_dir> [--edit edit.json] : voice + effects + music from cues.json (written by render.py) -> audio/{vo,sfx,music,master}.wav
sounds.json in the project names your own files. For each one it holds where the PEAK of the sound is, so that the peak and not the start of the file lands on the picture.
 {"whip": [{"f":"sfx/whip.mp3","peak":0.38,"dur":0.9,"gain":-9}, ...], "type": [...], ...}   several files per kind are used in turn, with a small change of pitch
Kinds: type, hit, whip, flash, shutter, pop, sub, whoosh, riser, bed, move, flick, link_<kind>. A kind can also be named for one shot: "link_portal@kitchen".
A variant can be a stack of layers that share one hit:  {"stack": [{"f", "peak", "at", "gain", "pan": "move", "fit": 1.0, "len": .8}, {"use": "sub", "gain": -4}], "dip": 3, "back": .5}
 at = seconds after the picture hit, pan "move" = goes the way the camera goes, fit = stretched so that len seconds of it last fit x the camera move, dip = dB the music gives way.
"_all": {...} holds what every layer shares, for example {"norm": "phone"}."""
import sys, os, json, subprocess, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); MIX = os.path.join(HERE, '../../kit/engine/mix.py'); SR = 48000
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proj'); ap.add_argument('--edit', default='edit.json'); ap.add_argument('--no-music', action='store_true', help='voice and effects only, for a song you add inside the app'); g = ap.parse_args(); p = g.proj.rstrip('/'); from render import Render; R = Render(p, g.edit, .1); B = json.load(open(p + '/sounds.json')); C = R.cues(); A = p + ('/audio_nomusic' if g.no_music else '/audio'); os.makedirs(A, exist_ok=True)
    # voice: the kept parts of the clip, with 8 ms fades on every join so there is no click
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', R.E.get('voice_file') and R.path(R.E['voice_file']) or R.P['video'], '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32); v = []
    for a, b in R.voice: s = x[int(a*SR):int(b*SR)].copy(); n = int(.008*SR); s[:n] *= np.linspace(0, 1, n); s[-n:] *= np.linspace(1, 0, n); v.append(s)
    v = np.concatenate(v); cut = R.E.get('voice_end')
    if cut: k = int(R.T(cut)*SR); n = int(.06*SR); v = v[:k+n].copy(); v[k:k+n] *= np.linspace(1, 0, n)[:len(v)-k]
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', A + '/voice_in.wav'], input=v.astype(np.float32).tobytes(), check=True)
    out, n, last, dips, gone = [], {}, {}, [], set(); base = B.get('_all', {})
    def put(kind, t, dg=0, dur=None, pan=None, id=None, skip=()):
        k = f'{kind}@{id}' if f'{kind}@{id}' in B else kind
        if k not in B or k in skip: return
        L = B[k]; i = n.get(k, 0); n[k] = i+1; v = L[i % len(L)]
        for s in v['stack'] if 'stack' in v else [v]:
            if 'use' in s: put(s['use'], t + s.get('at', 0), dg + s.get('gain', 0), dur, pan, id, skip + (k,)); continue
            s = dict(base, **s); f = s['f']
            if not os.path.exists(R.path(f)): gone.add(f); continue
            f = f[:-4] if f.endswith('.mp3') else f; r = s.get('rate', 1)*([1, .94, 1.06, .97][i % 4] if s.get('vary', True) else 1); q = 1
            if dur and s.get('fit'): q = min(1.7, max(.6, s.get('len', s.get('dur', 1.2))/(dur*s['fit'])))        # the whoosh lasts as long as the move
            z = r*q; p = s.get('pan', 0); p = (pan if pan is not None else 0) if p == 'move' else p
            out.append(dict(f=f, t=t + s.get('at', 0), src_peak=s['peak']/z, pre=min(s.get('pre', .5), s['peak'])/z, dur=s.get('dur', 1.2)/z, gain=s.get('gain', -10)+dg, fade_out=s.get('fade_out', .25), fade_in=s.get('fade_in', .01), rate=r, tempo=q, pan=p, id=f'{k}@{id}' if id else k, **{x: s[x] for x in ('hp', 'lp', 'norm') if x in s}))
        if v.get('dip'): dips.append([t, v['dip'], v.get('back', .5)])
    for c in C:
        k, t = c['k'], c['t']
        if t - last.get(k, -9) < .12: continue            # two of the same within four frames sound like a mistake
        last[k] = t; a = dict(dur=c.get('dur'), pan=c.get('pan'), id=c.get('id'))
        if k == 'type': put('type', t); c.get('big') and put('hit', t + 1/30)
        elif k == 'flash': put('flash', t); put('hit', t, 2)
        else: put(k, t, **a)
    if not C and not R.E.get('sfx'): print('no cues in this edit')
    for c in R.E.get('sfx', []): put(c['k'], R.T(c['at']), c.get('gain', 0), c.get('dur'), c.get('pan'), c.get('id'))
    M = R.E.get('music', {}); mus = []
    if 'f' in M and not g.no_music:    # the drop inside the song is laid exactly on the drop in the edit
        s0 = M['song_drop'] - R.drop; t0 = R.T(M.get('in', 0)); src = s0 + t0
        if src < 0: t0 -= src; src = 0
        d = R.drop
        if t0 < d - .1: mus.append(dict(f=R.path(M['f']), t=t0, src=src, dur=d-t0, gain=M.get('gain', 0)+M.get('pre_gain', 0), fade_in=M.get('fade_in', 1.2), fade_out=.01))
        mus.append(dict(f=R.path(M['f']), t=d, src=M['song_drop'], dur=R.end-d, gain=M.get('gain', 0), fade_in=.003, fade_out=M.get('fade_out', 1.6)))
    J = dict(dur=R.end, vo=dict(f=A + '/voice_in.wav', t=0, gain=0), sfxdir=p + '/', sfx=out, music=mus, duck=[[0, M.get('duck', 9)], [R.end, M.get('duck', 9)]], dips=dips, sfx_duck=M.get('sfx_duck', 0)); json.dump(J, open(A + '/mix.json', 'w'), indent=0); gone and print('not found, left out:', ', '.join(sorted(gone))); print(len(out), 'effects |', ' '.join(f"{k}:{v}" for k, v in n.items())); subprocess.run([sys.executable, MIX, A + '/mix.json', A], check=True)
if __name__ == '__main__': main()

#!/usr/bin/env python3
"""check.py <project_dir> [final.mp4] : measures what a tired eye misses. Prints PASS or the list of faults.
Edit: every title long enough, inside the frame, not hidden by the head, readable on its background; captions readable; whips change direction; first title early enough.
Video: size, frame rate, length of picture and sound, loudness, true peak, frozen or empty stretches. Sound: voice against the rest while somebody speaks."""
import sys, os, re, json, subprocess, argparse, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from render import Render, Ctx, FPS
W, H = 1080, 1920
def run(*a): return subprocess.run(a, capture_output=True, text=True)
def pcm(f): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proj'); ap.add_argument('video', nargs='?'); ap.add_argument('--edit', default='edit.json'); g = ap.parse_args(); R = Render(g.proj, g.edit, .25); bad, note = [], []; k = R.k
    T = [l for l in R.layers if l.d['type'] == 'text' and not l.d.get('cap')]; name = lambda l: ' '.join(x['t'] for x in l.d['lines'])
    if not T or min(l.t0 for l in T) > 1.3: bad.append(f"first title at {min([l.t0 for l in T] or [99]):.2f} s, want it before 1.3 s")
    for l in T:
        q = R.shot(max(l.t0, 0) + 1e-4); t1 = min(l.t1, q['t1']); t = min(max(l.t0, t1 - .12), t1 - 1/FPS); n = name(l)
        if t1 - l.t0 < .6: bad.append(f'"{n}" is on screen for {t1-l.t0:.2f} s only')
        f = R.src_frame(q, t); C = lambda tt, q=q: R.cam(q, tt); R.K = np.diag([k, k, 1.]); c = Ctx(); c.w, c.h, c.k = R.w, R.h, k; c.shutter = .7; c.anchor = R.anchor_fn(q, C); c.k_off = lambda x, y: np.array([[1, 0, x*k], [0, 1, y*k], [0, 0, 1.]]); A = np.zeros((R.h, R.w), np.float32); D = A.copy()
        keep = R.layers; R.layers = [x for x in keep if x is not l]; bg = R.compose(t); R.layers = keep; full = R.compose(t)
        for p in l.paints(t, c): x0, y0, x1, y1 = p.box; A[y0:y1, x0:x1] = np.maximum(A[y0:y1, x0:x1], p.a)
        ys, xs = np.nonzero(A > .4)
        if len(xs) < 10: bad.append(f'"{n}" at {t:.2f} s: nothing is drawn'); continue
        L, Rr, Tt, B = xs.min()/k, xs.max()/k, ys.min()/k, ys.max()/k; seen = np.abs(full-bg).max(2); core = A > .85; vis = float((seen[core] > .12).mean()) if core.any() else 0
        if L < 30 or Rr > W-30 or Tt < 60 or B > H-60: bad.append(f'"{n}" at {t:.2f} s touches the edge: x {L:.0f} to {Rr:.0f}, y {Tt:.0f} to {B:.0f}')
        elif Tt < 200 or B > H-330: note.append(f'"{n}" at {t:.2f} s sits where the app puts its own buttons (y {Tt:.0f} to {B:.0f})')
        if vis < .6: bad.append(f'"{n}" at {t:.2f} s: only {100*vis:.0f} % of the letters can be seen (hidden, or white Difference on mid grey)')
        elif vis < .75: note.append(f'"{n}" at {t:.2f} s: {100*vis:.0f} % of the letters can be seen')
    for a, b in zip(R.shots, R.shots[1:]):
        if a.get('trans', '').startswith('whip') and a.get('trans') == b.get('trans'): note.append(f"two times {a['trans']} in a row at {a['t0']:.2f} and {b['t0']:.2f} s")
        if b['t0'] - a['t0'] < .4: note.append(f"shot at {a['t0']:.2f} s lasts {b['t0']-a['t0']:.2f} s")
    caps = [l for l in R.layers if l.d.get('cap')]
    for l in caps:
        n = name(l)
        if l.t1 - l.t0 < .09: note.append(f'caption "{n}" lasts {l.t1-l.t0:.2f} s')
    V, S, M = [g.proj.rstrip('/') + f'/audio/{x}.wav' for x in ('vo', 'sfx', 'music')]
    if os.path.exists(V):
        v, s, m = pcm(V), pcm(S), pcm(M); n = min(map(len, (v, s, m))); low = []; db = lambda x: 20*np.log10(np.sqrt((x**2).mean()) + 1e-6)
        for w in R.ow:
            a, b = int(w['s']*8000), int(max(w['e'], w['s']+.12)*8000)
            if b < n: r = db(v[a:b]) - db(m[a:b]); (r < 10) and low.append((r, f"{w['w']} {r:.0f}"))
        if low: (bad if min(low)[0] < 8 else note).append('music less than 10 dB under the voice at: ' + ', '.join(x[1] for x in low))
    if g.video:
        J = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-of', 'json', g.video).stdout)['streams']; vs = next(x for x in J if x['codec_type'] == 'video'); au = [x for x in J if x['codec_type'] == 'audio']; e = run('ffmpeg', '-hide_banner', '-nostats', '-i', g.video, '-vf', 'scale=270:-2,freezedetect=n=0.0015:d=0.6,blackdetect=d=0.1:pix_th=0.05', '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr
        if (vs['width'], vs['height']) != (W, H): bad.append(f"size is {vs['width']}x{vs['height']}")
        if abs(float(vs['duration']) - R.end) > .1: bad.append(f"picture is {vs['duration']} s, the edit is {R.end:.2f} s")
        if not au: bad.append('no sound in the file')
        else:
            if abs(float(au[0]['duration']) - float(vs['duration'])) > .1: bad.append(f"sound {au[0]['duration']} s, picture {vs['duration']} s")
            I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); P = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', e)[-1]); print(f"{vs['width']}x{vs['height']} {vs['avg_frame_rate']} fps, {float(vs['duration']):.2f} s, {I} LUFS, true peak {P} dB")
            if not -15.5 < I < -12.5: bad.append(f'loudness {I} LUFS, want -14')
            if P > -.9: bad.append(f'true peak {P} dB, want under -1')
        for m in re.findall(r'freeze_start: ([\d.]+)', e): (float(m) < R.end - 2.5) and bad.append(f'picture is frozen from {m} s')
        for m in re.findall(r'black_start:([\d.]+)', e): bad.append(f'black at {m} s')
    digits = sorted({x for l in T for x in re.findall(r'\S*\d\S*(?: \w+)?', name(l))}); print(f"{len(R.shots)} shots, {len(T)} titles, {len(caps)} captions, {R.end:.2f} s"); digits and print('numbers on screen, compare each with the source:', ' | '.join(digits))
    for x in note: print('look at:', x)
    for x in bad: print('FAULT:', x)
    print('FAIL' if bad else 'PASS'); sys.exit(bool(bad))
if __name__ == '__main__': main()

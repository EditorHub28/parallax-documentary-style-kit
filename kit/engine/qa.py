#!/usr/bin/env python3
"""qa.py video.mp4 [sheet.jpg] [--box x,y,w,h] [--scene scene.py] [--mix mix.json] [--sfx stems/sfx.wav] : measures camera motion, smoothness, holds, black/flat frames, sound density and loudness, next to the numbers measured on the reference reels.
Ends in PASS or FAIL. Limits: JERK, SFX and START below, with the videos they were measured on."""
import sys, subprocess, json, numpy as np, cv2, concurrent.futures as cf
REF = dict(speed=(2.5, 6.5), zoom=(1.5, 4.), frozen=(0, 27), lufs=(-15, -13.5), peak=(-9, -1.), hold=(0, 3.5))
JERK = 15.          # change of picture speed per frame, 95th percentile. Reference one-take reel 6.9, an ad that felt smooth 8.9, an ad that felt jerky 42.6
SFX = (70, 6)       # cues a minute, cues in the busiest second. Felt calm: 59 and 5. Irritated: 106 and 14
START = 19.         # dB the hardest effects rise in 10 ms (sfx stem). Felt soft: 15.8. Irritated: 23.7
def seg(a):
    cv2.setNumThreads(1); path, f0, f1, step, box = a; c = cv2.VideoCapture(path); c.set(cv2.CAP_PROP_POS_FRAMES, f0); prev = None; R = []
    for i in range(f0, f1):
        ok, f = c.read()
        if not ok: break
        if (i-f0) % step: continue
        if box: x, y, w, h = box; f = f[y:y+h, x:x+w]
        g = cv2.cvtColor(cv2.resize(f, (320, int(320*f.shape[0]/f.shape[1])), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if prev is not None:
            p = cv2.goodFeaturesToTrack(prev, 200, .01, 6); dx = dy = 0.; s = 1.; n = 0
            if p is not None:
                q, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, p, None); k = st.ravel() == 1; n = int(k.sum())
                if n > 8:
                    M, _ = cv2.estimateAffinePartial2D(p[k], q[k])
                    if M is not None: cx, cy = 160, g.shape[0]/2; s = float(np.hypot(M[0, 0], M[1, 0])); dx = float(M[0, 0]*cx+M[0, 1]*cy+M[0, 2]-cx); dy = float(M[1, 0]*cx+M[1, 1]*cy+M[1, 2]-cy)
            R.append((i, dx/320, dy/320, s-1, float(np.abs(g.astype(int)-prev).mean()), float(g.mean()), float(g.std()), float((g < 14).mean())))
        prev = g
    return R
def measure(path, box=None, jobs=4):
    c = cv2.VideoCapture(path); fps = c.get(5); N = int(c.get(7)); step = max(1, round(fps/30)); ef = fps/step; e = [int(round(v/step))*step for v in np.linspace(0, N, jobs+1)]
    with cf.ProcessPoolExecutor(jobs) as ex: r = np.array(sum(ex.map(seg, [(path, e[k], min(N, e[k+1]+(1 if k < jobs-1 else 0)), step, box) for k in range(jobs)]), []))
    t = r[:, 0]/fps; sp = np.hypot(r[:, 1], r[:, 2])*100*ef; z = np.abs(r[:, 3])*100*ef; still = (sp < .3) & (z < .3); mv = np.convolve(r[:, 4], np.ones(5)/5, 'same'); run = best = 0; at = 0
    for k in range(len(r)):
        run = run+1 if mv[k] < .35 else 0
        if run > best: best = run; at = t[k]
    ev = []; on = None
    for k in range(len(r)):
        if sp[k] > 40 and on is None: on = t[k]
        if sp[k] <= 40 and on is not None: ev.append((round(float(on), 2), round(float(t[k]-on), 2))); on = None
    x = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; g = (lambda k: float(x.split('Summary:')[1].split(k)[1].split()[0])) if 'Summary:' in x else (lambda k: None)
    dark = []; d0 = None
    for k in range(len(r)+1):
        b = k < len(r) and r[k, 7] > .55
        if b and d0 is None: d0 = k
        if not b and d0 is not None: dark.append((round(float(t[d0]), 2), round((k-d0)/ef, 2), f'{100*r[d0:k, 7].max():.0f}%')); d0 = None
    return dict(dur=round(N/fps, 2), fps=round(fps, 2), speed=round(float(np.median(sp)), 2), zoom=round(float(np.median(z)), 2), frozen=round(100*float(still.mean()), 1), hold=round(best/ef, 2), hold_at=round(float(at), 1), whips=ev, dark=dark, flat=[round(float(v), 2) for v in t[(r[:, 6] < 5)]], lufs=g('I:'), peak=g('Peak:'))
def lum(c): c = np.asarray(c, float)/255; c = np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4); return c @ np.array([.2126, .7152, .0722])
def captions(path, scene):
    """contrast of every small on-screen word against what is really behind it in the finished video. Under 3:1, or over a third of the area too close to the ink, is not readable on a phone."""
    import importlib.util, os; from PIL import ImageFont; here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); s = importlib.util.spec_from_file_location('scene', scene); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); D = m.build(); c = cv2.VideoCapture(path); fps = c.get(5); H = c.get(4)/1920; bad = []
    W = [L for L in D['overlay'] if L.get('type') == 'text' and 'in' in L and 40 <= L['size'] <= 90]
    for L in W:
        t = min(max(L['in']+.22, (L['in']+L['out'])/2), L['out']-.1); c.set(cv2.CAP_PROP_POS_FRAMES, int(t*fps)); ok, f = c.read()
        if not ok: continue
        w = ImageFont.truetype(L['font'], int(L['size'])).getlength(L['text']); x, y = L['pos'][0], L['pos'][1]; a = [int(v*H) for v in (y-L['size']*.55, y+L['size']*.55, x-w/2-8, x+w/2+8)]; b = f[max(0, a[0]):a[1], max(0, a[2]):a[3], ::-1].reshape(-1, 3).astype(float)
        if not len(b): continue
        ink = np.array(L.get('color', [255, 255, 255]), float); far = b[np.abs(b-ink).sum(1) > 150]; share = 1-len(far)/len(b); li = lum(ink); lb = lum(far) if len(far) else np.array([li]); con = lambda v: (max(li, v)+.05)/(min(li, v)+.05); k = con(float(np.median(lb))); near = np.mean([con(v) < 2 for v in lb[::7]])
        if k < 3 or near > .34 or share > .7: bad.append((round(t, 2), L['text'], f'{k:.1f}:1', f'{100*near:.0f}% too close'))
    u = m.unconnected(D['scenes']) if hasattr(m, 'unconnected') else []; return bad, u, len(W)
if __name__ == '__main__':
    a = sys.argv[1:]; box = scene = mix = stem = None; fail = []
    if '--mix' in a: i = a.index('--mix'); mix = a[i+1]; del a[i:i+2]
    if '--sfx' in a: i = a.index('--sfx'); stem = a[i+1]; del a[i:i+2]
    if '--scene' in a: i = a.index('--scene'); scene = a[i+1]; del a[i:i+2]
    if '--box' in a: i = a.index('--box'); box = tuple(map(int, a[i+1].split(','))); del a[i:i+2]
    m = measure(a[0], box)
    for k, v in m.items(): print(f"{k:8} {v}" + ('' if k not in REF or v is None else f"   {'ok ' if REF[k][0] <= v <= REF[k][1] else 'OUT'} target {REF[k]}"))
    import smooth, cues; st, sv, sf = smooth.curve(a[0], box); ac = np.abs(np.diff(np.convolve(sv, np.ones(3)/3, 'same'))); jk = float(np.percentile(ac, 95)); mv = smooth.moves(st, sv, sf)
    print(f"smooth   {jk:.1f}   {'ok ' if jk <= JERK else 'OUT'} target under {JERK:.0f} | {len(mv)} big moves" + (f", half of them longer than {np.median([x[1] for x in mv]):.2f} s, speeding up in {np.median([x[3] for x in mv]):.2f} s" if mv else ''))
    if jk > JERK: at = [round(float(st[k+1]), 1) for k in np.argsort(-ac)]; fail.append(f'the picture jolts ({jk:.1f}, limit {JERK:.0f}). Worst near {sorted(dict.fromkeys(at[:40]))[:12]} s')
    if mix:
        M = json.load(open(mix)); p, b = cues.density(M['sfx'], M['dur']); print(f'sfx      {len(M["sfx"])} cues, {p:.0f} a minute, busiest second {b}')
        if p > SFX[0] or b > SFX[1]: fail.append(f'too many sound effects: {p:.0f} a minute (limit {SFX[0]}), {b} in one second (limit {SFX[1]})')
    if stem:
        k = cues.attack(stem); print(f'starts   {k} dB in 10 ms')
        if k > START: fail.append(f'sound effects start too hard: {k} dB in 10 ms (limit {START:.0f}). Add fade_in and lp')
    if m['dark']: fail.append(f"black on screen (start, seconds, worst): {m['dark']}")
    if scene:
        bad, u, n = captions(a[0], scene); print(f'captions {n} words checked, {len(bad)} hard to read')
        if bad: fail.append('captions hard to read: ' + '; '.join(map(str, bad)))
        if u: fail.append(f'cuts without a connection: {u}')
    print('\nFAIL\n  ' + '\n  '.join(fail) if fail else '\nPASS')
    if len(a) > 1:
        n = int(np.ceil(m['dur']/1.)); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', a[0], '-vf', f'fps=1,scale=216:-2,tile=10x{int(np.ceil(n/10))}', '-frames:v', '1', '-q:v', '3', a[1]])
    sys.exit(1 if fail else 0)

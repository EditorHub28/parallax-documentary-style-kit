#!/usr/bin/env python3
"""qa.py video.mp4 [sheet.jpg] [--box x,y,w,h] : measures camera motion, holds, whips, black/flat frames and loudness, next to the numbers measured on the reference reels."""
import sys, subprocess, json, numpy as np, cv2, concurrent.futures as cf
REF = dict(speed=(2.5, 6.5), zoom=(1.5, 4.), frozen=(0, 27), lufs=(-15, -13.5), peak=(-9, -1.), hold=(0, 3.5))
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
            R.append((i, dx/320, dy/320, s-1, float(np.abs(g.astype(int)-prev).mean()), float(g.mean()), float(g.std())))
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
    return dict(dur=round(N/fps, 2), fps=round(fps, 2), speed=round(float(np.median(sp)), 2), zoom=round(float(np.median(z)), 2), frozen=round(100*float(still.mean()), 1), hold=round(best/ef, 2), hold_at=round(float(at), 1), whips=ev, black=[round(float(v), 2) for v in t[(r[:, 5] < 6)]], flat=[round(float(v), 2) for v in t[(r[:, 6] < 5)]], lufs=g('I:'), peak=g('Peak:'))
if __name__ == '__main__':
    a = sys.argv[1:]; box = None
    if '--box' in a: i = a.index('--box'); box = tuple(map(int, a[i+1].split(','))); del a[i:i+2]
    m = measure(a[0], box)
    for k, v in m.items(): print(f"{k:8} {v}" + ('' if k not in REF or v is None else f"   {'ok ' if REF[k][0] <= v <= REF[k][1] else 'OUT'} target {REF[k]}"))
    if len(a) > 1:
        n = int(np.ceil(m['dur']/1.)); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', a[0], '-vf', f'fps=1,scale=216:-2,tile=10x{int(np.ceil(n/10))}', '-frames:v', '1', '-q:v', '3', a[1]])

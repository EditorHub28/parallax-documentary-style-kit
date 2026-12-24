#!/usr/bin/env python3
"""smooth.py video.mp4 [x,y,w,h] : speed curve of the picture from dense optical flow. Prints how fast the moves are, how long they take to speed up, and how hard they jerk."""
import sys, numpy as np, cv2, concurrent.futures as cf
def seg(a):
    cv2.setNumThreads(1); p, f0, f1, box = a; c = cv2.VideoCapture(p); c.set(1, max(0, f0-1)); d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST); prev = None; R = []
    for i in range(max(0, f0-1), f1):
        ok, f = c.read()
        if not ok: break
        if box: x, y, w, h = box; f = f[y:y+h, x:x+w]
        g = cv2.cvtColor(cv2.resize(f, (256, int(256*f.shape[0]/f.shape[1])), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if prev is not None: m = d.calc(prev, g, None); R.append((i, float(np.median(np.hypot(m[..., 0], m[..., 1])))/256*100))
        prev = g
    return R
def curve(p, box=None, jobs=4):
    c = cv2.VideoCapture(p); fps = c.get(5); N = int(c.get(7)); e = np.linspace(0, N, jobs+1).astype(int)
    with cf.ProcessPoolExecutor(jobs) as x: r = np.array(sum(x.map(seg, [(p, e[k], e[k+1], box) for k in range(jobs)]), []))
    return r[:, 0]/fps, r[:, 1]*fps, fps
def moves(t, v, fps, hi=12):
    """a move = the picture faster than hi % of its width per second. rise = time from 20 % to 100 % of the peak"""
    s = np.convolve(v, np.ones(3)/3, 'same'); out = []; k = 0
    while k < len(s):
        if s[k] > hi:
            j = k
            while j+1 < len(s) and s[j+1] > hi*.6: j += 1
            p = k+int(np.argmax(s[k:j+1])); a = p
            while a > 0 and s[a] > .2*s[p]: a -= 1
            b = p
            while b < len(s)-1 and s[b] > .2*s[p]: b += 1
            if b-a >= 3: out.append((round(float(t[a]), 2), round((b-a)/fps, 2), round(float(s[p])), round((p-a)/fps, 2)))
            k = max(j, b)+1
        else: k += 1
    return out
if __name__ == '__main__':
    box = tuple(map(int, sys.argv[2].split(','))) if len(sys.argv) > 2 else None; t, v, fps = curve(sys.argv[1], box); m = moves(t, v, fps); ac = np.abs(np.diff(np.convolve(v, np.ones(3)/3, 'same')))
    print(f"length {len(v)/fps:.1f} s | median speed {np.median(v):.1f} %/s | 95th {np.percentile(v, 95):.0f} | max {v.max():.0f} | standing still {100*np.mean(v < .8):.0f} % of the time | faster than 40 %/s {100*np.mean(v > 40):.0f} %")
    print(f"jerk (change of speed per frame): 95th {np.percentile(ac, 95):.1f}, max {ac.max():.0f} | moves {len(m)}, one every {len(v)/fps/max(1, len(m)):.1f} s | median move {np.median([x[1] for x in m]):.2f} s, speeds up in {np.median([x[3] for x in m]):.2f} s, peak {np.median([x[2] for x in m]):.0f} %/s")
    print('start, length, peak, rise:', m)

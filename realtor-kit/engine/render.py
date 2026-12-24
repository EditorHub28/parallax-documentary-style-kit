#!/usr/bin/env python3
"""render.py <project_dir> <out.mp4|sheet.jpg> [--edit edit.json] [--stills 0,1.2,...|--cuts|--every .5] [--scale .5] [--from s --to s] [--jobs 4]
Reads prep.json + words.json (from prep.py) and edit.json, draws every frame, writes a silent video and cues.json for sound.py.

Order inside one frame: footage -> grade -> background blur -> things behind the person -> person -> things in front -> camera whip and flash.
A time in edit.json is a number (seconds in the finished video) or a word of the speech: "privacy", "privacy#2" (second time it is said), "area+4f", "peek.end-2f", "drop", "drop+3b" (3 beats after the music drop)."""
import sys, os, json, re, math, argparse, subprocess, functools, concurrent.futures as cf
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
from fx import W, H, FPS, ease, clamp
from link import Link
cv2.setNumThreads(1)

class Ctx: pass
class Render:
    def __init__(s, proj, edit='edit.json', scale=1.):
        s.lut = None; s.p = proj.rstrip('/'); E = open(os.path.join(s.p, edit)).read(); [E := E.replace('$'+k, str(v)) for k, v in json.loads(E).get('vars', {}).items()]; s.E = json.loads(E); s.P = json.load(open(s.p + '/prep.json')); s.words = json.load(open(s.p + '/words.json')); s.k = scale; s.w, s.h = int(round(W*scale/2))*2, int(round(H*scale/2))*2; s.sw, s.sh = s.P['w'], s.P['h']; s.cov = max(W/s.sw, H/s.sh); s.K = np.diag([scale, scale, 1.]); s.Ki = np.linalg.inv(s.K); s.S = np.array([[s.cov, 0, (W-s.sw*s.cov)/2], [0, s.cov, (H-s.sh*s.cov)/2], [0, 0, 1.]])
        s.voice = s.E.get('voice', [[0, s.P['n']/FPS]]); s.map_words(); s.beat = 60/s.E['music']['bpm'] if 'bpm' in s.E.get('music', {}) else .5; s.drop = None
        if 'drop' in s.E.get('music', {}): s.drop = s.T(s.E['music']['drop'])
        s.smooth_tracks(); s.shots = []
        for d in s.E['shots']: s.shots.append(dict(d, t0=s.T(d['at'])))
        s.end = s.T(s.E['end']); assert all(a['t0'] < b['t0'] for a, b in zip(s.shots, s.shots[1:])), 'shots are not in order: ' + str([round(q['t0'], 2) for q in s.shots])
        for i, q in enumerate(s.shots): q['t0'] = round(q['t0']*FPS)/FPS; q['t1'] = round(s.shots[i+1]['t0']*FPS)/FPS if i+1 < len(s.shots) else s.end
        s.links = []
        for q in s.shots: q['v0'], q['v1'] = q['t0'], q['t1']       # v0..v1 = the time this scene is really on screen, links included
        for a, b in zip(s.shots, s.shots[1:]):
            if b.get('link'):
                l = Link(s, a, b); b['v0'], a['v1'] = l.t0, l.t1
                if s.links and s.links[-1].t1 > l.t0 + 1e-6: raise ValueError(f"the move into {b.get('id')} starts at {l.t0:.2f} but the one before it ends at {s.links[-1].t1:.2f}: shorten out/in or give the shot more time")
                s.links.append(l)
        s.names = {q['id']: q for q in s.shots if 'id' in q}; s.layers = []; L = list(s.E.get('layers', []))
        for d in L + s.captions(L): d = dict(d); d['t0'] = s.T(d['at']); d['t1'] = s.T(d['out']) if 'out' in d else d['t0'] + d.get('dur', 1.2); s.layers.append(fx.KINDS[d['type']](d, s))

    path = lambda s, f: f if os.path.isabs(f) else os.path.join(s.p, f)
    # ----- time -----
    def map_words(s):
        t = 0; s.seg = []; s.ow = []
        for a, b in s.voice: s.seg.append((a, b, t)); t += b-a
        s.vend = t
        for w in s.words:
            for a, b, o in s.seg:
                if a <= (w['s']+w['e'])/2 < b: s.ow.append(dict(w=w['w'], k=re.sub(r"[^a-z0-9']", '', w['w'].lower()), s=max(0, w['s']-a)+o, e=min(w['e'], b)-a+o)); break
    def src_time(s, t):
        for a, b, o in s.seg:
            if t < o + b - a: return a + t - o
        return s.seg[-1][1] + t - s.vend
    def T(s, v):
        if isinstance(v, (int, float)): return float(v)
        m = re.fullmatch(r"\s*([A-Za-z0-9']+)(?:#(\d+))?(\.end)?((?:\s*[+-]\s*[\d.]+[fbs])*)\s*", v)
        if not m: raise ValueError('time not understood: ' + v)
        n, k, e, off = m.groups()
        if n == 'drop': t = s.drop
        elif n == 'end' : t = s.vend
        elif re.fullmatch(r'[\d.]+', n): t = float(n)
        else:
            c = [w for w in s.ow if w['k'] == n.lower()]
            if len(c) < int(k or 1): raise ValueError(f'word "{n}" #{k or 1} is not in the speech: ' + ' '.join(w['k'] for w in s.ow))
            t = c[int(k or 1)-1]['e' if e else 's']
        for sg, num, u in re.findall(r'([+-])\s*([\d.]+)([fbs])', off or ''): t += (1 if sg == '+' else -1)*float(num)*dict(f=1/FPS, b=s.beat, s=1)[u]
        return t
    # ----- tracks -----
    def smooth_tracks(s):
        from scipy.ndimage import gaussian_filter1d
        s.head = {}; s.hand = {}
        for q in s.P['shots']:
            I = [i for i in range(q['s'], q['e']) if str(i) in s.P['head']]
            if len(I) < 3: continue
            A = np.array([s.P['head'][str(i)] for i in I]); G = np.stack([gaussian_filter1d(np.interp(np.arange(q['s'], q['e']), I, A[:, c]), 7, mode='nearest') for c in range(A.shape[1])], 1)
            for j, i in enumerate(range(q['s'], q['e'])): s.head[i] = G[j]
            for side in (0, 1):     # 0 = the hand on the left of the picture, 1 = on the right
                J, V = [], []
                for i in I:
                    for h in s.P['hands'].get(str(i), []):
                        if (h[0] > s.P['head'][str(i)][0]) == bool(side): J.append(i); V.append(h[:4])
                if len(J) > 3:
                    V = np.array(V); R = np.arange(q['s'], q['e']); G = np.stack([gaussian_filter1d(np.interp(R, J, V[:, c]), 3.5, mode='nearest') for c in range(4)], 1)
                    for j, i in enumerate(R): s.hand[(int(i), side)] = G[j]
    def interp(s, D, key, f):
        a, b = int(math.floor(f)), int(math.floor(f))+1; q = (lambda i: D.get(i) if key is None else D.get((i, key))); x, y = q(a), q(b); x = y if x is None else x; y = x if y is None else y; return None if x is None else x + (y-x)*(f-a)
    # ----- shots and camera -----
    def shot(s, t):
        for q in reversed(s.shots):
            if t >= q['t0'] - 1e-6: return q
        return s.shots[0]
    def src_frame(s, q, t):
        if q.get('color') or q.get('map'): return None
        r = q.get('_r')
        if r is None: f0 = clamp(s.src_time(q['t0']+.02)*FPS, 0, s.P['n']-1) if q.get('sync') else q['from']; c = next(c for c in s.P['shots'] if c['s'] <= f0 < c['e']); r = q['_r'] = (c['s'], c['e']-1)
        if q.get('sync'): return clamp(s.src_time(t)*FPS, *r)
        u = t - q['v0']; sp = q.get('speed', 1.)
        if isinstance(sp, list):    # [[seconds since the scene appeared, speed], ...] : integrate the ramp
            n = max(1, int(u*240)); g = np.linspace(0, u, n+1); f = q['from'] + np.trapezoid(np.interp(g, [a[0] for a in sp], [a[1] for a in sp]), g)*FPS if u > 0 else q['from']
        else: f = q['from'] + u*FPS*sp
        return clamp(f, *r)
    def cam(s, q, t):
        """digital camera on the footage: zoom about a focus point, shift, turn. Keys: [time, zoom, dx, dy, turn, curve]"""
        K = q.get('cam'); z, x, y, r = 1., 0., 0., 0.
        if K:
            K = [[s.T(k[0]) if isinstance(k[0], str) else q['t0'] + k[0]] + [float(v) for v in (list(k[1:5]) + [0]*(4-len(k[1:5])))] + [k[5] if len(k) > 5 else 'io'] for k in K]
            if t <= K[0][0]: z, x, y, r = K[0][1:5]
            elif t >= K[-1][0]: z, x, y, r = K[-1][1:5]
            else:
                for a, b in zip(K, K[1:]):
                    if a[0] <= t < b[0]: e = ease((t-a[0])/(b[0]-a[0]), b[5]); z, x, y, r = [a[i] + (b[i]-a[i])*e for i in range(1, 5)]; break
        F = q.get('focus', 'head'); f = s.src_frame(q, t)
        if F == 'head': h = None if f is None else s.interp(s.head, None, f); F = (W/2, H/2) if h is None else tuple((s.S @ [h[0], h[1] + .07*(h[2]-h[1]), 1])[:2])
        return np.array([[1, 0, F[0]+x], [0, 1, F[1]+y], [0, 0, 1.]]) @ fx.rotm(r, z) @ np.array([[1, 0, -F[0]], [0, 1, -F[1]], [0, 0, 1.]])
    DIRS = dict(whip_down=(0, -1), whip_up=(0, 1), whip_left=(1, 0), whip_right=(-1, 0))
    def move(s, t, ref):
        """what the cut itself does to the picture: whip, zoom-through, spin. ref = the shot that is on screen in this frame"""
        q = ref; i = s.shots.index(q); M = np.eye(3); o = np.array([[1, 0, -W/2], [0, 1, -H/2], [0, 0, 1.]]); oi = np.linalg.inv(o)
        def one(kind, p, out):  # p 0..1 progress, out = leaving side
            if kind in s.DIRS:
                dx, dy = s.DIRS[kind]; L = .92*(H if dy else W*1.15); e = L*ease(p, 'in3') if out else -L*(1-ease(p, 'out4')); return np.array([[1, 0, dx*e], [0, 1, dy*e], [0, 0, 1.]])
            if kind == 'zoom': z = 1 + 1.5*ease(p, 'in3') if out else .84 + .16*ease(p, 'out4'); return oi @ fx.rotm(0, z) @ o
            if kind == 'zoom_out': z = 1 - .4*ease(p, 'in3') if out else 1.9 - .9*ease(p, 'out4'); return oi @ fx.rotm(0, z) @ o
            if kind == 'spin': z = (28*ease(p, 'in3'), 1 + .5*ease(p, 'in3')) if out else (-28*(1-ease(p, 'out4')), 1.4 - .4*ease(p, 'out4')); return oi @ fx.rotm(*z) @ o
            return np.eye(3)
        k = q.get('trans', 'cut'); n = q.get('settle', 9)/FPS
        if t < q['t0'] + n and k not in ('cut', 'flash', 'defocus'): M = one(k, (t-q['t0'])/n, False)
        if i+1 < len(s.shots):
            k = s.shots[i+1].get('trans', 'cut'); n = s.shots[i+1].get('leave', 5)/FPS
            if t > q['t1'] - n and k not in ('cut', 'flash', 'defocus'): M = one(k, (t-q['t1']+n)/n, True) @ M
        if q.get('drift'): M = oi @ fx.rotm(0, 1 + q['drift']*(t-q['t0'])/(q['t1']-q['t0'])) @ o @ M      # an end card is never fully still
        for z in s.E.get('shakes', []):
            u = t - s.T(z['at'])
            if 0 <= u < .5: a = z.get('amp', 14)*math.exp(-u*11); M = np.array([[1, 0, a*math.sin(u*95)], [0, 1, a*math.cos(u*83)], [0, 0, 1.]]) @ M
        return M
    # ----- anchors: where a layer is pinned -----
    def anchor_fn(s, q, C):
        def f(d, t):
            t = clamp(t, q['v0'], q['v1']-1e-4); f0 = s.src_frame(q, t); CC = C(t); p = d.get('pos', [0, 0]); a = d.get('anchor', 'head'); z = 1.
            if a == 'screen': return s.K @ np.array([[1, 0, p[0]], [0, 1, p[1]], [0, 0, 1.]])
            if a == 'frame': X = np.array([p[0], p[1], 1.]); p = [0, 0]
            elif a in ('hand', 'hand_l', 'hand_r'):
                sd = 1 if a == 'hand_r' else 0; h = s.interp(s.hand, sd, f0)
                if h is None: a = 'head'
                else: X = s.S @ [h[0], h[1], 1]
            elif a.startswith('plane:'):
                M = s.plane(a[6:], f0); return s.K @ CC @ s.S @ M @ np.array([[1, 0, p[0]], [0, 1, p[1]], [0, 0, 1.]])
            if a in ('head', 'chest'):
                h = s.interp(s.head, None, f0)
                if h is None: X = np.array([W/2, H*.4, 1])
                else: X = s.S @ [h[0], h[1] + ((h[5] if len(h) > 5 else .235*(h[2]-h[1])) if a == 'chest' else 0), 1]
                if d.get('steady', a == 'head'): X[0] = X[0]*.55 + (W/2)*.45     # type keeps close to the middle of the frame and only leans towards the person
            Y = CC @ X; g = math.hypot(CC[0, 0], CC[1, 0]); g = 1 + (g-1)*d.get('follow', 1.); r = math.atan2(CC[1, 0], CC[0, 0]); return s.K @ np.array([[1, 0, Y[0]], [0, 1, Y[1]], [0, 0, 1.]]) @ fx.rotm(math.degrees(r), g) @ np.array([[1, 0, p[0]], [0, 1, p[1]], [0, 0, 1.]])
        return f
    @functools.lru_cache(4000)
    def _ph(s, name, f): return s.track_plane(name).get(f)
    def plane(s, name, f):
        """homography from a flat type canvas (origin in its middle) to the footage, for a wall, ceiling or driveway"""
        a = int(math.floor(f)); A = s._ph(name, a); B = s._ph(name, a+1); A = B if A is None else A; B = A if B is None else B
        if A is None: raise ValueError(f'plane {name} is not tracked at frame {a}')
        return A + (B-A)*(f-a)
    def track_plane(s, name):
        fn = f'{s.p}/plane_{name}.json'; d = s.E['planes'][name]; sig = json.dumps(d, sort_keys=True)
        if os.path.exists(fn):
            j = json.load(open(fn))
            if j['sig'] == sig: return {int(k): np.array(v) for k, v in j['H'].items()}
        ref = d['frame']; q = next(q for q in s.P['shots'] if q['s'] <= ref < q['e']); cw, ch = d.get('canvas', [900, 400]); H0 = cv2.getPerspectiveTransform(np.float32([[-cw/2, -ch/2], [cw/2, -ch/2], [cw/2, ch/2], [-cw/2, ch/2]]), np.float32(d['quad'])).astype(np.float64)
        G = lambda i: cv2.cvtColor(cv2.imread(f'{s.p}/frames/{i:05d}.jpg'), cv2.COLOR_BGR2GRAY); g0 = G(ref); mask = np.zeros_like(g0)
        for r in d.get('track', [[0, 0, s.sw, s.sh]]): x0, y0, x1, y1 = [int(v) for v in r]; mask[y0:y1, x0:x1] = 255
        out = {ref: H0}; cl = cv2.createCLAHE(3., (8, 8))
        for step in (1, -1):
            cum = np.eye(3); g = cl.apply(g0); i = ref; m = mask
            while q['s'] <= i+step < q['e']:
                p0 = cv2.goodFeaturesToTrack(g, 500, .004, 8, mask=m); n = cl.apply(G(i+step)); p1, st, _ = cv2.calcOpticalFlowPyrLK(g, n, p0, None, winSize=(25, 25), maxLevel=4); b, sb, _ = cv2.calcOpticalFlowPyrLK(n, g, p1, None, winSize=(25, 25), maxLevel=4); ok = (st[:, 0] > 0) & (np.abs(b-p0).max(2)[:, 0] < .6); a_, b_ = p0[ok], p1[ok]
                if d.get('model', 'affine') == 'homography' and len(a_) > 12: M, _ = cv2.findHomography(a_, b_, cv2.RANSAC, 1.5)
                else: M, _ = cv2.estimateAffine2D(a_, b_, method=cv2.RANSAC, ransacReprojThreshold=1.2) if d.get('model') != 'similarity' else cv2.estimateAffinePartial2D(a_, b_, method=cv2.RANSAC, ransacReprojThreshold=1.2); M = np.vstack([M, [0, 0, 1]])
                cum = M @ cum; m = cv2.warpPerspective(mask, cum, (g.shape[1], g.shape[0]), flags=cv2.INTER_NEAREST); i += step; out[i] = cum @ H0; g = n
        ks = sorted(out); from scipy.ndimage import gaussian_filter1d; A = np.array([(out[k]/out[k][2, 2]).ravel() for k in ks]); A = gaussian_filter1d(A, 1.2, axis=0, mode='nearest'); json.dump(dict(sig=sig, H={k: A[j].reshape(3, 3).tolist() for j, k in enumerate(ks)}), open(fn, 'w')); return {k: A[j].reshape(3, 3) for j, k in enumerate(ks)}
    # ----- pictures -----
    @functools.lru_cache(12)
    def raw(s, i): return cv2.imread(f'{s.p}/frames/{i:05d}.jpg')
    @functools.lru_cache(3)
    def flow(s, i):
        g = [cv2.cvtColor(s.raw(j), cv2.COLOR_BGR2GRAY) for j in (i, i+1)]; d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); return d.calc(g[0], g[1], None), d.calc(g[1], g[0], None)
    def between(s, f):
        """the picture at a fractional source frame. Repeating frames makes slow motion stutter, so the missing ones are built from the motion between the two neighbours"""
        f = float(f)
        i = int(math.floor(f)); u = f - i
        if u < .04 or i+1 >= s.P['n'] or not s.E.get('interpolate', True): return s.raw(int(clamp(i, 0, s.P['n']-1)))
        if u > .96: return s.raw(i+1)
        F, B = s.flow(i); h, w = F.shape[:2]; y, x = np.mgrid[:h, :w].astype(np.float32); a0 = -(1-u)*u*F + u*u*B; a1 = (1-u)**2*F - u*(1-u)*B; w_ = lambda im, a: cv2.remap(im, x+a[..., 0], y+a[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); return cv2.addWeighted(w_(s.raw(i), a0), 1-u, w_(s.raw(i+1), a1), u, 0)
    @functools.lru_cache(6)
    def alpha(s, i): return cv2.imread(f'{s.p}/matte/{i:05d}.png', 0)
    def still(s, i): return s.graded8(s.raw(int(clamp(i, 0, s.P['n']-1))))
    @functools.lru_cache(2)
    def map_im(s, f): return cv2.imread(s.path(f))
    def map_card(s, spec, t, w, h): W0, H0 = s.map_im(spec['file']).shape[1::-1]; z = 1 + .10*ease(t/2.2, 'out3'); c = spec.get('center', [.5, .5]); k = max(w/W0, h/H0)*z; return np.array([[k, 0, min(0, max(w - W0*k, w/2 - c[0]*W0*k))], [0, k, min(0, max(h - H0*k, h/2 - c[1]*H0*k))], [0, 0, 1.]])
    def draw_map(s, spec, t, w, h): return s.draw_map_at(spec, t, w, h, s.map_card(spec, t, w, h), w/500)
    def map_full(s, q, t):
        """map picture -> screen for a shot {"map": id of the card, "center": [x,y] in 0..1, "zoom": 1.. , "label": size}"""
        sp = next(l for l in s.layers if l.d.get('id') == q['map']).d['tex']['map']; W0, H0 = s.map_im(sp['file']).shape[1::-1]; c = q.get('center', sp.get('center', [.5, .5])); k = max(W/W0, H/H0)*q.get('zoom', 1.4); return s.cam(q, t) @ np.array([[k, 0, W/2-c[0]*W0*k], [0, k, H/2-c[1]*H0*k], [0, 0, 1.]])
    def map_pin(s, q, t, i): L = next(l for l in s.layers if l.d.get('id') == q['map']); sp = L.d['tex']['map']; W0, H0 = s.map_im(sp['file']).shape[1::-1]; p = sp['pins'][i]; v = s.map_full(q, t) @ [p['x']*W0, p['y']*H0, 1]; return v[:2]
    def map_view(s, L, q, t, e=1., G0=None):
        """the map on its way from the card (e=0) to the full frame (e=1). It keeps the pin of the next scene as its fixed point"""
        sp = L.d['tex']['map']; W0, H0 = s.map_im(sp['file']).shape[1::-1]; M = s.map_full(q, t); u = q.get('label', 1.7)*math.hypot(*s.cam(q, t)[:2, 0])
        if e < 1 and G0 is not None:
            A = G0 @ np.array([[1, 0, -L.w/2], [0, 1, -L.h/2], [0, 0, 1.]]) @ s.map_card(sp, t-L.t0, L.w, L.h); p = sp['pins'][q.get('pin', 0)]; P = np.array([p['x']*W0, p['y']*H0, 1.]); c = (A@P)[:2]*(1-e) + (M@P)[:2]*e; k0, k1 = math.hypot(*A[:2, 0]), math.hypot(*M[:2, 0]); r = math.degrees(math.atan2(A[1, 0], A[0, 0]))*(1-e); M = np.array([[1, 0, c[0]], [0, 1, c[1]], [0, 0, 1.]]) @ fx.rotm(r, k0*(k1/k0)**e) @ np.array([[1, 0, -P[0]], [0, 1, -P[1]], [0, 0, 1.]]); u0 = L.w/500*math.hypot(*G0[:2, 0]); u = u0*(u/u0)**e
        return s.draw_map_at(sp, t-L.t0, s.w, s.h, s.K @ M, u*s.k)[..., ::-1].astype(np.float32)/255
    def draw_map_at(s, spec, t, w, h, M, u):
        """background picture plus pins and a line that draws itself. Pins are in 0..1 of the map picture"""
        im = s.map_im(spec['file']); H0, W0 = im.shape[:2]; z = math.hypot(*M[:2, 0]); to = lambda x, y: (M @ np.array([x*W0, y*H0, 1.]))[:2]; o = cv2.warpAffine(im, M[:2], (w, h), flags=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101); P = [(to(p['x'], p['y']), p) for p in spec['pins']]; aa = cv2.LINE_AA; ink = tuple(int(v*255) for v in fx.hexrgb(spec.get('ink', '#1f6feb'))[::-1])
        if len(P) > 1:
            pts = [to(x, y) for x, y in spec['line']] if 'line' in spec else [P[0][0], P[1][0]]; L = np.cumsum([0] + [np.linalg.norm(b-a) for a, b in zip(pts, pts[1:])]); e = ease((t-.08)/spec.get('draw', .5), 'io')*L[-1]; Q = [pts[0]]
            for a, b, l0, l1 in zip(pts, pts[1:], L, L[1:]):
                if e >= l1: Q.append(b)
                elif e > l0: Q.append(a + (b-a)*(e-l0)/(l1-l0))
            Q = np.int32(np.round(np.array(Q)*8)); 
            if len(Q) > 1: cv2.polylines(o, [Q], False, (255, 255, 255), max(1, int(15*u)), aa, 3); cv2.polylines(o, [Q], False, ink, max(1, int(9*u)), aa, 3)
        from PIL import Image, ImageDraw
        pil = Image.fromarray(o[..., ::-1].copy()); dr = ImageDraw.Draw(pil)
        for j, (p, d) in enumerate(P):
            r = ease((t - (.02 if j == 0 else spec.get('draw', .5)))/.3, 'back')
            if r < .05: continue
            R = 15*u*r; dr.ellipse((p[0]-R*1.45, p[1]-R*1.45, p[0]+R*1.45, p[1]+R*1.45), fill=(255, 255, 255)); dr.ellipse((p[0]-R, p[1]-R, p[0]+R, p[1]+R), fill=ink[::-1])
            f = fx.font('bold', max(8, int(34*u*min(1, r)))); tw = f.getlength(d['label']); lx, ly = p[0] + d.get('dx', 34)*u, p[1]; 
            if d.get('dx', 34) < 0: lx -= tw
            b = 11*u; dr.rounded_rectangle((lx-b*1.3, ly-23*u, lx+tw+b*1.3, ly+23*u), 13*u, fill=(255, 255, 255)); dr.text((lx, ly), d['label'], font=f, fill=(20, 24, 30), anchor='lm')
        f = fx.font('regular', max(7, int(13*u))); dr.text((w-26*u, h-7*u), spec.get('credit', '(c) OpenStreetMap contributors'), font=f, fill=(70, 70, 70), anchor='rs'); return np.asarray(pil)[..., ::-1]
    def grade_lut(s):
        """contrast, richer colour, greens towards emerald, shadows a little cool, skin a little warmer"""
        g = s.E.get('grade', {}); n = 33; v = np.linspace(0, 1, n, dtype=np.float32); b, gg, r = np.meshgrid(v, v, v, indexing='ij'); X = np.stack([r, gg, b], -1).reshape(-1, 3); c = g.get('contrast', .22); Y = X @ np.float32([.2126, .7152, .0722]); y2 = Y + c*(Y*Y*(3-2*Y) - Y); X = X*((y2+1e-4)/(Y+1e-4))[:, None] + (g.get('lift', 0)*(1-y2)*(1-y2))[:, None]; Y = y2     # lift is added, not multiplied: multiplied it turns near-black cloth bright blue
        hsv = cv2.cvtColor(np.clip(X, 0, 1).reshape(1, -1, 3), cv2.COLOR_RGB2HSV)[0]; hh, ss = hsv[:, 0], hsv[:, 1]; band = lambda c0, wd: np.exp(-(((hh-c0+180) % 360 - 180)/wd)**2)*np.minimum(ss*2.2, 1); green, skin = band(105, 38), band(24, 20)
        sat = 1 + g.get('sat', .16) + g.get('green_sat', .05)*green - .10*skin; hsv[:, 0] = (hh + g.get('green_shift', 9)*green - g.get('skin_shift', 2.)*skin) % 360; hsv[:, 1] = np.clip(ss*sat, 0, 1); hsv[:, 2] = np.clip(hsv[:, 2]*(1 - g.get('green_dark', .06)*green), 0, 1); X = cv2.cvtColor(hsv.reshape(1, -1, 3), cv2.COLOR_HSV2RGB)[0]; Y = X @ np.float32([.2126, .7152, .0722]); sh = np.clip(1-Y*2.4, 0, 1)[:, None]*g.get('cool', .02); X = X + sh*np.float32([-.8, .1, 1]); return np.clip(X[:, ::-1], 0, 1).astype(np.float32)   # flat table, index = b,g,r ; value = BGR
    def grade(s, im8):
        if s.lut is None: s.lut = s.grade_lut()
        return apply_lut(im8, s.lut)
    def graded8(s, im): return (s.grade(im)*255 + .5).astype(np.uint8)
    # ----- one frame -----
    def planes(s, q, t, skip=()): return s.compose(t, q, True, skip)
    def compose(s, t, q=None, split=False, skip=()):
        q = q or s.shot(t); f = s.src_frame(q, t); C = lambda tt: s.cam(q, tt); s.K = np.diag([s.k, s.k, 1.]); c = Ctx(); c.w, c.h, c.k = s.w, s.h, s.k; c.shutter = s.E.get('shutter', .7); c.anchor = s.anchor_fn(q, C); c.k_off = lambda x, y: np.array([[1, 0, x*s.k], [0, 1, y*s.k], [0, 0, 1.]]); PT = [p for l in s.layers for p in (l.paints(t, c) if s.on(l, q) and not l.d.get('over') and not (l.d.get('id') and l.d['id'] in skip) else [])]; back = [p for p in PT if p.side == 'back']; front = [p for p in PT if p.side != 'back']; keep = None
        if q.get('map'): img = s.map_view(next(l for l in s.layers if l.d.get('id') == q['map']), q, t); a = None
        elif f is None: img = np.broadcast_to(fx.hexrgb(q['color']), (s.h, s.w, 3)).copy(); a = None
        else:
            M = (s.K @ C(t) @ s.S)[:2]; i = int(clamp(round(f), 0, s.P['n']-1)); r = s.raw(i) if q.get('sync') else s.between(f); mag = math.hypot(M[0, 0], M[1, 0]); fl = cv2.INTER_CUBIC if mag > 1 else cv2.INTER_AREA
            if mag < .75: r = cv2.resize(r, None, fx=mag, fy=mag, interpolation=cv2.INTER_AREA); M = M.copy(); M[:, :2] /= mag; fl = cv2.INTER_LINEAR
            img = s.grade(cv2.warpAffine(r, M, (s.w, s.h), flags=fl, borderMode=cv2.BORDER_REFLECT_101)); 
            if s.k > .7: img += (img - cv2.GaussianBlur(img, (0, 0), 1.6))*s.E.get('sharpen', .45); np.clip(img, 0, 1, out=img)
            img = img[..., ::-1].copy(); a = None
            person = next(p['person'] for p in s.P['shots'] if p['s'] <= i < p['e'])
            if person and (back or q.get('bokeh')) and not q.get('nomatte'):
                m = s.alpha(i); M2 = (s.K @ C(t) @ s.S)[:2]; a = cv2.warpAffine(m, M2, (s.w, s.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT).astype(np.float32)/255; a = cv2.GaussianBlur(a, (0, 0), max(.3, 1.1*s.k*mag/1.5)); a = np.clip((a-.16)/.72, 0, 1); keep = 1 - a
                sm = (s.w//4, s.h//4); ks = cv2.resize(keep, sm, interpolation=cv2.INTER_AREA); ks = np.where(ks > .97, ks, 0); I = cv2.resize(img, sm, interpolation=cv2.INTER_AREA)*ks[..., None]
                tiny = cv2.resize(np.dstack([I, ks]), (max(8, sm[0]//8), max(8, sm[1]//8)), interpolation=cv2.INTER_AREA); tiny = cv2.GaussianBlur(tiny, (0, 0), 3) + tiny.mean((0, 1))*.02; far = cv2.resize(tiny[..., :3]/tiny[..., 3:], sm, interpolation=cv2.INTER_LINEAR)
                def fill(sg): w_ = cv2.GaussianBlur(ks, (0, 0), sg)[..., None]; return (cv2.GaussianBlur(I, (0, 0), sg) + far*.03)/(w_ + .03)      # a gap between arm and body has no clean pixels of its own: it borrows from the wider surroundings
                F = cv2.resize(fill(5*max(s.k, .3)), (s.w, s.h), interpolation=cv2.INTER_LINEAR); e = np.clip(a*8, 0, 1)[..., None]; B0 = img*(1-e) + F*e; B2 = B0.copy(); bk = q.get('bokeh', 0)
                if bk:
                    B = cv2.resize(fill(max(.6, bk*s.k/4)), (s.w, s.h), interpolation=cv2.INTER_LINEAR); h_ = s.interp(s.head, None, f); yb = (s.K @ C(t) @ s.S @ [0, h_[2], 1])[1] if h_ is not None else s.h; yt = (s.K @ C(t) @ s.S @ [0, h_[1] + .42*(h_[2]-h_[1]), 1])[1] if h_ is not None else s.h*.5; g = np.clip((yb*1.0 - np.arange(s.h))/max(1, yb-yt), 0, 1); g = (g*g*(3-2*g)).astype(np.float32)[:, None, None]; B2 += (B-B2)*g      # the ground at the feet stays sharp, distance goes soft
                if split:       # two planes: everything behind the person with the hole filled, and the person alone
                    hole = cv2.dilate(a, np.ones((max(3, int(14*s.k)|1),)*2, np.uint8)); hf = cv2.resize(fx.closed(np.dstack([cv2.resize(B2, sm, interpolation=cv2.INTER_AREA), 1-cv2.resize(hole, sm, interpolation=cv2.INTER_AREA)])), (s.w, s.h), interpolation=cv2.INTER_LINEAR); hole = cv2.GaussianBlur(np.clip(hole*1.6, 0, 1), (0, 0), 5*s.k)[..., None]; B2 = B2 + (hf-B2)*hole
                near = cv2.GaussianBlur(cv2.warpAffine(cv2.resize(a, sm, interpolation=cv2.INTER_AREA), np.float32([[1, 0, 0], [0, 1, 5*s.k]]), sm), (0, 0), 7*max(s.k, .3)) if any(p.premul for p in back) else None
                for p in back:
                    fx.lay(B2, p)
                    if p.premul and near is not None and p.a.max() > .5: x0, y0, x1, y1 = p.box; nb = cv2.resize(near, (s.w, s.h), interpolation=cv2.INTER_LINEAR)[y0:y1, x0:x1]; B2[y0:y1, x0:x1] *= 1 - (.42*nb*p.a)[..., None]      # the person throws a soft shadow on the card
                if split:
                    N = np.dstack([img*a[..., None], a])
                    for p in front: lay4(N, p)
                    return B2, N
                img += (B2 - B0)*keep[..., None]
        if keep is None:
            z = s.sky(q, img, back) if q.get('behind') == 'trees' else None
            for p in back: fx.lay(img, p, z)
        for p in front: fx.lay(img, p)
        return (img, None) if split else img
    def sky(s, q, img, back):
        """text behind a tree line: keep only where the picture is bright, low in colour and above the skyline"""
        Y = img.min(2); m = np.clip((Y - q.get('sky', .62))/.10, 0, 1); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); return cv2.GaussianBlur(m, (0, 0), .8*max(.5, s.k)).astype(np.float32)
    def on(s, l, q):
        """a layer lives in the shot it starts in, unless it asks to live across the cut"""
        if l.d.get('across'): return True
        if 'shot' in l.d: return l.d['shot'] == q.get('id')
        return q['t0'] - 1e-6 <= max(l.t0, 0) + 1e-4 < q['t1']
    def frame(s, n):
        t = n/FPS + 1e-6; q = s.shot(t); lk = next((l for l in s.links if l.t0 <= t < l.t1 - 1e-4), None)
        if lk: return s.finish(n, t, lk.frame(t))
        img = s.compose(t); C0 = np.linalg.inv(s.K @ s.cam(q, t)); sh = s.E.get('shutter', .7)
        def D(tt): tt = clamp(tt, q['t0'], q['t1']-1e-5); return s.K @ s.move(tt, q) @ s.cam(q, tt) @ C0
        w0 = clamp(t - .5*sh/FPS, q['t0'], max(q['t0'], q['t1'] - sh/FPS - 1e-5)); ts = [w0, w0 + sh/FPS]; c = np.array([[0, s.w, s.w, 0], [0, 0, s.h, s.h], [1, 1, 1, 1.]]); P = [(lambda Z: Z[:2]/Z[2])(D(x) @ c) for x in ts]; d = np.abs(P[0]-P[1]).max(); M0 = D(t)
        if d > 2.5*s.k:          # real motion blur: average of the picture along its path while the shutter is open
            K = int(clamp(d/(9*s.k), 3, 26)); acc = np.zeros_like(img)
            for k in range(K): acc += cv2.warpAffine(img, D(w0 + (k+.5)/K*sh/FPS)[:2], (s.w, s.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            img = acc/K; v = (P[1]-P[0]).mean(1)/K; b = [int(abs(z)*1.6) for z in v]       # closes the small steps between the samples
            if max(b) > 2: img = cv2.blur(img, (max(1, b[0]), max(1, b[1])), borderType=cv2.BORDER_REFLECT_101)
        elif np.abs(M0 - np.eye(3)).max() > 1e-3: img = cv2.warpAffine(img, M0[:2], (s.w, s.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        fl = q.get('flash')
        if fl:
            F = [.92, .60, .32, .15, .06] if fl is True else [.62, .36, .16, .05] if fl == 'soft' else fl; u = int(round((t-q['t0'])*FPS))
            if 0 <= u < len(F): e = F[u]; img = 1 - (1-np.clip(img*(1+1.6*e), 0, 1))*(1-e)     # over-exposure that falls back in about four frames
        j = s.shots.index(q); df = 'defocus'
        for near, nq in ((t-q['t0'], q), (q['t1']-t, s.shots[j+1] if j+1 < len(s.shots) else None)):
            if nq and nq.get('trans') == df and near < 6/FPS: b = 26*(1-near*FPS/6)**1.5*s.k; img = cv2.GaussianBlur(img, (0, 0), b) if b > .4 else img
        return s.finish(n, t, img)
    def finish(s, n, t, img):
        O = [l for l in s.layers if l.d.get('over')]
        if O:       # type that stays on screen while the scenes change behind it
            c = Ctx(); c.w, c.h, c.k = s.w, s.h, s.k; c.shutter = s.E.get('shutter', .7); c.anchor = s.anchor_fn(s.shot(t), lambda tt: np.eye(3)); c.k_off = lambda x, y: np.array([[1, 0, x*s.k], [0, 1, y*s.k], [0, 0, 1.]]); img = np.ascontiguousarray(img, np.float32)
            for l in O:
                for p in l.paints(t, c): fx.lay(img, p)
        if s.E.get('fade_out') and t > s.end - s.E['fade_out']: img = img*clamp((s.end-t)/s.E['fade_out'])
        g = s.E.get('grain', .012)
        if g and s.k > .4: rng = np.random.default_rng(n); z = rng.standard_normal((s.h//2, s.w//2), np.float32); img = img + cv2.resize(z, (s.w, s.h), interpolation=cv2.INTER_LINEAR)[..., None]*g
        return (np.clip(img, 0, 1)*255 + .5).astype(np.uint8)[..., ::-1]
    # ----- captions -----
    def captions(s, L):
        """one word at a time on the chest. Words that a big title already says are left out."""
        c = s.E.get('captions')
        if not c: return []
        skip = set(); idx = {}
        for d in L:
            for w in d.get('says', []): skip.add(s.wi(w))
        for w in c.get('skip', []): skip.add(s.wi(w))
        G = []
        for i, w in enumerate(s.ow):
            if i in skip: G.append(None); continue
            nxt = s.ow[i+1]['s'] if i+1 < len(s.ow) else w['e'] + .25; last = G[-1] if G else None; txt = w['w']
            if last and (last['b'] - last['a'] < c.get('min', .2)) and len(last['t']) + len(txt) < c.get('chars', 13) and w['s'] - last['b'] < .12 and not re.search(r'[.!?,]$', last['t']): last['t'] += ('' if txt.startswith('-') else ' ') + txt; last['b'] = nxt; last['e'] = w['e']; continue
            G.append(dict(t=txt.lstrip('-'), a=w['s'], b=nxt, e=w['e'], first=not last))
        o = []
        for g in [g for g in G if g]:
            q = s.shot(g['a']+.02); person = q.get('sync'); b = min(g['b'], g['e'] + .28); o.append(dict(type='text', side='front', anchor='chest' if person else 'screen', pos=c.get('pos', [0, 0]) if person else c.get('pos_broll', [W/2, 1250]), **{'in': 'slide' if g['first'] else 'cut', 'out_fx': 'cut'}, stagger=0, dist=120, at=max(0, g['a'] - 1/FPS), out=b - 1/FPS, cap=True, over=not person, follow=1, shadow=.5, steady=False, lines=[dict(t=g['t'].lower() if c.get('lower') else g['t'], font=c.get('font', 'bold'), size=c.get('size', 52), track=-40)]))
        return o
    def wi(s, w):
        k, _, c = w.lower().partition('#'); I = [i for i, x in enumerate(s.ow) if x['k'] == k]       # a spoken "4" is the word, not second 4
        if len(I) >= int(c or 1): return I[int(c or 1)-1]
        t = s.T(w); return min(range(len(s.ow)), key=lambda i: abs(s.ow[i]['s']-t))
    # ----- sound cues -----
    def cues(s):
        o = []; add = lambda k, t, **a: o.append(dict(k=k, t=round(t, 3), **a))
        for i, q in enumerate(s.shots):
            k = q.get('trans', 'cut')
            if q.get('sfx') is False or i == 0: continue
            if q.get('link'): l = q['link']; d = l.get('dir'); add('link_' + l['kind'], q['t0'], dur=round((l.get('out', 8) + l.get('in', 14))/FPS, 2), id=q.get('id'), **(dict(pan=[-.6, .6] if d == 'left' else [.6, -.6]) if d else {})); continue
            if k in s.DIRS or k in ('spin', 'zoom', 'zoom_out'): add('whip', q['t0'])
            if q.get('flash'): add('shutter' if q.get('sfx') == 'shutter' else 'flash', q['t0'])
        for l in s.layers:
            d = l.d
            if d.get('cap'): continue
            for m in d.get('moves', []): add('move', s.T(m['at']) + m['dur']/FPS*.45, dur=m['dur']/FPS)
            if d.get('sfx') is False: continue
            if isinstance(d.get('sfx'), str): add(d['sfx'], s.T(d['sfx_at']) if 'sfx_at' in d else l.t0); continue
            if l.cue == 'type': add('type', l.t0 + 4/FPS, big=any(x['font'] in ('bold', 'serif', 'bolditalic') if 'font' in x else True for x in d['lines']))
            elif l.cue == 'card': add('shutter' if d.get('in', 'expose') == 'expose' else 'pop', l.t0)
            elif l.cue == 'carousel': add('sub', l.t0); add('whoosh', l.t0 + .25)
            elif l.cue == 'pill': add('pop', l.t0)
        return sorted(o, key=lambda c: c['t'])

def lay4(N, p):
    """blends a Paint into a premultiplied RGBA plane"""
    x0, y0, x1, y1 = p.box; v = N[y0:y1, x0:x1]; a = p.a[..., None]; v *= 1-a; v[..., :3] += p.rgb if p.premul else p.rgb*a; v[..., 3:] += a

try:
    import numba as nb
    @nb.njit(cache=True, fastmath=True)
    def _lut(im, L, out):
        n = 33; S = 32/255.
        for y in range(im.shape[0]):
            for x in range(im.shape[1]):
                b, g, r = im[y, x, 0]*S, im[y, x, 1]*S, im[y, x, 2]*S; ib, ig, ir = min(int(b), 31), min(int(g), 31), min(int(r), 31); fb, fg, fr = b-ib, g-ig, r-ir; o = (ib*n+ig)*n+ir
                for c in range(3):
                    v = 0.
                    for db in (0, 1):
                        wb = fb if db else 1-fb
                        for dg in (0, 1):
                            wg = wb*(fg if dg else 1-fg); k = o + db*n*n + dg*n; v += wg*(L[k, c]*(1-fr) + L[k+1, c]*fr)
                    out[y, x, c] = v
    def apply_lut(im, L): o = np.empty(im.shape, np.float32); _lut(im, L, o); return o
except ImportError:
    def apply_lut(im, L): i = np.round(im.astype(np.float32)*32/255).astype(int); return L[(i[..., 0]*33+i[..., 1])*33+i[..., 2]]

R = None
def _init(p, e, k):
    global R; R = Render(p, e, k)
def _still(n): return n, R.frame(n)
def _chunk(a):
    n0, n1, out = a; p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{R.w}x{R.h}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast' if R.k < 1 else 'medium', '-crf', '20' if R.k < 1 else '15', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-threads', '2', out], stdin=subprocess.PIPE)
    for n in range(n0, n1): p.stdin.write(R.frame(n).tobytes())
    p.stdin.close(); assert p.wait() == 0; return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proj'); ap.add_argument('out'); ap.add_argument('--edit', default='edit.json'); ap.add_argument('--stills'); ap.add_argument('--cuts', action='store_true'); ap.add_argument('--every', type=float); ap.add_argument('--scale', type=float, default=1.); ap.add_argument('--from', dest='a', type=float, default=0); ap.add_argument('--to', dest='b', type=float); ap.add_argument('--jobs', type=int, default=os.cpu_count()); ap.add_argument('--cols', type=int, default=10); g = ap.parse_args()
    q = Render(g.proj, g.edit, g.scale); N = int(round(q.end*FPS)); print('length', round(q.end, 2), 's |', len(q.shots), 'shots |', len(q.layers), 'layers | words:', ' '.join(f"{w['k']}@{w['s']:.2f}" for w in q.ow))
    for n in q.E.get('planes', {}): q.track_plane(n)
    json.dump(q.cues(), open(q.p + '/cues.json', 'w'), indent=0); a0, b0 = int(g.a*FPS), min(N, int((g.b or q.end)*FPS)); F = None
    if g.stills: F = [int(round(q.T(v if not re.fullmatch(r'[\d.]+', v) else float(v))*FPS)) for v in g.stills.split(',')]
    elif g.cuts: F = [n for x in q.shots[1:] for n in range(int(round(x['t0']*FPS))-4, int(round(x['t0']*FPS))+6)]; g.cols = 10
    elif g.every: F = list(range(a0, b0, max(1, int(round(g.every*FPS)))))
    if F:
        F = [min(N-1, max(0, n)) for n in F]
        with cf.ProcessPoolExecutor(g.jobs, initializer=_init, initargs=(g.proj, g.edit, g.scale)) as ex: S = dict(ex.map(_still, F, chunksize=max(1, len(F)//(g.jobs*4))))
        I = []
        for n in F: im = S[n].copy(); [cv2.putText(im, f'{n/FPS:.2f}', (6, 20), 0, .55, (c,)*3, th, cv2.LINE_AA) for c, th in ((0, 4), (255, 1))]; I.append(im)
        while len(I) % g.cols: I.append(np.zeros_like(I[0]))
        cv2.imwrite(g.out, np.vstack([np.hstack(I[i:i+g.cols]) for i in range(0, len(I), g.cols)]), [1, 90]); print('wrote', g.out); return
    st = max(15, math.ceil((b0-a0)/(g.jobs*4))); C = [(n, min(b0, n+st), f'{g.out}.{n:05d}.mp4') for n in range(a0, b0, st)]
    with cf.ProcessPoolExecutor(g.jobs, initializer=_init, initargs=(g.proj, g.edit, g.scale)) as ex: files = list(ex.map(_chunk, C))
    open(g.out + '.txt', 'w').write(''.join(f"file '{os.path.abspath(f)}'\n" for f in files)); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', g.out + '.txt', '-c', 'copy', g.out], check=True); [os.remove(f) for f in files + [g.out + '.txt']]; print('wrote', g.out, b0-a0, 'frames')
if __name__ == '__main__': main()

"""Authoring helpers. Everything is composed in SCREEN pixels at the rest camera, then pushed to its depth."""
import json, math, os, random
from PIL import ImageFont
from render import place, font, wig, ease, ZOOM, W, H, val, cam_at
import numpy as np
from PIL import Image
REST = (540, 960, -1500); FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts'); TEX = ['tex/']
ANTON, SERIF, SERIF_I, SANS, TYPE = [os.path.abspath(os.path.join(FONTS, f)) for f in ('Anton-Regular.ttf', 'InstrumentSerif-Regular.ttf', 'InstrumentSerif-Italic.ttf', 'InterTight.ttf', 'SpecialElite-Regular.ttf')]
def img(src, z, sx, sy, sw, cam=REST, **k):
    p, w = place(z, sx, sy, sw, cam); return dict(type='image', src=TEX[0]+src+('' if '.' in src else '.png'), pos=p, w=w, **k)
def shadow(L, dx=14, dy=22, blur=16, op=.5, dz=6):
    """soft drop shadow that follows the layer. For props lying on a surface."""
    q = dict(L); q['pos'] = [L['pos'][0]+dx, L['pos'][1]+dy, L['pos'][2]+dz] if not isinstance(L['pos'][0], list) else [[a[0], [a[1][0]+dx, a[1][1]+dy, a[1][2]+dz]]+a[2:] for a in L['pos']]
    q.update(bright=0., blur=blur, opacity=op if 'opacity' not in L else ([[a[0], a[1]*op]+list(a[2:]) for a in L['opacity']] if isinstance(L['opacity'], list) else L['opacity']*op)); q.pop('bflick', None); return q
def text(s, z, sx, sy, cap, fnt=ANTON, fit=None, cam=REST, ss=1., **k):
    """one word or line. cap = cap height on screen in px, (sx, sy) = centre of the capitals. fit = max screen width."""
    f = ImageFont.truetype(fnt, 1000)
    if k.get('wght'): f = font(fnt, 1000, k['wght'])
    b = f.getbbox('H'); size = cap/((b[3]-b[1])/1000); w = f.getlength(s)/1000*size + k.get('track', 0)*size*len(s)
    if fit and w > fit: size *= fit/w
    asc, desc = font(fnt, int(size*ss), k.get('wght')).getmetrics(); pad = int(size*ss*.45)+8; h = asc+desc+2*pad; mid = pad + (b[1]+b[3])/2000*size*ss
    p, kk = place(z, sx, sy, 1., cam); L = dict(type='text', text=s, font=fnt, size=size, ss=ss, pos=p, scale=kk, anchor=[.5, mid/h]); L.update(k); return L
def rise(L, t, dist=120, d=.55, out=None, od=.22, e='land', fade=.16, blur=14, odist=0):
    """in: moves up out of the layer in front while it sharpens. out: sinks or fades."""
    L['in'] = t-.02; L['dy'] = [[t, dist, 'linear'], [t+d, 0, e]]; L['opacity'] = [[t, 0, 'linear'], [t+fade, 1, 'soft']]; L['blur'] = [[t, blur, 'linear'], [t+d*.7, 0, 'soft']]
    if out: L['out'] = out+od; L['opacity'] += [[out, 1, 'linear'], [out+od, 0, 'soft']]; L['dy'] += [[out, 0, 'linear'], [out+od, odist, 'launch']] if odist else []
    return L
def slam(L, t, d=.22, s0=1.45, out=None, od=.15):
    """stamp: comes from the camera and hits. Put the sound peak on t."""
    b = L.get('scale', 1.) if L['type'] == 'text' else 1.; L['in'] = t-d; L['scale'] = [[t-d, b*s0, 'linear'], [t, b, 'launch'], [t+.07, b*1.03, 'soft'], [t+.16, b, 'soft']]; L['opacity'] = [[t-d, 0, 'linear'], [t-.03, 1, 'soft']]
    if out: L['out'] = out+od; L['opacity'] += [[out, 1, 'linear'], [out+od, 0, 'soft']]
    return L
def bake(f, a, b, fps=30): n = int(round((b-a)*fps)); return [[a+i/fps, f(a+i/fps), 'linear'] for i in range(n+1)]
def circle(z, sx, sy, rx, ry, t, d=.42, color=(196, 32, 24), width=9, turns=1.12, cam=REST, seed=1, **k):
    r = random.Random(seed); w, h = int(rx*2+80), int(ry*2+80); a0 = -2.3; P = []
    for i in range(73): u = i/72; a = a0 + u*turns*2*math.pi; j = 1 + .05*math.sin(a*2+seed) + .055*(u-.5); P.append([w/2 + rx*j*math.cos(a), h/2 + ry*j*math.sin(a)])
    p, kk = place(z, sx, sy, 1., cam); L = dict(type='draw', path=P, canvas=[w, h], pos=p, scale=kk, color=list(color), width=width, progress=[[t, 0, 'linear'], [t+d, 1, (45, 60)]], **k); L['in'] = t; return L
def line(z, x0, y0, x1, y1, t, d=.25, color=(196, 32, 24), width=9, cam=REST, **k):
    w, h = int(abs(x1-x0)+80), int(abs(y1-y0)+80); P = [[40+(x1-x0)*i/24, 40+(y1-y0)*i/24+4*math.sin(i*.5)] for i in range(25)]; p, kk = place(z, (x0+x1)/2, (y0+y1)/2, 1., cam)
    L = dict(type='draw', path=P, canvas=[w, h], pos=p, scale=kk, color=list(color), width=width, progress=[[t, 0, 'linear'], [t+d, 1, (30, 70)]], **k); L['in'] = t; return L
LINKS = []                                       # (time, how) of every connected cut; unconnected() lists the rest
def link(t, how): LINKS.append((round(float(t), 3), how))
def unconnected(scenes): return [round(float(s['t0']), 2) for s in scenes[1:] if not any(abs(t-s['t0']) < .02 for t, _ in LINKS)]
def truck(A, B, t, axis='dx', dist=560, sgn=1, do=.75, di=.95, distB=None):
    """one smooth slide with the cut hidden in its fastest frame. It starts and stops with no jolt, and adds itself to a move that is still running."""
    link(t, 'slide'); A['t1'] = B['t0'] = t; D = dist+(dist if distB is None else distB); T = do+di; J = lambda u: (lambda u: u*u*u*(10-15*u+6*u*u))(min(1., max(0., u)))
    for S, a, b, off in ((A, t-do, t+1/30, 0.), (B, t-1/30, t+di, D)):
        o = S['camera'].get(axis, 0.); g = (lambda s, o=o: val(o, s)); ks = o if isinstance(o, list) and o and isinstance(o[0], list) else []
        lo, hi = min([a]+[k[0] for k in ks]), max([b]+[k[0] for k in ks]); n = int(round((hi-lo)*60)); S['camera'][axis] = [[lo+i/60, g(lo+i/60)+sgn*(D*J((lo+i/60-t+do)/T)-off), 'linear'] for i in range(n+2)]
def whip(A, B, t, axis='dx', dist=620, sgn=1, do=.30, di=.55, distB=None, occ=None, occ_z=-1010, occ_w=2300, bright=1.):
    """hard whip, for one or two shocks in a whole film. Camera A accelerates, camera B brakes in the same direction. occ='occl' adds a dark object across the lens; it reads as a black flash, so leave it out."""
    link(t, 'whip'); distB = dist if distB is None else distB; A['t1'] = B['t0'] = t; prev = A['camera'].get(axis) or []; prev = prev if prev and isinstance(prev[0], list) else []   # keep the braking keys of the cut before this one
    if prev and prev[-1][0] > t-do: gap = max(.02, t-prev[0][0]); k = gap/(prev[-1][0]-prev[0][0]+do); prev = [[prev[0][0]+(x[0]-prev[0][0])*k]+list(x[1:]) for x in prev]; do *= k   # short shot: squeeze both moves to fit
    A['camera'][axis] = prev + [[t-do, 0, 'linear'], [t, sgn*dist, 'cont_in']]; B['camera'][axis] = [[t, -sgn*distB, 'linear'], [t+di, 0, 'cont_out']]
    if occ:
        for S, x in ((A, sgn*dist), (B, -sgn*distB)):
            c = S['camera']['pos']; c = (c if not isinstance(c[0], list) else c[-1][1] if S is A else c[0][1]); k = (occ_z+1500)/1500; q = [c[0], c[1], c[2]+1500+occ_z]; q[0 if axis == 'dx' else 1] += x
            S['layers'].append(dict(type='image', src=TEX[0]+occ+'.png', pos=q, w=occ_w*k, stretch=4600*k, dof=False, blur=10, bright=bright, **{'in': t-do-.02, 'out': t+di}))
def captions(words, y=1395, size=54, gap=.0, skip=(), hot=(), fix={}, color=(255, 255, 255), hotc=(255, 176, 46), maxw=4, maxc=22, x=540, shade=1.9, dark=(), brk=(), ymap=()):
    """word-synced captions, one short phrase at a time, words arrive as they are spoken. skip = [(t0, t1)] where a giant word already says it."""
    L, G, g = [], [], []
    for i, w in enumerate(words):
        g.append(w); n = sum(len(q['w'])+1 for q in g); end = w['w'][-1] in '.,?!' or i+1 == len(words); nxt = words[i+1] if not end else None
        if end or len(g) >= maxw or n+len(nxt['w']) > maxc or nxt['s']-w['e'] > .35 or nxt['w'].lower() in brk: G.append(g); g = []
    f = font(SANS, size, 700); sp = f.getlength(' ')
    for j, g in enumerate(G):
        a, b = g[0]['s'], min(g[-1]['e']+.22, G[j+1][0]['s']-.03 if j+1 < len(G) else 1e9)
        if any(p <= (a+g[-1]['e'])/2 < q for p, q in skip): continue
        yy = next((v for p, r, v in ymap if p <= a < r), y); T = [fix.get(w['w'], w['w']).rstrip('.,') for w in g]; wd = [f.getlength(s) for s in T]; X = x - (sum(wd)+sp*(len(T)-1))/2; dk = any(p <= a < q for p, q in dark)
        for w, s, ww in zip(g, T, wd):
            h = s.lower().strip('?') in hot; c = ((138, 34, 6) if dk else hotc) if h else ((20, 44, 26) if dk else color)
            q = text(s, 0, X+ww/2, yy, 10, SANS, wght=700, color=list(c), **({} if dk else dict(shade=shade))); q['size'] = size; q['scale'] = 1.
            asc, desc = f.getmetrics(); pad = int(size*.45)+8; q['anchor'] = [.5, (pad+asc*.62)/(asc+desc+2*pad)]; t = w['s']-.04
            q.update({'in': t, 'out': b, 'dy': [[t, 16, 'linear'], [t+.16, 0, 'land']], 'opacity': [[t, 0, 'linear'], [t+.09, 1, 'soft'], [b-.07, 1, 'linear'], [b, 0, 'soft']], 'nomb': True, 'hud': True}); L.append(q); X += ww+sp
    return L

# ---------- connected cuts. Call them after every camera is final (drift included), in time order ----------
def _pos(S, t): return np.array(val(S['camera'].get('pos', list(REST)), t), float)
def _extra(S, t): return cam_at(S['camera'], t, S['t0'])[0] - _pos(S, t)          # drift, hand, shake, dx/dy/dz
def _cam(S, t): return _pos(S, t) + _extra(S, t)
def _rz(S, t): r = val(S['camera'].get('rot', [0, 0, 0]), t); return float(r[2])
def _splice(S, key, a, b, f, n=60):
    """replace a camera curve between a and b by f(t); keys outside stay editable"""
    C = S['camera']; o = C.get(key, {'pos': list(REST), 'focus': 0., 'rot': [0, 0, 0]}[key]); g = lambda t: (lambda v: v.tolist() if hasattr(v, 'tolist') else v)(val(o, t)); an = isinstance(o, list) and o and isinstance(o[0], list); ks = [k for k in o] if an else []
    pre = [k for k in ks if k[0] <= a]; post = [k for k in ks if k[0] >= b]; out = list(pre)
    if an and pre and len(pre) < len(ks) and pre[-1][0] < a: out += [[t, g(t), 'linear'] for t in np.arange(pre[-1][0]+1/30, a-1e-3, 1/30)]
    out += [[t, (lambda v: v.tolist() if hasattr(v, 'tolist') else v)(f(t)), 'linear'] for t in np.linspace(a, b, max(2, int(round((b-a)*n))+1))]
    if an and post and post[0] is not ks[0]:
        out += [[t, g(t), 'linear'] for t in np.arange(b+1/30, post[0][0]-1e-3, 1/30)]; out += [[post[0][0], post[0][1], 'linear']] + post[1:]
    m = []
    for k in out:
        if m and k[0] - m[-1][0] < 1e-6: m[-1] = [k[0], k[1], m[-1][2] if len(m[-1]) > 2 else 'linear']
        else: m.append([float(k[0]), k[1], *k[2:]])
    C[key] = m
def _size(L): return Image.open(L['src']).size
def _pt(L, t, u=.5, v=.5):
    """world position of a point of the layer (0..1 across the picture) and the layer's world width"""
    p = np.array(val(L['pos'], t), float); kk = (p[2]+ZOOM)/ZOOM
    for i, q in enumerate(('dx', 'dy', 'dz')):
        if q in L: p[i] += val(L[q], t)*(kk if i < 2 else 1)
    w = L['w']*val(L.get('scale', 1.), t); iw, ih = _size(L); ax, ay = L.get('anchor', [.5, .5]); r = val(L.get('rot', 0.), t); r = math.radians(float(r if np.ndim(r) == 0 else r[2])); x, y = (u-ax)*w*(-1 if L.get('flip') else 1), (v-ay)*w*ih/iw
    return p + [x*math.cos(r)-y*math.sin(r), x*math.sin(r)+y*math.cos(r), 0], w
def dive(A, LA, B, LB, t, reg=(.5, .60, .20), regB=None, do=1.2, di=1.2, pw=2.3):
    """match cut through an object. Camera A dives into LA until the region (u, v, width) fills the frame, camera B starts with the same region of LB filling the frame and pulls out.
    Use the same picture for LA and LB and the cut cannot be seen."""
    if A is not None and B is not None: link(t, 'dive')
    for S, L, a, b, rg, sg in ((A, LA, t-do, t, reg, 1), (B, LB, t, t+di, regB or reg, -1)):
        if S is None: continue                      # one-sided: the other scene hands over with carry()
        o = dict(S['camera']); S0 = dict(S, camera=dict(o))
        def f(s, S0=S0, L=L, rg=rg, a=a, b=b, sg=sg):
            x = (s-a)/(b-a); e = (x if sg > 0 else 1-x)**pw; q, w = _pt(L, s, rg[0], rg[1]); c = _cam(S0, s); d0 = q[2]-c[2]; d1 = ZOOM*rg[2]*w/W; d = d0**(1-e)*d1**e; m = (q[:2]-c[:2])/d0*(1-e)
            return np.array([q[0]-m[0]*d, q[1]-m[1]*d, q[2]-d]) - _extra(S0, s)
        fo = lambda s, S0=S0, L=L, a=a, b=b, sg=sg: (lambda e: val(S0['camera'].get('focus', 0.), s)*(1-e) + _pt(L, s)[0][2]*e)(min(1., 2.2*((s-a)/(b-a) if sg > 0 else 1-(s-a)/(b-a))))
        _splice(S, 'pos', a, b, f); _splice(S, 'focus', a, b, fo)
def join(A, B, t, di=1.2, start=None):
    """no cut: camera B takes over from where camera A is and glides to its own path. The two scenes must share their background."""
    link(t, 'join'); s0 = _cam(A, t); v = (s0-_cam(A, t-.05))/.05; S0 = dict(B, camera=dict(B['camera'])); s0 = s0 if start is None else np.array(start, float); v = v if start is None else v*0
    def f(s): x = (s-t)/di; e = 1-(1-x)**3*(1+3*x) if x < 1 else 1.; return (s0+v*(s-t))*(1-e) + _cam(S0, s)*e - _extra(S0, s)
    _splice(B, 'pos', t, t+di, f)
def match(A, LA, B, LB, t, di=1.3):
    """same object, new framing: camera B starts where LB covers exactly the pixels LA covered, then glides to its own path."""
    pa, wa = _pt(LA, t); ca = _cam(A, t); k = ZOOM/(pa[2]-ca[2]); sx, sy, sw = (pa[0]-ca[0])*k, (pa[1]-ca[1])*k, wa*k; pb, wb = _pt(LB, t); d = ZOOM*wb/sw; join(A, B, t, di, [pb[0]-sx*d/ZOOM, pb[1]-sy*d/ZOOM, pb[2]-d])
def carry(A, B, L, t, do=.9, frm=(1500, 0, 0), e='smooth', op=None, n=60, **k):
    """an object of scene B arrives early, over scene A, and is in exactly the same place on screen when the cut comes. frm = where it comes from, in screen px (x, y) and depth."""
    link(t, 'carry'); q = {a: b for a, b in L.items() if a not in ('dx', 'dy', 'dz', 'in', 'out', 'sway')}; r = math.radians(-_rz(B, t)); p = np.array(val(L['pos'], t), float); kk = (p[2]+ZOOM)/ZOOM
    for i, a in enumerate(('dx', 'dy', 'dz')):
        if a in L: p[i] += val(L[a], t)*(kk if i < 2 else 1)
    if L.get('sway'): a, fq, sd = L['sway']; p = p + [a*wig(t, fq, sd), a*.6*wig(t, fq*.8, sd+2), 0]
    d = p - _cam(B, t); d = np.array([d[0]*math.cos(r)-d[1]*math.sin(r), d[0]*math.sin(r)+d[1]*math.cos(r), d[2]]); P = []
    for s in np.linspace(t-do, t+1/30, int((do+1/30)*n)+1):
        x = min(1., (s-t+do)/do); u = 1-ease(x, e); g = d + np.array([frm[0]*d[2]/ZOOM, frm[1]*d[2]/ZOOM, frm[2]])*u; P.append([float(s), (_cam(A, min(s, t))+g).tolist(), 'linear'])
    ro = val(L.get('rot', 0.), t); ro = [0, 0, float(ro)] if np.ndim(ro) == 0 else [float(x) for x in ro]; q.update(pos=P, rot=[ro[0], ro[1], ro[2]-_rz(B, t)+_rz(A, t)], **k); q['in'] = t-do
    if isinstance(L.get('scale'), list): q['scale'] = val(L['scale'], t)
    if isinstance(L.get('opacity'), list): q['opacity'] = val(L['opacity'], t)
    if op: q['opacity'] = [[t-do, 0, 'linear'], [t-do+op, val(L.get('opacity', 1.), t), 'soft']]
    A['layers'].append(q); return q
def inside(L, src, u, v, frac, t0=None, t1=None, dz=-3, **k):
    """a small stand-in placed on a point of layer L (for example a heap of coins on the opening of a sack) so that dive() has the same picture on both sides"""
    iw, ih = _size(L); w = L['w']; p = list(L['pos']); q = dict(type='image', src=TEX[0]+src+'.png', pos=[p[0]+(u-.5)*w, p[1]+(v-.5)*w*ih/iw, p[2]+dz], w=w*frac, **{a: L[a] for a in ('dx', 'dy', 'dz') if a in L}, **k)
    if t0 is not None: q['opacity'] = [[t0, 0. if t1 > t0 else 1., 'linear'], [t1, 1., 'soft']] if t1 > t0 else [[t1, 1., 'linear'], [t0, 0., 'soft']]; q['in' if t1 > t0 else 'out'] = t0
    return q

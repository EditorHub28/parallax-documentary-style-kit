"""Authoring helpers. Everything is composed in SCREEN pixels at the rest camera, then pushed to its depth."""
import json, math, os, random
from PIL import ImageFont
from render import place, font, wig, ease, ZOOM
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
def rise(L, t, dist=120, d=.45, out=None, od=.22, e='land', fade=.16, blur=14, odist=0):
    """in: moves up out of the layer in front while it sharpens. out: sinks or fades."""
    L['in'] = t-.02; L['dy'] = [[t, dist, 'linear'], [t+d, 0, e]]; L['opacity'] = [[t, 0, 'linear'], [t+fade, 1, 'soft']]; L['blur'] = [[t, blur, 'linear'], [t+d*.7, 0, 'soft']]
    if out: L['out'] = out+od; L['opacity'] += [[out, 1, 'linear'], [out+od, 0, 'soft']]; L['dy'] += [[out, 0, 'linear'], [out+od, odist, 'launch']] if odist else []
    return L
def slam(L, t, d=.16, s0=1.9, out=None, od=.15):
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
def truck(A, B, t, axis='dx', dist=620, sgn=1, do=.30, di=.55, occ='occl', occ_z=-1010, occ_w=2300, bright=1.):
    """hidden cut: camera A accelerates sideways, a dark near object crosses the lens, camera B brakes in the same direction."""
    A['t1'] = B['t0'] = t; prev = A['camera'].get(axis) or []; prev = prev if prev and isinstance(prev[0], list) else []   # keep the braking keys of the cut before this one
    if prev and prev[-1][0] > t-do: gap = max(.02, t-prev[0][0]); k = gap/(prev[-1][0]-prev[0][0]+do); prev = [[prev[0][0]+(x[0]-prev[0][0])*k]+list(x[1:]) for x in prev]; do *= k   # short shot: squeeze both moves to fit
    A['camera'][axis] = prev + [[t-do, 0, 'linear'], [t, sgn*dist, 'cont_in']]; B['camera'][axis] = [[t, -sgn*dist, 'linear'], [t+di, 0, 'cont_out']]
    if occ:
        for S, x in ((A, sgn*dist), (B, -sgn*dist)):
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
            h = s.lower().strip('?') in hot; c = ((178, 62, 10) if dk else hotc) if h else ((20, 44, 26) if dk else color)
            q = text(s, 0, X+ww/2, yy, 10, SANS, wght=700, color=list(c), **({} if dk else dict(shade=shade))); q['size'] = size; q['scale'] = 1.
            asc, desc = f.getmetrics(); pad = int(size*.45)+8; q['anchor'] = [.5, (pad+asc*.62)/(asc+desc+2*pad)]; t = w['s']-.04
            q.update({'in': t, 'out': b, 'dy': [[t, 16, 'linear'], [t+.16, 0, 'land']], 'opacity': [[t, 0, 'linear'], [t+.09, 1, 'soft'], [b-.07, 1, 'linear'], [b, 0, 'soft']], 'nomb': True, 'hud': True}); L.append(q); X += ww+sp
    return L

"""One-take helpers: one world, one camera path. Plan the path first, then stand the pictures along it.

Speed is what the eye calls smooth or not. Every move here is a minimum-jerk step (speed AND acceleration are zero at both ends),
and the next move starts before the last one has stopped, so the camera is never yanked and never parked."""
import os, math, random, json
import numpy as np, cv2
from dsl import *
def J(t, a=0., d=1.): u = min(1., max(0., (t-a)/d)); return u*u*u*(10-15*u+6*u*u)
def curve(f, a, b, hz=60): return [[a+i/hz, (lambda v: list(v) if isinstance(v, (tuple, list)) else v)(f(a+i/hz)), 'linear'] for i in range(int(round((b-a)*hz))+1)]
def fills(w, z=0.): """camera distance at which a layer of world width w at depth z fills the frame exactly"""; return ZOOM*w/W - z
KEYS = ('x', 'y', 'd', 'roll', 'tilt', 'focus', 'ap')
class Path:
    """Path(dict(x=, y=, d=), [(start, length, dict(what changes)), ...], alive=(t_in, t_out))
    x, y = point the camera looks at. d = distance to the z = 0 plane (1500 = 100 %). tilt < 0 looks down. focus = depth that is sharp. ap = blur strength.
    alive: outside this window the idle drift is off, so the first and last frame land exactly where a hand-over needs them."""
    def __init__(s, start, moves, alive=(-1e9, 1e9), drift=(16., 8.), breath=.085):
        s.a = dict(dict(x=540., y=960., d=1500., roll=0., tilt=0., focus=0., ap=9.), **start); s.mv = sorted(moves, key=lambda m: m[0]); s.alive, s.drift, s.breath = alive, drift, breath; s.stops = [s.a]
        for _, _, b in s.mv: s.stops.append(dict(s.stops[-1], **b))
    def at(s, t):
        v = dict(s.a)
        for (t0, l, _), p, b in zip(s.mv, s.stops, s.stops[1:]):
            k = J(t, t0, l); u = min(1., max(0., (t-t0)/l)); bell = (4*u*(1-u))**3
            for q in KEYS: v[q] = v[q]*(b[q]/p[q])**k*math.exp(s.breath*bell*min(1., math.hypot(b['x']-p['x'], b['y']-p['y'])/1400)) if q == 'd' else v[q]+(b[q]-p[q])*k   # long slides pull back a little in the middle
        g = J(t, s.alive[0], 1.4)*(1-J(t, s.alive[1]-1.4, 1.4)) if s.alive[0] > -1e8 else 1.; k = g*v['d']/1500
        v['x'] += k*s.drift[0]*math.sin(t*.83); v['y'] += k*s.drift[1]*math.sin(t*.71+1); v['d'] *= 1-.02*g*math.sin(t*.9); return v
    def camera(s, a, b):
        P = [(a+i/60, s.at(a+i/60)) for i in range(int(round((b-a)*60))+7)]
        return dict(pos=[[t, [v['x'], v['y'], -v['d']], 'linear'] for t, v in P], rot=[[t, [v['tilt'], 0., v['roll']], 'linear'] for t, v in P], focus=[[t, v['focus'], 'linear'] for t, v in P], aperture=[[t, v['ap'], 'linear'] for t, v in P], hand=0.)
    def check(s, end=None):
        """what is wrong with the path before anything is drawn"""
        bad = []; e = [m[0]+m[1] for m in s.mv]
        for i, (t0, l, b) in enumerate(s.mv):
            p, q = s.stops[i], s.stops[i+1]; pk = 1.875/l*math.hypot(q['x']-p['x'], q['y']-p['y'])/((p['d']+q['d'])/2)*ZOOM/W*100
            if l < 1.2: bad.append(f'move at {t0} s takes {l} s: under 1.2 s it reads as a jolt')
            if pk > 190: bad.append(f'move at {t0} s peaks near {pk:.0f} % of the frame per second: bring the two stops closer or give it more time')
            if i and t0-e[i-1] > 2.6: bad.append(f'nothing big moves from {e[i-1]:.1f} to {t0} s: bring something in or start the next move earlier')
        return bad
def from_cam(v): """the camera of a stop, for img(..., cam=) and text(..., cam=): lay a frame out in screen pixels as seen from that stop"""; return (v['x'], v['y'], -v['d'])

# ---------- one long set ----------
def even_light(src, out, amount=.7, level=46., spread=190, spots=()):
    """takes most of the light and shadow out of a picture so that copies can stand side by side. spots = [(u, v, radius, gain)] puts chosen light back"""
    a = cv2.imread(src, cv2.IMREAD_UNCHANGED); al = a[..., 3:] if a.shape[2] == 4 else None; f = a[..., :3].astype(np.float32); h, w = f.shape[:2]; q = cv2.resize(f.mean(2), (max(8, w//16), max(8, h//16)), interpolation=cv2.INTER_AREA); l = cv2.resize(cv2.GaussianBlur(q, (0, 0), spread/16, borderType=cv2.BORDER_REFLECT), (w, h))
    f *= ((level/np.maximum(l, 7))**amount)[..., None]; g = np.full((h, w), .8 if spots else 1., np.float32); x, y = np.linspace(0, 1, w)[None], np.linspace(0, 1, h)[:, None]
    for u, v, r, k in spots: g = g + k*np.exp(-((x-u)/r)**2-((y-v)/(r*w/h*1.3))**2)
    f = np.clip(f*g[..., None], 0, 255).astype(np.uint8); cv2.imwrite(out, f if al is None else np.dstack([f, al]))
def long_wall(src, out, n=3, overlap=.28, crop=(0., 1.), mirror=False):
    """one wide wall from n copies with soft joins. crop = part of the height to use. Returns width / height of the result"""
    a = cv2.imread(src)[..., :3].astype(np.float32); h = a.shape[0]; a = a[int(crop[0]*h):int(crop[1]*h)]; h, w = a.shape[:2]; ov = int(w*overlap); T = n*(w-ov)+ov; o = np.zeros((h, T, 3), np.float32); k = np.zeros((1, T, 1), np.float32); u = (np.arange(ov)+.5)/ov; s = (u*u*(3-2*u)).astype(np.float32)
    for i in range(n):
        r = np.ones(w, np.float32); r[:ov] = 1 if i == 0 else s; r[w-ov:] = 1 if i == n-1 else s[::-1]; r = r[None, :, None]; x = i*(w-ov); o[:, x:x+w] += (a[:, ::-1] if mirror and i % 2 else a)*r; k[:, x:x+w] += r
    cv2.imwrite(out, np.clip(o/k, 0, 255).astype(np.uint8)); return T/h
def cut_floor(src, out, z_back=870., z_front=-1050., n=12, over=34.):
    """cuts a picture of a table top (top edge = far edge) into short strips. A single long floor vanishes the moment its front edge passes the lens; short strips do not"""
    a = cv2.imread(src); h = a.shape[0]; D = z_back-z_front; d = D/n; os.makedirs(os.path.dirname(out) or '.', exist_ok=True); S = []
    for j in range(n): zb = z_back-d*j; zf = max(z_front, zb-d-over); cv2.imwrite(f'{out}_{j:02d}.png', a[int((z_back-zb)/D*h):max(int((z_back-zb)/D*h)+2, int((z_back-zf)/D*h))]); S.append((zb, zf))
    json.dump(S, open(out+'.json', 'w')); return S
def floor(out, x, y, w, maxblur=14, **k):
    """the strips as layers. x = middle, y = height of the table top, w = width of the whole floor"""
    return [dict(type='image', src=f'{out}_{j:02d}.png', pos=[x, y, (zb+zf)/2], w=float(w), stretch=float(zb-zf), rot=[-90, 0, 0], z=zb+8, maxblur=maxblur, **k) for j, (zb, zf) in enumerate(json.load(open(out+'.json')))]
def stand(src, x, y, w, z=0., **k):
    """a cutout standing on the floor: y is the floor, the picture's bottom edge rests on it"""
    return dict(type='image', src=TEX[0]+src+('' if '.' in src else '.png'), pos=[x, y, z], w=w, anchor=[.5, 1.], **k)
def fly(L, to, t, d=.95, scale=.15, arc=60, fade=.16):
    """sends a layer to another place in the world on one smooth curve and lets it go there: a page into a drawer, a coin into a purse"""
    p = L['pos']; x, y, z = p; P = [[t-1e-3, [x, y, z], 'linear']]
    for i in range(int(d*60)+1): k = J(i/60, 0, d); P.append([t+i/60, [x+(to[0]-x)*k, y+(to[1]-y)*k-arc*math.sin(math.pi*k), z+(to[2]-z)*k], 'linear'])
    L.update(pos=P, scale=[[t, 1., 'linear'], [t+d, scale, 'smooth']], opacity=[[t+d-fade, 1, 'linear'], [t+d, 0, 'soft']], out=t+d); return L
def flight(srcs, a, b, t, d=1.75, n=20, gap=.042, size=(110, 170), arc=(330, 720), near=(-420, -60), spread=(170, 40, 120, 190), seed=3):
    """small things leave a and arrive at b ahead of the camera. They pull the eye, and the camera, to the next stop"""
    r = random.Random(seed); L = []
    for i in range(n):
        s = t+gap*i; l = d+r.uniform(-.1, .15); p = [a[0]+r.uniform(-1, 1)*spread[0], a[1]+r.uniform(-1, 1)*spread[1], a[2]]; q = [b[0]+r.uniform(-1, 1)*spread[2], b[1]+r.uniform(-1, 1)*spread[3], b[2]]; h, zz = r.uniform(*arc), r.uniform(*near); P = []
        for j in range(int(l*60)+2): k = J(j/60, 0, l); P.append([s+j/60, [p[0]+(q[0]-p[0])*k, p[1]+(q[1]-p[1])*k-h*math.sin(math.pi*k), p[2]+(q[2]-p[2])*k+(zz-p[2])*math.sin(math.pi*k)], 'linear'])
        L.append(dict(type='image', src=TEX[0]+srcs[i % len(srcs)]+'.png', pos=P, w=r.uniform(*size), rot=r.uniform(0, 360), spin=[r.uniform(-60, 60), r.uniform(-60, 60), r.uniform(-90, 90)], opacity=[[s, 0, 'linear'], [s+.15, 1, 'soft'], [s+l-.22, 1, 'linear'], [s+l, 0, 'soft']], **{'in': s, 'out': s+l}))
    return L
def picture(folder, pos, w, t0, hold=True, fps=30, **k):
    """the frames made by wake.py, as a picture that hangs or lies in the set. hold: the last frame stays"""
    F = sorted(f for f in os.listdir(folder) if f[0].isdigit()); n = len(F); e = os.path.splitext(F[0])[1]; L = [dict(type='video', src=f'{folder}/%03d{e}', frames=n, rate=fps, t0=t0-.01, pos=list(pos), w=w, dof=False, **dict({'in': t0-1e-3, 'out': t0+(n-.4)/fps}, **k))]
    return L+([dict(type='image', src=f'{folder}/{F[-1]}', pos=list(pos), w=w, dof=False, **dict(k, **{'in': t0+(n-.4)/fps}))] if hold else [])
NEUTRAL = dict(bloom=0., contrast=1., vignette=0.)      # grade of the scene that RECEIVES a baked picture. Anything else shows a jump at the hand-over

#!/usr/bin/env python3
"""
render.py <scene.py|scene.json> <out.mp4> [--scale .5] [--from S --to S] [--check] [--stills t1,t2,.. --sheet x.jpg]

2.5D parallax renderer. Same model as After Effects: flat layers in real 3D space, perspective camera (zoom 1500 px,
about 50 mm), per-layer depth of field and 180 degree motion blur, keyframes eased by out/in influence.
World units are pixels of a 1080x1920 comp. z = 0 is 100 %. z+ is farther. Camera rests at [540, 960, -1500].

scene = {fps, size, dur, scenes: [{t0, t1, camera, layers, grade, vignette, grain, bloom}], overlay: [layers]}
"""
import sys, os, json, math, subprocess, argparse, importlib.util, multiprocessing as mp
import numpy as np, cv2
from numba import njit
from PIL import Image, ImageDraw, ImageFont
cv2.setNumThreads(0)   # must be set before the fork or the workers deadlock
W, H, ZOOM = 1080, 1920, 1500.0
Image.MAX_IMAGE_PIXELS = None

# ---------- easing: AE influence pairs (out of previous key, into this key), zero speed at both ends ----------
EASE = dict(linear=None, smooth=(50, 50), soft=(33, 33), glide=(65, 65), drift=(20, 80), whip=(80, 85), land=(10, 90), launch=(85, 10),
            pop=(.18, 1.32, .38, 1.0), inout=(50, 50), hold='hold', cont_in=(.7, 0, 1, .75), cont_out=(0, .25, .3, 1))
def bez(x, p):
    x1, y1, x2, y2 = p
    if x <= 0: return 0.
    if x >= 1: return 1.
    lo, hi = 0., 1.
    for _ in range(26):
        u = (lo + hi) / 2; bx = 3*(1-u)**2*u*x1 + 3*(1-u)*u*u*x2 + u**3
        if bx < x: lo = u
        else: hi = u
    return 3*(1-u)**2*u*y1 + 3*(1-u)*u*u*y2 + u**3
def ease(x, e):
    p = EASE.get(e, e) if isinstance(e, str) else e
    if p is None: return min(1., max(0., x))
    if p == 'hold': return 0. if x < 1 else 1.
    if len(p) == 2: p = (p[0]/100, 0., 1 - p[1]/100, 1.)
    return bez(x, p)
def val(v, t):
    """constant, or [[t, value, ease], ...]"""
    if isinstance(v, (int, float)): return float(v)
    if not (isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple))): return np.array(v, float)
    if t <= v[0][0]: r = v[0][1]
    elif t >= v[-1][0]: r = v[-1][1]
    else:
        if len(v) > 24:      # baked camera paths have thousands of keys: find the pair by halving
            lo, hi = 0, len(v)-1
            while hi-lo > 1: m = (lo+hi)//2; lo, hi = (lo, m) if v[m][0] >= t else (m, hi)
            v = v[lo:hi+1]
        for a, b in zip(v, v[1:]):
            if a[0] <= t <= b[0]:
                k = ease((t - a[0]) / max(1e-6, b[0] - a[0]), b[2] if len(b) > 2 else 'glide')
                A, B = np.array(a[1], float), np.array(b[1], float); r = A + (B - A) * k; break
    return float(r) if np.ndim(r) == 0 else np.array(r, float)
def wig(t, f, seed):
    return sum(math.sin(2*math.pi*f*m*t + seed*k) * g for m, k, g in ((1, 1.7, .55), (1.83, 3.1, .3), (2.9, 5.3, .15)))

# ---------- textures ----------
TEX = {}
def pyramid(a):
    """a: straight RGBA uint8 -> premultiplied mip chain"""
    f = a.astype(np.float32); f[..., :3] *= f[..., 3:] / 255; a = np.clip(f + .5, 0, 255).astype(np.uint8)
    P = [a]
    while min(P[-1].shape[:2]) > 24: P.append(cv2.resize(P[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    return P
def tex(src):
    if src in TEX: return TEX[src]
    im = np.array(Image.open(src).convert('RGBA')); TEX[src] = pyramid(im); return TEX[src]
def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght:
        try: f.set_variation_by_axes([wght])
        except Exception: pass
    return f
def text_tex(L):
    key = ('txt', L['text'], L['font'], L['size'], str(L.get('color')), str(L.get('glow')), L.get('track', 0), L.get('wght'), str(L.get('shade')), str(L.get('box')), L.get('outline', 0))
    if key in TEX: return key
    s = L.get('ss', 1.0); f = font(L['font'], int(L['size']*s), L.get('wght')); tr = L.get('track', 0)*L['size']*s
    asc, desc = f.getmetrics(); x = 0; adv = []
    for i, c in enumerate(L['text']):
        adv.append(x); x += (f.getlength(L['text'][i:i+2]) - f.getlength(L['text'][i+1:i+2]) if i+1 < len(L['text']) else f.getlength(c)) + tr
    pad = int(L['size']*s*.45) + 8; w = int(x) + 2*pad; h = asc + desc + 2*pad
    m = Image.new('L', (w, h), 0); d = ImageDraw.Draw(m)
    for c, ax in zip(L['text'], adv): d.text((pad+ax, pad), c, font=f, fill=255, stroke_width=int(L.get('outline', 0)))
    m = np.array(m).astype(np.float32)/255; col = np.array(L.get('color', [255, 255, 255]), np.float32); out = np.zeros((h, w, 4), np.float32)
    def over(o, c, a):
        A = a + o[..., 3]*(1-a); 
        o[..., :3] = np.where(A[..., None] > 1e-4, (c*a[..., None] + o[..., :3]*(o[..., 3]*(1-a))[..., None])/np.maximum(A, 1e-4)[..., None], c); o[..., 3] = A
    if L.get('box'):
        b = Image.new('L', (w, h), 0); q = int(pad*.42); ImageDraw.Draw(b).rounded_rectangle([pad-q*1.4, pad-q*.2, w-pad+q*1.4, h-pad+q*.2], radius=int(L.get('radius', 6)), fill=255)
        over(out, np.array(L['box'][:3], np.float32), np.array(b).astype(np.float32)/255*(L['box'][3]/255 if len(L['box']) > 3 else 1))
    if L.get('shade'):  # soft dark halo for legibility
        over(out, np.zeros(3, np.float32), np.clip(cv2.GaussianBlur(m, (0, 0), L['size']*s*.09)*L['shade'], 0, 1))
    if L.get('glow'):
        r, amt = L['glow'][:2]; gc = np.array(L['glow'][2] if len(L['glow']) > 2 else col, np.float32)
        over(out, gc, np.clip(cv2.GaussianBlur(m, (0, 0), r*s)*amt, 0, 1))
    over(out, col, m); out[..., 3] *= 255
    TEX[key] = pyramid(np.clip(out, 0, 255).astype(np.uint8)); L['_pad'] = pad; return key

# ---------- maths ----------
def rot(r):
    rx, ry, rz = [math.radians(a) for a in r]
    X = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    return Z @ Y @ X
def cam_at(C, t, t0):
    p = np.array(val(C.get('pos', [540, 960, -1500]), t), float); r = np.array(val(C.get('rot', [0, 0, 0]), t), float)
    for i, q in enumerate(('dx', 'dy', 'dz')):
        if q in C: p[i] += val(C[q], t)
    p = p + np.array(C.get('drift', [0, 0, 0]), float) * (t - t0)
    a = C.get('hand', 1.0)
    if a: p = p + a*np.array([5.*wig(t, .23, 1.3), 4.*wig(t, .19, 2.9), 0]); r = r + a*np.array([.05*wig(t, .21, 4.1), .06*wig(t, .17, 5.2), .10*wig(t, .15, .7)])
    s = val(C.get('shake', 0.), t)
    if s: p = p + s*np.array([14*wig(t, 9, 1.1), 14*wig(t, 8, 2.3), 0]); r = r + np.array([0, 0, .5*s*wig(t, 7, 3.7)])
    return p, rot(r), val(C.get('zoom', ZOOM), t)
def place(z, sx, sy, sw, cam=(540, 960, -1500), zoom=ZOOM):
    """world pos and world width so a layer at depth z sits at screen (sx, sy) with screen width sw, seen from cam"""
    k = (z - cam[2]) / zoom; return [cam[0] + (sx - W/2)*k, cam[1] + (sy - H/2)*k, z], sw*k

@njit(cache=True, fastmath=True)
def comp(dst, src, x0, y0, op, br, mode):
    h, w = src.shape[:2]
    for y in range(h):
        for x in range(w):
            a = src[y, x, 3]
            if a <= 0 and mode != 1: continue
            a = a * op / 255.; d = dst[y+y0, x+x0]
            if mode == 0:
                for c in range(3): d[c] = d[c]*(1-a) + src[y, x, c]*op*br[c]
                d[3] = d[3] + (1 - d[3])*a
            elif mode == 1:   # add
                for c in range(3): d[c] += src[y, x, c]*op*br[c]
            elif mode == 2:   # screen
                for c in range(3):
                    s = min(255., src[y, x, c]*op*br[c]); d[c] = 255. - (255.-min(255., d[c]))*(255.-s)/255.
            else:             # multiply
                for c in range(3): d[c] = d[c]*((1-a) + src[y, x, c]*op*br[c]/255.)
MODE = dict(normal=0, add=1, screen=2, multiply=3)

class Renderer:
    def __init__(s, S, scale):
        s.S, s.k = S, scale; s.w, s.h = int(W*scale)//2*2, int(H*scale)//2*2; s.fps = S.get('fps', 30); s.noise = None
    def layer_tex(s, L, t):
        ty = L.get('type', 'image')
        if ty == 'text': return TEX[text_tex(L)]
        if ty == 'video':
            n = L['frames']; i = int((t - L.get('t0', 0))*L.get('rate', 24) + L.get('offset', 0)) % n; return tex(L['src'] % i)
        if ty == 'draw': return s.draw(L, t)
        return tex(L['src'])
    def draw(s, L, t):
        p = max(0., min(1., val(L['progress'], t))); w, h = L['canvas']; ss = 2; im = np.zeros((h*ss, w*ss), np.uint8)
        P = np.array(L['path'], float)*ss; seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; tot = seg[-1]*p
        q = [i for i in range(len(P)) if seg[i] <= tot]; pts = P[q]
        if len(q) < len(P) and len(q):
            i = q[-1]; f = (tot - seg[i])/max(1e-6, seg[i+1]-seg[i]); pts = np.vstack([pts, P[i] + (P[i+1]-P[i])*f])
        if p > 0 and len(pts) > 1:
            for i in range(len(pts)-1):
                u = i/len(P); th = L.get('width', 8)*ss*(.78 + .32*math.sin(3.1*u*math.pi + 1))
                cv2.line(im, tuple(np.int32(pts[i]*16)), tuple(np.int32(pts[i+1]*16)), 255, max(1, int(th)), cv2.LINE_AA, 4)
        a = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); out = np.zeros((h, w, 4), np.uint8); out[..., :3] = L.get('color', [200, 30, 25]); out[..., 3] = a
        return pyramid(out)
    def hom(s, L, t, cam, P, hud):
        th, tw = P[0].shape[:2]; pos = np.array(val(L['pos'], t), float)
        kk = 1. if hud else (pos[2] + ZOOM)/ZOOM      # dx/dy are given in screen pixels at the rest camera
        for i, q in enumerate(('dx', 'dy', 'dz')):
            if q in L: pos[i] += val(L[q], t)*(kk if i < 2 else 1)
        if L.get('sway'): a, f, sd = L['sway']; pos = pos + np.array([a*wig(t, f, sd), a*.6*wig(t, f*.8, sd+2), 0])
        sc = val(L.get('scale', 1.), t); base = L['w']/tw if L.get('w') else 1./L.get('ss', 1.); sc = sc*base
        r = val(L.get('rot', [0, 0, 0]), t); r = [0, 0, r] if np.ndim(r) == 0 else list(r)
        if L.get('spin'): r = [a + b*(t - L.get('in', 0)) for a, b in zip(r, L['spin'])]
        ax, ay = L.get('anchor', [.5, .5]); R = rot(r); C, Rc, zm = cam if not hud else (np.array([W/2, H/2, -ZOOM]), np.eye(3), ZOOM)
        M = Rc.T @ R; T = Rc.T @ (pos - C); fl = -1 if L.get('flip') else 1
        sy = L['stretch']/th if L.get('stretch') else sc
        A = np.stack([M[:, 0]*sc*fl, M[:, 1]*sy, T - M[:, 0]*sc*fl*ax*tw - M[:, 1]*sy*ay*th], 1)
        K = np.array([[zm, 0, W/2], [0, zm, H/2], [0, 0, 1]]); return K @ A, T[2], sc*zm/max(1, T[2])
    def draw_layer(s, dst, L, t, sc, shutter):
        hud = L.get('hud'); op = val(L.get('opacity', 1.), t)
        if L.get('flick'): a, f, sd = L['flick']; op *= 1 + a*wig(t, f, sd)
        if op <= .003: return
        if L.get('type') == 'particles': return s.particles(dst, L, t, sc, op, shutter)
        if L.get('type') == 'lens': return s.lens(dst, L, t, sc)
        P = s.layer_tex(L, t); C = sc['camera']; th, tw = P[0].shape[:2]
        cs = np.array([[0, 0, 1], [tw, 0, 1], [tw, th, 1], [0, th, 1]], float).T
        def corners(tt):
            Hm, z, mag = s.hom(L, tt, cam_at(C, tt, sc['t0']), P, hud); q = Hm @ cs; return Hm, z, mag, q
        Hm, z, mag, q = corners(t)
        if q[2].min() < 14: return
        c0 = (q[:2]/q[2]).T; n = 1
        if shutter and not L.get('nomb'):
            a, b = corners(t - shutter/2)[3], corners(t + shutter/2)[3]
            if a[2].min() < 8 or b[2].min() < 8: a = b = q
            d = np.abs((a[:2]/a[2]) - (b[:2]/b[2])).max()*s.k; n = int(np.clip(math.ceil(d/3.5), 1, 24))
        # depth of field
        bl = val(L.get('blur', 0.), t)
        if not hud and L.get('dof', True):
            zf = val(C.get('focus', 0.), t) - cam_at(C, t, sc['t0'])[0][2]; ap = val(C.get('aperture', 14.), t); bl = math.hypot(bl, min(L.get('maxblur', 60), ap*abs(1 - zf/max(z, 14.))))
        bl *= s.k; red = 1 if bl < 5 else 2 if bl < 12 else 4 if bl < 30 else 8; pad = 3*bl + 2
        if n == 1: x0, y0, x1, y1 = c0[:, 0].min(), c0[:, 1].min(), c0[:, 0].max(), c0[:, 1].max()
        else:
            aa = np.vstack([(a[:2]/a[2]).T, (b[:2]/b[2]).T, c0]); x0, y0, x1, y1 = aa[:, 0].min(), aa[:, 1].min(), aa[:, 0].max(), aa[:, 1].max()
        x0, y0, x1, y1 = [v*s.k for v in (x0, y0, x1, y1)]
        x0, y0, x1, y1 = max(-pad, x0-pad), max(-pad, y0-pad), min(s.w+pad, x1+pad), min(s.h+pad, y1+pad)
        if x1 <= x0 or y1 <= y0 or x0 > s.w or y0 > s.h or x1 < 0 or y1 < 0: return
        x0, y0 = math.floor(x0/red)*red, math.floor(y0/red)*red; rw, rh = max(1, math.ceil((x1-x0)/red)), max(1, math.ceil((y1-y0)/red))
        e = mag*s.k/red; lv = 0
        while lv+1 < len(P) and e*2**(lv+1) <= 1.05: lv += 1
        T = P[lv]; f = np.diag([tw/T.shape[1], th/T.shape[0], 1.]); V = np.array([[s.k/red, 0, -x0/red], [0, s.k/red, -y0/red], [0, 0, 1]])
        Fc = np.array([[1, 0, .5], [0, 1, .5], [0, 0, 1.]]); Fi = np.array([[1, 0, -.5], [0, 1, -.5], [0, 0, 1.]])
        fl = cv2.INTER_CUBIC if e*2**lv > 1.3 else cv2.INTER_LINEAR
        bm = cv2.BORDER_CONSTANT
        def warp(tt, Hq=None):
            Hq = Hm if Hq is None else Hq; return cv2.warpPerspective(T, Fi @ V @ Hq @ f @ Fc, (rw, rh), flags=fl, borderMode=bm)
        if n == 1: im = warp(t)
        else:
            acc = np.zeros((rh, rw, 4), np.float32)
            for i in range(n): cv2.accumulate(warp(0, corners(t + shutter*((i+.5)/n - .5))[0]), acc)
            im = acc/n
        if bl > .4: im = cv2.GaussianBlur(im, (0, 0), bl/red, borderType=cv2.BORDER_CONSTANT)
        if red > 1:
            im = cv2.resize(im, (rw*red, rh*red), interpolation=cv2.INTER_LINEAR if red < 4 else cv2.INTER_CUBIC)
            if red >= 4: im = np.clip(im, 0, 255) if im.dtype != np.uint8 else im
        X0, Y0 = max(0, x0), max(0, y0); X1, Y1 = min(s.w, x0+im.shape[1]), min(s.h, y0+im.shape[0])
        if X1 <= X0 or Y1 <= Y0: return
        im = im[int(Y0-y0):int(Y1-y0), int(X0-x0):int(X1-x0)].astype(np.float32)
        b = val(L.get('bright', 1.), t); br = np.array([b]*3 if np.ndim(b) == 0 else b, np.float32)
        if L.get('bflick'): a, fq, sd = L['bflick']; br = br*(1 + a*wig(t, fq, sd))
        comp(dst, im, int(X0), int(Y0), float(op), br.astype(np.float32), MODE[L.get('blend', 'normal')])
    def lens(s, dst, L, t, sc):
        """magnifies whatever is already drawn below it: a real loupe"""
        C, Rc, zm = cam_at(sc['camera'], t, sc['t0']); p = np.array(val(L['pos'], t), float); k = (p[2] + ZOOM)/ZOOM
        for i, q in enumerate(('dx', 'dy')):
            if q in L: p[i] += val(L[q], t)*k
        q = Rc.T @ (p - C); cx, cy = (q[0]/q[2]*zm + W/2)*s.k, (q[1]/q[2]*zm + H/2)*s.k; r = L['radius']*zm/q[2]*s.k; m = L.get('mag', 1.6)
        x0, x1, y0, y1 = [int(v) for v in (max(0, cx-r-2), min(s.w, cx+r+3), max(0, cy-r-2), min(s.h, cy+r+3))]
        if x1 <= x0 or y1 <= y0: return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); d = np.hypot(xx-cx, yy-cy)/r; f = 1/m + (1-1/m)*np.clip(d, 0, 1)**4
        im = cv2.remap(dst, (cx + (xx-cx)*f).astype(np.float32), (cy + (yy-cy)*f).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT); a = np.clip((1-d)*r/1.5, 0, 1)[..., None]; dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1]*(1-a) + im*a*np.array([1.06, 1.05, 1.02, 1], np.float32)
    def particles(s, dst, L, t, sc, op, shutter):
        rng = np.random.default_rng(L.get('seed', 1)); n = L['n']; bx = np.array(L['box'], float); v = np.array(L['vel'], float)
        p0 = rng.uniform(bx[0], bx[1], (n, 3)); sp = rng.uniform(.5, 1.5, (n, 1)); ph = rng.uniform(0, 6.28, (n, 2)); sz = L['size']*rng.uniform(.35, 1.4, n)**1.6
        C, Rc, zm = cam_at(sc['camera'], t, sc['t0']); C2, Rc2, _ = cam_at(sc['camera'], t - (shutter or 1/60), sc['t0'])
        def at(tt, C, Rc):
            p = p0 + v*sp*(tt - sc['t0'] + 5); p = bx[0] + np.mod(p - bx[0], bx[1] - bx[0]); tb = L.get('turb', 30)
            p[:, 0] += tb*np.sin(ph[:, 0] + tt*1.9*sp[:, 0]); p[:, 1] += tb*.5*np.sin(ph[:, 1] + tt*1.3)
            q = (p - C) @ Rc; return q[:, :2]/np.maximum(q[:, 2:], 1)*zm*s.k + [s.w/2, s.h/2], q[:, 2]
        a, z = at(t, C, Rc); b, _ = at(t - (shutter or 1/60), C2, Rc2); col = np.array(L['color'], np.float32)
        zf = val(sc['camera'].get('focus', 0.), t) - C[2]; ap = val(sc['camera'].get('aperture', 14.), t); lay = np.zeros((s.h, s.w), np.float32)
        for i in range(n):
            if z[i] < 120: continue
            r = sz[i]*zm/z[i]*s.k; bl = min(26, ap*abs(1 - zf/z[i])*.7)*s.k; R = math.hypot(r, bl); x, y = a[i]
            if not (-R*3 < x < s.w+R*3 and -R*3 < y < s.h+R*3) or np.abs(a[i]-b[i]).max() > L.get('maxstreak', 400)*s.k: continue
            I = (r*r + .25)/(R*R + .25)*(.55 + .45*math.sin(t*(7+5*sp[i, 0]) + ph[i, 0])) if L.get('twinkle') else (r*r+.25)/(R*R+.25)
            if R < 3:
                m = lay; cv2.line(m, (int(b[i][0]*8), int(b[i][1]*8)), (int(x*8), int(y*8)), float(m[int(np.clip(y, 0, s.h-1)), int(np.clip(x, 0, s.w-1))] + I), max(1, int(R*1.3)), cv2.LINE_AA, 3)
            else:
                e = int(R*1.5)+2; X, Y = int(x), int(y); xa, xb, ya, yb = max(0, X-e), min(s.w, X+e+1), max(0, Y-e), min(s.h, Y+e+1)
                if xb <= xa or yb <= ya: continue
                yy, xx = np.mgrid[ya:yb, xa:xb]; d = np.hypot(xx-x, yy-y); lay[ya:yb, xa:xb] += np.clip((R - d)/max(1.5, R*.45), 0, 1)*I
        if L.get('halo'): lay = lay + cv2.resize(cv2.GaussianBlur(cv2.resize(lay, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), (0, 0), 3), (s.w, s.h))*L['halo']
        A = np.clip(lay*op, 0, 3)[..., None]
        if L.get('blend', 'add') == 'add': dst[..., :3] += A*col
        else: A = np.clip(A, 0, 1); dst[..., :3] = dst[..., :3]*(1-A) + A*col
    def frame(s, i, raw=False):
        t = i/s.fps; S = s.S; sc = next((c for c in S['scenes'] if c['t0'] <= t + 1e-6 < c['t1']), S['scenes'][-1])
        dst = np.zeros((s.h, s.w, 4), np.float32); sh = .5/s.fps*S.get('shutter', 1.)
        act = [L for L in sc['layers'] if L.get('in', -1) <= t < L.get('out', 1e9)]
        def key(L): return -(L['z'] if 'z' in L else (val(L['pos'], t)[2]))
        for L in sorted(act, key=key): s.draw_layer(dst, L, t, sc, sh)
        cov = float((dst[..., 3] < .985).mean()); im = s.post(dst[..., :3], sc, t, i)
        ov = [L for L in S.get('overlay', []) if L.get('in', -1) <= t < L.get('out', 1e9)]
        if ov:
            d4 = np.dstack([im, np.ones(im.shape[:2], np.float32)])
            for L in ov: s.draw_layer(d4, dict(L, hud=True), t, sc, sh)
            im = d4[..., :3]
        im = s.grain(im, sc, i); return np.clip(im, 0, 255).astype(np.uint8), cov
    def post(s, im, sc, t, i):
        g = dict(s.S.get('grade', {})); g.update(sc.get('grade', {}))
        b = g.get('bloom', .25)
        if b:
            q = cv2.resize(im, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); q = np.maximum(q - g.get('bloom_th', 165), 0)
            q = cv2.GaussianBlur(q, (0, 0), 5*s.k*2) + cv2.GaussianBlur(q, (0, 0), 16*s.k*2)*.8; im = im + cv2.resize(q, (s.w, s.h))*b*np.array(g.get('bloom_tint', [1, .82, .6]), np.float32)
        x = np.clip(im, 0, 400)/255; x = np.where(x > .8, .8 + (1-np.exp(-(x-.8)/.2))*.2, x)
        c = g.get('contrast', 1.06); x = np.clip(x, 0, 1); x = x + (c-1)*(x-.45)*4*x*(1-x)
        lift, gain, gam = [np.array(g.get(k, d), np.float32) for k, d in (('lift', [0, 0, 0]), ('gain', [1, 1, 1]), ('gamma', [1, 1, 1]))]
        x = np.clip(x*gain*(1-lift) + lift, 0, 1)**(1/gam); l = x @ np.array([.2126, .7152, .0722], np.float32); x = l[..., None] + (x - l[..., None])*g.get('sat', 1.)
        v = g.get('vignette', .35)
        if v:
            yy, xx = np.mgrid[0:s.h, 0:s.w].astype(np.float32); d = np.hypot((xx/s.w-.5)*1.05, (yy/s.h-.5)*.95)/.72; x = x*(1 - v*np.clip(d-.35, 0, 1)**1.6*1.7)[..., None]
        e = val(sc.get('expo', 1.), t); return (x*e*255).astype(np.float32)
    def grain(s, im, sc, i):
        a = sc.get('grain', s.S.get('grain', 5.))
        if s.noise is None:
            r = np.random.default_rng(3); n = r.normal(0, 1, (s.h+256, s.w+256)).astype(np.float32); s.noise = cv2.GaussianBlur(n, (0, 0), max(.4, .8*s.k)); s.noise /= s.noise.std()
        r = np.random.default_rng(i); y, x = r.integers(0, 256, 2); n = s.noise[y:y+s.h, x:x+s.w]; l = im.mean(2)/255
        return im + (n*a*(.45 + 1.1*np.clip(l*(1-l)*4, 0, 1)))[..., None]

R = None
def _init(): cv2.setNumThreads(0)
def _job(i): f, c = R.frame(i); return i, f.tobytes(), c
def load(path):
    if path.endswith('.json'): return json.load(open(path))
    sp = importlib.util.spec_from_file_location('scene', path); m = importlib.util.module_from_spec(sp); sys.path.insert(0, os.path.dirname(os.path.abspath(path))); sp.loader.exec_module(m); return m.build()
def warm(S):
    for L in [l for c in S['scenes'] for l in c['layers']] + S.get('overlay', []):
        ty = L.get('type', 'image')
        if ty == 'image': tex(L['src'])
        elif ty == 'text': text_tex(L)
        elif ty == 'video': [tex(L['src'] % i) for i in range(L['frames'])]
def main():
    global R
    a = argparse.ArgumentParser(); a.add_argument('scene'); a.add_argument('out'); a.add_argument('--scale', type=float, default=1); a.add_argument('--from', dest='a', type=float, default=0); a.add_argument('--to', dest='b', type=float)
    a.add_argument('--stills'); a.add_argument('--cols', type=int, default=6); a.add_argument('--jobs', type=int, default=4); a.add_argument('--crf', default='15'); o = a.parse_args()
    S = load(o.scene); warm(S); R = Renderer(S, o.scale); fps = R.fps
    if o.stills:
        ts = [float(x) for x in o.stills.split(',')]; idx = [int(round(t*fps)) for t in ts]
    else: idx = list(range(int(round(o.a*fps)), int(round((o.b or S['dur'])*fps))))
    bad = []; pool = mp.get_context('fork').Pool(o.jobs, _init)
    if o.stills:
        c = o.cols; n = len(idx); sheet = np.zeros((((n+c-1)//c)*(R.h+4), c*(R.w+4), 3), np.uint8)
        for k, (i, f, cv) in enumerate(pool.imap(_job, idx)):
            im = np.frombuffer(f, np.uint8).reshape(R.h, R.w, 3).copy(); cv2.putText(im, f'{i/fps:.2f}', (6, R.h-8), 0, .5, (255, 255, 0), 1, cv2.LINE_AA)
            y, x = (k//c)*(R.h+4), (k % c)*(R.w+4); sheet[y:y+R.h, x:x+R.w] = im
            if cv > .0005: bad.append((round(i/fps, 2), round(cv, 4)))
        Image.fromarray(sheet).save(o.out, quality=90)
    else:
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{R.w}x{R.h}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', o.crf, '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709', '-movflags', '+faststart', o.out], stdin=subprocess.PIPE)
        for k, (i, f, cv) in enumerate(pool.imap(_job, idx, chunksize=2)):
            p.stdin.write(f)
            if cv > .0005: bad.append((round(i/fps, 2), round(cv, 4)))
            if k % 60 == 0: print(f'{k}/{len(idx)}', flush=True)
        p.stdin.close(); p.wait()
    pool.close(); print('uncovered (edge of a plate visible):', bad[:12] if bad else 'none', f'{len(bad)} frames' if bad else '')
if __name__ == '__main__': main()

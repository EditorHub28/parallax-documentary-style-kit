"""link.py : two scenes in ONE camera move, so that a change of scene is a movement and not a cut.
A shot in edit.json asks for it with  "link": {"kind": ..., "out": 8, "in": 14, ...}.  "out" and "in" are frames before and after the cut.
During that window both scenes keep running. Each scene is one or two planes (far, and near = the person or the tree line), and every plane gets its own speed: that is the parallax.

 kind       what carries the eye across                      needs
 dive       a thing that is in both pictures (house, hood)   a:[x,y] b:[x,y] in source pixels, za (how far A grows), zb (how small B starts)
 match      the same, solved from two point pairs            a:[[x,y],[x,y]] b:[[x,y],[x,y]]
 portal     a door or window in A, B is behind it            plane (tracked in "planes"), poly:[[x,y]...], door:[tl,tr,br,bl] to swing it open
 pan        the walls: the camera turns on its axis          dir: left|right, dy (px that B must move to put its counter or floor line on A's)
 truck      a door jamb or wall edge in front of A           dir: left|right
 crane      the sky they share. Tree line drops, B is behind key (brightness of the sky), horizon (source y under which nothing is keyed)
 cranedown  the leaves: B comes up from below
 mapcard    a map card grows to the full frame               layer (id of the card)
 iris       the pin of the map opens like a lens             pin (0..n)

One curve for the whole move: speed is highest exactly on the cut and has no step there."""
import math
import numpy as np, cv2
from fx import W, H, FPS, ease, clamp, rotm, rounded, closed

def T(x, y): return np.array([[1, 0, x], [0, 1, y], [0, 0, 1.]])
def about(F, z, r=0): return T(*F) @ rotm(r, z) @ T(-F[0], -F[1])
def ramp(x, a, b): x = clamp((x-a)/(b-a)); return x*x*(3-2*x)
def geo(a, b, e): return a*(b/a)**e          # zooms are even to the eye when they are geometric
def hit(M, p): v = M @ np.array([p[0], p[1], 1.]); return v[:2]/v[2]
C0 = np.array([W/2, H/2])

class Link:
    def __init__(s, R, a, b):
        s.R, s.a, s.b, s.d = R, a, b, b['link']; s.k = s.d['kind']; s.no, s.ni = s.d.get('out', 8), s.d.get('in', 14); s.t0 = b['t0'] - s.no/FPS; s.t1 = b['t0'] + s.ni/FPS; s.h = 4*s.no/(3*s.ni + 4*s.no)
        s.skip = (s.d['layer'],) if s.k == 'mapcard' else ()
    def e(s, t):
        """0..1 over the window. Third power up to the cut, fourth power down after it, joined where both have the same speed"""
        x = t - s.b['t0']
        return s.h*clamp(1 + x*FPS/s.no)**3 if x < 0 else 1 - (1-s.h)*clamp(1 - x*FPS/s.ni)**4
    # ---------- drawing ----------
    def M(s, X): return s.R.K @ X @ s.R.Ki
    def warp(s, im, X, border=cv2.BORDER_REFLECT_101):
        M = s.M(X); z = math.sqrt(abs(np.linalg.det(M[:2, :2]/M[2, 2])))
        while z < .6 and min(im.shape[:2]) > 64: im = cv2.resize(im, (im.shape[1]//2, im.shape[0]//2), interpolation=cv2.INTER_AREA); M = M @ np.diag([2., 2., 1.]); z *= 2
        sz = (s.R.w, s.R.h)
        if abs(M[2, 0]) + abs(M[2, 1]) < 1e-9: return cv2.warpAffine(im, M[:2]/M[2, 2], sz, flags=cv2.INTER_LINEAR, borderMode=border)
        return cv2.warpPerspective(im, M, sz, flags=cv2.INTER_LINEAR, borderMode=border)
    def near(s, im, X): return s.warp(im, X, cv2.BORDER_CONSTANT)
    def mask(s, P, soft=.8):
        m = np.zeros((s.R.h, s.R.w), np.uint8); cv2.fillPoly(m, [np.int32(np.clip(np.array(P)*s.R.k, -9000, 9000)*16)], 255, cv2.LINE_AA, 4); m = m.astype(np.float32)/255; return cv2.GaussianBlur(m, (0, 0), soft*s.R.k) if soft*s.R.k > .3 else m
    def src(s, q, t, p):            # a point of the source clip -> design px on screen
        f = s.R.src_frame(q, t); return hit(s.R.cam(q, t) @ s.R.S, p)
    # ---------- one output frame ----------
    def frame(s, t):
        """averages the picture along its path. Up to 150 px of travel per frame: full size, a sample every 6 px. Faster than that no detail is left, so half size and four times the samples: no steps in the blur"""
        R = s.R; sh = R.E.get('shutter', .7)/FPS; e0, e1 = s.e(t - sh/2), s.e(t + sh/2); keep = R.k, R.w, R.h, R.K, R.Ki; R.K = np.diag([R.k, R.k, 1.]); R.Ki = np.linalg.inv(R.K); half = s.travel(t, e0, e1) > 150 and R.k > .45
        if half: R.k /= 2; R.w, R.h = R.w//2, R.h//2; R.K = np.diag([R.k, R.k, 1.]); R.Ki = np.linalg.inv(R.K)
        try:
            A, An = R.planes(s.a, t, s.skip); B, Bn = R.planes(s.b, t); s.prep(t, A, An, B, Bn); d = s.dist(t, e0, e1); K = int(clamp(math.ceil(d/(4 if half else 6)), 1, 72 if half else 26)); acc = 0
            for i in range(K): acc = acc + s.comp(s.e(t + ((i+.5)/K - .5)*sh), t)
        finally: R.k, R.w, R.h, R.K, R.Ki = keep
        im = acc/K
        return np.clip(cv2.resize(im, (R.w, R.h), interpolation=cv2.INTER_CUBIC), 0, 1) if half else im
    def dist(s, t, e0, e1):
        d = 0.
        for X, Y in zip(s.probe(e0, t), s.probe(e1, t)):
            for p in ((0, 0), (W, 0), (W, H), (0, H)): d = max(d, float(np.abs(np.clip(hit(X, p), -W, 2*W) - np.clip(hit(Y, p), -W, 2*W)).max()))
        return d
    def travel(s, t, e0, e1):          # a first look at a very small size, only to learn how far the picture moves
        R = s.R; keep = R.k, R.w, R.h, R.K, R.Ki; R.k, R.w, R.h = .05, 54, 96; R.K = np.diag([R.k, R.k, 1.]); R.Ki = np.linalg.inv(R.K)
        try: s.prep(t, *(v for q, sk in ((s.a, s.skip), (s.b, ())) for v in R.planes(q, t, sk))); return s.dist(t, e0, e1)
        finally: R.k, R.w, R.h, R.K, R.Ki = keep
    def prep(s, t, A, An, B, Bn):
        d = s.d; R = s.R; s.A, s.An, s.B, s.Bn = A, An, B, Bn; a, b = s.a, s.b
        if s.k == 'dive': s.Fa, s.Fb = s.src(a, t, d['a']), s.src(b, t, d['b']); s.za, s.zb = d.get('za', 3.2), d.get('zb', .7)
        if s.k == 'match':
            P, Q = [s.src(a, t, p) for p in d['a']], [s.src(b, t, p) for p in d['b']]; s.za = np.linalg.norm(Q[1]-Q[0])/np.linalg.norm(P[1]-P[0]); s.zb = 1/s.za; s.Fa, s.Fb = (P[0]+P[1])/2, (Q[0]+Q[1])/2
        if s.k in ('dive', 'match'):
            f = d.get('feather', .16); x = np.minimum(np.linspace(0, 1, R.w), np.linspace(1, 0, R.w))/f; y = np.minimum(np.linspace(0, 1, R.h), np.linspace(1, 0, R.h))/(f*W/H); v = np.clip(np.minimum(x[None], y[:, None]), 0, 1).astype(np.float32); s.fe = v*v*(3-2*v)
        if s.k == 'portal':
            n = d['plane']; r = R.E['planes'][n]['frame']; G = R.cam(a, t) @ R.S @ R.plane(n, R.src_frame(a, t)) @ np.linalg.inv(R.plane(n, r)); s.P = np.array([hit(G, p) for p in d['poly']]); s.D = np.float32([hit(G, p) for p in d['door']]) if 'door' in d else None; lo, hi = s.P.min(0), s.P.max(0); s.F = (lo+hi)/2; s.z1 = max(W/(hi-lo)[0], H/(hi-lo)[1])*d.get('over', 1.25); s.s0 = d.get('zb', .36)
        if s.k in ('crane',):
            f = R.src_frame(a, t); hz = s.src(a, t, [0, d.get('horizon', R.sh)])[1]*R.k; Y = A.min(2); m = np.clip((Y - d.get('key', .72))/.10, 0, 1); y = np.arange(R.h, dtype=np.float32); m = m*np.clip((hz-y)/(10*R.k) + .5, 0, 1)[:, None].astype(np.float32); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); m = cv2.GaussianBlur(m, (0, 0), .9*R.k); k = 1 - np.clip((m-.12)/.55, 0, 1); dark = cv2.erode(A, np.ones((max(3, int(5*R.k)|1),)*2, np.uint8)); w = np.clip(m*4, 0, 1)[..., None]; rgb = A + (dark-A)*w; s.fg = np.dstack([rgb*k[..., None], k]); sm = (max(8, R.w//4), max(8, R.h//4)); v = cv2.erode(1-k, np.ones((max(3, int(26*R.k)|1),)*2, np.uint8)); s.sky = cv2.resize(closed(np.dstack([cv2.resize(A, sm, interpolation=cv2.INTER_AREA), cv2.resize(v, sm, interpolation=cv2.INTER_AREA)])), (R.w, R.h), interpolation=cv2.INTER_LINEAR); s.sky += (A-s.sky)*v[..., None]       # the sky goes on under the trees, so nothing shows an edge when they drop
        if s.k == 'mapcard': s.L = next(l for l in R.layers if l.d.get('id') == d['layer']); s.B0 = R.anchor_fn(a, lambda tt: R.cam(a, tt)); s.G0 = R.Ki @ s.L.pose(t, s.B0)
        if s.k == 'iris': s.pin = np.array(R.map_pin(a, t, d.get('pin', 0)))
    def mats(s, e, t):
        """the matrices of the four planes at progress e : A far, A near, B far, B near"""
        d = s.d; k = s.k
        if k in ('dive', 'match'): c = s.Fa + (s.Fb-s.Fa)*e; A = T(*c) @ rotm(0, s.za**e) @ T(*-s.Fa); B = T(*c) @ rotm(0, s.zb**(1-e)) @ T(*-s.Fb); An = about(d.get('an', [W/2, H*.42]), d.get('zan', 4.)**e); Bn = T(0, d.get('ny', 420)*(1-e)) @ T(*c) @ rotm(0, d.get('zbn', .55)**(1-e)) @ T(*-s.Fb); return A, An, B, Bn
        if k == 'portal': c = s.F + (C0-s.F)*ease(e, 'io'); A = T(*c) @ rotm(0, s.z1**e) @ T(*-s.F); B = T(*c) @ rotm(0, s.s0**(1-e)) @ T(*-C0); return A, A, B, B
        if k == 'pan':
            sg = 1 if d.get('dir', 'left') == 'left' else -1; f = W/(2*math.tan(math.radians(d.get('fov', 52)/2))); th = math.radians(d.get('turn', 47)); dy = d.get('dy', 0); K_ = np.array([[f, 0, W/2], [0, f, H/2], [0, 0, 1.]]); Ki = np.linalg.inv(K_)
            def rot(p): c, n = math.cos(p), math.sin(p); return K_ @ np.array([[c, 0, n], [0, 1, 0], [-n, 0, c]]) @ Ki
            return T(0, -dy*e) @ rot(sg*th*e), None, T(0, dy*(1-e)) @ rot(-sg*th*(1-e)), None
        if k == 'truck': sg = 1 if d.get('dir', 'right') == 'left' else -1; return T(sg*W*d.get('slow', .55)*e, 0) @ about(C0, 1 + .10*e), None, T(-sg*W*(1-e), 0) @ about((0 if sg < 0 else W, H/2), 1 + .06*(1-e)), None
        if k == 'crane': return T(0, (d.get('fall', 1.12) + d.get('grow', .22))*H*e) @ about((W/2, H), 1 + d.get('grow', .22)*e), None, T(0, d.get('rise', .30)*H*(1-e)) @ about(C0, 1 + .10*(1-e)), None
        if k == 'cranedown': return T(0, -.55*H*e) @ about(C0, 1 + .30*e), None, T(0, H*1.02*(1-e)), T(0, H*1.45*(1-e)) @ about((W/2, H), 1 + .22*(1-e))
        if k == 'mapcard': return about((W/2, H*.4), 1 + .25*e), T(0, H*1.1*e*e) @ about((W/2, H*.35), 1 + .9*e), T(W*.5*e, 0), None       # the third matrix only tells how fast the card grows
        if k == 'iris': c = s.pin + (C0-s.pin)*e; return T(*c) @ rotm(0, d.get('za', 5.)**e) @ T(*-s.pin), None, T(*c) @ rotm(0, d.get('zb', .62)**(1-e)) @ T(*-C0), None
        raise ValueError('link kind: ' + k)
    def radius(s, e): return geo(s.d.get('r0', 16.), math.hypot(W, H)*.62, e)
    def probe(s, e, t): return [m for m in s.mats(e, t) if m is not None] + ([T(s.radius(e), 0)] if s.k == 'iris' else [])
    def comp(s, e, t):
        d = s.d; k = s.k; R = s.R; A, An, B, Bn = s.mats(e, t); lum = 1 + d.get('glow', 0)*(1-e)
        def over(o, r): return o*(1 - r[..., 3:]) + r[..., :3]
        if k in ('dive', 'match'):
            f0, f1 = d.get('fade', [.30, .60]); o = s.warp(s.A, A); g = ramp(e, f0, f1)
            if g > 0: m = s.near(s.fe, B)*g if s.zb**(1-e) < .97 else np.full((R.h, R.w), g, np.float32); m = np.maximum(m, ramp(e, .86, .97)) if e > .86 else m; o = o + (s.warp(s.B, B)*lum - o)*m[..., None]
            n0, n1 = d.get('nfade', [.30, .70])
            if s.An is not None and e < n1: x = s.near(s.An, An)*(1-ramp(e, n0, n1)); b = 16*ramp(e, .05, .6)*R.k; x = cv2.GaussianBlur(x, (0, 0), b) if b > .6 else x; o = over(o, x)
            if s.Bn is not None and g > 0: o = over(o, s.near(s.Bn, Bn)*ramp(e, f0+.05, f1+.1))
            return o
        if k == 'portal':
            o = s.warp(s.A, A); P = np.array([hit(A, p) for p in s.P]); m = s.mask(P); op = ramp(e, 0, .06) if s.D is not None else ramp(e, *d.get('fade', [.02, .28])); b = s.warp(s.B, B)*lum; sw = 34*R.k*(1-ramp(e, .5, .9))
            if sw > 1: q = cv2.resize(m, (R.w//4, R.h//4), interpolation=cv2.INTER_AREA); q = cv2.resize(cv2.GaussianBlur(q, (0, 0), sw/4), (R.w, R.h)); b = b*(.55 + .45*np.clip(q*2-1, 0, 1))[..., None]       # the frame of the door throws a little shade on what is behind it
            o = o + (b - o)*(m*op)[..., None]
            if s.D is not None:
                th = math.radians(84)*ramp((t-s.t0)/(s.t1-s.t0), .02, d.get('swing', .56))
                if th < math.radians(83):
                    q = np.array([hit(A, p) for p in s.D]); tl, tr, br, bl = q if d.get('hinge', 'left') == 'left' else q[[1, 0, 3, 2]]; c, v = math.cos(th), 1/(1+.42*math.sin(th)); r0, r1 = tl + (tr-tl)*c*v, bl + (br-bl)*c*v; my = (r0+r1)/2; r0, r1 = my + (r0-my)*v, my + (r1-my)*v; Q = np.float32([tl, r0, r1, bl]); D = s.D if d.get('hinge', 'left') == 'left' else s.D[[1, 0, 3, 2]]
                    G = cv2.getPerspectiveTransform(np.float32(D), Q).astype(np.float64); x = s.warp(s.A, G)*(1-.55*math.sin(th)); o = o + (x-o)*s.mask(Q)[..., None]
            g = ramp(e, *d.get('clear', [.62, .90]))
            return o if g <= 0 else o + (b-o)*g
        if k == 'pan':
            sg = 1 if d.get('dir', 'left') == 'left' else -1; o = s.warp(s.A, A); b = s.warp(s.B, B, cv2.BORDER_REPLICATE); f = d.get('feather', .12); x = np.linspace(0, 1, R.w, dtype=np.float32); v = np.clip((1-x if sg > 0 else x)/f, 0, 1); v = np.repeat((v*v*(3-2*v))[None], R.h, 0); m = s.near(v, B); return o + (b*lum-o)*m[..., None]
        if k == 'truck':
            sg = 1 if d.get('dir', 'right') == 'left' else -1; o = s.warp(s.A, A); xe = hit(B, (W if sg > 0 else 0, H/2))[0]*R.k; x = np.arange(R.w, dtype=np.float32); u = (x - xe) if sg < 0 else (xe - x); m = np.clip(u+.5, 0, 1); sh = 1 - .5*np.clip(1+u/(150*R.k), 0, 1)**2*(u < 0); return o*sh[None, :, None]*(1-m)[None, :, None] + s.warp(s.B, B)*lum*m[None, :, None]
        if k == 'crane':
            o = s.warp(s.B, B)*lum; g = 1-ramp(e, 0, d.get('dissolve', .16)); o = o + (s.sky-o)*g if g > 0 else o; x = s.warp(s.fg, A); y0 = hit(A, (W/2, 0))[1]*R.k; q = d.get('top', 420)*R.k; y = np.arange(R.h, dtype=np.float32); v = np.clip((y-y0+q)/q, 0, 1); return over(o, x*(v*v*(3-2*v))[:, None, None])       # leaves that were cut by the top of the frame fade out above it
        if k == 'cranedown':
            o = s.warp(s.A, A); y = np.clip(np.linspace(0, 1, R.h, dtype=np.float32)/d.get('feather', .22), 0, 1); y = y*y*(3-2*y); m = s.warp(np.repeat(y[:, None], R.w, 1), B, cv2.BORDER_CONSTANT) if e < .995 else np.ones((R.h, R.w), np.float32); m = np.maximum(m, ramp(e, .8, .97)*1.); o = o + (s.warp(s.B, B)*lum-o)*m[..., None]; return over(o, s.near(s.Bn, Bn)) if s.Bn is not None else o
        if k == 'mapcard':
            o = s.warp(s.A, A); L = s.L; w0, h0, b0 = L.w + 2*L.b, L.h + 2*L.b, L.b; c = hit(s.G0, (0, 0)); z = math.hypot(s.G0[0, 0], s.G0[1, 0]); r = math.degrees(math.atan2(s.G0[1, 0], s.G0[0, 0])); w, h = geo(w0*z, W*1.01, e), geo(h0*z, H*1.01, ease(e, 'io')*.35 + e*.65); ce = c + (C0-c)*e; rad = (L.d.get('radius', 0)+b0)*z*(1-ramp(e, .55, 1)); bd = b0*z*(1-ramp(e, .3, .9)); X = T(*ce) @ rotm(r*(1-ease(e, 'out2')))
            im = R.map_view(L, s.b, t, e, s.G0)
            def rect(w, h, q):
                n = 10; p = []
                for cx, cy, a0 in ((w/2-q, -h/2+q, -90), (w/2-q, h/2-q, 0), (-w/2+q, h/2-q, 90), (-w/2+q, -h/2+q, 180)): p += [hit(X, (cx + q*math.cos(math.radians(a0+90*i/n)), cy + q*math.sin(math.radians(a0+90*i/n)))) for i in range(n+1)]
                return p
            m = s.mask(rect(w, h, max(rad, .1)), .5); q = cv2.resize(cv2.GaussianBlur(cv2.resize(m, (R.w//4, R.h//4), interpolation=cv2.INTER_AREA), (0, 0), 7*R.k), (R.w, R.h)); o = o*(1-.38*np.clip(q-m, 0, 1))[..., None]; o = o*(1-m)[..., None] + m[..., None]; mi = s.mask(rect(w-2*bd, h-2*bd, max(rad-bd, .1)), .5) if bd > .5 else m; o = o + (im-o)*mi[..., None]
            if s.An is not None and e < .99: x = s.near(s.An, An)*(1-ramp(e, .75, .98)); b = 10*ramp(e, .15, .8)*R.k; x = cv2.GaussianBlur(x, (0, 0), b) if b > .6 else x; o = over(o, x)
            return o
        if k == 'iris':
            o = s.warp(s.A, A); c = hit(A, s.pin); r = s.radius(e); y, x = np.ogrid[:R.h, :R.w]; D = np.sqrt((x/R.k-c[0])**2 + (y/R.k-c[1])**2).astype(np.float32); rim = 7 + 16*math.sin(math.pi*clamp(e*1.15)); m1 = np.clip((r+rim-D)*R.k+.5, 0, 1); m = np.clip((r-D)*R.k+.5, 0, 1); sh = np.clip(1-(D-r-rim)/60, 0, 1)*(D > r); o = o*(1-.30*sh)[..., None]; o = o*(1-m1)[..., None] + m1[..., None]; ink = np.float32([.12, .435, .92]); b = s.warp(s.B, B)*lum; g = ramp(e, .03, .20); return o + ((b*g + ink*(1-g)) - o)*m[..., None]

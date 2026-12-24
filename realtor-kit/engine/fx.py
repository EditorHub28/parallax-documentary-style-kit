"""fx.py : everything that is drawn on top of the footage. Sizes and positions are in design pixels of a 1080 x 1920 frame.
A layer gives back a list of Paint(rgb, alpha, blend, side) for a frame. side 'back' goes behind the person, 'front' goes over them."""
import os, math, functools
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); FD = os.path.join(HERE, '..', 'fonts')
FONTS = dict(bold='texgyreheros-bold.otf', regular='texgyreheros-regular.otf', italic='texgyreheros-italic.otf', bolditalic='texgyreheros-bolditalic.otf', light='InterTight-Light.ttf', lightitalic='InterTight-LightItalic.ttf', serif='PlayfairDisplay-Italic.ttf')
W, H, FPS = 1080, 1920, 30.

# ---------- timing curves ----------
clamp = lambda x, a=0., b=1.: a if x < a else b if x > b else x
def ease(x, k='out4'):
    x = clamp(x)
    if k == 'lin': return x
    if k.startswith('out'): return 1 - (1-x)**float(k[3:] or 4)
    if k.startswith('in') and k[2:].isdigit(): return x**float(k[2:])
    if k == 'io': return x*x*(3-2*x)
    if k == 'io5': return 16*x**5 if x < .5 else 1 - (-2*x+2)**5/2
    if k == 'back': c = 1.35; return 1 + (c+1)*(x-1)**3 + c*(x-1)**2      # small overshoot: about 7 %
    raise ValueError(k)
def hexrgb(c): return np.array([int(c.lstrip('#')[i:i+2], 16) for i in (0, 2, 4)], np.float32)/255

class Paint:
    __slots__ = ('rgb', 'a', 'blend', 'side', 'box', 'premul')
    def __init__(s, rgb, a, blend='normal', side='back', box=None, premul=False): s.rgb, s.a, s.blend, s.side, s.box, s.premul = rgb, a, blend, side, box, premul

def warp_into(buf, spr, M, op=1., mode='over', scale=1.):
    """draws sprite (h,w[,c]) through 3x3 matrix M into buf. Only the touched rectangle is computed. Returns that rectangle."""
    h, w = spr.shape[:2]; c = M @ np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1.]])
    if (c[2] <= 1e-6).any(): return None
    x, y = c[0]/c[2], c[1]/c[2]; BH, BW = buf.shape[:2]; x0, x1 = int(max(0, math.floor(x.min())-1)), int(min(BW, math.ceil(x.max())+2)); y0, y1 = int(max(0, math.floor(y.min())-1)), int(min(BH, math.ceil(y.max())+2))
    if x1-x0 < 2 or y1-y0 < 2: return None
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1.]]) @ M; sz = (x1-x0, y1-y0)
    if abs(M[2, 0]) + abs(M[2, 1]) < 1e-9: r = cv2.warpAffine(spr, T[:2]/M[2, 2], sz, flags=cv2.INTER_LINEAR)
    else: r = cv2.warpPerspective(spr, T, sz, flags=cv2.INTER_LINEAR)
    if op != 1: r = r*op
    v = buf[y0:y1, x0:x1]
    if mode == 'add': v += r
    else: v += r*(1-v)
    return x0, y0, x1, y1

# ---------- type ----------
@functools.lru_cache(400)
def font(name, px): return ImageFont.truetype(os.path.join(FD, FONTS.get(name, name)), px)
@functools.lru_cache(2000)
def glyph(name, px, ch):
    f = font(name, px); x0, y0, x1, y1 = f.getbbox(ch, anchor='ls'); p = 3; im = Image.new('L', (max(1, x1-x0+2*p), max(1, y1-y0+2*p)))
    ImageDraw.Draw(im).text((p-x0, p-y0), ch, font=f, fill=255, anchor='ls'); return np.asarray(im, np.float32)/255, x0-p, y0-p
def advance(f, a, b): return f.getlength(a+b) - f.getlength(b) if b else f.getlength(a)
SS = 1.5    # glyphs are drawn 1.5x larger so that a punch-in stays sharp

class Line:
    """one line of type, laid out glyph by glyph with real kerning and tracking (in 1/1000 em, like Photoshop)"""
    def __init__(s, d):
        s.d = d; s.txt = d['t']; s.font = d.get('font', 'bold'); tr = d.get('track', -45); s.blend = d.get('blend', 'normal'); s.color = hexrgb(d.get('color', '#ffffff')); size = d.get('size', 120)
        if 'w' in d: size = 100*d['w']/s.measure(100, tr)          # fit to a width
        s.px = max(4, int(round(size*SS))); f = font(s.font, s.px); s.size = s.px/SS; x = 0.; s.g = []
        for i, c in enumerate(s.txt):
            n = s.txt[i+1] if i+1 < len(s.txt) else ''
            if c != ' ': m, ox, oy = glyph(s.font, s.px, c); s.g.append((m, x+ox, oy, x + f.getlength(c)/2))
            x += advance(f, c, n) + (tr*s.px/1000 if n else 0)
        s.w = x/SS; s.cap = -font(s.font, s.px).getbbox('H', anchor='ls')[1]/SS
    def measure(s, px, tr):
        f = font(s.font, px*4); return sum(advance(f, c, s.txt[i+1] if i+1 < len(s.txt) else '') + (tr*px*4/1000 if i+1 < len(s.txt) else 0) for i, c in enumerate(s.txt))/4

# How type arrives and leaves. u = frames since this glyph started. Returns dx, dy, scale, opacity, blur (all design px)
def fx_in(kind, u, p):
    if kind == 'cut': return 0, 0, 1, float(u >= 0), 0
    if kind == 'drop': e = ease(u/p.get('dur', 15), 'out4'); return 0, -p.get('dist', 130)*(1-e), 1, ease(u/10, 'out2') if u > 0 else 0, 0
    if kind == 'rise': e = ease(u/p.get('dur', 15), 'out4'); return 0, p.get('dist', 110)*(1-e), 1, ease(u/8, 'out2') if u > 0 else 0, 0
    if kind == 'slide': e = ease(u/p.get('dur', 6), 'out3'); return -p.get('dist', 150)*(1-e), 0, 1, ease(u/3, 'lin') if u > 0 else 0, 0
    if kind == 'pop': e = ease(u/p.get('dur', 9), 'back'); return 0, 0, .55+.45*e, ease(u/4, 'out2') if u > 0 else 0, 0
    if kind == 'blur': e = ease(u/p.get('dur', 14), 'out3'); return 0, 0, 1.12-.12*e, e, 22*(1-e)
    raise ValueError(kind)
def fx_out(kind, u, p):     # u = frames since the exit started (negative = not yet)
    if u <= 0 or kind == 'hold': return 0, 0, 1, 1, 0
    if kind == 'cut': return 0, 0, 1, 0, 0
    if kind == 'fade': return 0, 0, 1, 1-ease(u/8, 'lin'), 0
    if kind == 'slide': e = ease(u/7, 'in2'); return p.get('odist', 260)*e, 0, 1, 1-ease(u/7, 'in2'), 0
    if kind == 'down': e = ease(u/7, 'in3'); return 0, p.get('odist', 420)*e, 1, 1-e, 0
    if kind == 'up': e = ease(u/8, 'in3'); return 0, -p.get('odist', 200)*e, 1, 1-ease(u/8, 'in2'), 0
    raise ValueError(kind)

class Text:
    """{"type":"text","lines":[{"t","font","size"|"w","track","dx","dy","color","blend","delay"}],"in","stagger","out_fx","rot","arc","side"}"""
    cue = 'type'
    def __init__(s, d, R):
        s.d, s.R = d, R; s.lines = [Line(l) for l in d['lines']]; s.side = d.get('side', 'back'); s.kin, s.kout = d.get('in', 'drop'), d.get('out_fx', 'slide'); s.stag = d.get('stagger', .7); s.t0, s.t1 = d['t0'], d['t1']; s.arc = d.get('arc'); s.rot = d.get('rot', 0)
    def paints(s, t, ctx):
        if t < s.t0 - .02 or t > s.t1 + (1.5 if s.kout == 'hold' else .34): return []
        o = []; d = s.d; mov = (t - s.t0)*FPS < 16 + s.stag*max(len(l.g) for l in s.lines) + max(l.d.get('delay', 0) for l in s.lines) or t > s.t1 - .04; K = (20 if t > s.t1 - .04 else 11) if mov else 1
        for l in s.lines:
            A = np.zeros((ctx.h, ctx.w), np.float32); box = None; blur = 0
            for k in range(K):
                tk = t + ((k+.5)/K - .5)*ctx.shutter/FPS if K > 1 else t; B = ctx.anchor(d, tk) @ rotm(s.rot); acc = A if K == 1 else None
                for i, (m, gx, gy, mid) in enumerate(l.g):
                    dl = l.d.get('delay', 0) + (i*s.stag if s.stag >= 0 else (len(l.g)-1-i)*-s.stag); a = fx_in(s.kin, (tk-s.t0)*FPS - dl, d); b = fx_out(s.kout, (tk-s.t1)*FPS - (0 if s.kout == 'cut' else i*.35), d); op = a[3]*b[3]
                    if op <= .002: continue
                    blur = max(blur, a[4]+b[4]); sc = a[2]*b[2]; X = l.d.get('dx', 0) - l.w/2; Y = l.d.get('dy', 0); G = np.array([[1/SS, 0, gx/SS], [0, 1/SS, gy/SS], [0, 0, 1.]])
                    if s.arc:       # letters sit on a circle: positive radius bends the ends down
                        th = (mid/SS - l.w/2)/s.arc; c_, s_ = math.cos(th), math.sin(th); G = np.array([[c_, -s_, s.arc*s_], [s_, c_, s.arc*(1-c_)], [0, 0, 1]]) @ np.array([[1/SS, 0, (gx-mid)/SS], [0, 1/SS, gy/SS], [0, 0, 1.]]); X = l.d.get('dx', 0)
                    elif sc != 1: cx, cy = l.w/2, -l.cap/2; G = np.array([[sc, 0, cx*(1-sc)], [0, sc, cy*(1-sc)], [0, 0, 1.]]) @ G
                    M = B @ np.array([[1, 0, X+a[0]+b[0]], [0, 1, Y+a[1]+b[1]], [0, 0, 1.]]) @ G
                    r = warp_into(A, m, M, op/K, 'add' if K > 1 else 'over')
                    if r: box = r if box is None else (min(box[0], r[0]), min(box[1], r[1]), max(box[2], r[2]), max(box[3], r[3]))
            if box is None: continue
            np.minimum(A, 1, out=A)
            if blur > 1: q = int(blur*2); box = (max(0, box[0]-q), max(0, box[1]-q), min(ctx.w, box[2]+q), min(ctx.h, box[3]+q)); x0, y0, x1, y1 = box; A[y0:y1, x0:x1] = cv2.GaussianBlur(A[y0:y1, x0:x1], (0, 0), blur*ctx.k)
            sh = l.d.get('shadow', d.get('shadow', 0 if l.blend == 'diff' else .28))
            if sh:
                q = int(26*ctx.k); x0, y0, x1, y1 = max(0, box[0]-q), max(0, box[1]-q), min(ctx.w, box[2]+q), min(ctx.h, box[3]+q); g = cv2.GaussianBlur(A[y0:y1, x0:x1], (0, 0), 7*ctx.k)*sh; o.append(Paint(np.zeros(3, np.float32), g, 'normal', s.side, (x0, y0, x1, y1)))
            x0, y0, x1, y1 = box; o.append(Paint(l.color, A[y0:y1, x0:x1], l.blend, s.side, box))
        return o

def rotm(d, sx=1, sy=None): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); sy = sx if sy is None else sy; return np.array([[c*sx, -s*sy, 0], [s*sx, c*sy, 0], [0, 0, 1.]])
def tilt3d(rx, ry, f=1500.):
    """homography of a flat card that is turned in 3D around its own centre"""
    a, b = math.radians(rx), math.radians(ry); X = np.array([math.cos(b), 0, -math.sin(b)]); Y = np.array([math.sin(a)*math.sin(b), math.cos(a), math.sin(a)*math.cos(b)])
    return np.array([[X[0], Y[0], 0], [X[1], Y[1], 0], [X[2]/f, Y[2]/f, 1.]])

# ---------- cards ----------
def rounded(w, h, r, aa=2):
    m = Image.new('L', (w*aa, h*aa)); ImageDraw.Draw(m).rounded_rectangle((0, 0, w*aa-1, h*aa-1), r*aa, fill=255); return np.asarray(m.resize((w, h), Image.LANCZOS), np.float32)/255
def cover(img, w, h, fx=.5, fy=.5):
    H0, W0 = img.shape[:2]; k = max(w/W0, h/H0); nw, nh = int(math.ceil(W0*k)), int(math.ceil(H0*k)); r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); x, y = int((nw-w)*fx), int((nh-h)*fy); return r[y:y+h, x:x+w]

class Card:
    """photo, video or drawn card. {"type":"card","tex":{"frame":n}|{"video":[from,speed]}|{"file":p},"size":[w,h],"border":px,"radius":px,"rot","rx","ry","in":"expose"|"pop"|"grow"|"rise","glow":"#rrggbb"}"""
    cue = 'card'
    def __init__(s, d, R):
        s.d, s.R = d, R; s.t0, s.t1 = d['t0'], d['t1']; s.side = d.get('side', 'back'); s.mv = [dict(m, t0=R.T(m['at'])) for m in d.get('moves', [])]; s.w, s.h = d['size']; b = s.b = d.get('border', 0); s.Q = 1.4; q = s.Q; s.pw, s.ph = int((s.w+2*b)*q), int((s.h+2*b)*q); rad = d.get('radius', 0)
        s.mask = rounded(s.pw, s.ph, int((rad + (b if rad else 0))*q)) if rad else np.ones((s.ph, s.pw), np.float32); s.mask = np.pad(s.mask, 2); p = int(60*q); sh = np.pad(s.mask, p); s.shadow = cv2.GaussianBlur(sh, (0, 0), d.get('shadow_blur', 20)*q); s.pad = p; s.fix = None
    def tex(s, t):
        T = s.d['tex']; q = s.Q; fx, fy = s.d.get('crop', [.5, .5])
        if s.fix is not None: return s.fix
        if 'file' in T: im = cv2.imread(s.R.path(T['file']), cv2.IMREAD_UNCHANGED)
        elif 'frame' in T: im = s.R.still(T['frame'])
        elif 'video' in T: im = s.R.still(int(T['video'][0] + max(0, t-s.t0)*FPS*T['video'][1]))
        else: im = s.R.draw_map(T['map'], (t-s.t0), int(s.w*q), int(s.h*q))
        al = im[..., 3].astype(np.float32)/255 if im.shape[2] == 4 else None; im = im[..., 2::-1].astype(np.float32)/255; c = cover(im, int(s.w*q), int(s.h*q), fx, fy); B = int(s.b*q); o = np.ones((s.ph, s.pw, 3), np.float32); o[B:B+c.shape[0], B:B+c.shape[1]] = c[:s.ph-B, :s.pw-B]; o = np.pad(o, ((2, 2), (2, 2), (0, 0)), 'edge')
        a = s.mask
        if al is not None: a = np.zeros_like(s.mask); e = cover(al, int(s.w*q), int(s.h*q), fx, fy); a[2+B:2+B+e.shape[0], 2+B:2+B+e.shape[1]] = e
        r = np.dstack([o*a[..., None], a])
        if 'frame' in T or 'file' in T: s.fix = r
        return r
    def pose(s, t, anchor, dx=0, dy=0):
        """where the card is, without its arrival and exit. "moves": [{"at","dur","anchor","pos","rot","scale","arc","side"}] carries the SAME card from one place to the next (palm -> beside the head -> photo ring)"""
        d = s.d; P = anchor(d, t) @ np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1.]]); r = d.get('rot', 0); z = 1.
        if not s.mv: return P @ rotm(r)
        g = lambda M: (M[0, 2], M[1, 2], math.hypot(M[0, 0], M[1, 0]), math.degrees(math.atan2(M[1, 0], M[0, 0]))); x, y, k, a = g(P)
        for m in s.mv:
            w = ease((t-m['t0'])*FPS/m.get('dur', 14), m.get('curve', 'io5'))
            if w <= 0: continue
            X, Y, K, A = g(anchor(dict(d, anchor=m.get('anchor', d.get('anchor', 'head')), pos=m.get('pos', d.get('pos', [0, 0]))), t)); b = m.get('arc', 0)*math.sin(math.pi*w)*ctx_k(anchor, K, k); x, y = x + (X-x)*w, y + (Y-y)*w - b; k = k*(K/k)**w; a += (A-a)*w; r += (m.get('rot', 0)-r)*w; z = z*(m.get('scale', 1.)/z)**w
        return np.array([[1, 0, x], [0, 1, y], [0, 0, 1.]]) @ rotm(a+r, k*z)
    def side_at(s, t):
        o = s.side
        for m in s.mv:
            if 'side' in m and ease((t-m['t0'])*FPS/m.get('dur', 14), 'io') >= .5: o = m['side']
        return o
    def paints(s, t, ctx):
        d = s.d
        if t < s.t0 or t > s.t1 + .28: return []
        u = (t-s.t0)*FPS; v = (t-s.t1)*FPS; kin = d.get('in', 'expose'); K = 14 if u < 14 or v > -1 or any(-1 < (t-m['t0'])*FPS < m.get('dur', 14)+1 for m in s.mv) else 1; side = s.side_at(t); tex = s.tex(t); A = np.zeros((ctx.h, ctx.w, 4), np.float32); box = None; SB = np.zeros((ctx.h, ctx.w), np.float32); ex = 0.
        for k in range(K):
            j = ((k+.5)/K - .5)*ctx.shutter if K > 1 else 0; tk = t + j/FPS; uk, vk = max(0, u+j), v+j; sc, dy, dx, ry, op = 1, 0, 0, d.get('ry', 0), 1
            if kin == 'expose': sc = .93 + .07*ease(uk/8, 'out3'); op = 1
            elif kin == 'pop': sc = .2 + .8*ease(uk/10, 'back'); op = ease((uk+.5)/2, 'lin')
            elif kin == 'grow': sc = .75 + .25*ease(uk/5, 'out3'); op = ease((uk+.6)/2, 'lin')
            elif kin == 'rise': e = ease(uk/14, 'out4'); dy = 260*(1-e); op = ease(uk/5, 'lin'); ry += 35*(1-e)
            if vk > 0:
                e = ease(vk/7, 'in2'); ko = d.get('out_fx', 'shrink')
                if ko == 'shrink': sc *= 1-.75*e; op *= 1-ease(vk/7, 'in3')
                elif ko == 'fade': op *= 1-ease(vk/7, 'lin')
                elif ko == 'fly': dx += d.get('odist', 700)*e
                elif ko == 'cut': op = 0
            fl = d.get('float', 1); tt = tk - s.t0; rot = .7*fl*math.sin(tt*1.7 + d.get('rot', 0)); ry += 2.5*fl*math.sin(tt*1.3+1); dy += 5*fl*math.sin(tt*1.9)
            B = s.pose(tk, ctx.anchor, dx, dy) @ rotm(rot) @ tilt3d(d.get('rx', 0), ry) @ rotm(0, sc/s.Q)
            M = B @ np.array([[1, 0, -s.pw/2-2], [0, 1, -s.ph/2-2], [0, 0, 1.]]); r = warp_into(A, tex, M, op/K, 'add')
            so = d.get('shadow', .38)
            if so and k == K//2: warp_into(SB, s.shadow, ctx.k_off(0, 14) @ B @ np.array([[1, 0, -s.pw/2-2-s.pad], [0, 1, -s.ph/2-2-s.pad], [0, 0, 1.]]), op*so, 'over')
            if r: box = r if box is None else (min(box[0], r[0]), min(box[1], r[1]), max(box[2], r[2]), max(box[3], r[3]))
        if box is None: return []
        o = []; q = int(75*ctx.k); X0, Y0, X1, Y1 = max(0, box[0]-q), max(0, box[1]-q), min(ctx.w, box[2]+q), min(ctx.h, box[3]+q)
        if d.get('shadow', .38): o.append(Paint(np.zeros(3, np.float32), SB[Y0:Y1, X0:X1], 'normal', side, (X0, Y0, X1, Y1)))
        x0, y0, x1, y1 = box; P = A[y0:y1, x0:x1]; rgb, a = P[..., :3], np.minimum(P[..., 3], 1)
        if kin == 'expose': f = [1., .72, .38, .16, .05][int(u)] if u < 5 else 0.; rgb = rgb + (a[..., None] - rgb)*f     # white first frame that falls down to the picture
        gl = d.get('glow')
        if gl and u < 16:       # coloured flash that dies off
            f = (1-u/16)**2; g = cv2.GaussianBlur(np.pad(a, 0), (0, 0), 30*ctx.k); G = np.zeros((Y1-Y0, X1-X0), np.float32); G[y0-Y0:y1-Y0, x0-X0:x1-X0] = a; G = cv2.GaussianBlur(G, (0, 0), 28*ctx.k)*f*.9; o.append(Paint(hexrgb(gl), G, 'add', side, (X0, Y0, X1, Y1))); rgb = rgb + (hexrgb(gl)*a[..., None]*1.0 - rgb)*f*.55
        o.append(Paint(rgb, a, 'normal', side, box, True)); return o

class Carousel:
    """photos on a cylinder around the person. {"type":"carousel","frames":[...],"radius":430,"card":[250,330],"spin":deg per s,"pitch":7}. The far half is painted behind the person, the near half in front."""
    cue = 'carousel'
    def __init__(s, d, R):
        s.d, s.R = d, R; s.t0, s.t1 = d['t0'], d['t1']; s.r = d.get('radius', 430); cw, ch = d.get('card', [250, 330]); n = s.n = len(d['frames']); s.q = q = 1.2; s.aw, s.ah = int(2*math.pi*s.r*q), int(ch*1.12*q); s.hh = ch*1.12; rad = int(d.get('corner', 26)*q); s.c = []
        for f in d['frames']: c = cover(R.still(f)[..., ::-1].astype(np.float32)/255, int(cw*q), int(ch*q), *d.get('crop', [.5, .5])); a = rounded(c.shape[1], c.shape[0], rad); s.c.append(np.dstack([c*a[..., None], a]))
    def atlas(s, u, v):
        A = np.zeros((s.ah, s.aw + 8, 4), np.float32)
        for i, c in enumerate(s.c):
            sc = ease((u - i*1.6)/14, 'back')*(1-ease((v - i*.8)/8, 'in2') if v > 0 else 1)
            if sc < .02: continue
            r = cv2.resize(c, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR); h, w = min(r.shape[0], s.ah), r.shape[1]; y0 = (s.ah-h)//2; x0 = int((i+.5)/s.n*s.aw - w/2); A[y0:y0+h, max(0, x0):x0+w] = r[:h, max(0, -x0):][:, :A[y0:y0+h, max(0, x0):x0+w].shape[1]]
        A[:, s.aw:] = A[:, :8]; return A
    def paints(s, t, ctx):
        if t < s.t0 or t > s.t1 + .7: return []
        u, v = (t-s.t0)*FPS, (t-s.t1)*FPS; At = s.atlas(u, v); B = ctx.anchor(s.d, t); z = math.hypot(B[0, 0], B[1, 0]); cx, cy = B[0, 2], B[1, 2]; Rz = s.r*z; m = Rz*1.25; y_ = (s.hh*.62 + s.r*.30)*z; x0, x1, y0, y1 = int(max(0, cx-m)), int(min(ctx.w, cx+m)), int(max(0, cy-y_)), int(min(ctx.h, cy+y_))
        if x1-x0 < 4 or y1-y0 < 4: return []
        st = 1; X, Y = np.meshgrid((np.arange(x0, x1, st)-cx)/z, (np.arange(y0, y1, st)-cy)/z); D = s.d.get('dist', 1500.); p = math.radians(s.d.get('pitch', 7)); cp, sp = math.cos(p), math.sin(p); fx, fy = (X/D).astype(np.float32), (Y/D).astype(np.float32)
        dx, dy, dz = fx, fy*cp + sp, cp - fy*sp; oy, oz = -D*sp, -D*cp; a = dx*dx + dz*dz; b = dz*oz; c = oz*oz - s.r*s.r; disc = b*b - a*c; ok = disc > 0; q = np.sqrt(np.maximum(disc, 0)); o = []
        sp0 = s.d.get('spin', 70); phase = lambda tt: s.d.get('phase', 0) + sp0*(tt-s.t0) + 150*(ease((tt-s.t0)/.9, 'out3') - 1)     # fast start, then a steady turn
        K = 9
        for sgn, side in ((1, 'back'), (-1, 'front')):
            L = (-b + sgn*q)/a; hx, hy, hz = L*dx, oy + L*dy, oz + L*dz; th = np.arctan2(hx, -hz); my = ((hy/s.hh + .5)*s.ah).astype(np.float32); acc = 0
            for k in range(K):
                ph = math.radians(phase(t + ((k+.5)/K-.5)*ctx.shutter/FPS)); mx = (np.mod(th/(2*math.pi) + ph/(2*math.pi), 1)*s.aw).astype(np.float32); acc = acc + cv2.remap(At, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            P = acc/K*ok[..., None]; lit = (.62 + .38*np.abs(np.cos(th)))*(.78 if side == 'back' else 1); o.append(Paint(P[..., :3]*lit[..., None], P[..., 3], 'normal', side, (x0, y0, x1, y1), True))
        return o

class Pill:
    """rounded button or frosted glass panel with text. {"type":"pill","text","font","size","pad":[x,y],"fill":"#ffffff","ink":"#111111","glass":0..1}"""
    cue = 'pill'
    def __init__(s, d, R):
        s.d = d; s.t0, s.t1 = d['t0'], d['t1']; s.L = Line(dict(t=d['text'], font=d.get('font', 'bold'), size=d.get('size', 54), track=d.get('track', -30))); px, py = d.get('pad', [46, 30]); q = SS; w, h = int((s.L.w+2*px)*q), int((s.L.cap+2*py)*q); m = rounded(w, h, int(d.get('corner', 999) if d.get('corner', 999) < h/2 else h/2)); t = np.zeros((h, w), np.float32)
        for g, gx, gy, _ in s.L.g: warp_into(t, g, np.array([[1, 0, gx+px*q], [0, 1, gy+h-py*q], [0, 0, 1.]]))
        f, i = hexrgb(d.get('fill', '#ffffff')), hexrgb(d.get('ink', '#111111')); s.spr = np.dstack([(f*(1-t[..., None]) + i*t[..., None])*m[..., None], m]); s.spr = np.pad(s.spr, ((2, 2), (2, 2), (0, 0))); s.sh = cv2.GaussianBlur(np.pad(m, 60), (0, 0), 22)
    def paints(s, t, ctx):
        if t < s.t0 or t > s.t1 + .25: return []
        u, v = (t-s.t0)*FPS, (t-s.t1)*FPS; sc = (.5+.5*ease(u/10, 'back'))*(1-.4*ease(v/6, 'in2') if v > 0 else 1); op = ease((u+1)/4, 'lin')*(1-ease(v/6, 'lin') if v > 0 else 1); pu = s.d.get('pulse'); sc *= 1 + (.035*max(0, math.sin((t-s.t0)*2*math.pi/pu))**2 if pu and u > 14 else 0); h, w = s.spr.shape[:2]; B = ctx.anchor(s.d, t) @ rotm(s.d.get('rot', 0), sc/SS); A = np.zeros((ctx.h, ctx.w, 4), np.float32); S = np.zeros((ctx.h, ctx.w), np.float32)
        r = warp_into(A, s.spr, B @ np.array([[1, 0, -w/2], [0, 1, -h/2], [0, 0, 1.]]), op, 'add'); e = warp_into(S, s.sh, ctx.k_off(0, 10) @ B @ np.array([[1, 0, -s.sh.shape[1]/2], [0, 1, -s.sh.shape[0]/2], [0, 0, 1.]]), op*.35)
        if not r: return []
        return [Paint(np.zeros(3, np.float32), S[e[1]:e[3], e[0]:e[2]], 'normal', s.d.get('side', 'front'), e), Paint(A[r[1]:r[3], r[0]:r[2], :3], A[r[1]:r[3], r[0]:r[2], 3], 'normal', s.d.get('side', 'front'), r, True)]
KINDS = dict(text=Text, card=Card, carousel=Carousel, pill=Pill)

def ctx_k(anchor, a, b): return (a+b)/2
def lay(img, p, keep=None):
    """blends a Paint into img. keep = (1 - person alpha) for things that are behind the person"""
    x0, y0, x1, y1 = p.box; v = img[y0:y1, x0:x1]; a = p.a if keep is None else p.a*keep[y0:y1, x0:x1]; a = a[..., None]
    if p.blend == 'diff': v += (np.abs(v - p.rgb) - v)*a                 # Difference: white type turns into the opposite of what is behind it
    elif p.blend == 'add': v += (1-np.minimum(v, 1))*p.rgb*a             # screen
    elif p.premul: v += (p.rgb*(1 if keep is None else keep[y0:y1, x0:x1][..., None])) - v*a
    else: v += (p.rgb - v)*a
def closed(X):
    """fills a hole from its rim inwards: shrink the picture until the hole is gone, then bring only the missing part back up. X = rgb + weight"""
    w = np.clip((X[..., 3:]-.6)/.4, 0, 1); P = [np.dstack([X[..., :3]*w, w])]
    while min(P[-1].shape[:2]) > 3: P.append(cv2.pyrDown(P[-1]))
    o = P[-1][..., :3]/np.maximum(P[-1][..., 3:], 1e-4)
    for q in P[-2::-1]: u = cv2.pyrUp(o, dstsize=(q.shape[1], q.shape[0])); w = np.clip(q[..., 3:], 0, 1); o = q[..., :3] + u*(1-w)
    return o

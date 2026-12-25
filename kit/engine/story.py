"""Story beats for a one-take film: light that follows the story, old paper that answers the voice, and things that happen at a stop.
    from onetake import *; from story import *
    python3 story.py lights tex/                 # draws the light pictures every helper below needs: flame, glow, rays, bolt, fog, blob, vig, black
Part 1 makes files, once, in the prep step. Part 2 returns layers for the scene."""
import json, math, os, random, sys
import numpy as np, cv2
from onetake import *
FLOOR = [1600.]                                  # height of the floor of the set
WARM, CANDLE, COOL = (1.12, .86, .62), (1.15, .80, .50), (.84, 1., 1.12)      # light colours, r g b
def blur(a, s): return cv2.GaussianBlur(a, (0, 0), s)
def read(p, alpha=False): a = cv2.imread(p, cv2.IMREAD_UNCHANGED if alpha else 1); assert a is not None, f'{p} is missing'; return a.astype(np.float32)
def write(p, a): os.makedirs(os.path.dirname(p) or '.', exist_ok=True); cv2.imwrite(p, np.clip(a, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 3] if p.endswith('png') else [cv2.IMWRITE_JPEG_QUALITY, 95])
def noise(h, w, s, seed=0): n = blur(np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32), s); return n/n.std()
bgr = lambda c: np.array(c[::-1], np.float32)

# ---------- 1. files, made once ----------
def lights(d='tex'):
    y, x = np.mgrid[0:400, 0:400].astype(np.float32)-200; r = np.hypot(x, y)/200; edge = np.clip((1-r)/.25, 0, 1); one = np.ones_like(r)
    write(f'{d}/flame.png', ((np.exp(-(r/.10)**2)+.34*np.exp(-(r/.30)**2)+.13*np.exp(-(r/.62)**2))*edge)[..., None]*bgr((255, 176, 96)))
    write(f'{d}/glow.png', (np.exp(-(r/.45)**2)*edge)[..., None]*bgr((255, 170, 90))); write(f'{d}/blob.png', np.dstack([one*0]*3+[255*np.exp(-(r/.5)**2)*edge])); write(f'{d}/black.png', np.dstack([np.zeros((8, 8, 3)), np.full((8, 8), 255)]))
    n = noise(500, 1000, 38, 2); write(f'{d}/fog.png', np.dstack([np.full((500, 1000, 3), 200.)]+[255*np.clip(n*.5+.3, 0, 1)*np.clip(1-np.abs(np.linspace(-1, 1, 500)), 0, 1)[:, None]*np.clip(3-3*np.abs(np.linspace(-1, 1, 1000)), 0, 1)[None]]))
    y, x = np.mgrid[0:960, 0:540].astype(np.float32); write(f'{d}/vig.png', np.dstack([np.zeros((960, 540, 3)), 255*np.clip(np.hypot((x/540-.5)*1.05, (y/960-.5)*.95)/.72-.35, 0, 1)**1.6*1.7]))
    q = random.Random(11); m = np.zeros((1500, 900), np.float32)
    def run(x, y, l, ang, w, dep):
        while l > 0 and y < 1490:
            s = q.uniform(16, 46); a = ang+q.uniform(-.62, .62); u, v = x+s*math.sin(a), y+s*math.cos(a); cv2.line(m, (int(x), int(y)), (int(u), int(v)), 1., max(1, round(w)), cv2.LINE_AA); x, y = u, v; l -= s; w = max(1., w*.985)
            if dep and q.random() < .13: run(x, y, l*q.uniform(.2, .45), ang+q.choice((-1, 1))*q.uniform(.5, 1.), w*.5, dep-1)
    run(520, 0, 1500, -.1, 6, 2); write(f'{d}/bolt.png', np.clip(m+blur(m, 5)*1.6+blur(m, 22)*2.2+blur(m, 70)*2.6, 0, 1)[..., None]*bgr((214, 232, 255)))
    y, x = np.mgrid[0:1400, 0:1400].astype(np.float32); X, Y = (x-420)/1400, y/1400; o = np.zeros_like(x)
    for i in range(9): a = .12+.085*i+q.uniform(-.015, .015); o += q.uniform(.35, 1.)*np.exp(-((X-Y*math.tan(a))/(.012+.05*Y*q.uniform(.4, 1.)))**2)
    o = blur(o, 7)*np.clip(1.15-Y*1.05, 0, 1)*np.clip(Y*8+.4, 0, 1); write(f'{d}/rays.png', (o/o.max())[..., None]*bgr((255, 214, 150)))
def lit_wall(src, out, x0, x1, spots, tile=1500, base=.12, y0=-1500, y1=2700, res=.62):
    """a wall from one texture with the light painted in, so every place on the path has its own. spots = [(x, y, rx, ry, strength, colour)] in world units. Returns the layer"""
    t = read(src); n = int(tile*res); w, h = int((x1-x0)*res), int((y1-y0)*res); t = cv2.resize(t, (n, n), interpolation=cv2.INTER_AREA); t = t+(t-blur(t, 1.2))*.7; t *= 118/t.mean(); a = np.tile(t, (h//n+2, w//n+2, 1))[:h, :w]
    X, Y = (np.arange(w)/res+x0)[None, :, None], (np.arange(h)/res+y0)[:, None, None]; g = np.full((h, w, 3), base, np.float32)
    for x, y, rx, ry, k, c in spots: g += k*np.exp(-((X-x)/rx)**2-((Y-y)/ry)**2)*bgr(c)
    v = cv2.resize(noise(h//10+1, w//10+1, 9, 7), (w, h)); a = a*g*(1+.1*v[..., None]); y = a.mean(2, keepdims=True); write(out, y+(a-y)*.8); return dict(type='image', src=out, pos=[(x0+x1)/2, (y0+y1)/2, 880], w=float(x1-x0))
def lit_floor(src, out, x0, x1, spots, tile=1300, n=9):
    """a floor with pools of light, already cut into strips. spots = [(x, width, strength)]. Use the same x0 and x1 in floor()"""
    t = read(src); r = .5; w, h = int((x1-x0)*r), int(1300); t = cv2.resize(t, (int(tile*r),)*2, interpolation=cv2.INTER_AREA); t *= 120/t.mean(); a = np.tile(t, (h//t.shape[0]+2, w//t.shape[1]+2, 1))[:h, :w]; X = (np.arange(w)/r+x0)[None, :, None]; g = np.full((1, w, 3), .10, np.float32)
    for x, rx, k in spots: g = g+k*.62*np.exp(-((X-x)/rx)**2)*bgr(WARM)
    write(out+'.jpg', a*g*np.linspace(.75, 1., h)[:, None, None]); cut_floor(out+'.jpg', out, n=n)
def wooden_post(src, out='set/post.jpg'):
    """a round post from a plank texture. Stands where one wall ends and the next begins, and hides the seam"""
    p = cv2.rotate(cv2.resize(read(src), (2048, 2048)), cv2.ROTATE_90_CLOCKWISE)[:, 220:420]; p = np.concatenate([p, p[::-1]], 0); write(out, p*(np.sin(np.linspace(.12, 3.02, 200))[None, :, None]**.8)*.62*bgr(WARM))
def words_on_line(page, box, gap=20):
    """boxes of the printed words on one line. box = (x0, y0, x1, y1) in pixels of the page. Look at the result: old type is uneven, so gap needs a try or two"""
    x0, y0, x1, y1 = box; c = read(page).mean(2)[y0:y1, x0:x1]; on = (np.clip(blur(c, 60)-c-34, 0, 255) > 18).sum(0) > 1; W = []; st = None; last = -99
    for i in np.flatnonzero(on):
        if st is None: st = i
        elif i-last > gap: W.append((st, last)); st = i
        last = i
    return [(int(x0+a), y0, int(x0+b), y1) for a, b in W+([(st, last)] if st is not None else []) if b-a > 6]
def light_words(page, boxes, name, pad=50, colour=(1.13, 1.04, .96), d='tex'):
    """cuts every word out of the BRIGHT page and saves it with a soft edge. On the darkened page the words then light up one by one with lit_words()"""
    a = read(page); h, w = a.shape[:2]; J = []
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        X0, Y0, X1, Y1 = max(0, x0-pad), max(0, y0-pad), min(w, x1+pad), min(h, y1+pad); m = np.zeros((Y1-Y0, X1-X0), np.float32); e = int(pad*.62); cv2.rectangle(m, (e, e), (X1-X0-e, Y1-Y0-e), 1., -1)
        write(f'{d}/{name}_{i}.png', np.dstack([np.clip(a[Y0:Y1, X0:X1]*bgr(colour), 0, 255), blur(m, pad*.22)*255])); J.append([(X0+X1)/2/w, (Y0+Y1)/2/h, (X1-X0)/w])
    json.dump(dict(aspect=h/w, words=J), open(f'{d}/{name}.json', 'w')); return len(J)
def reveal(src, out, n=37, soft=70):
    """frames that write a picture on from left to right: a signature, a line of ink"""
    s = read(src, True); w = s.shape[1]; x = np.arange(w)[None]
    for i in range(n): q = s.copy(); q[..., 3] *= np.clip((i/(n-1)*(w+2*soft+20)-soft-10-x)/soft+1, 0, 1); write(f'{out}/{i:03d}.png', q)
def strike(out='set/strike', colour=(214, 34, 26), n=9, w=1500, h=150, seed=3):
    """frames of one dry brush stroke, to cross a word out"""
    r = np.random.default_rng(seed); x = np.arange(w); y = np.arange(h)[:, None]; e = lambda s: blur(r.normal(0, 1, (1, w)).astype(np.float32), s)[0]*40; up, dn = 22+e(26)+6*np.sin(x/190.), h-26+e(22); a = np.clip(y-up[None], 0, 1.5)/1.5*np.clip(dn[None]-y, 0, 1.5)/1.5
    b = cv2.resize(r.normal(0, 1, (h//2, 14)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC); a = a*np.clip(1-np.clip(b-.9+np.clip((x-w*.62)/(w*.38), 0, 1)[None]*1.1, 0, 1)*1.5, 0, 1); c = np.ones((h, w, 3), np.float32)*bgr(colour)*(1+.06*np.clip(b, -1, 1))[..., None]
    for i in range(n): u = 1-(1-(i+1)/n)**2; write(f'{out}/{i:03d}.png', np.dstack([c, a*np.clip((u*(w+60)-x)/40, 0, 1)[None]*255]))
def stamp_ink(word, out, colour=(206, 30, 26), size=340, seed=5):
    """a rubber stamp with uneven ink, as a picture. text() is too clean for paper"""
    f = ImageFont.truetype(ANTON, size); b = f.getbbox(word); w, h = b[2]-b[0]+120, b[3]-b[1]+120; im = Image.new('L', (w, h)); from PIL import ImageDraw; ImageDraw.Draw(im).text((60-b[0], 60-b[1]), word, font=f, fill=255); write(out, np.dstack([np.ones((h, w, 3), np.float32)*bgr(colour), np.asarray(im)*np.clip(1.45+noise(h, w, 3, seed)*.55, 0, 1)]))
def stamp_on(page, stamp, out, u, v, w, deg=6):
    """prints the stamp INTO the page, so it turns and moves with the paper. u, v = centre, w = width, all as a share of the page width and height"""
    p, s = read(page), read(stamp, True); h_, w_ = p.shape[:2]; k = w*w_/s.shape[1]; M = cv2.getRotationMatrix2D((s.shape[1]/2, s.shape[0]/2), deg, k); M[0, 2] += u*w_-s.shape[1]/2; M[1, 2] += v*h_-s.shape[0]/2; q = cv2.warpAffine(s, M, (w_, h_), flags=cv2.INTER_AREA); a = q[..., 3:]/255; write(out, p*(1-a)+(p/255*.25+.75)*q[..., :3]*a)

# ---------- 2. layers ----------
def put(src, x, y, w, z=0., **k): """a picture at a place in the WORLD. img(..., cam=) places it on the screen of a stop instead"""; return dict(type='image', src=src if '/' in src else TEX[0]+src+('' if '.' in src else '.png'), pos=[x, y, z], w=w, **k)
def seq(f, a, b, hz=30): return curve(f, a, b, hz)
def flash(times, base=1., k=1.6):
    """brightness of a lightning flash: two beats, then a slow fall. times = [(second, strength)]. Use as bright=tinted(flash(...), ...)"""
    return lambda t: base+sum(k*a*(math.exp(-(t-q)/.07)*(t >= q)+.75*math.exp(-(t-q-.13)/.20)*(t >= q+.13)) for q, a in times)
def tinted(f, colour, a, b, hz=30): return seq(lambda t: [f(t)*c for c in colour], a, b, hz)
def bolt(t, z, sx, sy, sw, cam=REST, a=1.): return img('bolt', z, sx, sy, sw, cam=cam, blend='screen', dof=False, nomb=True, opacity=[[t, 0, 'linear'], [t+.02, a, 'linear'], [t+.07, .25*a, 'linear'], [t+.12, .95*a, 'linear'], [t+.42, 0, 'soft']], **{'in': t, 'out': t+.44})
def rain(n, box, seed=5, op=.55, vel=(-1100, 4200, 0), size=2., **k): return dict(type='particles', n=n, seed=seed, box=box, vel=list(vel), color=[160, 184, 205], turb=0, size=size, opacity=op, **dict(dict(z=-300), **k))
def dust(n, box, seed=9, op=.4, **k): return dict(type='particles', n=n, seed=seed, box=box, vel=[10, -14, 0], color=[255, 236, 205], turb=40, size=2.4, opacity=op, maxstreak=14, **dict(dict(z=-200), **k))
def bob(L, up=20, side=30, speed=1.3, phase=0., tilt=0., a=0., b=60.):
    """things on water: rises, slides and leans"""
    L['dy'] = seq(lambda t: up*math.sin(t*speed+phase)+up*.35*math.sin(t*speed*1.7+phase*2), a, b, 16); L['dx'] = seq(lambda t: side*math.sin(t*speed*.5+phase), a, b, 16)
    if tilt: L['rot'] = seq(lambda t: tilt*math.sin(t*speed+2.)+tilt*.36*math.sin(t*speed*1.84), a, b)
    return L
def before(L, z=-1100):
    """draws the layer in front of the floor without moving it. The floor strips reach forward to about -1050, so a person cut off at the waist loses the bottom half without this. Above -1395 it also lies over the dark frame"""
    L['z'] = z; return L
def on_floor(src, x, z, w, y=None, **k):
    """a cutout that stands on the floor, with its contact shadow"""
    y = FLOOR[0] if y is None else y; s = Image.open(TEX[0]+src+'.png').size; h = w*s[1]/s[0]; return [dict(put('blob', x+10, y-10, w*1.25, z+4, opacity=.7), stretch=h*.22), stand(src, x, y+4, w, z, **k)]
def candles(src, x, z, h, flames, y=None, size=.7, **k):
    """a candle holder with a living glow on every wick. flames = [(u, v)] wick positions as a share of the picture"""
    s = Image.open(TEX[0]+src+'.png').size; w = h*s[0]/s[1]; y = FLOOR[0] if y is None else y; return on_floor(src, x, z, w, y, **k)+[put('flame', x+(u-.5)*w, y-h*(1-v), h*size, z-3, blend='screen', opacity=.7, bflick=[.16, 7.+i*.7, i*3+x % 7], dof=False) for i, (u, v) in enumerate(flames)]
def lit_words(name, x, y, w, times, z=-1., out=None, fade=.16, d=None):
    """the words from light_words() on a page that hangs straight at (x, y) with width w. One start time per word, taken from words.json. Darken the page itself to about .6 or nothing is seen"""
    J = json.load(open(f'{d or TEX[0].rstrip("/")}/{name}.json')); h = w*J['aspect']; assert len(times) == len(J['words']), f"{name}: {len(J['words'])} words, {len(times)} times"
    return [put(f'{name}_{i}', x+(u-.5)*w, y+(v-.5)*h, q*w, z-.05*i, opacity=[[t, 0, 'linear'], [t+fade, 1, 'soft']]+([[out, 1, 'linear'], [out+.6, 0, 'soft']] if out else []), **dict({'in': t}, **({'out': out+.65} if out else {}))) for i, ((u, v, q), t) in enumerate(zip(J['words'], times))]
def years(make, a, b, t, d=1.3, out=None, lead=.45, ease=.85):
    """a counter of years. make(text, last) returns the text layer. The first year waits lead seconds, the last one stays until out"""
    n = b-a; L = []; at = lambda i: t+d*(i/n)**ease
    for i in range(n+1):
        q = make(str(a+i), i == n); q['in'] = at(i) if i else t-lead; q['out'] = at(i+1) if i < n else (out or 1e9); q['counter'] = True
        if i == 0: q['opacity'] = [[t-lead, 0, 'linear'], [t, 1, 'soft']]
        L.append(q)
    return L
def turn_page(src, x, y, w, t, d=1.05, z=0., **k): """the top page turns over its left edge and uncovers what lies under it. (x, y) = centre of the page"""; return put(src, x-w/2, y, w, z, anchor=[0., .5], rot=seq(lambda s: [0, 108*J(s, t, d), 0], t-.1, t+d+.15), opacity=[[t+d*.65, 1, 'linear'], [t+d, 0, 'soft']], out=t+d+.01, **k)
def played(folder, t, pos, w, rate=30, out=None, off=.28, **k):
    """frames from reveal() or strike(): play once, then stay"""
    n = len([f for f in os.listdir(folder) if f.endswith('.png')]); e = t+(n-.4)/rate; b = dict(dict(type='image', src=f'{folder}/{n-1:03d}.png', pos=list(pos), w=w, **k), **{'in': e})
    if out: b.update(out=out+off, opacity=[[out, 1, 'linear'], [out+off, 0, 'soft']])
    return [dict(dict(type='video', src=f'{folder}/%03d.png', frames=n, rate=rate, t0=t, pos=list(pos), w=w, **k), **{'in': t, 'out': e}), b]
def spline(P, n=12):
    O = []
    for i in range(len(P)-1):
        a, b, c, d = P[max(0, i-1)], P[i], P[i+1], P[min(len(P)-1, i+2)]; O += [tuple(.5*(2*b[k]+(c[k]-a[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(3*b[k]-a[k]-3*c[k]+d[k])*t**3) for k in (0, 1)) for t in [j/n for j in range(n)]]
    return O+[tuple(P[-1])]
def route(P, z, cam, t, d=.95, colour=(190, 26, 18), width=9, **k):
    """a line drawn over a map. P = a few points in screen pixels of the stop cam"""
    q = spline(P); x0, y0 = min(a for a, _ in q)-30, min(b for _, b in q)-30; cv = [int(max(a for a, _ in q)-x0+30), int(max(b for _, b in q)-y0+30)]; p, s = place(z, x0+cv[0]/2, y0+cv[1]/2, 1., cam)
    return dict(type='draw', path=[[a-x0, b-y0] for a, b in q], canvas=cv, pos=p, scale=s, color=list(colour), width=width, progress=[[t, 0, 'linear'], [t+d, 1, (40, 60)]], **dict({'in': t}, **k))
def traveller(src, P, z, cam, t, d, sw, lift=85, tilt=3., **k):
    """a cutout that sails the route, with its shadow on the map"""
    q = spline(P); K = []; n = len(q)-1
    for i in range(int(d*30)+1): u = J(i/30, 0, d)*n; a = min(int(u), n-1); f = u-a; K.append([t+i/30, place(z, q[a][0]*(1-f)+q[a+1][0]*f, q[a][1]*(1-f)+q[a+1][1]*f-lift, 1., cam)[0], 'linear'])
    s = dict(type='image', src=f'{TEX[0]}{src}.png', pos=K, w=place(z, 0, 0, sw, cam)[1], rot=seq(lambda s: tilt*math.sin(s*2.2), t, t+d+2), **dict({'in': t}, **k)); return [dict(s, pos=[[a, [b[0]+40, b[1]+70, b[2]+200], e] for a, b, e in K], bright=0., blur=18, opacity=.5), s]
def forget(L, t, d=.95, lift=150):
    """a picture that is being lost: it blurs, rises and is gone. Returns shadow and picture"""
    L.update(opacity=[[t, 1, 'linear'], [t+d, 0, 'soft']], blur=[[t-.2, 0, 'linear'], [t+d, 26, 'soft']], dy=[[t-.2, 0, 'linear'], [t+d+.05, -lift, 'smooth']], out=t+d+.01); s = shadow(L, 24, 34, 20, .45, 40); s['blur'] = 22; return [s, L]
def frame_edges(t, op=.62): """a soft dark frame over the whole picture. It fades in after the hand-over, never on it"""; v = [[t, 0, 'linear'], [t+1.5, op, 'soft']]; return [dict(put('vig', W/2, H/2, W*1.02, 0, opacity=v), hud=True, nomb=True, stretch=H*1.02, z=-1390)]
if __name__ == '__main__':
    if sys.argv[1:2] == ['lights']: lights(sys.argv[2].rstrip('/') if len(sys.argv) > 2 else 'tex')
    else: print(__doc__)

"""Starter for a STORY FILM: 16 s, one camera path through four places. Live hook > page whose words light up with the voice > the dark and the years > the old man and his name.
It runs without a single picture of yours: prep draws stand-ins for whatever is missing in tex/. Replace them one by one.
    python3 story.py prep                                              # stand-ins, light, walls, floor, word cut-outs, signature. Again after every new picture
    python3 $PARALLAX_ENGINE/wake.py story.py hook 2.8 1.5 print --into paint
    python3 $PARALLAX_ENGINE/render.py story.py sheet.jpg --scale .25 --cols 8 --stills 0,1.5,2.7,2.8,2.9,3.5,4,5,6,7,8,8.8,9.4,10,11.2,12,13,14,15,15.9
Pictures in tex/: sky.jpg, figure.png (cutout), page.jpg (a straight scan), captive.png and old.png (cutouts), holder.png, sign.png (ink on nothing) | wall.jpg, stone.jpg, planks.jpg (any textures)"""
import json, os, sys
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.environ.get('PARALLAX_ENGINE', os.path.join(H_, '..', 'engine'))); os.chdir(H_)
from story import *
CREAM, RED, GOLD = [255, 240, 214], [226, 38, 26], [255, 196, 92]
CUT, END = 2.8, 16.                                    # the live shot becomes a print on the wall, and the end
PICW, PICY = 660., 740.                                # the print: width and height on the wall
PAGE, DARK, LAST = 1500., 3000., 4500.                 # x of the other three places
PY, PW = 860., 900.                                    # the page: height on the wall and width
LINE, GAP = [(150, 820, 1050, 900)], 13                # the printed line(s) that the voice reads, in pixels of page.jpg, and the smallest space between two words
SAID = [5.0, 5.35, 5.6, 5.95]                          # when each of its words is said. From words.json in a real film
FLAMES = [(.12, .16), (.5, .06), (.88, .16)]           # wicks of holder.png, as a share of the picture

PATH = Path(dict(x=0., y=PICY, d=fills(PICW), focus=0., ap=7.),
            [(CUT+.1, 1.9, dict(x=PAGE, y=930., d=1500., roll=-.8)),
             (6.3, 1.8, dict(x=DARK, y=930., roll=.5)),
             (8.3, 2.3, dict(x=DARK+10, y=880., d=1330.)),              # the slow push while the years run
             (10.7, 1.9, dict(x=LAST, y=930., d=1500., roll=-.4)),
             (13.2, 2.8, dict(x=LAST, y=905., d=1420., roll=0.))], alive=(CUT, 1e9), drift=(30., 13.))
CAM = [from_cam(s) for s in PATH.stops]                # CAM[1] page, CAM[3] dark after the push, CAM[4] last place

def stand_ins():
    """grey dolls in place of real pictures, so the film can be judged before the research is done"""
    has = lambda f: os.path.exists('tex/'+f); y, x = np.mgrid[0:1400, 0:1100].astype(np.float32)
    def bust(f, tone, gown):
        if has(f): return
        head = np.clip((1-np.hypot((x-550)/250, (y-420)/330))*40, 0, 1); body = np.clip((y-(760+.0016*(x-550)**2))/8, 0, 1)*np.clip((1400-y)/160, 0, 1); neck = np.clip((130-np.abs(x-550))/8, 0, 1)*np.clip((y-600)/20, 0, 1)*np.clip((900-y)/20, 0, 1); side = np.clip(1.15-(x-300)/900, .35, 1.1)
        c = np.ones((1400, 1100, 3), np.float32)*bgr(tone); c = c*(1-body[..., None])+bgr(gown)*body[..., None]; write('tex/'+f, np.dstack([c*side[..., None]*(1+.06*noise(1400, 1100, 3, 4))[..., None], 255*np.maximum(np.maximum(head, neck), body)]))
    bust('figure.png', (196, 160, 130), (40, 48, 70)); bust('captive.png', (120, 84, 62), (150, 44, 34)); bust('old.png', (190, 176, 156), (44, 36, 32))
    if not has('sky.jpg'): n = noise(900, 1400, 60, 1)*.6+noise(900, 1400, 18, 2)*.3; write('tex/sky.jpg', (np.clip(n*.5+.55, .05, 1.3)*110)[..., None]*bgr((.8, 1., 1.2)))
    for f, s, c in (('wall.jpg', (90, 3), (.95, .78, .6)), ('planks.jpg', (70, 3), (.9, .7, .5)), ('stone.jpg', (24, 24), (.9, .84, .76))):
        if not has(f):
            n = np.random.default_rng(len(f)).normal(0, 1, (1024, 1024)).astype(np.float32); n = cv2.GaussianBlur(n, (0, 0), sigmaX=s[1], sigmaY=s[0]); n /= n.std(); u = np.arange(1024); g = np.minimum(u % 171, 171-u % 171)/5 if s[0] != s[1] else np.full(1024, 9.); write('tex/'+f, (118*(1+.16*n)*np.clip(g, .25, 1)[None])[..., None]*bgr(c))
    if not has('page.jpg'):
        from PIL import ImageDraw
        im = Image.fromarray(np.clip(np.ones((1680, 1200, 3))*[232, 214, 178]*(1+.03*noise(1680, 1200, 30, 6))[..., None], 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        for i, (t, s) in enumerate((('A PAGE FROM THE BOOK', 74), ('the line before it, which nobody reads', 46), ('and one more line of small type', 46))): d.text((600, 220+130*i), t, font=font(SERIF, s), fill=(40, 30, 22), anchor='mm')
        d.text((600, 860), 'His own words here.', font=font(SERIF, 100), fill=(40, 30, 22), anchor='mm'); [d.text((600, 1010+70*i), 'the rest of the page goes on in small type', font=font(SERIF, 46), fill=(40, 30, 22), anchor='mm') for i in range(8)]; im.save('tex/page.jpg', quality=94)
    if not has('holder.png'):
        a = np.zeros((900, 420, 4), np.float32); R = lambda x0, y0, x1, y1, c: cv2.rectangle(a, (x0, y0), (x1, y1), (*[float(v) for v in c[::-1]], 255.), -1)
        for u, v in FLAMES: x0 = int(u*420); y0 = int(v*900); R(x0-14, y0+10, x0+14, y0+240, (232, 220, 196)); R(x0-30, y0+240, x0+30, y0+262, (150, 104, 48))
        R(36, 420, 384, 440, (150, 104, 48)); R(200, 320, 220, 850, (140, 96, 44)); R(120, 850, 300, 890, (120, 82, 38)); write('tex/holder.png', a)
    if not has('sign.png'):
        from PIL import ImageDraw
        im = Image.new('L', (900, 260)); ImageDraw.Draw(im).text((450, 130), 'A. Name', font=font(SERIF_I, 190), fill=255, anchor='mm'); write('tex/sign.png', np.dstack([np.ones((260, 900, 3), np.float32)*bgr((250, 232, 206)), np.asarray(im)]))
def prep():
    os.makedirs('tex', exist_ok=True); os.makedirs('set', exist_ok=True); lights('tex'); stand_ins(); W_ = {}
    W_['a'] = lit_wall('tex/wall.jpg', 'set/wall_a.jpg', -1700, 750, [(0, 640, 900, 1000, .9, WARM)])
    W_['b'] = lit_wall('tex/stone.jpg', 'set/wall_b.jpg', 750, 2250, [(PAGE-420, 500, 800, 1000, .6, CANDLE)])
    W_['c'] = lit_wall('tex/stone.jpg', 'set/wall_c.jpg', 2250, 3750, [(DARK, 500, 900, 900, .22, COOL)])
    W_['d'] = lit_wall('tex/stone.jpg', 'set/wall_d.jpg', 3750, 6400, [(LAST, 350, 1000, 900, .6, CANDLE)])
    json.dump(list(W_.values()), open('set/walls.json', 'w')); lit_floor('tex/planks.jpg', 'set/floor', -1700, 6400, [(0, 900, 1.), (PAGE, 700, .8), (DARK, 500, .25), (LAST, 900, .9)]); wooden_post('tex/planks.jpg')
    n = light_words('tex/page.jpg', sum((words_on_line('tex/page.jpg', b, GAP) for b in LINE), []), 'line'); reveal('tex/sign.png', 'set/sign'); print(n, 'words found on the line,', len(SAID), 'times in SAID', '' if n == len(SAID) else '  <- make them equal: change GAP or SAID')

def hook(t1):
    F = flash([(.2, .4), (1.95, 1.)]); return dict(t0=0., t1=t1, camera=dict(pos=curve(lambda t: (545-5*J(t, 0, 2.3), 900+55*J(t, 0, 2.3), -1290-210*J(t, -.35, 2.5)+70*J(t, 2.1, 4.)), 0, t1), focus=0., aperture=6., hand=0.), grade=dict(contrast=1.04, bloom=.12, vignette=.0), grain=0,
        layers=[img('sky.jpg', 1700, 540, 960, 3700, bright=tinted(F, (.85, .95, 1.06), 0, t1)), bolt(1.95, 1500, 300, 560, 640), text('HE WROTE', 420, 540, 300, 230, fit=900, color=CREAM), text('THE SONG', 380, 540, 590, 250, fit=900, color=CREAM), img('figure', 0, 540, 1290, 1180, bright=tinted(lambda t: 1+.2*(F(t)-1), (1., 1., 1.), 0, t1)),
                slam(text('AND THIS', -90, 540, 1450, 230, fit=860, color=RED, rot=-4), 2.0, .22, 1.35), rain(260, [[-900, -700, 200], [1900, 2300, 900]])])
def page():
    h = PW*Image.open('tex/page.jpg').size[1]/Image.open('tex/page.jpg').size[0]; p = put('page.jpg', PAGE, PY, PW, bright=[[4.3, [1., .97, .92], 'linear'], [5.0, [.60, .54, .44], 'soft']]); return [dict(p, pos=[PAGE+38, PY+56, 70], bright=0., blur=28, opacity=.6), p]+lit_words('line', PAGE, PY, PW, SAID)+candles('holder', PAGE-640, 320, 760, FLAMES)
def dark():
    c = CAM[3]; lit = [[6.4, .55, 'linear'], [7.7, 1.05, 'soft'], [8.1, 1.05, 'linear'], [9., .55, 'soft']]       # the light falls on the word 'silence'. Never under about .45 or the picture turns black
    return years(lambda s, last: text(s, 430, 540, 340, 340, fit=900, cam=c, color=GOLD if last else CREAM), 1754, 1788, 8.8, 1.3, out=12.2)+[before(img('captive', 0, 540, 1330, 1120, cam=c, bright=lit)), put('glow', DARK+1150, 800, 2600, 760, blend='screen', opacity=[[10.4, 0, 'linear'], [11.2, .30, 'soft'], [12.2, 0, 'soft']], out=12.25, **{'in': 10.4})]
def last():
    c = CAM[4]; o = before(img('old', 0, 540, 1420, 1180, cam=c)); L = [put('glow', LAST+40, 420, 2700, 840, blend='screen', opacity=[[11, .22, 'linear'], [12.6, .22, 'linear'], [13.6, .5, 'soft']], bflick=[.08, 2.6, 4]), put('rays', LAST+560, 380, 3000, 700, blend='screen', opacity=.4)]
    L += [rise(text('one', 430, 540, 250, 130, SERIF_I, cam=c, color=CREAM), 12.4, 120, .5), rise(text('ANSWER', 420, 540, 500, 280, fit=870, cam=c, color=GOLD), 12.7, 240, .65)]+candles('holder', LAST-520, 420, 900, FLAMES)+candles('holder', LAST+540, 470, 860, FLAMES)+[o]
    p, w = place(-110, 540, 1600, 560, c); return L+[before(q, -1395) for q in played('set/sign', 13.7, p, w, dof=False)]
def long_set():
    L = json.load(open('set/walls.json'))+floor('set/floor', 2350, FLOOR[0], 8100.)+[dict(type='image', src='set/post.jpg', pos=[x, 300, 820], w=200, stretch=3700.) for x in (750, 2250, 3750)]
    L += [dict(put('black', 14, PICY+26, PICW+40, 14, blur=20, opacity=.6, dof=False), stretch=PICW*16/9+40)]+(picture('print', (0, PICY, 0), PICW, CUT) if os.path.isdir('print') else [])
    L += page()+dark()+last()+[dust(110, [[-900, -300, -1200], [LAST+1100, 1700, 700]])]+frame_edges(CUT); return dict(t0=CUT, t1=END, camera=PATH.camera(CUT, END), layers=L, grade=NEUTRAL, grain=5)
def build(only=None):
    if only == 'hook': return dict(fps=30, size=[1080, 1920], dur=CUT+1.8, scenes=[hook(CUT+1.8)], overlay=[])
    a, b = hook(CUT), long_set(); a['grain'] = 5; link(CUT, 'the live shot becomes a print on the wall'); W_ = json.load(open('words.json')) if os.path.exists('words.json') else []
    for w in PATH.check(END): print('path:', w)
    print('cuts without a connection:', unconnected([a, b]) or 'none'); return dict(fps=30, size=[1080, 1920], dur=END, scenes=[a, b], overlay=captions(W_, y=1490, size=66, shade=2.4, skip=[(0, CUT), (SAID[0]-.1, SAID[-1]+.4), (12.3, 13.4)]) if W_ else [], grain=5)       # skip: where big type or the lit page already says it
if __name__ == '__main__' and sys.argv[1:] == ['prep']: prep()

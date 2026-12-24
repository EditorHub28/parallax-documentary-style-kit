"""Starter for a ONE-TAKE film: 12 s, one camera path, no visible cut. The live hook turns into a picture on the wall, the camera slides along the set to a second object, then to the product.
Pictures in tex/ (.png): plate, subject, front (the hook) | wall (any wall texture or room plate) | table (top view or flat wood) | object, product (cutouts)
    python3 onetake.py prep                                            # builds the long wall and the floor, once
    python3 $PARALLAX_ENGINE/wake.py onetake.py hook 2.6 1.6 print --into paint
    python3 $PARALLAX_ENGINE/render.py onetake.py sheet.jpg --scale .25 --cols 8 --stills 0,1,2.5,2.6,2.7,3.2,4,5,6,7,8,9,11
Order: 1. write the stops (what is said there), 2. write the moves, 3. stand the pictures on the stops, 4. add type and sound."""
import json, sys, os
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.environ.get('PARALLAX_ENGINE', os.path.join(H_, '..', 'engine'))); os.chdir(H_)
from onetake import *
CREAM, RED, INK = [255, 240, 214], [232, 36, 24], [40, 26, 16]
CUT, END = 2.6, 12.                         # the hand-over from live shot to picture on the wall, and the end
FLOOR, PICW, PICY = 1500., 640., 720.       # height of the table top, width and height of the picture on the wall
OBJ, PRO = 1500., 3000.                     # where the two later stops are. 1200 to 1800 apart is right for a slide of 1.8 s

# the whole film is this list: start, length, where to. Each move starts before the last one is quite over
PATH = Path(dict(x=0., y=PICY, d=fills(PICW), focus=0., ap=7.),
            [(CUT+.15, 1.8, dict(x=90., y=880., d=1750., roll=-.8)),
             (CUT+3.0, 1.85, dict(x=OBJ, y=1040., d=1420., roll=.7)),
             (CUT+6.0, 1.85, dict(x=PRO, y=1020., d=1500., roll=0.))], alive=(CUT, 1e9))

def prep():
    os.makedirs('set', exist_ok=True); even_light('tex/wall.png', 'set/even.png'); print('wall is', round(long_wall('set/even.png', 'set/wall.png', n=4), 2), 'times as wide as high'); even_light('tex/table.png', 'set/top.png', level=70); cut_floor('set/top.png', 'set/floor')
def hook(t1):
    return dict(t0=0., t1=t1, camera=dict(pos=[[0, [540, 900, -1150], 'linear'], [1.5, [540, 960, -1500], 'smooth'], [t1, [540, 950, -1430], 'linear']], focus=0., aperture=9., hand=0.),
                layers=[img('plate', 1700, 540, 900, 1700), text('1901', 420, 540, 420, 420, fit=1000, color=CREAM), img('subject', 0, 540, 1205, 1010), img('front', -560, 540, 1625, 2150)], grade=dict(contrast=1.04, bloom=.2, vignette=.2), grain=6)
def long_set():
    s1, s2, s3 = PATH.stops[1:4]; a, b, c = map(from_cam, (s1, s2, s3))
    wall = Image.open('set/wall.png').size; ww = 7600.; L = [dict(type='image', src='set/wall.png', pos=[1500, 300, 880], w=ww, stretch=max(3600., ww*wall[1]/wall[0]))] + floor('set/floor', 1500, FLOOR, 8200.)
    L += [dict(type='image', src='print/000.jpg', pos=[14, PICY+20, 12], w=PICW+30, stretch=PICW*16/9+30, bright=0., blur=18, opacity=.55, dof=False)] + picture('print', (0, PICY, 0), PICW, CUT)
    L += [stand('object', OBJ, FLOOR, 600, 60), stand('product', PRO, FLOOR, 430, 60)]
    L += [slam(text('STAMP', -120, 540, 640, 235, fit=880, cam=a, color=RED, rot=-7), 4.5, out=6.4), rise(text('One idea here.', 500, 540, 330, 120, SERIF, fit=940, cam=b, color=CREAM), 7.4, 110, out=9.2), rise(text('Your line here.', 500, 540, 380, 110, SERIF, fit=940, cam=c, color=CREAM), 10.3, 110)]
    return dict(t0=CUT, t1=END, camera=PATH.camera(CUT, END), layers=L, grade=NEUTRAL, grain=6)
def build(only=None):
    if only == 'hook': return dict(fps=30, size=[1080, 1920], dur=CUT+1.8, scenes=[hook(CUT+1.8)], overlay=[])
    a, b = hook(CUT), long_set(); link(CUT, 'the live shot goes on inside the picture'); W_ = json.load(open('words.json')) if os.path.exists('words.json') else []
    for w in PATH.check(END): print('path:', w)
    print('cuts without a connection:', unconnected([a, b]) or 'none'); return dict(fps=30, size=[1080, 1920], dur=END, scenes=[a, b], overlay=captions(W_, y=1470, size=58) if W_ else [])
if __name__ == '__main__' and sys.argv[1:] == ['prep']: prep()

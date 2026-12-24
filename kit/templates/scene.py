"""Starter: hook, place, product. Copy this folder, put pictures in tex/, words.json from engine/words.py, then change names and times.
Every img() is: name, z depth, screen x, screen y, screen width (as seen by the rest camera)."""
import json, sys, os
sys.path.insert(0, os.environ.get('PARALLAX_ENGINE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine')))
from dsl import *
CREAM, RED, GREEN = [255, 240, 214], [232, 36, 24], [16, 66, 34]

def build():
    W_ = json.load(open('words.json')) if os.path.exists('words.json') else []
    dust = lambda n=50, seed=3: dict(type='particles', maxstreak=14, n=n, seed=seed, box=[[-900, -400, -900], [1980, 2300, 1200]], vel=[12, -16, 0], size=2.2, color=[255, 236, 205], pos=[540, 960, -400], opacity=.5)
    # 1 HOOK. face + object + number in frame 0, camera starts too close and lands
    s1 = dict(t0=0., t1=3.0, camera=dict(pos=[[0, [540, 900, -1130], 'linear'], [.55, [540, 960, -1500], 'land'], [3.0, [540, 950, -1400], 'linear']], focus=0., aperture=9.),
              layers=[img('plate', 1700, 540, 900, 1700), text('1901', 420, 540, 420, 420, fit=1000, color=CREAM, glow=[40, .4, [255, 120, 40]]), img('subject', 0, 540, 1205, 1010), img('front', -560, 540, 1625, 2150), dust()], grade=dict(contrast=1.06, bloom=.25, vignette=.3), grain=8)
    # 2 PLACE. slow push, one stamp on the word
    s2 = dict(t0=3.0, t1=6.0, camera=dict(pos=[[3.0, [540, 960, -1500], 'linear'], [6.0, [540, 940, -1330], 'linear']], focus=0., aperture=9.),
              layers=[img('plate2', 1700, 540, 930, 1700), img('object', 0, 540, 1150, 820), slam(text('STAMP', -200, 540, 560, 235, fit=900, color=RED, rot=-7), 4.2), dust(seed=5)], grade=dict(contrast=1.06, bloom=.2, vignette=.3), grain=8)
    # 3 PRODUCT. bright, clean, less grain
    s3 = dict(t0=6.0, t1=9.0, camera=dict(pos=[[6.0, [540, 960, -1390], 'linear'], [6.8, [540, 960, -1500], 'land'], [9.0, [540, 960, -1430], 'linear']], focus=0., aperture=8.),
              layers=[img('plate3', 1700, 540, 930, 1700), rise(text('Your line here.', 400, 540, 400, 98, SERIF, fit=940, color=GREEN), 6.5, 90), img('product', 0, 540, 1215, 510)], grade=dict(contrast=1.03, bloom=.1, vignette=.16), grain=3.5)
    # connected cuts: one smooth slide, and the next object is already on its way in. It arrives with no speed of its own, so nothing jumps at the cut.
    # More links (dive, join, match) in the style bible. For a film with no cuts at all start from onetake.py
    truck(s1, s2, 3.0, dist=560, distB=210); carry(s1, s2, s2['layers'][1], 3.0, 1.1, (1050, 0, 0))
    truck(s2, s3, 6.0, dist=560, distB=210); carry(s2, s3, s3['layers'][2], 6.0, 1.1, (1050, 0, 0))
    print('cuts without a connection:', unconnected([s1, s2, s3]) or 'none')
    return dict(fps=30, size=[1080, 1920], dur=9.0, scenes=[s1, s2, s3], overlay=captions(W_, y=1470, size=58) if W_ else [])

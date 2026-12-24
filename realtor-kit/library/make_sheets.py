#!/usr/bin/env python3
"""make_sheets.py : draws the design sheets in library/designs with the real engine on drawn pictures, so nobody's footage is in this repository.
Run it again after a change in engine/ to see at a glance what every link and every component looks like now."""
import os, sys, json, tempfile, shutil, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '../engine'))
from render import Render, FPS
SW, SH = 720, 1280; rng = np.random.default_rng(4)
def grad(a, b, h=SH): t = np.linspace(0, 1, h)[:, None, None]; return np.repeat((np.array(a)*(1-t) + np.array(b)*t), SW, 1).astype(np.uint8)
def tree(im, x, y, r, c):
    for _ in range(70): p = rng.normal(0, .42, 2)*r; cv2.circle(im, (int(x+p[0]), int(y+p[1])), int(r*rng.uniform(.14, .32)), [int(v*rng.uniform(.75, 1.2)) for v in c], -1, cv2.LINE_AA)
def box(im, a, b, c): cv2.rectangle(im, a, b, c, -1, cv2.LINE_AA)
def outside():
    im = grad((246, 242, 236), (250, 250, 250)); box(im, (0, 860), (SW, SH), (70, 140, 88)); [tree(im, x, 640, 150, (52, 104, 60)) for x in (30, 160, 600, 700)]
    box(im, (120, 600), (600, 900), (120, 130, 142)); cv2.fillPoly(im, [np.int32([[80, 610], [360, 430], [640, 610]])], (62, 60, 78), cv2.LINE_AA); box(im, (300, 670), (420, 900), (88, 62, 38)); box(im, (400, 780), (408, 800), (120, 200, 230)); [box(im, (x, 680), (x+90, 780), (220, 206, 180)) for x in (160, 470)]; tree(im, 80, 760, 120, (48, 110, 66)); return im
def kitchen():
    im = grad((206, 216, 226), (190, 202, 214)); box(im, (0, 420), (SW, 860), (226, 230, 234)); [box(im, (x, 440), (x+150, 640), (70, 58, 48)) for x in (0, 156, 414, 570)]; cv2.fillPoly(im, [np.int32([[320, 520], [400, 520], [450, 640], [270, 640]])], (180, 184, 188), cv2.LINE_AA); box(im, (0, 800), (SW, 840), (244, 246, 248)); box(im, (0, 840), (SW, 1100), (74, 60, 50)); box(im, (0, 1100), (SW, SH), (96, 140, 182)); box(im, (290, 780), (430, 800), (40, 40, 40)); return im
def room():
    im = grad((214, 222, 228), (198, 208, 216)); box(im, (0, 1000), (SW, SH), (178, 190, 200)); box(im, (0, 0), (70, SH), (246, 248, 250)); box(im, (230, 520), (560, 800), (216, 196, 150)); cv2.line(im, (395, 520), (395, 800), (250, 250, 250), 10); box(im, (160, 900), (640, 1110), (120, 136, 164)); [box(im, (x, 850), (x+130, 930), (236, 238, 242)) for x in (190, 470)]; return im
def aerial():
    im = grad((248, 244, 238), (250, 250, 250)); box(im, (0, 420), (SW, SH), (66, 118, 74)); [tree(im, rng.uniform(0, SW), y, 24 + (y-420)*.12, (50, 104, 62)) for y in np.linspace(440, 1260, 70)]; box(im, (300, 780), (430, 850), (110, 118, 130)); cv2.fillPoly(im, [np.int32([[285, 785], [365, 735], [445, 785]])], (64, 62, 82), cv2.LINE_AA); return im
def project(d):
    os.makedirs(d + '/frames'); S = [outside(), kitchen(), room(), aerial()]; n = 40
    for a, im in enumerate(S):
        for i in range(n): cv2.imwrite(f'{d}/frames/{a*n+i:05d}.jpg', im, [1, 92])
    json.dump(dict(video='', w=SW, h=SH, n=n*len(S), fps=30, shots=[dict(i=a, s=a*n, e=(a+1)*n, person=False) for a in range(len(S))], head={}, hands={}), open(d + '/prep.json', 'w')); open(d + '/words.json', 'w').write('[]')
def label(im, t, y=22, s=.52): cv2.putText(im, t, (10, y), 0, s, (30, 30, 30), 1, cv2.LINE_AA)
def links(d):
    DOOR = [[300, 670], [420, 670], [420, 900], [300, 900]]; A = dict(outside=0, kitchen=40, room=80, aerial=120)
    J = [('dive: the same thing is in both pictures', 'aerial', 'outside', dict(kind='dive', a=[365, 790], b=[360, 700], out=8, **{'in': 13})), ('match: two points on the same thing', 'kitchen', 'kitchen', dict(kind='match', a=[[330, 520], [390, 520]], b=[[270, 640], [450, 640]], out=9, **{'in': 12})), ('portal: a door that opens', 'outside', 'kitchen', dict(kind='portal', plane='door', poly=DOOR, door=DOOR, hinge='left', glow=.3, out=16, **{'in': 12})), ('pan: the camera turns, the counters line up', 'kitchen', 'room', dict(kind='pan', dir='left', dy=0, out=8, **{'in': 12})), ('truck: past a door jamb', 'kitchen', 'room', dict(kind='truck', dir='right', out=8, **{'in': 13})), ('crane: the sky they share', 'outside', 'aerial', dict(kind='crane', key=.86, horizon=620, out=8, top=60, **{'in': 16})), ('cranedown: down from the sky to the door', 'aerial', 'outside', dict(kind='cranedown', out=8, **{'in': 15}))]
    rows = []
    for t, a, b, l in J:
        E = dict(shots=[dict(id='a', at=0, speed=.5, focus=[540, 960], cam=[[0, 1.04, 0, 0, 0, 'lin'], [2, 1.08, 0, 0, 0]], **{'from': A[a]+4}), dict(id='b', at=1, speed=.5, link=l, focus=[540, 960], cam=[[-.6, 1.04, 0, 0, 0, 'lin'], [2, 1.1, 0, 0, 0]], **{'from': A[b]+4})], planes=dict(door=dict(frame=8, quad=DOOR, canvas=[240, 460], track=[[200, 480, 560, 950]])), end=2, layers=[], music={}); json.dump(E, open(d + '/edit.json', 'w')); R = Render(d, 'edit.json', .17); R.track_plane('door') if l['kind'] == 'portal' else None
        K = R.links[0]; F = [int(round(v*FPS)) for v in np.linspace(K.t0, K.t1, 9)]; r = np.hstack([np.hstack([R.frame(n), np.full((R.h, 6, 3), 255, np.uint8)]) for n in F]); bar = np.full((34, r.shape[1], 3), 255, np.uint8); label(bar, t); rows += [bar, r]
    cv2.imwrite(HERE + '/designs/links.jpg', np.vstack(rows), [1, 86])
def parts(d):
    PR = json.load(open(HERE + '/presets.json'))['layers']; T = []
    for name, l in PR.items():
        l = json.loads(json.dumps(l)); l.pop('about', None)
        if l.get('tex', {}).get('map') or l.get('tex', {}).get('file'): continue
        A = 0 if name.startswith('hero') else 40; sky = 'sky' in name
        if l['type'] == 'card': l['tex'] = {'frame': 90}; l.pop('moves', None)
        if l['type'] == 'carousel': l['frames'] = [10, 50, 90, 130, 10, 50, 90, 130]
        l.update(at=.2, out=9, shot='a', anchor='screen', pos=[540, 1000 if l['type'] in ('card', 'carousel') else 560 if sky else 420 if 'ceiling' in name else 800]); l.pop('says', None); l.pop('out_fx', None)
        E = dict(vars=dict(accent='#fc96ee'), shots=[dict(id='a', at=0, speed=.01, focus=[540, 960], cam=[[0, 1.35 if name.startswith('hero') else 1.0, 0, 0, 0]], **{'from': 130 if sky else A+4 if not name.startswith('hero') else 124, 'nomatte': True})], end=10, layers=[l], music={}); json.dump(E, open(d + '/edit.json', 'w')); R = Render(d, 'edit.json', .3); im = R.frame(int(1.6*FPS)); bar = np.full((34, R.w, 3), 255, np.uint8); label(bar, name); T.append(np.vstack([bar, im]))
    w = 5
    while len(T) % w: T.append(np.full_like(T[0], 255))
    cv2.imwrite(HERE + '/designs/parts.jpg', np.vstack([np.hstack([np.hstack([x, np.full((x.shape[0], 8, 3), 255, np.uint8)]) for x in T[i:i+w]]) for i in range(0, len(T), w)]), [1, 88])
if __name__ == '__main__':
    d = tempfile.mkdtemp()
    try: project(d); links(d); parts(d); print('wrote', HERE + '/designs')
    finally: shutil.rmtree(d)

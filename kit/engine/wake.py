#!/usr/bin/env python3
"""wake.py <scene.py> <name> <start s> <seconds> <folder> --into paint|live|ink [--delay .15] [--fade 1.2] [--tint 236,214,176]
Turns a running scene into a picture inside the next one, without a visible cut. scene.py needs build(only=name) that returns just that scene, no overlay, no grain.
  paint : the live shot becomes a painting (camera then pulls out and it hangs on a wall or lies on a page)
  live  : the painting wakes up and becomes the live shot (camera pushes in until it fills the frame)
  ink   : the live shot dissolves into a drawing that is already lying underneath it (same object, same size, same place)
Lay the result in the set with onetake.picture() and give that scene grade=NEUTRAL."""
import sys, os, argparse, importlib.util, multiprocessing as mp, numpy as np, cv2
import render as R
J = lambda u: (lambda u: u*u*u*(10-15*u+6*u*u))(min(1., max(0., u)))
def undo(x): """the renderer rolls highlights off above 80 %. The picture goes through it twice, so take it out once"""; return np.where(x > 204, np.clip(204-51*np.log(np.clip(1-(x-204)/51, .018, 1)), 0, 255), x)
def paint(f, tint):
    a = cv2.edgePreservingFilter(f, flags=1, sigma_s=22, sigma_r=.34).astype(np.float32); g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32); d = cv2.GaussianBlur(g, (0, 0), 1.3)-cv2.GaussianBlur(g, (0, 0), 3.4); ink = np.clip(1+np.minimum(0, d)/11, .25, 1)[..., None]; y = a.mean(2, keepdims=True); a = y+(a-y)*.72
    v = cv2.GaussianBlur(np.random.default_rng(2).normal(0, 1, f.shape[:2]).astype(np.float32), (0, 0), 2.2); return np.clip(255*(a/255)**.70*ink*np.array(tint)/255*(1+.035*(v/v.std())[..., None])+10, 0, 255)
def one(i):
    cv2.setNumThreads(1); f = RR.frame(F0+i)[0]; x = undo(f.astype(np.float32)); s = i/FPS
    if O.into == 'ink':
        u = J(s/(O.fade*.7)); im = x*(1-u)+paint(f, TINT)*u; h, w = f.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); e = np.clip(np.minimum(np.minimum(xx, w-1-xx)/(w*.39), np.minimum(yy, h-1-yy)/(h*.32)), 0, 1); e = e*e*(3-2*e); a = (1-J(s/(O.fade*.67))*(1-e))*(1-J((s-O.delay)/O.fade))
        cv2.imwrite(f'{O.out}/{i:03d}.png', np.dstack([np.clip(im, 0, 255)[..., ::-1], a*255]).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 2]); return
    u = J((s-O.delay)/O.fade); u = 1-u if O.into == 'live' else u; k = int(O.delay*FPS) if O.into == 'live' else N-1      # the painting itself stands still
    im = x if u <= 0 else x*(1-u)+(paint(RR.frame(F0+min(i, k))[0] if O.into == 'live' and i > k else f, TINT))*u; cv2.imwrite(f'{O.out}/{i:03d}.jpg', np.clip(im, 0, 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 96])
if __name__ == '__main__':
    a = argparse.ArgumentParser(); [a.add_argument(x) for x in ('scene', 'name')]; a.add_argument('start', type=float); a.add_argument('seconds', type=float); a.add_argument('out'); a.add_argument('--into', choices=('paint', 'live', 'ink'), default='paint'); a.add_argument('--delay', type=float, default=.15); a.add_argument('--fade', type=float, default=1.2); a.add_argument('--tint', default='236,214,176'); a.add_argument('--jobs', type=int, default=4); O = a.parse_args()
    sp = importlib.util.spec_from_file_location('scene', O.scene); m = importlib.util.module_from_spec(sp); sys.path.insert(0, os.path.dirname(os.path.abspath(O.scene))); sp.loader.exec_module(m); D = m.build(only=O.name); D['grain'] = 0.; [s.update(grain=0.) for s in D['scenes']]
    R.warm(D); RR = R.Renderer(D, 1.); FPS = D.get('fps', 30); F0 = int(round(O.start*FPS)); N = int(round(O.seconds*FPS))+1; TINT = [float(v) for v in O.tint.split(',')]; os.makedirs(O.out, exist_ok=True)
    with mp.get_context('fork').Pool(O.jobs) as P: P.map(one, range(N), chunksize=2)
    print(f'{N} frames in {O.out}, first one shows {F0/FPS:.3f} s')

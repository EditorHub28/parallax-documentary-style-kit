#!/usr/bin/env python3
"""export_ae.py <scene.py> <outdir> : writes <outdir>/build_ae.jsx plus <outdir>/assets. In After Effects: File > Scripts > Run Script File.
Carries over: comps, 3D layers, live text, camera on a null, keyframes with the same eases, sway/shake as expressions, blur, trim paths.
Does not carry over: particles, loupe, per-frame grade, animated brightness, glow. They are listed in the script's final alert."""
import sys, os, json, math, shutil, re
import numpy as np
from PIL import Image, ImageFont
import render as R
Z = R.ZOOM
def thin(v):
    """baked paths have 60 keys a second. Keep only the ones After Effects needs to stay within 0.1 % of the range (0.05 at least)"""
    a = np.array([np.atleast_1d(np.asarray(x[1], float)) for x in v]); t = np.array([x[0] for x in v], float); tol = np.maximum(.05, .001*(a.max(0)-a.min(0))); keep = {0, len(v)-1}; todo = [(0, len(v)-1)]
    while todo:
        i, j = todo.pop()
        if j-i < 2 or t[j] <= t[i]: continue
        u = ((t[i+1:j]-t[i])/(t[j]-t[i]))[:, None]; e = (np.abs(a[i+1:j]-(a[i]+(a[j]-a[i])*u))/tol).max(1); k = int(e.argmax())
        if e[k] > 1: k += i+1; keep.add(k); todo += [(i, k), (k, j)]
    return [v[k] for k in sorted(keep)]
def keys(v, off, f=lambda x: x):
    """[[t, value, ease]] -> [[t, value, kind, x1, y1, x2, y2]]; kind/bezier describe how the key is ENTERED"""
    if not (isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple))): return f(v)
    if len(v) > 24 and all((x[2] if len(x) > 2 else 'glide') == 'linear' for x in v): v = thin(v)
    o = []
    for i, k in enumerate(v):
        e = k[2] if len(k) > 2 else 'glide'; p = R.EASE.get(e, e) if isinstance(e, str) else e
        if p is not None and p != 'hold' and len(p) == 2: p = (p[0]/100, 0., 1-p[1]/100, 1.)
        o.append([round(k[0]-off, 4), f(k[1]), 'L' if p is None else 'H' if p == 'hold' else 'B'] + (list(p) if p is not None and p != 'hold' else []))
    return {'k': o}
def wigx(f, sd, a): return f'{a}*(' + '+'.join(f'Math.sin(6.283185307*{f*m:.5f}*T+{sd*k:.5f})*{g}' for m, k, g in ((1, 1.7, .55), (1.83, 3.1, .3), (2.9, 5.3, .15))) + ')'
def main():
    src, out = sys.argv[1], sys.argv[2]; S = R.load(src); os.makedirs(out+'/assets', exist_ok=True); done = {}; skip = set(); base = os.path.dirname(os.path.abspath(src)); fonts = set(); tmp = out+'/labels'
    def asset(p, br):
        b = [br]*3 if np.ndim(br) == 0 else list(br); tag = '' if all(abs(x-1) < .01 for x in b) else '_b' + '-'.join(f'{x*100:.0f}' for x in b); n = os.path.splitext(os.path.basename(p))[0] + tag + os.path.splitext(p)[1]
        if n not in done:
            im = Image.open(p); done[n] = im.size
            if tag: a = np.array(im.convert('RGBA')).astype(np.float32); a[..., :3] = np.clip(a[..., :3]*np.array(b), 0, 255); n2 = Image.fromarray(a.astype(np.uint8)); (n2 if n.endswith('.png') else n2.convert('RGB')).save(f'{out}/assets/{n}')
            else: shutil.copy(p, f'{out}/assets/{n}')
        return n, done[n]
    def layer(L, t0, dur):
        ty = L.get('type', 'image')
        if ty in ('particles', 'lens'): skip.add(ty); return None
        if ty == 'text' and L.get('box'):   # a label with its paper: bake it
            n = 'label_' + re.sub(r'\W+', '_', L['text']) + '.png'; k = R.text_tex(L); a = R.TEX[k][0].astype(np.float32); a[..., :3] /= np.maximum(a[..., 3:]/255, 1e-3); os.makedirs(tmp, exist_ok=True); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f'{tmp}/{n}'); L = dict(L, type='image', src=f'{tmp}/{n}'); ty = 'image'
        q = dict(ty=ty, i=max(0, L.get('in', -1)-t0) if 'in' in L else 0, o=min(dur, L.get('out', 1e9)-t0), hud=bool(L.get('hud')), mb=not L.get('nomb'), blend=L.get('blend', 'normal'), sx=1, sy=1); hud = q['hud']; pz = R.val(L['pos'], t0)[2]; kk = 1. if hud else (pz+Z)/Z; k2 = Z/(pz+Z) if hud else 1.
        q['pos'] = keys(L['pos'], t0, (lambda p: [540+(p[0]-540)*k2, 960+(p[1]-960)*k2, 0]) if hud else (lambda p: [float(x) for x in p])); q['off'] = {d: keys(L[d], t0, lambda x, d=d: x*(kk if d != 'dz' else 1)*(k2 if hud else 1)) for d in ('dx', 'dy', 'dz') if d in L}
        if 'sway' in L: a, f, sd = L['sway']; q['swx'] = [wigx(f, sd, a*k2), wigx(f*.8, sd+2, a*.6*k2)]
        q['op'] = keys(L.get('opacity', 1.), t0, lambda x: float(np.clip(x, 0, 1))*100); q['blur'] = keys(L.get('blur', 0.), t0, float)
        if 'flick' in L: a, f, sd = L['flick']; q['flk'] = '1+'+wigx(f, sd, a)
        r3 = lambda r: [0, 0, float(r)] if np.ndim(r) == 0 else [float(x) for x in r]; q['rot'] = keys(L.get('rot', [0, 0, 0]), t0, r3) if isinstance(L.get('rot'), list) and L['rot'] and isinstance(L['rot'][0], list) else r3(L.get('rot', 0)); q['spin'] = L.get('spin')
        br = L.get('bright', 1.)
        if isinstance(br, list) and br and isinstance(br[0], list): skip.add('animated brightness'); br = br[-1][1] if np.mean(br[-1][1]) > .5 else br[0][1]
        if L.get('bflick'): skip.add('brightness flicker')
        if L.get('glow'): skip.add('text glow')
        sc = lambda m: keys(L.get('scale', 1.), t0, lambda x: float(x)*m*k2*100)
        if ty in ('image', 'video'):
            if ty == 'video':
                d = os.path.dirname(L['src']); n = os.path.basename(d) or 'seq'; os.makedirs(f'{out}/assets/{n}', exist_ok=True)
                for j in range(L['frames']):
                    f = f'{out}/assets/{n}/{os.path.basename(L["src"] % j)}'
                    if not os.path.exists(f): shutil.copy(L['src'] % j, f)
                w, h = Image.open(L['src'] % 0).size; q.update(src=f'{n}/{os.path.basename(L["src"] % 0)}', seq=L.get('rate', 24))
            else: n, (w, h) = asset(L['src'], br); q['src'] = n
            m = L['w']/w if L.get('w') else 1./L.get('ss', 1.); q['scale'] = sc(m); q['sy'] = 1.
            if L.get('stretch'): q['sfix'] = L['stretch']/h*k2*100
            a = L.get('anchor', [.5, .5]); q['anc'] = [a[0]*w, a[1]*h, 0]; q['flip'] = bool(L.get('flip'))
        elif ty == 'text':
            f = ImageFont.truetype(L['font'], 1000); b = f.getbbox('H'); fonts.add(L['font']); n = '-'.join(x.replace(' ', '') for x in f.getname()); n = 'InterTight-Bold' if n.startswith('InterTight') else n
            a = L.get('anchor', [.5, .5]); q.update(text=L['text'], font=n, size=L['size'], color=[c/255 for c in L.get('color', [255, 255, 255])], track=L.get('track', 0)*1000, scale=sc(1.), anc=[0, -(b[3]-b[1])/2000*L['size'], 0], box=[c/255 for c in L['box'][:3]] if L.get('box') else None, shade=bool(L.get('shade')))
        elif ty == 'draw':
            w, h = L['canvas']; q.update(path=[[x-w/2, y-h/2] for x, y in L['path']], color=[c/255 for c in L['color']], width=L['width'], prog=keys(L['progress'], t0, lambda x: x*100), scale=sc(1.), anc=[0, 0, 0])
        q['name'] = L.get('text') or os.path.basename(L.get('src', ty)); q['z'] = pz if not hud else -1e4+pz; return q
    C = []
    for i, s in enumerate(S['scenes']):
        c = s['camera']; t0 = s['t0']; dur = s['t1']-t0; h = c.get('hand', 1.); st = 'inTime' if 0 else None
        cam = dict(pos=keys(c.get('pos', [540, 960, -Z]), t0, lambda p: [float(x) for x in p]), rot=keys(c.get('rot', [0, 0, 0]), t0, lambda p: [float(x) for x in p]), off={d: keys(c[d], t0, float) for d in ('dx', 'dy', 'dz') if d in c}, focus=keys(c.get('focus', 0.), t0, float), ap=R.val(c.get('aperture', 14.), t0), shake=keys(c.get('shake', 0.), t0, float),
                   hx=[f'{wigx(f, sd, a*h)}+{d}*time' for f, sd, a, d in zip((.23, .19), (1.3, 2.9), (5, 4), c.get('drift', [0, 0, 0]))], hr=[wigx(.21, 4.1, .05*h), wigx(.17, 5.2, .06*h), wigx(.15, .7, .10*h)], sx=[wigx(9, 1.1, 14), wigx(8, 2.3, 14)], sr=wigx(7, 3.7, .5))
        Ls = sorted(filter(None, (layer(L, t0, dur) for L in s['layers'])), key=lambda q: -q['z']); C.append(dict(name=f'S{i+1:02d}', t0=t0, dur=dur, cam=cam, layers=Ls))
    ov = list(filter(None, (layer(L, 0, S['dur']) for L in S.get('overlay', [])))); D = dict(w=R.W, h=R.H, fps=S.get('fps', 30), dur=S['dur'], zoom=Z, scenes=C, overlay=ov, skipped=sorted(skip), fonts=sorted(os.path.basename(f) for f in fonts))
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(out+'/fonts', exist_ok=True); [shutil.copy(f, out+'/fonts/') for f in fonts]
    js = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ae_template.jsx')).read().replace('/*DATA*/null', re.sub(r'(\.\d{4})\d+', r'\1', json.dumps(D, ensure_ascii=True))); open(out+'/build_ae.jsx', 'w').write(js)
    print(f'{len(C)} scenes, {sum(len(c["layers"]) for c in C)} layers, {len(ov)} captions, {len(done)} images. Not exported: {", ".join(D["skipped"])}. Fonts to install: {", ".join(D["fonts"])}')
if __name__ == '__main__': main()

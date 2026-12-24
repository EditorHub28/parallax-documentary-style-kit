#!/usr/bin/env python3
"""planes.py <photo> <outprefix> --cuts .35 [.6 ..] : split one photo into depth planes (Depth Anything V2) and fill what is behind (LaMa).
Writes <prefix>_0.png (farthest, filled) .. <prefix>_n.png (nearest, RGBA)."""
import argparse, numpy as np, cv2, onnxruntime as ort
from PIL import Image
from huggingface_hub import hf_hub_download
def sess(r, f): o = ort.SessionOptions(); o.intra_op_num_threads = 4; return ort.InferenceSession(hf_hub_download(r, f), o, providers=['CPUExecutionProvider'])
def depth(rgb):
    h, w = rgb.shape[:2]; k = 700/max(h, w); H, W = [int(round(v*k/14))*14 for v in (h, w)]
    x = ((cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA)/255. - [.485, .456, .406])/[.229, .224, .225]).transpose(2, 0, 1)[None].astype(np.float32); S = sess('onnx-community/depth-anything-v2-small', 'onnx/model.onnx')
    d = S.run(None, {S.get_inputs()[0].name: x})[0].squeeze(); d = (d-d.min())/(d.max()-d.min()); return cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
def inpaint(rgb, mask):
    S = sess('Carve/LaMa-ONNX', 'lama_fp32.onnx'); h, w = mask.shape; a = cv2.resize(rgb, (512, 512), interpolation=cv2.INTER_AREA); m = (cv2.resize(mask, (512, 512)) > .1).astype(np.float32)
    n = [i.name for i in S.get_inputs()]; y = S.run(None, {n[0]: (a/255.).transpose(2, 0, 1)[None].astype(np.float32), n[1]: m[None, None]})[0][0].transpose(1, 2, 0); y = cv2.resize(np.clip(y, 0, 255), (w, h), interpolation=cv2.INTER_CUBIC)
    f = cv2.GaussianBlur((mask > .1).astype(np.float32), (0, 0), 6)[..., None]; f = np.maximum(f, (mask > .1)[..., None]); return np.clip(rgb*(1-f) + y*f, 0, 255).astype(np.uint8)
def guided(I, p, r, e):
    b = lambda x: cv2.boxFilter(x, -1, (r, r)); mI, mp = b(I), b(p); a = (b(I*p)-mI*mp)/(b(I*I)-mI*mI+e); return b(a)*I + b(mp-a*mI)
if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--cuts', type=float, nargs='+', default=[.35]); p.add_argument('--maxy', type=float, default=1.); o = p.parse_args()
    rgb = np.array(Image.open(o.src).convert('RGB')); d = depth(rgb); g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)/255; Image.fromarray((np.clip(d, 0, 1)*255).astype(np.uint8)).save(o.out+'_depth.jpg')
    yy = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]][0]/rgb.shape[0]; cur = rgb
    for i, c in sorted(enumerate(o.cuts, 1), reverse=True):
        m = np.clip((d - c)/.03 + .5, 0, 1).astype(np.float32)*(np.clip((o.maxy-yy)/.02, 0, 1) if o.maxy < 1 else 1); m = np.clip(guided(g, m.astype(np.float32), 25, 1e-4), 0, 1); m = np.clip((m-.15)/.7, 0, 1)
        Image.fromarray(np.dstack([rgb, (m*255).astype(np.uint8)])).save(f'{o.out}_{i}.png'); cur = inpaint(cur, cv2.dilate(m, np.ones((21, 21)))); print(i, c, 'cover', round(float(m.mean()), 3))
    Image.fromarray(cur).save(f'{o.out}_0.png')

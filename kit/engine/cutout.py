#!/usr/bin/env python3
"""cutout.py <in> <out.png> [--crop x0 y0 x1 y1] [--and-alpha] : BiRefNet_lite (MIT) subject matte with edge colour clean-up."""
import sys, argparse, numpy as np, cv2, onnxruntime as ort
from PIL import Image
from huggingface_hub import hf_hub_download
def matte(rgb):
    p = hf_hub_download('onnx-community/BiRefNet_lite-ONNX', 'onnx/model.onnx'); o = ort.SessionOptions(); o.intra_op_num_threads = 4
    S = ort.InferenceSession(p, o, providers=['CPUExecutionProvider']); h, w = rgb.shape[:2]
    x = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32)/255; x = ((x - [.485, .456, .406])/[.229, .224, .225]).transpose(2, 0, 1)[None].astype(np.float32)
    y = S.run(None, {S.get_inputs()[0].name: x})[-1].squeeze(); y = 1/(1+np.exp(-y)) if y.min() < -.01 or y.max() > 1.01 else y
    a = cv2.resize(y.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC); return np.clip((a - .04)/.92, 0, 1)
def declutter(rgb, a, r=5):
    """pull edge colour from inside the subject so no background halo survives"""
    core = (a > .97).astype(np.float32); f = rgb.astype(np.float32); k = (0, 0)
    n = cv2.GaussianBlur(f*core[..., None], k, r); d = cv2.GaussianBlur(core, k, r); ok = d > .02
    est = np.where(ok[..., None], n/np.maximum(d, .02)[..., None], f); m = np.clip((.97 - a)/.5, 0, 1)[..., None]*ok[..., None]; return np.clip(f*(1-m) + est*m, 0, 255).astype(np.uint8)
def trim(im, pad=4):
    a = np.array(im)[..., 3]; ys, xs = np.where(a > 8); return im.crop((max(0, xs.min()-pad), max(0, ys.min()-pad), min(im.width, xs.max()+pad), min(im.height, ys.max()+pad)))
if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('src'); p.add_argument('out'); p.add_argument('--crop', type=int, nargs=4); p.add_argument('--and-alpha', action='store_true'); p.add_argument('--erode', type=float, default=0); p.add_argument('--bg', type=int, default=128); o = p.parse_args()
    im = Image.open(o.src).convert('RGBA')
    if o.crop: im = im.crop(o.crop)
    x = np.array(im); b = x[..., 3:]/255.; rgb = (x[..., :3]*b + o.bg*(1-b)).astype(np.uint8); a = matte(rgb)
    if o.erode: a = np.clip((cv2.GaussianBlur(a, (0, 0), o.erode) - .5)*2.2 + .32, 0, 1)*np.minimum(1, a*1.2)
    if o.and_alpha: a = a*b[..., 0]; rgb = x[..., :3]
    out = Image.fromarray(np.dstack([declutter(rgb, a), (a*255).astype(np.uint8)])); trim(out).save(o.out); print(o.out, trim(out).size)

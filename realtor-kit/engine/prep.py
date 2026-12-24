#!/usr/bin/env python3
"""prep.py <video> <project_dir> [--model mobilenetv3|resnet50] [--fast]
Turns one clip into everything the renderer needs:
  frames/00000.jpg    every frame at 30 fps
  matte/00000.png     alpha of the person (only in shots that hold a person)
  prep.json           size, shots (cuts found), head and hand track for every frame
  words.json          word timings of the speech
  sheet.jpg           contact sheet: one row per shot, with frame numbers. Read this before you plan.
Matting is Robust Video Matting. The model file is downloaded on first run (GPL-3.0 project, so it is not stored in this repo)."""
import sys, os, json, subprocess, urllib.request, argparse, concurrent.futures as cf
import numpy as np, cv2
CACHE = os.path.expanduser(os.environ.get('REALTOR_MODELS', '~/.cache/realtor-kit'))
RVM = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_{}_fp32.onnx'
POSE = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task'
HAND = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'

def fetch(url):
    os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, os.path.basename(url))
    if not os.path.exists(p): print('downloading', os.path.basename(p)); urllib.request.urlretrieve(url, p + '.part'); os.replace(p + '.part', p)
    return p

def extract(video, out):
    os.makedirs(out + '/frames', exist_ok=True)
    # 30 fps, longest side at most 1920. Never scaled up here: the renderer does one single resample.
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', "fps=30,scale='if(gt(ih,iw),-2,min(1920,iw))':'if(gt(ih,iw),min(1920,ih),-2)':flags=lanczos", '-q:v', '2', '-start_number', '0', out + '/frames/%05d.jpg'], check=True)
    return len(os.listdir(out + '/frames'))

def rd(out, i): return cv2.imread(f'{out}/frames/{i:05d}.jpg')

def find_shots(out, n):
    """A cut is a frame that differs from the one before by far more than its neighbours do."""
    with cf.ThreadPoolExecutor(8) as ex: S = list(ex.map(lambda i: cv2.resize(cv2.imread(f'{out}/frames/{i:05d}.jpg', cv2.IMREAD_REDUCED_COLOR_4), (90, 160), interpolation=cv2.INTER_AREA).astype(np.float32), range(n)))
    d = np.array([0.] + [np.abs(S[i] - S[i-1]).mean() for i in range(1, n)]); cuts = [0]
    for i in range(1, n):
        nb = np.r_[d[max(1, i-6):i], d[i+1:i+7]]; m = np.median(nb) if len(nb) else 0
        if d[i] > max(14, 3.2*m) and i - cuts[-1] > 6: cuts.append(i)
    return [[a, b] for a, b in zip(cuts, cuts[1:] + [n])], S

def matte_shot(a):
    out, s, e, model, thr = a; import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = thr; S = ort.InferenceSession(model, so, providers=['CPUExecutionProvider']); rec = [np.zeros((1, 1, 1, 1), np.float32)]*4; T = {}
    def net(x, rec, r): return S.run(None, {'src': cv2.cvtColor(x, cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None]/255, 'r1i': rec[0], 'r2i': rec[1], 'r3i': rec[2], 'r4i': rec[3], 'downsample_ratio': np.array([r], np.float32)})[1:]
    # find where the person is during the whole shot, then matte only that window: more pixels on hair and fingers, and three times faster
    h, w = rd(out, s).shape[:2]; rc = [np.zeros((1, 1, 1, 1), np.float32)]*4; U = np.zeros((h//2//16*16, w//2//16*16), bool)
    for i in range(s, e, 5): p, *rc = net(cv2.resize(rd(out, i), (U.shape[1], U.shape[0]), interpolation=cv2.INTER_AREA), rc, .7); U |= p[0, 0] > .5
    n, lab, st, _ = cv2.connectedComponentsWithStats(U.astype(np.uint8)); j = 1 + int(st[1:, 4].argmax()) if n > 1 else 0; bx, by, bw, bh = [v*2 for v in st[j][:4]] if n > 1 else (0, 0, w, h); m = int(.10*max(bw, bh)) + 8; X0, Y0 = max(0, bx-m), max(0, by-m); X1, Y1 = min(w, bx+bw+m), min(h, by+bh+m); X1 = X0 + (X1-X0)//16*16; Y1 = Y0 + (Y1-Y0)//16*16
    if Y1 > h-40: Y0 = max(0, h - (h-Y0)//16*16); Y1 = h                       # feet that leave the frame need the last rows
    order = list(range(min(s+10, e-1), s, -1)) + list(range(s, e))      # run ten frames backwards first: the network needs a warm-up or the first frames are soft
    for k, i in enumerate(order):
        q, *rec = net(rd(out, i)[Y0:Y1, X0:X1], rec, min(1., 720/max(Y1-Y0, X1-X0)))
        if k < len(order) - (e - s): continue
        p = np.zeros((h, w), np.float32); p[Y0:Y1, X0:X1] = q[0, 0]; b = (p > .5).astype(np.uint8); c, lab, st, _ = cv2.connectedComponentsWithStats(b)
        if c > 1:                                                        # keep the person, drop stray blobs
            j = 1 + int(st[1:, 4].argmax()); keep = cv2.dilate((lab == j).astype(np.uint8), np.ones((25, 25), np.uint8)); p = p*keep
        cv2.imwrite(f'{out}/matte/{i:05d}.png', (p*255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1]); T[i] = track_head(p)
    return T

def track_head(p):
    ys = np.where((p > .5).sum(1) > p.shape[1]*.012)[0]
    if len(ys) < p.shape[0]*.08: return None
    t, b = int(ys[0]), int(ys[-1]); H = b - t; xs = np.where(p[t:t+max(3, int(H*.035))].max(0) > .5)[0]; cx = float(np.median(xs))
    xx = np.where((p > .5).any(0))[0]; return [cx, float(t), float(b), float(xx[0]), float(xx[-1])]

def hands(a):
    out, s, e, T = a
    try:
        import mediapipe as mp; from mediapipe.tasks import python as P; from mediapipe.tasks.python import vision as V
        L = V.HandLandmarker.create_from_options(V.HandLandmarkerOptions(base_options=P.BaseOptions(model_asset_path=fetch(HAND)), num_hands=2, running_mode=V.RunningMode.IMAGE, min_hand_detection_confidence=.35))
    except Exception as ex: print('no hand track:', ex); return {}
    R = {}
    for i in range(s, e):
        t = T.get(i)
        if not t: continue
        f = rd(out, i); h, w = f.shape[:2]; cx, y0, y1, xa, xb = t; m = .1*(y1-y0); x0, x1 = int(max(0, xa-m)), int(min(w, xb+m)); ya, yb = int(max(0, y0-m)), int(min(h, y0 + (y1-y0)*.72 + m)); c = f[ya:yb, x0:x1]; k = max(1, 900/c.shape[0]); c = cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        r = L.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(c, cv2.COLOR_BGR2RGB).copy())); H = []
        for l in r.hand_landmarks:
            q = np.array([[a.x*c.shape[1]/k + x0, a.y*c.shape[0]/k + ya] for a in l]); H.append([round(float(v), 1) for v in (*q[[0, 5, 9, 13, 17]].mean(0), *q[12], np.linalg.norm(q[12]-q[0]))])   # palm centre, middle finger tip, size
        if H: R[i] = sorted(H)
    return R

def chests(a):
    """how far the chest is below the top of the head, in source pixels. Body height cannot tell when the feet are outside the frame."""
    out, s, e, T = a; o = {}
    try: import mediapipe as mp; from mediapipe.tasks import python as P; from mediapipe.tasks.python import vision as V; L = V.PoseLandmarker.create_from_options(V.PoseLandmarkerOptions(base_options=P.BaseOptions(model_asset_path=fetch(POSE)), running_mode=V.RunningMode.IMAGE))
    except Exception as x: return o
    for i in range(s, e, 4):
        t = T.get(i)
        if not t: continue
        f = rd(out, i); r = L.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB)))
        if r.pose_landmarks: q = r.pose_landmarks[0]; h = f.shape[0]; sh = (q[11].y + q[12].y)/2*h; mouth = (q[9].y + q[10].y)/2*h; o[i] = sh + .42*(sh - mouth) - t[1]
    return o

def hands_from_matte(a):
    """fallback when mediapipe cannot run: an arm that is held out is the far left or far right end of the matte between head and hip"""
    out, s, e, T = a; R = {}
    for i in range(s, e):
        t = T.get(i)
        if not t: continue
        m = cv2.imread(f'{out}/matte/{i:05d}.png', 0) > 128; cx, y0, y1 = t[:3]; h = y1-y0; b = m[int(y0):int(y0+.55*h)]; H = []
        for sd in (-1, 1):
            xs = np.where(b.any(0))[0]; x = xs[0] if sd < 0 else xs[-1]
            if abs(x-cx) < .15*h: continue            # arm is down
            k = int(.05*h); w = b[:, max(0, x-(0 if sd < 0 else k)):x+(k if sd < 0 else 1)]; yy, xx = np.where(w); H.append([round(float(xx.mean()+max(0, x-(0 if sd < 0 else k))), 1), round(float(yy.mean()+y0), 1), float(x), round(float(yy.min()+y0), 1), round(.06*h, 1)])
        if H: R[i] = H
    return R

def sheet(out, shots, T):
    rows = []; W = 150
    for k, (s, e) in enumerate(shots):
        o = []
        for i in np.linspace(s, e-1, 10).astype(int):
            f = rd(out, i); hh = int(f.shape[0]*W/f.shape[1]); f = cv2.resize(f, (W, hh), interpolation=cv2.INTER_AREA)
            for c, th in ((0, 3), (255, 1)): cv2.putText(f, f'{k}:{i}', (4, 15), 0, .45, (c,)*3, th, cv2.LINE_AA)
            o.append(f)
        rows.append(np.hstack(o))
    n = 6
    for p in range(0, len(rows), n): cv2.imwrite(f'{out}/sheet{p//n}.jpg', np.vstack(rows[p:p+n]), [1, 85])

def words(out, video):
    from faster_whisper import WhisperModel
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32)
    seg, _ = WhisperModel('small.en', device='cpu', compute_type='int8', cpu_threads=4).transcribe(x, word_timestamps=True)
    W = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3), p=round(w.probability, 2)) for s in seg for w in s.words]
    # whisper stretches the first word after a pause back into the silence: move the start to where the sound really begins
    env = np.sqrt(np.convolve(x**2, np.ones(160)/160, 'same')); th = max(.012, np.percentile(env, 95)*.12)
    for w in W:
        if w['e'] - w['s'] > .35:
            q = env[int(w['s']*16000):int(w['e']*16000)]; k = np.argmax(q > th)
            if q.size and q[k] > th and k/16000 < w['e'] - w['s'] - .08: w['s'] = round(w['s'] + k/16000, 3)
    json.dump(W, open(out + '/words.json', 'w'), indent=0); return W

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('out'); ap.add_argument('--model', default='resnet50', choices=['resnet50', 'mobilenetv3']); ap.add_argument('--cuts', default='', help='comma list of frame numbers, when the cuts found are wrong'); a = ap.parse_args(); out = a.out.rstrip('/'); os.makedirs(out + '/matte', exist_ok=True)
    n = extract(a.video, out); shots, S = find_shots(out, n); h, w = rd(out, 0).shape[:2]; print(n, 'frames', w, 'x', h, '|', len(shots), 'shots')
    if a.cuts: c = [0] + [int(v) for v in a.cuts.split(',')]; shots = [[p, q] for p, q in zip(c, c[1:] + [n])]
    model = fetch(RVM.format(a.model)); m = lambda i: matte_shot
    W = words(out, a.video); print('words:', ' '.join(f"{x['w']}@{x['s']:.2f}" for x in W))
    # does the shot hold a person? test its middle ten frames first
    import onnxruntime as ort; so = ort.SessionOptions(); so.intra_op_num_threads = 4; sess = ort.InferenceSession(model, so, providers=['CPUExecutionProvider']); P = []
    for k, (s, e) in enumerate(shots):
        rec = [np.zeros((1, 1, 1, 1), np.float32)]*4; mid = (s+e)//2; A = []
        for i in range(mid, min(e, mid+6)):
            f = cv2.resize(rd(out, i), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); x = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None]/255; _, p, *rec = sess.run(None, {'src': x, 'r1i': rec[0], 'r2i': rec[1], 'r3i': rec[2], 'r4i': rec[3], 'downsample_ratio': np.array([.6], np.float32)}); A.append(p[0, 0])
        q = A[-1]; hard = (q > .9).mean(); soft = ((q > .1) & (q < .9)).mean(); P.append(bool(hard > .025 and hard > 3*soft))
    print('person in shots:', [k for k, v in enumerate(P) if v]); T = {}; H = {}
    jobs = [(out, s, e, model, 2) for k, (s, e) in enumerate(shots) if P[k]]
    with cf.ProcessPoolExecutor(2) as ex:
        for r in ex.map(matte_shot, jobs): T.update(r)
    with cf.ProcessPoolExecutor(4) as ex:
        for r in ex.map(hands, [(out, q, min(q+60, e), T) for _, s, e, _, _ in jobs for q in range(s, e, 60)]): H.update(r)
    with cf.ProcessPoolExecutor(4) as ex:
        for (_, s, e, _, _), c in zip(jobs, ex.map(chests, [(out, s, e, T) for _, s, e, _, _ in jobs])):
            if len(c) > 2: k = sorted(c); [T.__setitem__(i, list(T[i][:5]) + [float(np.interp(i, k, [c[j] for j in k]))]) for i in range(s, e) if T.get(i)]
    if not H and T: print('mediapipe did not run (on Linux: apt-get install libegl1 libgles2). Using the matte to find held-out hands.'); [H.update(hands_from_matte((out, s, e, T))) for _, s, e, _, _ in jobs]
    json.dump(dict(video=os.path.abspath(a.video), w=w, h=h, n=n, fps=30, shots=[dict(i=k, s=s, e=e, person=P[k]) for k, (s, e) in enumerate(shots)], head={i: [round(v, 1) for v in t] for i, t in T.items() if t}, hands=H), open(out + '/prep.json', 'w')); sheet(out, shots, T)
    for k, (s, e) in enumerate(shots): print(f'shot {k}: frames {s}-{e} ({(e-s)/30:.2f} s)', 'PERSON' if P[k] else '')
    print('hand found in', len(H), 'of', len(T), 'person frames')
if __name__ == '__main__': main()

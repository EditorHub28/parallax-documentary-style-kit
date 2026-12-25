#!/usr/bin/env python3
"""Changes a few seconds of a finished film without rendering all of it, and makes the file to post.
    python3 patch.py scene.py silent.mp4 final.mp4 --audio stems/master.wav --redo 21.2-22.0 34.2-36.8
Renders only those seconds from scene.py, puts them in, adds the sound, encodes for upload, then compares the picture at every seam with the frames around it.
Without --redo it only adds the sound and encodes. Start and end each piece where the change is not visible yet: a layer that fades in at 34.2 needs a piece from 34.2, not from 35."""
import argparse, os, subprocess, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
def probe(f, k): return subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', f'stream={k}', '-of', 'csv=p=0', f], capture_output=True, text=True, check=True).stdout.strip().strip(',')
def small(f): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'scale=180:320,format=gray', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout, np.uint8).reshape(-1, 320, 180).astype(np.float32)
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('scene'); p.add_argument('silent'); p.add_argument('out'); p.add_argument('--audio'); p.add_argument('--redo', nargs='*', default=[]); p.add_argument('--rate', default='14M'); p.add_argument('--jobs', default='4'); o = p.parse_args()
    if os.path.abspath(o.out) == os.path.abspath(o.silent): sys.exit('out must be a new file: the silent film is the source of the next patch')
    a, b = probe(o.silent, 'r_frame_rate').split('/'); fps = int(a)/int(b); N = int(probe(o.silent, 'nb_frames')); size = probe(o.silent, 'width,height'); R = sorted((round(float(x)*fps), min(N, round(float(y)*fps))) for x, y in (r.split('-') for r in o.redo))
    if any(x >= y for x, y in R) or any(p[1] > q[0] for p, q in zip(R, R[1:])): sys.exit('pieces must run forward and may not overlap')
    F, G, parts, at = [o.silent], [], [], 0
    scale = int(size.split(',')[0])/1080
    for i, (x, y) in enumerate(R):
        f = f'{os.path.splitext(o.out)[0]}_piece{i}.mp4'; r = subprocess.run([sys.executable, os.path.join(HERE, 'render.py'), o.scene, f, '--from', str(x/fps), '--to', str(y/fps), '--scale', str(scale), '--jobs', o.jobs], capture_output=True, text=True)
        if r.returncode or int(probe(f, 'nb_frames')) != y-x: sys.exit(f'piece {x/fps:.2f} to {y/fps:.2f} did not render:\n{(r.stdout+r.stderr)[-800:]}')
        print(f'piece {x/fps:.2f} to {y/fps:.2f} s:', r.stdout.strip().splitlines()[-1]); F.append(f)
        if x > at: parts.append((0, at, x))
        parts.append((i+1, 0, y-x)); at = y
    if at < N: parts.append((0, at, N))
    k = sum(1 for q in parts if q[0] == 0); G = ([f'[0:v]split={k}'+''.join(f'[s{j}]' for j in range(k))] if k > 1 else []); j = 0
    for n, (s, x, y) in enumerate(parts): src = f'[s{j}]' if s == 0 and k > 1 else f'[{s}:v]'; j += s == 0; G.append(f'{src}trim=start_frame={x}:end_frame={y},setpts=PTS-STARTPTS[p{n}]')
    G.append(''.join(f'[p{n}]' for n in range(len(parts)))+f'concat=n={len(parts)}:v=1[v]'); c = ['ffmpeg', '-y', '-v', 'error']+sum((['-i', f] for f in F), [])+(['-i', o.audio] if o.audio else [])+['-filter_complex', ';'.join(G), '-map', '[v]']
    if o.audio: c += ['-map', f'{len(F)}:a', '-c:a', 'aac', '-b:a', '320k']
    m = float(o.rate.rstrip('M')); subprocess.run(c+['-r', str(fps), '-c:v', 'libx264', '-preset', 'medium', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-b:v', o.rate, '-maxrate', f'{m*1.4:g}M', '-bufsize', f'{m*2:g}M', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', o.out], check=True)
    n = int(probe(o.out, 'nb_frames')); bad = [] if n == N else [f'{n} frames, expected {N}']
    if R:
        v = small(o.out); d = np.abs(np.diff(v, axis=0)).mean((1, 2))
        for q in sorted({e for r in R for e in r if 0 < e < N}):
            near = np.r_[d[max(0, q-5):q-1], d[q:q+4]]; jump = d[q-1]; ok = jump <= max(near.max()*1.35, near.max()+.6); print(f'seam {q/fps:.2f} s: change {jump:.1f}, around it {near.min():.1f} to {near.max():.1f}', '' if ok else '  JUMP')
            if not ok: bad.append(f'the picture jumps at {q/fps:.2f} s: start the piece earlier or end it later')
    print('FAIL\n  '+'\n  '.join(bad) if bad else f'PASS {o.out}'); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()

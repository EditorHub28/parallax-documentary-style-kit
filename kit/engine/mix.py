#!/usr/bin/env python3
"""mix.py <mix.json> <outdir> : builds vo / sfx / music stems and a master at -14 LUFS, -1 dBTP.
sfx cues put the PEAK of the sound on the picture hit: {f, t, src_peak | src_in, dur, gain, pan, fade_in, fade_out, lp, hp, rate}
f without an ending means .mp3. pan is a number, or [from, to] to travel across the clip. tempo changes the length and keeps the pitch.
"norm": "phone" makes gain a real loudness: dB RMS of the loudest 60 ms as a phone speaker plays it (above 250 Hz). Without it gain is only the peak of the file.
music: [{f, t, src, dur, gain, fade_in, fade_out}], ducked under the voice by `duck` dB. dips: [[t, dB, back]] pulls the music down for a big hit and lets it back in `back` seconds.
sfx_duck: dB that the effects go down while somebody speaks."""
import sys, json, subprocess, os, numpy as np
from scipy.signal import butter, sosfilt, oaconvolve
def smooth(x, w): return oaconvolve(x, w/w.sum(), 'same')
SR = 48000
def load(f, rate=1., tempo=1.):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f] + (['-af', f'atempo={min(2., max(.5, tempo)):.4f}'] if abs(tempo-1) > .01 else []) + ['-ac', '2', '-ar', str(int(SR/rate)), '-f', 'f32le', '-'], capture_output=True, check=True).stdout; return np.frombuffer(r, np.float32).reshape(-1, 2).copy()
def filt(x, hp=None, lp=None):
    if hp: x = sosfilt(butter(2, hp, 'hp', fs=SR, output='sos'), x, axis=0)
    if lp: x = sosfilt(butter(2, lp, 'lp', fs=SR, output='sos'), x, axis=0)
    return x
def fades(x, a, b):
    n = len(x); e = np.ones(n); a, b = int(a*SR), int(b*SR)
    if a: e[:min(a, n)] *= np.linspace(0, 1, a)[:n]**1.5
    if b: e[-min(b, n):] *= np.linspace(1, 0, b)[-n:]**1.5
    return x*e[:, None]
def loud(x):       # loudest 60 ms, as heard on a phone; a sound that is nearly all bass is held back so that it cannot eat the mix
    w = np.ones(int(.06*SR)); q = lambda y: np.sqrt(np.maximum(smooth((y**2).mean(1), w), 0)).max(); return max(q(filt(x, hp=250)), q(x)*.30, 1e-6)
def panned(x, p, c):
    if not isinstance(p, (list, tuple)): return x*np.array([min(1, 1-p), min(1, 1+p)])
    n = len(x); i = c/max(1, n); u = np.clip((np.arange(n)/n - i)/max(.15, 1-i)*.5 + .5, 0, 1) if i < .5 else np.clip(np.arange(n)/max(1, 2*c), 0, 1); u = u*u*(3-2*u); p = p[0] + (p[1]-p[0])*u
    a = (np.clip(p, -1, 1) + 1)*np.pi/4; return x*np.stack([np.cos(a)*np.ones(len(x)), np.sin(a)*np.ones(len(x))], 1)*2**.5*.92
def put(bus, x, t):
    i = int(round(t*SR)); j = max(0, -i); i = max(0, i); n = min(len(x)-j, len(bus)-i)
    if n > 0: bus[i:i+n] += x[j:j+n]
def lufs(f):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr.split('Summary:')[1]; g = lambda k: float(r.split(k)[1].split()[0]); return g('I:'), g('LRA:'), g('Peak:')
def wr(f, x): subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_s24le', f], input=x.astype(np.float32).tobytes(), check=True)
def main():
    M = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True); N = int(M['dur']*SR); vo, sfx, mus = [np.zeros((N, 2)) for _ in range(3)]; db = lambda g: 10**(g/20)
    v = filt(load(M['vo']['f']), hp=75); v = v + filt(v, hp=3200)*.22; r = np.sqrt(np.maximum(smooth((v**2).mean(1), np.ones(480)), 0))+1e-6   # gentle presence + 2.5:1 levelling
    th = db(-24); g = np.where(r > th, (r/th)**(1/2.5-1), 1.); g = smooth(g, np.ones(960)); v = v*g[:, None]; v *= db(M['vo'].get('gain', 0))*db(-17)/np.sqrt((v[np.abs(v).max(1) > .02]**2).mean()); put(vo, v, M['vo'].get('t', 0))
    for c in M['sfx']:
        f = M['sfxdir']+c['f']; x = load(f if os.path.splitext(f)[1] else f+'.mp3', c.get('rate', 1.), c.get('tempo', 1.)); a = c.get('src_in', max(0, c.get('src_peak', 0)-c.get('pre', .4))); x = x[int(a*SR):int((a+c.get('dur', 2))*SR)]; x = filt(x, c.get('hp'), c.get('lp')); g = db(c.get('gain', -10))
        if c.get('norm') == 'phone': x = x/loud(x)*g; m = np.abs(x).max(); x = np.tanh(x/.7)*.7 if m > .7 else x
        else: x = x/max(1e-6, np.abs(x).max())*g
        x = fades(x, c.get('fade_in', .005), c.get('fade_out', .15)); x = panned(x, c.get('pan', 0), (c['src_peak']-a)*SR if 'src_peak' in c else 0); put(sfx, x, c['t'] - (c['src_peak']-a if 'src_peak' in c else 0))
    for c in M['music']:
        x = load(c['f'])[int(c['src']*SR):int((c['src']+c['dur'])*SR)]; x = filt(x, c.get('hp'), c.get('lp')); put(mus, fades(x, c.get('fade_in', .02), c.get('fade_out', .5))*db(c['gain']), c['t'])
    e = np.sqrt(np.maximum(smooth((vo**2).mean(1), np.ones(4800)), 0)); k = np.clip((e - .008)/.05, 0, 1); k = np.clip(smooth(k, np.hanning(14400)), 0, 1); d = np.interp(np.arange(N)/SR, [a[0] for a in M['duck']], [a[1] for a in M['duck']]); mus *= db(-d*k)[:, None]
    mus = mus - filt(mus, hp=1200, lp=3800)*(k*.35)[:, None]   # leave the consonant band to the voice
    if M.get('sfx_duck'): sfx *= db(-M['sfx_duck']*k)[:, None]
    for t, d_, back in M.get('dips', []): u = np.arange(N)/SR - t; mus *= db(-d_*np.where(u < 0, np.clip(1+u/.03, 0, 1), np.clip(1-u/back, 0, 1)**2))[:, None]
    y = vo + sfx + mus; wr(out+'/pre.wav', y); I = lufs(out+'/pre.wav')[0]; gm = db(-14 - I)
    for n, x in (('vo', vo), ('sfx', sfx), ('music', mus)): wr(f'{out}/{n}.wav', x*gm*.98)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', out+'/pre.wav', '-af', f'volume={gm:.5f},aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=false,aresample={SR}', '-c:a', 'pcm_s24le', out+'/master.wav'], check=True); os.remove(out+'/pre.wav')
    I, L, P = lufs(out+'/master.wav'); act = k > .6; q = lambda x: 20*np.log10(np.sqrt((x[act]**2).mean())+1e-9); print(f'master {I} LUFS, LRA {L}, peak {P} dBTP | under voice: vo {q(vo):.1f} dB, music {q(mus):.1f}, sfx {q(sfx):.1f}')
if __name__ == '__main__': main()

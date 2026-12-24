#!/usr/bin/env python3
"""peaks.py <folder of sounds> [name ...] : measures each file so that you can write sounds.json without guessing.
peak  second where it is loudest: that point lands on the picture.      start, end  where there is really something to hear
phone how much of it is left on a phone speaker (above 250 Hz), in dB. Below -15 it is bass only: use it as a layer, never alone.
The bar shows the phone band, one character is 40 ms. A bar with several bumps holds several sounds: take the peak of the one you want and cut with "pre" and "dur"."""
import sys, os, glob, subprocess, numpy as np
from scipy.signal import butter, sosfilt
def main():
    d = sys.argv[1]; F = [os.path.join(d, n) for n in sys.argv[2:]] or sorted(f for f in glob.glob(d + '/**/*', recursive=True) if f.lower().endswith(('.wav', '.mp3', '.m4a', '.aif', '.aiff', '.ogg', '.flac'))); sos = butter(3, 250, 'hp', fs=24000, output='sos')
    for f in F:
        y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-t', '30', '-i', f, '-ac', '1', '-ar', '24000', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
        if len(y) < 960: print(os.path.basename(f), 'cannot be read'); continue
        def env(x, h): n = len(x)//h; return np.sqrt((x[:n*h].reshape(n, h)**2).mean(1)) + 1e-9
        z = sosfilt(sos, y); a, b = env(y, 240), env(z, 240); on = np.nonzero(a > a.max()*.06)[0]; c = env(z, 960); bar = ''.join(' .:-=+*#%@'[int(max(0, min(9, 9 + 20*np.log10(v/c.max())/4.5)))] for v in c[:150])
        print(f"{os.path.relpath(f, d):34s} peak {a.argmax()/100:5.2f}  start {on[0]/100:5.2f}  end {on[-1]/100:5.2f}  phone {20*np.log10(b.max()/a.max()):5.1f} dB  |{bar}|")
if __name__ == '__main__': main()

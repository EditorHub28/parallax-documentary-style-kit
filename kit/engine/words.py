#!/usr/bin/env python3
"""words.py <audio> <out.json> [model=small.en]: word-level timestamps from a voiceover (faster-whisper, CPU)."""
import sys, json, subprocess
import numpy as np
from faster_whisper import WhisperModel
def main():
    a, o = sys.argv[1], sys.argv[2]; m = sys.argv[3] if len(sys.argv) > 3 else 'small.en'
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    seg, info = WhisperModel(m, device='cpu', compute_type='int8', cpu_threads=2).transcribe(x, word_timestamps=True, vad_filter=False)
    W = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3), p=round(w.probability, 2)) for s in seg for w in s.words]
    json.dump(W, open(o, 'w'), indent=0); print(o, 'dur', round(len(x) / 16000, 2)); print(' '.join(f"{w['w']}@{w['s']:.2f}" for w in W))
if __name__ == '__main__': main()

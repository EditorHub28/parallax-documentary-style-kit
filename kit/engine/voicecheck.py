#!/usr/bin/env python3
"""voicecheck.py <stemsdir> <words.json> : voice-to-bed ratio in the speech band per second, and a transcription of the master against the VO words."""
import sys, json, re, subprocess, difflib, numpy as np
from scipy.signal import butter, sosfilt
def load(f, sr=16000): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar',str(sr),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
d=sys.argv[1]; W=json.load(open(sys.argv[2])); W=W['words'] if isinstance(W,dict) else W; sr=16000; so=butter(4,[300,4000],'bp',fs=sr,output='sos')
v,s,m=[sosfilt(so,load(f'{d}/{n}.wav')) for n in ('vo','sfx','music')]
rms=lambda x: 20*np.log10(np.sqrt((x**2).mean())+1e-7); bad=[]; rs=[]; rm=[]
for w in W:
    a,b=int(w['s']*sr),int(max(w['e'],w['s']+.08)*sr); V,S,M=rms(v[a:b]),rms(s[a:b]),rms(m[a:b]); rs.append(V-S); rm.append(V-M); t=V-10*np.log10(10**(S/10)+10**(M/10))
    if t<6: bad.append(f"{w['w']}@{w['s']:.2f}:{t:.0f}dB(sfx {V-S:.0f}, mus {V-M:.0f})")
print(f'speech band 300-4000 Hz: voice over music median {np.median(rm):.1f} dB, over sfx median {np.median(rs):.1f} dB'); print(f'{len(bad)}/{len(W)} words under 6 dB clear:', *bad)
from faster_whisper import WhisperModel
seg,_=WhisperModel('base.en',device='cpu',compute_type='int8',cpu_threads=2).transcribe(load(d+'/master.wav').astype(np.float32),language='en',beam_size=5); h=' '.join(x.text for x in seg); n=lambda t: re.findall(r"[a-z0-9']+",t.lower()); A=n(' '.join(w['w'] for w in W)); B=n(h)
for o,i,j,k,l in difflib.SequenceMatcher(None,A,B,autojunk=False).get_opcodes():
    if o!='equal': print('  ',o,A[i:j],'->',B[k:l])

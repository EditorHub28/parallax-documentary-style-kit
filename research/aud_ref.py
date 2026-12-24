import sys,subprocess,librosa,numpy as np,re
p=sys.argv[1];o=subprocess.run(['ffmpeg','-hide_banner','-i',p,'-af','loudnorm=print_format=summary','-f','null','-'],capture_output=True,text=True).stderr
print('\n##',p.split('/')[-1],[l.strip() for l in o.splitlines() if 'Input' in l])
subprocess.run(['ffmpeg','-v','error','-y','-i',p,'-ac','1','-ar','22050','/tmp/'+p.split('/')[-1]+'.wav']);y,sr=librosa.load('/tmp/'+p.split('/')[-1]+'.wav',sr=None)
on=librosa.onset.onset_detect(y=y,sr=sr,units='time',delta=0.12);t,_=librosa.beat.beat_track(y=y,sr=sr);print('onsets/s',round(len(on)/(len(y)/sr),2),'tempo',np.round(t,1))
S=np.abs(librosa.stft(y))**2;f=librosa.fft_frequencies(sr=sr);print('energy <120Hz %',round(100*S[f<120].sum()/S.sum(),1))

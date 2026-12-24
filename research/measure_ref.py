import cv2,sys,numpy as np,json,subprocess,librosa
name,path,x,y,w,h=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:7])
c=cv2.VideoCapture(path);fps=c.get(5);prev=None;rows=[];step=max(1,round(fps/30))
i=0
while True:
    ok,f=c.read()
    if not ok:break
    if i%step==0:
        g=cv2.cvtColor(cv2.resize(f[y:y+h,x:x+w],(320,int(320*h/w))),cv2.COLOR_BGR2GRAY)
        if prev is not None:
            p=cv2.goodFeaturesToTrack(prev,200,0.01,6);dx=dy=0;s=1;n=0
            if p is not None:
                q,st,_=cv2.calcOpticalFlowPyrLK(prev,g,p,None);k=st.ravel()==1
                if k.sum()>8:
                    M,inl=cv2.estimateAffinePartial2D(p[k],q[k]);n=int(k.sum())
                    if M is not None: s=float(np.hypot(M[0,0],M[1,0]));cx,cy=160,g.shape[0]/2;dx=float(M[0,0]*cx+M[0,1]*cy+M[0,2]-cx);dy=float(M[1,0]*cx+M[1,1]*cy+M[1,2]-cy)
            rows.append((i/fps,dx/320,dy/320,s-1,float(np.abs(g.astype(int)-prev).mean()),n))
        prev=g
    i+=1
r=np.array(rows);ef=fps/step
spd=np.hypot(r[:,1],r[:,2])*100*ef  # %width/s
still=(spd<0.3)&(np.abs(r[:,3])*ef*100<0.3)
fast=spd>40
ev=[];on=False
for k in range(len(r)):
    if fast[k] and not on: st=r[k,0];on=True
    if on and not fast[k]: ev.append((round(st,2),round(r[k,0]-st,2)));on=False
cuts=[round(r[k,0],2) for k in range(1,len(r)) if r[k,4]>25 and r[k,4]>3*r[k-1,4]]
print(f"\n## {name} fps={fps:.0f} dur={i/fps:.1f}")
print("camera speed %width/s median",round(float(np.median(spd)),2),"p75",round(float(np.percentile(spd,75)),2),"p95",round(float(np.percentile(spd,95)),1))
print("zoom %/s median",round(float(np.median(np.abs(r[:,3]))*ef*100),2)," frozen frames %",round(100*still.mean(),1))
print("fast moves (start,dur):",ev[:25]);print("hard cuts:",cuts[:20])

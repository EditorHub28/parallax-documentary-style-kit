import re,sys
out=[];last=''
for l in open(sys.argv[1],encoding='utf8'):
    l=re.sub(r'<[^>]+>','',l).strip()
    if not l or '-->' in l or l.startswith(('WEBVTT','Kind','Language')): continue
    if l!=last: out.append(l); last=l
d=[];
for l in out:
    if not d or d[-1]!=l: d.append(l)
print(' '.join(d))

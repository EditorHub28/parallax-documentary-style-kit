import sys,json,urllib.request,urllib.parse
UA={'User-Agent':'parallax-kit/1.0 (asset search script)'}
def s(q,n=8):
    u='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(dict(action='query',format='json',generator='search',gsrnamespace=6,gsrlimit=n,gsrsearch=q+' filetype:bitmap',prop='imageinfo',iiprop='url|size|extmetadata',iiurlwidth=300))
    d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25))
    print('\n##',q)
    for p in sorted(d.get('query',{}).get('pages',{}).values(),key=lambda p:p['index']):
        i=p['imageinfo'][0];m=i['extmetadata'];print(f"{i['width']}x{i['height']} | {m.get('LicenseShortName',{}).get('value')} | {p['title'][5:]} ")
for q in sys.argv[1:]:
    try:s(q)
    except Exception as e:print(q,e)

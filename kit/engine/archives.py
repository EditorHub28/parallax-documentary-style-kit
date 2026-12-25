#!/usr/bin/env python3
"""Finds old prints, paintings, maps, photographs and book pages that may be used.
    python3 archives.py find "ship storm" [--n 5] [--sheet found.jpg]       # five collections at once. Prints title, date, rights, link to the picture
    python3 archives.py books "olney hymns" [--before 1830]                  # scanned books in the Internet Archive
    python3 archives.py pages BOOK_ID --from 60 --to 90 --sheet pages.jpg    # small pictures of the pages, to find the right one
    python3 archives.py page BOOK_ID 78 page.jpg                             # that page, full size
    python3 archives.py texture weathered_planks wall.jpg                    # a CC0 texture from Poly Haven by name (names: polyhaven.com/textures)
The rights line is what the collection says about the file. Read it, and keep it with the picture for the credits. "check" means that nobody has cleared it for you."""
import argparse, concurrent.futures as cf, io, json, sys, urllib.parse, urllib.request
UA = {'User-Agent': 'Mozilla/5.0 (compatible; archive-search)'}
def get(u, t=45): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
def js(u): return json.loads(get(u))
q_ = urllib.parse.quote
def wellcome(q, n): return [(r['source']['title'], '', r['thumbnail']['license']['label'], r['thumbnail']['url'].replace('/info.json', '/full/2400,/0/default.jpg')) for r in js(f'https://api.wellcomecollection.org/catalogue/v2/images?query={q_(q)}&pageSize={n}&locations.license=pdm,cc-0,cc-by')['results']]
def chicago(q, n): return [(r['title'], r.get('date_display') or '', 'public domain (CC0)', f"https://www.artic.edu/iiif/2/{r['image_id']}/full/1686,/0/default.jpg") for r in js(f'https://api.artic.edu/api/v1/artworks/search?q={q_(q)}&query%5Bterm%5D%5Bis_public_domain%5D=true&fields=title,date_display,image_id&limit={n}')['data'] if r.get('image_id')]
def cleveland(q, n): return [(r['title'], r.get('creation_date') or '', 'CC0', r['images']['print']['url']) for r in js(f'https://openaccess-api.clevelandart.org/api/artworks/?q={q_(q)}&cc0=1&has_image=1&limit={n}')['data'] if (r.get('images') or {}).get('print')]
def congress(q, n): return [(r['title'], str(r.get('date') or ''), 'check the item page: '+r['id'], (r.get('image_url') or [''])[-1].split('#')[0]) for r in js(f'https://www.loc.gov/photos/?q={q_(q)}&fo=json&c={n}')['results'] if r.get('image_url')][:n]
def commons(q, n):
    d = js(f'https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit={n}&gsrsearch={q_(q+" filetype:bitmap")}&prop=imageinfo&iiprop=url%7Cextmetadata&iiurlwidth=2000').get('query', {}).get('pages', {}); O = []
    for r in d.values(): i = r['imageinfo'][0]; m = i.get('extmetadata', {}); O.append((r['title'][5:], '', m.get('LicenseShortName', {}).get('value', 'check'), i.get('thumburl') or i['url']))
    return O
def sheet(urls, out, cols=6, w=300):
    from PIL import Image, ImageDraw
    def one(u):
        try: im = Image.open(io.BytesIO(get(u, 40))).convert('RGB'); im.thumbnail((w, w)); return im
        except Exception: return None
    with cf.ThreadPoolExecutor(4) as ex: P = list(ex.map(one, urls))
    S = Image.new('RGB', (cols*(w+6), -(-len(P)//cols)*(w+24)), (24, 24, 24)); d = ImageDraw.Draw(S)
    for i, p in enumerate(P):
        x, y = i % cols*(w+6), i//cols*(w+24); d.text((x+4, y+4), str(i+1)+('' if p else ' no picture'), fill=(255, 220, 0))
        if p: S.paste(p, (x, y+20))
    S.save(out, quality=88); print('sheet', out, f'{sum(p is not None for p in P)} of {len(P)} pictures')
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('what', choices=['find', 'books', 'pages', 'page', 'texture']); p.add_argument('a', nargs='+'); p.add_argument('--n', type=int, default=5); p.add_argument('--sheet'); p.add_argument('--before', type=int, default=1900); p.add_argument('--from', dest='x', type=int, default=0); p.add_argument('--to', dest='y', type=int, default=24); o = p.parse_args(); a = o.a
    if o.what == 'find':
        A = dict(wellcome=wellcome, chicago=chicago, cleveland=cleveland, congress=congress, commons=commons); n = 0; U = []
        with cf.ThreadPoolExecutor(5) as ex: J = {k: ex.submit(f, ' '.join(a), o.n) for k, f in A.items()}
        for k, f in J.items():
            try: r = f.result()
            except Exception as e: print(f'{k}: no answer ({str(e)[:80]})'); continue
            for t, d, l, u in r: n += 1; U.append(u); print(f'{n:3} {k:9} {t[:80]} | {d} | {l} | {u}')
        if o.sheet and U: sheet(U, o.sheet)
    elif o.what == 'books':
        r = js('https://archive.org/advancedsearch.php?q='+q_(f'title:({" ".join(a)}) AND mediatype:texts AND date:[1400-01-01 TO {o.before}-01-01]')+f'&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=date&rows={o.n*3}&output=json')['response']['docs']
        for b in r: print(b['identifier'], '|', str(b.get('title'))[:90], '|', str(b.get('date', ''))[:10])
        print(len(r), 'books')
    elif o.what == 'pages': sheet([f'https://archive.org/download/{a[0]}/page/n{i}_w300.jpg' for i in range(o.x, o.y+1)], o.sheet or 'pages.jpg', 8); print(f'picture 1 is page {o.x}')
    else:
        u = f'https://archive.org/download/{a[0]}/page/n{a[1]}.jpg' if o.what == 'page' else f'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{a[0]}/{a[0]}_diff_2k.jpg'; b = get(u, 90); open(a[-1], 'wb').write(b); print(a[-1], len(b)//1024, 'KB', u)
if __name__ == '__main__': main()

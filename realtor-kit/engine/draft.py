#!/usr/bin/env python3
"""draft.py <project_dir> [--bpm 128] [--gap .6] [--force] : first edit.json made from prep.json and words.json. It is a start, not a finished edit.
It removes long pauses, sets one hero word about every two seconds behind the head, changes the crop at every pause, lets captions run, and puts the
shots without a person on the beat after the speech, joined by camera moves (dive, pan, truck). A portal, a match or a crane needs an eye on the footage: see references/connected.md. It also prints a table with the moments when a hand is up: that is where a card belongs."""
import json, os, sys, argparse, re
from collections import Counter
FPS = 30
STOP = set("a an and the of to in on at by for with from is are was were be been am i i'm i'll i've you you're you'll your we we're our my me it it's its this that these those they their them there here have has had do does did don't not no so but or if as just very really than then when what who how why which will would can can't could should about into out up down over all any every one's gonna going get got want need like know think say said let let's come give because also more most much many some welcome looking little really thing things stuff day today".split())
NUM = set('two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion'.split()); DIG = dict(zip('two three four five six seven eight nine ten eleven twelve'.split(), range(2, 13)))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('proj'); ap.add_argument('--bpm', type=float, default=128); ap.add_argument('--gap', type=float, default=.6); ap.add_argument('--every', type=float, default=1.9); ap.add_argument('--force', action='store_true'); g = ap.parse_args(); p = g.proj.rstrip('/')
    if os.path.exists(p + '/edit.json') and not g.force: sys.exit('edit.json is already there. Use --force to replace it.')
    P = json.load(open(p + '/prep.json')); W = json.load(open(p + '/words.json')); n = P['n']; beat = 60/g.bpm
    if not W: sys.exit('no words found, this style needs somebody who talks')
    # voice: pauses longer than --gap go out, 0.12 s stays in front of a word and 0.2 s after it
    V = [[max(0, W[0]['s']-.12), W[0]['e']]]
    for a, b in zip(W, W[1:]):
        if b['s'] - a['e'] > g.gap: V[-1][1] = a['e'] + .2; V.append([b['s'] - .12, b['e']])
        V[-1][1] = b['e']
    V[-1][1] = min(n/FPS, V[-1][1] + .25); V = [[round(a, 3), round(b, 3)] for a, b in V]
    def out(t):
        o = 0
        for a, b in V:
            if t <= b: return o + max(0, t-a)
            o += b-a
        return o
    end = sum(b-a for a, b in V); key = lambda w: re.sub(r"[^a-z0-9']", '', w.lower()); cnt = Counter(); K = []
    for w in W: k = key(w['w']); cnt[k] += 1; K.append((k, f"{k}#{cnt[k]}" if cnt[k] > 1 else k, w, out(w['s'])))
    shot = lambda t: next((q for q in P['shots'] if q['s'] <= t*FPS < q['e']), P['shots'][-1])
    # hero words: numbers first, then the longest content word in a window
    H = []; i = 0
    while i < len(K):
        t = K[i][3]; win = [j for j in range(i, len(K)) if K[j][3] < t + g.every and shot(K[j][2]['s'])['person']]
        def sc(j): k = K[j][0]; return (30 if k in NUM or k[:1].isdigit() else 0) + (0 if k in STOP or len(k) < 3 else len(k)*(.45 if re.search('(ly|ing|ed)$', k) else 1)) + (2 if K[j][2]['w'][-1:] in '.,!?' else 0)
        if not H and K[i][3] < 1: win = [j for j in win if K[j][3] < 1.25] or win          # the first big word has to come early
        win = [j for j in win if (not H or K[j][3] - H[-1]['t'] > (.45 if K[j][0] in NUM or K[j][0][:1].isdigit() else .75)*g.every) and sc(j) > 3.5]
        if not win: i += 1; continue
        j = max(win, key=sc); txt = [j]
        if K[j][0] in NUM or K[j][0][:1].isdigit():
            while txt[-1]+1 < len(K) and len(txt) < 3 and K[txt[-1]+1][0] not in STOP and K[txt[-1]+1][3] - K[txt[-1]][3] < .7: txt.append(txt[-1]+1)
        H.append(dict(t=K[j][3], j=j, last=txt[-1], says=[K[x][1] for x in txt], text=' '.join(str(DIG.get(K[x][0], re.sub(r'[.,!?;:]$', '', K[x][2]['w']))) for x in txt).lower())); i = txt[-1] + 1
    L = []
    for a, h in enumerate(H):
        nx = H[a+1]['t'] - .35 if a+1 < len(H) else end; e = min(nx, out(K[h['last']][2]['e']) + .9, end); w = max(360, min(700, 95*len(h['text'])))
        L.append(dict(type='text', at=round(max(0, h['t']-4/FPS), 3), out=round(max(e, h['t']+.75), 3), anchor='head', says=h['says'], lines=[dict(t=h['text'], font='serif' if a % 5 == 4 else 'bold', w=w, dy=12, blend='diff', **({'track': -35} if a % 5 == 4 else {}))]))
    # picture: a new shot at every source cut and at every removed pause, crop changes each time
    cuts = {0.}; o = 0
    for a, b in V: cuts.add(o); [cuts.add(o + q['s']/FPS - a) for q in P['shots'] if a < q['s']/FPS < b]; o += b-a
    S = []; Z = [1.04, 1.28, 1.12]
    def src(t):
        o = 0
        for a, b in V:
            if t < o+b-a: return a+t-o
            o += b-a
        return V[-1][1]
    C = sorted(cuts); C = [c for i, c in enumerate(C) if i == 0 or c - C[i-1] > .25]
    for a, t in enumerate(C):
        q = shot(src(t+.02)); z = Z[a % 3]; new = a and shot(src(t-.05))['i'] != q['i']
        S.append(dict(id=f's{a}', at=round(t, 3), sync=True, **({'bokeh': 6} if q['person'] else {}), **({'trans': ['whip_up', 'whip_left', 'whip_down', 'whip_right'][a % 4]} if new and a % 2 else {'flash': 'soft'} if new else {}), cam=[[0, z+.06, 0, 0, 0, 'out3'], [.4, z, 0, 0, 0, 'lin'], [6, z+.08, 0, 0, 0]]))
    used = {shot(src(c+.02))['i'] for c in C}; T = [q for q in P['shots'] if not q['person'] and q['i'] not in used and q['e']-q['s'] > 14]; b = 0
    KIND = [dict(kind='dive', a=[P['w']/2, P['h']*.45], b=[P['w']/2, P['h']*.5], out=10, **{'in': 14}), dict(kind='pan', dir='left', out=8, **{'in': 12}), dict(kind='truck', dir='left', out=8, **{'in': 13}), dict(kind='dive', a=[P['w']/2, P['h']*.5], b=[P['w']/2, P['h']*.5], za=2.6, out=9, **{'in': 13}), dict(kind='pan', dir='right', out=8, **{'in': 12}), dict(kind='truck', dir='right', out=8, **{'in': 13})]
    for a, q in enumerate(T): nb = 2 if a % 3 else 3; S.append(dict(id=f"t{q['i']}" if a else 'first_room', at=f'drop+{b}b', **{'from': q['s']+2}, link=KIND[a % len(KIND)], speed=round(min(.9, (q['e']-q['s']-4)/((nb*beat + .7)*FPS)), 2), focus=[540, 950], cam=[[-.4, 1.03, 0, 0, 0, 'lin'], [1.6, 1.11, 0, 0, 0]])); b += nb
    E = dict(vars=dict(accent='#fc96ee'), voice=V, music=dict(bpm=g.bpm, drop=round(end, 3)), grade=dict(contrast=.14, sat=.08, lift=.05, green_shift=6), captions=dict(size=50, font='bold'), shots=S, layers=L, end=f'drop+{b}b' if T else round(end+.3, 3)); json.dump(E, open(p + '/edit.json', 'w'), indent=1)
    print(f"{len(S)} shots, {len(L)} hero words, {end:.1f} s of speech" + (f', {len(T)} shots on the beat' if T else '')); print('hero:', ' | '.join(f"{h['t']:.1f} {h['text']}" for h in H))
    print('hands up (a card or a number belongs here):'); run = None
    for i in list(range(n)) + [None]:
        hs = P['hands'].get(str(i)) if i is not None else None; hd = P['head'].get(str(i)) if i is not None else None; up = [h for h in hs or [] if hd and h[1] < hd[1] + .34*(hd[2]-hd[1])]
        if up and run is None: run = i
        elif not up and run is not None:
            if i is None or i - run > 9: a, z = run/FPS, (i or n)/FPS; print(f"  source {a:5.2f} to {z:5.2f} s:", ' '.join(w['w'] for w in W if a-.1 <= w['s'] <= z) or '(silence)')
            run = None
if __name__ == '__main__': main()

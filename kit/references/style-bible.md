# Style bible

## Measured on the reference reels

Camera speed is median movement of the picture per second, in percent of frame width. Measured with `engine/qa.py` on the demo area of each reel.

| Reel | Camera speed | Zoom per second | Frozen frames | Whip length | Loudness | Tempo |
|---|---|---|---|---|---|---|
| Zelioss (DeXTSlRTlLu) | 3.1 to 6.3 % | 2.1 to 3.6 % | 1.6 to 3.5 % | 0.12 to 0.52 s | -14.0 LUFS | 123 bpm |
| Raju (DaA40XhskGm) | 3.0 % | not kept | 27 % | not kept | -14.4 LUFS | not measured |
| eightsenses (DhTxgDxRauv) | 3.2 % | 1.95 % | not kept | 0.03 to 0.27 s | -14.2 LUFS | 136 bpm |

DDJuRGVqCGG and DYFPY3YtXh9 were blocked by Instagram, so nothing here comes from them.

What the numbers say: the camera is almost always moving, but slowly. Zelioss puts 66 % of the sound energy under 120 Hz. These three reels use short whips of 0.1 to 0.5 s between drifts. An ad built that way felt thrown around when it was watched, so the kit now follows the one-take reel below. Whips are for one or two shocks in a film.

The one-take numbers are in `one-take.md`.

## Depth plan (camera at -1500, zoom 1500, about 50 mm)

| Plane | Z | Focus | Job |
|---|---|---|---|
| Occluder, crowd, flowers | -1000 to -450 | soft, dark | depth |
| Props in front | -200 to -20 | almost sharp | overlap with the subject |
| Subject | 0 | sharp | the thing being talked about |
| Giant type | 200 to 700 | slightly soft | behind the subject |
| Middle ground | 400 to 1400 | soft | place |
| Background plate | 1500 to 2700 | soft | place, colour |

Overlap is what sells depth. At least one layer must cover part of the type and one must cover part of the subject.

## Eases (After Effects influence, out / in)

| Name | Influence | Use |
|---|---|---|
| land | 10 / 90 | anything arriving |
| launch | 85 / 10 | anything leaving or falling |
| glide | 65 / 65 | camera move between two holds |
| whip | 80 / 85 | fast pan, one or two in a film |
| drift | 20 / 80 | long push that settles |
| smooth | 50 / 50 | big camera moves, carried objects. Nearly the same curve as `J()` in `onetake.py` |
| linear | none | slow camera drift only |

## Moves

- Hook pull-out: start 25 % too close with the date cropped, land in 0.5 s. The first frame must already contain face, object and number.
- Slide: 1.4 to 1.9 s, about 0.7 s to reach top speed, 1200 to 1800 px between stops. `truck()` does it across a cut in 1.7 s with the cut in the fastest frame.
- Whip (`whip()`): camera out in 0.30 s. This was the old rule for every cut and it is what made the picture feel jerky. One or two in a film, on a shock.
- Stamp: scale 1.45 to 1.0 in 0.22 s, 3 % overshoot, sound peak on the landing frame. No camera shake in a one-take film.
- Rise: 60 to 160 px up, 0.4 s, sharpens while it arrives.
- Drawn circle: 0.4 to 0.5 s, slightly uneven, on the word that names the thing.
- After any fast move, hold a slow drift for at least 0.5 s so the eye can read.
- Give slow scenes a sideways drift of 15 to 25 px per second (`camera['drift'] = [20, 0, 0]`, start position moved back by half the travel, direction alternating per scene). A push alone hides the depth; a sideways move shows it.
- One background for more than about 4 s reads as a stall. Slide or push to a second framing of the same subject, or let something new arrive.

## Connected cuts

Call these after every camera is final (drift included), in time order. `pick` means: the layer dict you want to link.

| Helper | What the viewer sees | Use when |
|---|---|---|
| `dive(A, LA, B, LB, t, reg)` | camera goes into an object, comes out of the same object somewhere else | both scenes hold the same thing. `reg` = centre x, centre y, width of the part that fills the frame |
| `inside(L, src, u, v, frac)` | nothing: it plants the shared picture on a sack, a jar, a dish so `dive` matches | the object exists in both scenes but in different pictures |
| `carry(A, B, L, t, do, frm)` | an object of scene B arrives over scene A and stays put through the cut | the next scene starts with a hand, a page, a product |
| `join(A, B, t)` | no cut at all, the camera keeps going | both scenes share the background |
| `match(A, LA, B, LB, t)` | close-up opens into a wide of the same object | same product, new framing |
| `truck(A, B, t, distB=)` | one smooth slide, the cut hidden in its fastest frame | nothing else fits. Let the next object arrive early with `carry` |
| `whip(A, B, t)` | hard whip | one shock |
| `wake.py --into paint / live / ink` | the shot becomes a picture inside the next one, or a picture wakes up | a change of time: past to page, page to past |

- Do not use the same link twice in a row. Three dives in a minute is enough.
- Clear everything standing between the lens and the object 0.3 s before a dive (fire, crowd, flowers).
- A cover (fire, paper, smoke) must be bright and must belong to the story. Register it with `link(t, 'what covers it')`.
- The first frame after a cut already has its subject in it. An empty background for 0.2 s looks like a missing layer.
- Move the sound with the picture: one whoosh through a dive, paper for a page, nothing on a `join`.

## Type

Anton for shock words, Instrument Serif for the calm or premium half, Inter Tight for captions. Three families, no more. Giant word up to 90 % of frame width. Captions 58 px at 1080 wide, 1 to 4 words, one highlight colour. White on dark, ink on paper and white backgrounds (`dark=[(t0, t1)]`), never over printed text: move them with `ymap`. `qa.py --scene` measures the contrast. Keep text between y 220 and y 1500 on a 1920 frame; the app covers the rest.

## Grade and texture

Two worlds: the past is warm, dark and grainy; the product world is bright, soft green and clean. The jump between them does the selling, so do not grade everything brown. Grain 6 to 9 in the past, 3.5 in the product half. Shutter 180 degrees.

# Style bible

## Measured on the reference reels

Camera speed is median movement of the picture per second, in percent of frame width. Measured with `engine/qa.py` on the demo area of each reel.

| Reel | Camera speed | Zoom per second | Frozen frames | Whip length | Loudness | Tempo |
|---|---|---|---|---|---|---|
| Zelioss (DeXTSlRTlLu) | 3.1 to 6.3 % | 2.1 to 3.6 % | 1.6 to 3.5 % | 0.12 to 0.52 s | -14.0 LUFS | 123 bpm |
| Raju (DaA40XhskGm) | 3.0 % | not kept | 27 % | not kept | -14.4 LUFS | not measured |
| eightsenses (DhTxgDxRauv) | 3.2 % | 1.95 % | not kept | 0.03 to 0.27 s | -14.2 LUFS | 136 bpm |

DDJuRGVqCGG and DYFPY3YtXh9 were blocked by Instagram, so nothing here comes from them.

What the numbers say: the camera is almost always moving, but slowly. The energy comes from short whips of 0.1 to 0.5 s between slow drifts. Zelioss puts 66 % of the sound energy under 120 Hz.

## Depth plan (camera at -1500, zoom 1500, about 50 mm)

| Plane | Z | Focus | Job |
|---|---|---|---|
| Occluder, crowd, flowers | -1000 to -450 | soft, dark | depth, hides cuts |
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
| whip | 80 / 85 | fast pan |
| drift | 20 / 80 | long push that settles |
| linear | none | slow camera drift only |

## Moves

- Hook pull-out: start 25 % too close with the date cropped, land in 0.5 s. The first frame must already contain face, object and number.
- Hidden truck: camera out 560 px in 0.30 s, dark object across the lens, next camera brakes in 0.55 s, same direction.
- Stamp: scale 1.9 to 1.0 in 0.13 to 0.16 s, 3 % overshoot, small camera shake, sound peak on the landing frame.
- Rise: 60 to 160 px up, 0.4 s, sharpens while it arrives.
- Drawn circle: 0.4 to 0.5 s, slightly uneven, on the word that names the thing.
- After any fast move, hold a slow drift for at least 0.5 s so the eye can read.
- Give slow scenes a sideways drift of 15 to 25 px per second (`camera['drift'] = [20, 0, 0]`, start position moved back by half the travel, direction alternating per scene). A push alone hides the depth; a sideways move shows it.
- One background for more than about 4 s reads as a stall. Whip to a second framing of the same subject.

## Type

Anton for shock words, Instrument Serif for the calm or premium half, Inter Tight for captions. Three families, no more. Giant word up to 90 % of frame width. Captions 58 px at 1080 wide, 1 to 4 words, one highlight colour. Keep text between y 220 and y 1500 on a 1920 frame; the app covers the rest.

## Grade and texture

Two worlds: the past is warm, dark and grainy; the product world is bright, soft green and clean. The jump between them does the selling, so do not grade everything brown. Grain 6 to 9 in the past, 3.5 in the product half. Shutter 180 degrees.

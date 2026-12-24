# Connected scenes: transitions and sound

The aim: the viewer never sees a cut. One camera flies through the whole property. Every change of scene is a movement, something in the picture survives it, and a sound lasts exactly as long as the movement.

## What the references do (measured in one SaaS motion piece and by eye in one SFX reel)

- An object stays on screen through the change: a comment bubble becomes the next card, a pill shrinks to an icon.
- The camera starts to move about 8 frames before the change and comes to rest 0.6 to 0.8 s later.
- The next element arrives while the last one is still leaving.
- The direction goes on. A move to the left is not answered by a move to the right.
- Motion blur on everything that moves, type included.
- Every movement has a texture under it that is as long as the movement, and a low hit where it lands.

## Choosing the link

Look at the last frame of A and the first frame of B, side by side. Ask in this order:

1. Is the same thing in both pictures (hood, house, lawn)? `match` with two points on it, or `dive` with one.
2. Is there a door or a window in A that leads to B? `portal`. Track the door as a plane first. `door` + `hinge` swings it open.
3. Do both have the sky? `crane`: the trees drop, the next place is behind them. Going down to a person: `cranedown`.
4. Is there a wall edge or a door jamb? `truck`.
5. Two rooms with nothing in common: `pan`. Set `dy` so that the counter line or the floor line of B sits on the one of A.
6. A card is on screen: let it grow into the next scene (`mapcard`), or let a pin on it open like a lens (`iris`).

Order the rooms so that these pairs exist. In the test edit the rooms were re-ordered for it: door, kitchen, hood, sink, dining, bedroom, living room, patio door, lawn, drone.

## The formats

`link` belongs to the shot that ARRIVES. `out` and `in` are frames before and after the cut.

```json
{"id":"kitchen","at":"drop+3b","from":528,"speed":0.6,
 "link":{"kind":"portal","plane":"door","poly":[[290,556],[400,548],[400,790],[290,790]],
         "door":[[290,556],[400,548],[400,790],[290,790]],"hinge":"left","glow":0.35,"zb":0.40,"out":16,"in":12}}
```

| kind | keys (points are source pixels) | good values |
|---|---|---|
| `dive` | `a` point in A, `b` the same thing in B, `za` growth of A, `zb` start size of B, `fade` | za 2.6 to 3.4, zb .6 to .7, out 8 to 10, in 12 to 14 |
| `match` | `a` two points, `b` the same two points | out 9, in 12 |
| `portal` | `plane`, `poly`, `door`, `hinge`, `glow`, `zb` | out 14 to 16, in 12 |
| `pan` | `dir`, `dy` | out 8, in 12 |
| `truck` | `dir` | out 8, in 13 |
| `crane` | `key` brightness of the sky, `horizon` y under which nothing is sky, `rise`, `dissolve`, `top` | out 8, in 16 |
| `cranedown` | nothing | out 8, in 15 |
| `mapcard` | `layer` id of the card | out 7, in 8 |
| `iris` | `pin` number, `zb` | out 7, in 10 |

The arriving shot needs `cam` keys that start before zero (`[-0.3, ...]`), because it is already visible before its cut. Two links may not overlap; the engine stops and says so.

Between scenes:

- A card can travel: `"moves":[{"at":"renovated-5f","dur":17,"anchor":"head","pos":[-322,215],"rot":-5,"scale":1.14,"arc":60,"side":"back"}]`. Palm, then beside the head, then into the photo ring, always the same card.
- `"shot":"kitchen"` on a layer: the word is already on the ceiling when the camera arrives.
- `"over":true` on a layer: the word stays still while the world changes behind it. Use it once per reel.
- A full-screen map is a shot: `{"id":"map","map":"<card layer id>","center":[.55,.30],"zoom":1.25,"pin":0}`.

Slow b-roll is filled with in-between frames made by optical flow, so half speed does not stutter. Below about 0.45 it starts to smear around thin objects.

## The curve

Speed is highest on the cut and has no step there: third power in, fourth power out. That is why the cut lands on the beat and the move still feels soft. In After Effects the closest easy ease for 8 frames out and 14 in is 56 % outgoing and 88 % incoming influence (computed, within 3 % of the engine's curve). The cut sits 8 frames into that move.

Speeds differ per layer: the person or the trees in front move 1.5 to 2 times as far as the background. That difference is the parallax.

## By hand

Not tested inside the apps, only in this engine.

- After Effects: put A and B in one comp, overlap them by 22 frames, parent both to one null. Animate the null, not the clips. Split A into background and person (Roto Brush) and give the person its own null with a larger scale. Motion blur on for all layers. For a portal, mask the door out of A and put B under it.
- Premiere Pro and Resolve: nest or compound each scene with 15 extra frames at both ends, put B above A, keyframe position and scale on both with the same curve, then add a directional blur that peaks on the cut.
- CapCut: B as an overlay on A, same keyframes on both, curve graph with the steepest point on the cut, then the motion blur option. For a door, cut the door area with a mask.

## Sound

A link is a stack, never one whoosh:

1. Air: a whoosh whose loudest point is on the cut. `fit` stretches it to the length of the move.
2. Texture: a granular layer under it, quieter by about 6 to 8 dB, moving the same way as the camera (`"pan":"move"`).
3. Weight: a low sweep or a soft impact. Large only twice: on the drop and on the end card.
4. Place: one real sound of the room. Door latch, stove, tap, bed linen, patio door, then birds and wind when the camera is outside.
5. Camera: a shutter click when the room settles, 5 to 6 frames after the cut. A flash sound only on the first room and the last picture.

`python3 engine/peaks.py <folder>` prints where each file peaks and how much of it a phone can play. That second number matters: two of the low whooshes in the test lost 22 dB on a phone, so they were nearly silent there. With `"_all":{"norm":"phone"}` in `sounds.json`, `gain` is loudness on a phone and not the peak of the file.

The template has special stacks for some shots. Give the shot the matching `id` and it gets them: `hook` (first link of the reel), `first_room` (the drop), `front_door`, `patio`, `stove`, `sink`, `bed`, `card` (end card).

Levels that passed in the test edit, measured above 250 Hz: effects 3 to 8 dB over the music in the tour, 7 dB or more under the voice while somebody speaks, music 3 to 5 dB down for half a second on the two big hits.

`engine/check.py` reports effects that drown, effects that crowd the voice, plain cuts, and hard jumps in the finished picture.

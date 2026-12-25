# One take

The whole film is one camera path through one set. Measured on a 14.7 s reel (DdUVW9IAyHu) that was given as the target for smoothness, on an ad made twice with this kit, and on a story film made after it.

| | Reel | Ad with whips | Same ad, one take | Story film |
|---|---|---|---|---|
| Length of a big move | 1.70 s | 0.48 s | 1.39 s | 1.48 s |
| Time to reach top speed | 0.80 s | 0.20 s | 0.70 s | 0.70 s |
| Jerk: change of speed per frame, 95th percentile | 6.9 | 42.6 | 8.9 | 6.8 |
| One big move every | 3.7 s | 2.1 s | 3.2 s | 5.6 s |
| Sound effects a minute | not counted | 106 | 59 | 46 |

Measured with `engine/smooth.py`. Peak speeds are estimates, because fast frames are blurred.

## 1. Write the path

A stop is a place where something is said. Write the list before looking for pictures:

    time   length   where           what is said there      what pulls the camera on
    2.75   1.8      page on wall    who he was              the stamp lands, a page slides off to the right
    5.60   1.85     object          the strange detail      small pieces fly out of it
    8.60   1.85     product         the product name        nothing, it stays

`Path(start, moves)` turns that into the camera. Rules it checks (`PATH.check(END)`):

- 1.2 s is the shortest big move. 1.4 to 1.9 s is right.
- Start the next move before the last one is over, or let the idle drift bridge it. Never more than about 2.6 s with nothing big moving, unless something new arrives.
- 1200 to 1800 px between stops. Longer slides pull back a little in the middle by themselves.
- Vary the direction: slide, push in, pull out, tilt down on a dish, slide. Three slides in a row feel like a conveyor belt.
- `roll` of 0.4 to 1.2 degrees at the stops, alternating, makes it feel held by a hand.

To keep an ad engaging while the camera is calm, let things happen AT the stops: a stamp on the word, a counter, pages flying into drawers, lights coming on. About one event per second of speech is enough.

## 2. Build the set

- `even_light` then `long_wall`: one wide wall out of one picture. The light must be taken out first or the copies show.
- `cut_floor` and `floor`: the table top in short strips. One long floor disappears the moment its front edge passes the lens.
- Walls at different depths, with a post or a door frame between them, change the place without a cut.
- `stand`: cutouts with their feet on the floor. Put a soft dark blob under each.
- `lit_wall` and `lit_floor` in `engine/story.py` paint the light into the wall, so several places can stand next to each other without looking alike.
- Draw order follows depth. The floor strips reach forward to about -1050: a person cut off at the waist needs `before(layer)`, or the floor covers the lower half. If a flat object lies on the floor and gets cut, give it its own `z`.
- The renderer drops a layer when one of its corners is closer than 14 units to the camera. In a deep push use small pieces.

## 3. Hand one picture over to the next

`engine/wake.py` renders a running scene and lays it inside the next one.

- `--into paint`: the live shot becomes a painting. The camera then pulls out and it hangs on a wall or lies on a page.
- `--into live`: a painting wakes up. The camera pushes in until it fills the frame, and the film goes on inside it.
- `--into ink`: a real object turns into the drawing of it. The drawing must already lie underneath at the same size and place.

Three things make the hand-over invisible: the camera distance is exactly `fills(width)`, the receiving scene uses `grade=NEUTRAL`, and the idle drift is off at that moment (`alive=`). The shot must keep moving after the hand-over, so render 1 to 2 s more of it than the scene needs.

`dive` (into a sack, out of a dish) also works without a visible cut. Twice in a minute is enough.

## 4. Sound

    from cues import Cues
    C = Cues('sfx/')
    C.swell('whoosh', 6.5)          # middle of a big move
    C.tap('stamp', 7.2)             # small contact
    C.hit('boom', 7.2, -12)         # one of the 3 to 5 big words
    C.bed('fire', 0, 6)             # air
    C.save('mix.json', dur=57.6, vo='voice.wav', music=[...], duck=[[0, 11], [57.6, 11]])

- The whoosh is loudest where the camera is fastest, not at the start of the move.
- No more than about one hit every 3 s.
- Something quiet before each hit.

## 5. Check

`qa.py` fails the film above 15 on jerk, above 70 effects a minute, above 6 in one second, and above 19 dB of rise in 10 ms. The limits sit between the version that felt wrong and the one that felt right, so they come from one ad and one opinion. The story film passed all four with room to spare. Move them when there is more to go on.

The zoom number may read OUT in a film with pull-outs and dives. That is information, not a failure.

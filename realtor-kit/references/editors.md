# The same style by hand

`engine/` does this automatically. This page is for an editor who builds it in an app. Menu names were checked against the pages in `sources.md` where a link is given; the rest is from general knowledge of the apps and was not opened during this project. CapCut in particular moves its buttons.

## Recipe for every app

1. Lock the voice edit first. Put a marker on every word that gets a title, a card or a cut.
2. Three layers: footage at the bottom, titles and cards in the middle, the person cut out of the same footage on top.
3. Hero word: Helvetica Neue Bold, white, tracking -45, blend mode Difference, on the middle layer.
4. Position and opacity keys, 15 frames apart. Speed curve: fast at the start, long brake. For the exit do the opposite over 7 frames.
5. One key set per word or letter, each started a little later than the one before.
6. Motion blur on for every moving layer.
7. Put the footage, the cut-out and the titles inside one comp. Make zooms and whips on that comp, so the type moves with the picture.

## After Effects

- Cut-out: Roto Brush on a duplicate of the footage, then Refine Edge on the hair. Freeze it when it is clean.
- Hero word: text layer between footage and cut-out, mode Difference. Animator with Position Y -130 and Opacity 0, range selector based on characters, Ease Low 100, animate Offset. Turn on the motion blur switch for the layer and for the comp, shutter angle 180 to 250.
- Speed curve: select the keys, F9, open the graph editor, pull the right handle of the first key short and the left handle of the last key long.
- Card on the palm: track Position on the palm with the point tracker, apply it to a null, parent the card to the null. Rounded corners: rectangle shape as an alpha matte.
- White flash on a photo card: Exposure effect, 5 to 0 over 4 frames.
- Photo ring: put each card in 3D, anchor point Z at the ring radius (about 400 px), then spread Y rotation evenly (8 cards, 45 degrees each). Parent all to a null and turn the null. Duplicate the ring: the copy above the cut-out shows only the near half, the copy below shows the far half.
- Word on a ceiling: 3D Camera Tracker or mocha on the ceiling plane, create a solid or null there, parent the text to it.
- Whip: adjustment layer with Motion Tile (output 300 %, Mirror Edges) and Transform (Position, own shutter angle). Move by a full frame height over 5 frames out, 9 frames in.

## Premiere Pro

- Object Mask finds and tracks the person. Adobe's own steps for text behind a subject: mask the subject, track in both directions, duplicate the video layer, put the text between the two copies.
- Difference is in Effect Controls, Opacity, Blend Mode.
- Titles have no real motion blur of their own. Use the Transform effect with its own shutter angle, or bring the title in as a mogrt from After Effects.
- Whip: Offset or Transform on a nested clip with a high shutter angle; or build it once in After Effects and reuse it.

## DaVinci Resolve

- Clip on V1, title on V2, a copy of the clip on V3. On V3 use Magic Mask on the Color page and send it to an Alpha Output. Magic Mask needs Studio. In the free version track a window around the part of the person that crosses the letters.
- Look for Difference under Composite Mode in the Inspector. No page that was found shows it used for this effect, so test it first.
- For letter-by-letter moves use Text+ with a Follower modifier in Fusion.

## CapCut

- Duplicate the clip, use Remove background on the top copy, put the text between the two. If the text cannot sit between video layers, export the text part as a clip and add it as an overlay.
- "Negative text": export white text on black as a video, add it as an overlay and look for a blend mode that inverts. A 97 second tutorial for this look is in `sources.md`. The speech in it does not name the settings, so watch the screen.
- Moves: position and opacity keyframes, then the graph preset with a fast start and slow end. Add the motion blur effect to the clip.
- Honest limit: tracking a card to a palm, half a ring in front of the body and words on a ceiling take far longer here than in After Effects.

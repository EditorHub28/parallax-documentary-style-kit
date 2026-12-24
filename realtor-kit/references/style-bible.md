# Style bible: realtor walk and talk

Everything here was measured, unless it says "by eye". Source: 20 reels from the page @_k.elsie / TikTok @kelssie3, plus one reel by @sejcurates. Links are in `sources.md`. Frame counts are at 30 fps. Sizes are for a 1080 x 1920 frame.

There are two formats on that page. Do not mix them up. An earlier attempt at this style copied format B and looked nothing like the reference.

- Format A, agent led: one person talks and walks, 2 to 12 cuts in 30 to 60 s, type and cards live around the head and hands. This is the reference.
- Format B, listing tour: 28 to 56 cuts in 57 to 75 s, median shot 0.9 to 1.4 s, whip blur between rooms, words stuck to ceilings.

A listing reel can use A for the talking half and B for the house. That is what the test edit does.

## Numbers

| Reel | Length s | Cuts | Median shot s | Longest shot s | White-flash cuts | Blur cuts | Loudness LUFS | Tempo (estimate) |
|---|---|---|---|---|---|---|---|---|
| DYwset0R5kP (main reference) | 37.0 | 5 | 5.25 | 10.5 | 2 | 4 | -14.3 | 129 |
| Deg3CWyRy4C | 46.2 | 10 | 2.44 | 9.8 | 8 | 3 | -14.1 | 136 |
| DNiTQiExBW- | 15.0 | 0 | 15.0 | 15.0 | 0 | 0 | -14.1 | 99 |
| DdjFK5HxbGX (tour) | 68.0 | 46 | 1.10 | 5.6 | 19 | 10 | -14.1 | 108 |
| 7680171892296125727 | 44.0 | 8 | 4.83 | 9.8 | 4 | 2 | -16.1 | 112 |
| 7655321460763938078 | 39.9 | 7 | 5.15 | 6.6 | 6 | 4 | -14.4 | 136 |
| 7628569444062743839 (tour, 1.1 M views) | 57.2 | 31 | 1.10 | 6.2 | 10 | 17 | -17.3 | 129 |
| 7682019109357374750 (tour) | 74.8 | 56 | 0.87 | 5.6 | 20 | 14 | -19.7 | 96 |

In the agent-led reels 36 of 57 cuts (63 %) carry a white flash. "Blur cuts" are whips. A cut can be both.

## Type

- The hero word is white Helvetica Neue Bold with the blend mode Difference. That one setting makes the lilac-on-green and orange-on-blue letters: white minus green leaves is lilac. Checked on the word "LAST YEAR": predicted colour against measured colour differs by 11 of 255 on average. Do not pick a purple fill by hand.
- Fit against the word "Quarterly": TeX Gyre Heros Bold (a free Helvetica clone) at tracking -45 gives the same width to height ratio, 5.5.
- Size: the hero word is about 52 % of the frame width. Cap height is 4 to 5 % of the frame height. It is smaller than you would guess.
- Place: behind the head. The top of the head covers the lower third of the letters, never the middle of the word.
- Second voice: Helvetica Light or Light Italic at about half the size, plain white, set tight above the hero word and touching it.
- Third voice: a Didone italic for the emotional word ("Best Features."). Playfair Display Italic is the closest free match, tracking -35.
- On ceilings and walls: Light Italic line, then a Bold Italic line in capitals in pink RGB 252/150/238, in perspective, tracked to the ceiling.
- Captions: one word at a time, bold or regular, cap height about 2 % of the frame height, on the chest, soft shadow. The word appears within 0.1 s of the voice. When a hero word says it, there is no caption for that word.

## How things move

| Thing | In | Hold | Out |
|---|---|---|---|
| Hero word | letters start left to right, 0.7 frames apart; each drops 130 px and brakes over 15 frames; opacity over 10 | until the next idea | slides 260 px right and fades over 7 frames, accelerating |
| First caption after a pause | slides in from the left, 6 frames, blurred by its own speed | hard switch from word to word | hard |
| Photo card | first frame is solid white, falls back to the photo in 4 to 5 frames; scale 0.93 to 1 | tilt about 5 degrees, second card 6 frames later, white border | shrinks, 7 frames |
| Video card on the palm | pops from small with a 7 % overshoot, 10 frames | tracked to the hand | shrinks when the hand closes |
| Map card | scale 0.75 to 1 in 3 to 5 frames with a teal glow that dies in 16 | behind the head | shrinks |
| Photo ring | cards scale up one after another, 1.6 frames apart; fast half turn, then about 60 degrees per second | far half behind the body, near half in front | cards shrink one after another |
| Punch-in on the footage | 8 to 10 frames, slow, fast, slow | drift of 1 to 3 % per second | same |

One rule covers all of it: arrive fast and brake long, leave slow and accelerate. A published breakdown of this caption style describes the same curve (see `sources.md`, Vlad Sateev).

Motion blur is on for everything that moves. The engine renders it for real by averaging the picture along its path with a 250 degree shutter.

## Cuts

This is what the reference page does. For scenes that flow into each other use `connected.md` instead.

- Whip: the old shot leaves over 3 to 5 frames, the new one brakes over 4 to 9. Empty edges are filled with a mirrored copy of the picture. That is visible in the reference as well.
- Flash: the first frame of the new shot is 60 to 90 % white and falls back over 4 frames.
- Punch: same take, new crop. Use it to re-start attention without leaving the person.
- Never two whips in the same direction in a row.

## Picture

- Background blurred for depth, strongest at the horizon, none at the feet. Contrast up a little, greens towards emerald, skin warm.
- Keep the grade light on shots that show the property. It must still look like the house a buyer will walk into.

## Sound, from the spectrogram of the main reference

- First 6 s: voice and effects only, almost no music. Then a riser of about 1.1 s ends exactly on the first cut, a low drop follows, and the music comes in underneath.
- A low hit under the first hero word. A pop when the card lands on the hand. Two shutter clicks when the photo cards appear.
- Loudness between -12 and -24 LUFS across the page. Deliver at -14 with a true peak under -1 dBTP.
- Seven of the 20 songs could be identified. They are in `sources.md`.

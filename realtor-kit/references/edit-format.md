# edit.json, the format

One file describes the whole edit. `engine/draft.py` writes a first version, then you change it by hand or ask Claude to.

## Time

Every time can be seconds from the start of the edit, or a word from the speech. Words keep working when you change the voice cut.

`"privacy"` when the word starts. `"privacy#2"` the second time it is said. `"area.end"` when it ends. `"five-4f"` four frames earlier. `"drop"` the music drop. `"drop+3b"` three beats later. `"end"` end of the speech.

## Top level

| Key | Meaning |
|---|---|
| `voice` | list of `[from, to]` in source seconds that are kept, in order |
| `voice_file` | a separate clean recording, if you have one, in sync with the clip |
| `voice_end` | fade the voice out here, for a clip that already has music under the end |
| `music` | `f` file, `song_drop` second of the drop inside the song, `drop` second in the edit where it lands, `bpm`, `in` when music starts, `gain` dB after the drop, `pre_gain` extra dB before it, `duck` dB under the voice, `fade_in`, `fade_out` |
| `sfx` | extra sounds: `{"k":"riser","at":"drop","gain":0}`. Titles, cards, card moves and links make their own |
| `music.sfx_duck` | dB that the effects step back while somebody speaks, 3 is a good start |
| `grade` | `contrast`, `sat`, `lift`, `green_shift` (degrees towards emerald), `green_sat`, `green_dark`. Leave the last two at 0 on a listing |
| `captions` | `size`, `font`, `chars` (longest group), `lower`, `skip` (words that get no caption, `"with#2"` is the second one: use it when a camera move carries a face past the caption) |
| `planes` | flat things in the room to stick text on, see below |
| `vars` | `{"accent":"#fc96ee"}`, use as `"$accent"` |
| `end`, `fade_out`, `grain`, `shutter` | length, fade in s, 0.012, 0.7 of a frame |

## Shots

`{"id","at", "sync":true}` keeps lips and voice together. B-roll uses `"from": <source frame>` and `"speed"`, a number or a ramp `[[0,1.8],[0.3,0.8]]` (seconds in the shot, speed).

- `link`: joins this shot to the one before it with one camera move. Kinds and keys are in `connected.md`. Use it instead of `trans`.
- `map`: the shot is a map card at full size, see `connected.md`.
- `trans`: cut, whip_up, whip_down, whip_left, whip_right, zoom, zoom_out, spin, defocus.
- `flash`: `true`, `"soft"` for bright rooms, or your own list of strengths per frame.
- `bokeh`: background blur in pixels, only in shots with a person.
- `behind`: `"trees"` lets letters disappear behind a treeline against a bright sky. `sky` 0 to 1 is how bright counts as sky.
- `cam`: keys `[time, zoom, dx, dy, turn, curve]`. Numbers count from the start of the shot, words from the speech. Curves: lin, io, io5, in3, out3, out4, back. Zoom is around `focus`: the head, or `[x, y]`.
- `color`: a plain background for an end card.

## Layers

Common keys: `at`, `out`, `anchor` (head, chest, hand_l, hand_r, screen, frame, `plane:<name>`), `pos` [x, y] from the anchor in a 1080 x 1920 frame, `side` (`back` is behind the person, `front` is before), `rot`, `says` (words that need no caption because this layer shows them).

```json
{"type":"text","at":"privacy-4f","out":"want-2f","anchor":"head","says":["privacy"],
 "lines":[{"t":"more","font":"light","size":92,"dx":-205,"dy":-118},
          {"t":"privacy","font":"bold","w":600,"dy":22,"blend":"diff","delay":7}]}
```

Per line: `font` (bold, regular, italic, bolditalic, light, lightitalic, serif, or a file), `size` or `w` (fit to this width), `dx`, `dy`, `blend` (normal, diff), `color`, `track`, `delay` in frames. Per layer: `in` (drop, rise, slide, pop, blur, cut), `out_fx` (slide, fade, up, hold, cut), `stagger` frames per letter, `arc`.

```json
{"type":"card","at":"kitchen","out":"backyard-6f","anchor":"hand_l","side":"front","pos":[-10,-215],
 "tex":{"video":[530,1.0]},"size":[190,320],"radius":26,"border":7,"in":"pop"}
```

`tex` is `{"frame":n}`, `{"video":[from,speed]}`, `{"file":"photo.jpg"}` or `{"map":{...}}` with a picture from `engine/mapcard.py`. `in`: expose (white flash), pop, grow, rise. `out_fx`: shrink, fade, fly, cut. Also `glow`, `crop` [x, y], `float`, `shadow`, `rx`, `ry`, and `moves` to carry the card to another place.

For all layers: `shot` (id of the shot it belongs to, whatever its start time), `over` (stays on top while scenes change), `sfx` (`false`, or the name of a kind), `sfx_at`.

```json
{"type":"carousel","at":"backyard-3f","out":"and#2","anchor":"chest","pos":[0,110],
 "frames":[805,885,845,505,215,865,160,910],"radius":390,"card":[190,255],"spin":62,"pitch":7}
{"type":"pill","at":"drop+26b","out":"end","anchor":"screen","pos":[540,1215],"text":"Send me a message","fill":"#2b373b","ink":"#ffffff","pulse":0.93}
```

## Text on a ceiling or a lawn

```json
"planes":{"kitchen":{"frame":545,"quad":[[110,110],[610,110],[540,330],[175,330]],"canvas":[820,330],"track":[[0,250,720,900]]}}
```

`quad` is four corners in source pixels on that frame: top left, top right, bottom right, bottom left. `canvas` is the size of the flat sheet you write on. `track` is where the engine looks for texture, because a white ceiling has none. Add `"model":"similarity"` for drone shots. Then use `"anchor":"plane:kitchen"`.

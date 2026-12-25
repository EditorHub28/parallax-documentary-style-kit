# Story film

A true story about a person, a place or a company, told in 45 to 90 seconds as one take. Use it for biographies, history, testimonies, founder stories and channel content. For selling a product, use the ad structure in `principles.md` with the same camera.

Start from `templates/story.py`. It runs with drawn stand-ins, so the path, the timing and the light can be judged before a single picture has been found. The helpers are in `engine/story.py`.

The numbers come from one 55.6 s film made with this kit. They describe what was done, not a law.

## 1. Pick the story

Three things must be there. Without all three, take another story.

- A contradiction that fits in one sentence: what he is known for, and what he also did.
- Paper: a page, a map, a letter, a portrait, a signature. Something real that the camera can go to.
- An ending in the person's own words.

Then check every date, number and quote against a source before writing. Write the source next to each one. A quote needs the page it comes from; a quote site is not a source. If the person is alive, or it is somebody's own testimony, every line comes from them. Never fill a gap with a guess.

## 2. Shape

| Part | Share | Job | Example of what the picture does |
|---|---|---|---|
| Hook | 0 to 8 % | the contradiction, whole, inside 4 s | face and the famous words, then the second fact in red |
| The event | 8 to 26 % | the moment that should have changed him | storm, one word per blow, then light on the turn word |
| The relapse | 26 to 40 % | what the viewer did not expect | the expected word is struck out |
| The change | 40 to 54 % | who he became | the page, its words light up with the voice |
| Silence | 54 to 62 % | what he still hid | no music, the light falls, the years run |
| The proof | 62 to 74 % | he says it himself | the document, the exact line |
| The end | 74 to 100 % | his last words, and his name | everything around him fades, the signature writes itself |

About 125 words of voice for 55 s, with real pauses. The pauses are where the picture does the work.

## 3. Pictures

    python3 engine/archives.py find "ship storm" --sheet found.jpg
    python3 engine/archives.py books "olney hymns" --before 1830
    python3 engine/archives.py pages BOOK_ID --from 60 --to 90 --sheet pages.jpg
    python3 engine/archives.py page BOOK_ID 78 page.jpg
    python3 engine/archives.py texture weathered_planks wall.jpg

- Use the real page and the real signature. Straighten the scan first, or the lit words sit beside the print.
- A print that shows something like it (another ship, another man) is an illustration. Say so in the credits. Never caption it as the real one.
- Pictures of people in pain: one, large, still, with room around it. No shaking, no blood red flash, no sound effect on the face.
- Engravings and paintings sit well together after one colour range: tint each one to the same dark, middle and light tone.

## 4. Places and light

Four to seven places on one path, 1200 to 2000 apart. `lit_wall` and `lit_floor` paint the light in, so every place has its own: cold for the storm, amber for candles, almost none for the secret. `wooden_post` hides the seam between two walls and passes the lens on the way.

The light is the story: it opens on the turn, falls on the lie, comes back for the confession. Two limits:

- Do not let the picture under about 45 % brightness. `qa.py` fails a frame when more than 55 % of it is nearly black, and a pan between two dark places gets there first. Let the glow of the next place reach into the dark one.
- A glow needs a visible source. Put it where the candles are.

## 5. Things that happen at a stop

| Helper | What it does | Trap |
|---|---|---|
| `light_words`, `lit_words` | the printed words light up as they are said | darken the page to about 60 % first, and hang it straight |
| `years` | counts the years | leave it alone on the screen, no caption |
| `strike`, `played` | crosses a word out | the word must stand alone for about 1 s before that |
| `stamp_ink`, `stamp_on`, `turn_page` | the stamp is printed into the page, and turns with it | a stamp as its own layer stays behind when the page turns |
| `route`, `traveller` | the voyage is drawn, a ship sails it | start the line outside the map |
| `forget` | pictures blur, rise and are gone | one at a time, 0.25 s apart |
| `reveal`, `played` | a signature writes itself | light ink on a dark coat, and `before(layer, -1395)`, or the dark frame swallows it |
| `flash`, `bolt`, `rain`, `bob` | storm | two or three flashes in a scene, each on a word |
| `before` | puts a person cut off at the waist in front of the floor | without it the floor covers the lower half |

## 6. Voice, music and sound

- Get word times from the finished voice file with `words.py`, also when the voice service gives its own. Its times were 0.1 to 0.2 s late inside phrases, enough to make every hit feel loose. Check ten words by ear or on the waveform.
- Choose the music by where it arrives. Move the track so that its loudest entry lands on the turn word, and its last high note on the last big word.
- One true silence. In this film 2.9 s without music and effects, on the worst sentence. It only works once.
- 46 effects a minute, never more than 4 in one second. The storm and the creaking wood are beds, not effects.
- If the voice is generated, tell the person who posts it. Platforms can ask for a label.

## 7. Before it goes out

Run `qa.py` on the finished film. It now also fails:

- type on top of type, down to a tenth of a second. This is how a caption was found on a title that was still fading out;
- a big word that is never completely inside the frame.

Then fix only the seconds that are wrong:

    python3 engine/patch.py scene.py silent.mp4 final.mp4 --audio stems/master.wav --redo 21.2-22.0 34.2-36.8

It renders those pieces, puts them in, adds the sound, encodes, and compares the picture at every seam. JUMP means that the change reaches outside the piece: start it earlier or end it later.

What it cannot tell you is whether the film moves anyone. Look at 24 frames at full size, then at a strip of every big camera move, then watch it once with sound as somebody who has never heard of the man.

## 8. What goes with the film

A caption that ends on a question, the music credit in the exact words of its licence, the list of pictures with their collections, and one line that says which pictures are illustrations.

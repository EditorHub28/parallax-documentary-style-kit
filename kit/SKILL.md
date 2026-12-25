---
name: parallax-documentary
description: Makes 2.5D parallax documentary videos, story films and ads (cutout layers in real 3D space, one smooth camera path, giant type behind subjects, old pages whose words light up with the voice, soft sound locked to picture). Use when someone asks for a parallax documentary, MagnatesMedia style, "3D photo" or archive-photo ad, a biography, history or testimony video, or gives a script to turn into that style.
---

# Parallax documentary kit

A script goes in, a finished 1080x1920 (or any size) video comes out, with separate voice, SFX and music stems. The renderer is plain Python, so there is no After Effects or Remotion licence to buy.

## Three ways to build it

- **One take (default).** One long set, one camera path, no visible cut. Start from `templates/onetake.py`, read `references/one-take.md`. Use it for ads and anything under about 90 s.
- **Story film.** The same one take, for a true story about a person: several places with their own light, real pages and signatures, a silence, an ending in the person's own words. Start from `templates/story.py` (it runs without any pictures), read `references/story-film.md`.
- **Scenes with connected cuts.** Start from `templates/scene.py`. Use it when the story jumps between places that cannot stand in one set.

Smooth does not mean slow. The words and the hits keep their pace; only the camera stops jerking.

## Order of work

1. Read the script. Mark the hook, the turn, the proof and the ask. Check every fact and every health or money claim before anything is drawn. Read `references/principles.md`.
2. Record or generate the voice FIRST. Run `engine/words.py voice.mp3 words.json`. All picture timing comes from this file, never the other way round.
3. Plan the CAMERA PATH before any picture: a list of stops, what is said at each, and how the camera gets from one to the next. One big move every 3 to 4 s, 1.4 to 1.9 s long. Then one line per stop: what the viewer sees, which word triggers it, what sound lands on it, and which object pulls the camera to the next stop. If nothing pulls it, change the stop now.
4. Collect pictures: real archive prints and photos first (`engine/archives.py`, `references/sources.md`), generated images only for what cannot be found. One prompt suffix for the whole job so light and lens match.
5. Cut out with `engine/cutout.py`. Run one model job at a time: three at once ran out of memory on 15 GB.
6. If a person is cut out of a photo, fill the hole behind them with `planes.inpaint` before using that photo as the background. Skip this and the viewer sees the person twice.
7. Write the scene file with the helpers in `engine/onetake.py` and `engine/dsl.py`. Compose each stop in screen pixels as seen from that stop (`cam=from_cam(stop)`).
8. Preview stills at quarter size (`--scale .25 --stills ...`, about 13 s for 32 frames). For every cut take 12 frames from 0.33 s before to 0.5 s after. Fix everything here. It must say "uncovered: none" and "cuts without a connection: none".
9. Look at 6 to 8 frames at full size. Edges, faces, hands and small text only show their faults there.
10. Render the whole film once at `--scale .4` and run step 12 on it. Only then render full size, in the background. Write the sound while it runs with `engine/cues.py`, then `engine/mix.py mix.json stems/`.
11. `engine/voicecheck.py stems words.json`: voice at least 10 dB over music in the speech band, and the transcription must match the script.
12. `engine/qa.py final.mp4 sheet.jpg --scene scene.py --mix mix.json --sfx stems/sfx.wav`. It ends in PASS or FAIL. A jolting picture, too many or too hard sound effects, black on screen, a caption nobody can read and a cut with no connection are all FAIL; none of them may be explained away. Type on top of type and a big word that never fits the frame are FAIL too. Fix single seconds with `engine/patch.py`; do not render the whole film again. Then watch it as the viewer, the owner, the senior editor and the strategist (checklist in `references/principles.md`).

## Rules that decide whether it looks expensive

- Every layer has its own Z. Scaling flat layers at different speeds is the cheap version and reads as a slideshow.
- Nearest layer is dark and out of focus. Subject is sharp. Type sits BEHIND the subject and in front of the background.
- The camera is never at rest and never jolts. Every big move takes 1.4 to 1.9 s, spends about 0.7 s speeding up, and the next one starts before it has stopped. Between moves it drifts.
- Motion blur does not repair a jerky move. If it feels rough, the move is too short or two moves do not overlap. Run `engine/smooth.py` and look at the jerk number.
- Never cut a camera move in half: the speed just before and just after a cut must be the same.
- Few sounds, soft starts. Every whoosh swells with the camera and is loudest where the camera is fastest. Hard hits are for 3 to 5 words in the whole film.
- Every cut is connected: an object, a move or a place from scene A is still there in scene B. Pick the link in this order: same object (`dive`, `match`), object that travels (`carry`), same place (`join`), same direction (`truck`). See "Connected cuts" in the style bible.
- No black between scenes. A dark object crossing the lens is 3 to 6 black frames on a phone and reads as an error.
- Light has a visible source and follows the story. Never under about 45 % brightness.
- Facts first. Every date, number and quote has a source before it is drawn. A picture that only shows something similar is called an illustration in the credits.
- One idea on screen at a time. If a giant word says it, the caption for that word is off.
- Sound peaks land on the frame of impact, not near it.
- Real product photo only. Never let an image model redraw the label.

## Commands

    python3 engine/words.py voice.mp3 words.json
    python3 engine/cutout.py in.png out.png --crop
    python3 engine/render.py scene.py sheet.jpg --scale .25 --cols 8 --stills 0,0.5,1.2
    python3 engine/render.py scene.py silent.mp4 --crf 16
    python3 engine/wake.py scene.py hook 2.6 1.6 print --into paint     # live shot becomes a picture (or live, or ink)
    python3 engine/archives.py find "ship storm" --sheet found.jpg       # old pictures with their rights, five collections at once
    python3 engine/mix.py mix.json stems/
    python3 engine/smooth.py silent.mp4
    python3 engine/voicecheck.py stems words.json
    python3 engine/qa.py final.mp4 sheet.jpg --scene scene.py --mix mix.json --sfx stems/sfx.wav
    python3 engine/patch.py scene.py silent.mp4 final.mp4 --audio stems/master.wav --redo 21.2-22.0   # new seconds only, sound, encode, seam check
    python3 engine/export_ae.py scene.py out_folder/

Needs: Python 3.10+, ffmpeg, and `pip install -r requirements.txt`. Models download on first use.

## More

- `references/one-take.md`: how to plan the path, build the set, hand one picture over to the next, and place the sound.
- `references/story-film.md`: picking a true story, its shape, light, old paper, silence, and what to check.
- `references/style-bible.md`: measured numbers from the reference reels, layer recipes, eases, type, grade.
- `references/principles.md`: hook, sound, type, camera, cutting, ads, realism, and the final review.
- `references/editors.md`: the same look by hand in After Effects, Premiere Pro, DaVinci Resolve and CapCut.
- `references/sources.md`: where pictures, sound and music come from, licences, and what was taken from each repo.

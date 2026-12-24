---
name: parallax-documentary
description: Makes 2.5D parallax documentary videos and ads (cutout layers in real 3D space, moving camera, giant type behind subjects, connected cuts, sound locked to picture). Use when someone asks for a parallax documentary, MagnatesMedia style, "3D photo" or archive-photo ad, or gives a script to turn into that style.
---

# Parallax documentary kit

A script goes in, a finished 1080x1920 (or any size) video comes out, with separate voice, SFX and music stems. The renderer is plain Python, so there is no After Effects or Remotion licence to buy.

## Order of work

1. Read the script. Mark the hook, the turn, the proof and the ask. Check every fact and every health or money claim before anything is drawn. Read `references/principles.md`.
2. Record or generate the voice FIRST. Run `engine/words.py voice.mp3 words.json`. All picture timing comes from this file, never the other way round.
3. Write one line per scene: what the viewer sees, what moves, which word triggers it, what sound lands on it, and WHICH OBJECT carries it into the next scene. If nothing links two scenes, change one of them now. If two scenes in a row have the same camera move, change one.
4. Collect pictures: real archive prints and photos first (`references/sources.md`), generated images only for what cannot be found. One prompt suffix for the whole job so light and lens match.
5. Cut out with `engine/cutout.py`. Run one model job at a time: three at once ran out of memory on 15 GB.
6. If a person is cut out of a photo, fill the hole behind them with `planes.inpaint` before using that photo as the background. Skip this and the viewer sees the person twice.
7. Write `scene.py` with the helpers in `engine/dsl.py`. Compose at the rest camera in screen pixels.
8. Preview stills at quarter size (`--scale .25 --stills ...`, about 13 s for 32 frames). For every cut take 12 frames from 0.33 s before to 0.5 s after. Fix everything here. It must say "uncovered: none" and "cuts without a connection: none".
9. Look at 6 to 8 frames at full size. Edges, faces, hands and small text only show their faults there.
10. Render the whole film once at `--scale .4` and run step 12 on it. Only then render full size, in the background. Write the mix while it runs: `engine/mix.py mix.json stems/`.
11. `engine/voicecheck.py stems words.json`: voice at least 10 dB over music in the speech band, and the transcription must match the script.
12. `engine/qa.py final.mp4 sheet.jpg --scene scene.py`. It ends in PASS or FAIL. Black on screen, a caption nobody can read and a cut with no connection are all FAIL; none of them may be explained away. Then watch it as the viewer, the owner, the senior editor and the strategist (checklist in `references/principles.md`).

## Rules that decide whether it looks expensive

- Every layer has its own Z. Scaling flat layers at different speeds is the cheap version and reads as a slideshow.
- Nearest layer is dark and out of focus. Subject is sharp. Type sits BEHIND the subject and in front of the background.
- The camera is never at rest and never at constant speed. Fast move, then a slow drift of 3 to 6 % of frame width per second.
- Check three frames after every cut. If the picture is already still, the braking half of the move is missing and the cut will feel jerky even with motion blur on.
- Every cut is connected: an object, a move or a place from scene A is still there in scene B. Pick the link in this order: same object (`dive`, `match`), object that travels (`carry`), same place (`join`), same direction (`truck`). See "Connected cuts" in the style bible.
- No black between scenes. A dark object crossing the lens is 3 to 6 black frames on a phone and reads as an error.
- One idea on screen at a time. If a giant word says it, the caption for that word is off.
- Sound peaks land on the frame of impact, not near it.
- Real product photo only. Never let an image model redraw the label.

## Commands

    python3 engine/words.py voice.mp3 words.json
    python3 engine/cutout.py in.png out.png --crop
    python3 engine/render.py scene.py sheet.jpg --scale .25 --cols 8 --stills 0,0.5,1.2
    python3 engine/render.py scene.py silent.mp4 --crf 16
    python3 engine/mix.py mix.json stems/
    python3 engine/voicecheck.py stems words.json
    python3 engine/qa.py final.mp4 sheet.jpg --scene scene.py
    python3 engine/export_ae.py scene.py out_folder/

Needs: Python 3.10+, ffmpeg, and `pip install -r requirements.txt`. Models download on first use.

## More

- `references/style-bible.md`: measured numbers from the reference reels, layer recipes, eases, type, grade.
- `references/principles.md`: hook, sound, type, camera, cutting, ads, realism, and the final review.
- `references/editors.md`: the same look by hand in After Effects, Premiere Pro, DaVinci Resolve and CapCut.
- `references/sources.md`: where pictures, sound and music come from, licences, and what was taken from each repo.

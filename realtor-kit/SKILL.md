---
name: realtor-walk-and-talk
description: Edits a real clip of a real estate agent who talks to the camera into the viral "realtor walk and talk" style (Helvetica in Difference blend behind the head, cards on the palm, photo ring around the body, words on ceilings, whips, flash cuts, one-word captions, sound on the frame). Use when someone has talking footage of an agent, a listing or a business owner and wants a reel in the style of @_k.elsie or @sejcurates. For archive photos without a person on camera use kit/ (parallax documentary) instead.
---

# Realtor walk and talk kit

One clip goes in, a finished 1080 x 1920 reel comes out. Plain Python and ffmpeg, no After Effects needed. If you edit by hand, `references/editors.md` has the same recipe for After Effects, Premiere Pro, Resolve and CapCut.

It needs real footage of a person. Still photos cannot give this look: the type leans on the head, the cards sit on the hand.

## Setup

    pip install -r requirements.txt              # ffmpeg must be installed too
    apt-get install -y libegl1 libgles2          # Linux only, for the hand tracker

## Order of work

1. Watch the clip. Write one line per beat: words, gesture, what appears, sound, what carries over the cut. Read `references/principles.md` and `references/style-bible.md` first.
2. `python3 engine/prep.py clip.mp4 projects/job` finds the cuts, cuts the person out, follows head and hands, writes down every word with its time. About 7 minutes for 13 s of person on 4 CPU cores, most of it for the cut-out. Look at `sheet0.jpg` and read `words.json` for wrong names. Correct them there.
3. `python3 engine/draft.py projects/job` writes a first `edit.json` and prints when the hands are up. That is where a card or a number belongs.
4. Make it good. The draft has type, captions, crops and beat cuts. It has no cards, no ring, no map, no ceiling words and no story sense. Add them with `references/edit-format.md`.
5. Preview, never render blind: `python3 engine/render.py projects/job sheet.jpg --scale .25 --every .5`, then `--cuts` for ten frames around every cut, then `--stills 3.8,9.07` at full size for hair, hands and small type.
6. Sound. Put your own files in the project and name them in `sounds.json` (start from `templates/sounds.json`). Set `music` in `edit.json`, then `python3 engine/sound.py projects/job`.
7. `python3 engine/check.py projects/job`. Fix every FAULT. Read every "look at".
8. `python3 engine/render.py projects/job silent.mp4` (about 4 minutes for 30 s), then

       ffmpeg -i silent.mp4 -i projects/job/audio/master.wav -c:v libx264 -crf 17 -preset slow -pix_fmt yuv420p -c:a aac -b:a 256k -movflags +faststart final.mp4
       python3 engine/check.py projects/job final.mp4

9. Watch it as the viewer, the owner, the senior editor and the strategist. The questions are at the end of `references/principles.md`.

A street map for a map card: `python3 engine/mapcard.py projects/job/map.png lat0 lon0 lat1 lon1`.

## Rules that decide whether it looks like the reference

- Hero word in white with `"blend":"diff"`, about 52 to 60 % of the frame width, behind the head, touching the hair. Never fill it with purple.
- Difference cannot be read on mid grey. `check.py` reports it. Move the word or use normal white.
- Every title starts 3 to 5 frames before its word. Every effect has its peak on the frame.
- Let the hand decide where the card goes.
- Photos in the cards come from the same house.
- Hold the music back until the first cut. Drop it on the first room.
- Two whips in the same direction in a row look like a preset. So does a flash on every cut.

## Asking for footage

Vertical, 4K or 1080p, 30 or 60 fps, the original file and not a download from Instagram. Head in the upper half with a hand's width of air above it. Whole body or down to the knees. A background with some distance. Clip-on microphone. Speak with the hands: show the number, hold the palm open for two seconds, spread both hands once. Stand still for one second at the start and at the end. Ten steady shots of the house, 3 s each.

## What does not work well yet

- One person per shot. Two people become one cut-out or one is lost.
- `draft.py` picks words by length and position. It does not understand the story, so its hero words are often the wrong ones.
- Loose hair on a busy background keeps a thin edge at 720p. More resolution helps more than any setting.
- Hands that move fast blur, and the card lags by a frame or two.
- White ceilings need a wall in the `track` rectangle to hold on to.
- Tested on Linux with two clips: one real listing reel at 720p, finished from start to end, and 8 s of a generated presenter at 1080p, draft and stills only. Windows and Mac were not tested.

## Do not

Put client files, licensed sound or downloaded reels in this repository: `projects/` is ignored by git for that reason. Do not change the face, body or voice of the agent. Do not show rooms from another house.

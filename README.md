# parallax-documentary-style-kit

Makes 2.5D parallax documentary videos and ads from a script: cutout layers in real 3D space, one smooth camera path through one long set, depth of field and motion blur, giant type behind the subject, live shots that turn into pictures and back, and soft sound locked to the picture.

The renderer is plain Python. It needs no After Effects or Remotion licence. An exporter also writes an After Effects script; it has been tested on a mock only, not in a real copy of After Effects.

## Start

    pip install -r kit/requirements.txt      # ffmpeg must be installed too
    mkdir -p projects/my-video/tex && cp kit/templates/scene.py kit/templates/mix.json projects/my-video/
    cd projects/my-video                     # add your pictures to tex/ as plate, subject, front, plate2, object, plate3, product (.png)
    export PARALLAX_ENGINE=../../kit/engine
    python3 ../../kit/engine/render.py scene.py sheet.jpg --scale .25 --stills 0,1.5,3.1,4.3,8
    python3 ../../kit/engine/render.py scene.py silent.mp4

One take, no visible cut (pictures: plate, subject, front, wall, table, object, product):

    cp kit/templates/onetake.py projects/my-video/ && cd projects/my-video
    export PARALLAX_ENGINE=../../kit/engine
    python3 onetake.py prep
    python3 ../../kit/engine/wake.py onetake.py hook 2.6 1.6 print --into paint
    python3 ../../kit/engine/render.py onetake.py silent.mp4

A story film (biography, history, testimony). It draws stand-ins for missing pictures, so it runs at once:

    cp kit/templates/story.py projects/my-video/ && cd projects/my-video
    export PARALLAX_ENGINE=../../kit/engine
    python3 story.py prep
    python3 ../../kit/engine/wake.py story.py hook 2.8 1.5 print --into paint
    python3 ../../kit/engine/render.py story.py silent.mp4 --scale .4

## What is where

- `kit/SKILL.md`: the full order of work and the rules. Claude can load it as a skill.
- `kit/engine/`: renderer, scene helpers, one-take path and set (`onetake.py`), story beats and light (`story.py`), search for old pictures (`archives.py`), shot-to-picture hand-over (`wake.py`), cutouts, soft sound cues (`cues.py`), mixer, voice check, smoothness meter, quality check, re-rendering single seconds (`patch.py`), After Effects export.
- `kit/references/`: the one-take method, the story film, measured style numbers, editing principles, recipes for After Effects, Premiere Pro, DaVinci Resolve and CapCut, sources and licences.
- `kit/templates/`: starter story film, starter one-take film, starter with connected cuts, starter mix.
- `kit/fonts/`: open fonts, licences in `kit/fonts/LICENSES.md`.
- `research/`: the scripts used to measure the reference reels.
- `projects/`: your own videos. Ignored by git, because client files and licensed sound do not belong in a public repository.

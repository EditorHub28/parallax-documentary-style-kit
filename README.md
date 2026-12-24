# parallax-documentary-style-kit

Two kits in one repository. Pick by what you have in your hands:

- `kit/`: photos and a script, nobody on camera. Makes a 2.5D parallax documentary. The rest of this page is about it.
- `realtor-kit/`: a clip of an agent or business owner who talks to the camera. Makes the "realtor walk and talk" reel: Helvetica in Difference blend behind the head, cards on the palm, photo ring around the body, words on ceilings, scenes joined by one flying camera, layered sound on the frame. Start with `realtor-kit/SKILL.md`; ready designs, links and the sound catalogue are in `realtor-kit/library/`.

## kit/, the parallax documentary

Makes 2.5D parallax documentary videos and ads from a script: cutout layers in real 3D space, a moving camera with depth of field and motion blur, giant type behind the subject, cuts that are linked by an object or a move, and sound locked to the picture.

The renderer is plain Python. It needs no After Effects or Remotion licence. An exporter also writes an After Effects script; it has been tested on a mock only, not in a real copy of After Effects.

## Start

    pip install -r kit/requirements.txt      # ffmpeg must be installed too
    mkdir -p projects/my-video/tex && cp kit/templates/scene.py kit/templates/mix.json projects/my-video/
    cd projects/my-video                     # add your pictures to tex/ as plate, subject, front, plate2, object, plate3, product (.png)
    export PARALLAX_ENGINE=../../kit/engine
    python3 ../../kit/engine/render.py scene.py sheet.jpg --scale .25 --stills 0,1.5,3.1,4.3,8
    python3 ../../kit/engine/render.py scene.py silent.mp4

## What is where

- `kit/SKILL.md`: the full order of work and the rules. Claude can load it as a skill.
- `kit/engine/`: renderer, scene helpers, cutouts, mixer, voice check, quality check, After Effects export.
- `kit/references/`: measured style numbers, editing principles, recipes for After Effects, Premiere Pro, DaVinci Resolve and CapCut, sources and licences.
- `kit/templates/`: starter scene and starter mix.
- `kit/fonts/`: open fonts, licences in `kit/fonts/LICENSES.md`.
- `realtor-kit/`: the second kit, with its own engine, references, templates and fonts. It uses the mixer from `kit/engine/`.
- `research/`: the scripts used to measure the reference reels.
- `projects/`: your own videos. Ignored by git, because client files and licensed sound do not belong in a public repository.

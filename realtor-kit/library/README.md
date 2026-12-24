# Library: designs, sounds and references

What was gathered for this style, sorted so that you or Claude can pick from it.

| File | What it is |
|---|---|
| `presets.json` | 10 ready layers (hero word, number, serif line, place in the sky, word on a ceiling, card on the palm, photo ring, map card, button, word that stays) and 12 ready links between scenes. Copy a block into `edit.json` |
| `designs/parts.jpg` | what 9 of the layers look like. The map card needs your own map |
| `designs/links.jpg` | 7 of the links, frame by frame. `mapcard` and `iris` need a map |
| `sfx.json` | 67 sounds with the second where each one peaks, how much a phone can play of it, and which ones were marked as best for real estate; plus 13 room and air sounds with their Epidemic Sound ids |
| `../templates/sounds.json` | the sounds put together: which layers play on which movement, at what level |
| `../references/sources.md` | the reels that were watched, with links and what to copy from each |

The design sheets are drawn by the real engine on simple drawings. `python3 library/make_sheets.py` draws them again after you change the engine.

## Where the real sound files are

Not here. This repository is public, the packs came without a licence text, and Epidemic Sound does not allow passing its files on. They are in a private archive, `realtor-library.zip`, together with frame sheets of the reference reels. To use it:

1. Unpack it, and copy its `sfx` folder into `projects/<job>/`.
2. Copy `templates/sounds.json` into `projects/<job>/`.
3. Download the 13 `foley` sounds again for each new video (Epidemic Sound counts one download per video) and save them under the names in `sfx.json`. `engine/sound.py` leaves out what is missing and tells you.

If the repository is made private, the `sfx` folder can live here and step 1 falls away.

## Adding your own

Put the file in the right group, run `python3 engine/peaks.py <folder>`, and write the peak into `sounds.json`. Groups: camera, impact, riser, granular-move, button-pop, text, count-list, mixes, foley.

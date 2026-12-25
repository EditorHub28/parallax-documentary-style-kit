# Sources and licences

## Pictures

| Source | Use | Rights |
|---|---|---|
| Wellcome Collection | prints, medicine, ships, portraits | the search returns the licence of each file; ask for public domain, CC0 or CC BY |
| Art Institute of Chicago, Cleveland Museum of Art | paintings, drawings | search limited to public domain and CC0 works |
| Internet Archive | scanned books, page by page | the book must be old enough; look at the item page |
| Wikimedia Commons | everything | check each file; many are public domain or CC BY |
| Library of Congress, NASA, US National Archives | photos, maps | most US government work is public domain; check the file |
| Poly Haven | wall, floor and wood textures, pictures of props (barrel, chest, candle holder) | CC0 |
| The brand's own site and drive | product, logo | supplied by the client |
| Pinterest | mood and layout only | Pinterest does not grant rights. Find the original and use that |

`engine/archives.py` searches Wellcome, Chicago, Cleveland, the Library of Congress and Commons at once and prints the rights line of every hit. When a collection does not answer it says so and goes on; the Library of Congress is slow and Commons limits how often you may ask.

## Sound

Impacts, whooshes and foley: Epidemic Sound through Higgsfield. One download covers one video, so download again for the next one.
Music: Kevin MacLeod, incompetech.com, CC BY 4.0. The credit line must go in the post caption.
Sounds or music ripped from TikTok or Instagram: fine for study, not for paid ads. The usual result is a muted ad or a strike, and it lands on the account that runs the ad.

## Code and models

| Item | Licence | Used for |
|---|---|---|
| BiRefNet lite | MIT | cutouts |
| LaMa | Apache 2.0 | filling the hole behind a cutout |
| Depth Anything V2 small | Apache 2.0 | splitting one photo into planes |
| faster-whisper | MIT | word timing |
| Remotion | paid for companies above 3 people | not used |
| DepthFlow | AGPL-3.0 | not used |

## Repos read (all MIT). Ideas taken, no code copied

- github.com/9amx/claude-remotion-skill
- github.com/ArtimindStudio/claude-style-motion-skill
- github.com/GerardKampos/remotion-motion
- github.com/Sami-Fd/documentaire-motion-design
- github.com/generalizingai/claude-animated-documentary-skill
- github.com/mylxsw/cinematic-video-skill

Rules adopted from them: one text element at a time in the hook, no hold over 3.5 s, re-hook at 25, 50 and 75 %, stillness after a fast move, captions checked against the script, -14 LUFS.

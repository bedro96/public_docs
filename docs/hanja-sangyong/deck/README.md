# 상용 한자 박살내기 — deck builder

Portrait 5.625 × 10 in Korean phone deck, built with pptxgenjs from `data/`.

```bash
cd docs/hanja-sangyong/deck
npm install                      # once; node_modules is git-ignored
node build.js                    # -> ../상용한자_박살내기_KO_v1.pptx
node build.js --bundles B.json --content-dir DIR --base chars_base.json --out OUT.pptx
./render.sh OUT.pptx [outdir] [dpi=60] [first-last]   # pptx -> pdf -> jpgs in a scratch folder
```

Flags: `--images DIR` (default `../images`), `--allow-missing` (build bundles that have no content yet),
`--only-desks pol,eco` (subset), `--plan-only` (page plan and warnings, no file).
A bundle without content (for example an ext bundle whose writer batch is not finished) stops the build with exit 2
unless `--allow-missing`; with it the bundle is skipped and the index/links cover only what was built.

## 3,000 chars: core + ext

The book has 1,800 **core** chars (`level` mid/high) and 1,200 **ext** chars (`level: "ext"`, picked outside the
Ministry list). Bundles with `tier: "ext"` come after the core bundles inside their desk.

- **Badge:** an ext card shows a solid vermilion `확장` chip plus an outlined 한국어문회 급수 chip (`grade`, e.g. `1급`)
  in place of the 중학/고교 chip; core cards look as before. If the chip row would overflow (a few chars with a long
  급수 + 부수 + 유형) the row switches to tight padding.
- **Where ext shows up:** cover line, how-to legend, the "핵심 1,800자 + 확장 1,200자" page, desk intro rows
  (`확장 N자`), desk divider (`핵심 a + 확장 b`, a `확장` tag behind ext bundle names), ext bundle header strip,
  and red glyphs in the 가나다 index.
- **Links:** every hanja that is a card of this deck (and not the card's own char) is an internal slide link to
  that char's card: chars inside `parts` chips (an invisible overlay on the pill, the glyph is underlined), and
  inline chars in structure / origin / words / tip / confusable (a run-level `hyperlink.slide` in the desk colour).
  The char to slide map is filled while planning pages, so a link resolves only if its target is in the build
  (a partial `--only-desks` build leaves such chars as plain text). Index entries link to cards too.
- **Link colour:** runs carry an explicit colour plus the `hlinkClr` extension, so PowerPoint 365 keeps the desk
  colour; `fix-portrait.js` also sets the theme `hlink`/`folHlink` colours to the seal red for older viewers that
  ignore the extension. PowerPoint always underlines a hyperlink run; that underline is the link cue.
- **Check:** `python3 check-links.py OUT.pptx [--show N]` parses every slide's rels and fails (exit 1) if a
  hyperlink has no relationship, points to a missing slide, or a char link (tooltip `<char> <hun eum>`) does not
  land on that char's card slide.
- **Index:** `가나다` pages are paginated by `L.paginateGroups` (groups split across pages, continuation groups
  labelled); 3,000 chars give about 46 index pages.

| File | Role |
|---|---|
| `build.js` | CLI, data load and validation, page planning (lazy draw closures), cover / how-to / dividers / bundles / 가나다 index / ending |
| `card.js` | char card, bundle header, recap and overview sections; cards taller than a page continue on the next one |
| `lib.js` | tokens, palette, 10 desk colours, height estimator, chips, footer, gradient and link helpers |
| `fix-portrait.js` | portrait notes page; removes the duplicate `<a:pPr>` pptxgenjs writes per run; theme hyperlink colours |
| `check-links.py` | verifies that slide hyperlinks resolve to the right card slides (stdlib only) |
| `render.sh` | LibreOffice render; refuses to write inside the repo |

Rules baked in: body text ≥ 12 pt, headline 24–32 pt, card titles 16–18 pt, line spacing 1.2, no Microsoft
logo, footer (page number + desk) on every slide. Missing images fall back to a dark block with a warning.

Page budget: each text line costs about 0.27 in, a card is about 3.7–5.4 in, so 2 cards per page.
Expect roughly 1,100–1,300 pages for 1,800 chars (about 2,250 if every field is at its maximum length) and about 2,770
for 3,000 chars (a synthetic full build: 18.9k zip entries, 17 MB, 90 s; JSZip cannot write more than 65,535 entries,
and every part-pill link overlay adds one media entry, so keep an eye on that if the deck grows further).
Never render a full deck (9+ min, GBs): `render.sh` converts the whole pptx first, so render a one-desk build.
The estimator is tuned to PowerPoint with Malgun Gothic; the LibreOffice preview is about 11 % tighter.

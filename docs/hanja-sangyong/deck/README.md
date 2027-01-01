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

| File | Role |
|---|---|
| `build.js` | CLI, data load and validation, page planning (lazy draw closures), cover / how-to / dividers / bundles / 가나다 index / ending |
| `card.js` | char card, bundle header, recap and overview sections; cards taller than a page continue on the next one |
| `lib.js` | tokens, palette, 10 desk colours, height estimator, chips, footer, gradient and link helpers |
| `fix-portrait.js` | portrait notes page; removes the duplicate `<a:pPr>` pptxgenjs writes per run |
| `render.sh` | LibreOffice render; refuses to write inside the repo |

Rules baked in: body text ≥ 12 pt, headline 24–32 pt, card titles 16–18 pt, line spacing 1.2, no Microsoft
logo, footer (page number + desk) on every slide. Missing images fall back to a dark block with a warning.

Page budget: each text line costs about 0.27 in, a card is about 3.7–5.4 in, so 2 cards per page.
Expect roughly 1,100–1,300 pages for 1,800 chars (about 2,250 if every field is at its maximum length).
The estimator is tuned to PowerPoint with Malgun Gothic; the LibreOffice preview is about 11 % tighter.

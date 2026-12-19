# Alibaba Cloud in Korea — Korean market briefing deck

Deliverable: **`Alibaba_Cloud_in_Korea_KO_v1.pptx`** (Korean, 24 slides, Microsoft Korea STU, as of 2026-12-13).
Goal: understand Alibaba Cloud's portfolio and availability in Korea, revenue (Asia vs Korea share), SWOT and potential, service parity vs AWS/Microsoft, and Qwen LLM / voice / VLM / VLA with benefits for Korean customers.

| Path | What |
|---|---|
| `Alibaba_Cloud_in_Korea_KO_v1.pptx` | The deck (built from `deck/`) |
| `research/A_financials.md` | Quarterly revenue/EBITA/capex, Asia share, Korea market and Korea-revenue estimate |
| `research/B_korea.md` | Seoul timeline, certifications (K-ISMS/CSAP), customers, Seoul product matrix (72/144), SWOT inputs |
| `research/C_ai_models.md` | Qwen LLMs, VLM/omni/image/video, voice (ASR/TTS), VLA, Model Studio regions, other clouds |
| `research/D_parity.md` | Portfolio and parity table vs AWS/Azure, Gartner/Forrester views |
| `deck/` | pptxgenjs build: `lib.js`, `build.js`, `sections/*.js`, `prompts/*.json` (image prompts), `labels/all.json` (pill labels), `gen_images.py`, `qa_check.py`, `render.sh` |
| `PROGRESS.md` | Timestamped progress log (resume after a reboot) |

Every claim in `research/` carries a label: `[R]` reported (with source), `[I]`/`[E]` inferred or estimated, `[U]` unverified.
Korea revenue and international revenue are **not disclosed**; the deck's Korea figure is an estimate (low confidence).

## Build

```bash
cd alibaba_cloud/deck && npm install            # once (pptxgenjs, jszip)
python3 gen_images.py                            # MAI-Image-2.6-Flash, sequential + resumable (raw PNGs in images/raw, gitignored)
node build.js                                    # writes ../Alibaba_Cloud_in_Korea_KO_v1.pptx
python3 qa_check.py ../Alibaba_Cloud_in_Korea_KO_v1.pptx
./render.sh ../Alibaba_Cloud_in_Korea_KO_v1.pptx out/r 70   # JPG review renders
```

`node build.js --only <a_fin|d_korea|b_parity|c_ai|e_wrap>` renders one section to `deck/out/`.
Image labels are real text boxes (`labels/all.json`, fractions of the panel) over blank-box pictures; they are never baked into the PNGs.

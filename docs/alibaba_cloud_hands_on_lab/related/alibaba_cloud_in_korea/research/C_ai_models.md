# C. Alibaba AI Models & Model Studio — state as of 2026-12-13

Legend: **[R#]** reported (source in Sources); **[I]** inferred; **[U]** unverified. Performance claims are vendor-reported. Prices: USD per 1M tokens, Singapore list price, updated 2026-12-11 [R8].

## 1. LLM family

- **Flagship line (all closed API unless noted)**
  - Qwen3.5 (2026-02-16): open-weight Qwen3.5-397B-A17B, natively multimodal, Apache-2.0, linear attention + sparse MoE [R1]. 201 languages/dialects vs 119 in Qwen3 [R2].
  - Qwen3.7-Max: #5 on Artificial Analysis Intelligence Index, #1 among Chinese models [R23].
  - Qwen3.8-Max (2026-08-03): 2.4T total / 95B active MoE, 1M context; #5 Text Arena, #2 Vision Arena [R3]. Weights published (`Qwen/Qwen3.8-2.4T-A95B`) under a custom "Qwen3.8-Max License": MIT-like, but credit required above 100M MAU / $20M monthly revenue, and a separate licence for MaaS/AI-assistant businesses above $50M revenue; internal use exempt [R4]. Not Apache-2.0.
  - **Qwen4-Max (2026-11-16): current flagship.** 2.4T / 71B active, 1M context, native vision; claims ~35% fewer tokens and ~60% lower cost per task than Qwen3.8-Max on Alibaba's own Work360 benchmark [R5]. Model ID `qwen4-max`; 131K max output (262K thinking); `reasoning_effort` low/high/xhigh; OpenAI- and Anthropic-compatible APIs; no fine-tuning [R6].
- **Open-weight lineup**
  - Qwen3 (Apr 2025): dense 0.6B–32B plus MoE, Apache-2.0, hybrid thinking mode; Qwen3-4B-Instruct-2507 16.9M HF downloads, Qwen3-14B 12.7M [R18].
  - Qwen3.5 (Feb 2026): 0.8B–27B dense, 35B-A3B, 397B-A17B, all Apache-2.0 [R18]. Qwen3.6-35B-A3B (3.2M downloads) and 27B, Apache-2.0 [R18]. Qwen3.8-27B (2026-08-05): dense, multimodal, Apache-2.0, 4.0M downloads [R18].
  - **Qwen4-35B-A3B (2026-12-03):** Apache-2.0, ~3.8B active, native text/image/video, 1,048,576 context, day-0 vLLM/SGLang/llama.cpp support; more Qwen4 sizes "on the way", only this confirmed [R7].
  - Coding: Qwen3-Coder-480B-A35B / 30B-A3B (2025, Apache-2.0), Qwen3-Coder-Next (Jan 2026) [R18].
- **API tiers [R8]**

| Model | Input | Output |
|---|---|---|
| qwen4-max | 1.50 | 4.50 |
| qwen3.8-max | 2.00 | 6.00 |
| qwen3.7-plus (0–256K) | 0.40 | 1.60 |
| qwen3.8-flash | 0.15 | 0.47 |
| qwen3.7-flash (0–32K) | 0.03 | 0.13 |
| qwen-plus (2025-12-01) | 0.40 | 1.20 (4.00 thinking) |
| qwen-flash | 0.05 | 0.40 |
| qwen3-coder-flash (0–32K) | 0.30 | 1.50 |

  Batch 50% off; cache hits 10% of input [R8]. qwen-turbo not listed [U].
- **Price comparison [R26]:** Claude Sonnet 5.5 $2/$10; Opus 5.5 $4/$20; Haiku 5.5 $0.10/$0.50; Gemini 4 Hydrogen $1.50/$7.50, Neon input $3. [I] qwen4-max undercuts Sonnet-class, though capability is not matched. GPT prices [U].
- **Adoption:** Alibaba says >3B downloads and >300K derivative models [R11]; other vendor figures differ (151K HF derivatives) [R25] — cite as vendor-reported.
- **Korean quality:** Qwen3.5 claims MMLU-ProX over 29 languages and WMT24++ over 55 [R2]. No Qwen KMMLU score found [U]. Third-party aggregator: Qwen3.5-27B scores 88.9 on MMMMLU (ko/de/es/ja average), above LG EXAONE 4.5 (85.4) [R24]; EXAONE's report claims wins on KMMLU-Pro/Korean contextual reasoning [R24]. [I] Qwen is strong on general multilingual; local models compete on Korea-specific knowledge. Korean token efficiency [U].

## 2. Multimodal

- VLM: Qwen3-VL open-weight (2B–235B, Apache-2.0; 8B has 3.2M downloads) [R18]; Qwen3.5+ models are natively vision-language [R1][R6].
- OCR: `qwen-vl-ocr` (Qwen3-VL based): document parsing, tables, extraction; Korean is a listed recognition language; $0.07/$0.16 [R27][R8].
- Omni: Qwen3-Omni-30B-A3B open weights (HF licence tag "other", card says apache-2.0 — ambiguous) [R18]. API `qwen3.8-omni-flash` $0.15/$0.47 [R8]. Qwen3.8-Omni-Flash-Realtime: 113 input languages incl. Korean, 36 speech-output languages [R12].
- Image: Qwen-Image / Edit / 2512 Apache-2.0 [R18]; **Qwen-Image-2.1 (Sep 2026) and Turbo: "other" licence** [R18]. API: qwen-image-3.0-pro $0.04/image [R8].
- Video: Wan 2.1/2.2 open weights, Apache-2.0 [R29]. Wan2.7-Video (2–15 s, 720p/1080p) [R28]. **HappyWan (2026-12-08)**, merging Wan and HappyHorse lines: 45 s clips; Model Studio $0.05/0.10/0.20 per second at 480/720/1080p [R28][R8]. Korean customer Gendive uses Wan and HappyHorse [R11].

## 3. Voice (Korean verified in each row unless noted)

| Capability | Model | Korean | Price [R8][R12] |
|---|---|---|---|
| ASR | Qwen3-ASR-1.7B/0.6B, Apache-2.0, 30 languages + 22 Chinese dialects | Yes [R13] | open weights |
| ASR API | qwen3-asr-flash | Yes | $0.000035/s |
| ASR API | qwen-audio-3.1-asr-flash (~91 languages) | Yes | $0.15/$0.47 per 1M tokens |
| ASR | Fun-ASR, Paraformer-v2 | Yes | Paraformer $0.000012/s (Beijing) |
| TTS | Qwen3-TTS (Apache-2.0, 10 languages, 3-s voice clone, 97 ms streaming claim) | Yes, "Sohee" voice [R14] | open weights |
| TTS API | qwen3-tts-flash / audio-3.1-tts-plus | Yes | $0.10 / $0.30 per 10K chars |
| TTS API | CosyVoice v2/v3/v3.5 | Yes | v3-flash $0.13, v3-plus $0.26 per 10K chars |
| S2S | qwen-audio-3.1-live (full-duplex) | [U] | $0.00071/s (~$2.56/h) |
| S2S | qwen-audio-3.1-realtime-flash | [U] | $0.93 audio in / $1.87 audio out |
| Live translate | Qwen3.5-Livetranslate; 3.8 version: 60 source languages, 29 speech-output | Yes (3.5 explicit) | qwen3-livetranslate-flash $0.63 audio in / $6.31 audio out |

SenseVoice not in the Model Studio price list [U]. Korean production latency [U].

## 4. VLA / embodied — early maturity

- **Qwen-Robot Suite (2026-06-16/17):** Qwen-RobotManip (VLA on Qwen3.5-4B-VL, 38,000+ h data; claims #1 on RoboChallenge), Qwen-RobotNav (navigation), Qwen-RobotWorld (video world model). Status: **pilot testing with selected Alibaba Cloud robotics customers** — no GA, no Model Studio listing found [R15][R30].
- **DAMO Academy:** RynnBrain 1.1 (Jul 2026, Apache-2.0; 2B/9B/122B-A10B on Qwen3.5; VLA demos on Unitree G1, Astribot) [R16]. HF downloads are tens–thousands per repo [R18] → research-grade. RynnEC/RynnRCP/WorldVLA not re-verified [U].
- **Investment:** Alibaba was a lead investor in X Square Robot (WALL-A/WALL-B; >US$2.8B valuation, Jun 2026), alongside Meituan, ByteDance, Xiaomi [R17].
- Korean relevance (partners, robot makers): none found [U]. [I] Roadmap item, not near-term revenue.

## 5. Platform, regions, other clouds

- **Model Studio regions [R9]:** Beijing, Singapore, US (Virginia), Germany (Frankfurt), Japan (Tokyo), Hong Kong. **No Seoul/Korea region for Model Studio inference.** Region sets access point and data storage; "deployment scope" sets inference location: Singapore International/Global, Frankfurt Global/EU, Virginia Global/US, Tokyo Global/**Japan (inference stays in Japan)**, Hong Kong Global/HK. Qwen4-Max is offered in all six [R6]. Tokyo/Frankfurt/Virginia/HK: no fine-tuning or batch [R9]. [I] Nearest option to Korea: Tokyo, Japan scope.
- **PAI (self-hosting):** Seoul supports **PAI QuickStart Model Gallery and Elastic Algorithm Service (EAS)**; not DSW/DLC/Lingjun [R10]. [I] Open-weight Qwen can run in Korea on Alibaba Cloud via EAS.
- **Seoul data centre:** third Korean DC launched 2026-08-18; customers Gendive, ZEPETO; agentic services coming [R11]. Model Studio in Seoul is not mentioned [U].
- **QwenCloud** (qwencloud.com): launched 2026-05-26 in Singapore as Alibaba's AI-native global platform, incl. third-party models [R22]. Relationship to Model Studio not fully clarified [U].
- **Other clouds:**
  - **Microsoft Foundry:** Hugging Face-collection Qwen models listed — Qwen3.5-397B-A17B, Qwen3.5-35B-A3B, Qwen3.8-27B (GA; managed compute is public preview) [R20]. Qwen4-35B-A3B and Qwen-Max in Foundry [U].
  - **Amazon Bedrock:** Qwen3-235B-A22B-2507, Qwen3-32B, Qwen3-Next-80B-A3B, Qwen3-VL-235B, Qwen3-Coder (30B/480B/Next) [R19]; no Qwen3.5+ [R19].
  - **Google:** Qwen MaaS endpoints are deprecated/retired; self-deploy from Model Garden [R21 via doc mirror].
  - [I] Hyperscalers host older open-weight Qwen, not Max-tier flagships.

## 6. Benefits vs risks for Korean customers (candid)

**Benefits**
1. Open-weight sovereign deployment: Apache-2.0 Qwen3.5/3.6/3.8-27B/Qwen4-35B-A3B can run on-prem, in a Korean region via PAI-EAS, or on Foundry/Bedrock [R10][R18][R20].
2. Price: qwen3.7-flash $0.03/$0.13 sits far below frontier tiers [R8][R26] [I].
3. 201-language coverage and Chinese/SEA strength suit exporters entering China/ASEAN [R2][I].
4. Korean call centres: ASR (Qwen3-ASR, Fun-ASR), TTS (Qwen3-TTS, CosyVoice), OCR and live-translate all list Korean [R12][R13][R14][R27]. Dialect, telephony-audio and honorific quality must be piloted [U].
5. Manufacturing documents: native-vision Qwen models + qwen-vl-ocr; vendor cites 95% programming-time cut (475→24 min) in an automotive demo [R5] — marketing claim.

**Risks**
1. **Data residency:** no Korea inference endpoint; Singapore/Tokyo/Frankfurt/Virginia/HK/Beijing only [R9]. [I] API use sends data outside Korea.
2. **Licence drift:** flagship open weights are moving off Apache-2.0 (Qwen3.8-Max, Qwen-Image-2.1, Flash-Next) [R4][R18].
3. **Regulatory/geopolitical** [I]: Chinese vendor under PRC law, US GPU export controls, public/financial-sector acceptability; no Korean regulator ruling on Qwen found [U].
4. **Benchmarks** are vendor-reported; EXAONE claims wins on Korea-specific tasks [R24].
5. No fine-tuning on Qwen4-Max or most non-Singapore regions [R6][R9].

## Key facts for slides

| # | Model | Modality | Licence | Korean | Availability |
|---|---|---|---|---|---|
| 1 | Qwen4-Max (2026-11) | Text+vision, 1M ctx | Closed API | Yes [I] | 6 Model Studio regions |
| 2 | Qwen4-35B-A3B (2026-12) | Text/image/video | Apache-2.0 | Yes [I] | HF; self-host |
| 3 | Qwen3.8-Max (2026-08) | 2.4T MoE | Custom licence | Yes [I] | HF; API |
| 4 | Qwen3.8-27B | Multimodal dense | Apache-2.0 | Yes [I] | HF 4.0M dl; Foundry |
| 5 | Qwen3.5-397B-A17B | Multimodal MoE | Apache-2.0 | 201 languages | HF; Foundry |
| 6 | Qwen3.7-Max | Text | Closed API | Yes [I] | Singapore; #5 AA index |
| 7 | qwen3.7-flash | Text | Closed API | Yes [I] | $0.03/$0.13 |
| 8 | Qwen3-Coder(-Next) | Code | Apache-2.0 | n/a | HF; Bedrock; Vertex |
| 9 | Qwen3-VL | Vision-language | Apache-2.0 | Yes [I] | HF; Bedrock |
| 10 | qwen-vl-ocr | Document OCR | Closed API | Listed | $0.07/$0.16 |
| 11 | Qwen3-Omni | Audio/vision/text | "other" | Yes (113 in) | HF; API |
| 12 | Qwen-Image-2.1 | Image | "other" | [U] | HF; API |
| 13 | HappyWan (2026-12) | Video, 45 s | Closed API | [U] | $0.05–0.20/s |
| 14 | Qwen3-ASR | Speech→text | Apache-2.0 | Yes | HF; $0.000035/s |
| 15 | Qwen3-TTS | Text→speech | Apache-2.0 | Yes | HF; $0.10/10K chars |
| 16 | CosyVoice v3 | TTS | Closed API | Yes | $0.13–0.26/10K chars |
| 17 | qwen-audio-3.1-live | Full-duplex voice | Closed API | [U] | $2.56/h |
| 18 | Qwen-Robot Suite | VLA/VLN/world | Unreleased | [U] | Pilot only |
| 19 | RynnBrain 1.1 | Embodied | Apache-2.0 | n/a | HF; research |
| 20 | Model Studio / PAI | Platform | n/a | n/a | No Seoul inference; PAI-EAS Seoul |

## Gaps
- Qwen-specific Korean benchmarks (KMMLU, Ko-Arena) and token-efficiency; Korean quality of S2S/live models; Qwen3.6 and Qwen3.7 primary release pages.
- Model Studio/QwenCloud in Seoul; Qwen-Max in Foundry; Qwen3-Omni licence; GPT prices; Qwen-Robot availability and Korean partners.

## Sources
R1 alibabagroup.com/en-US/document-1960233590314762240 · R2 huggingface.co/Qwen/Qwen3.5-397B-A17B · R3 alibabacloud.com/press-room/alibaba-unveils-qwen3-8-max · R4 huggingface.co/Qwen/Qwen3.8-2.4T-A95B · R5 alibabagroup.com/en-US/document-2060139246777270272 · R6 alibabacloud.com/help/en/model-studio/qwen4-max · R7 huggingface.co/blog/qwen4 · R8 alibabacloud.com/help/en/model-studio/model-pricing · R9 alibabacloud.com/help/en/model-studio/regions/ · R10 help.aliyun.com/en/pai/product-overview/regions-and-zones · R11 alibabacloud.com/en/press-room/alibaba-cloud-launches-third-data-center-in-south · R12 alibabacloud.com/help/en/model-studio/{asr-model,tts-model,s2s-model} · R13 huggingface.co/Qwen/Qwen3-ASR-1.7B · R14 huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice · R15 alibabacloud.com/blog/qwen-robot-suite_603261 · R16 github.com/alibaba-damo-academy/RynnBrain · R17 en.prnasia.com (X Square Robot, 2026-06-29) · R18 huggingface.co/api/models?author=Qwen · R19 docs.aws.amazon.com/bedrock/latest/userguide/model-cards-qwen.html · R20 ai.azure.com/explore/models/qwen--qwen3.8-27b · R21 docs.cloud.google.com/gemini-enterprise-agent-platform/models/maas/qwen (seen via mirror) · R22 alibabacloud.com/blog/603191 · R23 alibabacloud.com/press-room/alibaba-cloud-unveil-advanced-agentic-ai-ecosystem · R24 arxiv.org/abs/2604.08644, sota2 aggregator · R25 alibabacloud.com/blog/603463 · R26 platform.claude.com/docs/en/about-claude/pricing, ai.google.dev/gemini-api/docs/pricing · R27 alibabacloud.com/help/en/model-studio/qwen-vl-ocr · R28 developer.aliyun.com/article/1796011, alibabacloud.com/blog/alibaba-unveils-wan2-7-video_603009 · R29 huggingface.co/Wan-AI · R30 aitimes.kr/news/articleView.html?idxno=40549

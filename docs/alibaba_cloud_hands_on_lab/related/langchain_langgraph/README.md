# LangChain · LangGraph on Microsoft Foundry — Korean guide deck + verified samples

Deliverable: **`LangChain_LangGraph_Foundry_Guide_KO_v1.pptx`** (Korean, ~82 slides, Microsoft Korea STU Solution Engineers).
Everything for this work lives in this folder.

| Path | What |
|---|---|
| `LangChain_LangGraph_Foundry_Guide_KO_v1.pptx` | The deck (built from `deck/`) |
| `deck/` | pptxgenjs build: `lib.js` (design system), `build.js`, `sections/*.js`, `prompts/*.json` (image prompts), `labels/*.json` (pill labels over blank-box images), `gen_images.py`, `qa_check.py`, `render.sh` |
| `research/` | `R1_versions.md` (version/deprecation tables), `R2_trends.md` (adoption trends), `R3_skills.md` (Matt Pocock skills + new repo), `R4_overview.md` (overview/Foundry facts), `SLIDE_MAP.md`, `AUTHOR_BRIEF.md`, `CONTEXT.md` |
| `samples/lc/` | LangChain: models (GPT-6 Astra, Claude Opus 5.5), structured output, tools, web search, RAG, memory, middleware/MCP/streaming, observability |
| `samples/lg/` | LangGraph: graph basics, reducers, parallel/Send, persistence/HITL, streaming, subgraphs, workflow patterns, functional API, diagrams (`diagrams/*.mmd`) |
| `samples/decision/` | **MAI-Decision-1 as a `with_structured_output()` substitute**: `MaiDecision1(BaseDecisionModel)`, router, triage graph, 102-ticket KO/EN eval (`RESULTS.md`) |
| `samples/webapp/` | Responses-API-compatible FastAPI server (JSON + SSE) + vanilla chat UI + alternatives |
| `samples/new_repo_demo/` | New repo started with Matt Pocock skills (uv, AGENTS.md, TDD node) |

## Verification status (2026-11-25)

| Label | Meaning | Scope |
|---|---|---|
| **Live-tested** | Real Foundry calls succeeded | GPT-6 Astra (Responses API), text-embedding-3-large, Microsoft-Decision-1, web_search tool, RAG, memory, MCP stdio, web app + UI |
| **Mock-tested** | Fake / mocked transport | **Claude Opus 5.5** (no deployment could be created: needs `modelProviderData`), gpt-6-luna Decisions API (HTTP 400 on East US 2), Tavily, Azure AI Search, Azure Monitor |
| **Signature-only** | Imports/signatures checked, not run | Foundry toolbox / Bing grounding, LangSmith upload, some UI alternatives |

Offline suite: `cd samples && . .venv/bin/activate && python -m pytest tests -q` (all offline, no network).
Live: set `FOUNDRY_OPENAI_BASE_URL`, `DECISION_ENDPOINT`, `DECISION_DEPLOYMENT`, `RUN_LIVE=1` and add `-m live` (see `samples/.env.example`).

## Setup and build

```bash
# samples
cd samples && python3.12 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env   # fill in your Foundry resource; auth is Entra (az login), no keys in the repo

# deck
cd ../deck && npm ci
python3 gen_images.py            # sequential + resumable (MAI-Image-2.6-Flash is throttled, ~12-30 s/image)
node build.js                    # -> ../LangChain_LangGraph_Foundry_Guide_KO_v1.pptx (sanitized last)
node build.js --only d1          # one section -> out/d1.pptx
python3 qa_check.py ../LangChain_LangGraph_Foundry_Guide_KO_v1.pptx
./render.sh ../LangChain_LangGraph_Foundry_Guide_KO_v1.pptx out/r 80   # JPEG previews via soffice + pdftoppm
```

`deck/out/`, `deck/images/raw/`, `deck/node_modules/` and any `.venv*/` are git-ignored.

## Caveats

- Decision-1 numbers come from a small (n=67 test split), single-annotator set; re-evaluate on your own data.
- `langchain-azure-ai`'s `AzureAIOpenAIApiDecisions` is experimental; `langchain_core.decisions` is beta.
- Items marked "추가 확인 필요" on slides are unverified (e.g. Astra pricing thresholds, Entra scope variants).

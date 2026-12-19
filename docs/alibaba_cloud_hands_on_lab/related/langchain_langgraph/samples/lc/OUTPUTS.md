# Real outputs - samples/lc (lc01-lc04) + tests

Captured **2026-11-25** from `langchain-langgraph/samples` (venv `.venv`, Python 3.12.3).
Stack: langchain 1.5.2 · langgraph 1.2.24 · langchain-openai 1.8.5 · langchain-anthropic 1.7.12 · langchain-azure-ai 1.4.0 ·
openai 3.59.0 · anthropic 2.14.0. Auth = Microsoft Entra ID (`az login`), no API keys.
Model `gpt-6-astra` (resolved version `gpt-6-astra-2026-09-03`) on `https://eus2-project-kuko.openai.azure.com/openai/v1/`.
Outputs are trimmed only where marked `…` (long ids / error bodies). Status labels: **Live-tested** / **Mock-tested** / **Signature-only**.

Common prefix for every command below:

```bash
cd samples && . .venv/bin/activate
export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
```

---

## lc01_models.py - Live-tested

```bash
export FOUNDRY_PROJECT_ENDPOINT=https://<res>.services.ai.azure.com/api/projects/<project>   # style 5 only
python lc/lc01_models.py
```

```text
== A) connection styles
1 ChatOpenAI v1 + Responses API   [RECOMMENDED]        OK   text='pong'  content=blocks:text             3.9s
2 ChatOpenAI v1 + Chat Completions                     OK   text='pong'  content=str                     1.3s
3 init_chat_model('openai:<deployment>')               OK   text='pong'  content=str                     1.2s
3b init_chat_model(..., use_responses_api=True)        OK   text='pong'  content=blocks:text             2.2s
4a AzureChatOpenAI legacy (api_version=2025-04-01-preview) OK   text='pong'  content=str                     2.5s
4b AzureChatOpenAI + v1 base_url (api_version='v1')    OK   text='pong'  content=blocks:text             2.6s
5 langchain_azure_ai AzureAIOpenAIApiChatModel (project) OK   text='pong'  content=blocks:text             3.0s

== B) reasoning effort (Responses API; Astra accepts low|medium|high|xhigh|max, not none/minimal)
effort=none  FAIL OpenAIInvalidRequestError: Error code: 400 - Unsupported value: 'none' is not supported with the 'gpt-6-astra-2026-09-03' model
effort=low   text='3.50' reasoning_tokens=18 blocks=['reasoning', 'text'] summary=[]
effort=high  text='3.50' reasoning_tokens=32 blocks=['reasoning', 'text'] summary=[]
output_version='responses/v1' [('reasoning', ['content', 'encrypted_content', 'id', 'summary', 'type']), ('text', ['annotations', 'id', 'phase', 'text', 'type'])]
output_version='v1'           [('reasoning', ['extras', 'id', 'type']), ('text', ['annotations', 'id', 'phase', 'text', 'type'])]
msg.content_blocks = provider-neutral view (use it instead of parsing msg.content)

== C) server-side conversation state (store=True is the Responses default)
turn 1 id: resp_0d51e786cfaf886a0 ...
turn 2 (previous_response_id): Your name is Dana.
store=False + previous_response_id -> OpenAIInvalidRequestError Error code: 400 - Previous response with id 'resp_05868164e35c5adb016b06ba9…

== D) streaming + token usage
chunks=17 first_chunk=1.2s text='1, 2, 3, 4, 5'
usage={'input_tokens': 17, 'output_tokens': 17, 'total_tokens': 34, 'input_token_details': {'cache_creation': 0, 'cache_read': 0}, 'output_token_details': {'reasoning': 0}}
```

Extra probe (not in the script, same session): `reasoning={"effort": e, "summary": s}` for e in medium/high and s in auto/detailed ->
`reasoning_tokens` 57/26/97/106 but **no summary text returned in any case**.

---

## lc02_claude_opus.py - Mock-tested (+ one real request: auth/routing only)

```bash
export ANTHROPIC_FOUNDRY_RESOURCE=<res>      # optional, enables part 4
python lc/lc02_claude_opus.py
```

```text
== 1) auth header per connection style
opus() Entra (RECOMMENDED)             headers={'authorization': 'Bearer ENTRA-TOKEN'}  refreshes token: yes
opus() API key                         headers={'x-api-key': 'KEY', 'api-key': 'KEY'}  refreshes token: n/a (static key)
ChatAnthropic(api_key=...)             headers={'authorization': 'Bearer KEY'}  refreshes token: no
ChatAnthropic(default_headers=Bearer)  headers={'authorization': 'Bearer STATIC'}  refreshes token: no
scope requested by opus(): ('https://ai.azure.com/.default',)

== 2) agent roundtrip over the mock (tool_use -> tool_result -> answer)
assertions OK: path /anthropic/v1/messages, Bearer, anthropic-version, model=deployment, effort, adaptive thinking
request body 1: {'model': 'claude-opus-5-5', 'max_tokens': 8192, 'thinking': {'type': 'adaptive', 'display': 'summarized'}, 'output_config': {'effort': 'high'}}
messages: ['HumanMessage', 'AIMessage', 'ToolMessage', 'AIMessage'] -> Seoul is 21C and clear.

== 3) switch provider per call (wrap_model_call + context)
opus : Opus says 21C.                                   <- mock transport
astra: It’s currently **21°C and clear** in Seoul.      <- live Astra

== 4) one real request (auth + routing check only)
AnthropicModelNotFoundError Error code: 404 - {'error': {'type': 'not_found_error', 'code': 'DeploymentNotFound', 'message': 'The API depl…
```

Reading part 4: the request reached `https://eus2-project-kuko.services.ai.azure.com/anthropic/v1/messages` and Entra auth was accepted,
but the subscription has **no Claude deployment**, so generation itself is **not** live-verified.

---

## lc03_structured_output.py - Live-tested (D is Signature-only)

```bash
python lc/lc03_structured_output.py
```

```text
== A) with_structured_output(method=...)
json_schema       -> Ticket(category='billing', priority='medium', summary='Charged twice for March invoice and unable to log in to download it.')
function_calling  -> Ticket(category='billing', priority='medium', summary='Duplicate charge for March invoice and login issues preventing invoice download.')
json_mode         -> FAIL OutputParserException: Failed to parse Ticket from completion {"message": "I’m sorry you’re d…
include_raw keys: ['parsed', 'parsing_error', 'raw'] | parsing_error: None | strict dict schema -> billing

== B) create_agent(response_format=...)  -> result['structured_response']
Ticket (auto)     -> Ticket(category='billing', priority='high', summary='Duplicate charge for March invoice; login issue prevents downloading it.')  msgs=['HumanMessage', 'AIMessage']
ProviderStrategy  -> Ticket(category='billing', priority='medium', summary='Charged twice for March invoice and unable to log in to download it.')  msgs=['HumanMessage', 'AIMessage']
ToolStrategy      -> Ticket(category='billing', priority='medium', summary='Charged twice for March invoice; unable to log in to download it.')  msgs=['HumanMessage', 'AIMessage', 'ToolMessage']

== C) validation failure: ProviderStrategy raises, ToolStrategy feeds the error back and retries
ProviderStrategy -> StructuredOutputValidationError (no retry: use ToolStrategy when validators can fail)
  AIMessage    [{'name': 'Reply', 'args': {'text': 'I’m sorry your refund hasn’t arrived yet; could you please shar…
  ToolMessage  Error: Failed to parse structured output for tool 'Reply': Failed to parse data to Reply: 1 validati…
  AIMessage    [{'name': 'Reply', 'args': {'text': 'Could you please share your order number so we can check the st…
  ToolMessage  Returning structured response: text='Could you please share your order number so we can check the st…
  final: text='Could you please share your order number so we can check the status of your refund? - Support Bot'

== D) refusal handling (Signature-only)
no refusal for this input (expected); catch ModelRefusalError around the call in production
```

Side experiment (earlier iteration of the script; `summary: str = Field(max_length=80)` on the schema), 2 runs each:
`ProviderStrategy(Ticket)` -> `StructuredOutputValidationError` 2/2 · `Ticket` (AutoStrategy) -> same error 2/2 ·
`ProviderStrategy(Ticket, strict=True)` -> OK 2/2 (summaries cut at exactly 80 / 79 chars; one was padded with `\ufeff`).

---

## lc04_tools_agent.py - Live-tested

```bash
python lc/lc04_tools_agent.py
```

```text
== A) parallel tool calls + runtime context
  HumanMessage Weather in Seoul and Busan, 12*(3+4), and the refund policy?
  AIMessage    ["get_weather({'city': 'Seoul'})", "get_weather({'city': 'Busan'})", "calculator({'expression': '12*(3+4)'})", "kb_lookup({'topic': 'refund'})"]
  ToolMessage  Seoul: 70 F (asked by dana)
  ToolMessage  Busan: 75 F (asked by dana)
  ToolMessage  84
  ToolMessage  Refunds are issued within 5 business days.
  AIMessage    Seoul: 70°F; Busan: 75°F; 12 × (3 + 4) = 84; refunds are issued within 5 business days.

== B) tool errors
  ToolException (handle_tool_error=True): No weather data is available for Atlantis; I can check Seoul, Busan, or Tokyo.
  plain exception propagates -> ZeroDivisionError
  ToolErrorMiddleware -> [('error', 'ZeroDivisionError: division by zero')]

== C) agent.stream(stream_mode=['updates','messages'])
  message chunks=43  node updates=['model', 'tools', 'tools', 'tools', 'tools', 'model']

== D) legacy API
  create_react_agent -> LangGraphDeprecatedSinceV10 | create_react_agent has been moved to `langchain.agents`. Please update your import to `from langchai…
```

---

## tests - `tests/lc/test_lc_offline.py`

```bash
python -m pytest tests/lc -q                                   # no FOUNDRY_OPENAI_BASE_URL -> live tests skip
```
```text
................sss                                                      [100%]
16 passed, 3 skipped in 11.19s
```

```bash
FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/ python -m pytest tests/lc -q -rs
```
```text
...................                                                      [100%]
19 passed in 20.91s
```

| Group | Tests | Status |
|---|---|---|
| lc04 agent logic (parallel calls, ToolRuntime context, ToolException, arg-validation error, propagation vs `ToolErrorMiddleware`, safe calculator, stream modes) | 6 | Mock-tested (scripted `BaseChatModel`) |
| lc03 (ToolStrategy retry, ProviderStrategy raises, closed-set schema) | 3 | Mock-tested |
| lc01 wire format (Responses path/headers/`previous_response_id`, `init_chat_model` -> Chat Completions default) | 2 | Mock-tested (`httpx2.MockTransport`) |
| lc02 Opus 5.5 wire format (Entra Bearer, API-key `x-api-key`, full-URL gateway, missing env, tool_use round trip with thinking signature) | 5 | Mock-tested (`httpx2.MockTransport`) |
| Live Astra (Responses + Chat Completions, structured output, parallel tools + context) | 3 | Live-tested, `@pytest.mark.live` |

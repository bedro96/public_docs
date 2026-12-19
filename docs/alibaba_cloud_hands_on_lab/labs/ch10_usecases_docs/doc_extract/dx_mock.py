"""Case 2 · an offline 'model' for tests and the offline demo. It reads the labels and answers like a model that
copies values and quotes from the chunk it is shown, with a few planted faults. These are SCRIPTED outputs:
the numbers it produces say how the evaluator works, not how accurate Qwen is."""
from __future__ import annotations

from qwenlab.fakes import ScriptedChatModel

from dx_schemas import RawExtraction, RawField

# (doc_id, field) -> kind of fault the scripted model commits
DEMO_FAULTS = {
    ("quote_02", "total_krw"): ("wrong_value", "1억 1,000만 원", "소계"),        # picks the subtotal line
    ("contract_03", "total_krw"): ("wrong_value", "500만 원", "제3조"),          # picks the conditional extra fee
    ("bizreg_02", "opened_on"): ("wrong_value", "2021년 11월 8일", "2021년 11월 8일"),   # picks the issue date
    ("quote_03", "valid_until"): ("missing",),
    ("contract_02", "client_name"): ("invented_quote",),                          # right value, quote not in the text
    ("contract_01", "client_brn"): ("bad_checksum_first",),                       # wrong digit, fixed after the retry feedback
}


def _line_with(chunk: str, needle: str) -> str | None:
    return next((ln.strip() for ln in chunk.splitlines() if needle in ln), None)


def scripted_extractor(doc_id: str, doc: dict, faults: dict | None = None) -> ScriptedChatModel:
    faults = DEMO_FAULTS if faults is None else faults

    def respond(messages) -> RawExtraction:
        chunk = messages[1].content
        retrying = len(messages) > 2
        out: list[RawField] = []
        for name, spec in doc["fields"].items():
            fault = faults.get((doc_id, name), ())
            anchors = fault[2:3] if fault[:1] == ("wrong_value",) else spec["anchors"]
            for anchor in anchors:
                quote = _line_with(chunk, anchor)
                if quote is None:
                    continue
                value, conf = spec["raw"], 0.95
                if fault[:1] == ("wrong_value",):
                    value, conf = fault[1], 0.7
                elif fault[:1] == ("missing",):
                    value, quote, conf = None, None, 0.2
                elif fault[:1] == ("invented_quote",):
                    quote = f"{spec['raw']}을(를) 갑으로 한다."
                elif fault[:1] == ("bad_checksum_first",) and not retrying:
                    value = value[:-1] + str((int(value[-1]) + 1) % 10)
                out.append(RawField(name=name, value=value, quote=quote, confidence=conf))
        return RawExtraction(fields=out)

    return ScriptedChatModel(responses=[respond], repeat_last=True)

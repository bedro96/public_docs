"""RunnableLambda, RunnableParallel, RunnablePassthrough.assign and RunnableBranch: composing chains."""
from __future__ import annotations

import re

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableBranch, RunnableLambda, RunnableParallel, RunnablePassthrough

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

PII = [
    (re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b"), "[전화번호]"),
    (re.compile(r"\b\d{6}-?[1-4]\d{6}\b"), "[주민등록번호]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[이메일]"),
]


def mask_pii(text: str) -> str:
    """Mask before the text reaches the model or a log line (PIPA: personal data leaves the country with the request)."""
    for pattern, token in PII:
        text = pattern.sub(token, text)
    return text


def _chain(llm, system: str) -> Runnable:
    return ChatPromptTemplate.from_messages([("system", system), ("human", "{text}")]) | llm | StrOutputParser()


def build_analyzer(llm) -> Runnable:
    """RunnableParallel: the three branches get the same input and run concurrently; the output is a dict."""
    return RunnableLambda(lambda x: {"text": mask_pii(x["text"])}) | RunnableParallel(
        summary=_chain(llm, "다음 글을 한 문장으로 요약합니다."),
        keywords=_chain(llm, "다음 글의 핵심 키워드 세 개를 쉼표로 구분해 출력합니다."),
        sentiment=_chain(llm, "다음 글의 감정을 '긍정', '부정', '중립' 중 한 단어로 답합니다."),
    )


def build_router(llm, classify: Runnable) -> Runnable:
    """assign() adds a key and keeps the rest; RunnableBranch picks the first chain whose condition is true."""
    payment = _chain(llm, "결제 담당입니다. 결제 취소·환불 절차를 존댓말로 두 문장 이내로 안내합니다.")
    delivery = _chain(llm, "배송 담당입니다. 배송 조회와 지연 안내를 존댓말로 두 문장 이내로 안내합니다.")
    general = _chain(llm, "일반 상담원입니다. 존댓말로 두 문장 이내로 답합니다.")
    branch = RunnableBranch(
        (lambda x: x["label"] == "결제", payment),
        (lambda x: x["label"] == "배송", delivery),
        general,  # the last positional argument is the default
    )
    return RunnablePassthrough.assign(label=classify) | RunnablePassthrough.assign(answer=branch)


def main() -> None:
    try:
        llm = get_chat_model("cheap", thinking=False, temperature=0.0)
    except MissingApiKeyError as e:
        print(e)
        return
    from importlib import import_module  # script 01 starts with a digit: import it by name

    classifier = import_module("01_prompts_and_lcel").build_classifier(llm)
    text = "010-1234-5678 로 연락 주세요. 카드 결제가 두 번 됐어요. 정말 실망입니다."
    print(build_analyzer(llm).invoke({"text": text}))
    print(build_router(llm, classifier).invoke({"text": text}))


if __name__ == "__main__":
    main()

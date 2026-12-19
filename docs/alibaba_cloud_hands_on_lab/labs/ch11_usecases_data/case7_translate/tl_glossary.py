"""Glossary (fictional SaaS 'MoonCloud / 달빛클라우드'), language detection without a model, and the glossary checker."""
from __future__ import annotations

import re
from dataclasses import dataclass

LANGS = {"ko": "한국어", "en": "영어", "ja": "일본어", "zh": "중국어(간체)"}

GLOSSARY = [
    {"ko": "구독 요금제", "en": "subscription plan", "ja": "サブスクリプションプラン", "zh": "订阅套餐"},
    {"ko": "환불", "en": "refund", "ja": "返金", "zh": "退款"},
    {"ko": "청구서", "en": "invoice", "ja": "請求書", "zh": "账单"},
    {"ko": "워크스페이스", "en": "workspace", "ja": "ワークスペース", "zh": "工作区"},
    {"ko": "API 키", "en": "API key", "ja": "APIキー", "zh": "API 密钥"},
    {"ko": "2단계 인증", "en": "two-factor authentication", "ja": "2段階認証", "zh": "两步验证"},
    {"ko": "서비스 장애", "en": "service outage", "ja": "サービス障害", "zh": "服务中断"},
    {"ko": "무료 체험", "en": "free trial", "ja": "無料トライアル", "zh": "免费试用"},
]


def detect_language(text: str) -> str:
    """Script counting is enough to route ko/en/ja/zh. Kana anywhere means Japanese (Japanese also uses Han characters)."""
    hangul = len(re.findall(r"[\uac00-\ud7a3]", text))
    kana = len(re.findall(r"[\u3040-\u30ff]", text))
    han = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if kana:
        return "ja"
    if hangul and hangul * 2.5 >= latin:   # one Hangul syllable carries about as much as a short Latin word
        return "ko"
    if han:
        return "zh"
    return "en" if latin else "unknown"


_KO_ENDINGS = "은|는|이|가|을|를|의|에|로|으로|와|과|도|만|까지|부터|처럼|보다|이다|이며|이고|입니다|인가|인지|인데|이라|이에|예요|이었|였|하|해|한|할|함|합|했|되|된|됩|됐|받|드리|금|액|요청|신청|정책|규정|처리|내역"


def _present(term: str, text: str, lang: str) -> bool:
    """Whole-term match. 'invoiceable' is not 'invoice', 'Prefund' is not 'refund'.
    en: Latin word boundaries, plural s/es allowed. ko: the term must not be glued to a preceding syllable and may be followed only by a
    particle, copula, verb stem or common compound noun ('환불을', '장애인가요', '환불해', '환불금'), so '청구서류' does not count as '청구서'.
    ja/zh: no spaces between words and no tokenizer here, so it stays a substring match, except that Latin parts keep their boundaries."""
    t = re.escape(term)
    before = r"(?<![A-Za-z0-9])" if lang != "ko" else r"(?<![가-힣A-Za-z0-9])"
    if lang == "en":
        return re.search(rf"{before}{t}(?:'s|s|es)?(?![A-Za-z0-9])", text, re.I) is not None
    if lang == "ko":
        return re.search(rf"{before}{t}(?:(?![가-힣A-Za-z0-9])|(?=(?:{_KO_ENDINGS})))", text) is not None
    start = before if term[0].isascii() and term[0].isalnum() else ""
    end = r"(?![A-Za-z0-9])" if term[-1].isascii() and term[-1].isalnum() else ""
    return re.search(rf"{start}{t}{end}", text) is not None


@dataclass(frozen=True)
class GlossaryCheck:
    required: tuple[tuple[str, str], ...]   # (source term, expected target term)
    missing: tuple[tuple[str, str], ...]

    @property
    def hit_rate(self) -> float:
        return 1.0 if not self.required else 1 - len(self.missing) / len(self.required)


def required_terms(source_text: str, src: str, tgt: str) -> tuple[tuple[str, str], ...]:
    return tuple((g[src], g[tgt]) for g in GLOSSARY if _present(g[src], source_text, src))


def check_glossary(source_text: str, translated: str, src: str, tgt: str) -> GlossaryCheck:
    req = required_terms(source_text, src, tgt)
    return GlossaryCheck(req, tuple(p for p in req if not _present(p[1], translated, tgt)))


def glossary_block(source_text: str, src: str, tgt: str) -> str:
    """Only the terms that occur in this text go into the prompt: shorter prompt, fewer chances to over-apply."""
    req = required_terms(source_text, src, tgt)
    return "\n".join(f"- {s} → {t}" for s, t in req) or "(해당 없음)"

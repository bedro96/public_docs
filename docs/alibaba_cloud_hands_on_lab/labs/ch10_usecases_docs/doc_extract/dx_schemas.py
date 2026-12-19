"""Case 2 · two schemas on purpose.
`RawExtraction` is what the model fills: loose strings + evidence, so the structured call practically never fails.
The domain models below are what the business accepts: strict types, normalised by the validators in code."""
from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, Field, ValidationError, model_validator

from dx_validators import normalize_brn, normalize_date, parse_krw

Brn = Annotated[str, AfterValidator(normalize_brn)]
IsoDate = Annotated[str, AfterValidator(normalize_date)]
Krw = Annotated[int, BeforeValidator(parse_krw)]


class RawField(BaseModel):
    """문서에서 읽은 항목 하나와 그 근거."""

    name: str = Field(description="요청한 필드 이름 (목록에 있는 것만)")
    value: str | None = Field(description="문서에 적힌 그대로의 값. 없으면 null. 추측 금지")
    quote: str | None = Field(description="값이 들어 있는 문서의 원문 문장 (한 글자도 바꾸지 말고 복사)")
    confidence: float = Field(ge=0, le=1, description="확신도 0~1")


class RawExtraction(BaseModel):
    """모델이 채우는 추출 결과 (검증 전)."""

    fields: list[RawField]


class Contract(BaseModel):
    title: str | None = Field(None, description="용역명·계약명")
    client_name: str | None = Field(None, description="발주자(갑) 상호")
    client_brn: Brn | None = Field(None, description="발주자 사업자등록번호")
    contractor_name: str | None = Field(None, description="수급자(을) 상호")
    contractor_brn: Brn | None = Field(None, description="수급자 사업자등록번호")
    signed_on: IsoDate | None = Field(None, description="계약체결일")
    start_on: IsoDate | None = Field(None, description="계약기간 시작일")
    end_on: IsoDate | None = Field(None, description="계약기간 종료일")
    total_krw: Krw | None = Field(None, description="계약금액 합계(원). 추가 용역비 같은 조건부 금액은 제외")

    @model_validator(mode="after")
    def period_is_ordered(self):
        if self.start_on and self.end_on and self.start_on > self.end_on:
            raise ValueError("계약 시작일이 종료일보다 늦습니다")
        return self


class BizReg(BaseModel):
    company_name: str | None = Field(None, description="상호 또는 법인명")
    brn: Brn | None = Field(None, description="등록번호 (사업자등록번호). 법인등록번호와 혼동 금지")
    representative: str | None = Field(None, description="대표자 성명")
    opened_on: IsoDate | None = Field(None, description="개업연월일")
    address: str | None = Field(None, description="사업장 소재지")


class Quote(BaseModel):
    supplier_name: str | None = Field(None, description="공급자 상호")
    supplier_brn: Brn | None = Field(None, description="공급자 사업자등록번호")
    issued_on: IsoDate | None = Field(None, description="견적일자")
    valid_until: IsoDate | None = Field(None, description="견적 유효기간 마지막 날")
    total_krw: Krw | None = Field(None, description="부가세 포함 합계금액(원)")

    @model_validator(mode="after")
    def validity_follows_issue_date(self):
        if self.issued_on and self.valid_until and self.valid_until < self.issued_on:
            raise ValueError("견적 유효기간이 견적일자보다 앞섭니다")
        return self


DOC_TYPES: dict[str, type[BaseModel]] = {"contract": Contract, "bizreg": BizReg, "quote": Quote}


def field_catalog(doc_type: str) -> str:
    return "\n".join(f"- {name}: {f.description}" for name, f in DOC_TYPES[doc_type].model_fields.items())


def _msg(error: ValidationError) -> str:
    return error.errors()[0]["msg"].removeprefix("Value error, ")


def validate_fields(doc_type: str, items: list[RawField]) -> tuple[dict, dict[str, str]]:
    """Validates field by field so one bad value does not discard the good ones.
    Returns (normalised values, errors by field name; model-level rules are reported under '__model__')."""
    model = DOC_TYPES[doc_type]
    good: dict = {}
    errors: dict[str, str] = {}
    for item in items:
        if item.name not in model.model_fields:
            errors[item.name] = "요청하지 않은 필드입니다"
        elif item.value not in (None, ""):
            try:
                good[item.name] = getattr(model.model_validate({item.name: item.value}), item.name)
            except ValidationError as e:
                errors[item.name] = _msg(e)
    try:
        model.model_validate(good)
    except ValidationError as e:
        errors["__model__"] = _msg(e)
    return good, errors

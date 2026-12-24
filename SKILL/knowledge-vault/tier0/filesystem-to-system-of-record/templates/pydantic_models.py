#!/usr/bin/env python3
"""Typed extraction contract with field-level provenance.

One extraction invocation owns one extraction_run UUID. Every Provenanced field
in a document extraction must carry that same run id. confidence is a
model-reported value; verification records whether the quote/span was checked
against the immutable parsed passage before any auto-accept path is allowed.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic.json_schema import SkipJsonSchema

T = TypeVar("T")


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: UUID
    page_no: int | None = Field(default=None, ge=1)
    locator: dict[str, Any] = Field(default_factory=dict)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    quote: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def check_offsets(self):
        if (self.char_start is None) != (self.char_end is None):
            raise ValueError("char_start and char_end must be supplied together or both omitted")
        if self.char_start is not None and self.char_end is not None:
            if self.char_end <= self.char_start:
                raise ValueError("char_end must be > char_start")
            if self.char_end - self.char_start != len(self.quote):
                raise ValueError("char_end - char_start must equal len(quote)")
        if self.page_no is None and not self.locator:
            raise ValueError("provide page_no (paged media) or a structured locator (sheet/cell/message)")
        return self


class Provenanced(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="forbid")
    value: T
    source: SourceRef
    confidence: float = Field(ge=0.0, le=1.0, description="Model-reported confidence; verify before auto-accept")
    verification: SkipJsonSchema[Literal["unverified", "verified", "mismatch"]] = "unverified"
    extraction_run: UUID

    @model_validator(mode="before")
    @classmethod
    def reject_model_verification(cls, data):
        if isinstance(data, dict) and "verification" in data:
            raise ValueError("verification is server-assigned and must not be supplied by the model")
        return data


def iter_provenanced(model: BaseModel):
    """Yield every Provenanced field in a nested model for QA and row loading."""
    for name in type(model).model_fields:
        value = getattr(model, name)
        if isinstance(value, Provenanced):
            yield name, value
        elif isinstance(value, list):
            for idx, item in enumerate(value):
                if isinstance(item, Provenanced):
                    yield f"{name}[{idx}]", item
                elif isinstance(item, BaseModel):
                    yield from ((f"{name}[{idx}].{k}", v) for k, v in iter_provenanced(item))
        elif isinstance(value, BaseModel):
            yield from ((f"{name}.{k}", v) for k, v in iter_provenanced(value))


def verify_provenanced(item: Provenanced, parsed_text: str) -> Provenanced:
    ref = item.source
    if ref.char_start is not None and ref.char_end is not None:
        matched = parsed_text[ref.char_start:ref.char_end] == ref.quote
    else:
        matched = ref.quote in parsed_text
    return item.model_copy(update={"verification": "verified" if matched else "mismatch"})


def single_run_validator(model: BaseModel):
    runs = {item.extraction_run for _, item in iter_provenanced(model)}
    if len(runs) > 1:
        raise ValueError("all Provenanced fields in one extraction must share a single extraction_run")
    return model


class RoleFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    person_name: Provenanced[str]
    company_name: Provenanced[str]
    role: Provenanced[Literal["CEO", "CFO", "board", "advisor", "partner", "other"]]
    started_on: Provenanced[date | None] | None = None
    ended_on: Provenanced[date | None] | None = None


class CompanyProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    legal_name: Provenanced[str]
    aliases: list[Provenanced[str]] = Field(default_factory=list)
    account_type: Provenanced[Literal["sponsor", "lender", "advisor", "target", "portfolio_company", "other"]] | None = None
    domain: Provenanced[str | None] | None = None
    headquarters: Provenanced[str | None] | None = None
    lei: Provenanced[str | None] | None = None


class FinancialMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric_name: Provenanced[Literal["revenue", "ebitda", "arr", "headcount", "margin", "other"]]
    value: Provenanced[Decimal]
    unit: Provenanced[str]
    fiscal_period: Provenanced[str | None] | None = None
    as_of_date: Provenanced[date | None] | None = None


class CIMMemoExtract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_class: Literal["cim"] = "cim"
    company: CompanyProfile
    roles: list[RoleFact] = Field(default_factory=list)
    metrics: list[FinancialMetric] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_run(self):
        return single_run_validator(self)


class ICmemoExtract(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_class: Literal["ic_memo"] = "ic_memo"
    recommendation: Provenanced[str]
    thesis: list[Provenanced[str]] = Field(default_factory=list)
    risks: list[Provenanced[str]] = Field(default_factory=list)
    conditions: list[Provenanced[str]] = Field(default_factory=list)
    metrics: list[FinancialMetric] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_run(self):
        return single_run_validator(self)


if __name__ == "__main__":
    RUN = uuid4()
    DOC = UUID(int=1)

    def prov(value, page, quote, confidence=0.95, locator=None):
        return {
            "value": value,
            "source": {
                "document_id": DOC,
                "page_no": page,
                "locator": locator or {},
                "quote": quote,
            },
            "confidence": confidence,
            "extraction_run": RUN,
        }

    sample = CIMMemoExtract(
        company={
            "legal_name": prov("Acme Health, Inc.", 1, "Acme Health, Inc. — Confidential Information Memorandum", 0.99),
            "aliases": [],
        },
        roles=[{
            "person_name": prov("J. Smith", 2, "J. Smith, CEO", 0.91),
            "company_name": prov("Acme Health, Inc.", 2, "J. Smith, CEO of Acme Health"),
            "role": prov("CEO", 2, "J. Smith, CEO", 0.96),
        }],
        metrics=[{
            "metric_name": prov("revenue", 12, "Revenue: $42.0 million", 0.93),
            "value": prov(Decimal("42000000.0"), 12, "Revenue: $42.0 million", 0.93),
            "unit": prov("USD", 12, "Revenue: $42.0 million", 0.98),
        }],
    )
    fields = list(iter_provenanced(sample))
    assert len(fields) == 7
    assert {item.extraction_run for _, item in fields} == {RUN}
    try:
        SourceRef(document_id=DOC, page_no=1, char_start=0, quote="x")
        raise AssertionError("unpaired offset should fail")
    except ValueError:
        pass
    try:
        SourceRef(document_id=DOC, page_no=1, char_start=0, char_end=0, quote="x")
        raise AssertionError("zero-length offset should fail")
    except ValueError:
        pass
    try:
        Provenanced[str](
            value="x",
            source=SourceRef(document_id=DOC, page_no=1, quote="x"),
            confidence=0.9,
            extraction_run=RUN,
            verification="verified",
        )
        raise AssertionError("model-supplied verification should fail")
    except ValidationError:
        pass
    verified = verify_provenanced(sample.company.legal_name, sample.company.legal_name.source.quote)
    assert verified.verification == "verified"
    assert "verification" not in json.dumps(CIMMemoExtract.model_json_schema())
    print(f"VALID sample fields={len(fields)} single_run={RUN}")

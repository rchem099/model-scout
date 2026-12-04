"""Rules every row and the whole table must follow."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator

REQUIRED_PROVIDERS = {"Anthropic", "OpenAI", "Google", "DeepSeek", "Zhipu"}


class ModelRow(BaseModel):
    model_id: str
    aa_slug: str
    provider: str
    name: str
    # from Artificial Analysis
    intelligence_index: float = Field(ge=0, le=100)
    output_tokens_per_second: float = Field(gt=0)
    time_to_first_token_s: float = Field(gt=0)
    price_input_per_1m: float = Field(ge=0)
    price_output_per_1m: float = Field(ge=0)
    aa_source: HttpUrl
    aa_fetched_at: datetime
    # from the provider docs (CSV)
    context_window: int = Field(gt=0)
    input_types: list[Literal["text", "image", "audio", "video", "pdf"]]
    open_weights: bool
    source_url: HttpUrl
    as_of: date

    @field_validator("input_types", mode="before")
    @classmethod
    def split(cls, v):
        return v.split("|") if isinstance(v, str) else v  # "text|image" -> ["text", "image"]

    @field_validator("as_of")
    @classmethod
    def not_future(cls, v):
        if v > date.today():
            raise ValueError("date in the future")
        return v


def check_table(rows):
    problems = []
    providers = {r.provider for r in rows}
    if len(rows) < 10:
        problems.append(f"at least 10 models needed, found {len(rows)}")
    if len(providers) < 6:
        problems.append(f"at least 6 providers needed, found {len(providers)}")
    if REQUIRED_PROVIDERS - providers:
        problems.append(f"missing providers: {REQUIRED_PROVIDERS - providers}")
    if sum(r.open_weights for r in rows) < 2:
        problems.append("at least 2 open-weight models needed")
    ids = [r.model_id for r in rows]
    if len(ids) != len(set(ids)):
        problems.append("duplicate model_id")
    return problems

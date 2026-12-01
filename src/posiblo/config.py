from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    website_column: str = Field(min_length=1)
    name_column: str = Field(min_length=1)
    sheet: str | None
    stage1_days: int = Field(ge=0)
    stage2_days: int = Field(ge=0)
    source_days: int = Field(ge=0)
    contact_days: int = Field(ge=0)
    http_timeout: float = Field(gt=0)
    retries: int = Field(ge=0, le=3)
    domain_delay: float = Field(ge=0)
    max_bytes: int = Field(ge=1000, le=10_000_000)
    page_chars: int = Field(ge=500, le=20000)
    deep_pages: int = Field(ge=2, le=20)
    external_pages: int = Field(ge=0, le=10)
    javascript: bool
    web_search: bool
    codex_timeout: int = Field(ge=1)
    repairs: int = Field(ge=0, le=2)
    concurrency: int = Field(ge=1, le=4)
    batch_size: int = Field(ge=1, le=100)
    outreach_language: Literal["auto", "he", "en"]
    shared_hosts: list[str]


CRITERIA = ("opportunity", "value", "evidence", "alignment", "suitability", "feasibility")
PRIORITIES = ("HIGH_PRIORITY", "GOOD_POTENTIAL", "LOW_PRIORITY", "NOT_RECOMMENDED")


class ScoringConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    weights: dict[str, int]
    thresholds: dict[str, int]
    insufficient_evidence_cap: int = Field(ge=0, le=69)
    immediate_minimum: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def rules(self):
        if set(self.weights) != set(CRITERIA) or min(self.weights.values()) <= 0 or sum(self.weights.values()) != 100:
            raise ValueError("Six positive criterion weights must total 100")
        if set(self.thresholds) != set(PRIORITIES):
            raise ValueError("All four priority thresholds are required")
        limits = [self.thresholds[key] for key in PRIORITIES]
        if not 100 >= limits[0] > limits[1] > limits[2] > limits[3] == 0:
            raise ValueError("Priority thresholds must decrease strictly to zero")
        return self


def load_config(root: Path):
    settings = yaml.safe_load((root / "config/settings.yaml").read_text(encoding="utf-8"))
    scoring = yaml.safe_load((root / "config/scoring.yaml").read_text(encoding="utf-8"))
    return Settings.model_validate(settings), ScoringConfig.model_validate(scoring)

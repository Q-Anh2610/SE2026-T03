"""Contract A3: RRF score và provenance hai nguồn, độc lập contract cosine."""

from math import ceil, isclose
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.api import AssetMetadata, Pagination
from app.schemas.text_search import SearchExecutionVersions, TextSearchHit


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceProvenance(StrictModel):
    source: Literal["clip_text_to_preview", "e5_text_to_metadata"]
    model_id: str = Field(min_length=1)
    model_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    index_version: str = Field(min_length=1)
    config_version: str = Field(min_length=1)
    dataset_snapshot: str = Field(min_length=1)
    source_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    index_manifest_ref: str = Field(min_length=1)
    index_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    collection: str = Field(min_length=1)
    vector_name: str = Field(min_length=1)
    candidate_limit: Literal[200]
    corpus_sha256: str | None = None
    recipe_version: str | None = None
    corpus_manifest_sha256: str | None = None
    audit_policy: str = Field(min_length=1)


class RRFVersions(SearchExecutionVersions):
    """Legacy model/index là CLIP; sources là provenance đầy đủ, có thẩm quyền."""
    sources: list[SourceProvenance] = Field(min_length=2, max_length=2)
    parameters: dict
    source_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_ids_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    recipe_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def compatible_sources(self) -> Self:
        clip, e5 = self.sources
        if [s.source for s in self.sources] != ["clip_text_to_preview", "e5_text_to_metadata"]:
            raise ValueError("RRF requires CLIP and E5 in source order.")
        if any(s.dataset_snapshot != self.dataset_snapshot or s.source_manifest_sha256 != self.source_manifest_sha256 for s in self.sources):
            raise ValueError("RRF sources must share candidate snapshot and manifest.")
        if (self.model_version != f"{clip.model_id}@{clip.model_revision}" or self.index_version != clip.index_version
                or e5.corpus_sha256 != self.corpus_sha256 or e5.recipe_version != self.recipe_version):
            raise ValueError("Versions must reflect source provenance.")
        if (self.parameters.get("rank_constant") != 20 or self.parameters.get("weights") != [1, 1]
                or self.parameters.get("cutoff") != 200):
            raise ValueError("A3 requires frozen k20, weights1/1, cutoff200.")
        return self


class SourceContribution(StrictModel):
    source: Literal["clip_text_to_preview", "e5_text_to_metadata"]
    rank: int = Field(ge=1, le=200)
    contribution: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def reciprocal_rank(self) -> Self:
        if not isclose(self.contribution, 1 / (20 + self.rank), rel_tol=1e-12):
            raise ValueError("Contribution must be 1/(20+source rank).")
        return self


class RRFHit(TextSearchHit):
    score: float = Field(gt=0, le=2 / 21, allow_inf_nan=False)
    contributions: list[SourceContribution] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def score_sum(self) -> Self:
        sources = [c.source for c in self.contributions]
        if len(set(sources)) != len(sources) or not isclose(self.score, sum(c.contribution for c in self.contributions), rel_tol=1e-12):
            raise ValueError("RRF score must sum unique source contributions.")
        return self


class RRFCandidates(StrictModel):
    hits: list[RRFHit] = Field(max_length=200)
    versions: RRFVersions
    filters: dict

    @model_validator(mode="after")
    def ranking(self) -> Self:
        if len({h.asset_id for h in self.hits}) != len(self.hits):
            raise ValueError("Duplicate candidates.")
        if self.hits != sorted(self.hits, key=lambda h: (-h.score, h.asset_id)):
            raise ValueError("Candidates must preserve RRF ordering.")
        return self


class RRFSearchResult(RRFHit):
    # asset_id is internal to candidate contract; HTTP uses asset.asset_id.
    asset: AssetMetadata
    rank: int = Field(ge=1, le=100)
    score_type: Literal["rrf"] = "rrf"
    retrieval_sources: list[str]
    explanation: str = Field(min_length=1)


class RRFTextSearchResponse(StrictModel):
    query_id: UUID
    search_event_id: UUID
    query: str = Field(min_length=1, max_length=500)
    results: list[RRFSearchResult]
    versions: RRFVersions
    pagination: Pagination
    mock: Literal[False]

    @model_validator(mode="after")
    def page(self) -> Self:
        p = self.pagination
        expected = min(p.limit, max(0, p.total - (p.page - 1) * p.limit))
        if (self.query_id != self.search_event_id or self.query != self.query.strip()
                or p.total > 200 or p.pages != ceil(p.total / p.limit) or p.has_next != (p.page < p.pages)
                or len(self.results) != expected or [r.rank for r in self.results] != list(range(1, expected + 1))):
            raise ValueError("Invalid bounded pagination or event identity.")
        for r in self.results:
            if r.asset_id != r.asset.asset_id or r.retrieval_sources != [c.source for c in r.contributions]:
                raise ValueError("Asset/source mapping mismatch.")
        return self

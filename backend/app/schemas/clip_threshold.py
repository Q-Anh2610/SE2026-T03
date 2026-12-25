"""A4 contract CLIP + #240 query processing provenance; RRF/image giữ DTO riêng."""
from typing import Literal, Self
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.text_search import LiveTextSearchRequest, LiveTextSearchResponse, TextSearchCandidates


class CLIPTextSearchRequest(LiveTextSearchRequest):
    query_language: Literal['en', 'vi', 'und'] = Field(default='und',
        description='Ngôn ngữ do caller khai báo; und=chưa xác định. Không tự nhận diện ngôn ngữ. Chỉ en đủ điều kiện cho C4; khi bật dịch C5 #240 thì chỉ vi đi qua translator.')

    @field_validator('query')
    @classmethod
    def reject_control_characters(cls, value: str) -> str:
        if any(unicodedata.category(c) in {'Cc', 'Cs'} and c not in '\t\r\n' for c in value):
            raise ValueError('Query contains unsupported control characters.')
        return value


class QueryProcessingProvenance(BaseModel):
    """Truy vết xử lý query (#240): tách biệt query/ngôn ngữ gốc với query/ngôn ngữ retrieval."""

    model_config = ConfigDict(extra='forbid', frozen=True)
    original_query: str = Field(min_length=1, max_length=500)
    input_language: Literal['en', 'vi', 'und']
    retrieval_query: str = Field(min_length=1, max_length=500)
    retrieval_language: Literal['en', 'vi', 'und']
    mode: Literal['disabled', 'translated', 'english_passthrough', 'unspecified_passthrough']
    processor_version: str | None = Field(default=None, min_length=1)
    translator_model: str | None = Field(default=None, min_length=1)
    translator_revision: str | None = Field(default=None, min_length=1)
    translator_preprocessing: str | None = Field(default=None, min_length=1)
    cache_hit: bool = False

    @model_validator(mode='after')
    def valid_provenance(self) -> Self:
        if self.original_query != self.original_query.strip() or self.retrieval_query != self.retrieval_query.strip():
            raise ValueError('Query provenance must store trimmed query strings.')
        translator_fields = (self.translator_model, self.translator_revision, self.translator_preprocessing)
        if self.mode == 'translated':
            if self.input_language != 'vi' or self.retrieval_language != 'en':
                raise ValueError('Translated mode requires vi input and en retrieval language.')
            if self.processor_version is None or any(v is None for v in translator_fields):
                raise ValueError('Translated mode must record processor and translator pins.')
            return self
        if self.retrieval_query != self.original_query or self.retrieval_language != self.input_language:
            raise ValueError('Non-translated modes must preserve original query and language.')
        if any(v is not None for v in translator_fields) or self.cache_hit:
            raise ValueError('Non-translated modes cannot claim translator pins or cache hit.')
        if self.mode == 'english_passthrough' and (self.input_language != 'en' or self.processor_version is None):
            raise ValueError('English passthrough requires en language and processor version.')
        if self.mode == 'unspecified_passthrough' and (self.input_language != 'und' or self.processor_version is None):
            raise ValueError('Unspecified passthrough requires und language and processor version.')
        return self


class VerifiedCLIPCandidates(TextSearchCandidates):
    # Nội bộ adapter, không nhận identity/provenance từ HTTP request.
    identity: dict | None = None
    query_processing: QueryProcessingProvenance | None = None


class ThresholdDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    state: Literal['accepted', 'rejected_by_threshold', 'empty_before_threshold', 'not_applied']
    reason: Literal['at_or_above_threshold', 'below_threshold', 'no_candidates', 'disabled',
        'language_not_declared', 'language_outside_scope', 'filters_outside_scope', 'identity_unverified', 'identity_outside_scope']
    query_language: Literal['en', 'vi', 'und']
    policy_version: str | None = None
    signal_version: str | None = None
    threshold: float | None = None
    top1_score: float | None = Field(default=None, ge=-1, le=1, allow_inf_nan=False)

    @model_validator(mode='after')
    def valid_decision(self) -> Self:
        from app.core.clip_threshold_policy import POLICY
        if self.state == 'not_applied':
            if (self.reason not in {'disabled', 'language_not_declared', 'language_outside_scope',
                    'filters_outside_scope', 'identity_unverified', 'identity_outside_scope'}
                    or any(v is not None for v in (self.policy_version, self.signal_version, self.threshold, self.top1_score))):
                raise ValueError('Non-applied decision cannot claim active policy or signal.')
            return self
        if (self.query_language != 'en' or self.policy_version != POLICY['decision_version']
                or self.signal_version != POLICY['signal_version'] or self.threshold != POLICY['threshold']):
            raise ValueError('Applied decision must use approved C4 policy.')
        if self.state == 'empty_before_threshold':
            if self.top1_score is not None or self.reason != 'no_candidates':
                raise ValueError('Pre-existing empty has no top1 signal.')
        elif (self.top1_score is None
                or (self.state == 'accepted' and (self.top1_score < self.threshold or self.reason != 'at_or_above_threshold'))
                or (self.state == 'rejected_by_threshold' and (self.top1_score >= self.threshold or self.reason != 'below_threshold'))):
            raise ValueError('Decision must compare full precision top1 with threshold.')
        return self


class CLIPTextSearchResponse(LiveTextSearchResponse):
    threshold_decision: ThresholdDecision
    query_processing: QueryProcessingProvenance | None = None

    @model_validator(mode='after')
    def decision_matches_page(self) -> Self:
        d = self.threshold_decision
        if d.state in {'rejected_by_threshold', 'empty_before_threshold'} and self.pagination.total != 0:
            raise ValueError('Rejected or empty queries expose zero results across all pages.')
        if d.state == 'accepted' and self.pagination.total == 0:
            raise ValueError('Accepted query must retain nonempty candidate window, even on an empty page.')
        qp = self.query_processing
        if qp is not None:
            if qp.original_query != self.query or qp.input_language != d.query_language:
                raise ValueError('Query processing provenance must preserve original query and input language.')
            if qp.mode != 'disabled' and (
                qp.processor_version is None or not self.versions.config_version.endswith('+' + qp.processor_version)
            ):
                raise ValueError('Active query processing must be reflected in versions.config_version.')
        return self

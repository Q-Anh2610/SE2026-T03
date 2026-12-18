"""A4 contract CLIP; RRF/image giữ DTO riêng."""
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.text_search import LiveTextSearchRequest, LiveTextSearchResponse, TextSearchCandidates


class CLIPTextSearchRequest(LiveTextSearchRequest):
    query_language: Literal['en', 'vi', 'und'] = Field(default='und',
        description='Ngôn ngữ do caller khai báo; und=chưa xác định. Không tự nhận diện/dịch. Chỉ en đủ điều kiện ngôn ngữ cho C4.')


class VerifiedCLIPCandidates(TextSearchCandidates):
    # Nội bộ adapter, không nhận identity từ HTTP request.
    identity: dict | None = None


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

    @model_validator(mode='after')
    def decision_matches_page(self) -> Self:
        d = self.threshold_decision
        if d.state in {'rejected_by_threshold', 'empty_before_threshold'} and self.pagination.total != 0:
            raise ValueError('Rejected or empty queries expose zero results across all pages.')
        if d.state == 'accepted' and self.pagination.total == 0:
            raise ValueError('Accepted query must retain nonempty candidate window, even on an empty page.')
        return self

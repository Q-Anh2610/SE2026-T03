"""C4 query-level decision at API boundary; no model/retrieval implementation."""
import json
from app.core.clip_threshold_policy import POLICY


def decide_threshold(request, candidates, *, enabled):
    from app.schemas.clip_threshold import ThresholdDecision
    language = request.query_language
    reason = None
    if not enabled:
        reason = 'disabled'
    elif language == 'und':
        reason = 'language_not_declared'
    elif language != 'en':
        reason = 'language_outside_scope'
    elif request.filters.model_dump(exclude_none=True):
        reason = 'filters_outside_scope'
    elif candidates.identity is None:
        reason = 'identity_unverified'
    else:
        expected_versions = {
            'model_version': POLICY['identity']['sources'][0]['model_id'] + '@' + POLICY['identity']['sources'][0]['model_revision'],
            'index_version': POLICY['identity']['sources'][0]['index_version'],
            'config_version': POLICY['identity']['config_version'],
            'dataset_snapshot': POLICY['identity']['candidate_snapshot'],
        }
        encode = lambda v: json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False)
        if encode(candidates.identity) != encode(POLICY['identity']) or candidates.versions.model_dump() != expected_versions:
            reason = 'identity_outside_scope'
    if reason:
        return ThresholdDecision(state='not_applied', reason=reason, query_language=language)
    top1 = candidates.hits[0].score if candidates.hits else None
    state, reason = ('empty_before_threshold', 'no_candidates') if top1 is None else (
        ('accepted', 'at_or_above_threshold') if top1 >= POLICY['threshold'] else ('rejected_by_threshold', 'below_threshold'))
    return ThresholdDecision(state=state, reason=reason, query_language=language,
        top1_score=top1, threshold=POLICY['threshold'], policy_version=POLICY['decision_version'], signal_version=POLICY['signal_version'])

"""A4 fixture policy/DTO tests, not retrieval quality measurements."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.clip_threshold_policy import POLICY
from app.schemas.clip_threshold import CLIPTextSearchRequest, ThresholdDecision, VerifiedCLIPCandidates
from app.services.clip_threshold import decide_threshold


def candidates(scores=(0.3, 0.2), **updates):
    source = POLICY['identity']['sources'][0]
    value = {'hits': [{'asset_id': chr(97 + i), 'score': score} for i, score in enumerate(scores)],
        'versions': {'model_version': source['model_id'] + '@' + source['model_revision'],
            'index_version': source['index_version'], 'config_version': source['config_version'],
            'dataset_snapshot': source['dataset_snapshot']}, 'identity': deepcopy(POLICY['identity'])}
    value.update(updates)
    return VerifiedCLIPCandidates.model_validate(value)


def test_packaged_policy_exactly_matches_c4_decision():
    root = Path(__file__).resolve().parents[3]
    decision = json.loads((root / POLICY['source_artifact']).read_bytes())
    assert POLICY['decision_version'] == decision['decision_version']
    for key in ('threshold', 'signal_version', 'identity'):
        assert POLICY[key] == decision['profiles']['clip'][key]
    assert POLICY['threshold'] == 0.26


@pytest.mark.parametrize('score,state', [(0.259999999, 'rejected_by_threshold'),
    (0.26, 'accepted'), (0.260000001, 'accepted')])
def test_full_precision_boundary(score, state):
    decision = decide_threshold(CLIPTextSearchRequest(query='chair', query_language='en'), candidates((score,)), enabled=True)
    assert decision.state == state and decision.top1_score == score
    assert decision.policy_version == POLICY['decision_version']


@pytest.mark.parametrize('enabled,language,filters,identity,reason', [
    (False, 'en', {}, True, 'disabled'),
    (True, 'und', {}, True, 'language_not_declared'),
    (True, 'vi', {}, True, 'language_outside_scope'),
    (True, 'en', {'category': 'chair'}, True, 'filters_outside_scope'),
    (True, 'en', {}, False, 'identity_unverified'),
])
def test_outside_scope_does_not_claim_policy_or_signal(enabled, language, filters, identity, reason):
    value = candidates((0.1,))
    if not identity:
        value = value.model_copy(update={'identity': None})
    decision = decide_threshold(CLIPTextSearchRequest(query='chair', query_language=language, filters=filters), value, enabled=enabled)
    assert decision.state == 'not_applied' and decision.reason == reason
    assert all(getattr(decision, key) is None for key in ('policy_version', 'signal_version', 'top1_score', 'threshold'))


@pytest.mark.parametrize('change', ['snapshot', 'model', 'revision', 'index', 'config', 'manifest',
    'collection', 'vector', 'audit', 'limit', 'filters', 'score_type', 'index_hash', 'result_versions'])
def test_identity_mismatch_never_applies_threshold(change):
    value = candidates((0.1,))
    identity = deepcopy(value.identity)
    source = identity['sources'][0]
    if change == 'result_versions':
        value = value.model_copy(update={'versions': value.versions.model_copy(update={'index_version': 'other-index'})})
    elif change in {'snapshot', 'config', 'manifest', 'filters', 'score_type'}:
        key = {'snapshot': 'candidate_snapshot', 'config': 'config_version', 'manifest': 'source_manifest_sha256'}.get(change, change)
        identity[key] = {'license': 'by'} if change == 'filters' else 'other'
    else:
        key = {'model': 'model_id', 'revision': 'model_revision', 'index': 'index_version',
            'vector': 'vector_name', 'audit': 'audit_policy', 'limit': 'candidate_limit', 'index_hash': 'index_manifest_sha256'}.get(change, change)
        source[key] = 1000 if change == 'limit' else 'other'
    value = value.model_copy(update={'identity': identity})
    decision = decide_threshold(CLIPTextSearchRequest(query='chair', query_language='en'), value, enabled=True)
    assert decision.state == 'not_applied' and decision.reason == 'identity_outside_scope'


def test_empty_and_unidentified_language_are_separate_from_rejection():
    value = candidates(())
    en = decide_threshold(CLIPTextSearchRequest(query='chair', query_language='en'), value, enabled=True)
    und = decide_threshold(CLIPTextSearchRequest(query='chair'), value, enabled=True)
    assert en.state == 'empty_before_threshold' and en.top1_score is None
    assert und.state == 'not_applied' and und.reason == 'language_not_declared'


@pytest.mark.parametrize('payload', [
    {'query_language': 'de'}, {'query_language': None}, {'threshold': 0.9}, {'identity': {}},
])
def test_request_cannot_override_policy_or_identity(payload):
    with pytest.raises(ValidationError):
        CLIPTextSearchRequest(query='chair', **payload)


def test_decision_rejects_inconsistent_boundary_and_fake_policy():
    value = decide_threshold(CLIPTextSearchRequest(query='chair', query_language='en'), candidates((0.3,)), enabled=True)
    for changes in ({'state': 'rejected_by_threshold'}, {'threshold': 0.4}, {'policy_version': 'fake'}, {'query_language': 'vi'}):
        with pytest.raises(ValidationError):
            ThresholdDecision.model_validate({**value.model_dump(), **changes})

"""Swagger illustration only; never used as retrieval fallback or runtime versions."""
from app.api.examples import ASSET_EXAMPLE


def rrf_example():
    sources = []
    for source, model, revision in [
        ('clip_text_to_preview', 'openai/clip-vit-base-patch32', '3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268'),
        ('e5_text_to_metadata', 'intfloat/multilingual-e5-small', '614241f622f53c4eeff9890bdc4f31cfecc418b3'),
    ]:
        sources.append({'source': source, 'model_id': model, 'model_revision': revision,
            'index_version': 'example-index-' + source, 'config_version': 'example-source-config',
            'dataset_snapshot': 'example-shared-snapshot', 'source_manifest_sha256': 'a' * 64,
            'index_manifest_ref': source + '/index-manifest.json', 'index_manifest_sha256': 'b' * 64,
            'collection': 'example-collection', 'vector_name': 'example-vector', 'candidate_limit': 200,
            'corpus_sha256': 'c' * 64 if source.startswith('e5') else None,
            'recipe_version': 'example-recipe' if source.startswith('e5') else None,
            'corpus_manifest_sha256': 'd' * 64 if source.startswith('e5') else None,
            'audit_policy': 'exact-pre-post-local-cosine-transition-v1'})
    contributions = [{'source': sources[0]['source'], 'rank': 1, 'contribution': 1 / 21},
                     {'source': sources[1]['source'], 'rank': 1, 'contribution': 1 / 21}]
    return {'query_id': '00000000-0000-4000-8000-000000000215',
        'search_event_id': '00000000-0000-4000-8000-000000000215', 'query': 'wooden chair', 'mock': False,
        'pagination': {'page': 1, 'limit': 12, 'total': 1, 'pages': 1, 'has_next': False},
        'versions': {'model_version': sources[0]['model_id'] + '@' + sources[0]['model_revision'],
            'index_version': sources[0]['index_version'], 'config_version': 'example-frozen-text-version',
            'dataset_snapshot': 'example-shared-snapshot', 'sources': sources,
            'source_manifest_sha256': 'a' * 64, 'candidate_ids_sha256': 'b' * 64,
            'corpus_sha256': 'c' * 64, 'recipe_version': 'example-recipe',
            'parameters': {'rank_constant': 20, 'weights': [1, 1], 'cutoff': 200,
                'clip_candidate_limit': 200, 'e5_candidate_limit': 200,
                'frozen_config_sha256': '1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5'}},
        'results': [{'asset_id': 'example-chair', 'rank': 1,
            'asset': {**ASSET_EXAMPLE, 'asset_id': 'example-chair', 'source': 'example'},
            'score': sum(c['contribution'] for c in contributions), 'score_type': 'rrf',
            'contributions': contributions, 'retrieval_sources': [s['source'] for s in sources],
            'explanation': 'Ví dụ minh họa RRF; không phải cosine hay phần trăm tương đồng.'}]}

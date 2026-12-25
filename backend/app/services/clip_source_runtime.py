"""C4-compatible CLIPTextSource lifecycle; audits and identity from Chi's source."""
from dataclasses import asdict
import logging

from app.schemas.clip_threshold import VerifiedCLIPCandidates
from app.schemas.text_search import SearchExecutionVersions
from app.services.text_search import SearchAdapterClosed, SearchUnavailable
from app.services.text_search_runtime import LockedSearchAdapter, load_encoder, open_client

logger = logging.getLogger(__name__)


class CLIPSourceAdapter(LockedSearchAdapter):
    def search_text(self, query, filters, *, candidate_limit=200):
        from app.search.vector_search import SearchUnavailableError
        with self.acquire_lock():
            if self.closed:
                raise SearchAdapterClosed('closed')
            try:
                result = self.service.search_text(query, filters, candidate_limit=candidate_limit)
                source = asdict(result.provenance)
                identity = {'score_type': result.score_type, 'config_version': source['config_version'],
                    'candidate_snapshot': source['dataset_snapshot'],
                    'source_manifest_sha256': source['source_manifest_sha256'],
                    'filters': result.filters, 'sources': [source]}
                return VerifiedCLIPCandidates(
                    hits=[{'asset_id': hit.asset_id, 'score': hit.score} for hit in result.hits], identity=identity,
                    versions=SearchExecutionVersions(model_version=source['model_id'] + '@' + source['model_revision'],
                        index_version=source['index_version'], config_version=source['config_version'], dataset_snapshot=source['dataset_snapshot']))
            except SearchUnavailableError:
                raise SearchUnavailable('clip_source_unavailable') from None


def build_clip_source_service(settings):
    client = None
    try:
        from app.search.experimental_text_search import CLIPTextSource
        manifest = settings.text_index_manifest.resolve()
        if manifest.name != 'index-manifest.json' or settings.text_index_root is None:
            raise ValueError('Source requires index-manifest.json and input root.')
        if settings.text_qdrant_local_path is not None:
            storage = settings.text_qdrant_local_path.resolve()
            reference = manifest.parent / 'qdrant'
            if storage == reference or storage.is_relative_to(reference):
                raise ValueError('Use a private storage copy.')
        client = open_client(settings)
        encoder = load_encoder()
        source = CLIPTextSource(encoder, client, manifest.parent, input_root=settings.text_index_root)
        encoder.encode_text('warmup')
        return CLIPSourceAdapter(source, client, lock_timeout_seconds=settings.search_lock_timeout_seconds)
    except Exception as exc:
        if client is not None:
            client.close()
        logger.error('CLIP source bootstrap unavailable: %s', type(exc).__name__)
        return None

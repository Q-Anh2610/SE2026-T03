"""A3 lifecycle: pinned offline models, explicit private Qdrant copies."""

from contextlib import ExitStack, closing
import logging
from pathlib import Path

from app.services.text_search import SearchAdapterClosed, SearchUnavailable
from app.services.text_search_runtime import LockedSearchAdapter

logger = logging.getLogger(__name__)
FROZEN_SHA256 = '1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5'


class RRFTextSearchAdapter(LockedSearchAdapter):
    def search_text(self, query, filters):
        from app.search.vector_search import SearchUnavailableError
        with self.acquire_lock():
            if self.closed:
                raise SearchAdapterClosed('closed')
            try:
                return self.service.search_text(query, filters)
            except SearchUnavailableError:
                raise SearchUnavailable('rrf_dependency_unavailable') from None


def load_rrf_encoders():
    from app.embedding.clip_encoder import CLIPEncoder
    from app.embedding.e5_encoder import E5Encoder
    return CLIPEncoder(device='cpu', local_files_only=True), E5Encoder(device='cpu', local_files_only=True)


def open_private_client(path, references):
    from qdrant_client import QdrantClient
    if path is None:
        raise ValueError('Explicit private storage copies required.')
    path = path.resolve()
    if any(path == p.resolve() or path.is_relative_to(p.resolve()) for p in references):
        raise ValueError('Reference storage cannot be used as runtime storage.')
    if not (path / 'meta.json').is_file():
        raise ValueError('Existing private storage required.')
    return QdrantClient(path=str(path), force_disable_check_same_thread=True)


def build_rrf_service(settings):
    try:
        from app.search.frozen_retrieval_config import load_frozen_config
        from app.search.frozen_text_search import create_frozen_text_search_service
        frozen = load_frozen_config(settings.text_rrf_frozen_config,
            expected_sha256=FROZEN_SHA256, repo_root=settings.text_rrf_repo_root, verify_local_inputs=True)
        refs = [frozen.clip_index_root / 'qdrant', frozen.e5_index_root / 'qdrant']
        repo = Path(__file__).resolve().parents[3]
        pins_root = settings.text_rrf_repo_root.resolve()
        refs += [repo / root.resolve().relative_to(pins_root) / 'qdrant'
                 for root in (frozen.clip_index_root, frozen.e5_index_root)]
        if settings.text_rrf_clip_storage is not None and settings.text_rrf_e5_storage is not None:
            if settings.text_rrf_clip_storage.resolve() == settings.text_rrf_e5_storage.resolve():
                raise ValueError('Separate CLIP/E5 storage copies required.')
        with ExitStack() as stack:
            clip_client = stack.enter_context(closing(open_private_client(settings.text_rrf_clip_storage, refs)))
            e5_client = stack.enter_context(closing(open_private_client(settings.text_rrf_e5_storage, refs)))
            clip_encoder, e5_encoder = load_rrf_encoders()
            service = create_frozen_text_search_service(frozen=frozen,
                clip_encoder=clip_encoder, clip_client=clip_client, e5_encoder=e5_encoder, e5_client=e5_client)
            # Initialize both CPU inference paths before receiving HTTP requests.
            clip_encoder.encode_text('warmup')
            e5_encoder.encode_text('warmup')
            return RRFTextSearchAdapter(
                service, stack.pop_all(), lock_timeout_seconds=settings.search_lock_timeout_seconds,
            )
    except Exception as exc:
        logger.error('RRF bootstrap unavailable: %s', type(exc).__name__)
        return None

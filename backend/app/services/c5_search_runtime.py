"""Opt-in C5 CLIP runtime for both HTTP routes; one encoder/client/lock per app."""

import logging
import time

from app.schemas.clip_threshold import QueryProcessingProvenance, VerifiedCLIPCandidates
from app.schemas.text_search import LiveTextSearchRequest, TextSearchCandidates
from app.search import snapshot_index as index
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import QdrantStore
from app.search.text_search import TextSearchService
from app.search.vector_search import SearchUnavailableError
from app.services.text_search import SearchAdapterClosed, SearchInputError, SearchUnavailable
from app.services.text_search_runtime import CLIPTextSearchAdapter, load_encoder


logger = logging.getLogger(__name__)
C5_CLIP_MANIFEST_SHA256 = "8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd"
VI_WARMUP_QUERY = "ghế"
VI_WARMUP_TIMEOUT_SECONDS = 60.0
VI_QUERY_TOO_LONG_MESSAGE = "Truy vấn tiếng Việt quá dài. Vui lòng rút ngắn câu tìm kiếm."


def _to_query_provenance(processed) -> QueryProcessingProvenance:
    return QueryProcessingProvenance(
        original_query=processed.original_query,
        input_language=processed.input_language if processed.input_language is not None else "und",
        retrieval_query=processed.retrieval_query,
        retrieval_language=processed.retrieval_language if processed.retrieval_language is not None else "und",
        mode=processed.mode,
        processor_version=processed.processor_version,
        translator_model=processed.translator_model,
        translator_revision=processed.translator_revision,
        translator_preprocessing=processed.translator_preprocessing,
        cache_hit=processed.cache_hit,
    )


def load_vi_translator(settings):
    """Load pinned offline Marian translator once at startup when VI query processing is enabled."""
    from app.embedding.vi_translator import MarianVITranslator

    return MarianVITranslator(root=settings.c5_vi_translator_path)


def _check_vi_input_token_limit(processor, query: str) -> None:
    """Reject deterministic >128-token Vietnamese inputs with 400 before translation."""
    from app.embedding import vi_translator as mt
    from app.search import vi_query

    tokenizer = getattr(processor.translator, "tokenizer", None)
    if not callable(tokenizer):
        return
    normalized = vi_query.clean_query(query, normalize=True)
    if not processor._lock.acquire(timeout=processor.config.translation_timeout_seconds):
        raise SearchUnavailable("translation_timeout")
    try:
        encoded = tokenizer(normalized, return_tensors="pt", truncation=False)
        token_count = encoded["input_ids"].shape[-1]
    except Exception:
        # Let QueryProcessor handle dependency/tokenizer failures as 503.
        return
    finally:
        processor._lock.release()
    if token_count > mt.MAX_INPUT_TOKENS:
        raise SearchInputError("INVALID_REQUEST", VI_QUERY_TOO_LONG_MESSAGE)


class C5SearchAdapter(CLIPTextSearchAdapter):
    """Existing retrieval implementations share the same lock and client closure."""

    def __init__(self, encoder, store, client, *, vi_service=None, lock_timeout_seconds: float | None = None):
        super().__init__(TextSearchService(encoder, store), client, lock_timeout_seconds=lock_timeout_seconds)
        self.image_service = ImageSearchService(encoder, store)
        self.vi_service = vi_service

    def search_text(self, query, filters, *, query_language=None, candidate_limit=200):
        if self.vi_service is None:
            with self.acquire_lock():
                if self.closed:
                    raise SearchAdapterClosed("closed")
                try:
                    return self.service.search_text(query, filters, candidate_limit=candidate_limit)
                except SearchUnavailableError:
                    raise SearchUnavailable("retrieval_unavailable") from None

        from app.search import vi_query

        if self.closed:
            raise SearchAdapterClosed("closed")
        if query_language not in (None, "und", "en", "vi"):
            raise ValueError("query_language_must_be_en_vi_und_or_none")
        if type(candidate_limit) is not int or not 1 <= candidate_limit <= 200:
            raise ValueError("candidate_limit_must_be_1_to_200")
        vi_language = None if query_language in (None, "und") else query_language
        request = LiveTextSearchRequest(query=vi_query.clean_query(query), filters=filters)

        # Verify CLIP/C5 pins before running Marian translation outside the CLIP/Qdrant lock.
        # QueryProcessor serializes Marian with its own RLock and cooperative deadline so
        # slow Vietnamese translations do not block image or English searches.
        processor = self.vi_service.processor
        if processor.config.enabled:
            encoder = self.service.encoder
            actual = (encoder.model_id, encoder.revision, encoder.dimension, encoder.preprocessing_version)
            if actual != vi_query.CLIP_PIN:
                raise SearchUnavailable("translation_requires_pinned_clip")
            config = self.service.store.config
            if (config.dataset_snapshot, config.index_version) != (vi_query.C5_SNAPSHOT, vi_query.C5_INDEX):
                raise SearchUnavailable("translation_requires_c5_index")
            if vi_language == "vi":
                _check_vi_input_token_limit(processor, request.query)

        try:
            processed = processor.process(request.query, query_language=vi_language)
        except SearchUnavailableError as exc:
            raise SearchUnavailable(exc.reason) from None

        with self.acquire_lock():
            if self.closed:
                raise SearchAdapterClosed("closed")
            try:
                candidates = self.service.search_text(
                    processed.retrieval_query, request.filters, candidate_limit=candidate_limit,
                )
            except SearchUnavailableError as exc:
                raise SearchUnavailable(exc.reason) from None

        if processor.config.enabled:
            versions = candidates.versions.model_copy(update={
                "config_version": f"{candidates.versions.config_version}+{processed.processor_version}",
            })
            candidates = TextSearchCandidates(hits=candidates.hits, versions=versions)

        return VerifiedCLIPCandidates(
            hits=candidates.hits,
            versions=candidates.versions,
            query_processing=_to_query_provenance(processed),
        )

    def search_image(self, image_bytes, filters, *, candidate_limit=200):
        with self.acquire_lock():
            if self.closed:
                raise SearchAdapterClosed("closed")
            try:
                return self.image_service.search_image(image_bytes, filters, candidate_limit=candidate_limit)
            except SearchUnavailableError:
                raise SearchUnavailable("retrieval_unavailable") from None


def open_private_client(path, reference_root):
    """Open only an existing private local copy, never the handed-off package."""
    from qdrant_client import QdrantClient

    path, reference_root = path.resolve(), reference_root.resolve()
    if (path == reference_root or path.is_relative_to(reference_root)
            or reference_root.is_relative_to(path)):
        raise ValueError("Separate private C5 storage is required.")
    if not path.is_dir() or not (path / "meta.json").is_file():
        raise ValueError("Existing private C5 storage is required.")
    return QdrantClient(path=str(path), force_disable_check_same_thread=True)


def build_c5_search_service(settings):
    """Fail closed before model load on pin/profile/input/storage mismatch.

    Startup audits the cold copy, loads CLIP once and warms each query modality
    once without retrieval/events. When VI query processing is enabled, also
    verifies C5/CLIP pins, loads the pinned offline translator once and warms it
    with a fixed query without caching or DB writes. No rebuild, collection
    creation or upsert. A bootstrap error leaves both routes unavailable,
    without legacy fallback.
    """
    client = None
    try:
        if not settings.c5_search_enabled:
            return None
        if (settings.text_search_source != "service" or settings.image_search_source != "service"
                or settings.text_search_mode != "clip" or settings.text_threshold_enabled):
            raise ValueError("Incompatible C5 runtime selection.")
        if (settings.c5_index_manifest is None or settings.c5_qdrant_local_path is None
                or settings.c5_index_manifest_sha256 != C5_CLIP_MANIFEST_SHA256):
            raise ValueError("Explicit C5 manifest, pinned SHA-256 and private storage required.")
        manifest_path = settings.c5_index_manifest.resolve()
        if manifest_path.name != "index-manifest.json":
            raise ValueError("C5 requires index-manifest.json.")
        root = manifest_path.parent
        manifest, prepared = index.load_index(root, expected_manifest_sha256=C5_CLIP_MANIFEST_SHA256)
        if manifest["profile"] != "clip":
            raise ValueError("C5 HTTP routes require the CLIP profile.")
        store_config = index.index_config(prepared, "clip")
        if settings.c5_vi_query_enabled:
            from app.search import vi_query
            if (store_config.dataset_snapshot, store_config.index_version) != (vi_query.C5_SNAPSHOT, vi_query.C5_INDEX):
                raise ValueError("VI query translation requires pinned C5 snapshot and index.")
        client = open_private_client(settings.c5_qdrant_local_path, root)
        # The native manifest pins IDs, metadata and the exact persisted vectors.
        # Audit once before the first Qdrant cosine query changes its RAM matrix.
        if index.audit_index(prepared, "clip", client) != manifest["audit"]:
            raise ValueError("C5 private storage differs from the pinned audit.")
        encoder = load_encoder()
        index.check_encoder(prepared, "clip", encoder)
        encoder.encode_text("warmup")
        from PIL import Image
        with Image.new("RGB", (224, 224)) as image:
            encoder.encode_images([image], batch_size=1)
        store = QdrantStore(client, collection_name=manifest["collection"], config=store_config)
        if settings.c5_vi_query_enabled:
            from app.search import vi_query
            actual_clip = (encoder.model_id, encoder.revision, encoder.dimension, encoder.preprocessing_version)
            if actual_clip != vi_query.CLIP_PIN:
                raise ValueError("VI query translation requires pinned CLIP encoder.")
            translator = load_vi_translator(settings)
            processor = vi_query.QueryProcessor(
                vi_query.QueryProcessingConfig(
                    enabled=True,
                    cache_size=settings.c5_vi_query_cache_size,
                    translation_timeout_seconds=settings.c5_vi_query_timeout_seconds,
                ),
                translator,
            )
            # Warm up Marian CPU kernels once at startup without populating LRU cache.
            warmed = translator.translate(VI_WARMUP_QUERY, deadline=time.monotonic() + VI_WARMUP_TIMEOUT_SECONDS)
            vi_query.clean_query(warmed, normalize=True)
            adapter = C5SearchAdapter(
                encoder, store, client, lock_timeout_seconds=settings.search_lock_timeout_seconds,
            )
            adapter.vi_service = vi_query.VITextSearchService(adapter.service, processor)
            return adapter
        return C5SearchAdapter(
            encoder, store, client, lock_timeout_seconds=settings.search_lock_timeout_seconds,
        )
    except Exception as exc:
        if client is not None:
            try:
                client.close()
            except Exception as cleanup_error:
                logger.error("C5 bootstrap cleanup unavailable: %s", type(cleanup_error).__name__)
        logger.error("C5 search bootstrap unavailable: %s", type(exc).__name__)
        return None

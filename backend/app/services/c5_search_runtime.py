"""Opt-in C5 CLIP runtime for both HTTP routes; one encoder/client/lock per app."""

import logging

from app.search import snapshot_index as index
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import QdrantStore
from app.search.text_search import TextSearchService
from app.search.vector_search import SearchUnavailableError
from app.services.text_search import SearchAdapterClosed, SearchUnavailable
from app.services.text_search_runtime import CLIPTextSearchAdapter, load_encoder


logger = logging.getLogger(__name__)
C5_CLIP_MANIFEST_SHA256 = "8f14d72383ca0d390664be93d5d2ef19c31cb74749ec9b6b63636c96e30120cd"


class C5SearchAdapter(CLIPTextSearchAdapter):
    """Existing retrieval implementations share the same lock and client closure."""

    def __init__(self, encoder, store, client, *, lock_timeout_seconds: float | None = None):
        super().__init__(TextSearchService(encoder, store), client, lock_timeout_seconds=lock_timeout_seconds)
        self.image_service = ImageSearchService(encoder, store)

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
    once without retrieval/events. No rebuild, collection creation or upsert.
    A bootstrap error leaves both routes unavailable, without legacy fallback.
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
        store = QdrantStore(client, collection_name=manifest["collection"],
                            config=index.index_config(prepared, "clip"))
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

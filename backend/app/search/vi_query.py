"""Opt-in VI query processing + CLIP retrieval interface for #240.

No HTTP/DB/schema changes. API owner integrates QuerySearchResult explicitly;
discarding its query provenance is not a complete integration.
"""

from collections import OrderedDict
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from threading import RLock
import time
import unicodedata

from app.embedding import vi_translator as mt
from app.schemas.text_search import LiveTextSearchRequest, TextSearchCandidates
from app.search.text_search import TextSearchService
from app.search.vector_search import SearchUnavailableError


POLICY_VERSION = "issue240-vi-query-v1"
CLIP_PIN = ("openai/clip-vit-base-patch32", "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
            512, "clip-slow-processor-rgb-l2-v1")
C5_SNAPSHOT = "home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73"
C5_INDEX = "issue218-home-interior-1000-v1-clip-v1"


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode("utf-8")).hexdigest()


def clean_query(value, *, normalize=False):
    if not isinstance(value, str):
        raise ValueError("query_must_be_string")
    value = value.strip()
    if not 1 <= len(value) <= 500:
        raise ValueError("query_length")
    if any(unicodedata.category(c) in {"Cc", "Cs"} and c not in "\t\r\n" for c in value):
        raise ValueError("query_invalid_character")
    if normalize:
        value = " ".join(unicodedata.normalize("NFC", value).split())
    return value


@dataclass(frozen=True)
class QueryProcessingConfig:
    enabled: bool = False
    cache_size: int = 128
    translation_timeout_seconds: float = 10.0

    def __post_init__(self):
        if type(self.enabled) is not bool or type(self.cache_size) is not int or not 0 <= self.cache_size <= 512:
            raise ValueError("invalid_query_processing_config")
        if (type(self.translation_timeout_seconds) not in {int, float}
                or not 0 < self.translation_timeout_seconds <= 10):
            raise ValueError("invalid_translation_timeout")

    @property
    def version(self):
        identity = {
            "policy": POLICY_VERSION, "config": asdict(self),
            "translator": [mt.MODEL_ID, mt.MODEL_REVISION, mt.PREPROCESSING_VERSION],
            "files": mt.FILES, "dependencies": mt.DEPENDENCIES,
            "max_input_tokens": mt.MAX_INPUT_TOKENS, "max_new_tokens": mt.MAX_NEW_TOKENS,
            "num_beams": 1, "do_sample": False,
        }
        return f"{POLICY_VERSION}-{digest(identity)}"


@dataclass(frozen=True)
class ProcessedQuery:
    original_query: str
    input_language: str | None
    retrieval_query: str
    retrieval_language: str | None
    mode: str
    processor_version: str
    translator_model: str | None = None
    translator_revision: str | None = None
    translator_preprocessing: str | None = None
    cache_hit: bool = False


class QueryProcessor:
    """Explicit language only. Mixed text labelled vi is translated as a whole.

    Missing language is a recorded passthrough, never inferred from accents.
    Cache is bounded/in-memory/per-instance and stores successes only. No logs.
    """

    def __init__(self, config=None, translator=None):
        self.config = config if config is not None else QueryProcessingConfig()
        if not isinstance(self.config, QueryProcessingConfig):
            raise TypeError("QueryProcessingConfig required")
        self.translator = translator
        self._cache = OrderedDict()
        self._lock = RLock()
        if self.config.enabled:
            self._check_translator()

    def _check_translator(self):
        actual = tuple(getattr(self.translator, name, None) for name in
                       ("model_id", "revision", "preprocessing_version"))
        if actual != (mt.MODEL_ID, mt.MODEL_REVISION, mt.PREPROCESSING_VERSION):
            raise SearchUnavailableError("translation_version_mismatch")

    def process(self, query, *, query_language=None):
        if query_language is not None and query_language not in ("vi", "en"):
            raise ValueError("query_language_must_be_vi_en_or_none")
        original = clean_query(query)
        config = self.config
        if not config.enabled or query_language != "vi":
            mode = "disabled" if not config.enabled else ("english_passthrough" if query_language == "en"
                                                         else "unspecified_passthrough")
            return ProcessedQuery(original, query_language, original, query_language, mode, config.version)
        self._check_translator()
        normalized = clean_query(original, normalize=True)
        key = digest([config.version, normalized])
        deadline = time.monotonic() + config.translation_timeout_seconds
        if not self._lock.acquire(timeout=config.translation_timeout_seconds):
            raise SearchUnavailableError("translation_timeout")
        try:
            if time.monotonic() >= deadline:
                raise SearchUnavailableError("translation_timeout")
            hit = key in self._cache
            if hit:
                translated = self._cache.pop(key)
                self._cache[key] = translated
            else:
                try:
                    translated = self.translator.translate(normalized, deadline=deadline)
                    translated = clean_query(translated, normalize=True)
                except TimeoutError:
                    raise SearchUnavailableError("translation_timeout") from None
                except Exception:
                    raise SearchUnavailableError("translation_unavailable") from None
                if time.monotonic() >= deadline:
                    raise SearchUnavailableError("translation_timeout")
                if config.cache_size:
                    self._cache[key] = translated
                    if len(self._cache) > config.cache_size:
                        self._cache.popitem(last=False)
            return ProcessedQuery(original, "vi", translated, "en", "translated", config.version,
                                  mt.MODEL_ID, mt.MODEL_REVISION, mt.PREPROCESSING_VERSION, hit)
        finally:
            self._lock.release()


@dataclass(frozen=True)
class QuerySearchResult:
    candidates: TextSearchCandidates
    query: ProcessedQuery


class VITextSearchService:
    """Shared product/evaluation path; owns no Qdrant client, event or lifecycle.

    Caller supplies its C5 TextSearchService and serializes access with the
    existing shared text/image adapter lock. Index guards remain in baseline.
    """

    def __init__(self, baseline: TextSearchService, processor: QueryProcessor):
        if not isinstance(baseline, TextSearchService) or not isinstance(processor, QueryProcessor):
            raise TypeError("TextSearchService and QueryProcessor required")
        self.baseline, self.processor = baseline, processor

    def search_text(self, query, filters, *, query_language=None, candidate_limit=200):
        if type(candidate_limit) is not int or not 1 <= candidate_limit <= 200:
            raise ValueError("candidate_limit_must_be_1_to_200")
        request = LiveTextSearchRequest(query=clean_query(query), filters=filters)
        # Check before translation, then search_by_vector still validates store/payloads.
        if self.processor.config.enabled:
            encoder = self.baseline.encoder
            actual = (encoder.model_id, encoder.revision, encoder.dimension, encoder.preprocessing_version)
            if actual != CLIP_PIN:
                raise SearchUnavailableError("translation_requires_pinned_clip")
            config = self.baseline.store.config
            if (config.dataset_snapshot, config.index_version) != (C5_SNAPSHOT, C5_INDEX):
                raise SearchUnavailableError("translation_requires_c5_index")
        processed = self.processor.process(request.query, query_language=query_language)
        result = self.baseline.search_text(processed.retrieval_query, request.filters,
                                          candidate_limit=candidate_limit)
        if self.processor.config.enabled:
            versions = result.versions.model_copy(update={
                "config_version": f"{result.versions.config_version}+{processed.processor_version}",
            })
            result = TextSearchCandidates(hits=result.hits, versions=versions)
        return QuerySearchResult(result, processed)

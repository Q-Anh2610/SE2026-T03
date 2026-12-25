"""#244 query-level OOD wrapper, before pagination; no HTTP/event/lifecycle changes."""

from dataclasses import asdict, dataclass

from app.schemas.text_search import TextSearchCandidates, TextSearchFilters
from app.search.vi_ood_policy import OODPolicy, canonical, expected_identity, load_policy, require
from app.search.vi_query import QuerySearchResult, VITextSearchService
from app.search.vector_search import SearchUnavailableError


def processor_language(api_language):
    """Explicit API en/vi/und -> #240 en/vi/None; keep API input separately."""
    if api_language not in ("en", "vi", "und"):
        raise ValueError("api_query_language_must_be_en_vi_und")
    return None if api_language == "und" else api_language


@dataclass(frozen=True)
class OODConfig:
    enabled: bool = False

    def __post_init__(self):
        require(type(self.enabled) is bool, "ood_enabled_must_be_bool")


@dataclass(frozen=True)
class C5Binding:
    """Server-side receipt tied to the audited service/store/encoder instances.

    Construct with verify_c5_binding, never from HTTP or four version strings.
    Caller owns a cold private client and the shared text/image adapter lock.
    """
    service: VITextSearchService
    store: object
    encoder: object
    client: object
    identity_json: str


def _actual_identity(service, *, candidate_limit=200):
    baseline, processor = service.baseline, service.processor
    store, encoder = baseline.store, baseline.encoder
    actual = expected_identity()
    config = asdict(store.config)
    actual.update(config)
    actual.update(model_revision=encoder.revision, model_id=encoder.model_id,
                  dimension=encoder.dimension, preprocessing_version=encoder.preprocessing_version,
                  collection=store.collection_name, vector_name=store.vector_name,
                  candidate_limit=candidate_limit, processor_version=processor.config.version,
                  config_version=f"clip-text-exact-all-filtered-v1-k{candidate_limit}+{processor.config.version}")
    # Index config and encoder must agree independently, not overwrite one another.
    require(all(config[k] == actual[k] for k in
                ("model_id", "model_revision", "dimension", "preprocessing_version")),
            "ood_encoder_index_mismatch")
    return actual


def verify_c5_binding(service, index_root):
    """Audit existing cold private C5 store once, before its first cosine query.

    Reads native manifest/inputs and scrolls the supplied client. Never opens
    reference Qdrant storage, creates collections, encodes or loads any model.
    Failure is dependency/config error; it is never an OOD rejection.
    """
    from app.search import snapshot_index as index

    if not isinstance(service, VITextSearchService):
        raise TypeError("VITextSearchService required")
    expected = expected_identity()
    try:
        manifest, prepared = index.load_index(index_root,
            expected_manifest_sha256=expected["index_manifest_sha256"])
        require(manifest["profile"] == "clip" and manifest["asset_count"] == 1000,
                "ood_requires_clip_candidate1000")
        actual = _actual_identity(service)
        require(canonical(actual) == canonical(expected), "ood_binding_identity_mismatch")
        store = service.baseline.store
        require(index.audit_index(prepared, "clip", store.client) == manifest["audit"],
                "ood_binding_cold_audit_mismatch")
        return C5Binding(service, store, service.baseline.encoder, store.client, canonical(actual))
    except Exception:
        raise SearchUnavailableError("ood_binding_unavailable_or_incompatible") from None


@dataclass(frozen=True)
class OODDecision:
    state: str
    reason: str
    input_language: str | None
    retrieval_language: str | None
    policy_version: str | None = None
    signal_version: str | None = None
    policy_sha256: str | None = None
    threshold: float | None = None
    top1_score: float | None = None


@dataclass(frozen=True)
class OODSearchResult:
    raw: QuerySearchResult
    candidates: TextSearchCandidates
    decision: OODDecision


def decide_ood(result, filters, *, service, binding, policy, config,
               mode="clip_text_to_preview", candidate_limit=200):
    """Return a separate decision and raw ranking. No exceptions are swallowed."""
    if not isinstance(result, QuerySearchResult) or not isinstance(config, OODConfig):
        raise TypeError("QuerySearchResult and OODConfig required")
    require(isinstance(policy, OODPolicy), "loaded_OODPolicy_required")
    filters = TextSearchFilters.model_validate(filters)
    candidates, query = result.candidates, result.query
    reason = None
    if not config.enabled:
        reason = "disabled"
    elif mode != "clip_text_to_preview":
        reason = "mode_outside_scope"
    elif query.input_language is None:
        reason = "language_not_declared"
    elif query.input_language != "vi":
        reason = "language_outside_scope"
    elif query.mode != "translated" or query.retrieval_language != "en":
        reason = "processing_outside_scope"
    elif filters.model_dump(exclude_none=True):
        reason = "filters_outside_scope"
    elif candidate_limit != 200:
        reason = "candidate_window_outside_scope"
    elif binding is None:
        reason = "identity_unverified"
    else:
        expected = expected_identity()
        require(isinstance(binding, C5Binding), "invalid_ood_binding")
        if (binding.service is not service or binding.store is not service.baseline.store
                or binding.encoder is not service.baseline.encoder
                or binding.client is not service.baseline.store.client):
            reason = "identity_outside_scope"
        elif (binding.identity_json != policy.identity_json
                or canonical(_actual_identity(service)) != policy.identity_json
                or any(getattr(query, name) != expected[name] for name in
                       ("processor_version", "translator_model", "translator_revision", "translator_preprocessing"))
                or candidates.versions.model_dump() != {
                    "model_version": expected["model_id"] + "@" + expected["model_revision"],
                    "index_version": expected["index_version"],
                    "config_version": expected["config_version"],
                    "dataset_snapshot": expected["dataset_snapshot"]}):
            reason = "identity_outside_scope"
        elif policy.status != "validated_candidate":
            reason = "policy_not_validated"
    if reason:
        decision = OODDecision("not_applied", reason, query.input_language, query.retrieval_language)
        return OODSearchResult(result, candidates, decision)
    # Revalidate before reading the signal (model_copy/model_construct can skip validators).
    candidates = TextSearchCandidates.model_validate(candidates.model_dump())
    score = candidates.hits[0].score if candidates.hits else None
    if score is None:
        state, reason = "empty_before_threshold", "no_candidates"
    elif score >= policy.threshold:
        state, reason = "accepted", "at_or_above_threshold"
    else:
        state, reason = "rejected_by_threshold", "below_threshold"
    decision = OODDecision(state, reason, query.input_language, query.retrieval_language,
                           policy.version, policy.signal_version, policy.sha256, policy.threshold, score)
    visible = (TextSearchCandidates(hits=[], versions=candidates.versions)
               if state == "rejected_by_threshold" else result.candidates)
    return OODSearchResult(result, visible, decision)


class VIOODTextSearchService:
    def __init__(self, service, *, binding=None, config=None, policy=None):
        if not isinstance(service, VITextSearchService):
            raise TypeError("VITextSearchService required")
        self.service, self.binding = service, binding
        self.config = OODConfig() if config is None else config
        require(isinstance(self.config, OODConfig), "OODConfig_required")
        self.policy = load_policy() if policy is None else policy
        require(isinstance(self.policy, OODPolicy), "loaded_OODPolicy_required")

    def search_text(self, query, filters, *, query_language=None, candidate_limit=200):
        filters = TextSearchFilters.model_validate(filters)
        result = self.service.search_text(query, filters, query_language=query_language,
                                          candidate_limit=candidate_limit)
        return decide_ood(result, filters, service=self.service, binding=self.binding,
                          policy=self.policy, config=self.config, candidate_limit=candidate_limit)

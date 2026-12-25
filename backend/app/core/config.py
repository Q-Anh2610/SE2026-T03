"""Đọc .env ở gốc repo, không phụ thuộc thư mục chạy lệnh."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        env_prefix="APP_",
        extra="ignore",
    )

    name: str = Field(default="3D Asset Semantic Search API", min_length=1)
    env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    admin_api_key: SecretStr | None = Field(default=None, min_length=32)
    reindex_enabled: bool = False
    reindex_cache_ready: Path | None = None
    reindex_output_root: Path = Path(__file__).resolve().parents[3] / "data/processed/reindex"
    reindex_timeout_seconds: int = Field(default=1800, ge=10, le=7200)
    database_url: SecretStr | None = Field(default=None, validation_alias="DATABASE_URL")
    postgres_host: str = Field(default="localhost", validation_alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, ge=1, le=65535, validation_alias="POSTGRES_PORT")
    postgres_db: str = Field(default="semantic_search", min_length=1, validation_alias="POSTGRES_DB")
    postgres_user: str = Field(default="semantic", min_length=1, validation_alias="POSTGRES_USER")
    postgres_password: SecretStr | None = Field(default=None, validation_alias="POSTGRES_PASSWORD")
    mock_api_enabled: bool = True
    asset_list_source: Literal["database", "fixture"] = "database"
    text_search_source: Literal["mock", "service"] = "mock"
    text_search_mode: Literal["clip", "rrf"] = "clip"
    text_threshold_enabled: bool = False
    c5_search_enabled: bool = False
    c5_index_manifest: Path | None = None
    c5_index_manifest_sha256: str | None = None
    c5_qdrant_local_path: Path | None = None
    c5_vi_query_enabled: bool = False
    c5_vi_translator_path: Path | None = None
    c5_vi_query_cache_size: int = Field(default=128, ge=0, le=512)
    c5_vi_query_timeout_seconds: float = Field(default=10.0, gt=0, le=10.0)
    text_rrf_repo_root: Path = Path(__file__).resolve().parents[3]
    text_rrf_frozen_config: Path = Path(__file__).resolve().parents[3] / "evaluation/configs/issue114-w6-retrieval.frozen.json"
    text_rrf_clip_storage: Path | None = None
    text_rrf_e5_storage: Path | None = None
    text_index_manifest: Path | None = None
    text_index_root: Path | None = None
    text_qdrant_url: str = "http://127.0.0.1:6333"
    text_qdrant_local_path: Path | None = None
    text_qdrant_api_key: SecretStr | None = None
    image_search_source: Literal["mock", "service"] = "mock"
    feedback_source: Literal["mock", "database"] = "mock"
    image_index_manifest: Path | None = None
    image_index_root: Path | None = None
    image_qdrant_url: str = "http://127.0.0.1:6333"
    image_qdrant_local_path: Path | None = None
    image_qdrant_api_key: SecretStr | None = None
    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:5173", "http://127.0.0.1:5173",
    ])
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_text_requests: int = Field(default=60, ge=1, le=10000)
    rate_limit_image_requests: int = Field(default=20, ge=1, le=10000)
    rate_limit_trust_proxy_headers: bool = False
    qdrant_http_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    search_lock_timeout_seconds: float | None = Field(default=None, gt=0.0, le=300.0)

    @field_validator("c5_vi_translator_path", mode="before")
    @classmethod
    def empty_translator_path_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def c5_runtime_is_explicit(self):
        if self.c5_vi_query_enabled and not self.c5_search_enabled:
            raise ValueError("C5 VI query translation requires C5 search enabled.")
        if self.c5_search_enabled and (
            self.text_search_source != "service" or self.image_search_source != "service"
            or self.text_search_mode != "clip" or self.text_threshold_enabled
        ):
            raise ValueError("C5 requires both service routes, CLIP mode and threshold disabled.")
        return self

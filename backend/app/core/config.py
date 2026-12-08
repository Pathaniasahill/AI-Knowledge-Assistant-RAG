from functools import lru_cache

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.enums.system import AppEnvironment, ProviderKind


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "Knowbase AI"
    app_env: AppEnvironment = AppEnvironment.DEVELOPMENT
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    database_url: str = "postgresql+psycopg://localhost:55432/knowbase"
    redis_url: str = "redis://localhost:56379/0"
    celery_broker_url: str = "redis://localhost:56379/1"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_collection_name: str = "knowledge_chunks"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: SecretStr = SecretStr("")
    minio_secret_key: SecretStr = SecretStr("")
    minio_secure: bool = False
    minio_bucket_name: str = "documents"
    jwt_secret_key: SecretStr = SecretStr("")
    jwt_access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    jwt_refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    llm_provider: ProviderKind = ProviderKind.OPENAI
    openai_api_key: SecretStr = SecretStr("")
    openai_base_url: str | None = None
    llm_model: str = ""
    embedding_provider: ProviderKind = ProviderKind.OPENAI
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=1536, ge=1, le=65536)
    embedding_batch_size: int = Field(default=32, ge=1, le=256)
    provider_timeout_seconds: float = Field(default=60, gt=0, le=300)
    provider_max_retries: int = Field(default=2, ge=0, le=5)
    rag_chunk_size: int = Field(default=500, ge=32, le=8192)
    rag_chunk_overlap: int = Field(default=100, ge=0)
    rag_top_k: int = Field(default=8, ge=1, le=50)
    rag_max_context_tokens: int = Field(default=6000, ge=128, le=32000)
    rag_max_output_tokens: int = Field(default=1200, ge=32, le=8192)
    hybrid_search_enabled: bool = False
    reranking_enabled: bool = False
    max_file_size_mb: int = Field(default=25, ge=1, le=100)
    max_files_per_upload: int = Field(default=10, ge=1, le=50)
    max_document_pages: int = Field(default=1000, ge=1, le=5000)
    max_document_chunks: int = Field(default=10000, ge=1, le=50000)
    worker_concurrency: int = Field(default=2, ge=1, le=16)

    @field_validator("openai_base_url", mode="before")
    @classmethod
    def empty_provider_url(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def check_configuration(self) -> "Settings":
        if self.rag_chunk_overlap >= self.rag_chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be smaller than RAG_CHUNK_SIZE")
        if self.app_env == AppEnvironment.PRODUCTION:
            if len(self.jwt_secret_key.get_secret_value()) < 32:
                raise ValueError("Production requires JWT_SECRET_KEY of at least 32 characters")
            if not self.frontend_url.startswith("https://"):
                raise ValueError("Production FRONTEND_URL must use HTTPS")
            if not self.backend_url.startswith("https://"):
                raise ValueError("Production BACKEND_URL must use HTTPS")
            if not self.minio_secure:
                raise ValueError("Production MinIO access must use TLS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

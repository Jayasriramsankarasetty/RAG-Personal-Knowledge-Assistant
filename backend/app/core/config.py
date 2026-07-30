from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    _env_file = Path(__file__).resolve().parents[3] / ".env"
    model_config = SettingsConfigDict(
        env_file=_env_file, env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # App
    app_name: str = "RAG Knowledge Assistant"
    app_env: Literal["development", "staging", "production"] = "development"
    secret_key: str = "dev-secret-key-change-in-production"
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://raguser:ragpassword@localhost:5432/ragdb"
    database_url_sync: str = "postgresql://raguser:ragpassword@localhost:5432/ragdb"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # LLM
    openai_api_key: str = ""
    gemini_api_key: str = ""
    groq_api_key: str = ""
    # support a local provider for self-hosted LLMs (e.g., Ollama) and a
    # lightweight in-process `pllama` provider when installed
    llm_provider: Literal["openai", "gemini", "groq", "local", "pllama", "ollama", "gpt4all", "mock"] = "groq"
    llm_model: str = "gpt-4o-mini"
    # Base URL for a local LLM HTTP API (e.g. http://host.docker.internal:11434)
    local_llm_base_url: str = "http://host.docker.internal:11434"

    # Embeddings
    embedding_provider: Literal["openai", "sentence_transformers"] = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536

    # Vector DB
    vector_db_provider: Literal["faiss", "pinecone"] = "faiss"
    faiss_index_path: str = "./data/faiss_index"
    pinecone_api_key: str = ""
    pinecone_index_name: str = "rag-index"

    # GCP
    gcp_project_id: str = ""
    gcp_region: str = "us-central1"
    gcs_bucket_name: str = ""

    # Document processing
    max_file_size_mb: int = 50
    chunk_size: int = 512
    chunk_overlap: int = 64
    max_chunks_per_doc: int = 500

    # Retrieval
    top_k_semantic: int = 10
    top_k_bm25: int = 10
    top_k_final: int = 5
    hybrid_alpha: float = 0.5

    # JWT
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Rate limiting
    rate_limit_per_minute: int = 60

    # CORS
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

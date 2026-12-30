from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the Embedding HTTP microservice."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENV: str = Field(default="development", description="Current environment.")
    EMBEDDING_ENGINE: str = Field(
        description="Embedding engine to use, ex: huggingface, openai etc..."
    )
    EMBEDDING_MODEL_NAME: str = Field(
        description="Embedding model to use, ex: all-MiniLM-L6-v2, all-mpnet-base-v2 etc..."
    )
    EMBEDDING_DIMENSION: int = Field(
        gt=0,
        description="Strict geometric vector dimension required by the EMBEDDING_MODEL_NAME (e.g., 384 for all-MiniLM-L6-v2, 768, 1536). "
        "Must match the linked vectorial database active search index.",
    )

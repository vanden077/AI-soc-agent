from enum import StrEnum


class EmbeddingProvider(StrEnum):
    """Supported embedding engines."""

    FASTEMBED = "fastembed"
    # OPENAI = "openai"  # <= here, any other embedding engine

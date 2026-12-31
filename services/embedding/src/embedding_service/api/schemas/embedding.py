from pydantic import BaseModel, Field


class EmbedQueryRequest(BaseModel):
    """Payload for single query vectorization."""

    text: str = Field(
        min_length=1,
        description="Input query text to embed.",
        examples=["Suspicious PowerShell execution with encoded command"],
    )


class EmbedQueryResponse(BaseModel):
    """Response containing a single dense embedding vector."""

    embedding: list[float] = Field(description="Dense vector representation.")


class EmbedDocumentsRequest(BaseModel):
    """Payload for high-performance bulk document vectorization."""

    texts: list[str] = Field(
        min_length=1,
        description="Non-empty list of documents to embed in batch.",
        examples=[["T1059.001 PowerShell", "T1003 OS Credential Dumping"]],
    )


class EmbedDocumentsResponse(BaseModel):
    """Response containing batch dense embedding vectors."""

    embeddings: list[list[float]] = Field(description="Ordered list of dense vectors.")
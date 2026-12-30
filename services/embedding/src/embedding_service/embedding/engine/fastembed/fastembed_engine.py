from fastembed import TextEmbedding

from soc_core.interfaces.embedding.i_embedding_engine import IEmbeddingEngine


class FastEmbedEngine(IEmbeddingEngine[TextEmbedding]):
    """FastEmbed (ONNX) Embedding engine."""

    def __init__(self, model_name: str) -> None:
        self._engine_name = "fastembed"
        self._model_name = model_name
        self._embedding = self._init_embedding()

    def _init_embedding(self) -> TextEmbedding:
        """Initialize FastEmbed TextEmbedding model."""
        return TextEmbedding(model_name=self._model_name)

    def embed_query(self, text: str) -> list[float]:
        """Return text vectorized by FastEmbed.

        :param text: str to vectorize
        :return: vectorized text
        """
        vector = next(iter(self._embedding.embed([text])))
        return vector.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """
        Return a list of text payloads vectorized in parallel by the underlying ONNX engine.
        Leverages native batching and SIMD/AVX CPU instructions.

        :param texts: List of string chunks or compiled nodes to vectorize.
        :return: A memory-contiguous matrix of text embeddings represented as float arrays.
        """
        if not texts:
            return []
        return [vector.tolist() for vector in self._embedding.embed(texts)]

    @property
    def engine_name(self) -> str:
        """Get the engine name."""
        return self._engine_name

    @property
    def model_name(self) -> str:
        """Get the model name."""
        return self._model_name

    @property
    def embedding(self) -> TextEmbedding:
        """Get the embedding instance."""
        return self._embedding

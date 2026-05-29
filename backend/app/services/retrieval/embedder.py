import asyncio, logging
from functools import lru_cache
import numpy as np
from app.core.config import settings

logger = logging.getLogger(__name__)
OPENAI_BATCH = 100
LOCAL_BATCH = 32


class EmbeddingService:
    def __init__(self):
        self.provider = settings.embedding_provider
        self.model = settings.embedding_model
        self._client = None

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.provider == "openai":
            return await self._embed_openai(texts)
        return await self._embed_local(texts)

    async def _embed_openai(self, texts: list[str]) -> list[list[float]]:
        from openai import OpenAI
        if not self._client:
            self._client = OpenAI(api_key=settings.openai_api_key)
        client = self._client
        all_emb = []
        for i in range(0, len(texts), OPENAI_BATCH):
            batch = texts[i:i + OPENAI_BATCH]
            resp = await asyncio.get_event_loop().run_in_executor(
                None, lambda b=batch: client.embeddings.create(input=b, model=self.model)
            )
            all_emb.extend(item.embedding for item in resp.data)
        return all_emb

    async def _embed_local(self, texts: list[str]) -> list[list[float]]:
        model = self._get_local_model()
        all_emb = []
        for i in range(0, len(texts), LOCAL_BATCH):
            batch = texts[i:i + LOCAL_BATCH]
            embs = await asyncio.get_event_loop().run_in_executor(
                None, lambda b=batch: model.encode(b, convert_to_numpy=True, normalize_embeddings=True)
            )
            all_emb.extend(embs.tolist())
        return all_emb

    @lru_cache(maxsize=1)
    def _get_local_model(self):
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(self.model)

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        a, b = np.array(a), np.array(b)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-10))

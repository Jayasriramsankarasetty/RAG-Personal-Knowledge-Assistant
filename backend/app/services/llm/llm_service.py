import logging
from typing import AsyncIterator
from app.core.config import settings
from app.services.retrieval.hybrid_retriever import RetrievedChunk

logger = logging.getLogger(__name__)

MAX_CONTEXT_CHARS = 24000

SYSTEM_PROMPT = """You are a knowledgeable assistant with access to a personal knowledge base.
Answer the user's question using ONLY the provided context chunks.
If the context doesn't contain enough information, say so clearly — do not hallucinate.
Cite which document your answer comes from when relevant. Be concise and accurate."""


class LLMService:
    def __init__(self):
        self.provider = settings.llm_provider
        self.model = settings.llm_model
        self._client = None

    async def stream_answer(self, query: str, chunks: list[RetrievedChunk]) -> AsyncIterator[str]:
        context = self._build_context(chunks)
        messages = self._build_messages(query, context)
        if self.provider == "openai":
            async for token in self._stream_openai(messages):
                yield token
        else:
            async for token in self._stream_gemini(query, context):
                yield token

    async def _stream_openai(self, messages):
        from openai import AsyncOpenAI
        if not self._client:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        stream = await self._client.chat.completions.create(
            model=self.model, messages=messages, stream=True, temperature=0.1, max_tokens=1500,
        )
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def _stream_gemini(self, query, context):
        import google.generativeai as genai
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(self.model)
        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
        async for chunk in await model.generate_content_async(prompt, stream=True):
            if chunk.text:
                yield chunk.text

    async def answer(self, query: str, chunks: list[RetrievedChunk]) -> str:
        context = self._build_context(chunks)
        messages = self._build_messages(query, context)
        if self.provider == "openai":
            from openai import AsyncOpenAI
            if not self._client:
                self._client = AsyncOpenAI(api_key=settings.openai_api_key)
            resp = await self._client.chat.completions.create(
                model=self.model, messages=messages, temperature=0.1, max_tokens=1500,
            )
            return resp.choices[0].message.content
        else:
            import google.generativeai as genai
            genai.configure(api_key=settings.gemini_api_key)
            model = genai.GenerativeModel(self.model)
            prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
            return (await model.generate_content_async(prompt)).text

    def _build_context(self, chunks: list[RetrievedChunk]) -> str:
        parts, budget = [], MAX_CONTEXT_CHARS
        for i, c in enumerate(chunks):
            block = f"[Source {i+1}: {c.document_title}, chunk #{c.chunk_index}]\n{c.content}"
            if sum(len(p) for p in parts) + len(block) > budget:
                break
            parts.append(block)
        return "\n\n".join(parts) or "No relevant context found."

    def _build_messages(self, query: str, context: str) -> list[dict]:
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Context:\n\n{context}\n\n---\n\nQuestion: {query}"},
        ]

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
        elif self.provider == "gemini":
            async for token in self._stream_gemini(query, context):
                yield token
        elif self.provider == "groq":
            async for token in self._stream_groq(messages):
                yield token
        elif self.provider == "gpt4all":
            async for token in self._stream_gpt4all(query, context):
                yield token
        elif self.provider == "mock":
            # Deterministic mock stream for offline demos and testing
            async def _mock_gen():
                resp = f"[MOCK] Answer (demo mode): I cannot access a real model right now. Query: {query}"
                yield resp

            async for token in _mock_gen():
                yield token
        elif self.provider == "pllama":
            async for token in self._stream_pllama(query, context):
                yield token
        else:
            async for token in self._stream_local(query, context):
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

    async def _stream_groq(self, messages):
        """Stream from Groq API (OpenAI-compatible, free tier available)."""
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
        )
        try:
            stream = await client.chat.completions.create(
                model=self.model, messages=messages, stream=True,
                temperature=0.1, max_tokens=1500,
            )
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as exc:
            logger.error("Groq streaming failed (model=%s): %s", self.model, exc)
            yield f"[ERROR] Groq API call failed: {exc}. Check your GROQ_API_KEY."

    async def _stream_gemini(self, query, context):
        import google.generativeai as genai
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(self.model)
        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
        try:
            async for chunk in await model.generate_content_async(prompt, stream=True):
                if chunk.text:
                    yield chunk.text
        except Exception as exc:
            logger.error("Gemini streaming failed (model=%s): %s", self.model, exc)
            # Fallback: try non-streaming
            try:
                resp = await model.generate_content_async(prompt)
                if resp.text:
                    yield resp.text
            except Exception as exc2:
                logger.error("Gemini non-streaming also failed: %s", exc2)
                yield f"[ERROR] Gemini API call failed: {exc2}. Check your GEMINI_API_KEY and model name."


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
        elif self.provider == "groq":
            from openai import AsyncOpenAI
            client = AsyncOpenAI(
                api_key=settings.groq_api_key,
                base_url="https://api.groq.com/openai/v1",
            )
            try:
                resp = await client.chat.completions.create(
                    model=self.model, messages=messages, temperature=0.1, max_tokens=1500,
                )
                return resp.choices[0].message.content
            except Exception as exc:
                logger.error("Groq answer failed (model=%s): %s", self.model, exc)
                return f"[ERROR] Groq API call failed: {exc}. Check your GROQ_API_KEY."
        elif self.provider == "gemini":
            import google.generativeai as genai
            genai.configure(api_key=settings.gemini_api_key)
            model = genai.GenerativeModel(self.model)
            prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
            try:
                return (await model.generate_content_async(prompt)).text
            except Exception as exc:
                logger.error("Gemini answer failed (model=%s): %s", self.model, exc)
                return f"[ERROR] Gemini API call failed: {exc}. Check your GEMINI_API_KEY and model name."
        elif self.provider == "pllama":
            # try in-process pllama use, otherwise fall back to local HTTP
            try:
                    import pllama  # pyright: ignore[reportMissingImports]
            except Exception as exc:
                logger.warning("pllama import failed, falling back to local HTTP: %s", exc)
                # fall through to local HTTP
            else:
                # run potentially blocking generation in a thread
                import asyncio
                from concurrent.futures import ThreadPoolExecutor

                def run_sync():
                    prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
                    if hasattr(pllama, "Model"):
                        Model = pllama.Model
                        try:
                            m = Model(model=self.model)
                        except Exception:
                            m = Model()
                        if hasattr(m, "generate"):
                            res = m.generate(prompt, max_tokens=1500, temperature=0.1)
                            if isinstance(res, str):
                                return res
                            if hasattr(res, "text"):
                                return res.text
                            return str(res)
                    if hasattr(pllama, "generate"):
                        res = pllama.generate(prompt, max_tokens=1500, temperature=0.1)
                        return getattr(res, "text", str(res))
                    return str(pllama)

                loop = asyncio.get_running_loop()
                with ThreadPoolExecutor(max_workers=1) as ex:
                    try:
                        out = await loop.run_in_executor(ex, run_sync)
                        return out
                    except Exception as exc:
                        logger.error("pllama generation failed: %s", exc)

        elif self.provider == "gpt4all":
            # try in-process gpt4all, otherwise fall back to local HTTP
            try:
                from gpt4all import GPT4All
            except Exception as exc:
                logger.warning("gpt4all import failed, falling back to local HTTP: %s", exc)
            else:
                import asyncio
                from concurrent.futures import ThreadPoolExecutor

                def run_sync():
                    prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
                    try:
                        try:
                            m = GPT4All(self.model) if self.model else GPT4All()
                        except TypeError:
                            m = GPT4All(model_name=self.model) if self.model else GPT4All()

                        if hasattr(m, "generate"):
                            res = m.generate(prompt, max_tokens=1500, temperature=0.1)
                            if isinstance(res, str):
                                return res
                            if hasattr(res, "text"):
                                return res.text
                            return str(res)
                    except Exception as exc:
                        logger.error("gpt4all generation failed: %s", exc)
                    return ""

                loop = asyncio.get_running_loop()
                with ThreadPoolExecutor(max_workers=1) as ex:
                    try:
                        out = await loop.run_in_executor(ex, run_sync)
                        return out
                    except Exception as exc:
                        logger.error("gpt4all generation failed: %s", exc)

        elif self.provider == "mock":
            # Deterministic mock response for demos/tests
            return f"[MOCK] Answer (demo mode): I cannot access a real model right now. Query: {query}"

        # local provider (HTTP fallback)
        import httpx
        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
        url = settings.local_llm_base_url.rstrip("/") + "/api/generate"
        payload = {"model": self.model, "prompt": prompt, "temperature": 0.1, "max_tokens": 1500}
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            logger.error("Local LLM request failed: %s", exc)
            return ""

        # extract text similarly to stream
        if isinstance(data, dict) and "text" in data and isinstance(data["text"], str):
            return data["text"]
        # try nested content
        try:
            if isinstance(data, dict) and "content" in data:
                for item in data["content"]:
                    c = item.get("content") or item
                    if isinstance(c, dict) and "text" in c:
                        return c["text"]
        except Exception:
            pass
        return str(data)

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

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

    async def _stream_local(self, query, context):
        """Call a local LLM HTTP API (e.g., Ollama) and yield the full response as a single chunk.
        This is a simple fallback that sends a prompt and yields the returned text.
        """
        import httpx

        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
        # Try Ollama-style endpoint first (/api/generate), then fall back to
        # Text-Generation-Inference (TGI) (/v1/models/{model}/generate).
        ollama_url = settings.local_llm_base_url.rstrip("/") + "/api/generate"
        tgi_url = settings.local_llm_base_url.rstrip("/") + f"/v1/models/{self.model}/generate"

        payload_ollama = {"model": self.model, "prompt": prompt, "temperature": 0.1, "max_tokens": 1500}
        payload_tgi = {"inputs": prompt, "parameters": {"temperature": 0.1, "max_new_tokens": 1500}}

        data = None
        async with httpx.AsyncClient(timeout=60.0) as client:
            # try Ollama-style
            try:
                resp = await client.post(ollama_url, json=payload_ollama)
                if resp.status_code == 200:
                    try:
                        data = resp.json()
                    except Exception:
                        data = resp.text
            except Exception:
                data = None

            # fallback to TGI
            if not data:
                try:
                    resp = await client.post(tgi_url, json=payload_tgi)
                    resp.raise_for_status()
                    try:
                        data = resp.json()
                    except Exception:
                        data = resp.text
                except Exception as exc:
                    logger.error("Local LLM request failed (both endpoints): %s", exc)
                    return

        # Extract text from several common response shapes (Ollama, TGI, HF)
        text = None
        try:
            if isinstance(data, dict):
                # Ollama-like: {"text": "..."} or {"generated": [{"text": "..."}]}
                if "text" in data and isinstance(data["text"], str):
                    text = data["text"]
                elif "generated" in data and isinstance(data["generated"], list):
                    text = data["generated"][0].get("text")
                # TGI-like: {"generated_text": "..."} or {"outputs": [{"generated_text": "..."}]}
                elif "generated_text" in data and isinstance(data["generated_text"], str):
                    text = data["generated_text"]
                elif "outputs" in data and isinstance(data["outputs"], list):
                    out0 = data["outputs"][0]
                    if isinstance(out0, dict) and "generated_text" in out0:
                        text = out0["generated_text"]
                # HF-style results: {"results": [{"text": "..."}]}
                elif "results" in data and isinstance(data["results"], list):
                    r0 = data["results"][0]
                    if isinstance(r0, dict) and "text" in r0:
                        text = r0["text"]
                # nested content arrays
                elif "content" in data:
                    for item in data["content"]:
                        if isinstance(item, dict):
                            c = item.get("content") or item.get("message") or item
                            if isinstance(c, dict) and "text" in c:
                                text = c["text"]
                                break
        except Exception:
            text = None

        if not text:
            try:
                text = str(data)
            except Exception:
                text = ""

        if text:
            yield text

    async def _stream_pllama(self, query, context):
        """Best-effort in-process integration with the `pllama` Python package.
        If `pllama` isn't importable or doesn't expose a compatible API, falls
        back to the existing local HTTP endpoints.
        """
        try:
            import pllama
        except Exception as exc:
            logger.warning("pllama import failed, falling back to local HTTP: %s", exc)
            async for t in self._stream_local(query, context):
                yield t
            return

        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"

        # `pllama` APIs vary; run potentially blocking calls in an executor and
        # return the full response as a single chunk if streaming isn't available.
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        def run_sync_generate():
            # Try a few common shapes for pllama-like libraries
            if hasattr(pllama, "Model"):
                Model = pllama.Model
                try:
                    m = Model(model=self.model)
                except Exception:
                    m = Model()
                if hasattr(m, "generate_stream"):
                    for chunk in m.generate_stream(prompt, max_tokens=1500, temperature=0.1):
                        # yield token text pieces
                        try:
                            yield getattr(chunk, "text", str(chunk))
                        except Exception:
                            yield str(chunk)
                    return
                if hasattr(m, "generate"):
                    res = m.generate(prompt, max_tokens=1500, temperature=0.1)
                    # try common result shapes
                    if isinstance(res, str):
                        yield res
                        return
                    if hasattr(res, "text"):
                        yield res.text
                        return
                    yield str(res)
                    return

            # fallback: try a top-level generate function
            if hasattr(pllama, "generate"):
                res = pllama.generate(prompt, max_tokens=1500, temperature=0.1)
                yield getattr(res, "text", str(res))
                return

            # no compatible API found; return stringified module
            yield str(pllama)

        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=1) as ex:
            # collect results from the sync generator
            try:
                pieces = await loop.run_in_executor(ex, lambda: list(run_sync_generate()))
            except Exception as exc:
                logger.error("pllama generation failed, falling back to local HTTP: %s", exc)
                async for t in self._stream_local(query, context):
                    yield t
                return

        for p in pieces:
            if p:
                yield p

    async def _stream_gpt4all(self, query, context):
        """In-process best-effort integration with the `gpt4all` Python package.
        If `gpt4all` isn't importable or fails, falls back to the HTTP local endpoints.
        """
        try:
            from gpt4all import GPT4All
        except Exception as exc:
            logger.warning("gpt4all import failed, falling back to local HTTP: %s", exc)
            async for t in self._stream_local(query, context):
                yield t
            return

        prompt = f"{SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"

        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        def run_sync_generate():
            try:
                # constructor prefers model_name positional arg or keyword
                try:
                    m = GPT4All(self.model) if self.model else GPT4All()
                except TypeError:
                    m = GPT4All(model_name=self.model) if self.model else GPT4All()

                # streaming api (if available)
                if hasattr(m, "generate_stream"):
                    for chunk in m.generate_stream(prompt, max_tokens=1500, temperature=0.1):
                        try:
                            yield getattr(chunk, "text", str(chunk))
                        except Exception:
                            yield str(chunk)
                    return

                # sync generate
                if hasattr(m, "generate"):
                    res = m.generate(prompt, max_tokens=1500, temperature=0.1)
                    if isinstance(res, str):
                        yield res
                        return
                    if hasattr(res, "text"):
                        yield res.text
                        return
                    yield str(res)
                    return

            except Exception as exc:
                # bubble up to outer handler
                raise

            # fallback: stringify module
            yield str(GPT4All)

        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(max_workers=1) as ex:
            try:
                pieces = await loop.run_in_executor(ex, lambda: list(run_sync_generate()))
            except Exception as exc:
                logger.error("gpt4all generation failed, falling back to local HTTP: %s", exc)
                async for t in self._stream_local(query, context):
                    yield t
                return

        for p in pieces:
            if p:
                yield p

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
                import pllama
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

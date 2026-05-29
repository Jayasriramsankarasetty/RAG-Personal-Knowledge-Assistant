"""
Token counting utility for managing LLM context window limits.
Uses tiktoken for OpenAI models, falls back to word-count estimate.
"""


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    """
    Count tokens in text for the given model.
    Falls back to rough estimate (chars/4) if tiktoken unavailable.
    """
    try:
        import tiktoken
        enc = tiktoken.encoding_for_model(model)
        return len(enc.encode(text))
    except Exception:
        return len(text) // 4


def fits_in_context(text: str, max_tokens: int = 6000, model: str = "gpt-4o-mini") -> bool:
    return count_tokens(text, model) <= max_tokens


def truncate_to_tokens(text: str, max_tokens: int, model: str = "gpt-4o-mini") -> str:
    """Truncate text to fit within max_tokens."""
    try:
        import tiktoken
        enc = tiktoken.encoding_for_model(model)
        tokens = enc.encode(text)
        if len(tokens) <= max_tokens:
            return text
        return enc.decode(tokens[:max_tokens])
    except Exception:
        # Fallback: rough char truncation
        return text[: max_tokens * 4]

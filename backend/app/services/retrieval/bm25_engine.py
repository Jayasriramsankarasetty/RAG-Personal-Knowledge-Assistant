import logging, re, string
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)

try:
    import nltk
    nltk.data.find("corpora/stopwords")
    from nltk.corpus import stopwords
    _STOPWORDS = set(stopwords.words("english"))
except Exception:
    _STOPWORDS = set()


class BM25Engine:
    def tokenize(self, text: str) -> list[str]:
        text = text.lower().translate(str.maketrans("", "", string.punctuation))
        return [t for t in re.split(r"\s+", text.strip())
                if t and t not in _STOPWORDS and len(t) > 1]

    def search(self, query: str, corpus: list[str],
               vector_ids: list[str], top_k: int = 10) -> list[tuple[str, float]]:
        if not corpus or not query.strip():
            return []
        query_tokens = self.tokenize(query)
        if not query_tokens:
            return []
        bm25 = BM25Okapi([self.tokenize(doc) for doc in corpus])
        scores = bm25.get_scores(query_tokens)
        scored = [(vector_ids[i], float(scores[i])) for i in range(len(scores)) if scores[i] > 0]
        return sorted(scored, key=lambda x: x[1], reverse=True)[:top_k]

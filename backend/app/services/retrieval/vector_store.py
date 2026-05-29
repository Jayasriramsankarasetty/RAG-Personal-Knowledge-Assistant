import asyncio, json, logging, uuid
from pathlib import Path
import numpy as np
from app.core.config import settings

logger = logging.getLogger(__name__)
_locks: dict[str, asyncio.Lock] = {}


def _lock(path: str) -> asyncio.Lock:
    if path not in _locks:
        _locks[path] = asyncio.Lock()
    return _locks[path]


class VectorStoreService:
    def __init__(self):
        self.base = Path(settings.faiss_index_path)
        self.base.mkdir(parents=True, exist_ok=True)
        self.dim = settings.embedding_dimension

    def _idx_path(self, uid: int) -> Path:
        return self.base / f"user_{uid}.index"

    def _meta_path(self, uid: int) -> Path:
        return self.base / f"user_{uid}.meta.json"

    def _load_index(self, uid: int):
        import faiss
        p = self._idx_path(uid)
        return faiss.read_index(str(p)) if p.exists() else faiss.IndexFlatIP(self.dim)

    def _load_meta(self, uid: int) -> dict:
        p = self._meta_path(uid)
        return json.loads(p.read_text()) if p.exists() else {}

    def _save_index(self, index, uid: int):
        import faiss
        faiss.write_index(index, str(self._idx_path(uid)))

    def _save_meta(self, meta: dict, uid: int):
        self._meta_path(uid).write_text(json.dumps(meta))

    async def add_vector(self, embedding: list[float], metadata: dict) -> str:
        uid = metadata["user_id"]
        async with _lock(str(self._idx_path(uid))):
            return await asyncio.get_event_loop().run_in_executor(
                None, self._add_sync, embedding, metadata, uid
            )

    def _add_sync(self, embedding, metadata, uid):
        import faiss
        index = self._load_index(uid)
        meta = self._load_meta(uid)
        vid = str(uuid.uuid4())
        vec = np.array([embedding], dtype=np.float32)
        faiss.normalize_L2(vec)
        pos = index.ntotal
        index.add(vec)
        meta[vid] = {**metadata, "faiss_position": pos}
        self._save_index(index, uid)
        self._save_meta(meta, uid)
        return vid

    async def search(self, query_embedding: list[float], user_id: int,
                     top_k: int = 10, document_ids: list[int] | None = None) -> list[dict]:
        async with _lock(str(self._idx_path(user_id))):
            return await asyncio.get_event_loop().run_in_executor(
                None, self._search_sync, query_embedding, user_id, top_k, document_ids
            )

    def _search_sync(self, query_embedding, uid, top_k, document_ids):
        import faiss
        index = self._load_index(uid)
        if index.ntotal == 0:
            return []
        meta = self._load_meta(uid)
        pos_to_vid = {v["faiss_position"]: k for k, v in meta.items()}
        vec = np.array([query_embedding], dtype=np.float32)
        faiss.normalize_L2(vec)
        fetch_k = min(top_k * 3, index.ntotal)
        scores, indices = index.search(vec, fetch_k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            vid = pos_to_vid.get(int(idx))
            if not vid:
                continue
            m = meta[vid]
            if document_ids and m.get("document_id") not in document_ids:
                continue
            results.append({
                "vector_id": vid, "score": float(score),
                "document_id": m.get("document_id"),
                "user_id": m.get("user_id"),
                "chunk_index": m.get("chunk_index"),
                "document_title": m.get("document_title", ""),
            })
            if len(results) >= top_k:
                break
        return results

    async def delete_document_vectors(self, user_id: int, document_id: int) -> int:
        async with _lock(str(self._idx_path(user_id))):
            return await asyncio.get_event_loop().run_in_executor(
                None, self._delete_sync, user_id, document_id
            )

    def _delete_sync(self, uid, doc_id):
        import faiss
        index = self._load_index(uid)
        meta = self._load_meta(uid)
        to_del = {k for k, v in meta.items() if v.get("document_id") == doc_id}
        if not to_del:
            return 0
        keep = sorted(v["faiss_position"] for k, v in meta.items() if k not in to_del)
        if not keep:
            new_index = faiss.IndexFlatIP(self.dim)
            new_meta = {}
        else:
            all_vecs = index.reconstruct_n(0, index.ntotal)
            kept = np.array([all_vecs[p] for p in keep], dtype=np.float32)
            new_index = faiss.IndexFlatIP(self.dim)
            new_index.add(kept)
            new_meta = {}
            for new_pos, (k, v) in enumerate(
                (k, v) for k, v in meta.items() if k not in to_del
            ):
                new_meta[k] = {**v, "faiss_position": new_pos}
        self._save_index(new_index, uid)
        self._save_meta(new_meta, uid)
        return len(to_del)

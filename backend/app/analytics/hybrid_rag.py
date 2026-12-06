"""Locally embedded evidence retrieval with TF-IDF fallback and reciprocal-rank fusion."""
import hashlib
import logging
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from app.analytics import rca

log = logging.getLogger(__name__)
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
RRF_K = 60
_CACHE_LIMIT = 16
_embedding_cache: OrderedDict[str, np.ndarray] = OrderedDict()
_cache_lock = threading.RLock()
_model_warmups: dict[str, Future] = {}
_model_warmup_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="circuit-embedding")


@dataclass
class RetrievalResult:
    items: list[dict]
    method: str
    methods_used: list[str]
    indexed_documents: int
    latency_ms: float
    warning: str | None = None


@lru_cache(maxsize=2)
def _load_model(model_name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def _warm_model(model_name: str):
    try:
        return _load_model(model_name)
    except Exception as exc:
        log.warning("Semantic model initialization failed (%s)", type(exc).__name__)
        raise


def _model_ready(model_name: str) -> tuple[bool, str | None]:
    with _cache_lock:
        future = _model_warmups.get(model_name)
        if future is None:
            future = _model_warmup_executor.submit(_warm_model, model_name)
            _model_warmups[model_name] = future
    if not future.done():
        return False, "Semantic model is warming; TF-IDF fallback used."
    error = future.exception()
    if error is not None:
        return False, f"Semantic retrieval unavailable ({type(error).__name__}); TF-IDF fallback used."
    return True, None


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _tfidf_rank(docs: list[rca.Doc], query: str) -> tuple[np.ndarray, list[int]]:
    scores = rca.tfidf_matrix(docs, [query])[0] if docs else np.zeros(0)
    ranked = sorted((i for i, score in enumerate(scores) if score > 0), key=lambda i: (-float(scores[i]), docs[i].ref_id))
    return scores, ranked


def _corpus_key(docs: list[rca.Doc], dataset_version_id: str | None, model_name: str) -> str:
    digest = hashlib.sha256()
    digest.update(model_name.encode())
    digest.update((dataset_version_id or "").encode())
    for doc in docs:
        digest.update(doc.ref_id.encode())
        digest.update((doc.content_hash or "").encode())
        digest.update(doc.text.encode())
    return digest.hexdigest()


def _semantic_scores(docs: list[rca.Doc], query: str, dataset_version_id: str | None, model_name: str) -> np.ndarray:
    model = _load_model(model_name)
    key = _corpus_key(docs, dataset_version_id, model_name)
    with _cache_lock:
        corpus_vectors = _embedding_cache.get(key)
        if corpus_vectors is not None:
            _embedding_cache.move_to_end(key)
    if corpus_vectors is None:
        vectors = model.encode(
            [doc.text for doc in docs],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        corpus_vectors = np.asarray(vectors, dtype=np.float32)
        with _cache_lock:
            _embedding_cache[key] = corpus_vectors
            _embedding_cache.move_to_end(key)
            while len(_embedding_cache) > _CACHE_LIMIT:
                _embedding_cache.popitem(last=False)
    query_vector = model.encode([query], convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    return cosine_similarity(np.asarray(query_vector, dtype=np.float32), corpus_vectors)[0]


def retrieve(
    docs: list[rca.Doc],
    query: str,
    dataset_version_id: str | None,
    reference_time: pd.Timestamp | None,
    limit: int = 10,
    method: str = "hybrid",
    rrf_k: int = RRF_K,
    tfidf_weight: float = 1.0,
    semantic_weight: float = 1.0,
    model_name: str = MODEL_NAME,
) -> RetrievalResult:
    started = time.perf_counter()
    normalized_query = _normalize(query)
    if not docs:
        return RetrievalResult([], "none", [], 0, (time.perf_counter() - started) * 1000)

    lexical_scores, lexical_rank = _tfidf_rank(docs, normalized_query)
    semantic_scores = None
    warning = None
    if method != "tfidf":
        ready, warning = _model_ready(model_name)
        if ready:
            try:
                semantic_scores = _semantic_scores(docs, normalized_query, dataset_version_id, model_name)
            except Exception as exc:
                warning = f"Semantic retrieval unavailable ({type(exc).__name__}); TF-IDF fallback used."
                log.warning("Semantic retrieval unavailable; using TF-IDF fallback (%s)", type(exc).__name__)

    lexical_positions = {idx: rank for rank, idx in enumerate(lexical_rank, start=1)}
    semantic_rank: list[int] = []
    if semantic_scores is not None:
        semantic_rank = sorted(range(len(docs)), key=lambda i: (-float(semantic_scores[i]), docs[i].ref_id))
    semantic_positions = {idx: rank for rank, idx in enumerate(semantic_rank, start=1)}

    if method == "tfidf" or semantic_scores is None:
        methods_used = ["tfidf"]
        method_used = "tfidf" if method == "tfidf" else "tfidf_fallback"
        candidate_indices = lexical_rank
        fused = {idx: float(lexical_scores[idx]) for idx in candidate_indices}
    elif method == "semantic":
        methods_used = ["semantic"]
        method_used = "semantic"
        candidate_indices = semantic_rank
        fused = {idx: float(semantic_scores[idx]) for idx in candidate_indices}
    else:
        methods_used = ["tfidf", "semantic"]
        method_used = "hybrid"
        candidate_indices = sorted(set(lexical_rank) | set(semantic_rank))
        fused = {
            idx: (tfidf_weight / (rrf_k + lexical_positions[idx]) if idx in lexical_positions else 0.0)
                 + (semantic_weight / (rrf_k + semantic_positions[idx]) if idx in semantic_positions else 0.0)
            for idx in candidate_indices
        }

    candidate_indices.sort(key=lambda idx: (-fused[idx], docs[idx].ref_id))
    seen_sources: set[str] = set()
    items = []
    for idx in candidate_indices:
        doc = docs[idx]
        source_key = doc.source_id or doc.ref_id
        if source_key in seen_sources:
            continue
        seen_sources.add(source_key)
        tw = rca.temporal_weight(doc.at, reference_time) if reference_time is not None else rca.PARAMS["undated_weight"]
        items.append({
            "ref_type": doc.ref_type,
            "ref_id": doc.ref_id,
            "similarity": round(float(lexical_scores[idx]), 4),
            "temporal_weight": round(float(tw), 4),
            "observed_at": doc.at,
            "source_id": doc.source_id,
            "source_type": doc.source_type,
            "content_hash": doc.content_hash,
            "dataset_version_id": doc.dataset_version_id,
            "kind": doc.kind,
            "excerpt": doc.text[:240],
            "retrieval_method": method_used,
            "rrf_score": round(fused[idx], 8),
            "tfidf_rank": lexical_positions.get(idx),
            "semantic_rank": semantic_positions.get(idx),
            "semantic_similarity": round(float(semantic_scores[idx]), 4) if semantic_scores is not None else None,
        })
        if len(items) >= limit:
            break
    return RetrievalResult(
        items=items,
        method=method_used,
        methods_used=methods_used,
        indexed_documents=len(docs),
        latency_ms=(time.perf_counter() - started) * 1000,
        warning=warning,
    )

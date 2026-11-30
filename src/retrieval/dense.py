"""Sentence-BERT (dense) retriever over Phase 1 chunks.

Long chunks exceed the model's short input limit, so each chunk is split
into overlapping word windows. A chunk's score is the MAX cosine similarity
over its windows: one window that matches the question well is enough, and a
long chunk is not penalised for its unrelated parts (averaging would dilute
the match).

Embeddings are cached in cache_dir (embeddings.npy + embeddings_meta.json)
and reused only if model, window settings, chunk file hash and the window
list all match. The model is loaded lazily, so importing this module or
passing a fake `encoder` never downloads anything.
"""
import json
import os
from pathlib import Path

import numpy as np

from src.retrieval.hits import make_hit, sort_hits

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def split_windows(text, window_words, stride_words):
    """Overlapping word windows; a short text is a single window."""
    words = text.split()
    if len(words) <= window_words:
        return [" ".join(words)]
    windows = []
    start = 0
    while True:
        windows.append(" ".join(words[start:start + window_words]))
        if start + window_words >= len(words):
            break
        start += stride_words
    return windows


def _normalize(matrix):
    matrix = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class DenseRetriever:
    def __init__(self, chunks, model_name=DEFAULT_MODEL, cache_dir=None,
                 encoder=None, window_words=150, stride_words=120,
                 chunks_sha=None):
        self.chunks = list(chunks)
        self.model_name = model_name
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.window_words = window_words
        self.stride_words = stride_words
        self.chunks_sha = chunks_sha
        self._encoder = encoder
        self._model = None
        # (chunk position, window index, window text)
        self.windows = []
        for ci, chunk in enumerate(self.chunks):
            for wi, text in enumerate(split_windows(chunk["text"], window_words, stride_words)):
                self.windows.append((ci, wi, text))
        self.embeddings = self._load_or_build()

    def _encode(self, texts):
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            self._encoder = lambda t: self._model.encode(
                t, convert_to_numpy=True, show_progress_bar=False)
        return np.asarray(self._encoder(texts), dtype=np.float32)

    def _expected_meta(self):
        return {
            "model_name": self.model_name,
            "window_words": self.window_words,
            "stride_words": self.stride_words,
            "chunks_sha": self.chunks_sha,
            "windows": [[self.chunks[ci]["chunk_id"], wi] for ci, wi, _ in self.windows],
        }

    def _load_or_build(self):
        emb_path = meta_path = None
        if self.cache_dir is not None:
            emb_path = self.cache_dir / "embeddings.npy"
            meta_path = self.cache_dir / "embeddings_meta.json"
            if emb_path.exists() and meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text())
                    if meta == self._expected_meta():
                        cached = np.load(emb_path)
                        if cached.shape[0] == len(self.windows):
                            return cached
                except (ValueError, OSError):
                    pass  # unreadable cache: just rebuild it
        if not self.windows:
            return np.zeros((0, 1), dtype=np.float32)
        embeddings = _normalize(self._encode([t for _, _, t in self.windows]))
        if self.cache_dir is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            tmp_emb = emb_path.with_name("embeddings.npy.tmp")
            tmp_meta = meta_path.with_name("embeddings_meta.json.tmp")
            with open(tmp_emb, "wb") as f:
                np.save(f, embeddings)
            tmp_meta.write_text(json.dumps(self._expected_meta()))
            os.replace(tmp_emb, emb_path)
            os.replace(tmp_meta, meta_path)
        return embeddings

    def search_all(self, query, split=None, dataset=None):
        """Every eligible chunk ranked by best-window cosine similarity."""
        if not query or not query.strip() or not self.windows:
            return []
        q = _normalize(self._encode([query]))[0]
        sims = self.embeddings @ q
        best = {}
        for (ci, _, _), s in zip(self.windows, sims):
            if ci not in best or s > best[ci]:
                best[ci] = float(s)
        hits = []
        for ci, score in best.items():
            chunk = self.chunks[ci]
            if split is not None and chunk["split"] != split:
                continue
            if dataset is not None and chunk["dataset"] != dataset:
                continue
            hits.append(make_hit(chunk, score, 0, "vector"))
        return sort_hits(hits)

    def search(self, query, k=10, split=None, dataset=None):
        return self.search_all(query, split, dataset)[:k]

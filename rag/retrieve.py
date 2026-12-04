"""Three ways to find the best chunks for a question: dense, bm25, hybrid."""

import json
import re

import numpy as np
from model2vec import StaticModel
from rank_bm25 import BM25Okapi

from rag.index import EMBED_MODEL, INDEX, embed

METHODS = ["dense", "bm25", "hybrid"]


def tokenize(text):
    # keeps names like "gpt-5" or "3.5" in one piece
    return re.findall(r"[a-z0-9][a-z0-9.\-]*", text.lower())


class Retriever:
    def __init__(self):
        self.chunks = json.loads((INDEX / "chunks.json").read_text())
        self.by_id = {c["id"]: c for c in self.chunks}
        self.model = StaticModel.from_pretrained(EMBED_MODEL)
        self.vectors = np.load(INDEX / "vectors.npy")
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])

    def dense(self, question, k):
        q = embed(self.model, [question])[0]
        scores = self.vectors @ q  # cosine similarity with every chunk
        best = np.argsort(scores)[::-1][:k]
        return [self.chunks[i] for i in best]

    def bm25_search(self, question, k):
        scores = self.bm25.get_scores(tokenize(question))
        best = np.argsort(scores)[::-1][:k]
        return [self.chunks[i] for i in best]

    def hybrid(self, question, k, pool=20):
        # Reciprocal Rank Fusion: a chunk ranked high in either list scores high.
        scores = {}
        for results in (self.dense(question, pool), self.bm25_search(question, pool)):
            for rank, c in enumerate(results):
                scores[c["id"]] = scores.get(c["id"], 0) + 1 / (60 + rank + 1)
        best = sorted(scores, key=scores.get, reverse=True)[:k]
        return [self.by_id[i] for i in best]

    def search(self, method, question, k=3):
        if method == "dense":
            return self.dense(question, k)
        if method == "bm25":
            return self.bm25_search(question, k)
        return self.hybrid(question, k)

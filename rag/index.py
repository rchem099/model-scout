"""Cuts the documents into chunks, computes their embeddings and saves them with numpy.

Note: the guide used sentence-transformers + chromadb, but they need PyTorch / onnxruntime,
which have no build for an Intel Mac with Python 3.14. model2vec makes embeddings with
numpy only, and a numpy matrix + cosine similarity does the job of the vector store.
"""

import json
from pathlib import Path

import numpy as np
from model2vec import StaticModel

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "docs"
INDEX = ROOT / "data" / "index"
EMBED_MODEL = "minishlab/potion-base-8M"  # small, free, runs on your Mac without PyTorch


def chunk(text, size=800, overlap=150):
    pieces, start = [], 0
    while start < len(text):
        pieces.append(text[start:start + size])
        start += size - overlap
    return pieces


def embed(model, texts):
    """Embeddings normalised to length 1, so a dot product = cosine similarity."""
    vectors = model.encode(texts)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def main():
    chunks = []
    for f in sorted(DOCS.glob("*.txt")):
        for i, piece in enumerate(chunk(f.read_text())):
            chunks.append({"id": f"{f.stem}#{i}", "doc_id": f.stem, "text": piece})
    INDEX.mkdir(parents=True, exist_ok=True)
    (INDEX / "chunks.json").write_text(json.dumps(chunks))  # BM25 reads this too
    print(f"{len(chunks)} chunks from {len(list(DOCS.glob('*.txt')))} documents")

    model = StaticModel.from_pretrained(EMBED_MODEL)
    vectors = embed(model, [c["text"] for c in chunks])
    np.save(INDEX / "vectors.npy", vectors)  # row i = embedding of chunks[i]
    print("Index ready in data/index/")


if __name__ == "__main__":
    main()

"""Ranks tools for a request: BM25 or dense embeddings, optionally reranked."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

import bm25s
import joblib
import numpy as np
from bm25s.tokenization import Tokenizer

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder, SentenceTransformer

EMBEDDER = "Qwen/Qwen3-Embedding-0.6B"
RERANKER = "Qwen/Qwen3-Reranker-0.6B"
INSTRUCTION = "Instruct: Given a user request, retrieve the tool that can fulfil it\nQuery:"
DEPTH = 20
METHODS = ("bm25", "dense", "bm25+rerank", "dense+rerank")
memory = joblib.Memory(Path(__file__).parent / ".cache", verbose=0)


class PoolTool(TypedDict):
    id: str
    server: str
    name: str
    description: str
    input_schema: dict[str, Any]


@memory.cache(ignore=["model"])
def embed_documents(model: SentenceTransformer, model_name: str, docs: list[str]) -> np.ndarray:
    # model_name and docs form the cache key; the model object itself is not hashable.
    return model.encode(docs, batch_size=8, normalize_embeddings=True)


def tokenize(texts: list[str]) -> list[list[str]]:
    # Words of 2+ letters or digits; splitting on "_" turns get_stock_price into separate words.
    tokenizer = Tokenizer(splitter=r"(?u)[^\W_][^\W_]+", stopwords="en")
    return tokenizer.tokenize(texts, return_as="string", show_progress=False)


def document(tool: PoolTool) -> str:
    params = ", ".join(tool["input_schema"].get("properties", {}))
    return f"{tool['server']} {tool['name']}: {tool['description']}\nParameters: {params}"


class Retriever:
    def __init__(self, tools: list[PoolTool], embedder: str = EMBEDDER, reranker: str = RERANKER) -> None:
        self.tools = tools
        self.docs = [document(t) for t in tools]
        self.embedder_name, self.reranker_name = embedder, reranker
        self.index = bm25s.BM25()
        self.index.index(tokenize(self.docs), show_progress=False)

    # Models load on first use, so catalog mode starts without torch. They ship in bfloat16,
    # which is slow on most CPUs and older GPUs, hence float32.
    @cached_property
    def embedder(self) -> SentenceTransformer:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(self.embedder_name, model_kwargs={"dtype": "float32"})
        model.max_seq_length = 1024
        return model

    @cached_property
    def reranker(self) -> CrossEncoder:
        from sentence_transformers import CrossEncoder

        return CrossEncoder(self.reranker_name, max_length=512, model_kwargs={"dtype": "float32"})

    @cached_property
    def vectors(self) -> np.ndarray:
        return embed_documents(self.embedder, self.embedder_name, self.docs)

    def bm25(self, query: str) -> np.ndarray:
        return self.index.get_scores(tokenize([query])[0])

    def dense(self, query: str) -> np.ndarray:
        return self.vectors @ self.embedder.encode(query, prompt=INSTRUCTION, normalize_embeddings=True)

    def rerank(self, query: str, candidates: list[int]) -> list[int]:
        ranked = self.reranker.rank(query, [self.docs[i] for i in candidates], batch_size=8)
        return [candidates[r["corpus_id"]] for r in ranked]

    def search(self, query: str, method: str, k: int) -> list[PoolTool]:
        if method not in METHODS:
            raise ValueError(f"Unknown method {method!r}; use one of {', '.join(METHODS)}")
        first, _, then = method.partition("+")
        ranking = [int(i) for i in np.argsort(-getattr(self, first)(query), kind="stable")]
        if then == "rerank":
            ranking = self.rerank(query, ranking[:DEPTH])
        return [self.tools[i] for i in ranking[:k]]

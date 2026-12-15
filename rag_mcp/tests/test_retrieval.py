import pytest
from huggingface_hub import try_to_load_from_cache

from retrieval import RERANKER, Retriever
from server import load_tools

needs_models = pytest.mark.skipif(
    not isinstance(try_to_load_from_cache(RERANKER, "config.json"), str), reason="models not downloaded"
)


def test_bm25_finds_known_tool():
    found = Retriever(load_tools()).search("merge multiple pdf files into one", "bm25", 1)
    assert found[0]["id"] == "searxng__pdf_merger"


def test_unknown_method_is_rejected():
    with pytest.raises(ValueError, match="use one of"):
        Retriever(load_tools()).search("anything", "hybrid", 1)


@needs_models
def test_reranker_only_reorders():
    retriever = Retriever(load_tools())
    query = "show the dividends paid by a company"
    dense, reranked = ([t["id"] for t in retriever.search(query, m, 20)] for m in ("dense", "dense+rerank"))
    assert sorted(reranked) == sorted(dense)
    assert reranked[0] == "yahoo-finance__get_dividends"

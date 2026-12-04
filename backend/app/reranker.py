
def rerank_results(question, results):

    if not results:
        return results

    # Use FAISS similarity scores instead of Cross-Encoder
    for result in results:
        result["rerank_score"] = float(
            result.get("score", 0.0)
        )

    # Sort by similarity score (highest first)
    reranked_results = sorted(
        results,
        key=lambda x: x["rerank_score"],
        reverse=True
    )

    return reranked_results

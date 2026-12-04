from sentence_transformers import CrossEncoder


# Load Cross-Encoder model
reranker = CrossEncoder(
    "cross-encoder/ms-marco-MiniLM-L-6-v2"
)


def rerank_results(question, results):

    # Create question and chunk pairs
    pairs = [
        [question, result["text"]]
        for result in results
    ]

    # Calculate relevance scores
    scores = reranker.predict(pairs)

    # Attach scores to results
    for result, score in zip(results, scores):
        result["rerank_score"] = float(score)

    # Sort results by reranking score
    reranked_results = sorted(
        results,
        key=lambda x: x["rerank_score"],
        reverse=True
    )

    return reranked_results
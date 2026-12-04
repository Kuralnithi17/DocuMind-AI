
from app.embeddings import generate_embeddings


def retrieve_chunks(question, vector_store, top_k=10):

    # Convert user question into an embedding
    query_embedding = generate_embeddings([question])[0]

    # Retrieve more candidate chunks from FAISS
    results = vector_store.search(
        query_embedding,
        top_k=top_k
    )

    return results

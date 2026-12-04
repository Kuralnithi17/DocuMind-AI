from app.document_processor import extract_text_from_pdf
from app.chunking import create_chunks
from app.embeddings import generate_embeddings
from app.vector_store import create_vector_store, search_vector_store
from app.reranker import rerank_results


# 1. Load PDF
file_path = "data/sample_machine_learning_document.pdf"

pages = extract_text_from_pdf(file_path)


# 2. Create chunks
chunks = create_chunks(pages)


# 3. Generate embeddings
texts = [chunk["text"] for chunk in chunks]

embeddings = generate_embeddings(texts)


# 4. Create FAISS index
index = create_vector_store(embeddings)


# 5. User question
question = "What is supervised learning?"


# 6. Generate question embedding
query_embedding = generate_embeddings([question])


# 7. Retrieve top 3 chunks using FAISS
results = search_vector_store(
    query_embedding,
    index,
    chunks,
    top_k=3
)


# 8. Display FAISS results
print("\n========== BEFORE RERANKING ==========")

for i, result in enumerate(results):

    print("\nRank:", i + 1)
    print("Page:", result["page"])
    print("FAISS Score:", result["score"])
    print("Text:", result["text"][:200])


# 9. Apply Cross-Encoder reranking
reranked_results = rerank_results(
    question,
    results
)


# 10. Display reranked results
print("\n========== AFTER RERANKING ==========")

for i, result in enumerate(reranked_results):

    print("\nRank:", i + 1)
    print("Page:", result["page"])
    print("FAISS Score:", result["score"])
    print("Rerank Score:", result["rerank_score"])
    print("Text:", result["text"][:200])
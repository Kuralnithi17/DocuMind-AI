
from app.document_processor import extract_text_from_pdf
from app.chunking import chunk_pages
from app.embeddings import embed_chunks
from app.vector_store import VectorStore
from app.retriever import retrieve_chunks

# Extract PDF
pages = extract_text_from_pdf(
    "data/sample_machine_learning_document.pdf"
)

# Create chunks
chunks = chunk_pages(pages, 500, 100)

# Generate embeddings
vectors = embed_chunks(chunks)

# Store vectors
store = VectorStore()
store.add_embeddings(vectors, chunks)

# Search
question = "What is supervised learning?"

results = retrieve_chunks(question, store, top_k=3)

# Display all results
for i, result in enumerate(results):

    print("\nRank:", i + 1)
    print("Page:", result["chunk"]["page"])
    print("Score:", result["score"])
    print("Text:", result["chunk"]["text"])
    print("-" * 50)

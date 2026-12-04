from app.document_processor import extract_text_from_pdf
from app.chunking import create_chunks
from app.embeddings import generate_embeddings
from app.vector_store import create_vector_store, search_vector_store

# 1. Load PDF
file_path = "data/sample_machine_learning_document.pdf"

pages = extract_text_from_pdf(file_path)

# 2. Create chunks
chunks = create_chunks(pages)

# 3. Generate embeddings for chunks
texts = [chunk["text"] for chunk in chunks]

embeddings = generate_embeddings(texts)

# 4. Create FAISS vector database
index = create_vector_store(embeddings)

print("Total vectors stored:", index.ntotal)

# 5. Ask a question
question = "What is supervised learning?"

# 6. Generate embedding for question
query_embedding = generate_embeddings([question])

# 7. Search FAISS
results = search_vector_store(
    query_embedding,
    index,
    chunks,
    top_k=3
)

# 8. Display results
print("\nQuestion:", question)

for i, result in enumerate(results):

    print("\nResult:", i + 1)
    print("Page:", result["page"])
    print("Similarity Score:", result["score"])
    print("Text:", result["text"])
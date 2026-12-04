from app.document_processor import extract_text_from_pdf
from app.chunking import create_chunks
from app.embeddings import generate_embeddings

# PDF path
file_path = "data/sample_machine_learning_document.pdf"

# Extract PDF text
pages = extract_text_from_pdf(file_path)

# Create chunks
chunks = create_chunks(pages)

# Extract text from each chunk
texts = [chunk["text"] for chunk in chunks]

# Generate embeddings
embeddings = generate_embeddings(texts)

# Display results
print("Total Chunks:", len(chunks))

print("Embedding Shape:", embeddings.shape)

print("\nFirst Chunk Embedding:")
print(embeddings[0])

print("\nEmbedding Dimension:", len(embeddings[0]))
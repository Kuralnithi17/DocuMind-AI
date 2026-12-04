from app.document_processor import extract_text_from_pdf
from app.chunking import create_chunks

# PDF file path
file_path = "data/sample_machine_learning_document.pdf"

# Extract text from PDF
pages = extract_text_from_pdf(file_path)

# Create chunks
chunks = create_chunks(pages, chunk_size=500, overlap=100)

# Display results
print("Total Pages:", len(pages))
print("Total Chunks:", len(chunks))

for i, chunk in enumerate(chunks):

    print("\nChunk:", i + 1)
    print("Page:", chunk["page"])
    print("Text:", chunk["text"])
from app.rag_pipeline import run_rag_pipeline

pdf_path = "data/sample_machine_learning_document.pdf"

question = "What is supervised learning?"

result = run_rag_pipeline(pdf_path, question)

print("\nQuestion:")
print(result["question"])

print("\nGenerated Answer:")
print(result["answer"])

print("\nSources:")

for source in result["sources"]:
    print(f"\nPage: {source['page']}")
    print(f"Score: {source['rerank_score']}")
    print(f"Text: {source['text']}")
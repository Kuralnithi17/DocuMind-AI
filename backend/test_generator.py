from app.generator import generate_answer

question = "What is supervised learning?"

retrieved_chunks = [
    {
        "page": 2,
        "text": "Supervised learning uses labelled examples to train a model. The model learns the relationship between input features and known output labels."
    }
]

answer = generate_answer(question, retrieved_chunks)

print("\nQuestion:")
print(question)

print("\nGemini Answer:")
print(answer)
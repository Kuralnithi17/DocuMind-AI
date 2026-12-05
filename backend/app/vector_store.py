
import faiss
import numpy as np
import os
import json
import hashlib


# Backend directory
BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

# User-specific vector store directory
DATA_DIR = os.path.join(BASE_DIR, "data", "users")


def get_document_hash(pdf_path):

    sha256 = hashlib.sha256()

    with open(pdf_path, "rb") as file:

        for block in iter(lambda: file.read(4096), b""):
            sha256.update(block)

    return sha256.hexdigest()


def get_store_paths(pdf_path, user_id):

    # Each user has a separate vector store
    user_vector_dir = os.path.join(
        DATA_DIR,
        str(user_id),
        "vector_stores"
    )

    os.makedirs(user_vector_dir, exist_ok=True)

    document_id = get_document_hash(pdf_path)

    index_path = os.path.join(
        user_vector_dir,
        f"{document_id}.index"
    )

    chunks_path = os.path.join(
        user_vector_dir,
        f"{document_id}.json"
    )

    return index_path, chunks_path


def create_vector_store(embeddings):

    embeddings = np.array(
        embeddings,
        dtype=np.float32
    )

    faiss.normalize_L2(embeddings)

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    return index


def save_vector_store(index, chunks, pdf_path, user_id):

    index_path, chunks_path = get_store_paths(
        pdf_path,
        user_id
    )

    faiss.write_index(index, index_path)

    with open(chunks_path, "w", encoding="utf-8") as file:

        json.dump(
            chunks,
            file,
            ensure_ascii=False,
            indent=4
        )


def load_vector_store(pdf_path, user_id):

    index_path, chunks_path = get_store_paths(
        pdf_path,
        user_id
    )

    if not (
        os.path.exists(index_path)
        and os.path.exists(chunks_path)
    ):
        return None

    index = faiss.read_index(index_path)

    with open(chunks_path, "r", encoding="utf-8") as file:
        chunks = json.load(file)

    return index, chunks


def search_vector_store(
    query_embedding,
    index,
    chunks,
    top_k=3
):

    query_embedding = np.array(
        query_embedding,
        dtype=np.float32
    )

    if query_embedding.ndim == 1:
        query_embedding = query_embedding.reshape(1, -1)

    print("--------------------------------")
    print("FAISS index dimension:", index.d)
    print("Query embedding dimension:", query_embedding.shape[1])
    print("Number of stored vectors:", index.ntotal)
    print("--------------------------------")

    if query_embedding.shape[1] != index.d:
        raise ValueError(
            f"Embedding dimension mismatch: "
            f"FAISS index={index.d}, "
            f"query={query_embedding.shape[1]}"
        )

    faiss.normalize_L2(query_embedding)

    top_k = min(top_k, index.ntotal)

    if top_k == 0:
        return []

    scores, indices = index.search(
        query_embedding,
        top_k
    )

    results = []

    for score, idx in zip(scores[0], indices[0]):

        if idx == -1 or idx >= len(chunks):
            continue

        results.append({
            "page": chunks[idx]["page"],
            "text": chunks[idx]["text"],
            "score": float(score)
        })

    return results

import os
import time
import re

from app.document_processor import extract_text_from_pdf
from app.chunking import create_chunks
from app.embeddings import generate_embeddings
from app.exceptions import AIProviderError

from app.vector_store import (
    create_vector_store,
    search_vector_store,
    save_vector_store,
    load_vector_store
)

from app.reranker import rerank_results
from app.generator import generate_answer


def normalize_text(text):
    """
    Normalize text to identify exact duplicate chunks.
    """
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def build_retrieval_query(question, chat_history=None):
    """
    Add previous conversation context to follow-up
    retrieval queries.
    """

    if not chat_history:
        return question

    follow_up_patterns = [
        r"\bit\b",
        r"\bthat\b",
        r"\bthis\b",
        r"\bthese\b",
        r"\bthose\b",
        r"\bthey\b",
        r"\bthem\b",
        r"\bits\b",
        r"\btheir\b",
        r"\bmore\b",
        r"\belaborate\b",
        r"\bexplain further\b",
        r"\bexplain simply\b",
        r"\bin simple words\b",
        r"\badvantages\b",
        r"\bdisadvantages\b",
        r"\bexamples\b",
        r"\bhow does it work\b"
    ]

    question_lower = question.lower()

    is_follow_up = any(
        re.search(pattern, question_lower)
        for pattern in follow_up_patterns
    )

    if not is_follow_up:
        return question

    # Use recent conversation turns as retrieval context
    recent_history = chat_history[-3:]

    context_parts = []

    for item in recent_history:

        previous_question = str(
            item.get("question", "")
        ).strip()

        previous_answer = str(
            item.get("answer", "")
        ).strip()

        if previous_question:
            context_parts.append(
                f"Previous question: {previous_question}"
            )

        if previous_answer:
            context_parts.append(
                f"Previous answer: {previous_answer[:500]}"
            )

    if not context_parts:
        return question

    contextual_query = "\n".join(context_parts)

    return (
        f"{contextual_query}\n"
        f"Current follow-up question: {question}"
    )



def is_conversation_recall_question(question):
    """
    Identify questions asking about previous conversation
    rather than information from uploaded PDFs.
    """

    question = question.lower().strip()
    question = re.sub(r"\s+", " ", question)

    history_patterns = [
        r"\bwhat did i ask you first\b",
        r"\bwhat was my first question\b",
        r"\bwhat did i ask first\b",
        r"\bwhat was my previous question\b",
        r"\bwhat did i ask previously\b",
        r"\bwhat was the last question i asked\b",
        r"\bwhat did i ask you earlier\b",
        r"\bwhat did you explain earlier\b",
        r"\bwhat did you tell me earlier\b",
        r"\bwhat did we discuss\b",
        r"\bwhat have we discussed\b",
        r"\bwhat was our previous discussion\b",
        r"\bwhat did i ask about .+ earlier\b",
        r"\bwhat did you explain about .+ earlier\b",

        # Additional conversation-recall patterns
        r"\bwhat was the last topic\b",
        r"\bwhat topic did we discuss\b",
        r"\bwhat did we discuss before\b",
        r"\bwhat was discussed before\b",
        r"\bwhat was the previous topic\b",
        r"\bwhat was the topic before\b",
        r"\bwhat did we talk about before\b",
        r"\bwhat did we discuss last\b",
        r"\bwhat topic did we talk about\b",
        r"\bwhich topic did we discuss\b",
        r"\bwhat were we discussing before\b"
    ]

    return any(
        re.search(pattern, question)
        for pattern in history_patterns
    )



def select_diverse_sources(
    reranked_chunks,
    limit=3,
    relevance_margin=3.0,
    minimum_score=-9.0
):
    """
    Select relevant sources while encouraging document
    and page diversity.

    Excludes duplicate and weakly relevant chunks.
    """

    unique_chunks = []
    seen_texts = set()

    # Step 1: Remove duplicate chunks
    for chunk in reranked_chunks:

        normalized = normalize_text(chunk.get("text", ""))

        if not normalized or normalized in seen_texts:
            continue

        seen_texts.add(normalized)
        unique_chunks.append(chunk)

    if not unique_chunks:
        return []

    # Step 2: Find the highest relevance score
    best_score = unique_chunks[0]["rerank_score"]

    # Step 3: Apply relevance filtering
    eligible_chunks = []

    for chunk in unique_chunks:

        score = chunk["rerank_score"]

        if (
            score >= minimum_score
            and best_score - score <= relevance_margin
        ):
            eligible_chunks.append(chunk)

    if not eligible_chunks:
        print("No sources passed the relevance threshold.")
        return []

    selected_sources = []
    selected_ids = set()
    selected_documents = set()
    selected_pages = set()

    # Step 4: Prefer different documents
    for chunk in eligible_chunks:

        filename = chunk.get("filename", "")

        if filename not in selected_documents:

            selected_sources.append(chunk)
            selected_ids.add(id(chunk))
            selected_documents.add(filename)

            page_key = (filename, chunk.get("page"))
            selected_pages.add(page_key)

            if len(selected_sources) >= limit:
                break

    # Step 5: Prefer different pages
    for chunk in eligible_chunks:

        if len(selected_sources) >= limit:
            break

        if id(chunk) in selected_ids:
            continue

        page_key = (
            chunk.get("filename", ""),
            chunk.get("page")
        )

        if page_key not in selected_pages:

            selected_sources.append(chunk)
            selected_ids.add(id(chunk))
            selected_pages.add(page_key)

    # Step 6: Fill remaining slots
    for chunk in eligible_chunks:

        if len(selected_sources) >= limit:
            break

        if id(chunk) not in selected_ids:

            selected_sources.append(chunk)
            selected_ids.add(id(chunk))

    # Step 7: Preserve reranker order
    selected_sources.sort(
        key=lambda chunk: unique_chunks.index(chunk)
    )

    return selected_sources



def run_rag_pipeline(
    pdf_paths,
    question,
    user_id,
    chat_history=None
):

    total_start = time.time()

    # Support both a single PDF and multiple PDFs
    if isinstance(pdf_paths, str):
        pdf_paths = [pdf_paths]

    if not pdf_paths:
        return {
            "question": question,
            "answer": "Please select at least one document.",
            "sources": []
        }

    # Ensure history is always a list
    if not isinstance(chat_history, list):
        chat_history = []

    
    all_retrieved_chunks = []

    # Check whether this question is only about chat history
    history_only = is_conversation_recall_question(question)
    print("QUESTION:", question)
    print("HISTORY ONLY:", history_only)

    if history_only:
        print("History-only question detected. Skipping PDF retrieval.")

    # Step 1: Generate question embedding only when needed
    step_start = time.time()

    
    selected_sources = []

    if not history_only:

        retrieval_query = build_retrieval_query(
            question,
            chat_history
        )

        print("Retrieval query:", retrieval_query)

        query_embedding = generate_embeddings(
            [retrieval_query]
        )

        print(
            f"Question embedding time: {time.time() - step_start:.2f}s"
        )

        # Process every selected PDF
        for pdf_path in pdf_paths:

            filename = os.path.basename(pdf_path)

            if not os.path.isfile(pdf_path):
                print("PDF not found:", filename)
                continue

            print("\nProcessing document:", filename)

            step_start = time.time()

            stored_data = load_vector_store(
                pdf_path,
                user_id
            )

            print(
                f"Vector store loading time for {filename}: "
                f"{time.time() - step_start:.2f}s"
            )

            if stored_data is not None:

               print("Loading existing vector store:", filename)

               index, chunks = stored_data

    # Check whether the stored index matches
    # the current Gemini embedding dimension.
               current_dimension = query_embedding.shape[1]

               if index.d != current_dimension:

                  print(
            f"Embedding dimension mismatch for {filename}."
        )

                  print("Old dimension:", index.d)
                  print("New dimension:", current_dimension)

                  print("Rebuilding vector store...")

                  step_start = time.time()

                  texts = [
            chunk["text"]
            for chunk in chunks
        ]

                  embeddings = generate_embeddings(texts)

                  index = create_vector_store(embeddings)

                  save_vector_store(
            index,
            chunks,
            pdf_path,
            user_id
        )

                  print(
            f"Vector store rebuilt in "
            f"{time.time() - step_start:.2f}s"
        )

            else:

                print("Creating new vector store:", filename)

                step_start = time.time()
                pages = extract_text_from_pdf(pdf_path)

                print(
                    f"PDF extraction time: {time.time() - step_start:.2f}s"
                )

                if not pages:
                    print("No readable text:", filename)
                    continue

                step_start = time.time()
                chunks = create_chunks(pages)

                print(
                    f"Chunking time: {time.time() - step_start:.2f}s"
                )

                if not chunks:
                    print("No chunks created:", filename)
                    continue

                step_start = time.time()
                texts = [chunk["text"] for chunk in chunks]
                embeddings = generate_embeddings(texts)

                print(
                    f"Document embedding time: "
                    f"{time.time() - step_start:.2f}s"
                )

                step_start = time.time()
                index = create_vector_store(embeddings)

                print(
                    f"FAISS creation time: {time.time() - step_start:.2f}s"
                )

                save_vector_store(
                    index,
                    chunks,
                    pdf_path,
                    user_id
                )

                print("Vector store saved:", filename)

            step_start = time.time()

            retrieved_chunks = search_vector_store(
                query_embedding,
                index,
                chunks,
                top_k=min(5, len(chunks))
            )

            print(
                f"FAISS search time for {filename}: "
                f"{time.time() - step_start:.2f}s"
            )

            for chunk in retrieved_chunks:
                chunk["filename"] = filename

            all_retrieved_chunks.extend(retrieved_chunks)

    else:
        print("Conversation recall: no PDF sources will be retrieved.")

    print(
        f"Total retrieved chunks: {len(all_retrieved_chunks)}"
    )

    # Step 9: Rerank only when PDF chunks are available
    selected_sources = []

    if all_retrieved_chunks:

        step_start = time.time()

        reranked_chunks = rerank_results(
            retrieval_query,
            all_retrieved_chunks
        )

        print(
            f"Combined reranking time: "
            f"{time.time() - step_start:.2f}s"
        )

        if reranked_chunks:

            # Remove duplicate chunks and prefer page diversity
            selected_sources = select_diverse_sources(
                reranked_chunks,
                limit=3
            )

        print(
            f"Sources after duplicate removal and diversity selection: "
            f"{len(selected_sources)}"
        )

        for source in selected_sources:
            print(
                f"Selected source: {source.get('filename')} | "
                f"Page: {source.get('page')} | "
                f"Rerank score: {source.get('rerank_score')}"
            )

    else:
        print(
            "No relevant PDF chunks retrieved. "
            "Passing conversation history to answer generation."
        )

    # Step 10: Generate answer using PDF context and chat history
    step_start = time.time()

    try:

        answer = generate_answer(
            question,
            selected_sources,
            chat_history=chat_history
        )

    except AIProviderError:
        print("AI provider failure during answer generation.")
        raise

    except Exception as error:

        print(
            "Unexpected answer generation error:",
            str(error)
        )

        raise AIProviderError(
            "Unable to generate an answer using the configured AI providers."
        ) from error

    if not isinstance(answer, str) or not answer.strip():

        raise AIProviderError(
            "AI providers returned an empty answer."
        )

    print(
        f"Answer generation time: {time.time() - step_start:.2f}s"
    )

    print(
        f"Total RAG pipeline time: {time.time() - total_start:.2f}s"
    )

    # Step 11: Return combined result
    return {
        "question": question,
        "answer": answer,
        "sources": selected_sources,
        "documents_processed": len({
            chunk["filename"] for chunk in all_retrieved_chunks
        })
    }

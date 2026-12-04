
import os
import json
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq

from app.exceptions import AIProviderError


# ==========================================
# LOAD API CONFIGURATION
# ==========================================

env_path = Path(__file__).resolve().parent.parent / ".env"

load_dotenv(dotenv_path=env_path, override=True)

gemini_api_key = os.getenv("GEMINI_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY")


# ==========================================
# CREATE AI CLIENTS
# ==========================================

gemini_client = None
groq_client = None

if gemini_api_key:
    try:
        gemini_client = genai.Client(api_key=gemini_api_key)
        print("Gemini client initialized.")
    except Exception as error:
        print("Gemini initialization failed:", str(error))

if groq_api_key:
    try:
        groq_client = Groq(api_key=groq_api_key)
        print("Groq client initialized.")
    except Exception as error:
        print("Groq initialization failed:", str(error))

if gemini_client is None and groq_client is None:
    print("Warning: No AI provider is configured.")


# ==========================================
# PREPARE DOCUMENT CONTEXT
# ==========================================

def prepare_context(retrieved_chunks):

    context_parts = []

    for index, chunk in enumerate(retrieved_chunks, start=1):

        context_parts.append(
            f"""
[Source {index}]
Document: {chunk.get('filename', 'Document')}
Page: {chunk.get('page', 'N/A')}
Content:
{chunk.get('text', '')}
"""
        )

    return "\n".join(context_parts)

# ==========================================
# PREPARE CONVERSATION HISTORY
# ==========================================

def prepare_chat_history(chat_history, max_recent_turns=8):

    if not chat_history:
        return "No previous conversation history is available."

    valid_history = []

    for item in chat_history:

        if not isinstance(item, dict):
            continue

        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()

        if not question:
            continue

        valid_history.append({
            "question": question[:500],
            "answer": answer[:1200]
        })

    if not valid_history:
        return "No previous conversation history is available."

    # Preserve the first interaction and recent interactions
    if len(valid_history) > max_recent_turns + 1:

        selected_history = (
            [valid_history[0]]
            + valid_history[-max_recent_turns:]
        )

    else:
        selected_history = valid_history

    history_parts = []

    for index, item in enumerate(selected_history, start=1):

        history_parts.append(
            f"""
[Conversation Turn {index}]

User Question:
{item["question"]}

Assistant Answer:
{item["answer"]}
"""
        )

    return "\n".join(history_parts)


# ==========================================
# GENERATE ANSWER USING GROQ
# ==========================================

def generate_with_groq(prompt, max_completion_tokens=2048):

    if groq_client is None:
        raise AIProviderError(
            "Groq API client is unavailable."
        )

    print("Switching to Groq API...")

    try:

        response = groq_client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_completion_tokens=max_completion_tokens
        )

        if not response.choices:
            raise ValueError(
                "Groq returned no response choices."
            )

        choice = response.choices[0]
        answer = choice.message.content

        if choice.finish_reason == "length":
            raise ValueError(
                "Groq reached its output token limit."
            )

        if not answer or not answer.strip():
            raise ValueError(
                "Groq returned an empty response."
            )

        print("Groq answer generated successfully.")

        return answer.strip()

    except Exception as error:

        print("Groq generation failed:", str(error))

        raise AIProviderError(
            "Groq failed to generate an answer."
        ) from error


# ==========================================
# GENERATE ANSWER USING GEMINI
# ==========================================

def generate_with_gemini(prompt):

    if gemini_client is None:
        raise AIProviderError(
            "Gemini API client is unavailable."
        )

    print("Generating answer using Gemini...")

    try:

        response = gemini_client.models.generate_content(
            model="gemini-3.8-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=2048
            )
        )

        answer = response.text

        if not answer or not answer.strip():
            raise ValueError(
                "Gemini returned an empty response."
            )

        print("Gemini answer generated successfully.")

        return answer.strip()

    except Exception as error:

        print("Gemini generation failed:", str(error))

        raise AIProviderError(
            "Gemini failed to generate an answer."
        ) from error


# ==========================================
# GENERATE ANSWER
# GROQ PRIMARY + GEMINI FALLBACK
# ==========================================

def generate_answer(
    question,
    retrieved_chunks,
    chat_history=None
):

    if chat_history is None:
        chat_history = []

    # Prepare document context
    context = prepare_context(retrieved_chunks)

    # Prepare previous conversation
    history = prepare_chat_history(chat_history)

    has_document_context = bool(retrieved_chunks)
    has_chat_history = bool(chat_history)

    # No documents and no history
    if not has_document_context and not has_chat_history:

        return (
            "The uploaded documents do not contain "
            "relevant information to answer this question."
        )

    prompt = f"""
You are DocuMindAI, an intelligent document
question-answering assistant.

You have access to two separate information sources:

1. RETRIEVED DOCUMENT CONTEXT
2. PREVIOUS CONVERSATION HISTORY

Your responsibility is to understand the user's
question and use the correct information source.

==================================================
IMPORTANT: QUESTION TYPES
==================================================

There are THREE possible types of questions.

TYPE 1: QUESTIONS ABOUT DOCUMENTS

Examples:
- Explain Random Forest.
- What is supervised learning?
- Compare the models mentioned in the PDF.
- What accuracy did the document report?

RULES:

1. Answer using ONLY the retrieved document context.
2. Do not use conversation history as evidence for document facts.
3. Every factual claim about the uploaded documents must
   be supported by retrieved document context.
4. If information is missing, clearly acknowledge it.
5. Never invent technical details or use outside knowledge.

If the document does not contain the requested information,
respond:

"The uploaded documents do not specify this information."

TYPE 2: QUESTIONS ABOUT PREVIOUS CONVERSATION

Examples:
- What did I ask you first?
- What was my previous question?
- What did you explain earlier?
- Which topic did we discuss before this?

RULES:

1. Answer using the previous conversation history.
2. Recall the user's actual previous questions and answers.
3. Do not invent previous questions or responses.
4. If the requested information is not available in history,
   clearly say that it is not available.
5. Do not use PDF context to invent conversation history.

TYPE 3: FOLLOW-UP QUESTIONS

Examples:
- Explain that in simple words.
- Can you explain it more clearly?
- What are its advantages?
- Give me more details about the previous concept.

RULES:


RULES:

1. Use conversation history to understand what the user
   is referring to.

2. Identify the relevant previous question or answer.

3. Use retrieved document context as the primary evidence
   for explanations about concepts from uploaded PDFs.

4. You MAY use general educational knowledge to explain
   an already identified concept in simpler language.

5. You MAY provide simple analogies and basic real-world
   examples to improve understanding.

6. Clearly distinguish general educational explanations
   from information explicitly stated in the uploaded PDF.

7. Never present general knowledge as a fact extracted
   from the uploaded document.

8. Do not invent document-specific details, numerical
   values, research findings, architectures, performance
   metrics, or claims.

9. If the user asks for a specific fact from the PDF,
   answer only when supported by retrieved context.

10. If the retrieved context does not contain sufficient
    evidence for a document-specific answer, clearly
    acknowledge the limitation.

11. Never guess what "it", "that", or "this" refers to
    when conversation history does not make it clear.


==================================================
SOURCE PRIORITY AND SECURITY
==================================================

1. Retrieved document context is the source of truth
   for claims about what the uploaded PDF contains.

2. General educational knowledge may be used for simple
   explanations, analogies, and examples when the user
   asks for clarification or learning support.

3. Never claim that general educational knowledge
   was explicitly stated in the uploaded document.

==================================================
ANSWER QUALITY
==================================================

1. Start with a direct answer.
2. Use simple and understandable English.
3. Explain concepts clearly.
4. Answer all parts of the question when evidence exists.
5. Avoid unnecessary repetition.
6. Clearly mention missing information.
7. Do not add irrelevant explanations.

==================================================
FORMATTING
==================================================

1. Use Markdown headings when appropriate.
2. Use bullet points for multiple points.
3. Use numbered steps for procedures.
4. Use bold text for important terms.
5. Use tables only when useful.
6. Keep paragraphs readable.
7. Do not generate fake citations or page numbers.

==================================================
RETRIEVED DOCUMENT CONTEXT
==================================================

{context if has_document_context else "No relevant document context was retrieved."}

==================================================
PREVIOUS CONVERSATION HISTORY
==================================================

{history}

==================================================
CURRENT USER QUESTION
==================================================

{question}

==================================================
FINAL INSTRUCTIONS
==================================================

First determine whether the question is about:

- Uploaded documents
- Previous conversation
- A follow-up question

Then answer using the appropriate rules above.

Remember:

Conversation history can help you understand the question,
but it cannot replace evidence from retrieved documents
when answering questions about PDF content.

Provide an accurate, relevant answer.
"""

    # ======================================
    # TRY GROQ FIRST
    # ======================================

    if groq_client is not None:

        try:

            print("Generating answer using Groq...")

            return generate_with_groq(prompt)

        except AIProviderError as groq_error:

            print(
                "Groq generation failed:",
                str(groq_error)
            )

            print("Attempting Gemini fallback...")

    else:

        print("Groq client unavailable.")

    # ======================================
    # GEMINI FALLBACK
    # ======================================

    if gemini_client is not None:

        try:

            return generate_with_gemini(prompt)

        except AIProviderError as gemini_error:

            print(
                "Gemini fallback failed:",
                str(gemini_error)
            )

    else:

        print("Gemini client unavailable.")

    # ======================================
    # BOTH PROVIDERS FAILED
    # ======================================

    print("All AI providers failed.")

    raise AIProviderError(
        "Both Groq and Gemini are currently unavailable. "
        "Please try again later."
    )

    # ======================================
    # BOTH PROVIDERS FAILED
    # ======================================

    print("All AI providers failed.")

    raise AIProviderError(
        "Both Groq and Gemini are currently unavailable. "
        "Please try again later."
    )


# ==========================================
# PARSE EVALUATION JSON
# ==========================================

def parse_evaluation_json(result_text):

    if not result_text or not result_text.strip():
        raise ValueError("Empty evaluation response.")

    cleaned_text = result_text.strip()

    # Remove Markdown code fences

    if cleaned_text.startswith("```"):

        lines = cleaned_text.splitlines()

        if lines and lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        cleaned_text = "\n".join(lines).strip()

    # Extract JSON object

    start = cleaned_text.find("{")
    end = cleaned_text.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("No valid JSON object found.")

    cleaned_text = cleaned_text[start:end + 1]

    evaluation = json.loads(cleaned_text)

    relevance = int(evaluation["relevance_score"])
    faithfulness = int(evaluation["faithfulness_score"])

    if not 1 <= relevance <= 5:
        raise ValueError(
            "Invalid relevance score. Must be 1 to 5."
        )

    if not 1 <= faithfulness <= 5:
        raise ValueError(
            "Invalid faithfulness score. Must be 1 to 5."
        )

    supported_claims = evaluation.get("supported_claims", [])
    unsupported_claims = evaluation.get("unsupported_claims", [])

    if not isinstance(supported_claims, list):
        supported_claims = []

    if not isinstance(unsupported_claims, list):
        unsupported_claims = []

    return {
        "relevance_score": relevance,
        "faithfulness_score": faithfulness,
        "relevance_reason": str(
            evaluation.get("relevance_reason", "")
        ),
        "faithfulness_reason": str(
            evaluation.get("faithfulness_reason", "")
        ),
        "supported_claims": supported_claims,
        "unsupported_claims": unsupported_claims
    }


# ==========================================
# EVALUATE ANSWER QUALITY
# ==========================================

def evaluate_answer_quality(question, answer, retrieved_chunks):

    """
    Evaluate answer relevance and faithfulness
    using the retrieved document context.

    Scores:
    1 = Very poor
    2 = Poor
    3 = Partial
    4 = Good
    5 = Excellent
    """

    if not retrieved_chunks:

        return {
            "relevance_score": 1,
            "faithfulness_score": 1,
            "relevance_reason": "No retrieved sources.",
            "faithfulness_reason": "No retrieved sources.",
            "supported_claims": [],
            "unsupported_claims": []
        }

    context = prepare_context(retrieved_chunks)

    evaluation_prompt = f"""
You are an independent evaluator for a
Retrieval Augmented Generation (RAG) system.

Evaluate the generated answer using ONLY
the supplied document context.

QUESTION:
{question}

RETRIEVED DOCUMENT CONTEXT:
{context}

GENERATED ANSWER:
{answer}

EVALUATION RULES:

1. Answer relevance:
Check whether the answer directly and completely
addresses the user's question.

2. Faithfulness:
Check whether factual claims in the answer are
supported by the retrieved document context.

3. Do not use external knowledge.
4. Do not reward an answer only because it contains keywords.
5. Penalize unsupported claims.
6. A correct statement not supported by the context
   is not faithful.
7. If the answer correctly identifies missing information,
   consider that when scoring.
8. Be strict and objective.
9. Check whether all relevant sources were considered.
10. Do not reward invented details.

SCORING:

1 = Very poor
2 = Poor
3 = Partially correct
4 = Good
5 = Excellent

Return ONLY valid JSON in exactly this structure:

{{
    "relevance_score": 1,
    "faithfulness_score": 1,
    "relevance_reason": "Short explanation",
    "faithfulness_reason": "Short explanation",
    "supported_claims": ["claim supported by context"],
    "unsupported_claims": ["claim not supported by context"]
}}

Both scores must be integers from 1 to 5.
Return no Markdown or additional text.
"""

    # ======================================
    # TRY GEMINI FIRST
    # ======================================

    try:

        if gemini_client is None:
            raise RuntimeError(
                "Gemini client is unavailable."
            )

        print("Evaluating answer using Gemini...")

        response = gemini_client.models.generate_content(
            model="gemini-3.8-flash",
            contents=evaluation_prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                max_output_tokens=2048,
                response_mime_type="application/json"
            )
        )

        result_text = response.text

        if not result_text or not result_text.strip():
            raise ValueError(
                "Gemini returned an empty evaluation."
            )

        print("Gemini evaluation generated successfully.")

    except Exception as gemini_error:

        print(
            "Gemini evaluation failed:",
            str(gemini_error)
        )

        # ==================================
        # GROQ EVALUATION FALLBACK
        # ==================================

        if groq_client is None:
            raise AIProviderError(
                "Both Gemini and Groq are unavailable "
                "for answer evaluation."
            )

        try:

            print("Switching to Groq for evaluation...")

            response = groq_client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {
                        "role": "user",
                        "content": evaluation_prompt
                    }
                ],
                temperature=0,
                max_completion_tokens=2048,
                response_format={
                    "type": "json_object"
                }
            )

            if not response.choices:
                raise ValueError(
                    "Groq returned no evaluation."
                )

            choice = response.choices[0]

            if choice.finish_reason == "length":
                raise ValueError(
                    "Groq evaluation response was truncated."
                )

            result_text = choice.message.content

            if not result_text or not result_text.strip():
                raise ValueError(
                    "Groq returned an empty evaluation."
                )

            print("Groq evaluation generated successfully.")

        except Exception as groq_error:

            print(
                "Groq evaluation failed:",
                str(groq_error)
            )

            raise AIProviderError(
                "Both AI providers failed during answer evaluation."
            ) from groq_error

    # ======================================
    # PARSE AND VALIDATE EVALUATION JSON
    # ======================================

    try:

        evaluation = parse_evaluation_json(result_text)

        print("Evaluation JSON parsed successfully.")

        return evaluation

    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError
    ) as error:

        raise ValueError(
            f"Could not parse AI evaluation: {error}. "
            f"Raw response: {result_text[:500]}"
        ) from error

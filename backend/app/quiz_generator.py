
import os
import json
import re
import requests
import logging

from pathlib import Path
from dotenv import load_dotenv

from app.exceptions import AIProviderError


# ==========================================
# OPENROUTER CONFIGURATION
# ==========================================

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Automatic selection of an available free model
OPENROUTER_MODEL = "openrouter/free"

logger = logging.getLogger(__name__)


# ==========================================
# PREPARE DOCUMENT CONTEXT
# ==========================================

def prepare_quiz_context(document_chunks, max_chars=18000):

    if not document_chunks:
        raise ValueError("No document content available.")

    context_parts = []
    total_chars = 0

    for index, chunk in enumerate(document_chunks, start=1):

        filename = chunk.get("filename", "Document")
        page = chunk.get("page", "N/A")
        content = str(chunk.get("text", "")).strip()

        if not content:
            continue

        remaining = max_chars - total_chars

        if remaining <= 0:
            break

        content = content[:remaining]

        context_parts.append(
            f"""
[Source {index}]
Document: {filename}
Page: {page}

Content:
{content}
"""
        )

        total_chars += len(content)

    if not context_parts:
        raise ValueError("No readable document content found.")

    return "\n".join(context_parts)


# ==========================================
# BUILD QUIZ PROMPT
# ==========================================

def build_quiz_prompt(context, difficulty, num_questions):

    return f"""
You are DocuMindAI, an expert educational quiz generator.

Generate a high-quality multiple-choice quiz using
ONLY the supplied document context.

DIFFICULTY: {difficulty}
NUMBER OF QUESTIONS: {num_questions}

IMPORTANT RULES:

1. Generate exactly {num_questions} questions.
2. Every question must have exactly four options.
3. Only one option must be correct.
4. Questions must be based on the supplied document.
5. Do not invent facts or unsupported information.
6. Avoid repeating the same concept.
7. Make questions clear and understandable.
8. Include a short explanation for every correct answer.
9. Use the requested difficulty level.

DIFFICULTY GUIDELINES:

Easy:
- Basic definitions.
- Important terms.
- Direct facts from the document.

Medium:
- Understanding concepts.
- Comparing information.
- Applying concepts described in the document.

Hard:
- Deeper conceptual understanding.
- Analytical questions.
- Connecting multiple ideas from the document.

OUTPUT FORMAT:

Return ONLY valid JSON.

Use this exact structure:

{{
    "questions": [
        {{
            "question": "Question text",
            "options": {{
                "A": "First option",
                "B": "Second option",
                "C": "Third option",
                "D": "Fourth option"
            }},
            "correct_answer": "A",
            "explanation": "Explanation based on the document",
            "page": "2"
        }}
    ]
}}

VALIDATION RULES:

- correct_answer must be A, B, C, or D.
- All four options must be different.
- Only one option can be correct.
- Explanation must support the correct answer.
- Do not include Markdown code fences.
- Do not include text outside the JSON object.

DOCUMENT CONTEXT:

{context}
"""


# ==========================================
# GENERATE QUIZ USING OPENROUTER
# ==========================================

def generate_quiz_with_ai(prompt):

    if not OPENROUTER_API_KEY:
        raise AIProviderError(
            "OpenRouter API key is missing. "
            "Please configure OPENROUTER_API_KEY in your .env file."
        )

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:5173",
        "X-Title": "DocuMindAI"
    }

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.3,
        "max_tokens": 6000
    }

    try:

        print("Generating quiz using OpenRouter...")

        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=120
        )

        print("OpenRouter status:", response.status_code)

        if response.status_code != 200:

            logger.error(
                "OpenRouter API error: %s",
                response.text[:2000]
            )

            raise AIProviderError(
                f"OpenRouter request failed ({response.status_code}). "
                "Check the server logs for details."
            )

        result = response.json()

        choices = result.get("choices", [])

        if not choices:

            logger.error(
                "OpenRouter returned no choices: %s",
                json.dumps(result)[:3000]
            )

            raise AIProviderError(
                "OpenRouter returned no response choices."
            )

        choice = choices[0]

        message = choice.get("message") or {}

        answer = message.get("content")

        print("OpenRouter model:", result.get("model"))
        print("Finish reason:", choice.get("finish_reason"))
        print("Native finish reason:", choice.get("native_finish_reason"))
        print("Message fields:", list(message.keys()))

        # Handle text returned as a list
        if isinstance(answer, list):

            answer = "".join(
                item.get("text", "")
                for item in answer
                if isinstance(item, dict)
            )

        # Check alternative reasoning field for diagnostics
        if not answer or not str(answer).strip():

            logger.error(
                "OpenRouter empty content. Response details: %s",
                json.dumps(result)[:3000]
            )

            raise AIProviderError(
                "OpenRouter returned empty content. "
                "Check backend terminal logs for model and finish reason."
            )

        print("OpenRouter quiz response received.")

        return answer.strip()

    except requests.Timeout as error:

        logger.error("OpenRouter request timed out.")

        raise AIProviderError(
            "Quiz generation timed out. Please try again."
        ) from error

    except requests.RequestException as error:

        logger.error(
            "OpenRouter connection failed: %s",
            str(error)
        )

        raise AIProviderError(
            "Could not connect to OpenRouter. Please try again."
        ) from error


# ==========================================
# PARSE AI JSON RESPONSE
# ==========================================

def parse_quiz_response(response_text):

    if not response_text:
        raise ValueError("Empty quiz response.")

    cleaned = response_text.strip()

    # Remove Markdown code fences
    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )

    cleaned = re.sub(r"\s*```$", "", cleaned)

    # Extract JSON object
    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("No valid JSON object found.")

    cleaned = cleaned[start:end + 1]

    data = json.loads(cleaned)

    questions = data.get("questions")

    if not isinstance(questions, list):
        raise ValueError("Questions must be a list.")

    validated_questions = []

    for index, question in enumerate(questions, start=1):

        if not isinstance(question, dict):
            continue

        question_text = str(
            question.get("question", "")
        ).strip()

        options = question.get("options")

        correct_answer = str(
            question.get("correct_answer", "")
        ).strip().upper()

        explanation = str(
            question.get("explanation", "")
        ).strip()

        page = question.get("page", "N/A")

        if not question_text or not explanation:
            continue

        if not isinstance(options, dict):
            continue

        required_keys = ["A", "B", "C", "D"]

        if any(key not in options for key in required_keys):
            continue

        clean_options = {
            key: str(options[key]).strip()
            for key in required_keys
        }

        if any(not value for value in clean_options.values()):
            continue

        if len({
            value.casefold()
            for value in clean_options.values()
        }) != 4:
            continue

        if correct_answer not in required_keys:
            continue

        validated_questions.append({
            "id": index,
            "question": question_text,
            "options": clean_options,
            "correct_answer": correct_answer,
            "explanation": explanation,
            "page": str(page)
        })

    if not validated_questions:
        raise ValueError(
            "No valid questions could be extracted from the AI response."
        )

    return validated_questions


def generate_quiz(
    document_chunks,
    difficulty="Medium",
    num_questions=10
):

    allowed_difficulties = [
        "Easy",
        "Medium",
        "Hard"
    ]

    if difficulty not in allowed_difficulties:
        raise ValueError(
            "Difficulty must be Easy, Medium, or Hard."
        )

    if not isinstance(num_questions, int) or isinstance(num_questions, bool):
        raise ValueError("Number of questions must be an integer.")

    if not 1 <= num_questions <= 20:
        raise ValueError(
            "Number of questions must be between 1 and 20."
        )

    context = prepare_quiz_context(document_chunks)

    prompt = build_quiz_prompt(
        context,
        difficulty,
        num_questions
    )

    ai_response = generate_quiz_with_ai(prompt)

    questions = parse_quiz_response(ai_response)

    if len(questions) != num_questions:
        raise AIProviderError(
            f"AI generated {len(questions)} valid questions, "
            f"but {num_questions} were requested. "
            "Please generate the quiz again."
        )

    return {
        "difficulty": difficulty,
        "total_questions": len(questions),
        "questions": questions
    }


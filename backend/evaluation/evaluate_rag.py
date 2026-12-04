
import os
import json
import time
import getpass
import requests
import sys

from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.generator import evaluate_answer_quality

BASE_URL = "http://127.0.0.1:8000"

DATASET_PATH = os.path.join(
    os.path.dirname(__file__),
    "rag_eval_dataset.json"
)

REPORT_DIR = os.path.join(
    os.path.dirname(__file__),
    "reports"
)

PDF_FILENAME = "DocuMindAI_Long_Test_Document_15_Pages.pdf"

ABSTENTION_PHRASES = [
    "not found in the document",
    "not available in the document",
    "no relevant information",
    "not provided in the document",
    "cannot find this information",
    "does not mention",
    "not mentioned in the document",
    "insufficient information",
    "do not specify",
    "does not specify",
    "not specified in the document",
    "information is not found"
]


def load_dataset():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def get_page_numbers(sources):

    pages = set()

    for source in sources:

        page = source.get("page")

        if page is not None:
            try:
                pages.add(int(page))
            except (ValueError, TypeError):
                pass

    return sorted(pages)


def calculate_keyword_coverage(answer, expected_keywords):

    if not expected_keywords:
        return None

    answer = answer.lower()

    matched = [
        keyword
        for keyword in expected_keywords
        if keyword.lower() in answer
    ]

    coverage = len(matched) / len(expected_keywords)

    return {
        "matched_keywords": matched,
        "missing_keywords": [
            keyword
            for keyword in expected_keywords
            if keyword.lower() not in answer
        ],
        "coverage": round(coverage, 3)
    }


def check_abstention(answer):

    answer = answer.lower()

    return any(
        phrase in answer
        for phrase in ABSTENTION_PHRASES
    )


def create_conversation(token, filename):

    response = requests.post(
        f"{BASE_URL}/conversations",
        headers={
            "Authorization": f"Bearer {token}"
        },
        data={
            "filenames": json.dumps([filename])
        },
        timeout=30
    )

    response.raise_for_status()

    return response.json()["conversation_id"]


def ask_question(token, conversation_id, filename, question):

    response = requests.post(
        f"{BASE_URL}/ask",
        headers={
            "Authorization": f"Bearer {token}"
        },
        data={
            "filenames": json.dumps([filename]),
            "question": question,
            "conversation_id": conversation_id
        },
        timeout=180
    )

    response.raise_for_status()

    return response.json()


def evaluate_question(token, conversation_id, item):

    question = item["question"]

    print("\n" + "-" * 60)
    print(f"Question {item['id']}: {question}")

    start_time = time.time()

    result = ask_question(
        token,
        conversation_id,
        PDF_FILENAME,
        question
    )

    elapsed = round(time.time() - start_time, 2)

    answer = result.get("answer", "")
    sources = result.get("sources", [])

    # Evaluate answer relevance and faithfulness
    try:

        answer_quality = evaluate_answer_quality(
            question,
            answer,
            sources
        )

    except Exception as error:

        print("Answer quality evaluation failed:", str(error))

        answer_quality = {
            "relevance_score": None,
            "faithfulness_score": None,
            "relevance_reason": "Evaluation service unavailable.",
            "faithfulness_reason": "Evaluation service unavailable."
        }

    print("Answer relevance:", answer_quality["relevance_score"], "/ 5")
    print("Faithfulness:", answer_quality["faithfulness_score"], "/ 5")
    print("Relevance reason:", answer_quality["relevance_reason"])
    print("Faithfulness reason:", answer_quality["faithfulness_reason"])

    retrieved_pages = get_page_numbers(sources)

    expected_pages = set(item["expected_pages"])

    matched_pages = sorted(
        expected_pages.intersection(retrieved_pages)
    )

    if item["answerable"]:

        page_hit = bool(matched_pages)

        page_recall = (
            len(matched_pages) / len(expected_pages)
            if expected_pages
            else None
        )

        keyword_result = calculate_keyword_coverage(
            answer,
            item["expected_keywords"]
        )

        abstained = None

    else:

        page_hit = None
        page_recall = None
        keyword_result = None
        abstained = check_abstention(answer)

    evaluation = {
        "id": item["id"],
        "question": question,
        "answerable": item["answerable"],
        "answer": answer,
        "expected_pages": item["expected_pages"],
        "retrieved_pages": retrieved_pages,
        "matched_pages": matched_pages,
        "page_hit": page_hit,
        "page_recall": page_recall,
        "keyword_evaluation": keyword_result,
        "abstention_detected": abstained,
        "response_time_seconds": elapsed,
        "answer_quality": answer_quality,
        "source_count": len(sources)
    }

    print("Retrieved pages:", retrieved_pages)
    print("Expected pages:", item["expected_pages"])
    print("Answer:", answer[:250].replace("\n", " "))

    if page_hit is not None:
        print("Page hit:", page_hit)

    if keyword_result:
        print("Keyword coverage:", keyword_result["coverage"])

    if abstained is not None:
        print("Abstention detected:", abstained)

    print("Response time:", elapsed, "seconds")

    return evaluation


def calculate_metrics(results):

    # Exclude API request failures
    successful_results = [
        item for item in results
        if "error" not in item
    ]

    answerable = [
        item for item in successful_results
        if item["answerable"]
    ]

    unanswerable = [
        item for item in successful_results
        if not item["answerable"]
    ]

    page_hits = [
        item for item in answerable
        if item["page_hit"] is not None
    ]

    page_recalls = [
        item["page_recall"]
        for item in answerable
        if item["page_recall"] is not None
    ]

    keyword_coverages = [
        item["keyword_evaluation"]["coverage"]
        for item in answerable
        if item["keyword_evaluation"] is not None
    ]

    abstention_count = sum(
        1 for item in unanswerable
        if item["abstention_detected"]
    )

    # Collect successful AI judge evaluations
    quality_results = [
        item["answer_quality"]
        for item in successful_results
        if item.get("answer_quality")
        and item["answer_quality"].get("relevance_score") is not None
        and item["answer_quality"].get("faithfulness_score") is not None
    ]

    average_relevance = (
        sum(item["relevance_score"] for item in quality_results)
        / len(quality_results)
        if quality_results else None
    )

    average_faithfulness = (
        sum(item["faithfulness_score"] for item in quality_results)
        / len(quality_results)
        if quality_results else None
    )

    return {

        "total_questions": len(results),

        "successful_questions": len(successful_results),

        "failed_questions": len(results) - len(successful_results),

        "answerable_questions": len(answerable),

        "unanswerable_questions": len(unanswerable),

        "page_hit_rate": round(
            sum(item["page_hit"] for item in page_hits)
            / len(page_hits), 3
        ) if page_hits else None,

        "average_page_recall": round(
            sum(page_recalls) / len(page_recalls), 3
        ) if page_recalls else None,

        "average_keyword_coverage": round(
            sum(keyword_coverages) / len(keyword_coverages), 3
        ) if keyword_coverages else None,

        "unanswerable_abstention_rate": round(
            abstention_count / len(unanswerable), 3
        ) if unanswerable else None,

        "average_relevance_score": round(
            average_relevance, 2
        ) if average_relevance is not None else None,

        "average_faithfulness_score": round(
            average_faithfulness, 2
        ) if average_faithfulness is not None else None,

        "successful_quality_evaluations": len(quality_results),

        "average_response_time_seconds": round(
            sum(item["response_time_seconds"] for item in successful_results)
            / len(successful_results), 2
        ) if successful_results else None
    }


def main():

    print("=" * 60)
    print("DOCUMINDAI - RAG EVALUATION")
    print("=" * 60)

    if not os.path.exists(DATASET_PATH):
        print("Evaluation dataset not found:", DATASET_PATH)
        return

    dataset = load_dataset()

    print("\nPDF:", PDF_FILENAME)
    print("Total questions:", len(dataset))

    token = getpass.getpass(
        "\nEnter your JWT access token: "
    ).strip()

    if not token:
        print("JWT token is required.")
        return

    try:

        print("\nCreating evaluation conversation...")

        conversation_id = create_conversation(
            token,
            PDF_FILENAME
        )

        print("Conversation created:", conversation_id)

        results = []

        for item in dataset:

            try:

                evaluation = evaluate_question(
                    token,
                    conversation_id,
                    item
                )

                results.append(evaluation)

            except requests.RequestException as error:

                print(
                    f"Question {item['id']} failed:",
                    str(error)
                )

                results.append({
                    "id": item["id"],
                    "question": item["question"],
                    "error": str(error)
                })

        metrics = calculate_metrics(results)

        os.makedirs(REPORT_DIR, exist_ok=True)

        report = {
            "project": "DocuMindAI",
            "evaluation_date": datetime.now().isoformat(),
            "document": PDF_FILENAME,
            "conversation_id": conversation_id,
            "metrics": metrics,
            "results": results
        }

        report_path = os.path.join(
            REPORT_DIR,
            "rag_evaluation_report.json"
        )

        with open(
            report_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                report,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("\n" + "=" * 60)
        print("EVALUATION COMPLETED")
        print("=" * 60)

        for metric, value in metrics.items():
            print(f"{metric}: {value}")

        print("\nReport saved at:")
        print(report_path)

    except requests.RequestException as error:

        print("\nAPI connection or request failed:")
        print(error)

        if getattr(error, "response", None) is not None:
            print("Server response:", error.response.text)


if __name__ == "__main__":
    main()

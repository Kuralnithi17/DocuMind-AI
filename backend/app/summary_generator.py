
from app.generator import (
    gemini_client,
    generate_with_groq
)

import time
from google.genai import types


# ==========================================
# CONFIGURATION
# ==========================================

MAX_BATCH_CHARS = 12000

BATCH_OUTPUT_TOKENS = 2048
CONDENSE_OUTPUT_TOKENS = 1536
FINAL_OUTPUT_TOKENS = 4096

MAX_AI_RETRIES = 3


# ==========================================
# TABLE PRESERVATION RULES
# ==========================================

TABLE_RULES = """
TABLE AND NUMERICAL DATA PRESERVATION:

1. Preserve original table headings and column names.
2. Preserve clearly readable rows and their values.
3. Keep each value under its correct column.
4. Preserve decimal values exactly.
5. Do not round, modify or calculate values.
6. Preserve model names, labels, units and percentages.
7. Present important tables in Markdown format.
8. Mark unclear values instead of guessing.
9. Never invent missing table entries.
10. Do not replace important tables with descriptions.
"""


# ==========================================
# GROQ RETRY DELAY
# ==========================================

def get_groq_retry_delay(error, attempt):

    default_wait = 10 * (attempt + 1)

    try:
        response = getattr(error, "response", None)

        if response is not None:
            headers = getattr(response, "headers", {})
            retry_after = headers.get("retry-after")

            if retry_after:
                return max(1, float(retry_after))

    except (ValueError, TypeError, AttributeError):
        pass

    return default_wait


# ==========================================
# AI GENERATION WITH GEMINI + GROQ
# ==========================================

def generate_with_ai(prompt, max_output_tokens=2048):

    # STEP 1: TRY GEMINI

    try:

        print("Generating summary using Gemini...")

        response = gemini_client.models.generate_content(
            model="gemini-3.8-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=max_output_tokens
            )
        )

        if not response.text or not response.text.strip():
            raise ValueError(
                "Gemini returned an empty response."
            )

        print("Gemini summary generated successfully.")

        return response.text.strip()

    except Exception as error:

        error_message = str(error).upper()

        retryable_errors = [
            "429",
            "RESOURCE_EXHAUSTED",
            "503",
            "UNAVAILABLE",
            "504",
            "DEADLINE_EXCEEDED"
        ]

        if not any(
            code in error_message
            for code in retryable_errors
        ):
            raise

        print(
            "\nGemini unavailable. Switching to Groq..."
        )

    # STEP 2: GROQ FALLBACK

    for attempt in range(MAX_AI_RETRIES):

        try:

            print(
                f"Groq attempt {attempt + 1}/{MAX_AI_RETRIES}..."
            )

            result = generate_with_groq(
                prompt,
                max_completion_tokens=max_output_tokens
            )

            if not result or not result.strip():
                raise ValueError(
                    "Groq returned an empty summary."
                )

            print("Groq summary generated successfully.")

            return result.strip()

        except Exception as error:

            error_message = str(error).upper()

            is_rate_limited = (
                "429" in error_message
                or "RATE_LIMIT" in error_message
                or "RATE LIMIT" in error_message
                or "TOO MANY REQUESTS" in error_message
            )

            if not is_rate_limited:
                raise

            if attempt == MAX_AI_RETRIES - 1:
                raise

            wait_time = get_groq_retry_delay(
                error,
                attempt
            )

            print(
                f"Groq rate limit reached. "
                f"Waiting {wait_time:.1f} seconds..."
            )

            time.sleep(wait_time)

    raise RuntimeError(
        "All AI generation attempts failed."
    )


# ==========================================
# GENERATE WITH OUTPUT-LIMIT FALLBACK
# ==========================================

def generate_with_output_fallback(
    primary_prompt,
    fallback_prompt,
    max_output_tokens
):

    try:

        return generate_with_ai(
            primary_prompt,
            max_output_tokens=max_output_tokens
        )

    except ValueError as error:

        if "output token limit" not in str(error).lower():
            raise

        print(
            "\nOutput token limit reached."
            "\nRetrying with a shorter prompt..."
        )

        return generate_with_ai(
            fallback_prompt,
            max_output_tokens=max_output_tokens
        )


# ==========================================
# CREATE PAGE BATCHES
# ==========================================

def create_page_batches(extracted_pages):

    batches = []
    current_batch = []
    current_size = 0

    for page in extracted_pages:

        page_number = page["page"]
        page_text = page["text"]

        for start in range(
            0,
            len(page_text),
            MAX_BATCH_CHARS
        ):

            text_part = page_text[
                start:start + MAX_BATCH_CHARS
            ]

            page_content = (
                f"Page {page_number}:\n{text_part}"
            )

            if (
                current_size + len(page_content)
                > MAX_BATCH_CHARS
                and current_batch
            ):

                batches.append(current_batch)
                current_batch = []
                current_size = 0

            current_batch.append(page_content)
            current_size += len(page_content)

    if current_batch:
        batches.append(current_batch)

    return batches


# ==========================================
# MAP: GENERATE PARTIAL SUMMARY
# ==========================================

def generate_batch_summary(batch, batch_number):

    context = "\n".join(batch)

    prompt = f"""
You are DocuMindAI, a professional document
summarization assistant.

Summarize this portion of an uploaded PDF.

RULES:

1. Use only supplied document content.
2. Do not invent facts or examples.
3. Do not add external knowledge.
4. Preserve important concepts and explanations.
5. Include original PDF page numbers.
6. Preserve technical terms accurately.
7. Cover all major topics in this section.
8. Avoid unnecessary repetition.
9. Use concise but informative explanations.

{TABLE_RULES}

DOCUMENT SECTION: {batch_number}

DOCUMENT CONTENT:

{context}

Generate a structured partial summary using
headings and bullet points.

Include actual Markdown tables wherever
important tables appear in the content.
"""

    return generate_with_ai(
        prompt,
        max_output_tokens=BATCH_OUTPUT_TOKENS
    )


# ==========================================
# REDUCE STEP 1: CONDENSE ONE SECTION
# ==========================================

def condense_one_summary(summary, section_number):

    print(
        f"\nCondensing section {section_number}..."
    )

    primary_prompt = f"""
You are DocuMindAI.

Condense the following document section summary.

IMPORTANT RULES:

1. Preserve every major topic.
2. Preserve important definitions and technical terms.
3. Preserve original PDF page references.
4. Preserve important numerical values exactly.
5. Preserve important Markdown tables and their values.
6. Remove repeated explanations.
7. Do not invent facts.
8. Do not add external knowledge.
9. Use concise headings and bullet points.
10. Do not omit important concepts.

{TABLE_RULES}

SECTION SUMMARY:

{summary}

Produce a concise but informative summary.
"""

    fallback_prompt = f"""
Create a shorter structured summary of this section.

Preserve:
- Major topics
- Important definitions
- Technical terms
- Page references
- Important numerical values
- Important table rows and columns

Do not invent information.

SECTION:

{summary}

Return a concise summary.
"""

    condensed = generate_with_output_fallback(
        primary_prompt,
        fallback_prompt,
        CONDENSE_OUTPUT_TOKENS
    )

    if not condensed:
        raise ValueError(
            f"Empty condensed summary for section {section_number}."
        )

    print(
        f"Section {section_number} condensed successfully."
    )

    return condensed


# ==========================================
# REDUCE STEP 2: CONDENSE ALL SECTIONS
# ==========================================

def condense_partial_summaries(partial_summaries):

    condensed_sections = []

    total_sections = len(partial_summaries)

    print(
        f"\nStarting staged condensation of "
        f"{total_sections} sections..."
    )

    for index, summary in enumerate(
        partial_summaries,
        start=1
    ):

        condensed = condense_one_summary(
            summary,
            index
        )

        condensed_sections.append(condensed)

    combined_summary = "\n\n".join(
        f"SECTION {index}:\n{summary}"
        for index, summary in enumerate(
            condensed_sections,
            start=1
        )
    )

    print(
        "\nAll sections condensed successfully."
    )

    print(
        f"Combined summary size: "
        f"{len(combined_summary)} characters"
    )

    return combined_summary


# ==========================================
# REDUCE STEP 3: FINAL SUMMARY
# ==========================================

def generate_final_summary(partial_summaries, total_pages):

    condensed_summary = condense_partial_summaries(
        partial_summaries
    )

    print(
        "\nGenerating final structured summary..."
    )

    primary_prompt = f"""
You are DocuMindAI, a professional document
summarization assistant.

Generate a complete and well-organized summary
using ONLY the supplied document sections.

TOTAL PDF PAGES: {total_pages}

STRICT RULES:

1. Cover important topics from every section.
2. Preserve technical terms and definitions.
3. Preserve original PDF page references.
4. Do not invent facts or page numbers.
5. Remove repeated explanations.
6. Preserve important numerical values.
7. Preserve important tables and their values.
8. Do not add external knowledge.
9. Use simple professional English.
10. Do not omit major topics.

{TABLE_RULES}

OUTPUT FORMAT:

## Document Overview

Brief introduction and actual PDF page count.

## Key Points

Organized headings and bullet points.
Include relevant original page references.

## Important Terms

Important technical terms and definitions.

## Important Tables

Include important tables wherever present.

## Conclusion

Main takeaways from the document.

DOCUMENT SECTIONS:

{condensed_summary}

Generate the complete final summary.
"""

    fallback_prompt = f"""
Create a concise final summary of this PDF.

Actual PDF pages: {total_pages}

Preserve:
- Every major topic
- Important technical terms
- Numerical values
- Original page references
- Important table information

Do not invent facts.

Use these headings:

## Document Overview
## Key Points
## Important Terms
## Conclusion

DOCUMENT CONTENT:

{condensed_summary}

Generate the final summary.
"""

    final_summary = generate_with_output_fallback(
        primary_prompt,
        fallback_prompt,
        FINAL_OUTPUT_TOKENS
    )

    if not final_summary:
        raise ValueError(
            "Final summary generation returned empty content."
        )

    return final_summary


# ==========================================
# MAIN DOCUMENT SUMMARY FUNCTION
# ==========================================

def generate_document_summary(extracted_pages):

    if not extracted_pages:
        return "No readable content found in this PDF."

    print(
        "\n========== DOCUMENT SUMMARY STARTED =========="
    )

    # STEP 1: DOCUMENT STATISTICS

    print("\nExtracting document statistics...")

    total_characters = sum(
        len(page["text"])
        for page in extracted_pages
    )

    print(
        f"Total extracted pages: {len(extracted_pages)}"
    )

    print(
        f"Total extracted characters: {total_characters}"
    )

    # STEP 2: CREATE BATCHES

    print("\nCreating document batches...")

    batches = create_page_batches(extracted_pages)

    print(
        f"Total batches created: {len(batches)}"
    )

    if not batches:
        return "No readable content found in this PDF."

    for index, batch in enumerate(batches, start=1):

        batch_size = sum(
            len(item)
            for item in batch
        )

        print(
            f"Batch {index}: {batch_size} characters"
        )

    # STEP 3: GENERATE PARTIAL SUMMARIES

    partial_summaries = []

    for index, batch in enumerate(batches, start=1):

        print(
            f"\nSummarizing batch {index} "
            f"of {len(batches)}..."
        )

        summary = generate_batch_summary(
            batch,
            index
        )

        if not summary:
            raise ValueError(
                f"Empty summary returned for batch {index}."
            )

        partial_summaries.append(summary)

        print(
            f"Batch {index} summarized successfully."
        )

    # STEP 4: HIERARCHICAL SUMMARIZATION

    print(
        "\nStarting hierarchical summarization..."
    )

    final_summary = generate_final_summary(
        partial_summaries,
        len(extracted_pages)
    )

    if not final_summary:
        raise ValueError(
            "Final document summary returned empty content."
        )

    print(
        "\nFinal document summary generated successfully."
    )

    print(
        "========== DOCUMENT SUMMARY COMPLETED ==========\n"
    )

    return final_summary

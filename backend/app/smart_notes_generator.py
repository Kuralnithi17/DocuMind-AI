
import logging
import time

from app.generator import (
    groq_client,
    gemini_client,
    AIProviderError,
    generate_with_groq,
    generate_with_gemini
)

logger = logging.getLogger(__name__)


# ==========================================
# CONFIGURATION
# ==========================================

MAX_BATCH_CHARS = 10000
BATCH_OUTPUT_TOKENS = 3000
FINAL_OUTPUT_TOKENS = 4096
MAX_AI_RETRIES = 2


# ==========================================
# PREPARE DOCUMENT CHUNKS
# ==========================================

def prepare_notes_batches(document_chunks):

    if not document_chunks:
        raise ValueError("No document content available.")

    batches = []
    current_batch = []
    current_size = 0

    for index, chunk in enumerate(document_chunks, start=1):

        text = str(chunk.get("text", "")).strip()

        if not text:
            continue

        filename = chunk.get("filename", "Document")
        page = chunk.get("page", "N/A")

        content = (
            f"Document: {filename}\n"
            f"Page: {page}\n"
            f"Content:\n{text}\n"
        )

        # Split exceptionally large individual chunks.
        parts = [
            content[i:i + MAX_BATCH_CHARS]
            for i in range(0, len(content), MAX_BATCH_CHARS)
        ]

        for part in parts:

            if (
                current_size + len(part) > MAX_BATCH_CHARS
                and current_batch
            ):
                batches.append("\n".join(current_batch))
                current_batch = []
                current_size = 0

            current_batch.append(part)
            current_size += len(part)

    if current_batch:
        batches.append("\n".join(current_batch))

    if not batches:
        raise ValueError("The document contains no readable text.")

    logger.info("Created %s Smart Notes batches.", len(batches))

    return batches


# ==========================================
# BUILD BATCH NOTES PROMPT
# ==========================================

def build_batch_notes_prompt(context, batch_number):

    return f"""
You are an expert educational tutor.

Create detailed study notes from the supplied
section of a PDF document.

This is document section {batch_number}.

SOURCE CONTENT:
{context}

INSTRUCTIONS:

1. Identify all important topics and subtopics.
2. Explain concepts in simple student-friendly English.
3. Include definitions and technical terminology.
4. Explain processes step by step where relevant.
5. Preserve formulas and numerical values exactly.
6. Preserve original PDF page numbers.
7. Include source examples and important tables.
8. Add illustrative examples only when helpful.
9. Clearly label additional illustrative examples.
10. Do not invent document facts or results.
11. Do not omit important information.
12. Do not create a general document overview.
13. Avoid repeating the same explanation.

Use Markdown headings, bullet points and tables.

Generate detailed educational notes for this section.
"""


# ==========================================
# GENERATE USING GROQ AND GEMINI
# ==========================================

def generate_notes_with_ai(prompt, max_tokens):

    errors = []

    # GROQ FIRST

    if groq_client is not None:

        for attempt in range(MAX_AI_RETRIES):

            try:

                logger.info(
                    "Generating notes using Groq. Attempt %s",
                    attempt + 1
                )

                result = generate_with_groq(
                    prompt,
                    max_completion_tokens=max_tokens
                )

                if result and result.strip():
                    return result.strip()

                errors.append("Groq returned an empty response.")

                break

            except AIProviderError as error:

                logger.warning("Groq failed: %s", error)
                errors.append(f"Groq: {error}")

                message = str(error).lower()

                retryable = any(
                    term in message
                    for term in [
                        "429",
                        "rate limit",
                        "too many requests",
                        "503",
                        "unavailable"
                    ]
                )

                if not retryable or attempt == MAX_AI_RETRIES - 1:
                    break

                time.sleep(5 * (attempt + 1))

    # GEMINI FALLBACK

    if gemini_client is not None:

        try:

            logger.info("Trying Gemini for Smart Notes.")

            result = generate_with_gemini(prompt)

            if result and result.strip():
                return result.strip()

            errors.append("Gemini returned an empty response.")

        except AIProviderError as error:

            logger.warning("Gemini failed: %s", error)
            errors.append(f"Gemini: {error}")

    raise AIProviderError(
        "Smart Notes generation failed. "
        + " | ".join(errors)
    )


# ==========================================
# GENERATE NOTES FOR EACH BATCH
# ==========================================

def generate_batch_notes(batch, batch_number):

    prompt = build_batch_notes_prompt(
        batch,
        batch_number
    )

    logger.info(
        "Generating Smart Notes for batch %s.",
        batch_number
    )

    result = generate_notes_with_ai(
        prompt,
        BATCH_OUTPUT_TOKENS
    )

    if not result:
        raise AIProviderError(
            f"Empty notes generated for batch {batch_number}."
        )

    return result

# ==========================================
# SMART NOTES BATCH PROMPT
# ==========================================

def build_batch_notes_prompt(context, batch_number):

    return f"""
You are an expert educational tutor.

Create detailed, accurate, student-friendly study
notes from the supplied section of a PDF document.

This is document section {batch_number}.

SOURCE CONTENT:
{context}

INSTRUCTIONS:

1. Identify all important topics and subtopics.
2. Explain concepts in simple student-friendly English.
3. Include definitions and technical terminology.
4. Explain processes step by step where relevant.
5. Preserve formulas, numerical values and technical terms.
6. Preserve original PDF page numbers.
7. Include important source examples and tables.
8. Add illustrative examples only when helpful.
9. Clearly label additional examples as "Illustrative Example".
10. Do not invent document facts, results or statistics.
11. Do not omit important information.
12. Do not create a general document overview.
13. Avoid repeating the same explanation.
14. Use meaningful Markdown headings and subheadings.
15. Do not create a new main title for every batch.
16. Keep explanations clear, structured and detailed.
17. Generate a Table of Contents for the complete document
    only once, not separately for every batch.
18. Include the main topics and important subtopics.
19. Use numbered entries and nested bullet points.
20. Do not include page numbers in the Table of Contents
    unless they are verified from the PDF.

FORMULA FORMATTING RULES:

1. Preserve all mathematical formulas from the source.
2. Use $$ ... $$ for standalone mathematical formulas.
3. Place opening and closing $$ on separate lines.
4. Never wrap formulas in ordinary square brackets.
5. Preserve LaTeX commands such as \\frac, \\sum,
   \\sqrt, \\text and mathematical symbols.
6. Always include summation limits, variables and
   exponents wherever they appear in the source.
7. Never output an incomplete formula.
8. Place long formulas outside Markdown tables.
9. Use a separate paragraph for each standalone formula.
10. Do not invent formulas that are not supported by
    the source content.

For MAE, when present in the source, preserve the
complete expression:

$$
MAE = \\frac{{1}}{{n}} \\sum_{{i=1}}^{{n}}
|y_i - \\hat{{y}}_i|
$$

For RMSE, when present in the source, preserve the
complete expression:

$$
RMSE = \\sqrt{{\\frac{{1}}{{n}} \\sum_{{i=1}}^{{n}}
(y_i - \\hat{{y}}_i)^2}}
$$

MARKDOWN TABLE RULES:

1. Use valid Markdown table syntax.
2. Never use HTML tags such as <br> or <br/>.
3. Do not use escaped HTML tags such as \\<br>.
4. Use simple text separated by semicolons or commas
   inside table cells.
5. Keep the number of columns consistent in every row.
6. Do not place long mathematical formulas inside tables.
7. Do not insert unnecessary line breaks inside table cells.
8. Use plain text with semicolons inside table cells.
   Never use <br>, <br/>, \<br> or any HTML line breaks,
   even when the source contains them.
9. Before returning the output, inspect every table
   and remove all HTML tags.

EXAMPLE RULES:

1. Preserve all examples explicitly given in the PDF.
2. Do not replace original examples.
3. Additional examples are optional and should be
   included only when they improve understanding.
4. Label every additional example as
   "Illustrative Example (Added for Clarity)".
5. Never present an AI-generated example as source content.
6. Do not invent facts, statistics or research findings.

OUTPUT QUALITY CHECK:

Before completing the notes, verify that:
- Important topics have not been omitted.
- Formulas are complete and correctly formatted.
- Markdown tables have consistent columns.
- No HTML line-break tags are present.
- Source examples and illustrative examples are
  clearly distinguished.
- Original page numbers are preserved.
- Clearly distinguish source information from
  additional illustrative examples.
- Do not claim all content is directly from the PDF
  if additional examples have been added.
  - Every important topic from the source is covered.
- No unsupported facts or statistics are introduced.
- Additional explanations are clearly distinguished
  from information taken directly from the PDF.
- No important definitions or technical terms are omitted.
- The notes remain faithful to the original document.

Generate detailed educational notes for this section.
"""

# ==========================================
# MAIN SMART NOTES FUNCTION
# ==========================================


import re

def clean_smart_notes(notes):

    # Replace normal and escaped HTML line breaks
    notes = re.sub(
        r"\\?<br\s*/?>",
        "; ",
        notes,
        flags=re.IGNORECASE
    )

    # Remove repeated semicolons
    notes = re.sub(r";\s*;", ";", notes)

    # Remove trailing semicolons before table cell endings
    notes = re.sub(r";\s*\|", " |", notes)

    return notes


def generate_table_of_contents(notes):

    toc_lines = ["## Table of Contents", ""]

    for line in notes.splitlines():

        if not line.startswith("#"):
            continue

        heading_level = len(line) - len(line.lstrip("#"))
        heading_text = line.lstrip("#").strip()

        # Skip the main document title and existing TOC
        if heading_text.lower() in [
            "complete smart study notes",
            "smart study notes",
            "table of contents"
        ]:
            continue

        # Include only H2 and H3 headings
        if heading_level == 2:
            toc_lines.append(f"- **{heading_text}**")

        elif heading_level == 3:
            toc_lines.append(f"  - {heading_text}")

    return "\n".join(toc_lines)


def remove_existing_table_of_contents(notes):

    lines = notes.splitlines()
    cleaned_lines = []

    skip_toc = False
    toc_heading_level = None

    for line in lines:

        stripped = line.strip()

        # Detect AI-generated Table of Contents
        if stripped.lower() in [
            "# table of contents",
            "## table of contents"
        ]:
            skip_toc = True
            toc_heading_level = len(stripped) - len(stripped.lstrip("#"))
            continue

        if skip_toc:

            # Stop when the next main section heading appears
            if stripped.startswith("#"):
                heading_level = len(stripped) - len(stripped.lstrip("#"))

                if heading_level <= toc_heading_level:
                    skip_toc = False
                else:
                    continue
            else:
                continue

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def generate_smart_notes(document_chunks):

    if not document_chunks:
        raise ValueError("No document content available.")

    if groq_client is None and gemini_client is None:
        raise AIProviderError(
            "No AI provider is configured."
        )

    logger.info("========== SMART NOTES STARTED ==========")

    # STEP 1: CREATE BATCHES
    batches = prepare_notes_batches(document_chunks)

    logger.info(
        "Total Smart Notes batches: %s",
        len(batches)
    )

    # STEP 2: GENERATE NOTES FOR EACH BATCH
    batch_notes = []

    for index, batch in enumerate(batches, start=1):

        logger.info(
            "Processing batch %s of %s.",
            index,
            len(batches)
        )

        notes = generate_batch_notes(batch, index)

        if not notes or not notes.strip():
            raise AIProviderError(
                f"Empty notes generated for batch {index}."
            )

        batch_notes.append(notes.strip())

    # STEP 3: CLEAN BATCH TITLES
    cleaned_batch_notes = []

    for notes in batch_notes:

        lines = notes.splitlines()
        cleaned_lines = []

        for line in lines:

            heading = line.strip().lower()

            if heading in [
                "# complete smart study notes",
                "# smart study notes",
            ]:
                continue

            if (
                line.startswith("# ")
                and heading.endswith("study notes")
            ):
                continue

            cleaned_lines.append(line)

        cleaned_text = "\n".join(cleaned_lines).strip()

        if cleaned_text:
            cleaned_batch_notes.append(cleaned_text)

    # STEP 4: COMBINE ALL NOTES
    if not cleaned_batch_notes:
        raise AIProviderError(
            "All batch notes became empty after cleanup."
        )

    # STEP 4: COMBINE ALL NOTES
    combined_notes = "\n\n---\n\n".join(cleaned_batch_notes)
    # Remove AI-generated duplicate Table of Contents
    combined_notes = remove_existing_table_of_contents(combined_notes)

# STEP 5: GENERATE TABLE OF CONTENTS
    table_of_contents = generate_table_of_contents(combined_notes)

# STEP 6: BUILD FINAL NOTES
    final_notes = (
    "# Complete Smart Study Notes\n\n"
    + table_of_contents
    + "\n\n---\n\n"
    + combined_notes
)

# STEP 7: CLEAN UNWANTED HTML FORMATTING
    final_notes = clean_smart_notes(final_notes)


    logger.info(
        "Smart Notes completed. Total batches: %s, output length: %s",
        len(batches),
        len(final_notes)
    )

    return final_notes


import pymupdf
import re
import pytesseract
import cv2
import numpy as np

from PIL import Image, ImageOps
from io import BytesIO
from pytesseract import Output


# ==========================================
# TESSERACT CONFIGURATION
# ==========================================
import os

tesseract_cmd = os.getenv("TESSERACT_CMD")

if tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
elif os.name == "nt":
    pytesseract.pytesseract.tesseract_cmd = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )

# ==========================================
# TEXT CLEANING
# ==========================================

def clean_text(text):

    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n+', '\n', text)

    return text.strip()


# ==========================================
# IMAGE PREPROCESSING
# ==========================================

def preprocess_image(image):

    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)

    new_size = (
        int(image.width * 1.5),
        int(image.height * 1.5)
    )

    image = image.resize(
        new_size,
        Image.Resampling.LANCZOS
    )

    return image


# ==========================================
# MERGE NEARBY LINE POSITIONS
# ==========================================

def merge_positions(positions, tolerance=8):

    if not positions:
        return []

    positions = sorted(positions)

    groups = [[positions[0]]]

    for position in positions[1:]:

        if position - groups[-1][-1] <= tolerance:

            groups[-1].append(position)

        else:

            groups.append([position])

    return [
        int(sum(group) / len(group))
        for group in groups
    ]


# ==========================================
# DETECT HORIZONTAL AND VERTICAL LINES
# ==========================================

def detect_table_lines(image):

    gray = np.array(image.convert("L"))

    height, width = gray.shape

    # Convert dark borders into white foreground
    binary = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        10
    )

    # Detect horizontal lines
    horizontal_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (max(20, width // 30), 1)
    )

    horizontal_lines = cv2.morphologyEx(
        binary,
        cv2.MORPH_OPEN,
        horizontal_kernel,
        iterations=1
    )

    # Detect vertical lines
    vertical_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (1, max(20, height // 30))
    )

    vertical_lines = cv2.morphologyEx(
        binary,
        cv2.MORPH_OPEN,
        vertical_kernel,
        iterations=1
    )

    # Combine both types of lines
    table_mask = cv2.add(
        horizontal_lines,
        vertical_lines
    )

    # Join nearby intersections
    join_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (3, 3)
    )

    table_mask = cv2.dilate(
        table_mask,
        join_kernel,
        iterations=1
    )

    return (
        horizontal_lines,
        vertical_lines,
        table_mask
    )


# ==========================================
# FIND TABLE REGIONS
# ==========================================

def find_table_regions(
    image,
    horizontal_lines,
    vertical_lines,
    table_mask
):

    height, width = table_mask.shape

    contours, _ = cv2.findContours(
        table_mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    tables = []

    for contour in contours:

        x, y, w, h = cv2.boundingRect(contour)

        # Ignore small shapes and ordinary text
        if w < width * 0.25:
            continue

        if h < height * 0.025:
            continue

        if w * h < width * height * 0.002:
            continue

        # Extract horizontal and vertical line regions
        horizontal_crop = horizontal_lines[
            y:y + h,
            x:x + w
        ]

        vertical_crop = vertical_lines[
            y:y + h,
            x:x + w
        ]

        # Count horizontal line pixels
        horizontal_projection = np.sum(
            horizontal_crop > 0,
            axis=1
        )

        # Count vertical line pixels
        vertical_projection = np.sum(
            vertical_crop > 0,
            axis=0
        )

        horizontal_positions = np.where(
            horizontal_projection > w * 0.45
        )[0]

        vertical_positions = np.where(
            vertical_projection > h * 0.45
        )[0]

        y_lines = merge_positions(
            horizontal_positions.tolist()
        )

        x_lines = merge_positions(
            vertical_positions.tolist()
        )

        # A valid grid should have multiple rows and columns
        if len(y_lines) < 3:
            continue

        if len(x_lines) < 3:
            continue

        # Convert local coordinates into page coordinates
        y_lines = [
            y + position
            for position in y_lines
        ]

        x_lines = [
            x + position
            for position in x_lines
        ]

        tables.append({
            "bbox": (x, y, w, h),
            "x_lines": x_lines,
            "y_lines": y_lines
        })

    # Sort tables from top to bottom
    tables.sort(
        key=lambda table: table["bbox"][1]
    )

    return tables


# ==========================================
# OCR INDIVIDUAL TABLE CELLS
# ==========================================

def extract_cell_text(image):

    # Add a little white padding around each cell
    image = ImageOps.expand(
        image,
        border=5,
        fill="white"
    )

    # OCR a single cell
    text = pytesseract.image_to_string(
        image,
        lang="eng",
        config="--oem 3 --psm 6"
    )

    text = clean_text(text)

    # Escape Markdown table separators
    text = text.replace("|", "/")

    return text


# ==========================================
# RECONSTRUCT TABLE FROM CELLS
# ==========================================

def extract_table_from_image(image, table):

    x_lines = table["x_lines"]
    y_lines = table["y_lines"]

    rows = []

    for row_index in range(
        len(y_lines) - 1
    ):

        row = []

        for column_index in range(
            len(x_lines) - 1
        ):

            x1 = x_lines[column_index]
            x2 = x_lines[column_index + 1]

            y1 = y_lines[row_index]
            y2 = y_lines[row_index + 1]

            # Ignore invalid or tiny cells
            if x2 - x1 < 8 or y2 - y1 < 8:

                row.append("")

                continue

            # Crop inside the table borders
            padding = 4

            cell = image.crop((
                x1 + padding,
                y1 + padding,
                x2 - padding,
                y2 - padding
            ))

            cell_text = extract_cell_text(cell)

            row.append(cell_text)

        rows.append(row)

    # Remove completely empty rows
    rows = [
        row for row in rows
        if any(cell.strip() for cell in row)
    ]

    if not rows:
        return ""

    # Normalize number of columns
    column_count = max(
        len(row)
        for row in rows
    )

    for row in rows:

        while len(row) < column_count:

            row.append("")

    # Convert to Markdown table
    markdown_rows = []

    for row in rows:

        markdown_rows.append(
            "| " + " | ".join(row) + " |"
        )

    # Add Markdown header separator
    separator = (
        "| " +
        " | ".join(["---"] * column_count) +
        " |"
    )

    markdown_rows.insert(
        1,
        separator
    )

    return "\n".join(markdown_rows)


# ==========================================
# OCR NORMAL PAGE CONTENT
# ==========================================

def get_ocr_words(image, psm_mode):

    data = pytesseract.image_to_data(
        image,
        lang="eng",
        config=f"--oem 3 --psm {psm_mode}",
        output_type=Output.DICT
    )

    words = []

    for i in range(len(data["text"])):

        word = data["text"][i].strip()

        try:

            confidence = float(
                data["conf"][i]
            )

        except (ValueError, TypeError):

            continue

        if not word or confidence < 0:
            continue

        left = data["left"][i]
        top = data["top"][i]
        width = data["width"][i]
        height = data["height"][i]

        words.append({
            "word": word,
            "left": left,
            "right": left + width,
            "top": top,
            "center_y": top + height / 2,
            "height": height,
            "confidence": confidence
        })

    return words


# ==========================================
# SELECT BEST OCR RESULT
# ==========================================

def select_best_ocr_result(image):

    words_psm6 = get_ocr_words(
        image,
        6
    )

    words_psm11 = get_ocr_words(
        image,
        11
    )

    def calculate_score(words):

        if not words:
            return 0

        average_confidence = sum(
            word["confidence"]
            for word in words
        ) / len(words)

        return len(words) * average_confidence

    score6 = calculate_score(words_psm6)
    score11 = calculate_score(words_psm11)

    print(
        f"PSM 6: {len(words_psm6)} words, "
        f"score {score6:.2f}"
    )

    print(
        f"PSM 11: {len(words_psm11)} words, "
        f"score {score11:.2f}"
    )

    if score11 > score6:

        print("Using OCR layout mode 11.")

        return words_psm11

    print("Using OCR layout mode 6.")

    return words_psm6


# ==========================================
# GROUP WORDS INTO ROWS
# ==========================================

def group_words_into_rows(words):

    if not words:
        return []

    heights = sorted(
        word["height"]
        for word in words
        if word["height"] > 0
    )

    median_height = (
        heights[len(heights) // 2]
        if heights else 15
    )

    tolerance = max(
        8,
        median_height * 0.55
    )

    sorted_words = sorted(
        words,
        key=lambda word: (
            word["center_y"],
            word["left"]
        )
    )

    rows = []

    for word in sorted_words:

        matched_row = None

        for row in rows:

            row_center = sum(
                item["center_y"]
                for item in row
            ) / len(row)

            if abs(
                word["center_y"] - row_center
            ) <= tolerance:

                matched_row = row
                break

        if matched_row is None:

            rows.append([word])

        else:

            matched_row.append(word)

    for row in rows:

        row.sort(
            key=lambda word: word["left"]
        )

    rows.sort(
        key=lambda row: min(
            word["top"]
            for word in row
        )
    )

    return rows


# ==========================================
# FORMAT NORMAL OCR ROWS
# ==========================================

def format_ocr_rows(rows):

    extracted_lines = []

    for row in rows:

        if not row:
            continue

        heights = [
            word["height"]
            for word in row
            if word["height"] > 0
        ]

        average_height = (
            sum(heights) / len(heights)
            if heights else 15
        )

        column_gap = max(
            25,
            average_height * 1.4
        )

        line_text = ""

        previous_right = None

        for word in row:

            if previous_right is None:

                line_text = word["word"]

            else:

                gap = (
                    word["left"] - previous_right
                )

                if gap > column_gap:

                    line_text += (
                        " | " + word["word"]
                    )

                else:

                    line_text += (
                        " " + word["word"]
                    )

            previous_right = word["right"]

        extracted_lines.append(line_text)

    return "\n".join(extracted_lines)


# ==========================================
# TABLE-AWARE OCR
# ==========================================

def extract_text_with_ocr(image):

    print("Preprocessing scanned page...")

    image = preprocess_image(image)

    # STEP 1: Detect table borders
    print("Detecting table borders...")

    horizontal, vertical, table_mask = (
        detect_table_lines(image)
    )

    # STEP 2: Find table regions
    tables = find_table_regions(
        image,
        horizontal,
        vertical,
        table_mask
    )

    print(
        f"Detected tables: {len(tables)}"
    )

    # STEP 3: Remove table areas from normal OCR
    page_array = np.array(image).copy()

    for table in tables:

        x, y, w, h = table["bbox"]

        page_array[
            y:y + h,
            x:x + w
        ] = 255

    page_without_tables = Image.fromarray(
        page_array
    )

    # STEP 4: Extract normal page content
    words = select_best_ocr_result(
        page_without_tables
    )

    rows = group_words_into_rows(words)

    normal_text = format_ocr_rows(rows)

    # STEP 5: Extract individual table cells
    table_texts = []

    for index, table in enumerate(tables):

        print(
            f"Extracting table {index + 1}..."
        )

        table_text = extract_table_from_image(
            image,
            table
        )

        if table_text:

            table_texts.append(
                table_text
            )

    # STEP 6: Combine normal text and tables
    result_parts = []

    if normal_text.strip():

        result_parts.append(
            normal_text.strip()
        )

    if table_texts:

        result_parts.append(
            "\n\n".join(table_texts)
        )

    return clean_text(
        "\n\n".join(result_parts)
    )


# ==========================================
# EXTRACT TEXT FROM PDF
# ==========================================

def extract_text_from_pdf(file_path):

    document = pymupdf.open(file_path)

    extracted_pages = []

    try:

        for page_number, page in enumerate(document):

            # STEP 1: Normal PDF text extraction
            text = page.get_text()

            text = clean_text(text)

            # STEP 2: OCR fallback for scanned pages
            if not text:

                print(
                    f"Running improved OCR on page "
                    f"{page_number + 1}"
                )

                pix = page.get_pixmap(
                    dpi=400,
                    alpha=False
                )

                image_bytes = pix.tobytes("png")

                image = Image.open(
                    BytesIO(image_bytes)
                )

                text = extract_text_with_ocr(
                    image
                )

            # STEP 3: Store extracted content
            if text:

                extracted_pages.append({
                    "page": page_number + 1,
                    "text": text
                })

    finally:

        document.close()

    return extracted_pages

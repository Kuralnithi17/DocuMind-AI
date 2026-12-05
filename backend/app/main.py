from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Form,
    Depends
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from app.exceptions import AIProviderError
from app.auth import get_current_user
from app.auth_routes import router as auth_router
from app.smart_notes_generator import generate_smart_notes
from app.quiz_generator import generate_quiz

from app.vector_store import get_store_paths
from app.document_processor import extract_text_from_pdf
from app.rag_pipeline import run_rag_pipeline
from app.summary_generator import generate_document_summary

from database.database import (
    create_tables,
    create_conversation,
    get_user_conversation,
    get_user_conversations,
    update_conversation_title,
    delete_conversation,
    detach_document_from_conversations,
    get_conversations_using_document,
    save_chat,
    get_chat_history,
    get_connection,
    save_document,
    get_user_documents,
    get_user_document,
    delete_user_document
)

import os
import shutil
import json

from datetime import datetime


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="DocuMindAI - Intelligent Document Q&A System",
    description="Ask questions about one or multiple documents using RAG",
    version="3.0.0"
)

app.include_router(auth_router)

create_tables()


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://docu-mind-ai-self.vercel.app",
        "https://docu-mind-ai-git-main-kuralnithi17.vercel.app",
        "https://docu-mind-gzi8xh29n-kuralnithi17.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# DIRECTORY CONFIGURATION
# --------------------------------------------------

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

DATA_DIR = os.path.join(
    BASE_DIR,
    "data",
    "users"
)

os.makedirs(DATA_DIR, exist_ok=True)


# --------------------------------------------------
# USER DOCUMENT DIRECTORY
# --------------------------------------------------

def get_user_document_dir(user_id):

    user_dir = os.path.join(
        DATA_DIR,
        str(user_id)
    )

    document_dir = os.path.join(
        user_dir,
        "documents"
    )

    os.makedirs(document_dir, exist_ok=True)

    return document_dir


# --------------------------------------------------
# SAFE FILENAME
# --------------------------------------------------

def get_safe_filename(filename):

    if not filename:
        return ""

    return os.path.basename(
        filename.replace("\\", "/")
    )


# --------------------------------------------------
# VERIFY DOCUMENT OWNERSHIP
# --------------------------------------------------

def verify_user_document(user_id, filename):

    safe_filename = get_safe_filename(filename)

    if (
        not safe_filename
        or safe_filename != filename
        or not safe_filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF filename."
        )

    document = get_user_document(
        user_id,
        safe_filename
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail=f"Document not found: {safe_filename}"
        )

    file_path = os.path.join(
        get_user_document_dir(user_id),
        safe_filename
    )

    if not os.path.isfile(file_path):
        raise HTTPException(
            status_code=404,
            detail=f"PDF file not found: {safe_filename}"
        )

    return file_path


# --------------------------------------------------
# PARSE DOCUMENT SELECTION
# --------------------------------------------------

def parse_filenames(filenames):

    try:
        selected_filenames = json.loads(filenames)

    except (json.JSONDecodeError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid document selection."
        )

    if (
        not isinstance(selected_filenames, list)
        or not selected_filenames
    ):
        raise HTTPException(
            status_code=400,
            detail="Select at least one document."
        )

    if not all(
        isinstance(name, str) for name in selected_filenames
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid document filename."
        )

    selected_filenames = list(
        dict.fromkeys(selected_filenames)
    )

    if len(selected_filenames) > 10:
        raise HTTPException(
            status_code=400,
            detail="You can select a maximum of 10 documents."
        )

    return selected_filenames


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "DocuMindAI Backend Running",
        "version": "3.0.0"
    }


# --------------------------------------------------
# UPLOAD PDF
# --------------------------------------------------

@app.post("/upload-pdf")
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    if (
        not file.filename
        or not file.filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    filename = get_safe_filename(file.filename)

    if filename in ("", ".", ".."):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    document_dir = get_user_document_dir(user_id)

    file_path = os.path.join(
        document_dir,
        filename
    )

    temp_path = file_path + ".tmp"

    existing_document = get_user_document(
        user_id,
        filename
    )

    document_exists = os.path.isfile(file_path)

    old_index_path = None
    old_chunks_path = None

    try:

        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        extracted_pages = extract_text_from_pdf(temp_path)

# Allow valid PDFs even if they contain no readable text.
# Summary generation will handle empty documents separately.
        total_pages = 0

        if extracted_pages:
              total_pages = len(extracted_pages)
        else:
            import pymupdf

            try:
                with pymupdf.open(temp_path) as pdf:
                    total_pages = len(pdf)
            except Exception:
                raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted PDF file."
        )

        if document_exists:

            old_index_path, old_chunks_path = get_store_paths(
                file_path,
                user_id
            )

        os.replace(temp_path, file_path)

        save_document(
            user_id,
            filename,
            file_path,
            total_pages
        )

        if existing_document:

            # Existing conversations remain independent.
            # Their old answers remain historical records.
            # Remove their document associations so the
            # replaced document must be selected again.
            detach_document_from_conversations(
                user_id,
                filename
            )

            connection = get_connection()

            try:
                cursor = connection.cursor()

                cursor.execute("""
                    DELETE FROM chat_history
                    WHERE user_id = ?
                    AND conversation_id IS NULL
                    AND filename = ?
                """, (user_id, filename))

                connection.commit()

            finally:
                connection.close()

        if old_index_path and os.path.exists(old_index_path):
            os.remove(old_index_path)

        if old_chunks_path and os.path.exists(old_chunks_path):
            os.remove(old_chunks_path)

        return {
            "filename": filename,
            "total_pages": total_pages,
            "replaced_existing": document_exists,
            "message": (
                "PDF replaced successfully"
                if document_exists
                else "PDF uploaded successfully"
            )
        }

    except HTTPException:
        raise

    except Exception as error:

        print("PDF upload error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to upload PDF."
        )

    finally:

        if os.path.exists(temp_path):
            os.remove(temp_path)

        await file.close()

# --------------------------------------------------
# GENERATE PDF SUMMARY
# --------------------------------------------------

@app.post("/documents/{filename}/summary")
def generate_pdf_summary(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:
        # Verify document ownership
        file_path = verify_user_document(
            user_id,
            filename
        )

        # Extract PDF text page by page
        extracted_pages = extract_text_from_pdf(file_path)

        if not extracted_pages:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this PDF."
            )

        # Generate AI summary
        summary = generate_document_summary(
            extracted_pages
        )

        return {
            "filename": filename,
            "total_pages": len(extracted_pages),
            "summary": summary,
            "message": "Document summary generated successfully."
        }

    except HTTPException:
        raise

    except Exception as error:

        print("PDF summary error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to generate PDF summary."
        )


# --------------------------------------------------
# GENERATE SMART NOTES
# --------------------------------------------------

@app.post("/documents/{filename}/notes")
def generate_pdf_smart_notes(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        # --------------------------------------
        # VERIFY DOCUMENT OWNERSHIP
        # --------------------------------------

        file_path = verify_user_document(
            user_id,
            filename
        )

        # --------------------------------------
        # EXTRACT COMPLETE PDF CONTENT
        # --------------------------------------

        extracted_pages = extract_text_from_pdf(
            file_path
        )

        if not extracted_pages:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this PDF."
            )

        # --------------------------------------
        # PREPARE PAGE-WISE CONTENT
        # --------------------------------------

        document_chunks = []

        for page_number, page_content in enumerate(
            extracted_pages,
            start=1
        ):

            if isinstance(page_content, dict):

                page_text = (
                    page_content.get("text")
                    or page_content.get("content")
                    or ""
                )

                actual_page = (
                    page_content.get("page")
                    or page_content.get("page_number")
                    or page_number
                )

            else:

                page_text = str(page_content)
                actual_page = page_number

            if not page_text.strip():
                continue

            document_chunks.append({
                "filename": filename,
                "page": actual_page,
                "text": page_text
            })

        if not document_chunks:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this PDF."
            )

        # --------------------------------------
        # GENERATE SMART NOTES
        # --------------------------------------

        notes = generate_smart_notes(
            document_chunks
        )

        if not notes or not notes.strip():
            raise RuntimeError(
                "Smart Notes generator returned an empty response."
            )

        return {
            "filename": filename,
            "total_pages": len(extracted_pages),
            "notes": notes,
            "message": "Smart Notes generated successfully."
        }

    except AIProviderError as error:

        print("Smart Notes AI provider error:", str(error))

        raise HTTPException(
            status_code=503,
            detail="AI service is temporarily unavailable. Please try again later."
        )

    except HTTPException:
        raise

    except Exception as error:

        print("Smart Notes generation error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to generate Smart Notes."
        )



# --------------------------------------------------
# GENERATE AI QUIZ
# --------------------------------------------------

@app.post("/documents/{filename}/quiz")
def generate_pdf_quiz(
    filename: str,
    difficulty: str = "Medium",
    num_questions: int = 10,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        # --------------------------------------
        # VERIFY DOCUMENT OWNERSHIP
        # --------------------------------------

        file_path = verify_user_document(
            user_id,
            filename
        )

        # --------------------------------------
        # EXTRACT PDF CONTENT
        # --------------------------------------

        extracted_pages = extract_text_from_pdf(
            file_path
        )

        if not extracted_pages:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this PDF."
            )

        # --------------------------------------
        # PREPARE PAGE-WISE DOCUMENT CHUNKS
        # --------------------------------------

        document_chunks = []

        for page_number, page_content in enumerate(
            extracted_pages,
            start=1
        ):

            if isinstance(page_content, dict):

                page_text = (
                    page_content.get("text")
                    or page_content.get("content")
                    or ""
                )

                actual_page = (
                    page_content.get("page")
                    or page_content.get("page_number")
                    or page_number
                )

            else:

                page_text = str(page_content)
                actual_page = page_number

            if not page_text.strip():
                continue

            document_chunks.append({
                "filename": filename,
                "page": actual_page,
                "text": page_text
            })

        if not document_chunks:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this PDF."
            )

        # --------------------------------------
        # GENERATE QUIZ USING OPENROUTER
        # --------------------------------------

        quiz = generate_quiz(
            document_chunks,
            difficulty=difficulty,
            num_questions=num_questions
        )

        return {
            "filename": filename,
            "difficulty": difficulty,
            "total_pages": len(extracted_pages),
            "quiz": quiz,
            "message": "Quiz generated successfully."
        }

    except AIProviderError as error:

        print("Quiz AI provider error:", str(error))

        raise HTTPException(
            status_code=503,
            detail="Quiz AI service is temporarily unavailable. Please try again later."
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception as error:

        print("Quiz generation error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to generate quiz."
        )
  
# --------------------------------------------------
# GET ALL DOCUMENTS
# --------------------------------------------------

@app.get("/documents")
def get_all_documents(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        records = get_user_documents(user_id)

        documents = []

        for document in records:

            file_path = os.path.join(
                get_user_document_dir(user_id),
                document["filename"]
            )

            if not os.path.isfile(file_path):
                continue

            documents.append({
                "filename": document["filename"],
                "total_pages": document["total_pages"],
                "uploadedAt": datetime.fromtimestamp(
                    os.path.getmtime(file_path)
                ).strftime("%d/%m/%Y")
            })

        return {
            "total_documents": len(documents),
            "documents": documents
        }

    except Exception as error:

        print("Document retrieval error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve documents."
        )


# --------------------------------------------------
# CREATE NEW CONVERSATION
# --------------------------------------------------

@app.post("/conversations")
def create_new_conversation(
    filenames: str = Form(...),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    selected_filenames = parse_filenames(filenames)

    for filename in selected_filenames:
        verify_user_document(user_id, filename)

    try:

        conversation_id = create_conversation(
            user_id,
            title="New Chat",
            filenames=selected_filenames
        )

        return {
            "conversation_id": conversation_id,
            "title": "New Chat",
            "filenames": selected_filenames,
            "message": "New conversation created successfully."
        }

    except Exception as error:

        print("Conversation creation error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to create conversation."
        )


# --------------------------------------------------
# GET ALL CONVERSATIONS
# --------------------------------------------------

@app.get("/conversations")
def list_conversations(
    search: str = "",
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        conversations = get_user_conversations(
            user_id,
            search
        )

        return {
            "total_conversations": len(conversations),
            "conversations": conversations
        }

    except Exception as error:

        print("Conversation retrieval error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve conversations."
        )
# --------------------------------------------------
# GET CONVERSATIONS FOR ONE DOCUMENT
# --------------------------------------------------

@app.get("/documents/{filename}/conversations")
def get_document_conversations(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    safe_filename = get_safe_filename(filename)

    if (
        safe_filename != filename
        or not safe_filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF filename."
        )

    if not get_user_document(user_id, safe_filename):
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    try:

        conversations = get_conversations_using_document(
            user_id,
            safe_filename
        )

        return {
            "filename": safe_filename,
            "total_conversations": len(conversations),
            "conversations": conversations
        }

    except Exception as error:

        print("Document conversations error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve document conversations."
        )



# --------------------------------------------------
# GET ONE CONVERSATION
# --------------------------------------------------

@app.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    conversation = get_user_conversation(
        user_id,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return conversation




# --------------------------------------------------
# ASK QUESTION
# --------------------------------------------------

@app.post("/ask")
def ask_question(
    filenames: str = Form(...),
    question: str = Form(...),
    conversation_id: int = Form(...),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    if not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    # Verify conversation ownership
    conversation = get_user_conversation(
        user_id,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    # Validate selected documents
    selected_filenames = parse_filenames(filenames)

    conversation_filenames = conversation.get(
        "documents", []
    )

    if set(selected_filenames) != set(conversation_filenames):
        raise HTTPException(
            status_code=400,
            detail="Selected documents do not match this conversation."
        )

    # Verify document ownership and paths
    document_paths = []

    for filename in selected_filenames:

        file_path = verify_user_document(
            user_id,
            filename
        )

        document_paths.append(file_path)

    try:

        # --------------------------------------
        # RETRIEVE PREVIOUS CONVERSATION HISTORY
        # --------------------------------------

        chat_history = get_chat_history(
            user_id=user_id,
            conversation_id=conversation_id
        )

        print(
            f"Retrieved {len(chat_history)} previous messages."
        )

        # --------------------------------------
        # RUN RAG PIPELINE WITH CHAT HISTORY
        # --------------------------------------

        result = run_rag_pipeline(
            document_paths,
            question.strip(),
            user_id,
            chat_history=chat_history
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Invalid RAG pipeline response."
            )

        answer = result.get("answer", "")
        sources = result.get("sources", [])

        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError(
                "The RAG pipeline returned an empty answer."
            )

        # --------------------------------------
        # SAVE SUCCESSFULLY GENERATED ANSWER
        # --------------------------------------

        save_chat(
            filename=json.dumps(selected_filenames),
            question=question.strip(),
            answer=answer,
            sources=json.dumps(sources),
            user_id=user_id,
            conversation_id=conversation_id
        )

        # --------------------------------------
        # UPDATE CONVERSATION TITLE
        # --------------------------------------

        if conversation.get("title") == "New Chat":

            update_conversation_title(
                user_id,
                conversation_id,
                question.strip()[:60]
            )

        result["conversation_id"] = conversation_id
        result["filenames"] = selected_filenames

        return result

    except AIProviderError as error:

        print(
            "AI provider failure:",
            str(error)
        )

        raise HTTPException(
            status_code=503,
            detail="AI service is temporarily unavailable. Please try again later."
        )

    except HTTPException:
        raise

    except Exception as error:

        print(
            "Question processing error:",
            str(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process your question."
        )


# --------------------------------------------------
# GET CONVERSATION CHAT HISTORY
# --------------------------------------------------

@app.get("/chat-history/conversation/{conversation_id}")
def get_conversation_history(
    conversation_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    conversation = get_user_conversation(
        user_id,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    try:

        history = get_chat_history(
            user_id=user_id,
            conversation_id=conversation_id
        )

        for chat in history:

            try:
                chat["sources"] = json.loads(
                    chat["sources"] or "[]"
                )
            except (json.JSONDecodeError, TypeError):
                chat["sources"] = []

            try:
                chat["filenames"] = json.loads(
                    chat["filename"]
                )
            except (json.JSONDecodeError, TypeError):
                chat["filenames"] = [chat["filename"]]

        return {
            "conversation_id": conversation_id,
            "title": conversation["title"],
            "filenames": conversation.get("documents", []),
            "total_questions": len(history),
            "history": history
        }

    except Exception as error:

        print("Conversation history error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve conversation history."
        )


# --------------------------------------------------
# DELETE ONE CONVERSATION
# --------------------------------------------------

@app.delete("/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    conversation = get_user_conversation(
        user_id,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    try:

        delete_conversation(
            user_id,
            conversation_id
        )

        return {
            "conversation_id": conversation_id,
            "message": "Conversation deleted successfully."
        }

    except Exception as error:

        print("Conversation deletion error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to delete conversation."
        )


# --------------------------------------------------
# LEGACY DOCUMENT CHAT HISTORY
# --------------------------------------------------

@app.get("/chat-history/{filename}")
def chat_history(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    safe_filename = get_safe_filename(filename)

    if safe_filename != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    document = get_user_document(
        user_id,
        safe_filename
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    history = get_chat_history(
        safe_filename,
        user_id
    )

    history = [
        chat for chat in history
        if not chat.get("conversation_id")
    ]

    for chat in history:

        try:
            chat["sources"] = json.loads(
                chat["sources"] or "[]"
            )
        except (json.JSONDecodeError, TypeError):
            chat["sources"] = []

    return {
        "filename": safe_filename,
        "total_questions": len(history),
        "history": history
    }


# --------------------------------------------------
# DELETE LEGACY DOCUMENT CHAT HISTORY
# --------------------------------------------------

@app.delete("/chat-history/{filename}")
def delete_chat_history(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    safe_filename = get_safe_filename(filename)

    if safe_filename != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    if not get_user_document(user_id, safe_filename):
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM chat_history
            WHERE filename = ?
            AND user_id = ?
            AND conversation_id IS NULL
        """, (safe_filename, user_id))

        deleted_count = cursor.rowcount

        connection.commit()

        return {
            "filename": safe_filename,
            "deleted_records": deleted_count,
            "message": "Chat history cleared successfully."
        }

    except Exception as error:

        connection.rollback()

        print("Chat deletion error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to clear chat history."
        )

    finally:
        connection.close()


# --------------------------------------------------
# DELETE DOCUMENT
# --------------------------------------------------

@app.delete("/documents/{filename}")
def remove_document(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    safe_filename = get_safe_filename(filename)

    if (
        safe_filename != filename
        or not safe_filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF filename."
        )

    document = get_user_document(
        user_id,
        safe_filename
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    file_path = os.path.join(
        get_user_document_dir(user_id),
        safe_filename
    )

    index_path, chunks_path = get_store_paths(
        file_path,
        user_id
    )

    try:

        # Remove this PDF from all conversation associations.
        detach_document_from_conversations(
            user_id,
            safe_filename
        )

        # Remove legacy history for this document.
        connection = get_connection()

        try:

            cursor = connection.cursor()

            cursor.execute("""
                DELETE FROM chat_history
                WHERE user_id = ?
                AND conversation_id IS NULL
                AND filename = ?
            """, (user_id, safe_filename))

            connection.commit()

        finally:
            connection.close()

        delete_user_document(
            user_id,
            safe_filename
        )

        if os.path.exists(file_path):
            os.remove(file_path)

        if os.path.exists(index_path):
            os.remove(index_path)

        if os.path.exists(chunks_path):
            os.remove(chunks_path)

        return {
            "filename": safe_filename,
            "message": "Document deleted successfully."
        }

    except Exception as error:

        print("Document deletion error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to delete the document."
        )


# --------------------------------------------------
# PDF PREVIEW
# --------------------------------------------------

@app.get("/documents/{filename}/preview")
def preview_document(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    safe_filename = get_safe_filename(filename)

    if safe_filename != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    file_path = verify_user_document(
        current_user["id"],
        safe_filename
    )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'inline; filename="{safe_filename}"'
            )
        }
    )


# --------------------------------------------------
# PDF DOWNLOAD
# --------------------------------------------------

@app.get("/documents/{filename}/download")
def download_document(
    filename: str,
    current_user: dict = Depends(get_current_user)
):

    safe_filename = get_safe_filename(filename)

    if safe_filename != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    file_path = verify_user_document(
        current_user["id"],
        safe_filename
    )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{safe_filename}"'
            )
        }
    )

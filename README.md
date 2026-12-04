# DocuMind AI – Intelligent Document Question Answering System

An AI-powered document intelligence platform that allows users to upload PDF documents, ask questions, generate structured notes, and create interactive quizzes using Retrieval-Augmented Generation (RAG).

DocuMind AI transforms static PDF documents into interactive learning and knowledge resources.

## 🚀 Features

### 1. PDF Document Management
- Upload PDF documents.
- Preview and download uploaded documents.
- Delete documents securely.
- PDF file-size validation.
- Manage personal document collections.

### 2. AI-Powered Question Answering
- Ask natural-language questions about uploaded PDFs.
- Retrieve relevant information using semantic search.
- Generate context-aware answers using LLMs.
- Support questions across multiple documents.
- Display relevant source references.

### 3. Smart Notes Generator
- Automatically generate structured notes from PDFs.
- Organize content using headings and sections.
- Include definitions, examples, tables, and key concepts.
- Generate a table of contents.
- Download notes in Markdown and PDF formats.

### 4. AI Quiz Generator
- Generate quizzes from uploaded PDF content.
- Select difficulty levels: Easy, Medium, and Hard.
- Customize the number of questions.
- Interactive multiple-choice questions.
- Automatic answer evaluation and scoring.
- Display correct answers and explanations.

### 5. User Authentication
- User registration and login.
- Protected application access.
- User-specific document management.
- Isolated chat histories and documents.

### 6. Chat History
- Save previous conversations.
- Access earlier document-related questions.
- Manage conversation history.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI / LLM | Gemini, Groq, OpenRouter |
| Embeddings | Gemini Embedding API |
| Vector Search | FAISS |
| Reranking | 	FAISS Similarity Scoring |
| PDF Processing | PyMuPDF, Tesseract OCR |
| Authentication | JWT |
| API Communication | Axios |

## 🧠 System Architecture

```text
                 USER
                   |
                   v
          React Frontend (Vite)
                   |
                   v
             FastAPI Backend
                   |
          +--------+---------+
          |        |         |
          v        v         v
       SQLite   PDF       AI Services
       Database Processing Gemini / Groq
          |        |       OpenRouter
          |        v
          |   Text Extraction
          |        |
          |        v
          |   Text Chunking
          |        |
          |        v
          |   Embeddings
          |        |
          |        v
          |    FAISS Index
          |        |
          |        v
          |   Semantic Search
          |        |
          |        v
          |    Reranking
          |        |
          |        v
          |   Context + LLM
          |        |
          +--------+
                   |
                   v
             Final Response
```

## 🔍 RAG Workflow

DocuMind AI uses Retrieval-Augmented Generation to answer questions using information extracted from uploaded documents.

1. **Document Upload:** The user uploads a PDF.
2. **Text Extraction:** PyMuPDF extracts text from the PDF.
3. **Text Chunking:** Extracted text is divided into smaller overlapping chunks.
4. **Embedding Generation:** Gemini Embedding API converts text chunks into numerical embeddings.
5. **Vector Storage:** FAISS stores the embeddings for efficient similarity search.
6. **Semantic Retrieval:** Relevant chunks are retrieved based on the user's question.
7. **Relevance Ranking:** Retrieved chunks are ranked using FAISS similarity scores.
8. **Answer Generation:** The selected context is passed to an LLM to generate a contextual answer.

## 📁 Project Structure

```text
Document-RAG-QA/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── generator.py
│   │   ├── smart_notes_generator.py
│   │   └── quiz_generator.py
│   │
│   ├── .env
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── api.js
│   │
│   ├── package.json
│   └── ...
│
├── README.md
└── .gitignore
```

*This is a simplified structure. Update it if your actual project contains additional folders or files.*

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.11+
- Node.js and npm
- Git
- API keys for the AI providers configured in the backend

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd Document-RAG-QA
```

### 2. Backend Setup

```bash
cd backend

python -m venv venv

# Windows
venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file inside the backend directory.

Add the API keys using the exact variable names expected by your backend code:

```env
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
```

Never upload actual API keys, passwords, or secret credentials to GitHub.

### 4. Start the Backend

```bash
python -m uvicorn app.main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 5. Frontend Setup

Open a separate terminal:

```bash
cd frontend

npm install

npm run dev
```

Frontend URL:

```text
http://localhost:5173
```

## 🔗 API Overview

| Method | Endpoint | Description |
|---|---|---|
| POST | `/upload-pdf` | Upload a PDF |
| POST | `/ask` | Ask questions about documents |
| POST | `/documents/{filename}/notes` | Generate Smart Notes |
| POST | `/documents/{filename}/quiz` | Generate an AI quiz |
| DELETE | `/documents/{filename}` | Delete a document |

Additional authentication, chat-history, preview, and download endpoints are implemented in the backend.

## 🔐 Security

- JWT-based authentication.
- User-specific document access.
- Document ownership validation.
- File-type and file-size validation.
- API credentials stored in environment variables.


## 📸 Application Screenshots

### Login / Signup
![Login Page](screenshots/login.png)

### Dashboard
![Dashboard](screenshots/dashboard.png)

### My Documents
![My Documents](screenshots/documents.png)

### Chat with Documents
![Chat with Documents](screenshots/chat.png)

### Smart Notes Generator
![Smart Notes](screenshots/smart-notes.png)

### AI Quiz Generator
![AI Quiz Generator](screenshots/quiz.png)


## 🎯 Future Enhancements

- Support for additional document formats.
- Advanced document analytics.
- Improved multilingual question answering.
- Cloud-based document storage.
- More advanced retrieval and ranking strategies.
- Deployment with scalable backend infrastructure.

## 👩‍💻 Author

**Kuralnithi K.**

B.Tech – Information Technology

Areas of Interest: Machine Learning, Data Analytics, and Frontend Development.

---

## ⭐ Project Highlights

- Built a full-stack AI-powered document intelligence application.
- Implemented a RAG pipeline for context-aware document question answering.
- Integrated vector search using FAISS and semantic embeddings.
- Developed AI-powered Smart Notes and Quiz Generation features.
- Implemented authentication and user-specific document management.

**If you find this project interesting, consider giving the repository a star!**
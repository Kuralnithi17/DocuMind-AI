
import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
});

// ---------------- AUTHENTICATION ----------------

// Attach JWT token to authenticated requests
API.interceptors.request.use((config) => {
  const token = localStorage.getItem("documind_token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

// Register user
export const registerUser = async (name, email, password) => {
  const response = await API.post("/register", {
    name,
    email,
    password,
  });

  return response.data;
};

// Login user
export const loginUser = async (email, password) => {
  const response = await API.post("/login", {
    email,
    password,
  });

  localStorage.setItem("documind_token", response.data.access_token);
  localStorage.setItem("documind_user", JSON.stringify(response.data.user));

  return response.data;
};

// Get logged-in user
export const getCurrentUser = async () => {
  const response = await API.get("/me");
  return response.data;
};

// Logout user
export const logoutUser = () => {
  localStorage.removeItem("documind_token");
  localStorage.removeItem("documind_user");
  localStorage.removeItem("documind_selected_document");
};

// ---------------- DOCUMENT MANAGEMENT ----------------

// Upload PDF
export const uploadPDF = async (file) => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await API.post("/upload-pdf", formData);
  return response.data;
};

// Get all uploaded documents
export const getAllDocuments = async () => {
  const response = await API.get("/documents");
  return response.data;
};

// Delete document
export const deleteDocument = async (filename) => {
  const response = await API.delete(
    `/documents/${encodeURIComponent(filename)}`
  );

  return response.data;
};

// Preview PDF
export const getPDFPreviewURL = async (filename) => {
  const response = await API.get(
    `/documents/${encodeURIComponent(filename)}/preview`,
    { responseType: "blob" }
  );

  return URL.createObjectURL(response.data);
};

// Download PDF
export const downloadPDF = async (filename) => {
  const response = await API.get(
    `/documents/${encodeURIComponent(filename)}/download`,
    { responseType: "blob" }
  );

  const blobURL = URL.createObjectURL(response.data);
  const link = document.createElement("a");

  link.href = blobURL;
  link.download = filename;

  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  setTimeout(() => URL.revokeObjectURL(blobURL), 1000);
};

// ---------------- CONVERSATION MANAGEMENT ----------------

// Create a new independent conversation
export const createConversation = async (filenames) => {
  const formData = new FormData();

  formData.append("filenames", JSON.stringify(filenames));

  const response = await API.post("/conversations", formData);

  return response.data;
};

// Get all conversations
export const getConversations = async (search = "") => {
  const response = await API.get("/conversations", {
    params: { search }
  });

  return response.data;
};

// Get one conversation
export const getConversation = async (conversationId) => {
  const response = await API.get(
    `/conversations/${conversationId}`
  );

  return response.data;
};


// Get all conversations associated with one PDF
export const getDocumentConversations = async (filename) => {
  const response = await API.get(
    `/documents/${encodeURIComponent(filename)}/conversations`
  );

  return response.data;
};


// Get messages of one conversation
export const getConversationHistory = async (conversationId) => {
  const response = await API.get(
    `/chat-history/conversation/${conversationId}`
  );

  return response.data;
};

// Delete one conversation
export const deleteConversation = async (conversationId) => {
  const response = await API.delete(
    `/conversations/${conversationId}`
  );

  return response.data;
};

// ---------------- QUESTION ANSWERING ----------------

// Ask a question using one or multiple PDFs

export const askQuestion = async (filenames, question, conversationId) => {
  if (!Array.isArray(filenames) || filenames.length === 0) {
    throw new Error("Please select at least one PDF document.");
  }

  if (!question || !question.trim()) {
    throw new Error("Please enter a question.");
  }

  if (
    conversationId === null ||
    conversationId === undefined ||
    conversationId === ""
  ) {
    throw new Error("Conversation ID is missing. Please start a new chat.");
  }

  const formData = new FormData();

  formData.append("filenames", JSON.stringify(filenames));
  formData.append("question", question.trim());
  formData.append("conversation_id", String(conversationId));

  const response = await API.post("/ask", formData);

  return response.data;
};

// ---------------- LEGACY CHAT HISTORY ----------------

// Retained temporarily for compatibility
// with the existing App.jsx.

export const getChatHistory = async (filename) => {
  const response = await API.get(
    `/chat-history/${encodeURIComponent(filename)}`
  );

  return response.data;
};

export const deleteChatHistory = async (filename) => {
  const response = await API.delete(
    `/chat-history/${encodeURIComponent(filename)}`
  );

  return response.data;
};

export const generateDocumentSummary = async (filename) => {
  const response = await API.post(
    `/documents/${encodeURIComponent(filename)}/summary`
  );

  return response.data;
};


export const generateSmartNotes = async (filename) => {
  const response = await API.post(
    `/documents/${encodeURIComponent(filename)}/notes`
  );

  return response.data;
};

export const generateQuiz = async (
  filename,
  difficulty = "Medium",
  numQuestions = 10
) => {
  const response = await API.post(
    `/documents/${encodeURIComponent(filename)}/quiz`,
    null,
    {
      params: {
        difficulty,
        num_questions: numQuestions,
      },
    }
  );

  return response.data;
};

// ---------------- AI QUIZ GENERATOR ----------------

// Generate quiz from an uploaded PDF
export const generateDocumentQuiz = async (
  filename,
  difficulty = "Medium",
  numQuestions = 10
) => {
  const response = await API.post(
    `/documents/${encodeURIComponent(filename)}/quiz`,
    null,
    {
      params: {
        difficulty,
        num_questions: numQuestions,
      },
    }
  );

  return response.data;
};


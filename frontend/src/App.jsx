import { useState, useRef, useEffect, useMemo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/TextLayer.css";
import jsPDF from "jspdf";
import html2canvas from "html2canvas";

import {
  BrainCircuit, Plus, MessageSquare, Files, Settings, Search,
  Upload, FileText, Sparkles, Send, Trash2, Eye, Download,
  X, Menu, PanelLeftClose, LoaderCircle, CheckCircle,
  AlertCircle, User, Paperclip, LayoutDashboard, LogOut,
  Lock, Mail, UserRound, EyeOff
} from "lucide-react";

import {
  uploadPDF,
  askQuestion,
  deleteDocument,
  getPDFPreviewURL,
  downloadPDF,
  getAllDocuments,
  registerUser,
  loginUser,
  getCurrentUser,
  logoutUser,
  createConversation,
  getConversations,
  getDocumentConversations,
  getConversation,
  getConversationHistory,
  deleteConversation,
  generateDocumentSummary,
  generateSmartNotes,
  generateQuiz
} from "./api";

import "./App.css";
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url
).toString();

function App() {
  const [activePage, setActivePage] = useState("Chat");

  // ================= AUTHENTICATION =================

  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authMode, setAuthMode] = useState("login");

  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authConfirmPassword, setAuthConfirmPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [authError, setAuthError] = useState("");
  const [authSuccess, setAuthSuccess] = useState("");
  const [authSubmitting, setAuthSubmitting] = useState(false);

  const [documentSummary, setDocumentSummary] = useState("");
const [summaryLoading, setSummaryLoading] = useState(false);
const [summaryFilename, setSummaryFilename] = useState("");
const [summaryError, setSummaryError] = useState("");
// Smart Notes states
const [smartNotes, setSmartNotes] = useState("");
const [notesLoading, setNotesLoading] = useState(false);
const [notesFilename, setNotesFilename] = useState("");
const [notesError, setNotesError] = useState("");
const [showNotesModal, setShowNotesModal] = useState(false);


const [quizData, setQuizData] = useState(null);
const [quizDifficulty, setQuizDifficulty] = useState("Medium");
const [quizQuestionCount, setQuizQuestionCount] = useState(10);
const [quizCurrentIndex, setQuizCurrentIndex] = useState(0);
const [quizAnswers, setQuizAnswers] = useState({});
const [quizSubmitted, setQuizSubmitted] = useState(false);
const [showSubmitConfirmation, setShowSubmitConfirmation] = useState(false);
const [quizLoading, setQuizLoading] = useState(false);
const [quizError, setQuizError] = useState("");
const [quizFilename, setQuizFilename] = useState("");
const [showQuizModal, setShowQuizModal] = useState(false);

  // ================= APPLICATION STATES =================

  const [documents, setDocuments] = useState([]);

  // Restore selected documents when the application starts.
  const [selectedDocuments, setSelectedDocuments] = useState(() => {
    try {
      const saved = localStorage.getItem(
        "documind_selected_documents"
      );

      if (saved) {
        const parsed = JSON.parse(saved);
        return Array.isArray(parsed) ? parsed : [];
      }

      const oldSelection = localStorage.getItem(
        "documind_selected_document"
      );

      return oldSelection ? [oldSelection] : [];
    } catch {
      return [];
    }
  });

  const [selectedDocument, setSelectedDocument] = useState("");

  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadError, setUploadError] = useState("");
  // Automatically clear upload success message
useEffect(() => {
  if (!uploadMessage) return;

  const timer = setTimeout(() => {
    setUploadMessage("");
  }, 3000);

  return () => clearTimeout(timer);
}, [uploadMessage]);
  const [deletingDocument, setDeletingDocument] = useState("");
  const [documentError, setDocumentError] = useState("");
  const [loadingDocuments, setLoadingDocuments] = useState(true);

  // PDF preview
  const [previewDocument, setPreviewDocument] = useState("");
  const [previewURL, setPreviewURL] = useState("");
  const [previewError, setPreviewError] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewPage, setPreviewPage] = useState(1);
  const [previewText, setPreviewText] = useState("");

  const [previewNumPages, setPreviewNumPages] = useState(0);

  // Chat and conversations
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [chatHistory, setChatHistory] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);

  // Document-wise conversation history
const [showDocumentChats, setShowDocumentChats] = useState(false);
const [documentChats, setDocumentChats] = useState([]);
const [selectedChatDocument, setSelectedChatDocument] = useState("");
const [loadingDocumentChats, setLoadingDocumentChats] = useState(false);
const [documentChatsError, setDocumentChatsError] = useState("");

  // Individual conversation deletion
  const [deletingConversationId, setDeletingConversationId] = useState(null);

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [searchText, setSearchText] = useState("");

  const fileInputRef = useRef(null);
  const chatEndRef = useRef(null);
  const questionInputRef = useRef(null);

  // ================= RESTORE LOGIN SESSION =================

  useEffect(() => {
    const restoreSession = async () => {
      const token = localStorage.getItem("documind_token");

      if (!token) {
        setAuthLoading(false);
        return;
      }

      try {
        const currentUser = await getCurrentUser();
        setUser(currentUser);
      } catch (error) {
        console.error("Session restoration failed:", error);
        logoutUser();
        setUser(null);
      } finally {
        setAuthLoading(false);
      }
    };

    restoreSession();
  }, []);

  // ================= LOGIN =================

  const handleLogin = async (event) => {
    event.preventDefault();

    setAuthError("");
    setAuthSuccess("");

    if (!authEmail.trim() || !authPassword) {
      setAuthError("Please enter your email and password.");
      return;
    }

    try {
      setAuthSubmitting(true);

      const result = await loginUser(
        authEmail.trim(),
        authPassword
      );

      setUser(result.user);
      setAuthPassword("");
      setAuthConfirmPassword("");
      setAuthName("");
      setActivePage("Chat");
    } catch (error) {
      setAuthError(
        error.response?.data?.detail ||
        "Login failed. Please check your email and password."
      );
    } finally {
      setAuthSubmitting(false);
    }
  };

  // ================= REGISTER =================

  const handleRegister = async (event) => {
    event.preventDefault();

    setAuthError("");
    setAuthSuccess("");

    if (!authName.trim() || !authEmail.trim() || !authPassword) {
      setAuthError("Please fill in all required fields.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(authEmail.trim())) {
      setAuthError("Please enter a valid email address.");
      return;
    }

    if (authPassword.length < 8) {
      setAuthError("Password must contain at least 8 characters.");
      return;
    }

    if (authPassword !== authConfirmPassword) {
      setAuthError("Passwords do not match.");
      return;
    }

    try {
      setAuthSubmitting(true);

      await registerUser(
        authName.trim(),
        authEmail.trim(),
        authPassword
      );

      setAuthMode("login");
      setAuthPassword("");
      setAuthConfirmPassword("");

      setAuthSuccess(
        "Account created successfully! Please log in."
      );
    } catch (error) {
      setAuthError(
        error.response?.data?.detail ||
        "Registration failed. Please try again."
      );
    } finally {
      setAuthSubmitting(false);
    }
  };

  // ================= LOGOUT =================

  const handleLogout = () => {
    logoutUser();

    localStorage.removeItem("documind_selected_document");
    localStorage.removeItem("documind_selected_documents");

    setUser(null);
    setDocuments([]);
    setChatHistory([]);
    setConversations([]);
    setActiveConversationId(null);
    setSelectedDocument("");
    setSelectedDocuments([]);
    setQuestion("");
    setPreviewDocument("");
    setPreviewURL("");
    setActivePage("Chat");

    setAuthEmail("");
    setAuthPassword("");
    setAuthConfirmPassword("");
    setAuthName("");
    setAuthError("");
    setAuthSuccess("");
  };

  // ================= FETCH DOCUMENTS =================

  useEffect(() => {
    if (!user) return;

    let cancelled = false;

    const fetchDocuments = async () => {
      try {
        setLoadingDocuments(true);
        setDocumentError("");

        const result = await getAllDocuments();

        if (cancelled) return;

        const backendDocuments = result.documents || [];
        setDocuments(backendDocuments);

        setSelectedDocuments((previous) => {
          const validSelection = previous.filter((filename) =>
            backendDocuments.some(
              (doc) => doc.filename === filename
            )
          );

          if (validSelection.length > 0) {
            return validSelection;
          }

          const oldSelection = localStorage.getItem(
            "documind_selected_document"
          );

          if (
            oldSelection &&
            backendDocuments.some(
              (doc) => doc.filename === oldSelection
            )
          ) {
            return [oldSelection];
          }

          return [];
        });
      } catch (error) {
        console.error("Document loading error:", error);

        if (!cancelled) {
          setDocumentError(
            "Unable to load documents. Please refresh the page."
          );
        }
      } finally {
        if (!cancelled) {
          setLoadingDocuments(false);
        }
      }
    };

    fetchDocuments();

    return () => {
      cancelled = true;
    };
  }, [user]);

  // ================= SYNC SELECTED DOCUMENTS =================

  useEffect(() => {
    if (!user) return;

    setSelectedDocument(selectedDocuments[0] || "");

    localStorage.setItem(
      "documind_selected_documents",
      JSON.stringify(selectedDocuments)
    );

    if (selectedDocuments.length === 1) {
      localStorage.setItem(
        "documind_selected_document",
        selectedDocuments[0]
      );
    } else {
      localStorage.removeItem("documind_selected_document");
    }
  }, [selectedDocuments, user]);

 // ================= SEARCH AND LOAD CONVERSATIONS =================

useEffect(() => {
  if (!user) return;

  let cancelled = false;

  const loadConversations = async () => {
    try {
      const result = await getConversations(searchText.trim());

      if (cancelled) return;

      const rows = Array.isArray(result)
        ? result
        : result.conversations || [];

      const loaded = rows.map((item) => ({
        ...item,
        id: item.id ?? item.conversation_id,
        documents: item.documents || item.filenames || []
      }));

      setConversations(loaded);

    } catch (error) {
      if (!cancelled) {
        console.error("Conversation search error:", error);
      }
    }
  };

  const timer = setTimeout(() => {
    loadConversations();
  }, 300);

  return () => {
    cancelled = true;
    clearTimeout(timer);
  };

}, [user, searchText]);

  // ================= AUTO SCROLL =================

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end"
    });
  }, [chatHistory, asking]);

  // ================= DERIVED VALUES =================

  const currentChatHistory = chatHistory;

  const recentChats = useMemo(() => {
    return [...conversations].sort((a, b) => {
      const dateA = new Date(a.updated_at || a.created_at || 0).getTime();
      const dateB = new Date(b.updated_at || b.created_at || 0).getTime();
      return dateB - dateA;
    });
  }, [conversations]);

  const filteredChats = recentChats;

  const totalPages = documents.reduce(
    (total, doc) => total + (Number(doc.total_pages) || 0),
    0
  );

  // ================= FILE PICKER =================

  const openFilePicker = () => {
    if (!uploading) {
      setUploadMessage("");
      setUploadError("");
      fileInputRef.current?.click();
    }
  };

  // ================= UPLOAD PDF =================

  const handleFileChange = async (event) => {
    const file = event.target.files[0];

    if (!file) return;

    setUploadMessage("");
    setUploadError("");
    setDocumentError("");

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Please select a PDF file.");
      event.target.value = "";
      return;
    }

    if (file.size > 20 * 1024 * 1024) {
      setUploadError("File size must be less than 20 MB.");
      event.target.value = "";
      return;
    }

    try {
      setUploading(true);

      const result = await uploadPDF(file);

      const newDocument = {
        filename: result.filename,
        total_pages: result.total_pages,
        uploadedAt: new Date().toLocaleDateString()
      };

      setDocuments((previous) => [
        newDocument,
        ...previous.filter(
          (doc) => doc.filename !== newDocument.filename
        )
      ]);

      const updatedDocuments = await getAllDocuments();

      setDocuments(updatedDocuments.documents || []);

      setSelectedDocuments([result.filename]);
      setActiveConversationId(null);
      setChatHistory([]);
      setActivePage("Chat");

      setUploadMessage(
        `${result.filename} uploaded successfully!`
      );
    } catch (error) {
      setUploadError(
        error.response?.data?.detail ||
        error.message ||
        "Unable to upload document."
      );
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  // ================= REFRESH CONVERSATIONS =================

  const refreshConversations = async (search = searchText) => {
    const result = await getConversations(search.trim());

    const rows = Array.isArray(result)
      ? result
      : result.conversations || [];

    const loaded = rows.map((item) => ({
      ...item,
      id: item.id ?? item.conversation_id,
      documents: item.documents || item.filenames || []
    }));

    setConversations(loaded);

    return loaded;
  };

  // ================= SELECT ONE DOCUMENT =================


const handleDocumentChange = (filename) => {
  setSelectedDocuments(filename ? [filename] : []);
  setActiveConversationId(null);
  setChatHistory([]);
  setQuestion("");
  setChatError("");

  // Navigate to the Chat page after selecting the PDF
  setActivePage("Chat");
};

  // ================= SELECT MULTIPLE DOCUMENTS =================

  const handleMultiDocumentChange = (event) => {
    const selected = Array.from(
      event.target.selectedOptions,
      (option) => option.value
    );

    setSelectedDocuments(selected);
    setActiveConversationId(null);
    setChatHistory([]);
    setQuestion("");
    setChatError("");
  };

  // ================= NEW CHAT =================

  const handleNewChat = () => {
    setQuestion("");
    setChatError("");
    setChatHistory([]);
    setActiveConversationId(null);
    setActivePage("Chat");
    questionInputRef.current?.focus();
  };

  // ================= OPEN EXISTING CONVERSATION =================

  const openConversation = async (chat) => {
    const conversationId = chat.id ?? chat.conversation_id;

    if (conversationId === undefined || conversationId === null) {
      setChatError("This conversation has an invalid ID.");
      return;
    }

    try {
      setLoadingHistory(true);
      setChatError("");
      setQuestion("");
      setChatHistory([]);
      setActivePage("Chat");

      const [conversationResult, historyResult] = await Promise.all([
        getConversation(conversationId),
        getConversationHistory(conversationId)
      ]);

      const conversation =
        conversationResult.conversation || conversationResult;

      const filenames =
        historyResult.filenames ||
        conversation.documents ||
        conversation.filenames ||
        chat.documents ||
        [];

      setSelectedDocuments(
        Array.isArray(filenames) ? filenames : []
      );

      setActiveConversationId(conversationId);

      const restoredHistory = (historyResult.history || []).map((item) => {
        let itemFilenames = item.filenames || filenames;

        if (typeof itemFilenames === "string") {
          try {
            itemFilenames = JSON.parse(itemFilenames);
          } catch {
            itemFilenames = [itemFilenames];
          }
        }

        if (!Array.isArray(itemFilenames)) {
          itemFilenames = filenames;
        }

        let sources = item.sources || [];

        if (typeof sources === "string") {
          try {
            sources = JSON.parse(sources);
          } catch {
            sources = [];
          }
        }

        return {
          id: item.id,
          document: itemFilenames[0] || "",
          documents: itemFilenames,
          question: item.question,
          answer: item.answer,
          sources: Array.isArray(sources) ? sources : [],
          createdAt: item.created_at
        };
      });

      setChatHistory(restoredHistory);
    } catch (error) {
      console.error("Open conversation error:", error);

      setChatError(
        error.response?.data?.detail ||
        "Unable to open this conversation."
      );
    } finally {
      setLoadingHistory(false);
    }
  };

  // ================= OPEN CHAT FOR A DOCUMENT =================

// ================= OPEN EXISTING PDF CONVERSATION =================

const handleOpenDocumentChat = async (filename) => {
  try {
    setLoadingHistory(true);
    setChatError("");

    const result = await getDocumentConversations(filename);

    const rows = (result.conversations || []).map((item) => ({
      ...item,
      id: item.id ?? item.conversation_id,
      documents: item.documents || item.filenames || []
    }));

    if (rows.length > 0) {
      await openConversation(rows[0]);
    } else {
      setSelectedDocuments([filename]);
      setActiveConversationId(null);
      setChatHistory([]);
      setActivePage("Chat");

      setChatError(
        `No previous conversation was found for ${filename}.`
      );
    }

  } catch (error) {
    console.error("Opening document conversation failed:", error);

    setChatError(
      error.response?.data?.detail ||
      "Unable to load conversations for this document."
    );
  } finally {
    setLoadingHistory(false);
  }
};

      // ================= LOAD ALL CHATS FOR A DOCUMENT =================

const handleViewDocumentChats = async (filename) => {
  try {
    setSelectedChatDocument(filename);
    setDocumentChats([]);
    setDocumentChatsError("");
    setShowDocumentChats(true);
    setLoadingDocumentChats(true);

    const result = await getDocumentConversations(filename);

    const rows = (result.conversations || []).map((item) => ({
      ...item,
      id: item.id ?? item.conversation_id,
      documents: item.documents || item.filenames || []
    }));

    setDocumentChats(rows);

  } catch (error) {
    console.error("Document chat loading error:", error);

    setDocumentChatsError(
      error.response?.data?.detail ||
      "Unable to load conversations for this document."
    );
  } finally {
    setLoadingDocumentChats(false);
  }
};
  // ================= ASK QUESTION =================

  const handleAskQuestion = async () => {
    if (selectedDocuments.length === 0) {
      setChatError("Please select at least one PDF document.");
      return;
    }

    if (!question.trim()) {
      setChatError("Please enter a question.");
      return;
    }

    const currentQuestion = question.trim();
    const currentSelection = [...selectedDocuments];

    try {
      setAsking(true);
      setChatError("");

      let conversationId = activeConversationId;

      if (
        conversationId === null ||
        conversationId === undefined
      ) {
        const created = await createConversation(currentSelection);

        conversationId =
          created.conversation_id ??
          created.id ??
          created.conversation?.id;

        if (
          conversationId === undefined ||
          conversationId === null
        ) {
          throw new Error("Unable to create a conversation ID.");
        }

        setActiveConversationId(conversationId);
      }

      const result = await askQuestion(
        currentSelection,
        currentQuestion,
        conversationId
      );

      const newMessage = {
        id: result.chat_id || `${Date.now()}`,
        document: currentSelection[0],
        documents: currentSelection,
        question: currentQuestion,
        answer: result.answer || "No answer was generated.",
        sources: Array.isArray(result.sources) ? result.sources : [],
        createdAt: new Date().toISOString()
      };

      setChatHistory((previous) => [
        ...previous,
        newMessage
      ]);

      setQuestion("");

      await refreshConversations();
    } catch (error) {
      console.error("Question error:", error);

      setChatError(
        error.response?.data?.detail ||
        error.message ||
        "Unable to get an answer. Please try again."
      );
    } finally {
      setAsking(false);
    }
  };

  // ================= DELETE CURRENT CONVERSATION =================

  const clearChat = async () => {
    if (
      activeConversationId === null ||
      activeConversationId === undefined ||
      asking
    ) {
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to permanently delete this conversation?"
    );

    if (!confirmed) return;

    try {
      setLoadingHistory(true);
      setChatError("");

      await deleteConversation(activeConversationId);

      setConversations((previous) =>
        previous.filter(
          (chat) =>
            String(chat.id) !== String(activeConversationId)
        )
      );

      setActiveConversationId(null);
      setChatHistory([]);
      setQuestion("");
    } catch (error) {
      setChatError(
        error.response?.data?.detail ||
        "Unable to delete this conversation."
      );
    } finally {
      setLoadingHistory(false);
    }
  };

  // ================= DELETE INDIVIDUAL CONVERSATION =================

  const handleDeleteConversation = async (
    event,
    conversationId
  ) => {
    event.stopPropagation();

    if (asking || deletingConversationId !== null) {
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to permanently delete this conversation?"
    );

    if (!confirmed) return;

    try {
      setDeletingConversationId(conversationId);
      setChatError("");

      await deleteConversation(conversationId);

      setConversations((previous) =>
        previous.filter(
          (chat) =>
            String(chat.id) !== String(conversationId)
        )
      );

      // Clear the currently displayed chat only if it was deleted.
      if (
        String(activeConversationId) === String(conversationId)
      ) {
        setActiveConversationId(null);
        setChatHistory([]);
        setQuestion("");
      }
    } catch (error) {
      console.error("Conversation deletion error:", error);

      setChatError(
        error.response?.data?.detail ||
        "Unable to delete this conversation."
      );
    } finally {
      setDeletingConversationId(null);
    }
  };

  // ================= DELETE DOCUMENT =================
  // ================= DELETE DOCUMENT =================

const handleDeleteDocument = async (filename) => {
  const confirmed = window.confirm(
    `Are you sure you want to permanently delete "${filename}"?`
  );

  if (!confirmed) return;

  try {
    setDeletingDocument(filename);
    setDocumentError("");

    // Delete document from backend
    await deleteDocument(filename);

    // Remove document from frontend state
    setDocuments((previous) =>
      previous.filter((doc) => doc.filename !== filename)
    );

    // Remove deleted document from selected documents
    setSelectedDocuments((previous) =>
      previous.filter((name) => name !== filename)
    );

    // Clear chat if it contains the deleted document
    if (selectedDocuments.includes(filename)) {
      setActiveConversationId(null);
      setChatHistory([]);
      setQuestion("");
      setChatError("");
    }

    // Close preview if the deleted document is open
    if (previewDocument === filename) {
      closePDFPreview();
    }

    // Close related modals
    if (quizFilename === filename) {
      setShowQuizModal(false);
      setQuizData(null);
    }

    if (summaryFilename === filename) {
      setDocumentSummary("");
      setSummaryFilename("");
    }

    if (notesFilename === filename) {
      setShowNotesModal(false);
      setSmartNotes("");
      setNotesFilename("");
    }

  } catch (error) {
    console.error("Document deletion error:", error);

    setDocumentError(
      error.response?.data?.detail ||
      "Unable to delete document. Please try again."
    );

  } finally {
    setDeletingDocument("");
  }
};

// ================= GENERATE DOCUMENT SUMMARY =================

const handleGenerateSummary = async (filename) => {
  try {
    setSummaryLoading(true);
    setSummaryFilename(filename);
    setSummaryError("");
    setDocumentSummary("");

    const result = await generateDocumentSummary(filename);

    setDocumentSummary(result.summary || "");
    setSummaryFilename(filename);

  } catch (error) {
    console.error("Summary generation error:", error);

    setSummaryError(
      error.response?.data?.detail ||
      "Unable to generate document summary. Please try again."
    );

  } finally {
    setSummaryLoading(false);
  }
};

// ================= GENERATE SMART NOTES =================

const handleGenerateSmartNotes = async (filename) => {
  try {
    setNotesLoading(true);
    setShowNotesModal(true);
    setNotesFilename(filename);
    setNotesError("");
    setSmartNotes("");

    const result = await generateSmartNotes(filename);

    setSmartNotes(result.notes || "");
    setNotesFilename(filename);

  } catch (error) {
    console.error("Smart Notes generation error:", error);

    setNotesError(
      error.response?.data?.detail ||
      "Unable to generate Smart Notes. Please try again."
    );

  } finally {
    setNotesLoading(false);
  }
};


const handleGenerateQuiz = async (filename) => {
    try {
        setQuizLoading(true);
        setQuizError("");
        setQuizData(null);
        setQuizAnswers({});
        setQuizCurrentIndex(0);
        setQuizSubmitted(false);

        const result = await generateQuiz(
            filename,
            quizDifficulty,
            quizQuestionCount
        );

        setQuizData(result.quiz);

    } catch (error) {
        console.error("Quiz generation error:", error);

        setQuizError(
            error.response?.data?.detail ||
            "Unable to generate quiz. Please try again."
        );

    } finally {
        setQuizLoading(false);
    }
};


const handleQuizAnswer = (questionId, selectedOption) => {
    if (quizSubmitted) return;

    setQuizAnswers((previous) => ({
        ...previous,
        [questionId]: selectedOption
    }));
};

const calculateQuizScore = () => {
    if (!quizData?.questions) return 0;

    return quizData.questions.filter(
        (question) =>
            quizAnswers[question.id] === question.correct_answer
    ).length;
};


const handleNextQuestion = () => {
    if (
        quizCurrentIndex < quizData.questions.length - 1
    ) {
        setQuizCurrentIndex((previous) => previous + 1);
    }
};

const handlePreviousQuestion = () => {
    if (quizCurrentIndex > 0) {
        setQuizCurrentIndex((previous) => previous - 1);
    }
};

const handleSubmitQuiz = () => {
    setQuizSubmitted(true);
};

const handleDownloadSmartNotes = () => {
  if (!smartNotes) return;

  const blob = new Blob([smartNotes], {
    type: "text/markdown;charset=utf-8"
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  link.download = `${notesFilename.replace(/\.pdf$/i, "")}_Smart_Notes.md`;

  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  URL.revokeObjectURL(url);
};


const handleDownloadSmartNotesPDF = async () => {
    const notesElement = document.querySelector(
        ".smart-notes-content"
    );

    if (!notesElement) {
        alert("Smart Notes content not found.");
        return;
    }

    try {
        const canvas = await html2canvas(notesElement, {
            scale: 2,
            useCORS: true,
            backgroundColor: "#ffffff",

            onclone: (clonedDocument) => {
                const clonedElement = clonedDocument.querySelector(
                    ".smart-notes-content"
                );

                if (clonedElement) {
                    clonedElement.style.backgroundColor = "#ffffff";
                    clonedElement.style.color = "#111111";

                    clonedElement.querySelectorAll("*").forEach((element) => {
                        element.style.color = "#111111";
                    });
                }
            }
        });

        const imageData = canvas.toDataURL("image/png");

        const pdf = new jsPDF("p", "mm", "a4");

        const pageWidth = pdf.internal.pageSize.getWidth();
        const pageHeight = pdf.internal.pageSize.getHeight();

        const margin = 10;
        const imageWidth = pageWidth - margin * 2;
        const imageHeight =
            (canvas.height * imageWidth) / canvas.width;

        let heightLeft = imageHeight;
        let position = margin;

        pdf.addImage(
            imageData,
            "PNG",
            margin,
            position,
            imageWidth,
            imageHeight
        );

        heightLeft -= pageHeight - margin * 2;

        while (heightLeft > 0) {
            pdf.addPage();

            position = margin - (imageHeight - heightLeft);

            pdf.addImage(
                imageData,
                "PNG",
                margin,
                position,
                imageWidth,
                imageHeight
            );

            heightLeft -= pageHeight - margin * 2;
        }

        const filename = notesFilename.replace(/\.pdf$/i, "");

        pdf.save(`${filename}_Smart_Notes.pdf`);

    } catch (error) {
        console.error("PDF download error:", error);
        alert("Unable to generate PDF. Please try again.");
    }
};

  // ================= PDF PREVIEW =================

 const handlePreviewDocument = (
  filename,
  page = 1,
  sourceText = ""
) => {
  setPreviewError("");
  setPreviewURL("");
  setPreviewPage(Number(page) || 1);
  setPreviewText(sourceText);
  setPreviewDocument(filename);
};

  const closePDFPreview = () => {
    setPreviewDocument("");
    setPreviewURL("");
    setPreviewError("");
  };

  // ================= AUTHENTICATED PDF PREVIEW =================

  useEffect(() => {
    let cancelled = false;
    let objectURL = null;

    const loadPreview = async () => {
      if (!previewDocument) {
        setPreviewURL("");
        return;
      }

      try {
        setPreviewLoading(true);
        setPreviewError("");
        setPreviewURL("");

        const url = await getPDFPreviewURL(previewDocument);

        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }

        objectURL = url;
        setPreviewURL(url);
      } catch (error) {
        console.error("PDF preview error:", error);

        if (!cancelled) {
          setPreviewError(
            error.response?.data?.detail ||
            "Unable to load PDF. Please try again."
          );
        }
      } finally {
        if (!cancelled) {
          setPreviewLoading(false);
        }
      }
    };

    loadPreview();

    return () => {
      cancelled = true;

      if (objectURL) {
        URL.revokeObjectURL(objectURL);
      }
    };
  }, [previewDocument]);

  // ================= KEYBOARD INPUT =================

  const handleInputKeyDown = (event) => {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();

      if (!asking) {
        handleAskQuestion();
      }
    }
  };

  // ================= AUTHENTICATION LOADING =================

  if (authLoading) {
    return (
      <div className="auth-loading-screen">
        <div className="auth-loading-content">
          <BrainCircuit size={38} />
          <LoaderCircle size={25} className="upload-spinner" />
          <p>Restoring your DocuMind session...</p>
        </div>
      </div>
    );
  }

  // ================= LOGIN / SIGNUP PAGE =================

  if (!user) {
    return (
      <div className="auth-page">
        <div className="auth-left-panel">
          <div className="auth-brand">
            <div className="auth-brand-icon">
              <BrainCircuit size={25} />
            </div>
            <span>DocuMind</span>
            <span className="auth-brand-ai">AI</span>
          </div>

          <div className="auth-hero">
            <span className="auth-eyebrow">
              INTELLIGENT DOCUMENT ASSISTANT
            </span>

            <h1>
              Your documents.
              <br />
              <span>Your intelligent assistant.</span>
            </h1>

            <p>
              Upload your PDF documents, ask questions,
              and discover information through AI-powered
              document search and retrieval.
            </p>

            <div className="auth-feature-list">
              <div>
                <CheckCircle size={18} />
                <span>Intelligent PDF analysis</span>
              </div>

              <div>
                <CheckCircle size={18} />
                <span>Context-aware AI answers</span>
              </div>

              <div>
                <CheckCircle size={18} />
                <span>Source-based responses</span>
              </div>
            </div>
          </div>

          <div className="auth-footer">
            © 2026 DocuMind AI
          </div>
        </div>

        <div className="auth-right-panel">
          <div className="auth-card">
            <div className="auth-card-icon">
              <BrainCircuit size={27} />
            </div>

            <div className="auth-card-heading">
              <h2>
                {authMode === "login"
                  ? "Welcome back"
                  : "Create your account"}
              </h2>

              <p>
                {authMode === "login"
                  ? "Sign in to continue to your workspace."
                  : "Get started with your intelligent document workspace."}
              </p>
            </div>

            <div className="auth-tabs">
              <button
                type="button"
                className={authMode === "login" ? "active" : ""}
                onClick={() => {
                  setAuthMode("login");
                  setAuthError("");
                  setAuthSuccess("");
                }}
              >
                Login
              </button>

              <button
                type="button"
                className={authMode === "signup" ? "active" : ""}
                onClick={() => {
                  setAuthMode("signup");
                  setAuthError("");
                  setAuthSuccess("");
                }}
              >
                Sign Up
              </button>
            </div>

            {authError && (
              <div className="auth-alert auth-alert-error">
                <AlertCircle size={17} />
                <span>{authError}</span>
              </div>
            )}

            {authSuccess && (
              <div className="auth-alert auth-alert-success">
                <CheckCircle size={17} />
                <span>{authSuccess}</span>
              </div>
            )}

            <form
              className="auth-form"
              onSubmit={
                authMode === "login"
                  ? handleLogin
                  : handleRegister
              }
            >
              {authMode === "signup" && (
                <div className="auth-field">
                  <label htmlFor="auth-name">Full Name</label>

                  <div className="auth-input-wrapper">
                    <UserRound size={18} />

                    <input
                      id="auth-name"
                      type="text"
                      placeholder="Enter your full name"
                      value={authName}
                      onChange={(e) => setAuthName(e.target.value)}
                      autoComplete="name"
                      required
                    />
                  </div>
                </div>
              )}

              <div className="auth-field">
                <label htmlFor="auth-email">Email Address</label>

                <div className="auth-input-wrapper">
                  <Mail size={18} />

                  <input
                    id="auth-email"
                    type="email"
                    placeholder="Enter your email"
                    value={authEmail}
                    onChange={(e) => setAuthEmail(e.target.value)}
                    autoComplete="email"
                    required
                  />
                </div>
              </div>

              <div className="auth-field">
                <label htmlFor="auth-password">Password</label>

                <div className="auth-input-wrapper">
                  <Lock size={18} />

                  <input
                    id="auth-password"
                    type={showPassword ? "text" : "password"}
                    placeholder="Enter your password"
                    value={authPassword}
                    onChange={(e) => setAuthPassword(e.target.value)}
                    autoComplete={
                      authMode === "login"
                        ? "current-password"
                        : "new-password"
                    }
                    required
                  />

                  <button
                    type="button"
                    className="auth-password-toggle"
                    onClick={() => setShowPassword(!showPassword)}
                    title="Show or hide password"
                  >
                    {showPassword
                      ? <EyeOff size={17} />
                      : <Eye size={17} />}
                  </button>
                </div>
              </div>

              {authMode === "signup" && (
                <div className="auth-field">
                  <label htmlFor="auth-confirm-password">
                    Confirm Password
                  </label>

                  <div className="auth-input-wrapper">
                    <Lock size={18} />

                    <input
                      id="auth-confirm-password"
                      type={
                        showConfirmPassword ? "text" : "password"
                      }
                      placeholder="Confirm your password"
                      value={authConfirmPassword}
                      onChange={(e) =>
                        setAuthConfirmPassword(e.target.value)
                      }
                      autoComplete="new-password"
                      required
                    />

                    <button
                      type="button"
                      className="auth-password-toggle"
                      onClick={() =>
                        setShowConfirmPassword(!showConfirmPassword)
                      }
                      title="Show or hide password"
                    >
                      {showConfirmPassword
                        ? <EyeOff size={17} />
                        : <Eye size={17} />}
                    </button>
                  </div>
                </div>
              )}

              <button
                type="submit"
                className="auth-submit-button"
                disabled={authSubmitting}
              >
                {authSubmitting ? (
                  <>
                    <LoaderCircle
                      size={19}
                      className="upload-spinner"
                    />
                    Please wait...
                  </>
                ) : (
                  authMode === "login"
                    ? "Login to Workspace"
                    : "Create Account"
                )}
              </button>
            </form>

            <div className="auth-switch">
              {authMode === "login" ? (
                <>
                  Don't have an account?{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode("signup");
                      setAuthError("");
                      setAuthSuccess("");
                    }}
                  >
                    Sign Up
                  </button>
                </>
              ) : (
                <>
                  Already have an account?{" "}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode("login");
                      setAuthError("");
                      setAuthSuccess("");
                    }}
                  >
                    Login
                  </button>
                </>
              )}
            </div>

            <div className="auth-security-note">
              <Lock size={13} />
              Secure authentication powered by JWT
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ================= MAIN APPLICATION =================

  return (
    <div className={`app-container ${sidebarOpen ? "" : "sidebar-collapsed"}`}>
      <input
        type="file"
        accept=".pdf,application/pdf"
        ref={fileInputRef}
        onChange={handleFileChange}
        style={{ display: "none" }}
      />

      {/* SIDEBAR */}

      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="brand">
            <div className="brand-icon">
              <BrainCircuit size={23} />
            </div>
            <span>DocuMind</span>
          </div>

          <button
            className="sidebar-toggle"
            onClick={() => setSidebarOpen(false)}
            title="Collapse sidebar"
          >
            <PanelLeftClose size={18} />
          </button>
        </div>

        <button
          className="new-chat-button"
          onClick={handleNewChat}
        >
          <Plus size={18} />
          <span>New Chat</span>
        </button>

        <div className="sidebar-navigation">
          <button
            className={`sidebar-link ${
              activePage === "Dashboard" ? "active" : ""
            }`}
            onClick={() => setActivePage("Dashboard")}
          >
            <LayoutDashboard size={18} />
            <span>Dashboard</span>
          </button>

          <button
            className={`sidebar-link ${
              activePage === "Documents" ? "active" : ""
            }`}
            onClick={() => setActivePage("Documents")}
          >
            <Files size={18} />
            <span>My Documents</span>
          </button>

          <button
            className={`sidebar-link ${
              activePage === "Chat" ? "active" : ""
            }`}
            onClick={() => setActivePage("Chat")}
          >
            <MessageSquare size={18} />
            <span>AI Assistant</span>
          </button>
        </div>

        <div className="sidebar-history">
          <div className="sidebar-section-heading">
            <span>RECENT CHATS</span>
            <span className="history-count">
              {recentChats.length}
            </span>
          </div>

          <div className="history-search">
            <Search size={15} />

            <input
              type="text"
              placeholder="Search conversations"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
          </div>

          <div className="history-list">
            {filteredChats.length === 0 ? (
              <div className="history-empty">
                <MessageSquare size={19} />
                <p>
                  {searchText.trim()
                   ? "No matching conversations found"
                  : "No conversations yet"}
                </p>
              </div>
            ) : (
              filteredChats.map((chat) => (
                <div
                  key={chat.id}
                  className={`history-item-wrapper ${
                    String(activeConversationId) === String(chat.id)
                      ? "selected"
                      : ""
                  }`}
                >
                  <button
                    type="button"
                    className={`history-item ${
                      String(activeConversationId) === String(chat.id)
                        ? "selected"
                        : ""
                    }`}
                    onClick={() => openConversation(chat)}
                    title={chat.title || "New Chat"}
                  >
                    <MessageSquare size={15} />
                    <span>{chat.title || "New Chat"}</span>
                  </button>

                  <button
                    type="button"
                    className="history-delete-button"
                    onClick={(event) =>
                      handleDeleteConversation(event, chat.id)
                    }
                    disabled={
                      asking || deletingConversationId !== null
                    }
                    title="Delete conversation"
                  >
                    {String(deletingConversationId) === String(chat.id) ? (
                      <LoaderCircle
                        size={15}
                        className="upload-spinner"
                      />
                    ) : (
                      <Trash2 size={15} />
                    )}
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="sidebar-bottom">
          <button
            className={`sidebar-link ${
              activePage === "Settings" ? "active" : ""
            }`}
            onClick={() => setActivePage("Settings")}
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>

          <div className="sidebar-profile">
            <div className="profile-avatar">
              {(user.name || "U").charAt(0).toUpperCase()}
            </div>

            <div className="profile-info">
              <h4>{user.name}</h4>
              <p>{user.email}</p>
            </div>

            <button
              className="sidebar-toggle"
              onClick={handleLogout}
              title="Logout"
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      {/* MAIN CONTENT */}

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            {!sidebarOpen && (
              <button
                className="topbar-icon-button"
                onClick={() => setSidebarOpen(true)}
                title="Open sidebar"
              >
                <Menu size={20} />
              </button>
            )}

            <div className="topbar-title">
              <span className="topbar-breadcrumb">
                WORKSPACE
              </span>

              <h2>
                {activePage === "Chat"
                  ? "AI Assistant"
                  : activePage}
              </h2>
            </div>
          </div>

          <div className="topbar-right">
            <div className="system-status">
              <span className="status-dot"></span>
              AI Workspace
            </div>

            <div className="topbar-avatar">
              {(user.name || "U").charAt(0).toUpperCase()}
            </div>
          </div>
        </header>

        {/* ================= CHAT PAGE ================= */}

        {activePage === "Chat" && (
          <section className="chat-page">
            <div className="chat-toolbar">
              <div className="chat-toolbar-left">
                <div className="chat-heading-icon">
                  <Sparkles size={18} />
                </div>

                <div>
                  <h3>Document Assistant</h3>
                  <p>Ask questions about one or multiple PDFs</p>
                </div>
              </div>

              <div className="chat-toolbar-right">
                <select
                  className="document-select"
                  multiple
                  value={selectedDocuments}
                  onChange={handleMultiDocumentChange}
                  title="Hold Ctrl to select multiple documents"
                  disabled={loadingDocuments || documents.length === 0}
                >
                  {documents.map((doc) => (
                    <option
                      key={doc.filename}
                      value={doc.filename}
                    >
                      {doc.filename}
                    </option>
                  ))}
                </select>
                <button
  className="document-action-button"
  onClick={() => {
    setQuizData(null);
    setQuizError("");
    setQuizAnswers({});
    setQuizSubmitted(false);
    setQuizCurrentIndex(0);
    setQuizFilename(doc.filename);
    setShowQuizModal(true);
  }}
  disabled={quizLoading}
  title="Generate AI Quiz"
>
  <BrainCircuit size={16} />
  AI Quiz
</button>
                {activeConversationId !== null &&
                  activeConversationId !== undefined && (
                    <button
                      className="clear-chat-button"
                      onClick={clearChat}
                      disabled={asking || loadingHistory}
                      title="Delete this conversation"
                    >
                      <Trash2 size={15} />
                    </button>
                  )}
              </div>
            </div>

            <div className="chat-conversation">
              {/* UPDATED CONDITION: Keep historical messages visible
                  even when no PDF is currently selected. */}

              {selectedDocuments.length === 0 &&
              currentChatHistory.length === 0 ? (
                <div className="chat-welcome">
                  <div className="welcome-icon">
                    <BrainCircuit size={34} />
                  </div>

                  <span className="welcome-eyebrow">
                    YOUR AI DOCUMENT WORKSPACE
                  </span>

                  <h1>
                    Your documents.
                    <br />
                    <span>One intelligent conversation.</span>
                  </h1>

                  <p>
                    Upload a PDF and start asking questions.
                    Select one document for individual Q&A,
                    or select multiple documents for combined answers.
                  </p>

                  <button
                    className="welcome-upload-button"
                    onClick={openFilePicker}
                    disabled={uploading}
                  >
                    {uploading ? (
                      <LoaderCircle
                        size={18}
                        className="upload-spinner"
                      />
                    ) : (
                      <Upload size={18} />
                    )}

                    {uploading ? "Uploading..." : "Upload a PDF"}
                  </button>

                  <div className="welcome-features">
                    <div className="welcome-feature">
                      <FileText size={17} />
                      <span>PDF Documents</span>
                    </div>

                    <div className="welcome-feature">
                      <Search size={17} />
                      <span>Smart Retrieval</span>
                    </div>

                    <div className="welcome-feature">
                      <Sparkles size={17} />
                      <span>AI Answers</span>
                    </div>
                  </div>

                  {documents.length > 0 && (
                    <div className="available-documents">
                      <p>Choose an uploaded document</p>

                      <div className="available-document-list">
                        {documents.slice(0, 4).map((doc) => (
                          <button
                            key={doc.filename}
                            onClick={() =>
                              handleOpenDocumentChat(doc.filename)
                            }
                          >
                            <FileText size={16} />
                            <span>{doc.filename}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="conversation-content">
                  <div className="selected-documents-summary">
                    <div>
                      <strong>
                        {selectedDocuments.length === 0
                          ? "Saved conversation"
                          : selectedDocuments.length === 1
                            ? "Individual document mode"
                            : "Multi-document mode"}
                      </strong>

                      <p>
                        {selectedDocuments.length === 0
                          ? "Historical messages"
                          : `${selectedDocuments.length} PDF${
                              selectedDocuments.length === 1 ? "" : "s"
                            } selected`}
                      </p>
                    </div>

                    <div className="selected-document-tags">
                      {selectedDocuments.map((filename) => (
                        <span key={filename} title={filename}>
                          <FileText size={13} />
                          {filename}
                        </span>
                      ))}
                    </div>
                  </div>

                  {loadingHistory && (
                    <div className="loading-history">
                      <LoaderCircle
                        size={17}
                        className="upload-spinner"
                      />
                      Loading saved conversations...
                    </div>
                  )}

                  {!loadingHistory &&
                    currentChatHistory.length === 0 && (
                      <div className="conversation-empty">
                        <div className="conversation-empty-icon">
                          <FileText size={23} />
                        </div>

                        <h3>Ready to explore your documents?</h3>

                        <p>
                          {selectedDocuments.length === 1
                            ? "Ask a question to retrieve information from this PDF."
                            : "Ask a question to retrieve and combine information from all selected PDFs."}
                        </p>
                      </div>
                    )}

                  {currentChatHistory.map((chat) => (
                    <div className="conversation-pair" key={chat.id}>
                      <div className="user-message-row">
                        <div className="user-message">
                          <div className="message-label">
                            <User size={14} />
                            You
                          </div>

                          <p>{chat.question}</p>
                        </div>
                      </div>

                      <div className="assistant-message-row">
                        <div className="assistant-avatar">
                          <BrainCircuit size={18} />
                        </div>

                        <div className="assistant-message">
                          <div className="message-label">
                            DocuMind
                            <span className="ai-badge">AI</span>
                          </div>

                          

<div className="answer-text">
  {chat.answer && chat.answer.trim() ? (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
  a: ({ href, children, ...props }) => {
    if (href?.startsWith("source:")) {
      const sourceNumber = Number(
        href.replace("source:", "")
      );

      const source = chat.sources?.[sourceNumber - 1];

      if (!source) {
        return <span>{children}</span>;
      }

      return (
        <button
          type="button"
          className="citation-link"
          onClick={() =>
            handlePreviewDocument(
              source.filename || chat.document,
              source.page || 1,
              source.text || ""
            )
          }
        >
          {children}
        </button>
      );
    }

    return (
      <a href={href} {...props}>
        {children}
      </a>
    );
  }
}}
    >
      {chat.answer}
    </ReactMarkdown>
  ) : (
    <p className="answer-error">
      No answer was generated. Please try asking your question again.
    </p>
  )}
</div>



                          {chat.sources?.length > 0 && (
                            <details className="source-details">
                              <summary>
                                <Files size={15} />
                                Retrieved Sources ({chat.sources.length})
                              </summary>

                              <div className="source-list">
                                {chat.sources.map((source, index) => (
                                  <div
                                    className="source-card"
                                    key={index}
                                  >
                                    <div className="source-header">
                                      <span>
                                        Source {index + 1}
                                        {" · "}
                                        {source.filename || chat.document || "Document"}
                                        {" · "}
                                        Page {source.page ?? "N/A"}
                                      </span>

                                      <span className="source-score">
                                        Score: {
                                          Number.isFinite(
                                            Number(source.rerank_score)
                                          )
                                            ? Number(
                                                source.rerank_score
                                              ).toFixed(3)
                                            : "N/A"
                                        }
                                      </span>
                                    </div>

                                    <p>{source.text}</p>
                                    <button
  type="button"
  className="source-preview-button"
  onClick={() =>
    handlePreviewDocument(
      source.filename || chat.document,
      source.page || 1,
      source.text || ""
    )
  }
  >
  <Eye size={15} />
  View PDF Page
</button>
                                  </div>
                                ))}
                              </div>
                            </details>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}

                  {asking && (
                    <div className="assistant-message-row">
                      <div className="assistant-avatar">
                        <BrainCircuit size={18} />
                      </div>

                      <div className="assistant-message">
                        <div className="message-label">
                          DocuMind
                        </div>

                        <div className="thinking-indicator">
                          <span></span>
                          <span></span>
                          <span></span>
                          <p>Thinking...</p>
                        </div>
                      </div>
                    </div>
                  )}

                  <div ref={chatEndRef} />
                </div>
              )}
            </div>

            <div className="chat-composer-area">
              {chatError && (
                <div className="chat-error">
                  <AlertCircle size={16} />
                  {chatError}
                </div>
              )}

              {uploadMessage && (
                <div className="chat-success">
                  <CheckCircle size={16} />
                  {uploadMessage}
                </div>
              )}

              {uploadError && (
                <div className="chat-error">
                  <AlertCircle size={16} />
                  {uploadError}
                </div>
              )}

              <div className="chat-composer">
                <textarea
                  ref={questionInputRef}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={handleInputKeyDown}
                  placeholder={
                    selectedDocuments.length > 0
                      ? "Ask anything about your selected document(s)..."
                      : "Upload or select PDFs to start asking questions..."
                  }
                  rows={2}
                  disabled={asking || selectedDocuments.length === 0}
                />

                <div className="composer-bottom">
                  <div className="composer-hint">
                    <Paperclip size={15} />
                    <span>
                      {selectedDocuments.length === 0
                        ? "PDF documents supported"
                        : `${selectedDocuments.length} document(s) selected`}
                    </span>
                  </div>

                  <div className="composer-actions">
                    <span className="keyboard-hint">
                      Enter to send · Shift + Enter for new line
                    </span>

                    <button
                      className="send-button"
                      onClick={handleAskQuestion}
                      disabled={
                        asking ||
                        selectedDocuments.length === 0 ||
                        !question.trim()
                      }
                      title="Send question"
                    >
                      {asking ? (
                        <LoaderCircle
                          size={18}
                          className="upload-spinner"
                        />
                      ) : (
                        <Send size={18} />
                      )}
                    </button>
                  </div>
                </div>
              </div>

              <p className="composer-disclaimer">
                DocuMind AI can make mistakes. Verify important information.
              </p>
            </div>
          </section>
        )}

        {/* ================= DASHBOARD ================= */}

        {activePage === "Dashboard" && (
          <section className="content-page">
            <div className="page-intro">
              <div>
                <span className="page-eyebrow">OVERVIEW</span>
                <h1>Your workspace</h1>
                <p>
                  Manage your documents and conversations in one place.
                </p>
              </div>

              <button
                className="primary-action"
                onClick={openFilePicker}
                disabled={uploading}
              >
                <Plus size={17} />
                Add Document
              </button>
            </div>

            <div className="dashboard-stats">
              <div className="dashboard-stat-card">
                <div className="stat-icon purple">
                  <Files size={21} />
                </div>

                <p>Total Documents</p>
                <h2>
                  {loadingDocuments ? "..." : documents.length}
                </h2>
                <span>Uploaded PDFs</span>
              </div>

              <div className="dashboard-stat-card">
                <div className="stat-icon blue">
                  <MessageSquare size={21} />
                </div>

                <p>Questions Asked</p>
                <h2>{chatHistory.length}</h2>
                <span>Saved conversations</span>
              </div>

              <div className="dashboard-stat-card">
                <div className="stat-icon green">
                  <FileText size={21} />
                </div>

                <p>Pages Processed</p>
                <h2>
                  {loadingDocuments ? "..." : totalPages}
                </h2>
                <span>PDF pages</span>
              </div>
            </div>

            <div className="dashboard-panel">
              <div className="panel-heading">
                <div>
                  <h2>Recent Documents</h2>
                  <p>Your uploaded PDF documents</p>
                </div>

                <button
                  className="secondary-action"
                  onClick={() => setActivePage("Documents")}
                >
                  View all
                </button>
              </div>

              {loadingDocuments ? (
                <div className="page-loading">
                  <LoaderCircle className="upload-spinner" />
                  Loading documents...
                </div>
              ) : documents.length === 0 ? (
                <div className="page-empty">
                  <Files size={30} />
                  <h3>No documents yet</h3>
                  <p>Upload your first PDF to get started.</p>
                </div>
              ) : (
                <div className="document-list">
                  {documents.slice(0, 5).map((doc) => (
                    <div className="document-row" key={doc.filename}>
                      <div className="document-icon">
                        <FileText size={20} />
                      </div>

                      <div className="document-info">
                        <h3>{doc.filename}</h3>
                        <p>{doc.total_pages} pages</p>
                      </div>

                      <span className="document-status">
                        <CheckCircle size={14} />
                        Available
                      </span>

                      <button
                        className="row-action"
                        onClick={() =>
                          handleViewDocumentChats(doc.filename)
                        }
                      >
                        View Chats
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        )}

        {/* ================= DOCUMENTS ================= */}

        {activePage === "Documents" && (
          <section className="content-page">
            <div className="page-intro">
              <div>
                <span className="page-eyebrow">LIBRARY</span>
                <h1>My Documents</h1>
                <p>
                  Upload, preview and manage your PDF documents.
                </p>
              </div>

              <button
                className="primary-action"
                onClick={openFilePicker}
                disabled={uploading}
              >
                <Upload size={17} />
                Upload PDF
              </button>
            </div>

            {uploadMessage && (
              <div className="chat-success">
                <CheckCircle size={16} />
                {uploadMessage}
              </div>
            )}

            {uploadError && (
              <div className="chat-error">
                <AlertCircle size={16} />
                {uploadError}
              </div>
            )}

            {documentError && (
              <div className="chat-error">
                <AlertCircle size={16} />
                {documentError}
              </div>
            )}

            <div className="dashboard-panel documents-panel">
              <div className="panel-heading">
                <div>
                  <h2>All Documents</h2>
                  <p>
                    {documents.length} documents in your workspace
                  </p>
                </div>
              </div>
            

{/* ================= SUMMARY MODAL ================= */}

{(summaryLoading || documentSummary || summaryError) && (
  <div className="summary-overlay">
    <div className="summary-modal">

      <div className="summary-header">
        <div>
          <span className="page-eyebrow">
            DOCUMIND AI
          </span>
          <h2>Document Summary</h2>
          <p>{summaryFilename}</p>
        </div>

        <button
          className="summary-close"
          onClick={() => {
            setDocumentSummary("");
            setSummaryFilename("");
            setSummaryError("");
          }}
        >
          ×
        </button>
      </div>

      <div className="summary-content smart-notes-content">

        {summaryLoading && (
          <div className="page-loading">
            <LoaderCircle className="upload-spinner" />
            Generating your document summary...
          </div>
        )}

        {summaryError && (
          <div className="chat-error">
            {summaryError}
          </div>
        )}

        {documentSummary && (
  <ReactMarkdown remarkPlugins={[remarkGfm]}>
    {documentSummary}
  </ReactMarkdown>
)}

      </div>
    </div>
  </div>
)}


              {loadingDocuments ? (
                <div className="page-loading">
                  <LoaderCircle className="upload-spinner" />
                  Loading documents...
                </div>
              ) : documents.length === 0 ? (
                <div className="page-empty">
                  <Files size={30} />
                  <h3>Your library is empty</h3>
                  <p>Upload a PDF to start using DocuMind.</p>

                  <button
                    className="primary-action"
                    onClick={openFilePicker}
                  >
                    <Plus size={17} />
                    Upload PDF
                  </button>
                </div>
              ) : (
                <div className="document-list">
                  {documents.map((doc) => (
                    <div className="document-row" key={doc.filename}>
                      <div className="document-icon">
                        <FileText size={20} />
                      </div>

                      <div className="document-info">
                        <h3>{doc.filename}</h3>
                        <p>{doc.total_pages} pages</p>
                      </div>

                      <div className="document-actions">

<button
  className="document-action-button"
  onClick={() => handleGenerateSummary(doc.filename)}
  disabled={summaryLoading}
  title="Generate AI Summary"
>
  {summaryLoading && summaryFilename === doc.filename ? (
    <LoaderCircle
      size={16}
      className="upload-spinner"
    />
  ) : (
    <Sparkles size={16} />
  )}

  {summaryLoading && summaryFilename === doc.filename
    ? "Generating..."
    : "Generate Summary"}
</button>


<button
  className="document-action-button"
  onClick={() => {
    setQuizData(null);
    setQuizError("");
    setQuizAnswers({});
    setQuizSubmitted(false);
    setQuizCurrentIndex(0);
    setQuizFilename(doc.filename);
    setShowQuizModal(true);
  }}
  disabled={quizLoading}
  title="Generate AI Quiz"
>
  <BrainCircuit size={16} />
  AI Quiz
</button>


<button
  className="document-action-button"
  onClick={() => handleGenerateSmartNotes(doc.filename)}
  disabled={notesLoading}
  title="Generate AI Study Notes"
>
  {notesLoading && notesFilename === doc.filename ? (
    <LoaderCircle
      size={16}
      className="upload-spinner"
    />
  ) : (
    <BrainCircuit size={16} />
  )}

  {notesLoading && notesFilename === doc.filename
    ? "Generating Notes..."
    : "Smart Notes"}
</button>


                        <button
                          className="document-action-button"
                          onClick={() => handlePreviewDocument(doc.filename)}
                          title="Preview PDF"
                        >
                          <Eye size={16} />
                          Preview
                        </button>

                        <button
                          className="document-action-button"
                          onClick={() => downloadPDF(doc.filename)}
                          title="Download PDF"
                        >
                          <Download size={16} />
                          Download
                        </button>

                        <button
                          className="document-action-button danger"
                          onClick={() =>
                            handleDeleteDocument(doc.filename)
                          }
                          disabled={Boolean(deletingDocument)}
                          title="Delete PDF"
                        >
                          {deletingDocument === doc.filename ? (
                            <LoaderCircle
                              size={16}
                              className="upload-spinner"
                            />
                          ) : (
                            <Trash2 size={16} />
                          )}

                          {deletingDocument === doc.filename
                            ? "Deleting..."
                            : "Delete"}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        )}

        {/* ================= SETTINGS ================= */}

        {activePage === "Settings" && (
          <section className="content-page">
            <div className="page-intro">
              <div>
                <span className="page-eyebrow">PREFERENCES</span>
                <h1>Settings</h1>
                <p>Manage your DocuMind workspace.</p>
              </div>
            </div>

            <div className="dashboard-panel settings-panel">
              <div className="settings-heading">
                <div className="settings-icon">
                  <User size={21} />
                </div>

                <div>
                  <h2>Workspace Profile</h2>
                  <p>Personal workspace</p>
                </div>
              </div>

              <div className="settings-row">
                <span>Name</span>
                <strong>{user.name}</strong>
              </div>

              <div className="settings-row">
                <span>Email</span>
                <strong>{user.email}</strong>
              </div>

              <div className="settings-row">
                <span>Application</span>
                <strong>DocuMind</strong>
              </div>

              <div className="settings-row">
                <span>AI document assistant</span>
                <strong className="settings-active">
                  <span className="status-dot"></span>
                  Available
                </strong>
              </div>

              <div className="settings-row">
                <span>Account</span>
                <button
                  className="document-action-button danger"
                  onClick={handleLogout}
                >
                  <LogOut size={16} />
                  Logout
                </button>
              </div>
            </div>
          </section>
        )}
      </main>

      {/* DOCUMENT CHATS MODAL */}
{showDocumentChats && (
  <div
    className="document-chats-overlay"
    onClick={() => setShowDocumentChats(false)}
  >
    <div
      className="document-chats-modal"
      onClick={(e) => e.stopPropagation()}
    >
      <div className="document-chats-header">
        <div>
          <h2>Document Conversations</h2>
          <p>{selectedChatDocument}</p>
        </div>

        <button
          className="document-chats-close"
          onClick={() => setShowDocumentChats(false)}
        >
          ×
        </button>
      </div>

      <div className="document-chat-list">

        {loadingDocumentChats ? (
          <p className="document-chat-message">
            Loading conversations...
          </p>
        ) : documentChatsError ? (
          <p className="document-chat-error">
            {documentChatsError}
          </p>
        ) : documentChats.length === 0 ? (
          <p className="document-chat-message">
            No previous conversations found for this document.
          </p>
        ) : (
          documentChats.map((chat) => (
            <div
              className="document-chat-item"
              key={chat.id}
            >
              <div className="document-chat-details">
                <h3>
                  {chat.title || "Document Conversation"}
                </h3>

                <p>
                  {chat.created_at
                    ? new Date(chat.created_at).toLocaleString()
                    : "Previous conversation"}
                </p>
              </div>

              <button
                className="document-chat-open"
                onClick={async () => {
                  await openConversation(chat);
                  setShowDocumentChats(false);
                }}
              >
                Open
              </button>
            </div>
          ))
        )}

      </div>

      <div className="document-chats-footer">
        <button
          className="document-chat-new"
          onClick={() => {
            setSelectedDocuments([selectedChatDocument]);
            handleNewChat();
            setShowDocumentChats(false);
          }}
        >
          + New Chat with this PDF
        </button>
      </div>

    </div>
  </div>
)}


{/* ================= SMART NOTES MODAL ================= */}
{showNotesModal && (
  <div
    className="summary-overlay"
    onClick={() => setShowNotesModal(false)}
  >
    <div
      className="summary-modal"
      onClick={(event) => event.stopPropagation()}
    >
      <div className="summary-header">
        <div>
          <span className="page-eyebrow">
            DOCUMIND AI · STUDY MODE
          </span>
          <h2>Smart Notes</h2>
          <p>{notesFilename}</p>
        </div>

        <div className="smart-notes-header-actions">
          {smartNotes && (
            <button
              className="document-action-button"
              onClick={handleDownloadSmartNotes}
            >
              <Download size={16} />
              Download Notes
            </button>
          )}

          <button
            className="summary-close"
            onClick={() => setShowNotesModal(false)}
          >
            ×
          </button>
        </div>
      </div>

      <div className="summary-content">
        {notesLoading && (
          <div className="page-loading">
            <LoaderCircle size={20} className="upload-spinner" />
            Generating your study notes. This may take a moment...
          </div>
        )}

        {notesError && (
          <div className="chat-error">
            <AlertCircle size={16} />
            {notesError}
          </div>
        )}

        {smartNotes && (
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {smartNotes}
          </ReactMarkdown>
        )}

        {!notesLoading && !notesError && !smartNotes && (
          <p>No notes available.</p>
        )}
      </div>
    </div>
  </div>
)}

{/* ================= AI QUIZ MODAL ================= */}
{showQuizModal && (
  <div className="summary-overlay">
    <div className="summary-modal quiz-modal">

      {/* Quiz Header */}
      <div className="summary-header">
        <div>
          <span className="page-eyebrow">
            DOCUMIND AI · STUDY MODE
          </span>
          <h2>AI Quiz Generator</h2>
        </div>

        <button
          className="close-button"
          onClick={() => setShowQuizModal(false)}
        >
          ×
        </button>
      </div>

      {/* ================= QUIZ SETUP ================= */}
      {!quizData ? (
        <div className="quiz-setup">

          <div className="quiz-setup-heading">
            <span className="quiz-setup-icon">
              <BrainCircuit size={25} />
            </span>

            <h3>Create Your AI Quiz</h3>

            <p>
              Test your understanding with questions generated
              directly from your uploaded document.
            </p>
          </div>

          <div className="quiz-document-card">
            <div className="quiz-document-icon">
              <FileText size={22} />
            </div>

            <div className="quiz-document-info">
              <span>SELECTED DOCUMENT</span>
              <strong>{quizFilename}</strong>
            </div>
          </div>

          <div className="quiz-field-group">
            <label>Difficulty Level</label>

            <div className="quiz-difficulty-options">
              {[
                {
                  value: "Easy",
                  description: "Basic concepts",
                  icon: "🌱"
                },
                {
                  value: "Medium",
                  description: "Concept understanding",
                  icon: "🎯"
                },
                {
                  value: "Hard",
                  description: "Advanced concepts",
                  icon: "🔥"
                }
              ].map((level) => (
                <button
                  type="button"
                  key={level.value}
                  className={`quiz-difficulty-card ${
                    quizDifficulty === level.value ? "active" : ""
                  }`}
                  onClick={() => setQuizDifficulty(level.value)}
                >
                  <span>{level.icon}</span>
                  <strong>{level.value}</strong>
                  <small>{level.description}</small>

                  {quizDifficulty === level.value && (
                    <span className="quiz-selected-indicator">
                      ✓
                    </span>
                  )}
                </button>
              ))}
            </div>
          </div>

          <div className="quiz-field-group">
            <label>Number of Questions</label>

            <div className="quiz-count-options">
              {[5, 10, 15, 20].map((count) => (
                <button
                  type="button"
                  key={count}
                  className={`quiz-count-button ${
                    quizQuestionCount === count ? "active" : ""
                  }`}
                  onClick={() => setQuizQuestionCount(count)}
                >
                  {count}
                </button>
              ))}
            </div>

            <p className="quiz-field-hint">
              Choose between 5 and 20 questions.
            </p>
          </div>

          {quizError && (
            <p className="error-message">{quizError}</p>
          )}

          <button
            className="primary-button quiz-generate-button"
            onClick={() => handleGenerateQuiz(quizFilename)}
            disabled={quizLoading}
          >
            {quizLoading ? (
              <>
                <span className="quiz-loading-spinner"></span>
                Generating Your Quiz...
              </>
            ) : (
              <>
                <BrainCircuit size={18} />
                Generate Quiz
              </>
            )}
          </button>

          <p className="quiz-privacy-note">
            <span>✦</span> Questions are generated from your selected PDF.
          </p>

        </div>

      ) : (

        <div className="quiz-content">

          {/* ================= QUESTION SCREEN ================= */}
          {!quizSubmitted ? (
            <>
              <div className="quiz-taking-header">
                <div>
                  <span className="quiz-eyebrow">
                    KNOWLEDGE CHECK
                  </span>
                  <h3>Test Your Understanding</h3>
                </div>

                <span className="quiz-level-badge">
                  {quizData.difficulty} Level
                </span>
              </div>

              {/* Progress Information */}
              <div className="quiz-progress-info">
                <span>
                  Question {quizCurrentIndex + 1} of{" "}
                  {quizData.questions.length}
                </span>

                <span>
                  {Object.keys(quizAnswers).length} /{" "}
                  {quizData.questions.length} Answered
                </span>
              </div>

              {/* Progress Bar */}
              <div className="quiz-progress-track">
                <div
                  className="quiz-progress-fill"
                  style={{
                    width: `${
                      ((quizCurrentIndex + 1) /
                        quizData.questions.length) * 100
                    }%`
                  }}
                />
              </div>

              {/* Question Card */}
              <div className="quiz-question-card">
                <span className="quiz-question-number">
                  QUESTION {quizCurrentIndex + 1}
                </span>

                <h3>
                  {quizData.questions[quizCurrentIndex].question}
                </h3>

                {/* Answer Options */}
                <div className="quiz-options">
                  {["A", "B", "C", "D"].map((optionLetter) => {
                    const currentQuestion =
                      quizData.questions[quizCurrentIndex];

                    return (
                      <button
                        type="button"
                        key={optionLetter}
                        className={`quiz-option ${
                          quizAnswers[currentQuestion.id] === optionLetter
                            ? "selected"
                            : ""
                        }`}
                        onClick={() =>
                          handleQuizAnswer(
                            currentQuestion.id,
                            optionLetter
                          )
                        }
                      >
                        <span className="quiz-option-letter">
                          {optionLetter}
                        </span>

                        <span className="quiz-option-text">
                          {currentQuestion.options[optionLetter]}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Question Number Navigation */}
              <div className="quiz-question-index">
                {quizData.questions.map((question, index) => (
                  <button
                    type="button"
                    key={question.id}
                    className={`quiz-index-button ${
                      quizCurrentIndex === index ? "current" : ""
                    } ${
                      quizAnswers[question.id] ? "answered" : ""
                    }`}
                    onClick={() => setQuizCurrentIndex(index)}
                    title={`Go to question ${index + 1}`}
                  >
                    {index + 1}
                  </button>
                ))}
              </div>

              {/* Previous / Next / Submit */}
              <div className="quiz-navigation">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={handlePreviousQuestion}
                  disabled={quizCurrentIndex === 0}
                >
                  Previous
                </button>

                {quizCurrentIndex < quizData.questions.length - 1 ? (
                  <button
                    type="button"
                    className="primary-button"
                    onClick={handleNextQuestion}
                  >
                    Next Question
                  </button>
                ) : (
                  <button
  type="button"
  className="primary-button"
  onClick={() => setShowSubmitConfirmation(true)}
  disabled={
    !quizData.questions.every(
      (question) => quizAnswers[question.id]
    )
  }
>
  Submit Quiz
</button>
                )}
              </div>

              <p className="quiz-answered-count">
                {Object.keys(quizAnswers).length} of{" "}
                {quizData.questions.length} questions answered
              </p>
            </>

          ) : (

            /* ================= QUIZ RESULTS ================= */
<div className="quiz-results">

  <div className="quiz-results-header">
    <div className="quiz-success-icon">✓</div>
    <h2>Quiz Completed!</h2>
    <p>Here is your performance summary.</p>
  </div>

  <div className="quiz-score-card">

  <div
    className="quiz-score-circle"
    style={{
      "--score-progress": `${
        (calculateQuizScore() / quizData.questions.length) * 100
      }%`
    }}
  >
    <div className="quiz-score-inner">
      <h2>
        {Math.round(
          (calculateQuizScore() / quizData.questions.length) * 100
        )}%
      </h2>
      <span>Overall Score</span>
    </div>
  </div>

  <div className="quiz-score-number">
    {calculateQuizScore()}
    <span> / {quizData.questions.length}</span>
  </div>

  <p>Correct Answers</p>

  <p className="quiz-performance-message">
    {(() => {
      const percentage =
        (calculateQuizScore() / quizData.questions.length) * 100;

      if (percentage >= 90) return "Excellent! Outstanding performance!";
      if (percentage >= 75) return "Great job! You have a strong understanding.";
      if (percentage >= 60) return "Good effort! Keep practising.";
      if (percentage >= 40) return "You're improving. Revise the concepts and try again.";
      return "Keep learning! Review the explanations and try again.";
    })()}
  </p>

</div>

  <div className="quiz-statistics">
    <div className="quiz-stat-card">
      <span className="stat-icon correct-icon">✓</span>
      <h3>{calculateQuizScore()}</h3>
      <p>Correct Answers</p>
    </div>

    <div className="quiz-stat-card">
      <span className="stat-icon incorrect-icon">✕</span>
      <h3>
        {quizData.questions.length - calculateQuizScore()}
      </h3>
      <p>Incorrect Answers</p>
    </div>
  </div>

  <div className="quiz-review-header">
    <h3>Answer Review</h3>
    <p>
      Review your answers and understand the correct concepts.
    </p>
  </div>

  {quizData.questions.map((question, index) => {
    const userAnswer = quizAnswers[question.id];
    const isCorrect =
      userAnswer === question.correct_answer;

    return (
      <div
        className={`quiz-review-item ${
          isCorrect
            ? "answer-correct"
            : "answer-incorrect"
        }`}
        key={question.id}
      >
        <div className="review-question-heading">
          <span>Question {index + 1}</span>

          <span
            className={`review-status ${
              isCorrect
                ? "status-correct"
                : "status-incorrect"
            }`}
          >
            {isCorrect ? "Correct" : "Incorrect"}
          </span>
        </div>

        <h4>{question.question}</h4>

        <div
          className={`review-answer ${
            isCorrect
              ? "user-correct"
              : "user-incorrect"
          }`}
        >
          <strong>Your Answer</strong>
          <p>
            {userAnswer
              ? `${userAnswer}. ${question.options[userAnswer]}`
              : "Not answered"}
          </p>
        </div>

        {!isCorrect && (
          <div className="review-answer user-correct">
            <strong>Correct Answer</strong>
            <p>
              {question.correct_answer}.{" "}
              {question.options[question.correct_answer]}
            </p>
          </div>
        )}

        <div className="review-explanation">
          <strong>Explanation</strong>
          <p>{question.explanation}</p>
          <span>Source: Page {question.page}</span>
        </div>
      </div>
    );
  })}

  <div className="quiz-result-actions">

    <button
      type="button"
      className="secondary-button"
      onClick={() => {
        setShowQuizModal(false);
        setShowSubmitConfirmation(false);
      }}
    >
      Close
    </button>

    <button
      type="button"
      className="secondary-button"
      onClick={() => {
        setQuizAnswers({});
        setQuizSubmitted(false);
        setQuizCurrentIndex(0);
        setShowSubmitConfirmation(false);
      }}
    >
      <span>↻</span> Retake Quiz
    </button>

    <button
      type="button"
      className="primary-button"
      onClick={() => {
        setQuizData(null);
        setQuizAnswers({});
        setQuizSubmitted(false);
        setQuizCurrentIndex(0);
        setQuizError("");
        setShowSubmitConfirmation(false);
      }}
    >
      <BrainCircuit size={17} />
      Generate Another Quiz
    </button>

  </div>

</div>
          )}
        </div>
      )}
      {/* ================= SUBMIT CONFIRMATION ================= */}

{showSubmitConfirmation && (
  <div className="quiz-confirm-overlay">
    <div className="quiz-confirm-box">
      <div className="quiz-confirm-icon">
        <BrainCircuit size={27} />
      </div>

      <h3>Submit your quiz?</h3>

      <p>
        You're about to finish this quiz.
        Once submitted, you'll be able to view your score
        and review your answers.
      </p>

      <div className="quiz-confirm-actions">
        <button
          type="button"
          className="secondary-button"
          onClick={() => setShowSubmitConfirmation(false)}
        >
          Go Back
        </button>

        <button
          type="button"
          className="primary-button"
          onClick={() => {
            handleSubmitQuiz();
            setShowSubmitConfirmation(false);
          }}
        >
          Submit Quiz
        </button>
      </div>
    </div>
  </div>
)}
    </div>
  </div>
)}

      {/* ================= PDF PREVIEW MODAL ================= */}

      {previewDocument && (
        <div
          className="preview-overlay"
          onClick={closePDFPreview}
        >
          <div
            className="preview-modal"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="preview-header">
              <div className="preview-title">
                <FileText size={20} />

                <div>
                  <h3>PDF Preview</h3>
                  <p>{previewDocument}</p>
                </div>
              </div>

              <button
                className="preview-close"
                onClick={closePDFPreview}
                title="Close preview"
              >
                <X size={20} />
              </button>
            </div>

            <div className="preview-body">
              {previewLoading ? (
                <div className="preview-error">
                  <LoaderCircle
                    size={32}
                    className="upload-spinner"
                  />
                  <h3>Loading PDF preview...</h3>
                </div>
              ) : previewError ? (
                <div className="preview-error">
                  <AlertCircle size={32} />
                  <h3>Unable to display PDF</h3>
                  <p>{previewError}</p>
                </div>
              ) : previewURL ? (
                
<Document
  file={previewURL}
  loading={<p>Loading PDF...</p>}
  onLoadSuccess={({ numPages }) => {
    setPreviewNumPages(numPages);
  }}
  onLoadError={(error) => {
    console.error("PDF rendering error:", error);
    setPreviewError("Unable to render this PDF.");
  }}
>
  {Array.from(
    { length: previewNumPages },
    (_, index) => (
      <Page
        key={`page_${index + 1}`}
        pageNumber={index + 1}
        width={750}
        renderTextLayer={true}
        renderAnnotationLayer={false}
        customTextRenderer={({ str }) => {
          const normalize = (value) =>
            value.toLowerCase().replace(/\s+/g, " ").trim();

          const source = normalize(previewText);
          const currentText = normalize(str);

          const escapedText = str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

          if (
            currentText.length > 3 &&
            source.includes(currentText)
          ) {
            return `<mark class="pdf-source-highlight">${escapedText}</mark>`;
          }

          return escapedText;
        }}
      />
    )
  )}
</Document>

              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
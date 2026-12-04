import sqlite3
from pathlib import Path


# Database file location
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "documind.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# ================= DATABASE INITIALIZATION =================

def create_tables():

    connection = get_connection()
    cursor = connection.cursor()

    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            hashed_password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            total_pages INTEGER DEFAULT 0,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id)
                REFERENCES users(id)
                ON DELETE CASCADE,

            UNIQUE(user_id, filename)
        )
    """)

    # Separate conversations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'New Chat',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    # Documents selected for each conversation
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversation_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            filename TEXT NOT NULL,

            FOREIGN KEY (conversation_id)
                REFERENCES conversations(id)
                ON DELETE CASCADE,

            UNIQUE(conversation_id, filename)
        )
    """)

    # Chat history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            sources TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Existing chat history migration
    columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(chat_history)"
        ).fetchall()
    ]

    if "user_id" not in columns:
        cursor.execute("""
            ALTER TABLE chat_history
            ADD COLUMN user_id INTEGER
            REFERENCES users(id) ON DELETE CASCADE
        """)

    if "conversation_id" not in columns:
        cursor.execute("""
            ALTER TABLE chat_history
            ADD COLUMN conversation_id INTEGER
            REFERENCES conversations(id) ON DELETE CASCADE
        """)

    # Indexes
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_documents_user
        ON documents(user_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_chat_user_filename
        ON chat_history(user_id, filename)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_chat_conversation
        ON chat_history(conversation_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conversations_user
        ON conversations(user_id, updated_at)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conversation_documents
        ON conversation_documents(conversation_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_email
        ON users(email)
    """)

    connection.commit()
    connection.close()


# ================= USER FUNCTIONS =================

def create_user(name, email, hashed_password):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO users (name, email, hashed_password)
            VALUES (?, ?, ?)
        """, (name, email, hashed_password))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


def get_user_by_email(email):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM users
            WHERE email = ?
        """, (email,))

        user = cursor.fetchone()

        return dict(user) if user else None

    finally:
        connection.close()


def get_user_by_id(user_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id, name, email, created_at
            FROM users
            WHERE id = ?
        """, (user_id,))

        user = cursor.fetchone()

        return dict(user) if user else None

    finally:
        connection.close()


# ================= DOCUMENT FUNCTIONS =================

def save_document(user_id, filename, file_path, total_pages):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO documents
            (user_id, filename, file_path, total_pages)
            VALUES (?, ?, ?, ?)

            ON CONFLICT(user_id, filename)
            DO UPDATE SET
                file_path = excluded.file_path,
                total_pages = excluded.total_pages,
                uploaded_at = CURRENT_TIMESTAMP
        """, (user_id, filename, file_path, total_pages))

        connection.commit()

    finally:
        connection.close()


def get_user_documents(user_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM documents
            WHERE user_id = ?
            ORDER BY uploaded_at DESC
        """, (user_id,))

        return [
            dict(document)
            for document in cursor.fetchall()
        ]

    finally:
        connection.close()


def get_user_document(user_id, filename):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM documents
            WHERE user_id = ? AND filename = ?
        """, (user_id, filename))

        document = cursor.fetchone()

        return dict(document) if document else None

    finally:
        connection.close()


def delete_user_document(user_id, filename):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM documents
            WHERE user_id = ? AND filename = ?
        """, (user_id, filename))

        connection.commit()

        return cursor.rowcount

    finally:
        connection.close()


# ================= CONVERSATION FUNCTIONS =================

def create_conversation(user_id, title="New Chat", filenames=None):

    filenames = list(dict.fromkeys(filenames or []))

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Verify that all selected documents belong to this user
        for filename in filenames:

            cursor.execute("""
                SELECT id
                FROM documents
                WHERE user_id = ? AND filename = ?
            """, (user_id, filename))

            if not cursor.fetchone():
                raise ValueError(
                    f"Document not found or access denied: {filename}"
                )

        cursor.execute("""
            INSERT INTO conversations (user_id, title)
            VALUES (?, ?)
        """, (user_id, title))

        conversation_id = cursor.lastrowid

        for filename in filenames:

            cursor.execute("""
                INSERT INTO conversation_documents
                (conversation_id, filename)
                VALUES (?, ?)
            """, (conversation_id, filename))

        connection.commit()

        return conversation_id

    finally:
        connection.close()


def get_user_conversation(user_id, conversation_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM conversations
            WHERE id = ? AND user_id = ?
        """, (conversation_id, user_id))

        conversation = cursor.fetchone()

        if not conversation:
            return None

        result = dict(conversation)

        cursor.execute("""
            SELECT filename
            FROM conversation_documents
            WHERE conversation_id = ?
            ORDER BY id ASC
        """, (conversation_id,))

        result["documents"] = [
            row["filename"]
            for row in cursor.fetchall()
        ]

        return result

    finally:
        connection.close()


def get_user_conversations(user_id, search_text=""):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        search_pattern = f"%{search_text.strip()}%"

        cursor.execute("""
            SELECT *
            FROM conversations c
            WHERE c.user_id = ?
            AND (
                ? = ''
                OR c.title LIKE ?
                OR EXISTS (
                    SELECT 1
                    FROM chat_history ch
                    WHERE ch.conversation_id = c.id
                    AND ch.user_id = c.user_id
                    AND (
                        ch.question LIKE ?
                        OR ch.answer LIKE ?
                    )
                )
            )
            ORDER BY c.updated_at DESC, c.id DESC
        """, (
            user_id,
            search_text.strip(),
            search_pattern,
            search_pattern,
            search_pattern
        ))

        conversations = [
            dict(row)
            for row in cursor.fetchall()
        ]

        for conversation in conversations:

            cursor.execute("""
                SELECT filename
                FROM conversation_documents
                WHERE conversation_id = ?
                ORDER BY id ASC
            """, (conversation["id"],))

            conversation["documents"] = [
                row["filename"]
                for row in cursor.fetchall()
            ]

            cursor.execute("""
                SELECT question
                FROM chat_history
                WHERE conversation_id = ?
                ORDER BY id ASC
                LIMIT 1
            """, (conversation["id"],))

            first_message = cursor.fetchone()

            if first_message and conversation["title"] == "New Chat":
                conversation["title"] = first_message["question"][:60]

        return conversations

    finally:
        connection.close()

def update_conversation_documents(
    user_id,
    conversation_id,
    filenames
):

    filenames = list(dict.fromkeys(filenames or []))

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT id
            FROM conversations
            WHERE id = ? AND user_id = ?
        """, (conversation_id, user_id))

        if not cursor.fetchone():
            raise ValueError("Conversation not found.")

        # Verify ownership of every document
        for filename in filenames:

            cursor.execute("""
                SELECT id
                FROM documents
                WHERE user_id = ? AND filename = ?
            """, (user_id, filename))

            if not cursor.fetchone():
                raise ValueError(
                    f"Document not found or access denied: {filename}"
                )

        cursor.execute("""
            DELETE FROM conversation_documents
            WHERE conversation_id = ?
        """, (conversation_id,))

        for filename in filenames:

            cursor.execute("""
                INSERT INTO conversation_documents
                (conversation_id, filename)
                VALUES (?, ?)
            """, (conversation_id, filename))

        connection.commit()

    finally:
        connection.close()


def update_conversation_title(user_id, conversation_id, title):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE conversations
            SET title = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
        """, (title, conversation_id, user_id))

        connection.commit()

        return cursor.rowcount

    finally:
        connection.close()


def delete_conversation(user_id, conversation_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM conversations
            WHERE id = ? AND user_id = ?
        """, (conversation_id, user_id))

        connection.commit()

        return cursor.rowcount

    finally:
        connection.close()


def detach_document_from_conversations(user_id, filename):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM conversation_documents
            WHERE filename = ?
            AND conversation_id IN (
                SELECT id
                FROM conversations
                WHERE user_id = ?
            )
        """, (filename, user_id))

        connection.commit()

        return cursor.rowcount

    finally:
        connection.close()

def get_conversations_using_document(user_id, filename):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT c.id, c.title
            FROM conversations c
            INNER JOIN conversation_documents cd
                ON c.id = cd.conversation_id
            WHERE c.user_id = ?
            AND cd.filename = ?
            ORDER BY c.updated_at DESC
        """, (user_id, filename))

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:
        connection.close()


# ================= CHAT HISTORY FUNCTIONS =================

def save_chat(
    filename,
    question,
    answer,
    sources,
    user_id=None,
    conversation_id=None
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if conversation_id is not None:

            cursor.execute("""
                SELECT id
                FROM conversations
                WHERE id = ? AND user_id = ?
            """, (conversation_id, user_id))

            if not cursor.fetchone():
                raise ValueError("Invalid conversation.")

        cursor.execute("""
            INSERT INTO chat_history
            (user_id, conversation_id, filename, question, answer, sources)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            conversation_id,
            filename,
            question,
            answer,
            sources
        ))

        if conversation_id is not None:

            cursor.execute("""
                UPDATE conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
            """, (conversation_id, user_id))

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


def get_chat_history(
    filename=None,
    user_id=None,
    conversation_id=None
):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if conversation_id is not None:

            cursor.execute("""
                SELECT *
                FROM chat_history
                WHERE conversation_id = ?
                AND user_id = ?
                ORDER BY id ASC
            """, (conversation_id, user_id))

        elif user_id is not None:

            cursor.execute("""
                SELECT *
                FROM chat_history
                WHERE filename = ? AND user_id = ?
                ORDER BY id ASC
            """, (filename, user_id))

        else:

            cursor.execute("""
                SELECT *
                FROM chat_history
                WHERE filename = ?
                ORDER BY id ASC
            """, (filename,))

        return [
            dict(record)
            for record in cursor.fetchall()
        ]

    finally:
        connection.close()


def delete_conversation_history(user_id, conversation_id):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM chat_history
            WHERE conversation_id = ?
            AND user_id = ?
        """, (conversation_id, user_id))

        connection.commit()

        return cursor.rowcount

    finally:
        connection.close()

def search_user_conversations(user_id, search_text):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        search_pattern = f"%{search_text.strip()}%"

        cursor.execute("""
            SELECT DISTINCT
                c.id,
                CASE
                    WHEN c.title = 'New Chat' THEN
                        COALESCE(
                            (
                                SELECT question
                                FROM chat_history
                                WHERE conversation_id = c.id
                                AND user_id = c.user_id
                                ORDER BY id ASC
                                LIMIT 1
                            ),
                            c.title
                        )
                    ELSE c.title
                END AS title,
                c.created_at,
                c.updated_at
            FROM conversations c
            LEFT JOIN chat_history ch
                ON c.id = ch.conversation_id
                AND ch.user_id = c.user_id
            WHERE c.user_id = ?
            AND (
                c.title LIKE ? COLLATE NOCASE
                OR ch.question LIKE ? COLLATE NOCASE
                OR ch.answer LIKE ? COLLATE NOCASE
            )
            ORDER BY c.updated_at DESC, c.id DESC
        """, (
            user_id,
            search_pattern,
            search_pattern,
            search_pattern
        ))

        conversations = [
            dict(row)
            for row in cursor.fetchall()
        ]

        for conversation in conversations:

            cursor.execute("""
                SELECT filename
                FROM conversation_documents
                WHERE conversation_id = ?
                ORDER BY id ASC
            """, (conversation["id"],))

            conversation["documents"] = [
                row["filename"]
                for row in cursor.fetchall()
            ]

        return conversations

    finally:
        connection.close()
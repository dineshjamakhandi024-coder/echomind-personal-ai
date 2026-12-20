"""SQLite persistence layer with strict per-user isolation."""

from contextlib import contextmanager
from typing import Any, Iterator
import json
import sqlite3
import time
import uuid

from . import config


def _connect(db_path=None) -> sqlite3.Connection:
    resolved = db_path or config.DB_PATH
    conn = sqlite3.connect(str(resolved), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 30000;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


@contextmanager
def get_db(db_path=None) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None) -> None:
    with get_db(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                last_active_at INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS password_resets (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                page_count INTEGER NOT NULL,
                chunk_count INTEGER NOT NULL,
                status TEXT NOT NULL,
                warning TEXT,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS document_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                page_number INTEGER NOT NULL,
                heading TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding_blob BLOB NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id TEXT PRIMARY KEY,
                memory_enabled INTEGER NOT NULL DEFAULT 1,
                offline_mode INTEGER NOT NULL DEFAULT 0,
                preferred_model TEXT NOT NULL DEFAULT '',
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_memories (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                category TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding_blob BLOB,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_topics (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                level TEXT NOT NULL,
                mode TEXT NOT NULL,
                sessions_count INTEGER NOT NULL DEFAULT 1,
                last_studied_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_notes (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                level TEXT NOT NULL,
                content_markdown TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_quizzes (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                question_type TEXT NOT NULL,
                questions_json TEXT NOT NULL,
                answers_json TEXT,
                score INTEGER NOT NULL DEFAULT 0,
                total INTEGER NOT NULL DEFAULT 0,
                submitted INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                submitted_at INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_plans (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                plan_summary TEXT NOT NULL,
                practice_questions_json TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS study_tasks (
                id TEXT PRIMARY KEY,
                plan_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                day_label TEXT NOT NULL,
                target_date TEXT NOT NULL,
                task_text TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                sort_order INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (plan_id) REFERENCES study_plans(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS generated_files (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                conversation_id TEXT,
                file_type TEXT NOT NULL CHECK(file_type IN ('pptx', 'pdf', 'docx', 'xlsx')),
                filename TEXT NOT NULL,
                display_name TEXT NOT NULL,
                storage_path TEXT NOT NULL,
                title TEXT NOT NULL,
                slide_count INTEGER NOT NULL DEFAULT 0,
                page_count INTEGER NOT NULL DEFAULT 0,
                file_size INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS knowledge_documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                source_name TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                char_count INTEGER NOT NULL DEFAULT 0,
                byte_size INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'indexed',
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kb_doc_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                section TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding_blob BLOB NOT NULL,
                FOREIGN KEY (kb_doc_id) REFERENCES knowledge_documents(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS knowledge_jobs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                job_type TEXT NOT NULL,
                label TEXT NOT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL,
                total_items INTEGER NOT NULL DEFAULT 0,
                processed_items INTEGER NOT NULL DEFAULT 0,
                cursor_offset INTEGER NOT NULL DEFAULT 0,
                batch_size INTEGER NOT NULL DEFAULT 8,
                payload_json TEXT NOT NULL DEFAULT '{}',
                error_text TEXT NOT NULL DEFAULT '',
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS custom_assistants (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                instructions TEXT NOT NULL DEFAULT '',
                preferred_model TEXT NOT NULL DEFAULT '',
                doc_ids_json TEXT NOT NULL DEFAULT '[]',
                is_preset INTEGER NOT NULL DEFAULT 0,
                icon TEXT NOT NULL DEFAULT 'fa-robot',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                instructions TEXT NOT NULL DEFAULT '',
                doc_ids_json TEXT NOT NULL DEFAULT '[]',
                preferred_model TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS canvas_documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                project_id TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                doc_type TEXT NOT NULL DEFAULT 'document',
                language TEXT NOT NULL DEFAULT 'markdown',
                content TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sos_contacts (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                relationship TEXT NOT NULL DEFAULT '',
                phone_or_handle TEXT NOT NULL,
                channel_preference TEXT NOT NULL DEFAULT 'local_relay',
                priority INTEGER NOT NULL DEFAULT 1,
                is_selected INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sos_settings (
                user_id TEXT PRIMARY KEY,
                emergency_identifier TEXT NOT NULL DEFAULT '',
                emergency_message TEXT NOT NULL DEFAULT 'Emergency SOS activated. Please check on me immediately.',
                silent_default INTEGER NOT NULL DEFAULT 1,
                alarm_sound TEXT NOT NULL DEFAULT 'pulse',
                alarm_volume REAL NOT NULL DEFAULT 0.75,
                relay_endpoint TEXT NOT NULL DEFAULT '',
                sms_bridge_endpoint TEXT NOT NULL DEFAULT '',
                sms_gateway_mode TEXT NOT NULL DEFAULT 'android_http',
                sms_bridge_token TEXT NOT NULL DEFAULT '',
                allow_optional_online_future INTEGER NOT NULL DEFAULT 0,
                last_lat REAL,
                last_lng REAL,
                last_accuracy_m REAL,
                last_location_ts INTEGER NOT NULL DEFAULT 0,
                last_location_status TEXT NOT NULL DEFAULT 'unavailable',
                updated_at INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sos_events (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                trigger_source TEXT NOT NULL,
                countdown_status TEXT NOT NULL,
                cancellation_status TEXT NOT NULL,
                sos_activated INTEGER NOT NULL DEFAULT 0,
                is_test INTEGER NOT NULL DEFAULT 0,
                location_status TEXT NOT NULL DEFAULT 'unavailable',
                latitude REAL,
                longitude REAL,
                accuracy_m REAL,
                location_ts INTEGER NOT NULL DEFAULT 0,
                delivery_status TEXT NOT NULL DEFAULT 'local_only',
                channels_json TEXT NOT NULL DEFAULT '[]',
                alarm_status TEXT NOT NULL DEFAULT 'silent',
                notes TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sos_safety_timers (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                label TEXT NOT NULL DEFAULT 'Safe Journey Timer',
                duration_sec INTEGER NOT NULL,
                started_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                extended_count INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_conv_user_updated ON conversations(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_assistants_user ON custom_assistants(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_canvas_user ON canvas_documents(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sos_contacts_user ON sos_contacts(user_id, priority ASC, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sos_events_user ON sos_events(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sos_timers_user ON sos_safety_timers(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_kb_docs_user_cat ON knowledge_documents(user_id, category, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_kb_docs_hash ON knowledge_documents(user_id, content_hash);
            CREATE INDEX IF NOT EXISTS idx_kb_chunks_user_cat ON knowledge_chunks(user_id, category);
            CREATE INDEX IF NOT EXISTS idx_kb_chunks_doc ON knowledge_chunks(kb_doc_id, chunk_index ASC);
            CREATE INDEX IF NOT EXISTS idx_kb_jobs_user ON knowledge_jobs(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id, id ASC);
            CREATE INDEX IF NOT EXISTS idx_docs_user ON documents(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON document_chunks(document_id, chunk_index ASC);
            CREATE INDEX IF NOT EXISTS idx_chunks_user ON document_chunks(user_id, document_id);
            CREATE INDEX IF NOT EXISTS idx_memories_user ON user_memories(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_study_topics_user ON study_topics(user_id, last_studied_at DESC);
            CREATE INDEX IF NOT EXISTS idx_study_notes_user ON study_notes(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_study_quizzes_user ON study_quizzes(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_study_plans_user ON study_plans(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_study_tasks_plan ON study_tasks(plan_id, sort_order ASC);
            CREATE INDEX IF NOT EXISTS idx_gen_files_user ON generated_files(user_id, created_at DESC);
            """
        )
        # Migrate existing user_preferences cleanly if upgrading from prior schema
        pref_cols = {row["name"] for row in conn.execute("PRAGMA table_info(user_preferences)").fetchall()}
        if "offline_mode" not in pref_cols:
            conn.execute("ALTER TABLE user_preferences ADD COLUMN offline_mode INTEGER NOT NULL DEFAULT 0")
        if "preferred_model" not in pref_cols:
            conn.execute("ALTER TABLE user_preferences ADD COLUMN preferred_model TEXT NOT NULL DEFAULT ''")
        sos_contact_cols = {row["name"] for row in conn.execute("PRAGMA table_info(sos_contacts)").fetchall()}
        if "is_selected" not in sos_contact_cols:
            conn.execute("ALTER TABLE sos_contacts ADD COLUMN is_selected INTEGER NOT NULL DEFAULT 1")
        sos_set_cols = {row["name"] for row in conn.execute("PRAGMA table_info(sos_settings)").fetchall()}
        if "sms_gateway_mode" not in sos_set_cols:
            conn.execute("ALTER TABLE sos_settings ADD COLUMN sms_gateway_mode TEXT NOT NULL DEFAULT 'android_http'")
        if "sms_bridge_token" not in sos_set_cols:
            conn.execute("ALTER TABLE sos_settings ADD COLUMN sms_bridge_token TEXT NOT NULL DEFAULT ''")
        sess_cols = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "last_active_at" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN last_active_at INTEGER NOT NULL DEFAULT 0")
        conv_cols = {row["name"] for row in conn.execute("PRAGMA table_info(conversations)").fetchall()}
        if "created_at" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN created_at INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE conversations SET created_at = updated_at WHERE created_at = 0")
        if "summary" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN summary TEXT NOT NULL DEFAULT ''")
        if "summary_msg_count" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN summary_msg_count INTEGER NOT NULL DEFAULT 0")
        if "summary_updated_at" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN summary_updated_at INTEGER NOT NULL DEFAULT 0")
        if "project_id" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
        if "assistant_id" not in conv_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN assistant_id TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_project ON conversations(user_id, project_id, updated_at DESC)")
        msg_cols = {row["name"] for row in conn.execute("PRAGMA table_info(messages)").fetchall()}
        if "metadata_json" not in msg_cols:
            conn.execute("ALTER TABLE messages ADD COLUMN metadata_json TEXT")
        if "feedback" not in msg_cols:
            conn.execute("ALTER TABLE messages ADD COLUMN feedback TEXT NOT NULL DEFAULT ''")
        gen_tbl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='generated_files'"
        ).fetchone()
        if gen_tbl_row and "'xlsx'" not in str(gen_tbl_row["sql"] or ""):
            conn.executescript(
                """
                CREATE TABLE generated_files_new (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    conversation_id TEXT,
                    file_type TEXT NOT NULL CHECK(file_type IN ('pptx', 'pdf', 'docx', 'xlsx')),
                    filename TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    storage_path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    slide_count INTEGER NOT NULL DEFAULT 0,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    file_size INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                INSERT INTO generated_files_new
                SELECT id, user_id, conversation_id, file_type, filename, display_name,
                       storage_path, title, slide_count, page_count, file_size, created_at
                FROM generated_files;
                DROP TABLE generated_files;
                ALTER TABLE generated_files_new RENAME TO generated_files;
                CREATE INDEX IF NOT EXISTS idx_gen_files_user ON generated_files(user_id, created_at DESC);
                """
            )


def get_user_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT id, full_name, email, password_hash, created_at FROM users WHERE email = ?",
        (email.strip().lower(),),
    ).fetchone()


def create_user(conn: sqlite3.Connection, full_name: str, email: str, password_hash: str) -> dict[str, Any]:
    now = int(time.time())
    user_id = f"usr_{uuid.uuid4().hex[:16]}"
    norm_email = email.strip().lower()
    conn.execute(
        "INSERT INTO users (id, full_name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, full_name.strip(), norm_email, password_hash, now),
    )
    return {"id": user_id, "full_name": full_name.strip(), "email": norm_email, "created_at": now}


def create_session(conn: sqlite3.Connection, token_hash: str, user_id: str, ttl_sec: int) -> int:
    now = int(time.time())
    expires_at = now + ttl_sec
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at, last_active_at, created_at) VALUES (?, ?, ?, ?, ?)",
        (token_hash, user_id, expires_at, now, now),
    )
    return expires_at


def get_user_for_session(
    conn: sqlite3.Connection,
    token_hash: str,
    idle_timeout_sec: int = 1800,
) -> dict[str, Any] | None:
    now = int(time.time())
    row = conn.execute(
        """
        SELECT u.id, u.full_name, u.email, u.created_at AS user_created_at,
               s.expires_at, s.last_active_at, s.created_at AS session_created_at
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = ? AND s.expires_at > ?
        """,
        (token_hash, now),
    ).fetchone()
    if not row:
        return None

    last_active = int(row["last_active_at"] or row["session_created_at"] or now)
    if idle_timeout_sec > 0 and (now - last_active) > idle_timeout_sec:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        return None

    if (now - last_active) >= 10:
        conn.execute("UPDATE sessions SET last_active_at = ? WHERE token_hash = ?", (now, token_hash))
        last_active = now

    return {
        "id": row["id"],
        "name": row["full_name"],
        "email": row["email"],
        "createdAt": int(row["user_created_at"]) * 1000,
        "lastActiveAt": last_active * 1000,
        "sessionExpiresAt": int(row["expires_at"]) * 1000,
    }


def delete_all_user_sessions(conn: sqlite3.Connection, user_id: str) -> int:
    cur = conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    return int(cur.rowcount or 0)


def count_user_active_sessions(conn: sqlite3.Connection, user_id: str, idle_timeout_sec: int = 1800) -> int:
    now = int(time.time())
    min_active = now - max(60, idle_timeout_sec)
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt FROM sessions
        WHERE user_id = ? AND expires_at > ? AND (last_active_at = 0 OR last_active_at >= ?)
        """,
        (user_id, now, min_active),
    ).fetchone()
    return int(row["cnt"] if row else 0)


def delete_session(conn: sqlite3.Connection, token_hash: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def create_password_reset(conn: sqlite3.Connection, token_hash: str, user_id: str, ttl_sec: int = 1800) -> int:
    now = int(time.time())
    expires_at = now + ttl_sec
    conn.execute("DELETE FROM password_resets WHERE expires_at < ? OR user_id = ?", (now, user_id))
    conn.execute(
        "INSERT INTO password_resets (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (token_hash, user_id, expires_at, now),
    )
    return expires_at


def _serialize_message_row(m: sqlite3.Row) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": m["id"],
        "role": m["role"],
        "content": m["content"],
        "timestamp": m["created_at"] * 1000,
        "feedback": str(m["feedback"] or "") if "feedback" in m.keys() else "",
    }
    raw_meta = m["metadata_json"] if "metadata_json" in m.keys() else None
    if raw_meta:
        try:
            meta = json.loads(raw_meta)
            if isinstance(meta, dict):
                item.update(meta)
        except Exception:
            pass
    return item


def list_user_conversations(
    conn: sqlite3.Connection,
    user_id: str,
    search_query: str = "",
    project_id: str = "",
) -> list[dict[str, Any]]:
    clean_q = (search_query or "").strip().lower()
    clean_proj = (project_id or "").strip()
    sql = "SELECT id, title, summary, summary_updated_at, project_id, assistant_id, created_at, updated_at FROM conversations WHERE user_id = ?"
    params: list[Any] = [user_id]
    if clean_proj:
        sql += " AND project_id = ?"
        params.append(clean_proj)
    if clean_q:
        like_q = f"%{clean_q}%"
        sql += (
            " AND (LOWER(title) LIKE ? OR EXISTS ("
            "SELECT 1 FROM messages m WHERE m.conversation_id = conversations.id AND LOWER(m.content) LIKE ?"
            "))"
        )
        params.extend([like_q, like_q])
    sql += " ORDER BY updated_at DESC, rowid DESC"
    conv_rows = conn.execute(sql, tuple(params)).fetchall()
    results: list[dict[str, Any]] = []
    for conv in conv_rows:
        msg_rows = conn.execute(
            "SELECT id, role, content, metadata_json, feedback, created_at FROM messages WHERE conversation_id = ? ORDER BY id ASC",
            (conv["id"],),
        ).fetchall()
        created_ts = int(conv["created_at"] or conv["updated_at"]) * 1000
        results.append(
            {
                "id": conv["id"],
                "title": conv["title"],
                "summary": str(conv["summary"] or ""),
                "summaryUpdatedAt": int(conv["summary_updated_at"] or 0) * 1000,
                "projectId": str(conv["project_id"] or ""),
                "assistantId": str(conv["assistant_id"] or ""),
                "createdAt": created_ts,
                "updatedAt": int(conv["updated_at"]) * 1000,
                "messages": [_serialize_message_row(m) for m in msg_rows],
            }
        )
    return results


def create_user_conversation(
    conn: sqlite3.Connection,
    conversation_id: str,
    user_id: str,
    title: str = "New Chat",
    project_id: str = "",
    assistant_id: str = "",
) -> dict[str, Any]:
    now = int(time.time())
    clean_title = (title or "New Chat").strip()[:120] or "New Chat"
    clean_proj = (project_id or "").strip()[:120]
    clean_asst = (assistant_id or "").strip()[:120]
    existing = conn.execute(
        "SELECT id, user_id, title, created_at, updated_at FROM conversations WHERE id = ?",
        (conversation_id,),
    ).fetchone()
    if existing is not None:
        if str(existing["user_id"]) != user_id:
            raise PermissionError("Conversation belongs to a different user.")
        return get_user_conversation(conn, conversation_id, user_id)  # type: ignore[return-value]
    conn.execute(
        "INSERT INTO conversations (id, user_id, title, project_id, assistant_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (conversation_id, user_id, clean_title, clean_proj, clean_asst, now, now),
    )
    return {
        "id": conversation_id,
        "userId": user_id,
        "title": clean_title,
        "projectId": clean_proj,
        "assistantId": clean_asst,
        "createdAt": now * 1000,
        "updatedAt": now * 1000,
        "messages": [],
    }


def get_user_conversation(
    conn: sqlite3.Connection,
    conversation_id: str,
    user_id: str,
) -> dict[str, Any] | None:
    conv = conn.execute(
        "SELECT id, user_id, title, summary, summary_updated_at, project_id, assistant_id, created_at, updated_at FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    ).fetchone()
    if conv is None:
        return None
    msg_rows = conn.execute(
        "SELECT id, role, content, metadata_json, feedback, created_at FROM messages WHERE conversation_id = ? ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()
    created_ts = int(conv["created_at"] or conv["updated_at"]) * 1000
    return {
        "id": conv["id"],
        "userId": conv["user_id"],
        "title": conv["title"],
        "summary": str(conv["summary"] or ""),
        "summaryUpdatedAt": int(conv["summary_updated_at"] or 0) * 1000,
        "projectId": str(conv["project_id"] or ""),
        "assistantId": str(conv["assistant_id"] or ""),
        "createdAt": created_ts,
        "updatedAt": int(conv["updated_at"]) * 1000,
        "messages": [_serialize_message_row(m) for m in msg_rows],
    }


def get_conversation_owner(conn: sqlite3.Connection, conversation_id: str) -> str | None:
    row = conn.execute("SELECT user_id FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    return str(row["user_id"]) if row else None


def upsert_conversation(
    conn: sqlite3.Connection,
    conversation_id: str,
    user_id: str,
    title: str,
    project_id: str | None = None,
    assistant_id: str | None = None,
) -> str:
    now = int(time.time())
    row = conn.execute(
        "SELECT user_id, title, project_id, assistant_id FROM conversations WHERE id = ?",
        (conversation_id,),
    ).fetchone()
    if row is not None:
        if str(row["user_id"]) != user_id:
            raise PermissionError("Conversation belongs to a different user.")
        next_proj = str(row["project_id"] or "") if project_id is None else str(project_id).strip()[:120]
        next_asst = str(row["assistant_id"] or "") if assistant_id is None else str(assistant_id).strip()[:120]
        conn.execute(
            "UPDATE conversations SET updated_at = ?, project_id = ?, assistant_id = ? WHERE id = ? AND user_id = ?",
            (now, next_proj, next_asst, conversation_id, user_id),
        )
        return str(row["title"])
    conn.execute(
        "INSERT INTO conversations (id, user_id, title, project_id, assistant_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            conversation_id,
            user_id,
            title,
            str(project_id or "").strip()[:120],
            str(assistant_id or "").strip()[:120],
            now,
            now,
        ),
    )
    return title


def append_message(
    conn: sqlite3.Connection,
    conversation_id: str,
    role: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> int:
    now = int(time.time())
    meta_str = json.dumps(metadata) if metadata else None
    cur = conn.execute(
        "INSERT INTO messages (conversation_id, role, content, metadata_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (conversation_id, role, content, meta_str, now),
    )
    return int(cur.lastrowid or 0)


def get_conversation_summary_meta(conn: sqlite3.Connection, conversation_id: str, user_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT summary, summary_msg_count, summary_updated_at FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    ).fetchone()
    if not row:
        return {"summary": "", "summaryMsgCount": 0, "summaryUpdatedAt": 0}
    return {
        "summary": str(row["summary"] or ""),
        "summaryMsgCount": int(row["summary_msg_count"] or 0),
        "summaryUpdatedAt": int(row["summary_updated_at"] or 0) * 1000,
    }


def set_conversation_summary(
    conn: sqlite3.Connection,
    conversation_id: str,
    user_id: str,
    summary_text: str,
    msg_count: int,
) -> dict[str, Any] | None:
    now = int(time.time())
    cur = conn.execute(
        "UPDATE conversations SET summary = ?, summary_msg_count = ?, summary_updated_at = ? WHERE id = ? AND user_id = ?",
        (summary_text.strip(), int(msg_count), now, conversation_id, user_id),
    )
    if cur.rowcount == 0:
        return None
    return {"summary": summary_text.strip(), "summaryMsgCount": int(msg_count), "summaryUpdatedAt": now * 1000}


def set_message_feedback(
    conn: sqlite3.Connection,
    conversation_id: str,
    user_id: str,
    feedback: str,
    *,
    message_id: int | None = None,
    message_index: int | None = None,
) -> dict[str, Any] | None:
    owner = get_conversation_owner(conn, conversation_id)
    if owner != user_id:
        return None
    clean_fb = feedback if feedback in ("up", "down", "") else ""
    target_id = message_id
    if not target_id and message_index is not None and message_index >= 0:
        rows = conn.execute(
            "SELECT id FROM messages WHERE conversation_id = ? ORDER BY id ASC",
            (conversation_id,),
        ).fetchall()
        if message_index < len(rows):
            target_id = int(rows[message_index]["id"])
    if not target_id:
        return None
    cur = conn.execute(
        "UPDATE messages SET feedback = ? WHERE id = ? AND conversation_id = ?",
        (clean_fb, target_id, conversation_id),
    )
    if cur.rowcount == 0:
        return None
    return {"messageId": target_id, "feedback": clean_fb}


def get_conversation_messages(conn: sqlite3.Connection, conversation_id: str, user_id: str) -> list[dict[str, str]]:
    owner = get_conversation_owner(conn, conversation_id)
    if owner != user_id:
        return []
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def rename_user_conversation(conn: sqlite3.Connection, conversation_id: str, user_id: str, new_title: str) -> bool:
    clean_title = new_title.strip()[:120]
    if not clean_title:
        return False
    cur = conn.execute(
        "UPDATE conversations SET title = ? WHERE id = ? AND user_id = ?",
        (clean_title, conversation_id, user_id),
    )
    return cur.rowcount > 0


def delete_user_conversation(conn: sqlite3.Connection, conversation_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM conversations WHERE id = ? AND user_id = ?",
        (conversation_id, user_id),
    )
    return cur.rowcount > 0


def clear_user_conversations(conn: sqlite3.Connection, user_id: str) -> int:
    cur = conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
    return int(cur.rowcount or 0)


def list_user_conversation_summaries(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT c.id, c.title, c.updated_at, COUNT(m.id) AS msg_count
        FROM conversations c
        LEFT JOIN messages m ON m.conversation_id = c.id
        WHERE c.user_id = ?
        GROUP BY c.id
        ORDER BY c.updated_at DESC, c.rowid DESC
        """,
        (user_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "updatedAt": int(r["updated_at"]) * 1000,
            "messageCount": int(r["msg_count"] or 0),
        }
        for r in rows
    ]


def truncate_conversation_messages(conn: sqlite3.Connection, conversation_id: str, user_id: str, keep_count: int) -> None:
    if get_conversation_owner(conn, conversation_id) != user_id or keep_count < 0:
        return
    rows = conn.execute(
        "SELECT id FROM messages WHERE conversation_id = ? ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()
    if len(rows) > keep_count:
        cutoff_id = rows[keep_count]["id"]
        conn.execute(
            "DELETE FROM messages WHERE conversation_id = ? AND id >= ?",
            (conversation_id, cutoff_id),
        )


def create_document_with_chunks(
    conn: sqlite3.Connection,
    doc_id: str,
    user_id: str,
    filename: str,
    file_size: int,
    page_count: int,
    status: str,
    warning: str | None,
    chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO documents (id, user_id, filename, file_size, page_count, chunk_count, status, warning, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (doc_id, user_id, filename, file_size, page_count, len(chunks), status, warning, now),
    )
    conn.executemany(
        """
        INSERT INTO document_chunks (document_id, user_id, chunk_index, page_number, heading, content, embedding_blob)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                doc_id,
                user_id,
                idx,
                int(ch["page_number"]),
                str(ch["heading"]),
                str(ch["content"]),
                sqlite3.Binary(ch["embedding_blob"]),
            )
            for idx, ch in enumerate(chunks)
        ],
    )
    return {
        "id": doc_id,
        "filename": filename,
        "fileSize": file_size,
        "pageCount": page_count,
        "chunkCount": len(chunks),
        "status": status,
        "warning": warning,
        "createdAt": now * 1000,
    }


def list_user_documents(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, filename, file_size, page_count, chunk_count, status, warning, created_at
        FROM documents
        WHERE user_id = ?
        ORDER BY created_at DESC, rowid DESC
        """,
        (user_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "filename": r["filename"],
            "fileSize": r["file_size"],
            "pageCount": r["page_count"],
            "chunkCount": r["chunk_count"],
            "status": r["status"],
            "warning": r["warning"],
            "createdAt": r["created_at"] * 1000,
        }
        for r in rows
    ]


def get_user_chunks(conn: sqlite3.Connection, user_id: str, document_ids: list[str]) -> list[sqlite3.Row]:
    if not document_ids:
        return []
    placeholders = ",".join("?" for _ in document_ids)
    return conn.execute(
        f"""
        SELECT c.document_id, d.filename, c.chunk_index, c.page_number, c.heading, c.content, c.embedding_blob
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.user_id = ? AND d.user_id = ? AND c.document_id IN ({placeholders})
        ORDER BY d.created_at DESC, c.page_number ASC, c.chunk_index ASC
        """,
        (user_id, user_id, *document_ids),
    ).fetchall()


def delete_user_document(conn: sqlite3.Connection, document_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM documents WHERE id = ? AND user_id = ?",
        (document_id, user_id),
    )
    return cur.rowcount > 0


def clear_user_documents(conn: sqlite3.Connection, user_id: str) -> int:
    cur = conn.execute("DELETE FROM documents WHERE user_id = ?", (user_id,))
    return int(cur.rowcount or 0)


# -------------------------------------------------------------------------
# Per-User Long-Term Memory & Personalization Persistence
# -------------------------------------------------------------------------
def get_user_preferences(conn: sqlite3.Connection, user_id: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT memory_enabled, offline_mode, preferred_model FROM user_preferences WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return {"memoryEnabled": True, "offlineMode": False, "preferredModel": ""}
    return {
        "memoryEnabled": bool(row["memory_enabled"]),
        "offlineMode": bool(row["offline_mode"]),
        "preferredModel": str(row["preferred_model"] or ""),
    }


def set_offline_preferences(
    conn: sqlite3.Connection,
    user_id: str,
    offline_mode: bool | None = None,
    preferred_model: str | None = None,
) -> dict[str, Any]:
    now = int(time.time())
    cur = get_user_preferences(conn, user_id)
    new_offline = cur["offlineMode"] if offline_mode is None else bool(offline_mode)
    new_model = cur["preferredModel"] if preferred_model is None else str(preferred_model).strip()[:120]
    conn.execute(
        """
        INSERT INTO user_preferences (user_id, memory_enabled, offline_mode, preferred_model, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            offline_mode = excluded.offline_mode,
            preferred_model = excluded.preferred_model,
            updated_at = excluded.updated_at
        """,
        (user_id, 1 if cur["memoryEnabled"] else 0, 1 if new_offline else 0, new_model, now),
    )
    return {"memoryEnabled": cur["memoryEnabled"], "offlineMode": new_offline, "preferredModel": new_model}


def get_memory_enabled(conn: sqlite3.Connection, user_id: str) -> bool:
    row = conn.execute(
        "SELECT memory_enabled FROM user_preferences WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return True
    return bool(row["memory_enabled"])


def set_memory_enabled(conn: sqlite3.Connection, user_id: str, enabled: bool) -> bool:
    now = int(time.time())
    val = 1 if enabled else 0
    conn.execute(
        """
        INSERT INTO user_preferences (user_id, memory_enabled, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            memory_enabled = excluded.memory_enabled,
            updated_at = excluded.updated_at
        """,
        (user_id, val, now),
    )
    return bool(val)


def list_user_memories(
    conn: sqlite3.Connection,
    user_id: str,
    search_query: str = "",
    category: str = "",
) -> list[dict[str, Any]]:
    clauses = ["user_id = ?"]
    params: list[Any] = [user_id]
    clean_q = (search_query or "").strip().lower()
    clean_cat = (category or "").strip().lower()
    if clean_cat and clean_cat != "all":
        clauses.append("LOWER(category) = ?")
        params.append(clean_cat)
    if clean_q:
        clauses.append("LOWER(content) LIKE ?")
        params.append(f"%{clean_q}%")

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT id, category, content, created_at, updated_at
        FROM user_memories
        WHERE {where_sql}
        ORDER BY updated_at DESC, rowid DESC
        """,
        tuple(params),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "category": r["category"],
            "content": r["content"],
            "createdAt": r["created_at"] * 1000,
            "updatedAt": r["updated_at"] * 1000,
        }
        for r in rows
    ]


def get_user_memories_for_retrieval(conn: sqlite3.Connection, user_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT id, category, content, embedding_blob, created_at, updated_at
        FROM user_memories
        WHERE user_id = ?
        ORDER BY updated_at DESC, rowid DESC
        """,
        (user_id,),
    ).fetchall()


def create_user_memory(
    conn: sqlite3.Connection,
    memory_id: str,
    user_id: str,
    category: str,
    content: str,
    embedding_blob: bytes | None,
) -> dict[str, Any]:
    now = int(time.time())
    blob_param = sqlite3.Binary(embedding_blob) if embedding_blob is not None else None
    conn.execute(
        """
        INSERT INTO user_memories (id, user_id, category, content, embedding_blob, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (memory_id, user_id, category, content, blob_param, now, now),
    )
    return {
        "id": memory_id,
        "category": category,
        "content": content,
        "createdAt": now * 1000,
        "updatedAt": now * 1000,
    }


def update_user_memory(
    conn: sqlite3.Connection,
    memory_id: str,
    user_id: str,
    category: str | None,
    content: str,
    embedding_blob: bytes | None,
) -> dict[str, Any] | None:
    existing = conn.execute(
        "SELECT id, category, created_at FROM user_memories WHERE id = ? AND user_id = ?",
        (memory_id, user_id),
    ).fetchone()
    if existing is None:
        return None
    now = int(time.time())
    final_category = category or existing["category"]
    blob_param = sqlite3.Binary(embedding_blob) if embedding_blob is not None else None
    conn.execute(
        """
        UPDATE user_memories
        SET category = ?, content = ?, embedding_blob = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (final_category, content, blob_param, now, memory_id, user_id),
    )
    return {
        "id": memory_id,
        "category": final_category,
        "content": content,
        "createdAt": existing["created_at"] * 1000,
        "updatedAt": now * 1000,
    }


def delete_user_memory(conn: sqlite3.Connection, memory_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM user_memories WHERE id = ? AND user_id = ?",
        (memory_id, user_id),
    )
    return cur.rowcount > 0


def clear_user_memories(conn: sqlite3.Connection, user_id: str) -> int:
    cur = conn.execute("DELETE FROM user_memories WHERE user_id = ?", (user_id,))
    return int(cur.rowcount or 0)


def list_prior_conversation_turns(
    conn: sqlite3.Connection,
    user_id: str,
    exclude_conversation_id: str,
    limit_convs: int = 8,
) -> list[dict[str, Any]]:
    """Fetch recent concise turns from prior conversations belonging strictly to this user."""
    conv_rows = conn.execute(
        """
        SELECT id, title, updated_at
        FROM conversations
        WHERE user_id = ? AND id != ?
        ORDER BY updated_at DESC, rowid DESC
        LIMIT ?
        """,
        (user_id, exclude_conversation_id, limit_convs),
    ).fetchall()
    if not conv_rows:
        return []

    prior: list[dict[str, Any]] = []
    for conv in conv_rows:
        msgs = conn.execute(
            """
            SELECT role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id DESC
            LIMIT 6
            """,
            (conv["id"],),
        ).fetchall()
        for m in reversed(msgs):
            prior.append(
                {
                    "conversationId": conv["id"],
                    "title": conv["title"],
                    "role": m["role"],
                    "content": m["content"],
                }
            )
    return prior


# -------------------------------------------------------------------------
# Smart Learning Mode (Study Mode) Per-User Persistence & Progress Analytics
# -------------------------------------------------------------------------
def record_study_topic(conn: sqlite3.Connection, user_id: str, topic: str, level: str, mode: str) -> dict[str, Any]:
    now = int(time.time())
    clean_topic = topic.strip()[:140]
    norm_key = clean_topic.lower()
    existing = conn.execute(
        "SELECT id, sessions_count FROM study_topics WHERE user_id = ? AND lower(topic) = ?",
        (user_id, norm_key),
    ).fetchone()
    if existing:
        new_count = int(existing["sessions_count"] or 1) + 1
        conn.execute(
            "UPDATE study_topics SET level = ?, mode = ?, sessions_count = ?, last_studied_at = ? WHERE id = ? AND user_id = ?",
            (level, mode, new_count, now, existing["id"], user_id),
        )
        return {"id": existing["id"], "topic": clean_topic, "level": level, "mode": mode, "sessionsCount": new_count}

    topic_id = f"stp_{uuid.uuid4().hex[:14]}"
    conn.execute(
        """
        INSERT INTO study_topics (id, user_id, topic, level, mode, sessions_count, last_studied_at, created_at)
        VALUES (?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (topic_id, user_id, clean_topic, level, mode, now, now),
    )
    return {"id": topic_id, "topic": clean_topic, "level": level, "mode": mode, "sessionsCount": 1}


def create_study_note(
    conn: sqlite3.Connection,
    note_id: str,
    user_id: str,
    title: str,
    topic: str,
    level: str,
    content_markdown: str,
) -> dict[str, Any]:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO study_notes (id, user_id, title, topic, level, content_markdown, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (note_id, user_id, title, topic, level, content_markdown, now, now),
    )
    return {
        "id": note_id,
        "title": title,
        "topic": topic,
        "level": level,
        "contentMarkdown": content_markdown,
        "createdAt": now * 1000,
        "updatedAt": now * 1000,
    }


def list_user_study_notes(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, title, topic, level, content_markdown, created_at, updated_at
        FROM study_notes WHERE user_id = ?
        ORDER BY updated_at DESC, rowid DESC
        """,
        (user_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "topic": r["topic"],
            "level": r["level"],
            "contentMarkdown": r["content_markdown"],
            "createdAt": int(r["created_at"]) * 1000,
            "updatedAt": int(r["updated_at"]) * 1000,
        }
        for r in rows
    ]


def get_user_study_note(conn: sqlite3.Connection, note_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        """
        SELECT id, title, topic, level, content_markdown, created_at, updated_at
        FROM study_notes WHERE id = ? AND user_id = ?
        """,
        (note_id, user_id),
    ).fetchone()
    if not r:
        return None
    return {
        "id": r["id"],
        "title": r["title"],
        "topic": r["topic"],
        "level": r["level"],
        "contentMarkdown": r["content_markdown"],
        "createdAt": int(r["created_at"]) * 1000,
        "updatedAt": int(r["updated_at"]) * 1000,
    }


def delete_user_study_note(conn: sqlite3.Connection, note_id: str, user_id: str) -> bool:
    cur = conn.execute("DELETE FROM study_notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    return cur.rowcount > 0


def create_study_quiz(
    conn: sqlite3.Connection,
    quiz_id: str,
    user_id: str,
    topic: str,
    difficulty: str,
    question_type: str,
    questions_json: str,
    total: int,
) -> None:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO study_quizzes (id, user_id, topic, difficulty, question_type, questions_json, total, submitted, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (quiz_id, user_id, topic, difficulty, question_type, questions_json, total, now),
    )


def get_user_study_quiz(conn: sqlite3.Connection, quiz_id: str, user_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM study_quizzes WHERE id = ? AND user_id = ?",
        (quiz_id, user_id),
    ).fetchone()


def save_study_quiz_submission(
    conn: sqlite3.Connection,
    quiz_id: str,
    user_id: str,
    answers_json: str,
    score: int,
    total: int,
) -> None:
    now = int(time.time())
    conn.execute(
        """
        UPDATE study_quizzes
        SET answers_json = ?, score = ?, total = ?, submitted = 1, submitted_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (answers_json, score, total, now, quiz_id, user_id),
    )


def create_study_plan_with_tasks(
    conn: sqlite3.Connection,
    plan_id: str,
    user_id: str,
    subject: str,
    topic: str,
    exam_date: str,
    plan_summary: str,
    practice_questions_json: str,
    tasks: list[dict[str, str]],
) -> dict[str, Any]:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO study_plans (id, user_id, subject, topic, exam_date, plan_summary, practice_questions_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (plan_id, user_id, subject, topic, exam_date, plan_summary, practice_questions_json, now),
    )
    created_tasks: list[dict[str, Any]] = []
    for idx, t in enumerate(tasks):
        tid = f"tsk_{uuid.uuid4().hex[:14]}"
        conn.execute(
            """
            INSERT INTO study_tasks (id, plan_id, user_id, day_label, target_date, task_text, completed, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (tid, plan_id, user_id, t["dayLabel"], t["targetDate"], t["taskText"], idx),
        )
        created_tasks.append(
            {
                "id": tid,
                "planId": plan_id,
                "dayLabel": t["dayLabel"],
                "targetDate": t["targetDate"],
                "taskText": t["taskText"],
                "completed": False,
            }
        )
    return {
        "id": plan_id,
        "subject": subject,
        "topic": topic,
        "examDate": exam_date,
        "planSummary": plan_summary,
        "tasks": created_tasks,
        "createdAt": now * 1000,
    }


def list_user_study_plans(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    import json

    plans = conn.execute(
        "SELECT * FROM study_plans WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
        (user_id,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for p in plans:
        tasks_rows = conn.execute(
            "SELECT * FROM study_tasks WHERE plan_id = ? AND user_id = ? ORDER BY sort_order ASC",
            (p["id"], user_id),
        ).fetchall()
        try:
            pq = json.loads(p["practice_questions_json"] or "[]")
        except Exception:
            pq = []
        out.append(
            {
                "id": p["id"],
                "subject": p["subject"],
                "topic": p["topic"],
                "examDate": p["exam_date"],
                "planSummary": p["plan_summary"],
                "practiceQuestions": pq,
                "createdAt": int(p["created_at"]) * 1000,
                "tasks": [
                    {
                        "id": t["id"],
                        "planId": t["plan_id"],
                        "dayLabel": t["day_label"],
                        "targetDate": t["target_date"],
                        "taskText": t["task_text"],
                        "completed": bool(t["completed"]),
                    }
                    for t in tasks_rows
                ],
            }
        )
    return out


def toggle_user_study_task(conn: sqlite3.Connection, task_id: str, user_id: str, completed: bool) -> dict[str, Any] | None:
    row = conn.execute("SELECT id, plan_id FROM study_tasks WHERE id = ? AND user_id = ?", (task_id, user_id)).fetchone()
    if not row:
        return None
    val = 1 if completed else 0
    conn.execute("UPDATE study_tasks SET completed = ? WHERE id = ? AND user_id = ?", (val, task_id, user_id))
    return {"id": task_id, "planId": row["plan_id"], "completed": bool(val)}


def delete_user_study_plan(conn: sqlite3.Connection, plan_id: str, user_id: str) -> bool:
    cur = conn.execute("DELETE FROM study_plans WHERE id = ? AND user_id = ?", (plan_id, user_id))
    return cur.rowcount > 0


def get_user_learning_progress(conn: sqlite3.Connection, user_id: str) -> dict[str, Any]:
    topics_rows = conn.execute(
        "SELECT id, topic, level, mode, sessions_count, last_studied_at FROM study_topics WHERE user_id = ? ORDER BY last_studied_at DESC",
        (user_id,),
    ).fetchall()
    quiz_rows = conn.execute(
        "SELECT id, topic, difficulty, question_type, score, total, submitted_at FROM study_quizzes WHERE user_id = ? AND submitted = 1 ORDER BY submitted_at DESC",
        (user_id,),
    ).fetchall()
    task_stats = conn.execute(
        "SELECT COUNT(*) AS total_cnt, SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS done_cnt FROM study_tasks WHERE user_id = ?",
        (user_id,),
    ).fetchone()

    recent_scores: list[dict[str, Any]] = []
    topic_perf: dict[str, list[float]] = {}
    pct_values: list[float] = []

    for q in quiz_rows:
        tot = max(1, int(q["total"] or 1))
        sc = int(q["score"] or 0)
        pct = round((sc / tot) * 100.0, 1)
        pct_values.append(pct)
        t_name = str(q["topic"])
        topic_perf.setdefault(t_name, []).append(pct)
        recent_scores.append(
            {
                "id": q["id"],
                "topic": t_name,
                "difficulty": q["difficulty"],
                "questionType": q["question_type"],
                "score": sc,
                "total": tot,
                "percentage": pct,
                "submittedAt": int(q["submitted_at"] or 0) * 1000,
            }
        )

    needs_practice: list[dict[str, Any]] = []
    for t_name, vals in topic_perf.items():
        avg_t = round(sum(vals) / len(vals), 1)
        if avg_t < 70.0:
            needs_practice.append({"topic": t_name, "averageScorePct": avg_t, "attempts": len(vals)})
    needs_practice.sort(key=lambda x: x["averageScorePct"])

    total_tasks = int(task_stats["total_cnt"] or 0) if task_stats else 0
    done_tasks = int(task_stats["done_cnt"] or 0) if task_stats else 0

    return {
        "topicsStudiedCount": len(topics_rows),
        "topicsStudied": [
            {
                "id": r["id"],
                "topic": r["topic"],
                "level": r["level"],
                "mode": r["mode"],
                "sessionsCount": int(r["sessions_count"] or 1),
                "lastStudiedAt": int(r["last_studied_at"]) * 1000,
            }
            for r in topics_rows
        ],
        "quizzesAttempted": len(quiz_rows),
        "averageScorePct": round(sum(pct_values) / len(pct_values), 1) if pct_values else None,
        "recentQuizScores": recent_scores[:10],
        "completedTasks": done_tasks,
        "totalTasks": total_tasks,
        "needsPractice": needs_practice,
    }


# -------------------------------------------------------------------------
# Generated Files Tracking (PPTX / PDF / DOCX) with Per-User Ownership
# -------------------------------------------------------------------------
def create_generated_file(
    conn: sqlite3.Connection,
    file_id: str,
    user_id: str,
    conversation_id: str | None,
    file_type: str,
    filename: str,
    display_name: str,
    storage_path: str,
    title: str,
    slide_count: int,
    page_count: int,
    file_size: int,
) -> dict[str, Any]:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO generated_files (
            id, user_id, conversation_id, file_type, filename, display_name,
            storage_path, title, slide_count, page_count, file_size, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            file_id,
            user_id,
            conversation_id,
            file_type,
            filename,
            display_name,
            storage_path,
            title,
            slide_count,
            page_count,
            file_size,
            now,
        ),
    )
    return {
        "id": file_id,
        "fileType": file_type,
        "format": file_type.upper(),
        "filename": display_name,
        "storageFilename": filename,
        "title": title,
        "slideCount": slide_count,
        "pageCount": page_count,
        "fileSize": file_size,
        "downloadUrl": f"/api/files/{file_id}/download",
        "createdAt": now * 1000,
    }


def get_generated_file(conn: sqlite3.Connection, file_id: str, user_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT id, user_id, conversation_id, file_type, filename, display_name,
               storage_path, title, slide_count, page_count, file_size, created_at
        FROM generated_files
        WHERE id = ? AND user_id = ?
        """,
        (file_id, user_id),
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "userId": row["user_id"],
        "conversationId": row["conversation_id"],
        "fileType": row["file_type"],
        "format": str(row["file_type"]).upper(),
        "filename": row["display_name"],
        "storageFilename": row["filename"],
        "storagePath": row["storage_path"],
        "title": row["title"],
        "slideCount": int(row["slide_count"] or 0),
        "pageCount": int(row["page_count"] or 0),
        "fileSize": int(row["file_size"] or 0),
        "downloadUrl": f"/api/files/{row['id']}/download",
        "createdAt": int(row["created_at"]) * 1000,
    }


def list_user_generated_files(conn: sqlite3.Connection, user_id: str, limit: int = 25) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, file_type, filename, display_name, title, slide_count, page_count, file_size, created_at
        FROM generated_files
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "fileType": r["file_type"],
            "format": str(r["file_type"]).upper(),
            "filename": r["display_name"],
            "title": r["title"],
            "slideCount": int(r["slide_count"] or 0),
            "pageCount": int(r["page_count"] or 0),
            "fileSize": int(r["file_size"] or 0),
            "downloadUrl": f"/api/files/{r['id']}/download",
            "createdAt": int(r["created_at"]) * 1000,
        }
        for r in rows
    ]


def list_expired_generated_files(conn: sqlite3.Connection, max_age_sec: int = 86400) -> list[dict[str, str]]:
    cutoff = int(time.time()) - max(60, max_age_sec)
    rows = conn.execute(
        "SELECT id, storage_path FROM generated_files WHERE created_at < ?",
        (cutoff,),
    ).fetchall()
    return [{"id": str(r["id"]), "storagePath": str(r["storage_path"])} for r in rows]


def delete_generated_file(conn: sqlite3.Connection, file_id: str) -> None:
    conn.execute("DELETE FROM generated_files WHERE id = ?", (file_id,))


# -------------------------------------------------------------------------
# Offline Knowledge Engine Persistence (SQLite Batched Vector Store & Jobs)
# -------------------------------------------------------------------------
def find_knowledge_doc_by_hash(conn: sqlite3.Connection, user_id: str, content_hash: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, title, category FROM knowledge_documents WHERE user_id = ? AND content_hash = ?",
        (user_id, content_hash),
    ).fetchone()
    return {"id": str(row["id"]), "title": str(row["title"]), "category": str(row["category"])} if row else None


def create_knowledge_document_with_chunks(
    conn: sqlite3.Connection,
    *,
    kb_doc_id: str,
    user_id: str,
    title: str,
    category: str,
    source_name: str,
    content_hash: str,
    byte_size: int,
    chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    now = int(time.time())
    char_total = sum(len(str(c["content"])) for c in chunks)
    conn.execute(
        """
        INSERT INTO knowledge_documents (
            id, user_id, title, category, source_name, content_hash,
            chunk_count, char_count, byte_size, status, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'indexed', ?)
        """,
        (kb_doc_id, user_id, title[:180], category, source_name[:180], content_hash, len(chunks), char_total, byte_size, now),
    )
    conn.executemany(
        """
        INSERT INTO knowledge_chunks (
            kb_doc_id, user_id, category, title, section, chunk_index, content, embedding_blob
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                kb_doc_id,
                user_id,
                category,
                title[:180],
                str(c.get("section") or "General")[:140],
                idx,
                str(c["content"]),
                c["embedding_blob"],
            )
            for idx, c in enumerate(chunks)
        ],
    )
    return {
        "id": kb_doc_id,
        "title": title[:180],
        "category": category,
        "sourceName": source_name[:180],
        "chunkCount": len(chunks),
        "charCount": char_total,
        "byteSize": byte_size,
        "status": "indexed",
        "createdAt": now * 1000,
    }


def list_knowledge_documents(
    conn: sqlite3.Connection,
    user_id: str,
    category: str = "",
    search_query: str = "",
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses = ["user_id = ?"]
    params: list[Any] = [user_id]
    if category and category != "all":
        clauses.append("category = ?")
        params.append(category)
    if search_query.strip():
        clauses.append("(LOWER(title) LIKE ? OR LOWER(source_name) LIKE ?)")
        like = f"%{search_query.strip().lower()}%"
        params.extend([like, like])
    params.append(max(1, min(500, limit)))
    rows = conn.execute(
        f"""
        SELECT id, title, category, source_name, chunk_count, char_count, byte_size, status, created_at
        FROM knowledge_documents
        WHERE {' AND '.join(clauses)}
        ORDER BY created_at DESC
        LIMIT ?
        """,
        tuple(params),
    ).fetchall()
    return [
        {
            "id": str(r["id"]),
            "title": str(r["title"]),
            "category": str(r["category"]),
            "sourceName": str(r["source_name"]),
            "chunkCount": int(r["chunk_count"] or 0),
            "charCount": int(r["char_count"] or 0),
            "byteSize": int(r["byte_size"] or 0),
            "status": str(r["status"]),
            "createdAt": int(r["created_at"]) * 1000,
        }
        for r in rows
    ]


def delete_knowledge_document(conn: sqlite3.Connection, kb_doc_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM knowledge_documents WHERE id = ? AND user_id = ?",
        (kb_doc_id, user_id),
    )
    return cur.rowcount > 0


def get_knowledge_counts(conn: sqlite3.Connection, user_id: str) -> dict[str, Any]:
    doc_row = conn.execute(
        "SELECT COUNT(*) AS docs, COALESCE(SUM(chunk_count), 0) AS chunks, COALESCE(SUM(byte_size), 0) AS bytes FROM knowledge_documents WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    cat_rows = conn.execute(
        "SELECT category, COUNT(*) AS cnt, COALESCE(SUM(chunk_count), 0) AS chunks FROM knowledge_documents WHERE user_id = ? GROUP BY category",
        (user_id,),
    ).fetchall()
    return {
        "totalDocuments": int(doc_row["docs"] or 0) if doc_row else 0,
        "totalChunks": int(doc_row["chunks"] or 0) if doc_row else 0,
        "indexedBytes": int(doc_row["bytes"] or 0) if doc_row else 0,
        "byCategory": {
            str(r["category"]): {"documents": int(r["cnt"] or 0), "chunks": int(r["chunks"] or 0)}
            for r in cat_rows
        },
    }


def iter_knowledge_chunks_batched(
    conn: sqlite3.Connection,
    user_id: str,
    category: str = "",
    batch_size: int = 500,
):
    """Stream KB chunks in small ID-keyset batches so RAM stays flat on 8 GB machines."""
    last_id = 0
    while True:
        if category and category != "all":
            rows = conn.execute(
                """
                SELECT id, kb_doc_id, category, title, section, chunk_index, content, embedding_blob
                FROM knowledge_chunks
                WHERE user_id = ? AND category = ? AND id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (user_id, category, last_id, batch_size),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, kb_doc_id, category, title, section, chunk_index, content, embedding_blob
                FROM knowledge_chunks
                WHERE user_id = ? AND id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (user_id, last_id, batch_size),
            ).fetchall()
        if not rows:
            break
        yield rows
        last_id = int(rows[-1]["id"])


def update_knowledge_chunk_embedding(conn: sqlite3.Connection, chunk_id: int, blob: bytes) -> None:
    conn.execute("UPDATE knowledge_chunks SET embedding_blob = ? WHERE id = ?", (blob, chunk_id))


def upsert_knowledge_job(
    conn: sqlite3.Connection,
    *,
    job_id: str,
    user_id: str,
    job_type: str,
    label: str,
    category: str,
    status: str,
    total_items: int,
    processed_items: int,
    cursor_offset: int,
    batch_size: int,
    payload: dict[str, Any] | None = None,
    error_text: str = "",
) -> dict[str, Any]:
    now = int(time.time())
    payload_str = json.dumps(payload or {})
    conn.execute(
        """
        INSERT INTO knowledge_jobs (
            id, user_id, job_type, label, category, status,
            total_items, processed_items, cursor_offset, batch_size, payload_json, error_text, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            status = excluded.status,
            total_items = excluded.total_items,
            processed_items = excluded.processed_items,
            cursor_offset = excluded.cursor_offset,
            batch_size = excluded.batch_size,
            payload_json = excluded.payload_json,
            error_text = excluded.error_text,
            updated_at = excluded.updated_at
        """,
        (job_id, user_id, job_type, label, category, status, total_items, processed_items, cursor_offset, batch_size, payload_str, error_text, now),
    )
    return {
        "id": job_id,
        "jobType": job_type,
        "label": label,
        "category": category,
        "status": status,
        "totalItems": total_items,
        "processedItems": processed_items,
        "cursorOffset": cursor_offset,
        "batchSize": batch_size,
        "errorText": error_text,
        "updatedAt": now * 1000,
    }


def get_knowledge_job(conn: sqlite3.Connection, job_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM knowledge_jobs WHERE id = ? AND user_id = ?",
        (job_id, user_id),
    ).fetchone()
    if not r:
        return None
    try:
        payload = json.loads(r["payload_json"] or "{}")
    except Exception:
        payload = {}
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "jobType": str(r["job_type"]),
        "label": str(r["label"]),
        "category": str(r["category"]),
        "status": str(r["status"]),
        "totalItems": int(r["total_items"] or 0),
        "processedItems": int(r["processed_items"] or 0),
        "cursorOffset": int(r["cursor_offset"] or 0),
        "batchSize": int(r["batch_size"] or 8),
        "payload": payload if isinstance(payload, dict) else {},
        "errorText": str(r["error_text"] or ""),
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def list_knowledge_jobs(conn: sqlite3.Connection, user_id: str, limit: int = 12) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM knowledge_jobs WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [
        {
            "id": str(r["id"]),
            "jobType": str(r["job_type"]),
            "label": str(r["label"]),
            "category": str(r["category"]),
            "status": str(r["status"]),
            "totalItems": int(r["total_items"] or 0),
            "processedItems": int(r["processed_items"] or 0),
            "cursorOffset": int(r["cursor_offset"] or 0),
            "batchSize": int(r["batch_size"] or 8),
            "errorText": str(r["error_text"] or ""),
            "updatedAt": int(r["updated_at"] or 0) * 1000,
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Phase 8: Custom Assistants, Project Workspaces & Canvas Documents
# ---------------------------------------------------------------------------


def _parse_json_str_list(raw: str | None) -> list[str]:
    try:
        data = json.loads(raw or "[]")
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
    except Exception:
        pass
    return []


def _serialize_assistant(r: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "name": str(r["name"]),
        "description": str(r["description"] or ""),
        "instructions": str(r["instructions"] or ""),
        "preferredModel": str(r["preferred_model"] or ""),
        "documentIds": _parse_json_str_list(r["doc_ids_json"]),
        "isPreset": bool(r["is_preset"]),
        "icon": str(r["icon"] or "fa-robot"),
        "createdAt": int(r["created_at"] or 0) * 1000,
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def list_custom_assistants(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM custom_assistants
        WHERE user_id = ?
        ORDER BY is_preset ASC, updated_at DESC, name ASC
        """,
        (user_id,),
    ).fetchall()
    return [_serialize_assistant(r) for r in rows]


def get_custom_assistant(conn: sqlite3.Connection, assistant_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM custom_assistants WHERE id = ? AND user_id = ?",
        (assistant_id, user_id),
    ).fetchone()
    return _serialize_assistant(r) if r else None


def upsert_custom_assistant(
    conn: sqlite3.Connection,
    assistant_id: str,
    user_id: str,
    name: str,
    description: str = "",
    instructions: str = "",
    preferred_model: str = "",
    document_ids: list[str] | None = None,
    is_preset: bool = False,
    icon: str = "fa-robot",
) -> dict[str, Any]:
    now = int(time.time())
    existing = conn.execute(
        "SELECT id, created_at FROM custom_assistants WHERE id = ? AND user_id = ?",
        (assistant_id, user_id),
    ).fetchone()
    doc_json = json.dumps([str(x).strip() for x in (document_ids or []) if str(x).strip()][:25])
    clean_name = (name or "Custom Assistant").strip()[:80]
    clean_desc = (description or "").strip()[:300]
    clean_inst = (instructions or "").strip()[:4000]
    clean_model = (preferred_model or "").strip()[:80]
    clean_icon = (icon or "fa-robot").strip()[:50]
    if existing:
        conn.execute(
            """
            UPDATE custom_assistants
            SET name = ?, description = ?, instructions = ?, preferred_model = ?,
                doc_ids_json = ?, icon = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (clean_name, clean_desc, clean_inst, clean_model, doc_json, clean_icon, now, assistant_id, user_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO custom_assistants
                (id, user_id, name, description, instructions, preferred_model, doc_ids_json, is_preset, icon, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                assistant_id,
                user_id,
                clean_name,
                clean_desc,
                clean_inst,
                clean_model,
                doc_json,
                1 if is_preset else 0,
                clean_icon,
                now,
                now,
            ),
        )
    return get_custom_assistant(conn, assistant_id, user_id)  # type: ignore[return-value]


def delete_custom_assistant(conn: sqlite3.Connection, assistant_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM custom_assistants WHERE id = ? AND user_id = ?",
        (assistant_id, user_id),
    )
    conn.execute(
        "UPDATE conversations SET assistant_id = '' WHERE assistant_id = ? AND user_id = ?",
        (assistant_id, user_id),
    )
    return cur.rowcount > 0


def _serialize_project(conn: sqlite3.Connection, r: sqlite3.Row) -> dict[str, Any]:
    count_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM conversations WHERE user_id = ? AND project_id = ?",
        (r["user_id"], r["id"]),
    ).fetchone()
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "name": str(r["name"]),
        "description": str(r["description"] or ""),
        "instructions": str(r["instructions"] or ""),
        "documentIds": _parse_json_str_list(r["doc_ids_json"]),
        "preferredModel": str(r["preferred_model"] or ""),
        "conversationCount": int(count_row["cnt"] or 0) if count_row else 0,
        "createdAt": int(r["created_at"] or 0) * 1000,
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def list_projects(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM projects WHERE user_id = ? ORDER BY updated_at DESC, name ASC",
        (user_id,),
    ).fetchall()
    return [_serialize_project(conn, r) for r in rows]


def get_project(conn: sqlite3.Connection, project_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, user_id),
    ).fetchone()
    return _serialize_project(conn, r) if r else None


def upsert_project(
    conn: sqlite3.Connection,
    project_id: str,
    user_id: str,
    name: str,
    description: str = "",
    instructions: str = "",
    document_ids: list[str] | None = None,
    preferred_model: str = "",
) -> dict[str, Any]:
    now = int(time.time())
    existing = conn.execute(
        "SELECT id FROM projects WHERE id = ? AND user_id = ?",
        (project_id, user_id),
    ).fetchone()
    doc_json = json.dumps([str(x).strip() for x in (document_ids or []) if str(x).strip()][:40])
    clean_name = (name or "Untitled Project").strip()[:80]
    clean_desc = (description or "").strip()[:300]
    clean_inst = (instructions or "").strip()[:4000]
    clean_model = (preferred_model or "").strip()[:80]
    if existing:
        conn.execute(
            """
            UPDATE projects
            SET name = ?, description = ?, instructions = ?, doc_ids_json = ?,
                preferred_model = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (clean_name, clean_desc, clean_inst, doc_json, clean_model, now, project_id, user_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO projects
                (id, user_id, name, description, instructions, doc_ids_json, preferred_model, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (project_id, user_id, clean_name, clean_desc, clean_inst, doc_json, clean_model, now, now),
        )
    return get_project(conn, project_id, user_id)  # type: ignore[return-value]


def delete_project(conn: sqlite3.Connection, project_id: str, user_id: str) -> bool:
    cur = conn.execute("DELETE FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
    conn.execute(
        "UPDATE conversations SET project_id = '' WHERE project_id = ? AND user_id = ?",
        (project_id, user_id),
    )
    conn.execute(
        "UPDATE canvas_documents SET project_id = '' WHERE project_id = ? AND user_id = ?",
        (project_id, user_id),
    )
    return cur.rowcount > 0


def _serialize_canvas_doc(r: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "projectId": str(r["project_id"] or ""),
        "title": str(r["title"]),
        "docType": str(r["doc_type"] or "document"),
        "language": str(r["language"] or "markdown"),
        "content": str(r["content"] or ""),
        "createdAt": int(r["created_at"] or 0) * 1000,
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def list_canvas_documents(conn: sqlite3.Connection, user_id: str, project_id: str = "") -> list[dict[str, Any]]:
    clean_proj = (project_id or "").strip()
    if clean_proj:
        rows = conn.execute(
            "SELECT * FROM canvas_documents WHERE user_id = ? AND project_id = ? ORDER BY updated_at DESC",
            (user_id, clean_proj),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM canvas_documents WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
    return [_serialize_canvas_doc(r) for r in rows]


def get_canvas_document(conn: sqlite3.Connection, doc_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM canvas_documents WHERE id = ? AND user_id = ?",
        (doc_id, user_id),
    ).fetchone()
    return _serialize_canvas_doc(r) if r else None


def upsert_canvas_document(
    conn: sqlite3.Connection,
    doc_id: str,
    user_id: str,
    title: str,
    content: str,
    doc_type: str = "document",
    language: str = "markdown",
    project_id: str = "",
) -> dict[str, Any]:
    now = int(time.time())
    existing = conn.execute(
        "SELECT id FROM canvas_documents WHERE id = ? AND user_id = ?",
        (doc_id, user_id),
    ).fetchone()
    clean_title = (title or "Untitled Draft").strip()[:120]
    clean_type = (doc_type or "document").strip()[:30]
    clean_lang = (language or "markdown").strip()[:30]
    clean_proj = (project_id or "").strip()[:120]
    if existing:
        conn.execute(
            """
            UPDATE canvas_documents
            SET title = ?, content = ?, doc_type = ?, language = ?, project_id = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (clean_title, content, clean_type, clean_lang, clean_proj, now, doc_id, user_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO canvas_documents
                (id, user_id, project_id, title, doc_type, language, content, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (doc_id, user_id, clean_proj, clean_title, clean_type, clean_lang, content, now, now),
        )
    return get_canvas_document(conn, doc_id, user_id)  # type: ignore[return-value]


def delete_canvas_document(conn: sqlite3.Connection, doc_id: str, user_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM canvas_documents WHERE id = ? AND user_id = ?",
        (doc_id, user_id),
    )
    return cur.rowcount > 0


def clear_all_user_workspace_data(conn: sqlite3.Connection, user_id: str) -> dict[str, int]:
    """Delete all per-user knowledge, study, workspace, canvas, and generated-file records cleanly."""
    from pathlib import Path

    gen_rows = conn.execute(
        "SELECT storage_path FROM generated_files WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    for row in gen_rows:
        try:
            p = Path(str(row["storage_path"] or ""))
            if p.is_file():
                p.unlink()
        except OSError:
            pass

    counts: dict[str, int] = {}
    table_queries = (
        ("knowledgeDocuments", "DELETE FROM knowledge_documents WHERE user_id = ?"),
        ("knowledgeJobs", "DELETE FROM knowledge_jobs WHERE user_id = ?"),
        ("studyTopics", "DELETE FROM study_topics WHERE user_id = ?"),
        ("studyNotes", "DELETE FROM study_notes WHERE user_id = ?"),
        ("studyQuizzes", "DELETE FROM study_quizzes WHERE user_id = ?"),
        ("studyPlans", "DELETE FROM study_plans WHERE user_id = ?"),
        ("generatedFiles", "DELETE FROM generated_files WHERE user_id = ?"),
        ("customAssistants", "DELETE FROM custom_assistants WHERE user_id = ?"),
        ("projects", "DELETE FROM projects WHERE user_id = ?"),
        ("canvasDocuments", "DELETE FROM canvas_documents WHERE user_id = ?"),
        ("sosContacts", "DELETE FROM sos_contacts WHERE user_id = ?"),
        ("sosSettings", "DELETE FROM sos_settings WHERE user_id = ?"),
        ("sosEvents", "DELETE FROM sos_events WHERE user_id = ?"),
        ("sosSafetyTimers", "DELETE FROM sos_safety_timers WHERE user_id = ?"),
    )
    for key, sql in table_queries:
        cur = conn.execute(sql, (user_id,))
        counts[key] = int(cur.rowcount or 0)
    return counts


# ---------------------------------------------------------------------------
# Women's Safety — Covert SOS System Persistence (Per-User Isolated)
# ---------------------------------------------------------------------------


def _serialize_sos_contact(r: sqlite3.Row) -> dict[str, Any]:
    cols = r.keys()
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "name": str(r["name"]),
        "relationship": str(r["relationship"] or ""),
        "phoneOrHandle": str(r["phone_or_handle"] or ""),
        "channelPreference": str(r["channel_preference"] or "local_relay"),
        "priority": int(r["priority"] or 1),
        "selected": bool(r["is_selected"]) if "is_selected" in cols else True,
        "notes": str(r["notes"] or ""),
        "createdAt": int(r["created_at"] or 0) * 1000,
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def list_sos_contacts(conn: sqlite3.Connection, user_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM sos_contacts WHERE user_id = ? ORDER BY priority ASC, updated_at DESC",
        (user_id,),
    ).fetchall()
    return [_serialize_sos_contact(r) for r in rows]


def get_sos_contact(conn: sqlite3.Connection, contact_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM sos_contacts WHERE id = ? AND user_id = ?",
        (contact_id, user_id),
    ).fetchone()
    return _serialize_sos_contact(r) if r else None


def upsert_sos_contact(
    conn: sqlite3.Connection,
    contact_id: str,
    user_id: str,
    name: str,
    phone_or_handle: str,
    relationship: str = "",
    channel_preference: str = "local_relay",
    priority: int = 1,
    notes: str = "",
    is_selected: bool | None = None,
) -> dict[str, Any]:
    now = int(time.time())
    existing = conn.execute(
        "SELECT id, is_selected FROM sos_contacts WHERE id = ? AND user_id = ?",
        (contact_id, user_id),
    ).fetchone()
    clean_name = (name or "").strip()[:80]
    clean_rel = (relationship or "").strip()[:50]
    clean_handle = (phone_or_handle or "").strip()[:120]
    clean_chan = (channel_preference or "local_relay").strip().lower()
    if clean_chan not in ("local_relay", "sms_device", "none"):
        clean_chan = "local_relay"
    clean_prio = max(1, min(5, int(priority or 1)))
    clean_notes = (notes or "").strip()[:240]
    if is_selected is None:
        sel_val = int(existing["is_selected"]) if existing and existing["is_selected"] is not None else 1
    else:
        sel_val = 1 if is_selected else 0

    if existing:
        conn.execute(
            """
            UPDATE sos_contacts
            SET name = ?, relationship = ?, phone_or_handle = ?, channel_preference = ?,
                priority = ?, is_selected = ?, notes = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (clean_name, clean_rel, clean_handle, clean_chan, clean_prio, sel_val, clean_notes, now, contact_id, user_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO sos_contacts
                (id, user_id, name, relationship, phone_or_handle, channel_preference, priority, is_selected, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (contact_id, user_id, clean_name, clean_rel, clean_handle, clean_chan, clean_prio, sel_val, clean_notes, now, now),
        )
    return get_sos_contact(conn, contact_id, user_id)  # type: ignore[return-value]


def delete_sos_contact(conn: sqlite3.Connection, contact_id: str, user_id: str) -> bool:
    cur = conn.execute("DELETE FROM sos_contacts WHERE id = ? AND user_id = ?", (contact_id, user_id))
    return cur.rowcount > 0


def get_sos_settings(conn: sqlite3.Connection, user_id: str, *, include_secrets: bool = False) -> dict[str, Any]:
    r = conn.execute("SELECT * FROM sos_settings WHERE user_id = ?", (user_id,)).fetchone()
    if not r:
        res: dict[str, Any] = {
            "userId": user_id,
            "emergencyIdentifier": "",
            "emergencyMessage": "Emergency SOS activated. Please check on me immediately.",
            "silentDefault": True,
            "alarmSound": "pulse",
            "alarmVolume": 0.75,
            "relayEndpoint": "",
            "smsBridgeEndpoint": "",
            "smsGatewayMode": "android_http",
            "hasSmsBridgeToken": False,
            "allowOptionalOnlineFuture": False,
            "lastKnownLocation": {
                "status": "unavailable",
                "latitude": None,
                "longitude": None,
                "accuracyM": None,
                "timestamp": 0,
            },
            "updatedAt": 0,
        }
        if include_secrets:
            res["smsBridgeToken"] = ""
        return res
    tok = str(r["sms_bridge_token"] or "")
    res = {
        "userId": str(r["user_id"]),
        "emergencyIdentifier": str(r["emergency_identifier"] or ""),
        "emergencyMessage": str(r["emergency_message"] or "Emergency SOS activated. Please check on me immediately."),
        "silentDefault": bool(r["silent_default"]),
        "alarmSound": str(r["alarm_sound"] or "pulse"),
        "alarmVolume": float(r["alarm_volume"] if r["alarm_volume"] is not None else 0.75),
        "relayEndpoint": str(r["relay_endpoint"] or ""),
        "smsBridgeEndpoint": str(r["sms_bridge_endpoint"] or ""),
        "smsGatewayMode": str(r["sms_gateway_mode"] or "android_http"),
        "hasSmsBridgeToken": bool(tok),
        "allowOptionalOnlineFuture": bool(r["allow_optional_online_future"]),
        "lastKnownLocation": {
            "status": str(r["last_location_status"] or "unavailable"),
            "latitude": float(r["last_lat"]) if r["last_lat"] is not None else None,
            "longitude": float(r["last_lng"]) if r["last_lng"] is not None else None,
            "accuracyM": float(r["last_accuracy_m"]) if r["last_accuracy_m"] is not None else None,
            "timestamp": int(r["last_location_ts"] or 0) * 1000,
        },
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }
    if include_secrets:
        res["smsBridgeToken"] = tok
    return res


def upsert_sos_settings(
    conn: sqlite3.Connection,
    user_id: str,
    *,
    emergency_identifier: str | None = None,
    emergency_message: str | None = None,
    silent_default: bool | None = None,
    alarm_sound: str | None = None,
    alarm_volume: float | None = None,
    relay_endpoint: str | None = None,
    sms_bridge_endpoint: str | None = None,
    sms_gateway_mode: str | None = None,
    sms_bridge_token: str | None = None,
    allow_optional_online_future: bool | None = None,
    last_lat: float | None = None,
    last_lng: float | None = None,
    last_accuracy_m: float | None = None,
    last_location_ts: int | None = None,
    last_location_status: str | None = None,
) -> dict[str, Any]:
    cur = get_sos_settings(conn, user_id, include_secrets=True)
    now = int(time.time())
    ident = cur["emergencyIdentifier"] if emergency_identifier is None else emergency_identifier.strip()[:80]
    msg = cur["emergencyMessage"] if emergency_message is None else (emergency_message.strip()[:500] or "Emergency SOS activated. Please check on me immediately.")
    silent = cur["silentDefault"] if silent_default is None else bool(silent_default)
    sound = cur["alarmSound"] if alarm_sound is None else (alarm_sound.strip().lower() if alarm_sound.strip().lower() in ("pulse", "siren", "chime") else "pulse")
    vol = cur["alarmVolume"] if alarm_volume is None else max(0.0, min(1.0, float(alarm_volume)))
    relay = cur["relayEndpoint"] if relay_endpoint is None else relay_endpoint.strip()[:300]
    sms_ep = cur["smsBridgeEndpoint"] if sms_bridge_endpoint is None else sms_bridge_endpoint.strip()[:300]
    gw_mode = cur["smsGatewayMode"] if sms_gateway_mode is None else (
        sms_gateway_mode.strip().lower()
        if sms_gateway_mode.strip().lower() in ("android_http", "traccar_http", "usb_gsm_com", "none")
        else "android_http"
    )
    tok = cur.get("smsBridgeToken", "") if sms_bridge_token is None else sms_bridge_token.strip()[:200]
    online_opt = cur["allowOptionalOnlineFuture"] if allow_optional_online_future is None else bool(allow_optional_online_future)

    prev_loc = cur["lastKnownLocation"]
    next_lat = prev_loc["latitude"] if last_lat is None else float(last_lat)
    next_lng = prev_loc["longitude"] if last_lng is None else float(last_lng)
    next_acc = prev_loc["accuracyM"] if last_accuracy_m is None else float(last_accuracy_m)
    next_loc_ts = int(prev_loc["timestamp"] // 1000) if last_location_ts is None else int(last_location_ts)
    next_loc_status = prev_loc["status"] if last_location_status is None else str(last_location_status).strip()[:30]

    conn.execute(
        """
        INSERT INTO sos_settings
            (user_id, emergency_identifier, emergency_message, silent_default, alarm_sound, alarm_volume,
             relay_endpoint, sms_bridge_endpoint, sms_gateway_mode, sms_bridge_token, allow_optional_online_future,
             last_lat, last_lng, last_accuracy_m, last_location_ts, last_location_status, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            emergency_identifier = excluded.emergency_identifier,
            emergency_message = excluded.emergency_message,
            silent_default = excluded.silent_default,
            alarm_sound = excluded.alarm_sound,
            alarm_volume = excluded.alarm_volume,
            relay_endpoint = excluded.relay_endpoint,
            sms_bridge_endpoint = excluded.sms_bridge_endpoint,
            sms_gateway_mode = excluded.sms_gateway_mode,
            sms_bridge_token = excluded.sms_bridge_token,
            allow_optional_online_future = excluded.allow_optional_online_future,
            last_lat = excluded.last_lat,
            last_lng = excluded.last_lng,
            last_accuracy_m = excluded.last_accuracy_m,
            last_location_ts = excluded.last_location_ts,
            last_location_status = excluded.last_location_status,
            updated_at = excluded.updated_at
        """,
        (
            user_id,
            ident,
            msg,
            1 if silent else 0,
            sound,
            vol,
            relay,
            sms_ep,
            gw_mode,
            tok,
            1 if online_opt else 0,
            next_lat,
            next_lng,
            next_acc,
            next_loc_ts,
            next_loc_status,
            now,
        ),
    )
    return get_sos_settings(conn, user_id, include_secrets=False)


def _serialize_sos_event(r: sqlite3.Row) -> dict[str, Any]:
    try:
        channels = json.loads(r["channels_json"] or "[]")
        if not isinstance(channels, list):
            channels = []
    except Exception:
        channels = []
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "triggerSource": str(r["trigger_source"]),
        "countdownStatus": str(r["countdown_status"]),
        "cancellationStatus": str(r["cancellation_status"]),
        "sosActivated": bool(r["sos_activated"]),
        "isTest": bool(r["is_test"]),
        "locationStatus": str(r["location_status"]),
        "latitude": float(r["latitude"]) if r["latitude"] is not None else None,
        "longitude": float(r["longitude"]) if r["longitude"] is not None else None,
        "accuracyM": float(r["accuracy_m"]) if r["accuracy_m"] is not None else None,
        "locationTs": int(r["location_ts"] or 0) * 1000,
        "deliveryStatus": str(r["delivery_status"]),
        "channels": channels,
        "alarmStatus": str(r["alarm_status"]),
        "notes": str(r["notes"] or ""),
        "createdAt": int(r["created_at"] or 0) * 1000,
    }


def create_sos_event(
    conn: sqlite3.Connection,
    event_id: str,
    user_id: str,
    *,
    trigger_source: str,
    countdown_status: str,
    cancellation_status: str,
    sos_activated: bool,
    is_test: bool = False,
    location_status: str = "unavailable",
    latitude: float | None = None,
    longitude: float | None = None,
    accuracy_m: float | None = None,
    location_ts: int = 0,
    delivery_status: str = "local_only",
    channels: list[dict[str, Any]] | None = None,
    alarm_status: str = "silent",
    notes: str = "",
) -> dict[str, Any]:
    now = int(time.time())
    conn.execute(
        """
        INSERT INTO sos_events
            (id, user_id, trigger_source, countdown_status, cancellation_status, sos_activated, is_test,
             location_status, latitude, longitude, accuracy_m, location_ts,
             delivery_status, channels_json, alarm_status, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_id,
            user_id,
            trigger_source[:32],
            countdown_status[:32],
            cancellation_status[:32],
            1 if sos_activated else 0,
            1 if is_test else 0,
            location_status[:32],
            latitude,
            longitude,
            accuracy_m,
            int(location_ts or 0),
            delivery_status[:32],
            json.dumps(channels or [], ensure_ascii=False),
            alarm_status[:32],
            (notes or "").strip()[:500],
            now,
        ),
    )
    row = conn.execute("SELECT * FROM sos_events WHERE id = ? AND user_id = ?", (event_id, user_id)).fetchone()
    return _serialize_sos_event(row)


def update_sos_event_alarm(conn: sqlite3.Connection, event_id: str, user_id: str, alarm_status: str) -> dict[str, Any] | None:
    cur = conn.execute(
        "UPDATE sos_events SET alarm_status = ? WHERE id = ? AND user_id = ?",
        (alarm_status[:32], event_id, user_id),
    )
    if cur.rowcount == 0:
        return None
    row = conn.execute("SELECT * FROM sos_events WHERE id = ? AND user_id = ?", (event_id, user_id)).fetchone()
    return _serialize_sos_event(row) if row else None


def list_sos_events(conn: sqlite3.Connection, user_id: str, limit: int = 40) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM sos_events WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, max(1, min(100, int(limit or 40)))),
    ).fetchall()
    return [_serialize_sos_event(r) for r in rows]


def delete_sos_event(conn: sqlite3.Connection, event_id: str, user_id: str) -> bool:
    cur = conn.execute("DELETE FROM sos_events WHERE id = ? AND user_id = ?", (event_id, user_id))
    return cur.rowcount > 0


def clear_sos_events(conn: sqlite3.Connection, user_id: str) -> int:
    cur = conn.execute("DELETE FROM sos_events WHERE user_id = ?", (user_id,))
    return int(cur.rowcount or 0)


def _serialize_safety_timer(r: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": str(r["id"]),
        "userId": str(r["user_id"]),
        "label": str(r["label"] or "Safe Journey Timer"),
        "durationSec": int(r["duration_sec"] or 0),
        "startedAt": int(r["started_at"] or 0) * 1000,
        "expiresAt": int(r["expires_at"] or 0) * 1000,
        "status": str(r["status"] or "active"),
        "extendedCount": int(r["extended_count"] or 0),
        "updatedAt": int(r["updated_at"] or 0) * 1000,
    }


def create_safety_timer(
    conn: sqlite3.Connection,
    timer_id: str,
    user_id: str,
    label: str,
    duration_sec: int,
) -> dict[str, Any]:
    now = int(time.time())
    # Cancel any leftover active timer for this user to avoid duplicate concurrent timers
    conn.execute(
        "UPDATE sos_safety_timers SET status = 'superseded', updated_at = ? WHERE user_id = ? AND status IN ('active', 'extended')",
        (now, user_id),
    )
    dur = max(30, min(86400, int(duration_sec)))
    expires = now + dur
    clean_lbl = (label or "Safe Journey Timer").strip()[:80] or "Safe Journey Timer"
    conn.execute(
        """
        INSERT INTO sos_safety_timers
            (id, user_id, label, duration_sec, started_at, expires_at, status, extended_count, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, 'active', 0, ?)
        """,
        (timer_id, user_id, clean_lbl, dur, now, expires, now),
    )
    r = conn.execute("SELECT * FROM sos_safety_timers WHERE id = ?", (timer_id,)).fetchone()
    return _serialize_safety_timer(r)


def get_active_safety_timer(conn: sqlite3.Connection, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM sos_safety_timers WHERE user_id = ? AND status IN ('active', 'extended') ORDER BY updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    return _serialize_safety_timer(r) if r else None


def get_safety_timer(conn: sqlite3.Connection, timer_id: str, user_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        "SELECT * FROM sos_safety_timers WHERE id = ? AND user_id = ?",
        (timer_id, user_id),
    ).fetchone()
    return _serialize_safety_timer(r) if r else None


def update_safety_timer(
    conn: sqlite3.Connection,
    timer_id: str,
    user_id: str,
    *,
    status_val: str | None = None,
    add_seconds: int = 0,
) -> dict[str, Any] | None:
    existing = get_safety_timer(conn, timer_id, user_id)
    if not existing:
        return None
    now = int(time.time())
    cur_exp = int(existing["expiresAt"] // 1000)
    next_exp = max(now, cur_exp) + int(add_seconds) if add_seconds > 0 else cur_exp
    next_ext = int(existing["extendedCount"]) + (1 if add_seconds > 0 else 0)
    next_status = status_val or existing["status"]
    conn.execute(
        """
        UPDATE sos_safety_timers
        SET expires_at = ?, extended_count = ?, status = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (next_exp, next_ext, next_status, now, timer_id, user_id),
    )
    return get_safety_timer(conn, timer_id, user_id)

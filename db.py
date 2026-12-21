
import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")


def get_connection():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def test_connection():
    with get_connection() as conn:
        return conn.execute(
            "SELECT version() AS version"
        ).fetchone()


def save_user(messenger_user_id, display_name=None):
    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO users (messenger_user_id, display_name)
            VALUES (%s, %s)
            ON CONFLICT (messenger_user_id)
            DO UPDATE SET
                display_name = COALESCE(
                    EXCLUDED.display_name,
                    users.display_name
                ),
                updated_at = NOW()
            RETURNING id
            """,
            (str(messenger_user_id), display_name)
        ).fetchone()

        return row["id"]


def create_recipe_request(user_id, request_text):
    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO recipe_requests (user_id, request_text)
            VALUES (%s, %s)
            RETURNING id
            """,
            (user_id, request_text)
        ).fetchone()

        return row["id"]


def complete_recipe_request(request_id, response_text):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipe_requests
            SET response_text = %s,
                status = 'completed',
                completed_at = NOW()
            WHERE id = %s
            """,
            (response_text, request_id)
        )


def fail_recipe_request(request_id, error_message):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipe_requests
            SET status = 'failed',
                error_message = %s,
                completed_at = NOW()
            WHERE id = %s
            """,
            (error_message, request_id)
        )


def activate_reminder(user_id, thread_id=None):
    with get_connection() as conn:
        existing = conn.execute(
            """
            SELECT id FROM reminders
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,)
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE reminders
                SET is_active = TRUE,
                    thread_id = %s,
                    next_reminder_at = NOW() + INTERVAL '40 minutes',
                    updated_at = NOW()
                WHERE id = %s
                """,
                (thread_id, existing["id"])
            )
        else:
            conn.execute(
                """
                INSERT INTO reminders (
                    user_id,
                    is_active,
                    thread_id,
                    next_reminder_at
                )
                VALUES (%s, TRUE, %s, NOW() + INTERVAL '40 minutes')
                """,
                (user_id, thread_id)
            )


def deactivate_reminder(user_id):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE reminders
            SET is_active = FALSE,
                updated_at = NOW()
            WHERE user_id = %s
            """,
            (user_id,)
        )


def get_active_reminders():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                r.id,
                r.user_id,
                r.thread_id,
                r.next_reminder_at,
                u.messenger_user_id,
                u.display_name
            FROM reminders r
            JOIN users u ON u.id = r.user_id
            WHERE r.is_active = TRUE
            ORDER BY r.next_reminder_at
            """
        ).fetchall()


def mark_reminder_sent(reminder_id):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE reminders
            SET last_sent_at = NOW(),
                next_reminder_at = NOW() + INTERVAL '40 minutes',
                updated_at = NOW()
            WHERE id = %s
            """,
            (reminder_id,)
        )



import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")


def get_connection():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def test_connection():
    with get_connection() as conn:
        return conn.execute(
            "SELECT version() AS version"
        ).fetchone()


def save_user(messenger_user_id, display_name=None):
    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO users (messenger_user_id, display_name)
            VALUES (%s, %s)
            ON CONFLICT (messenger_user_id)
            DO UPDATE SET
                display_name = COALESCE(
                    EXCLUDED.display_name,
                    users.display_name
                ),
                updated_at = NOW()
            RETURNING id
            """,
            (str(messenger_user_id), display_name)
        ).fetchone()

        return row["id"]


def create_recipe_request(user_id, request_text):
    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO recipe_requests (user_id, request_text)
            VALUES (%s, %s)
            RETURNING id
            """,
            (user_id, request_text)
        ).fetchone()

        return row["id"]


def complete_recipe_request(request_id, response_text):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipe_requests
            SET response_text = %s,
                status = 'completed',
                completed_at = NOW()
            WHERE id = %s
            """,
            (response_text, request_id)
        )


def fail_recipe_request(request_id, error_message):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipe_requests
            SET status = 'failed',
                error_message = %s,
                completed_at = NOW()
            WHERE id = %s
            """,
            (error_message, request_id)
        )


def activate_reminder(user_id, thread_id=None):
    with get_connection() as conn:
        existing = conn.execute(
            """
            SELECT id FROM reminders
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,)
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE reminders
                SET is_active = TRUE,
                    thread_id = %s,
                    next_reminder_at = NOW() + INTERVAL '40 minutes',
                    updated_at = NOW()
                WHERE id = %s
                """,
                (thread_id, existing["id"])
            )
        else:
            conn.execute(
                """
                INSERT INTO reminders (
                    user_id,
                    is_active,
                    thread_id,
                    next_reminder_at
                )
                VALUES (%s, TRUE, %s, NOW() + INTERVAL '40 minutes')
                """,
                (user_id, thread_id)
            )


def deactivate_reminder(user_id):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE reminders
            SET is_active = FALSE,
                updated_at = NOW()
            WHERE user_id = %s
            """,
            (user_id,)
        )


def get_active_reminders():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT
                r.id,
                r.user_id,
                r.thread_id,
                r.next_reminder_at,
                u.messenger_user_id,
                u.display_name
            FROM reminders r
            JOIN users u ON u.id = r.user_id
            WHERE r.is_active = TRUE
            ORDER BY r.next_reminder_at
            """
        ).fetchall()


def mark_reminder_sent(reminder_id):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE reminders
            SET last_sent_at = NOW(),
                next_reminder_at = NOW() + INTERVAL '40 minutes',
                updated_at = NOW()
            WHERE id = %s
            """,
            (reminder_id,)
        )

def ensure_bot_session_table():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_sessions (
                client_id TEXT PRIMARY KEY,
                cookies_json TEXT NOT NULL,
                source_hash TEXT,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def load_bot_session(client_id):
    ensure_bot_session_table()
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT cookies_json, source_hash, updated_at
            FROM bot_sessions
            WHERE client_id = %s
            """,
            (str(client_id),),
        ).fetchone()


def save_bot_session(client_id, cookies_json, source_hash=None):
    ensure_bot_session_table()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO bot_sessions (client_id, cookies_json, source_hash, updated_at)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (client_id)
            DO UPDATE SET
                cookies_json = EXCLUDED.cookies_json,
                source_hash = COALESCE(EXCLUDED.source_hash, bot_sessions.source_hash),
                updated_at = NOW()
            """,
            (str(client_id), cookies_json, source_hash),
        )

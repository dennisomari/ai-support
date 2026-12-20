from contextlib import AbstractContextManager
from functools import lru_cache
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.config import settings


def _check_connection(connection: psycopg.Connection[dict[str, Any]]) -> None:
    connection.execute("")


@lru_cache(maxsize=1)
def get_pool() -> ConnectionPool[psycopg.Connection[dict[str, Any]]]:
    return ConnectionPool[psycopg.Connection[dict[str, Any]]](
        settings.database_dsn,
        min_size=1,
        max_size=5,
        kwargs={
            "autocommit": True,
            "row_factory": dict_row,
            "prepare_threshold": None,
        },
        check=_check_connection,
        open=True,
    )


def connect() -> AbstractContextManager[psycopg.Connection[dict[str, Any]]]:
    """Borrow a pooled connection; it goes back to the pool when released."""
    return get_pool().connection()


def start_event(gmail_message_id: str) -> dict[str, Any] | None:
    """Claim a message once, or retry a failed or abandoned event."""
    with connect() as connection:
        return connection.execute(
            """
            INSERT INTO events (gmail_message_id) VALUES (%s)
            ON CONFLICT (gmail_message_id) DO UPDATE
                SET attempts = events.attempts + 1,
                    status = 'processing',
                    error = NULL,
                    claimed_at = now()
                WHERE events.status = 'failed'
                    OR (
                        events.status = 'processing'
                        AND events.claimed_at < now() - interval '15 minutes'
                    )
            RETURNING id, attempts
            """,
            (gmail_message_id,),
        ).fetchone()


def finish_event(event_id: int, status: str, result: dict[str, Any]) -> None:
    with connect() as connection:
        connection.execute(
            """
            UPDATE events
            SET status = %s, result = %s, error = NULL, processed_at = now()
            WHERE id = %s
            """,
            (status, Jsonb(result), event_id),
        )


def fail_event(event_id: int, error: str) -> None:
    with connect() as connection:
        connection.execute(
            "UPDATE events SET status = 'failed', error = %s WHERE id = %s",
            (error[:4000], event_id),
        )


def upsert_ticket(gmail_thread_id: str, customer_email: str, subject: str) -> int:
    with connect() as connection:
        row = connection.execute(
            """
            INSERT INTO tickets (gmail_thread_id, customer_email, subject)
            VALUES (%s, %s, %s)
            ON CONFLICT (gmail_thread_id) DO UPDATE SET updated_at = now()
            RETURNING id
            """,
            (gmail_thread_id, customer_email, subject),
        ).fetchone()
        if row is None:
            raise RuntimeError("Ticket insert did not return an ID.")
        return row["id"]


def update_ticket(
    ticket_id: int,
    status: str,
    category: str | None = None,
    proposed_action: str | None = None,
) -> None:
    with connect() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = %s,
                category = COALESCE(%s, category),
                proposed_action = %s,
                updated_at = now()
            WHERE id = %s
            """,
            (status, category, proposed_action, ticket_id),
        )


def save_message(
    ticket_id: int,
    gmail_message_id: str,
    direction: str,
    from_address: str,
    body: str,
) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO messages (
                ticket_id, gmail_message_id, direction, from_address, body
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (gmail_message_id) DO NOTHING
            """,
            (ticket_id, gmail_message_id, direction, from_address, body),
        )


def list_sections() -> list[str]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT DISTINCT section FROM knowledge_base ORDER BY section"
        ).fetchall()
        return [row["section"] for row in rows]


def get_section(section: str) -> list[dict[str, str]]:
    with connect() as connection:
        return connection.execute(
            """
            SELECT section, title, content
            FROM knowledge_base
            WHERE section = %s
            ORDER BY id
            """,
            (section,),
        ).fetchall()


def get_sections(sections: list[str]) -> list[dict[str, str]]:
    with connect() as connection:
        return connection.execute(
            """
            SELECT section, title, content
            FROM knowledge_base
            WHERE section = ANY(%s)
            ORDER BY section, id
            """,
            (sections,),
        ).fetchall()


def list_events(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as connection:
        return connection.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT %s",
            (limit,),
        ).fetchall()


def list_tickets(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as connection:
        return connection.execute(
            "SELECT * FROM tickets ORDER BY updated_at DESC LIMIT %s",
            (limit,),
        ).fetchall()


def list_messages(ticket_id: int) -> list[dict[str, Any]]:
    with connect() as connection:
        return connection.execute(
            "SELECT * FROM messages WHERE ticket_id = %s ORDER BY id",
            (ticket_id,),
        ).fetchall()


def list_knowledge_base() -> list[dict[str, Any]]:
    with connect() as connection:
        return connection.execute(
            "SELECT * FROM knowledge_base ORDER BY section, id"
        ).fetchall()


def update_knowledge_base_entry(
    entry_id: int,
    title: str,
    content: str,
) -> dict[str, Any] | None:
    with connect() as connection:
        return connection.execute(
            """
            UPDATE knowledge_base
            SET title = %s, content = %s, updated_at = now()
            WHERE id = %s
            RETURNING *
            """,
            (title, content, entry_id),
        ).fetchone()

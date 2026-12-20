import logging
from email.utils import parseaddr
from typing import Any

from app import db as db
from app.ai.decide import decide
from app.gmail import (
    ESCALATED_LABEL,
    PROCESSED_LABEL,
    Gmail,
    find_reply,
    format_thread,
    get_body,
    get_headers,
    has_attachments,
    newer_messages,
    unanswered_messages,
)
from app.guards import skip_reason

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def handle_message(gmail: Gmail, message_id: str) -> None:
    event = db.start_event(message_id)
    if event is None:
        return
    try:
        status, result = process(gmail, message_id)
        gmail.add_label(message_id, PROCESSED_LABEL)
        db.finish_event(event["id"], status, result)
        logger.info("Message %s: %s (%s)", message_id, status, result)
    except Exception as error:
        db.fail_event(event["id"], str(error))
        if event["attempts"] >= MAX_ATTEMPTS:
            gmail.add_label(message_id, ESCALATED_LABEL)
            gmail.add_label(message_id, PROCESSED_LABEL)
            logger.error("Stopped retrying message %s after %s attempts", message_id, MAX_ATTEMPTS)
        raise
    
def process(gmail: Gmail, message_id: str) -> tuple[str, dict[str, Any]]:
    message = gmail.get_message(message_id)
    headers = get_headers(message)
    reason = skip_reason(message, headers, gmail.address)
    if reason:
        return "skipped", {"reason": reason}

    sender = parseaddr(headers.get("from", ""))[1] or headers.get("from", "unknown")
    ticket_id = db.upsert_ticket(message["threadId"], sender, headers.get("subject", ""))
    db.save_message(ticket_id, message_id, "in", sender, get_body(message))

    thread = gmail.get_thread(message["threadId"])

    sent = find_reply(thread, message)
    if sent:
        db.save_message(ticket_id, sent["id"], "out", gmail.address, get_body(sent))
        if not gmail.is_escalated(thread):
            db.update_ticket(ticket_id, "answered")
        return "processed", {"reason": "A reply had already been sent."}

    if gmail.is_escalated(thread):
        return "skipped", {"reason": "A colleague currently owns this thread"}

    if any (
        not skip_reason(item, get_headers(item), gmail.address)
        for item in newer_messages(thread, message_id)    
    ):
        return "skipped", {"reason": "A newer message in this thread will be answered."}

    attachments = any(has_attachments(item) for item in unanswered_messages(thread, message))
    decision = decide(format_thread(thread, gmail.address), attachments)

    if decision.action == "escalate":
        db.update_ticket(ticket_id, "escalated", decision.section, decision.proposed_action)
        gmail.add_label(message_id, ESCALATED_LABEL)

    sent = gmail.send_reply(message, decision.reply)
    db.save_message(ticket_id, sent["id"], "out", gmail.address, decision.reply)

    if decision.action == "reply":
        db.update_ticket(ticket_id, "answered", decision.section)
    return "processed", decision.model_dump()









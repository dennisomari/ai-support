import base64
import html
import re
from email.message import EmailMessage
from email.utils import parseaddr
from html.parser import HTMLParser
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.config import settings

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
PROCESSED_LABEL = "ai-processed"
ESCALATED_LABEL = "needs-human"

QUOTE_HEADER = re.compile(r"^On [^\n]*(?:\n[^\n]*)?wrote:[ \t\r]*$", re.MULTILINE)


class Gmail:
    def __init__(self) -> None:
        client_id, client_secret, refresh_token = settings.require_google_credentials()
        credentials = Credentials(
            token = None,
            refresh_token = refresh_token,
            token_uri = "https://oauth2.googleapis.com/token",
            client_secret = client_secret,
            scopes = SCOPES,
            )
        self.service = build("gmail", "v1", credentials, cache_discovery=False)
        self.users = self.service.users()
        profile = self.users.getProfile(userId="me").execute()
        self.address = profile["emailAddress"]
        self.label_ids = self._ensure_labels()

    def _ensure_labels(self) -> dict[str, str]:
        response = self.users.labels().list(userId="me").execute()
        ids = {label["name"]: label["id"] for label in response.get("labels", [])}
        for name in (PROCESSED_LABEL, ESCALATED_LABEL):
            if name not in ids:
                label = self.users.labels().create(userId="me", body={"name": name}).execute()
                ids[name] = label["id"]
        return ids

    def list_new_message_ids(self, max_results: int = 10) -> list[str]:
        response = (
            self.users.messages()
            .list(
                userId="me",
                q=f"in:inbox -label:{PROCESSED_LABEL}",
                maxResults=max_results,
            )
            .execute()
        )
        return [message["id"] for message in reversed(response.get("messages", []))]

    def get_message(self, message_id: str) -> dict[str, Any]:
        return self.users.messages().get(userId="me", id=message_id, format="full").execute()

    def get_thread(self, thread_id: str) -> dict[str, Any]:
        return self.users.threads().get(userId="me", id=thread_id, format="full").execute()

    def add_label(self, message_id: str, name: str) -> None:
        try:
            label_id = self.label_ids[name]
        except KeyError as error:
            raise ValueError(f"Unknown Gmail label: {name}") from error
        self.users.messages().modify(
            userId="me", id=message_id, body={"addLabelIds": [label_id]}
        ).execute()
    
    def is_escalated(self, thread: dict[str, Any]) -> bool:
        label_id = self.label_ids[ESCALATED_LABEL]
        return any(label_id in item.get("labelIds", []) for item in thread.get("messages", []))
    
    def send_reply(self, message: dict[str, Any], body: str) -> dict[str, Any]:
        headers = get_headers(message)
        message_id = headers.get("message-id")
        sender = headers.get("reply-to") or headers.get("from")
        if not message_id or not sender:
            raise ValueError("Cannot reply: incoming email is missing From or Message-ID.")

        subject = " ".join(headers.get("subject", "").split())
        reply = EmailMessage()
        reply["To"] = sender
        reply["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        reply["In-Reply-To"] = message_id
        references = " ".join(f"{headers.get("references", "")} {message_id}".split())
        reply["References"] = references
        reply["Auto-Submitted"] = "auto-replied"
        reply.set_content(body)
        raw = base64.urlsafe_b64encode(reply.as_bytes()).decode("ascii")
        return (
            self.users.messages()
            .send(userId="me", body={"raw": raw, "threadId": message["threadId"]})
            .execute()
        )
def get_headers(message: dict[str, Any]) -> dict[str, str]:
    headers = message.get("payload", {}).get("headers", [])
    return {header["name"].lower(): header["value"] for header in headers}

class _TextExtractor(HTMLParser):
    """Collect the visible text of an HTML email, leaving out quoted history"""
    
    BLOCKS = frozenset({"br", "p", "div", "li", "tr", "h1", "h2", "h3"})
    HIDDEN = frozenset({"style", "script", "head", "blockquote"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.hidden += 1
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.HIDDEN and self.hidden:
            self.hidden -= 1

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

def _htlm_to_text(markup: str) -> str:
    parser = _TextExtractor()
    parser.feed(markup)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)

def _decode(part: dict[str, Any]) -> str:
    data = part["body"]["data"]
    raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
    match = re.search(
        r'charset="?([\w.:-]+)', get_headers({"payload": part}).get("content-type", "")
    )
    try:
        return raw.decode(match[1] if match else "utf-8", errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")
def get_body(message: dict[str, Any]) -> str:
    def find(part:dict[str, Any], mime_type: str) -> str:
        if part.get("filename"):
            return ""
        if part.get("mimeType") == mime_type and part.get("body", {}).get("data"):
            return _decode(part)
        for child in part.get("parts", []):
            text = find(child, mime_type)
            if text:
                return text
        return ""

    payload = message.get("payload", {})
    return(
        find(payload, "text/plain")
        or _htlm_to_text(find(payload, "text/html"))
        or html.unescape(message.get("snippet", ""))
    )
                  
def  has_attachments(message: dict[str, Any]) -> bool:
    def walk(part: dict[str, Any]) -> bool:
        return bool(part.get("filename")) or any (walk(child) for child in part.get("parts", []))

    return walk(message.get("payload", {}))

def strip_quoted(text: str) -> str:
    quote = QUOTE_HEADER.search(text)
    if quote:
        text = text[: quote.start()]
    return "\n".join(line for line in text.splitlines() if not line.startswith(">")).strip()

def find_reply(thread: dict[str, Any], message: dict[str, Any]) -> dict[str, Any] | None:
    """Return the reply we already sent to this messae if there is one."""
    message_id = get_headers(message).get("message-id", "").strip()
    if not message_id:
        return None
    for item in thread.get("messages", []):
        in_reply_to = get_headers(item).get("in-reply-to", "").strip()
        if "SENT" in item.get("labelIds", []) and in_reply_to == message_id:
            return item
    return None

def newer_messages(thread: dict[str, Any], message_id: str) -> list[dict[str, Any]]:
    messages = thread.get("messages", [])
    for index, item in enumerate(messages):
        if item.get("id") == message_id:
            return messages[index + 1 :]
    return []

def unanswered_messages(thread: dict[str, Any], message: dict[str, Any]) -> list[dict[str, Any]]:
    """This message plus any earlier ones received since our last reply."""
    pending: list[dict[str, Any]] = []
    for item in thread.get("messages", []):
        if item.get("id") == message.get("id"):
            break
        if "SENT" in item.get("labelIds", []):
            pending.clear()
        else:
            pending.append(item)
    return [*pending, message]

def format_thread(thread: dict[str, Any], own_address: str) -> str:
    messages = thread.get("messages", [])
    if not messages:
        return ""
    first_headers = get_headers(messages[0])
    parts = [f"Subject: {first_headers.get('subject', '')}"]
    for item in messages:
        sender  = get_headers(item).get("from", "")
        ours = parseaddr(sender)[1].casefold() == own_address.casefold()
        role = "Harbor & Pine support" if ours else "Customer"
        parts.append(f"{role} ({sender}):\n{strip_quoted(get_body(item))}")
    return "\n\n".join(parts)









        
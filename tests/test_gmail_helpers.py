import base64

from app.gmail import get_body, get_headers, has_attachments


def test_extracts_plain_text_from_nested_mime_parts() -> None:
    encoded = base64.urlsafe_b64encode(b"Hello").decode("ascii").rstrip("=")
    message = {
        "payload": {
            "mimeType": "multipart/alternative",
            "parts": [{"mimeType": "text/plain", "body": {"data": encoded}}],
        }
    }
    assert get_body(message) == "Hello"


def test_extracts_headers_case_insensitively_and_checks_attachments() -> None:
    message = {
        "payload": {
            "headers": [{"name": "Subject", "value": "Help"}],
            "parts": [{"filename": "photo.jpg", "mimeType": "image/jpeg"}],
        }
    }
    assert get_headers(message) == {"subject": "Help"}
    assert has_attachments(message)

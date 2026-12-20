from email.utils import parseaddr
from typing import Any


def skip_reason(message: dict[str, Any], headers: dict[str, str], own_address: str) -> str | None:
    if "SENT" in message.get("labelIds", []):
        return "sent by us"
    sender = parseaddr(headers.get("from", ""))[1]
    if sender.casefold() == own_address.casefold():
        return "from our own address"
    auto_submitted = headers.get("auto-submitted", "no").strip().casefold()
    if auto_submitted != "no":
        return f"auto-submitted: {auto_submitted}"
    if headers.get("precedence", "").strip().casefold() in {"bulk", "list", "junk"}:
        return "bulk or list mail"
    return None

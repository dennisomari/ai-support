import logging 
import threading
import time

from app.config import settings
from app.gmail import Gmail
from app.pipeline import handle_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",  
)
logger = logging.getLogger("poller")

_lock = threading.Lock()
_gmail: Gmail | None = None

def poll_once() -> int:
    global _gmail
    with _lock:
        try:
            if _gmail is None:
                _gmail = Gmail()
            message_ids = _gmail.list_new_message_ids()
        except Exception:
            _gmail = None
            raise
        for message_id in message_ids:
            try: 
                handle_message(_gmail, message_id)
            except Exception:
                logger.exception("Could not process Gmail message %s", message_id)
        return len(message_ids)


def main() -> None:
    if settings.poll_interval_seconds < 1:
        raise ValueError("POLL_INTERVAL_SECONDS must be at least 1.")
    logger.info("Polling Gmail every %s seconds", settings.poll_interval_seconds)
    while True:
        try:
            count = poll_once()
            if count:
                logger.info("Checked %s new messages", count)
        except Exception:
            logger.exception("Gmail polling pass failed")
        time.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    main()
            
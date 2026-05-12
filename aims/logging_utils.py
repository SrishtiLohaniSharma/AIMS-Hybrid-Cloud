import json
import logging
from datetime import datetime, timezone

from aims.config import AIMS_LOG_LEVEL


logging.basicConfig(level=AIMS_LOG_LEVEL, format="%(message)s")
logger = logging.getLogger("aims.listener")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def log_event(level, event, **fields):
    record = {
        "timestamp": utc_now(),
        "level": logging.getLevelName(level),
        "event": event,
        **fields,
    }
    logger.log(level, json.dumps(record, sort_keys=True))

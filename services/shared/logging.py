import logging
import contextvars
from pythonjsonlogger import jsonlogger
from datetime import datetime

_correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")

def set_correlation_id(cid: str) -> None:
    _correlation_id_var.set(cid)

def get_correlation_id() -> str:
    return _correlation_id_var.get()

class CorrelationIdFilter(logging.Filter):
    def filter(self, record):
        record.correlation_id = get_correlation_id()
        return True

def setup_logging(service_name: str, level: str = 'INFO') -> logging.Logger:
    logger = logging.getLogger(service_name)
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter(
            '%(timestamp)s %(level)s %(name)s %(message)s %(correlation_id)s',
            rename_fields={"levelname": "level", "name": "service_name", "asctime": "timestamp"}
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.addFilter(CorrelationIdFilter())

    return logger

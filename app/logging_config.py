import logging
import re
import sys
import traceback

import structlog


_SAFE_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
_configured = False


def safe_device_id(device_id: str) -> str:
    if _SAFE_IDENTIFIER.fullmatch(device_id):
        return device_id
    return "***"


def redact_sensitive_fields(logger, method_name, event_dict):
    for key in event_dict:
        if isinstance(key, str) and key.lower() in _SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def format_safe_exception(logger, method_name, event_dict):
    exc_info = event_dict.pop("exc_info", None)
    if not exc_info:
        return event_dict
    if exc_info is True:
        exc_info = sys.exc_info()
    if isinstance(exc_info, BaseException):
        exc_info = (type(exc_info), exc_info, exc_info.__traceback__)
    exception_type, _, traceback_object = exc_info
    frames = traceback.extract_tb(traceback_object) if traceback_object else []
    stack = "".join(
        f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}\n'
        for frame in frames
    )
    event_dict["exception"] = stack + exception_type.__name__
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False

    if not any(getattr(handler, "_netpulse_handler", False) for handler in app_logger.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler._netpulse_handler = True
        handler.setFormatter(
            structlog.stdlib.ProcessorFormatter(
                processors=[
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    format_safe_exception,
                    structlog.processors.JSONRenderer(),
                ],
                foreign_pre_chain=[
                    structlog.contextvars.merge_contextvars,
                    structlog.processors.add_log_level,
                    structlog.processors.TimeStamper(fmt="iso", key="timestamp"),
                    redact_sensitive_fields,
                ],
            )
        )
        app_logger.addHandler(handler)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", key="timestamp"),
            redact_sensitive_fields,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    _configured = True
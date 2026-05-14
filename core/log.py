"""Structured JSON logging for SCM Security.

Usage:
    from core.log import setup_logging

    logger = setup_logging('scm_scanner', verbose=True)
    logger.info('Scan complete', extra={'run_id': 'abc123', 'controls': 14})
"""

import json
import logging
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        obj = {
            'timestamp': datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'line': record.lineno,
        }

        if record.exc_info and record.exc_info[0]:
            obj['exception'] = self.formatException(record.exc_info)

        extra_keys = self._extra_keys(record)
        for key in extra_keys:
            val = record.__dict__[key]
            if val is None:
                continue
            try:
                json.dumps(val)
                obj[key] = val
            except (TypeError, ValueError):
                obj[key] = str(val)

        return json.dumps(obj, ensure_ascii=False)

    @staticmethod
    def _extra_keys(record: logging.LogRecord) -> set:
        std_attrs = {
            'args', 'asctime', 'created', 'exc_info', 'exc_text', 'filename',
            'funcName', 'id', 'levelname', 'levelno', 'lineno', 'module',
            'msecs', 'message', 'msg', 'name', 'pathname', 'process',
            'processName', 'relativeCreated', 'stack_info', 'thread',
            'threadName', 'taskName',
        }
        return set(record.__dict__.keys()) - std_attrs


def setup_logging(name: str = 'scm', verbose: bool = False) -> logging.Logger:
    """Create a logger with JSON output to stdout."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    if logger.handlers:
        logger.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    return logger

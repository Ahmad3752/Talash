"""Logging setup and helpers."""

import logging
import traceback


def configure_logging(level: str) -> None:
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # At INFO these log request URLs, and Gemini takes its API key in the URL.
    for name in ("httpx", "httpx2", "httpcore", "LiteLLM"):
        logging.getLogger(name).setLevel(logging.WARNING)


def log_failure(logger: logging.Logger, message: str, exc: Exception) -> None:
    """Log where an exception came from but not its text.

    Validation and LLM errors quote the data they failed on, which here is a
    person's CV.
    """
    cause = f" caused by {type(exc.__cause__).__name__}" if exc.__cause__ else ""
    frames = "".join(traceback.format_tb(exc.__traceback__))
    logger.error("%s: %s%s\n%s", message, type(exc).__name__, cause, frames)

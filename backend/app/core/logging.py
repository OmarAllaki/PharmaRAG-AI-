"""Structured logging and centralized exception handlers."""

import logging
import sys
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


def configure_logging(debug: bool = False) -> logging.Logger:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    logger = logging.getLogger("pharmarag")
    logger.setLevel(level)
    return logger


def register_exception_handlers(app: FastAPI) -> None:
    logger = logging.getLogger("pharmarag.errors")

    @app.exception_handler(ValueError)
    async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
        logger.warning("Validation error: %s", str(exc))
        return JSONResponse(
            status_code=400,
            content={"detail": str(exc), "error_type": "validation_error"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal server error occurred.",
                "error_type": "internal_server_error",
            },
        )

"""Exception handlers that return errors in the OpenAPI ``Error`` format."""

import logging
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.error import ErrorResponse

logger = logging.getLogger(__name__)

REQUEST_PARTS = frozenset({"body", "path", "query"})

VALIDATION_MESSAGES: dict[str, str] = {
    "missing": "câmp obligatoriu",
    "string_too_short": "trebuie să aibă cel puțin {min_length} caractere",
    "string_too_long": "poate avea cel mult {max_length} caractere",
    "string_type": "trebuie să fie text",
    "greater_than_equal": "trebuie să fie cel puțin {ge}",
    "less_than_equal": "trebuie să fie cel mult {le}",
    "int_parsing": "trebuie să fie un număr întreg",
    "int_type": "trebuie să fie un număr întreg",
    "int_from_float": "trebuie să fie un număr întreg",
    "bool_parsing": "trebuie să fie true sau false",
    "bool_type": "trebuie să fie true sau false",
    "enum": "valoare invalidă (permise: {expected})",
    "json_invalid": "JSON invalid",
    "string_pattern_mismatch": "format invalid",
    "date_parsing": "trebuie să fie o dată validă (AAAA-LL-ZZ)",
    "date_from_datetime_parsing": "trebuie să fie o dată validă (AAAA-LL-ZZ)",
    "time_parsing": "trebuie să fie o oră validă (HH:MM)",
    "model_attributes_type": "corpul cererii trebuie să fie un obiect JSON",
}


def build_error(status_code: int, message: str) -> JSONResponse:
    """Create a JSON response in the common error format."""
    body = ErrorResponse(
        status=status_code,
        error=HTTPStatus(status_code).phrase,
        message=message,
        timestamp=datetime.now(UTC),
    )
    return JSONResponse(
        status_code=status_code, content=body.model_dump(mode="json")
    )


def _describe_validation_error(error: dict[str, Any]) -> str:
    location = [
        str(part) for part in error["loc"] if part not in REQUEST_PARTS
    ]
    field = ".".join(location) or "corpul cererii"
    context = dict(error.get("ctx", {}))
    if "expected" in context:
        context["expected"] = str(context["expected"]).replace(" or ", ", ")
    if error["type"] == "string_too_short" and context.get("min_length") == 1:
        return f"{field}: nu poate fi gol"
    template = VALIDATION_MESSAGES.get(error["type"])
    try:
        text = template.format(**context) if template else None
    except KeyError:
        text = None
    return f"{field}: {text or error['msg']}"


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Convert HTTP exceptions to the common error format."""
    if exc.status_code == status.HTTP_404_NOT_FOUND and exc.detail in (
        None,
        "Not Found",
    ):
        message = "Resursa cerută nu există."
    elif exc.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
        message = "Metoda HTTP nu este permisă pentru această resursă."
    else:
        message = str(exc.detail)
    response = build_error(exc.status_code, message)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Report invalid input as ``400 Bad Request``."""
    details = "; ".join(
        _describe_validation_error(error) for error in exc.errors()
    )
    return build_error(
        status.HTTP_400_BAD_REQUEST, f"Date de intrare invalide – {details}."
    )


async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Hide unexpected errors behind a generic ``500`` message."""
    logger.exception("Unhandled error on %s %s", request.method, request.url)
    return build_error(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "A apărut o eroare internă. Încercați din nou mai târziu.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the application."""
    app.add_exception_handler(
        StarletteHTTPException,
        http_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(Exception, unhandled_exception_handler)

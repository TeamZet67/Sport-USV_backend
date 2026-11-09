"""Error payload returned by every failing request."""

from datetime import datetime

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Error format defined by the ``Error`` schema in the OpenAPI spec."""

    status: int
    error: str
    message: str
    timestamp: datetime

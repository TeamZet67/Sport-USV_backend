"""Reusable field types for the API schemas."""

from datetime import time
from typing import Annotated

from pydantic import PlainSerializer

ClockTime = Annotated[
    time,
    PlainSerializer(
        lambda value: value.strftime("%H:%M"),
        return_type=str,
        when_used="json",
    ),
]
"""A time of day exchanged as ``HH:MM``, as in the OpenAPI examples."""

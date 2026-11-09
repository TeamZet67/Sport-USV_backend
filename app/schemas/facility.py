"""Request and response schemas for facilities."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

MAX_DB_INT = 2_147_483_647


class FacilityType(StrEnum):
    """Kinds of facilities supported by the application."""

    SPORTS_FIELD = "SPORTS_FIELD"
    POOL = "POOL"
    GYM = "GYM"


class CamelModel(BaseModel):
    """Base schema that exposes fields in camelCase, as in the OpenAPI spec."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class FacilityInput(CamelModel):
    """Payload for creating or replacing a facility."""

    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=150),
    ]
    type: FacilityType
    description: str | None = None
    location: Annotated[str | None, Field(max_length=255)] = None
    capacity: Annotated[int, Field(ge=1, le=MAX_DB_INT)]
    slot_duration_minutes: Annotated[int, Field(ge=15, le=MAX_DB_INT)]
    is_active: bool = True
    image_url: Annotated[str | None, Field(max_length=500)] = None


class Facility(FacilityInput):
    """Facility returned by the API."""

    id: int

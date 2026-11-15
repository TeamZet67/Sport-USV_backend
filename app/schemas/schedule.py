"""Request and response schemas for facility schedules."""

from typing import Annotated, Self

from pydantic import Field, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.base import CamelModel
from app.schemas.types import ClockTime


class ScheduleInput(CamelModel):
    """Opening hours for one day (1 = Monday … 7 = Sunday)."""

    day_of_week: Annotated[int, Field(ge=1, le=7)]
    open_time: ClockTime
    close_time: ClockTime

    @model_validator(mode="after")
    def check_hours(self) -> Self:
        """Require the closing time to be after the opening time."""
        if self.close_time <= self.open_time:
            raise PydanticCustomError(
                "closing_before_opening",
                "ora de închidere trebuie să fie după ora de deschidere",
            )
        return self


class Schedule(ScheduleInput):
    """Opening hours returned by the API."""

    id: int
    facility_id: int

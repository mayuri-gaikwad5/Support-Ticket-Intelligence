from typing import Literal
from pydantic import BaseModel, Field


class TicketSubmissionRequest(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    description: str = Field(min_length=5, max_length=5000)
    customer_name: str = Field(min_length=2, max_length=150)
    customer_email: str = Field(min_length=5, max_length=255)


class AcceptedResolutionRequest(BaseModel):
    resolution: dict = Field(min_length=1)


class TicketStatusRequest(BaseModel):
    status: Literal["Open", "In Progress", "Resolved", "Closed"]

from typing import Literal

from pydantic import BaseModel, Field

Section = Literal["paddle-boards", "shelving", "returns-and-warranty", "shipping", "other"]


class Classification(BaseModel):
    section: Section
    language: str
    needs_human: bool
    reason: str
    acknowledgement: str


class Issue(BaseModel):
    product: Literal["paddle-board", "shelving"]
    problem: Literal[
        "missing-accessory",
        "slow-leak",
        "seam-split",
        "missing-hardware",
        "damaged-panels",
        "damaged-frame",
        "wrong-finish",
    ]
    order_number: str | None = None
    days_since_delivery: int | None = None
    valve_checked: bool = False
    part_numbers: list[str] = Field(default_factory=list)


class AgentReply(BaseModel):
    action: Literal["reply", "escalate"]
    reply: str
    reasoning: str
    enough_information: bool
    promises_an_action: bool
    issue: Issue | None = None


class Decision(BaseModel):
    action: Literal["reply", "escalate"]
    section: str
    reply: str
    reason: str
    proposed_action: str | None = None

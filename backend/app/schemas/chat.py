"""Private messaging payloads."""
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.auth import AccountRole


class ChatContactOut(BaseModel):
    id: str
    role: AccountRole
    name: str
    username: str
    location: str


class ChatThreadCreate(BaseModel):
    recipient_role: AccountRole
    recipient_id: str = Field(min_length=1, max_length=40)


class ChatThreadOut(BaseModel):
    id: str
    farmer_id: str
    farmer_name: str
    farmer_username: str
    farmer_village: str
    recipient_role: AccountRole
    recipient_id: str
    recipient_name: str
    recipient_username: str
    updated_at: datetime
    last_message: str | None = None


class ChatMessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class ChatMessageOut(BaseModel):
    id: str
    thread_id: str
    sender_role: AccountRole
    sender_id: str
    sender_name: str
    body: str
    created_at: datetime

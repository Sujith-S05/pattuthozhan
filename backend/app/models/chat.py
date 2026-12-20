"""Private text conversations between farmers and their local suppliers/officers."""
from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from app.models.auth import AccountRole
from app.models.common import UtcDatetime
from app.utils.time import utcnow


class ChatThread(Document):
    farmer_id: str
    farmer_name: str
    farmer_username: str
    farmer_village: str
    taluk_cluster: str
    recipient_role: AccountRole
    recipient_id: str
    recipient_name: str
    recipient_username: str
    created_at: UtcDatetime = Field(default_factory=utcnow)
    updated_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "chat_threads"
        indexes = [
            IndexModel(
                [("farmer_id", ASCENDING), ("recipient_role", ASCENDING), ("recipient_id", ASCENDING)],
                name="uq_chat_thread_pair",
                unique=True,
            ),
            IndexModel([("farmer_id", ASCENDING), ("updated_at", DESCENDING)], name="ix_chat_farmer_threads"),
            IndexModel(
                [("recipient_role", ASCENDING), ("recipient_id", ASCENDING), ("updated_at", DESCENDING)],
                name="ix_chat_recipient_threads",
            ),
        ]


class ChatMessage(Document):
    thread_id: str
    sender_role: AccountRole
    sender_id: str
    sender_name: str
    body: str = Field(min_length=1, max_length=2000)
    created_at: UtcDatetime = Field(default_factory=utcnow)

    class Settings:
        name = "chat_messages"
        indexes = [
            IndexModel([("thread_id", ASCENDING), ("created_at", ASCENDING)], name="ix_chat_thread_messages")
        ]

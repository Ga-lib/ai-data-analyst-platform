from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Conversation(BaseModel):
    """
    One chat thread about one dataset, stored in the 'conversations' collection.
    Messages are embedded: they are always read together as one thread.
    """

    dataset_id: str
    user_id: str
    messages: list[dict] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_firestore_dict(self) -> dict:
        return self.model_dump()

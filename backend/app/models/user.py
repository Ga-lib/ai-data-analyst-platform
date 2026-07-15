from datetime import datetime, timezone

from pydantic import BaseModel, EmailStr, Field


class User(BaseModel):
    """
    Represents a user document stored in the 'users' Firestore collection.
    Firestore auto-generates the document ID, so we don't store an 'id'
    field inside the document itself -- it's attached separately when read.
    """

    email: EmailStr
    hashed_password: str
    full_name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_firestore_dict(self) -> dict:
        """Converts the model into a dict Firestore can store."""
        return self.model_dump()
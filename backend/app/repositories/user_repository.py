from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.database import get_db
from app.models.user import User

COLLECTION_NAME = "users"


class UserRepository:
    """
    Wraps all Firestore operations for the 'users' collection.
    Keeping this separate from API routes and business logic is what
    makes this a proper repository pattern -- routes never talk to
    Firestore directly.
    """

    def __init__(self):
        self.db = get_db()
        self.collection = self.db.collection(COLLECTION_NAME)

    def get_by_email(self, email: str) -> tuple[str, dict] | None:
        """
        Returns (document_id, document_data) or None if not found.

        New accounts are saved in small letters. The spelling as typed is tried too,
        for accounts that were saved with capital letters before.
        """
        for value in dict.fromkeys((email.lower(), email)):
            query = self.collection.where(filter=FieldFilter("email", "==", value)).limit(1).stream()
            for doc in query:
                return doc.id, doc.to_dict()
        return None

    def get_by_id(self, user_id: str) -> dict | None:
        doc = self.collection.document(user_id).get()
        return doc.to_dict() if doc.exists else None

    def create(self, user: User) -> str:
        """Creates a new user document. Returns the new document's ID."""
        _, doc_ref = self.collection.add(user.to_firestore_dict())
        return doc_ref.id
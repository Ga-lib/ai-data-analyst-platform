from datetime import datetime, timezone

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.database import get_db
from app.models.conversation import Conversation

COLLECTION_NAME = "conversations"


class ConversationRepository:
    def __init__(self):
        self.db = get_db()
        self.collection = self.db.collection(COLLECTION_NAME)

    def create(self, conversation: Conversation) -> str:
        _, doc_ref = self.collection.add(conversation.to_firestore_dict())
        return doc_ref.id

    def get_by_id(self, conversation_id: str) -> dict | None:
        doc = self.collection.document(conversation_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        data["id"] = doc.id
        return data

    def append_messages(self, conversation_id: str, messages: list[dict]) -> None:
        self.collection.document(conversation_id).update({
            "messages": firestore.ArrayUnion(messages),
            "updated_at": datetime.now(timezone.utc),
        })

    def list_by_user(self, user_id: str) -> list[dict]:
        query = self.collection.where(filter=FieldFilter("user_id", "==", user_id)).stream()
        results = []
        for doc in query:
            data = doc.to_dict()
            data["id"] = doc.id
            results.append(data)
        results.sort(key=lambda d: d["updated_at"], reverse=True)
        return results

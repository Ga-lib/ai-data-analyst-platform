from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.database import get_db
from app.models.analysis import Analysis

COLLECTION_NAME = "analyses"


class AnalysisRepository:
    def __init__(self):
        self.db = get_db()
        self.collection = self.db.collection(COLLECTION_NAME)

    def create(self, analysis: Analysis) -> str:
        _, doc_ref = self.collection.add(analysis.to_firestore_dict())
        return doc_ref.id

    def get_by_id(self, analysis_id: str) -> dict | None:
        doc = self.collection.document(analysis_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        data["id"] = doc.id
        return data

    def list_by_user(self, user_id: str) -> list[dict]:
        query = self.collection.where(filter=FieldFilter("user_id", "==", user_id)).stream()
        results = []
        for doc in query:
            data = doc.to_dict()
            data["id"] = doc.id
            results.append(data)
        results.sort(key=lambda d: d["created_at"], reverse=True)
        return results

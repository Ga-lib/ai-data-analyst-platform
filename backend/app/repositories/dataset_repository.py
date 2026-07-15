from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.database import get_db
from app.models.dataset import Dataset

COLLECTION_NAME = "datasets"


class DatasetRepository:
    def __init__(self):
        self.db = get_db()
        self.collection = self.db.collection(COLLECTION_NAME)

    def create(self, dataset: Dataset) -> str:
        _, doc_ref = self.collection.add(dataset.to_firestore_dict())
        return doc_ref.id

    def get_by_id(self, dataset_id: str) -> dict | None:
        doc = self.collection.document(dataset_id).get()
        return doc.to_dict() if doc.exists else None

    def list_by_user(self, user_id: str) -> list[dict]:
        query = (
            self.collection.where(filter=FieldFilter("user_id", "==", user_id))
            .order_by("created_at", direction="DESCENDING")
            .stream()
        )
        results = []
        for doc in query:
            data = doc.to_dict()
            data["id"] = doc.id
            results.append(data)
        return results
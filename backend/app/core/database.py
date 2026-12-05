import json
from contextlib import contextmanager

import firebase_admin
import structlog
from firebase_admin import credentials, firestore

from app.core.config import get_settings

logger = structlog.get_logger()

settings = get_settings()

_firestore_client = None


def init_db() -> None:
    """
    Initializes the Firebase Admin SDK and Firestore client.
    Called once on app startup via the FastAPI lifespan hook.
    """
    global _firestore_client

    if settings.FIREBASE_CREDENTIALS_JSON:
        cred = credentials.Certificate(json.loads(settings.FIREBASE_CREDENTIALS_JSON))
    elif settings.FIREBASE_CREDENTIALS_PATH:
        cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
    else:
        raise RuntimeError("Set FIREBASE_CREDENTIALS_PATH or FIREBASE_CREDENTIALS_JSON.")
    firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})

    _firestore_client = firestore.client()

    logger.info("firestore_connected", project_id=settings.FIREBASE_PROJECT_ID)


def get_db():
    """
    Returns the initialized Firestore client. Import and call this
    anywhere you need database access (e.g. in repository classes).
    """
    if _firestore_client is None:
        raise RuntimeError("Firestore has not been initialized yet. Call init_db() first.")
    return _firestore_client


def close_db() -> None:
    firebase_admin.delete_app(firebase_admin.get_app())
    logger.info("firestore_connection_closed")
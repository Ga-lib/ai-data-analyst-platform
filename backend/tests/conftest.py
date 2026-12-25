"""Dummy settings, so the tests run without a .env file or real keys."""
import os

for name in ("FIREBASE_PROJECT_ID", "JWT_SECRET_KEY", "GROQ_API_KEY"):
    os.environ.setdefault(name, "test-only")

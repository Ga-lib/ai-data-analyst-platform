from groq import Groq

from app.core.config import get_settings

settings = get_settings()

_groq_client = None


def get_groq_client() -> Groq:
    global _groq_client
    if _groq_client is None:
        _groq_client = Groq(api_key=settings.GROQ_API_KEY)
    return _groq_client


GROQ_MODEL = "llama-3.3-70b-versatile"
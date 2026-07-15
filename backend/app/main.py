from contextlib import asynccontextmanager
from app.api.v1.deps import get_current_user
from fastapi import Depends
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.core.config import get_settings
from app.core.database import close_db, init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    yield
    # Shutdown
    close_db()


app = FastAPI(
    title="AI Data Analyst Platform API",
    description="Multi-agent AI system for automated data analysis.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "ok",
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health/db", tags=["Health"])
async def db_health_check():
    from app.core.database import get_db

    db = get_db()
    test_ref = db.collection("_health_check").document("ping")
    test_ref.set({"status": "ok"})
    doc = test_ref.get()

    return {"firestore_connected": doc.exists, "data": doc.to_dict()}


@app.get("/api/v1/me", tags=["Health"])
async def read_current_user(current_user: dict = Depends(get_current_user)):
    return {"email": current_user["email"], "full_name": current_user["full_name"]}
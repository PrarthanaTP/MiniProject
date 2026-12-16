from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import repositories
from .config import settings
from .database.connection import init_db
from .rag.embedder import _model, vectors_available


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()

    if vectors_available():
        try:
            _model()
        except Exception as exc:  # noqa: BLE001
            print(f"Vector model initialization failed: {exc}")

    yield


app = FastAPI(title="AI Codebase Onboarding Assistant", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(repositories.router, prefix="/api")


@app.get("/health")
def health():
    return {"ok": True}

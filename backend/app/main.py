from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, notebooks, notes, sources
from app.core.config import is_openai_configured, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="MiniNoteBook API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(notebooks.router)
app.include_router(sources.router)
app.include_router(chat.router)
app.include_router(notes.router)


@app.get("/health")
async def health():
    return {"status": "ok", "openai_configured": is_openai_configured()}

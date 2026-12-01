import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.retrieval.pipeline import build_pipeline

STATIC_DIR = Path(__file__).parent / "static"
MODEL_NAME = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=10)


@asynccontextmanager
async def lifespan(app):
    if getattr(app.state, "pipeline", None) is None:
        try:
            app.state.pipeline = build_pipeline()
        except Exception:
            app.state.pipeline = build_pipeline(with_graph=False)
        app.state.pipeline.retriever.search("warm up", k=1)
    yield
    close = getattr(app.state.pipeline, "close", None)
    if close:
        close()


app = FastAPI(title="Insurance document Q&A", lifespan=lifespan)


def clean_components(hit):
    raw = hit.get("components") or {}
    out = {}
    if isinstance(raw, dict):
        for name, rank in raw.items():
            if isinstance(rank, (int, float)):
                out[str(name)] = int(rank)
    return out


def serialize_hit(hit, position):
    return {
        "chunk_id": hit.get("chunk_id"),
        "rank": int(hit.get("rank") or position),
        "score": float(hit.get("score") or 0.0),
        "document_id": hit.get("document_id"),
        "page": hit.get("page"),
        "dataset": hit.get("dataset"),
        "text": hit.get("text") or "",
        "components": clean_components(hit),
    }


def serialize_citation(citation):
    return {
        "chunk_id": citation.get("chunk_id"),
        "quote": citation.get("quote") or "",
        "start": int(citation.get("start") or 0),
        "end": int(citation.get("end") or 0),
    }


@app.get("/api/health")
def health():
    pipeline = app.state.pipeline
    return {"status": "ok", "model": MODEL_NAME, "graph": getattr(pipeline, "driver", None) is not None}


@app.post("/api/ask")
def ask(body: AskRequest):
    pipeline = app.state.pipeline
    result = pipeline.ask(body.question, k=body.k)
    citations = [serialize_citation(c) for c in (result.get("citations") or [])]
    declined = bool(result.get("declined", not result.get("can_answer", True)))
    reason = result.get("reason") or result.get("decline_reason")
    retrieved = [serialize_hit(h, i + 1) for i, h in enumerate(result.get("retrieved") or [])]
    facts = {}
    lookup = getattr(pipeline, "facts_for_chunk", None)
    if lookup and not declined:
        for chunk_id in dict.fromkeys(c["chunk_id"] for c in citations):
            facts[chunk_id] = lookup(chunk_id)
    return {
        "question": body.question,
        "answer": None if declined else result.get("answer"),
        "declined": declined,
        "reason": reason if declined else None,
        "citations": [] if declined else citations,
        "retrieved": retrieved,
        "facts": facts,
    }


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")

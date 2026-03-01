import uuid
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from sessions import session_manager
from dotenv import load_dotenv

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Subtext Chat Analysis API starting...")
    yield
    print("Shutting down.")


app = FastAPI(
    title="Subtext — Real-Time AI Chat Analysis",
    description="Analyze chat messages in real-time: sentiment, intent, topics, toxicity.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    text: str
    session_id: str | None = None
    message_id: str | None = None


class BatchAnalyzeRequest(BaseModel):
    messages: list[str]
    session_id: str | None = None


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "subtext-chat-analysis",
        "active_sessions": session_manager.active_sessions,
    }


@app.post("/analyze")
def analyze_message(request: AnalyzeRequest):
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Message text cannot be empty.")

    session_id = request.session_id or str(uuid.uuid4())
    message_id = request.message_id or str(uuid.uuid4())[:8]

    analyzer = session_manager.get_or_create(session_id)

    try:
        result = analyzer.analyze_message(message_id, request.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "session_id": session_id,
        **result.to_dict(),
    }


@app.post("/analyze/stream")
async def analyze_stream(request: AnalyzeRequest):
    """Stream analysis events via SSE. Events: start, analysis, done."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Message text cannot be empty.")

    session_id = request.session_id or str(uuid.uuid4())
    message_id = request.message_id or str(uuid.uuid4())[:8]

    analyzer = session_manager.get_or_create(session_id)

    async def event_generator():
        async for event in analyzer.analyze_stream(message_id, request.text):
            yield f"data: {event}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/analyze/batch")
def analyze_batch(request: BatchAnalyzeRequest):
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages list cannot be empty.")
    if len(request.messages) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 messages per batch.")

    session_id = request.session_id or str(uuid.uuid4())
    analyzer = session_manager.get_or_create(session_id)

    results = []
    for i, text in enumerate(request.messages):
        if text.strip():
            result = analyzer.analyze_message(f"batch_{i}", text)
            results.append(result.to_dict())

    return {
        "session_id": session_id,
        "analyzed": len(results),
        "results": results,
    }


@app.get("/summary/{session_id}")
def get_summary(session_id: str):
    analyzer = session_manager.get_or_create(session_id)
    summary = analyzer.get_conversation_summary(session_id)
    return summary.to_dict()


@app.delete("/session/{session_id}")
def delete_session(session_id: str):
    deleted = session_manager.delete(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
    return {"message": f"Session '{session_id}' deleted."}


@app.get("/sessions")
def list_sessions():
    return {
        "active_sessions": session_manager.active_sessions,
        "session_ids": session_manager.list_sessions(),
    }

import json
import time
import asyncio
from dataclasses import dataclass, field, asdict
from typing import AsyncGenerator

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage


@dataclass
class MessageAnalysis:
    message_id: str
    text: str
    timestamp: float

    sentiment: str = ""
    sentiment_score: float = 0.0
    intent: str = ""
    topics: list[str] = field(default_factory=list)
    toxicity: str = ""
    language: str = ""
    word_count: int = 0
    latency_ms: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ConversationSummary:
    session_id: str
    message_count: int
    overall_sentiment: str
    dominant_topics: list[str]
    key_intents: list[str]
    summary: str
    latency_ms: float

    def to_dict(self) -> dict:
        return asdict(self)


ANALYSIS_SYSTEM_PROMPT = """You are a conversational analysis engine.
For each message, respond ONLY with a JSON object (no markdown, no explanation):

{
  "sentiment": "positive|neutral|negative",
  "sentiment_score": <float between -1.0 and 1.0>,
  "intent": "question|statement|command|complaint|compliment|other",
  "topics": ["topic1", "topic2"],
  "toxicity": "safe|caution|toxic",
  "language": "<ISO 639-1 code, e.g. en>"
}

Rules:
- topics should be 1-4 concise noun phrases
- sentiment_score: 1.0 = very positive, 0.0 = neutral, -1.0 = very negative
"""

SUMMARY_SYSTEM_PROMPT = """You are a conversation analysis assistant.
Given a series of chat messages, respond ONLY with a JSON object (no markdown):

{
  "overall_sentiment": "positive|neutral|negative|mixed",
  "dominant_topics": ["topic1", "topic2", "topic3"],
  "key_intents": ["intent1", "intent2"],
  "summary": "<2-3 sentence summary of the conversation>"
}
"""


class ChatAnalyzer:
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
        self._message_history: list[dict] = []

    def analyze_message(self, message_id: str, text: str) -> MessageAnalysis:
        analysis = MessageAnalysis(
            message_id=message_id,
            text=text,
            timestamp=time.time(),
            word_count=len(text.split()),
        )

        start = time.perf_counter()

        try:
            response = self.llm.invoke([
                SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
                HumanMessage(content=f'Analyze this message: "{text}"'),
            ])

            parsed = json.loads(response.content.strip())

            analysis.sentiment = parsed.get("sentiment", "neutral")
            analysis.sentiment_score = float(parsed.get("sentiment_score", 0.0))
            analysis.intent = parsed.get("intent", "statement")
            analysis.topics = parsed.get("topics", [])
            analysis.toxicity = parsed.get("toxicity", "safe")
            analysis.language = parsed.get("language", "en")

        except json.JSONDecodeError:
            analysis.sentiment = "neutral"
            analysis.intent = "statement"
            analysis.toxicity = "safe"
        except Exception as e:
            print(f"Analysis error for message {message_id}: {e}")

        analysis.latency_ms = (time.perf_counter() - start) * 1000

        self._message_history.append({
            "id": message_id,
            "text": text,
            "sentiment": analysis.sentiment,
            "intent": analysis.intent,
            "topics": analysis.topics,
        })

        return analysis

    async def analyze_stream(
        self, message_id: str, text: str
    ) -> AsyncGenerator[str, None]:
        """Stream analysis events (SSE-compatible)."""
        yield json.dumps({"event": "start", "message_id": message_id})

        result = await asyncio.to_thread(self.analyze_message, message_id, text)

        yield json.dumps({"event": "analysis", "data": result.to_dict()})
        yield json.dumps({"event": "done", "latency_ms": result.latency_ms})

    def get_conversation_summary(self, session_id: str) -> ConversationSummary:
        if not self._message_history:
            return ConversationSummary(
                session_id=session_id,
                message_count=0,
                overall_sentiment="neutral",
                dominant_topics=[],
                key_intents=[],
                summary="No messages to summarize.",
                latency_ms=0.0,
            )

        history_text = "\n".join(
            f'[{m["id"]}] ({m["sentiment"]}/{m["intent"]}) {m["text"]}'
            for m in self._message_history[-50:]
        )

        start = time.perf_counter()

        try:
            response = self.llm.invoke([
                SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
                HumanMessage(content=f"Conversation messages:\n{history_text}"),
            ])
            parsed = json.loads(response.content.strip())
        except Exception:
            parsed = {
                "overall_sentiment": "neutral",
                "dominant_topics": [],
                "key_intents": [],
                "summary": "Unable to generate summary.",
            }

        latency_ms = (time.perf_counter() - start) * 1000

        return ConversationSummary(
            session_id=session_id,
            message_count=len(self._message_history),
            overall_sentiment=parsed.get("overall_sentiment", "neutral"),
            dominant_topics=parsed.get("dominant_topics", []),
            key_intents=parsed.get("key_intents", []),
            summary=parsed.get("summary", ""),
            latency_ms=round(latency_ms, 2),
        )

    def reset(self):
        self._message_history.clear()

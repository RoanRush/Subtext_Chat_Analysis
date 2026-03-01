# 💬 Subtext — Real-Time AI Chat Analysis

A **real-time conversational analysis system** that processes chat streams with **<200ms backend latency**, extracting sentiment, intent, topics, and toxicity signals from every message.

## Features

- **Real-time analysis** — sentiment, intent, topic extraction, toxicity detection per message
- **SSE streaming** — Server-Sent Events endpoint for live analysis integration
- **Batch processing** — ingest existing chat logs in bulk
- **Conversation summaries** — rolling AI-generated summaries of full conversations
- **Session management** — isolated analysis contexts per conversation
- **<200ms target latency** — optimized prompts using GPT-4o-mini

## Architecture

```
Chat Message
     │
     ▼
FastAPI (/analyze)
     │
     ▼
ChatAnalyzer
     │
     ├── LLM Prompt (GPT-4o-mini)
     │       └── Returns: sentiment, score, intent, topics, toxicity, language
     │
     ├── Session Store (in-memory)
     │
     └── Message Analysis Result ──► JSON Response / SSE Stream
```

## Quickstart

```bash
# 1. Clone the repo
git clone https://github.com/RoanRush/subtext-chat-analysis.git
cd subtext-chat-analysis

# 2. Set up environment
cp .env.example .env
# Add your OPENAI_API_KEY to .env

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the API
uvicorn main:app --reload
```

API: `http://localhost:8000`  
Docs: `http://localhost:8000/docs`

## Example Requests

### Analyze a message
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"text": "This product is absolutely amazing!", "session_id": "session_1"}'
```

```json
{
  "session_id": "session_1",
  "message_id": "a1b2c3d4",
  "text": "This product is absolutely amazing!",
  "sentiment": "positive",
  "sentiment_score": 0.92,
  "intent": "compliment",
  "topics": ["product", "customer feedback"],
  "toxicity": "safe",
  "language": "en",
  "latency_ms": 147.3
}
```

### Stream analysis (SSE)
```bash
curl -X POST http://localhost:8000/analyze/stream \
  -H "Content-Type: application/json" \
  -d '{"text": "Can you explain how this works?", "session_id": "session_1"}'
```

### Get conversation summary
```bash
curl http://localhost:8000/summary/session_1
```

```json
{
  "session_id": "session_1",
  "message_count": 12,
  "overall_sentiment": "positive",
  "dominant_topics": ["product", "customer support", "pricing"],
  "key_intents": ["question", "compliment"],
  "summary": "The conversation involved a customer asking about product features and pricing, with an overall positive tone. The customer expressed satisfaction with the support received.",
  "latency_ms": 183.4
}
```

## API Endpoints

| Method | Endpoint                     | Description                              |
|--------|------------------------------|------------------------------------------|
| GET    | `/health`                    | Health check + active session count      |
| POST   | `/analyze`                   | Analyze a single message                 |
| POST   | `/analyze/stream`            | Stream analysis via SSE                  |
| POST   | `/analyze/batch`             | Analyze multiple messages at once        |
| GET    | `/summary/{session_id}`      | Get conversation-level summary           |
| DELETE | `/session/{session_id}`      | Delete a session                         |
| GET    | `/sessions`                  | List all active session IDs              |

## Analysis Fields

| Field             | Values                                                 |
|-------------------|--------------------------------------------------------|
| `sentiment`       | `positive` / `neutral` / `negative`                   |
| `sentiment_score` | Float from -1.0 (very negative) to 1.0 (very positive)|
| `intent`          | `question` / `statement` / `command` / `complaint` / `compliment` / `other` |
| `topics`          | List of 1–4 noun phrases                              |
| `toxicity`        | `safe` / `caution` / `toxic`                          |
| `language`        | ISO 639-1 code (e.g., `en`, `es`, `hi`)               |

## Tech Stack

- **FastAPI** — high-performance async API framework
- **GPT-4o-mini** — low-latency LLM for real-time analysis
- **LangChain** — LLM prompt management
- **SSE (Server-Sent Events)** — streaming analysis delivery
- **Docker** — containerized deployment

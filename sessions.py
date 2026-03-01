from analyzer.chat_analyzer import ChatAnalyzer


class SessionManager:
    """In-memory session store mapping session IDs to ChatAnalyzer instances."""

    def __init__(self, max_sessions: int = 500):
        self._sessions: dict[str, ChatAnalyzer] = {}
        self._max_sessions = max_sessions

    def get_or_create(self, session_id: str) -> ChatAnalyzer:
        if session_id not in self._sessions:
            if len(self._sessions) >= self._max_sessions:
                oldest = next(iter(self._sessions))
                del self._sessions[oldest]
            self._sessions[session_id] = ChatAnalyzer()
        return self._sessions[session_id]

    def delete(self, session_id: str) -> bool:
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    @property
    def active_sessions(self) -> int:
        return len(self._sessions)

    def list_sessions(self) -> list[str]:
        return list(self._sessions.keys())


session_manager = SessionManager()

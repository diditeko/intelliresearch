"""
Cost Tracker — tracks Anthropic API token usage and estimated cost per query session.

Usage
-----
    from src.core.cost_tracker import CostTracker, get_tracker

    tracker = get_tracker()                          # global singleton
    tracker.start_session(session_id)
    tracker.record(session_id, model, input_tok, output_tok)
    summary = tracker.session_summary(session_id)
    tracker.end_session(session_id)

LangChain integration
---------------------
    Attach the CallbackHandler to any chain/LLM:

        from src.core.cost_tracker import CostCallbackHandler
        llm.invoke(prompt, config={"callbacks": [CostCallbackHandler(session_id)]})

    Or configure at the ChatAnthropic level so every call is captured automatically.

Pricing (USD per million tokens, as of 2025-04)
-------------------------------------------------
    claude-opus-4-6      : $15 in / $75 out
    claude-sonnet-4-6    : $3  in / $15 out
    claude-haiku-4-5     : $0.80 in / $4 out
    claude-sonnet-4-5-*  : $3  in / $15 out  (legacy sonnet 4.5)
    claude-haiku-3-5-*   : $0.80 in / $4 out (legacy haiku 3.5)
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pricing table — USD per 1 million tokens
# ---------------------------------------------------------------------------

_PRICING: Dict[str, Dict[str, float]] = {
    # Claude 4 family
    "claude-opus-4-6":          {"input": 15.00, "output": 75.00},
    "claude-sonnet-4-6":        {"input":  3.00, "output": 15.00},
    "claude-haiku-4-5":         {"input":  0.80, "output":  4.00},
    # Claude 4.5 legacy (versioned IDs)
    "claude-sonnet-4-5":        {"input":  3.00, "output": 15.00},
    "claude-haiku-3-5":         {"input":  0.80, "output":  4.00},
    # Fallback for unknown models
    "_default":                 {"input":  3.00, "output": 15.00},
}


def _price_per_million(model: str) -> Dict[str, float]:
    """Return pricing for the given model, falling back to _default."""
    for prefix, pricing in _PRICING.items():
        if prefix == "_default":
            continue
        if model.startswith(prefix):
            return pricing
    return _PRICING["_default"]


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Return estimated USD cost for a single LLM call."""
    p = _price_per_million(model)
    return (input_tokens * p["input"] + output_tokens * p["output"]) / 1_000_000


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class CallRecord:
    """One LLM API call."""
    agent: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class SessionCost:
    """Aggregated cost data for one research session."""
    session_id: str
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ended_at: Optional[datetime] = None
    calls: List[CallRecord] = field(default_factory=list)

    # ---- computed properties ------------------------------------------------

    @property
    def total_input_tokens(self) -> int:
        return sum(c.input_tokens for c in self.calls)

    @property
    def total_output_tokens(self) -> int:
        return sum(c.output_tokens for c in self.calls)

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    @property
    def total_cost_usd(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    @property
    def num_calls(self) -> int:
        return len(self.calls)

    def by_agent(self) -> Dict[str, Dict[str, Any]]:
        """Group stats by agent name."""
        agents: Dict[str, Dict[str, Any]] = {}
        for c in self.calls:
            if c.agent not in agents:
                agents[c.agent] = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
            agents[c.agent]["calls"] += 1
            agents[c.agent]["input_tokens"] += c.input_tokens
            agents[c.agent]["output_tokens"] += c.output_tokens
            agents[c.agent]["cost_usd"] += c.cost_usd
        return agents

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "num_calls": self.num_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "by_agent": self.by_agent(),
        }


# ---------------------------------------------------------------------------
# CostTracker — thread-safe singleton
# ---------------------------------------------------------------------------

class CostTracker:
    """
    Thread-safe, in-memory tracker for API costs across sessions.

    One session = one research workflow run (keyed by the DB session UUID).
    """

    def __init__(self) -> None:
        self._sessions: Dict[str, SessionCost] = {}
        self._lock = threading.Lock()
        self._global: SessionCost = SessionCost(session_id="__global__")

    # ---- session lifecycle --------------------------------------------------

    def start_session(self, session_id: str) -> SessionCost:
        """Create a new cost-tracking session."""
        with self._lock:
            session = SessionCost(session_id=session_id)
            self._sessions[session_id] = session
            logger.debug(f"CostTracker: started session {session_id[:8]}")
            return session

    def end_session(self, session_id: str) -> Optional[SessionCost]:
        """Mark session as ended (keeps data for reporting)."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session:
                session.ended_at = datetime.now(timezone.utc)
                logger.info(
                    f"CostTracker: session {session_id[:8]} ended — "
                    f"{session.num_calls} calls, "
                    f"{session.total_tokens:,} tokens, "
                    f"${session.total_cost_usd:.4f}"
                )
            return session

    # ---- recording ----------------------------------------------------------

    def record(
        self,
        session_id: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        agent: str = "unknown",
    ) -> CallRecord:
        """
        Record one LLM API call.

        Creates the session automatically if it was never started
        (e.g. direct calls outside the normal workflow).
        """
        cost = estimate_cost(model, input_tokens, output_tokens)
        record = CallRecord(
            agent=agent,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionCost(session_id=session_id)
            self._sessions[session_id].calls.append(record)
            self._global.calls.append(record)

        logger.debug(
            f"CostTracker [{session_id[:8]}] {agent} — "
            f"in={input_tokens} out={output_tokens} cost=${cost:.5f}"
        )
        return record

    def record_from_response(
        self,
        session_id: str,
        response: Any,
        agent: str = "unknown",
        model: str = "",
    ) -> Optional[CallRecord]:
        """
        Extract token usage from a LangChain AIMessage or Anthropic response
        and record it.

        Supports:
          - LangChain AIMessage with ``response_metadata["usage"]``
          - LangChain AIMessage with ``usage_metadata``
          - Raw Anthropic SDK ``Message`` with ``usage`` attribute
        """
        try:
            in_tok, out_tok, detected_model = 0, 0, model

            # LangChain AIMessage — newer usage_metadata field
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                meta = response.usage_metadata
                in_tok = getattr(meta, "input_tokens", 0) or meta.get("input_tokens", 0)
                out_tok = getattr(meta, "output_tokens", 0) or meta.get("output_tokens", 0)

            # LangChain AIMessage — response_metadata["usage"]
            elif hasattr(response, "response_metadata"):
                rm = response.response_metadata or {}
                usage = rm.get("usage", {})
                in_tok = usage.get("input_tokens", 0)
                out_tok = usage.get("output_tokens", 0)
                detected_model = rm.get("model", model) or model

            # Raw Anthropic SDK Message
            elif hasattr(response, "usage"):
                usage = response.usage
                in_tok = getattr(usage, "input_tokens", 0)
                out_tok = getattr(usage, "output_tokens", 0)
                detected_model = getattr(response, "model", model) or model

            if in_tok == 0 and out_tok == 0:
                logger.debug(f"CostTracker: no token data in response for {agent}")
                return None

            return self.record(session_id, detected_model, in_tok, out_tok, agent)

        except Exception as exc:
            logger.warning(f"CostTracker: failed to parse response usage — {exc}")
            return None

    # ---- reporting ----------------------------------------------------------

    def session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Return cost summary dict for a session, or None if not found."""
        with self._lock:
            session = self._sessions.get(session_id)
            return session.to_dict() if session else None

    def global_summary(self) -> Dict[str, Any]:
        """Return aggregate stats across all sessions."""
        with self._lock:
            return {
                "total_sessions": len(self._sessions),
                "total_calls": self._global.num_calls,
                "total_input_tokens": self._global.total_input_tokens,
                "total_output_tokens": self._global.total_output_tokens,
                "total_tokens": self._global.total_tokens,
                "total_cost_usd": round(self._global.total_cost_usd, 6),
            }

    def all_sessions(self) -> List[Dict[str, Any]]:
        """Return summaries for every tracked session."""
        with self._lock:
            return [s.to_dict() for s in self._sessions.values()]

    def clear_session(self, session_id: str) -> bool:
        """Remove a session from memory (frees RAM for long-running servers)."""
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                return True
            return False


# ---------------------------------------------------------------------------
# LangChain callback handler
# ---------------------------------------------------------------------------

try:
    from langchain_core.callbacks.base import BaseCallbackHandler

    class CostCallbackHandler(BaseCallbackHandler):
        """
        LangChain callback that records token usage after every LLM call.

        Attach to a chain via ``config={"callbacks": [CostCallbackHandler(session_id, agent)]}``,
        or pass directly to ``ChatAnthropic(callbacks=[...])``.
        """

        def __init__(self, session_id: str, agent: str = "unknown", tracker: Optional[CostTracker] = None) -> None:
            super().__init__()
            self.session_id = session_id
            self.agent = agent
            self.tracker = tracker or get_tracker()

        def on_llm_end(self, response: Any, **kwargs: Any) -> None:
            """Called after every LLM call with the full LLMResult."""
            try:
                # LLMResult.llm_output contains usage for Anthropic
                llm_output = getattr(response, "llm_output", {}) or {}
                usage = llm_output.get("usage", {})
                in_tok = usage.get("input_tokens", 0)
                out_tok = usage.get("output_tokens", 0)
                model = llm_output.get("model", "")

                # Also check generations[0][0].message.response_metadata
                if in_tok == 0 and hasattr(response, "generations") and response.generations:
                    gen = response.generations[0][0] if response.generations[0] else None
                    if gen and hasattr(gen, "message"):
                        msg = gen.message
                        rm = getattr(msg, "response_metadata", {}) or {}
                        usage2 = rm.get("usage", {})
                        in_tok = usage2.get("input_tokens", 0)
                        out_tok = usage2.get("output_tokens", 0)
                        model = model or rm.get("model", "")

                if in_tok or out_tok:
                    self.tracker.record(self.session_id, model, in_tok, out_tok, self.agent)

            except Exception as exc:
                logger.debug(f"CostCallbackHandler: parse error — {exc}")

except ImportError:
    # langchain_core not installed — callback handler simply unavailable
    class CostCallbackHandler:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            logger.warning("CostCallbackHandler unavailable: langchain_core not installed")


# ---------------------------------------------------------------------------
# Global singleton
# ---------------------------------------------------------------------------

_tracker: Optional[CostTracker] = None
_tracker_lock = threading.Lock()


def get_tracker() -> CostTracker:
    """Return the process-wide CostTracker singleton (created on first call)."""
    global _tracker
    if _tracker is None:
        with _tracker_lock:
            if _tracker is None:
                _tracker = CostTracker()
    return _tracker

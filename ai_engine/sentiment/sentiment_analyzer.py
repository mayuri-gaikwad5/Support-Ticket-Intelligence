"""Public sentiment-analysis interface used by the backend."""

from ai_engine.sentiment.clause_sentiment import analyze_ticket_sentiment

analyze_sentiment = analyze_ticket_sentiment

__all__ = ["analyze_sentiment", "analyze_ticket_sentiment"]

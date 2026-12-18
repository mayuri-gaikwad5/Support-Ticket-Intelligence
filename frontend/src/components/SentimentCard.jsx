
import React from "react";
import { percent } from "../hooks/useTicketAnalysis";

function SentimentCard({ sentimentResult }) {
  if (!sentimentResult) return null;

  return (
    <article className="insight-card">
      <span className="eyebrow">04 / TONE</span>

      <h2>Sentiment</h2>

      <div className="sentiment-line">
        <strong>{sentimentResult.sentiment}</strong>
        <span>{percent(sentimentResult.score)} confidence</span>
      </div>

      <small>Model: {sentimentResult.model}</small>
    </article>
  );
}

export default SentimentCard;

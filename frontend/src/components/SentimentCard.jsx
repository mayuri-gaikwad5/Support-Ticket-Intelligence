import React from "react";
import { percent } from "../hooks/useTicketAnalysis";

function SentimentCard({ sentimentResult }) {
  if (!sentimentResult) return null;

  const isMixed = sentimentResult.sentiment === "Mixed";

  return (
    <article className="insight-card">
      <span className="eyebrow">04 / TONE</span>

      <h2>Sentiment</h2>

      <div className="sentiment-line">
        <strong>{sentimentResult.sentiment}</strong>
        <span>
          {percent(sentimentResult.score)} {isMixed ? "overall-ticket score" : "confidence"}
        </span>
      </div>

      {isMixed && (
        <div className="sentiment-clauses">
          <small>Clause-level analysis</small>
          <ul>
            {(sentimentResult.clause_sentiments || []).map((clause) => (
              <li key={clause.clause_number}>
                <span>{clause.text}</span>
                <strong>{clause.sentiment}</strong>
              </li>
            ))}
          </ul>
        </div>
      )}

      <small>Model: {sentimentResult.model}</small>
    </article>
  );
}

export default SentimentCard;


import React from "react";
import { statusLabel } from "../hooks/useTicketAnalysis";

function TeamRecommendation({
  categoryResult,
  isOutOfScope,
  teamRecommendation,
  recommendationStatus,
  confirmedPrimary,
  confirmedSecondary,
}) {
  if (!categoryResult || isOutOfScope) {
    return null;
  }

  const teams = teamRecommendation?.recommended_teams || [];

  return (
    <section className="panel results">
      <div className="section-heading">
        <div>
          <span className="eyebrow">03 / TEAM ROUTING</span>
          <h2>Support team recommendation</h2>
          <p>Recommended teams based on the ticket classification and issue details.</p>
        </div>

        <span
          className={`status-tag ${
            recommendationStatus === "confirmed"
              ? "status-success"
              : recommendationStatus === "provisional"
                ? "status-warning"
                : "status-neutral"
          }`}
        >
          {statusLabel(recommendationStatus)}
        </span>
      </div>

      {teams.length > 0 ? (
        <div className="kb-results">
          {teams.map((item, index) => (
            <article className="kb-card" key={item.team || index}>
              <span className="eyebrow">{item.role}</span>

              <h3>{item.team}</h3>

              {item.related_issue && (
                <p className="detail-copy">
                  <strong>Related issue:</strong> {item.related_issue}
                </p>
              )}

              {item.reason && (
                <p className="detail-copy">{item.reason}</p>
              )}

              {item.evidence && (
                <div className="ticket-metadata">
                  <h4>Supporting evidence</h4>
                  <p>{item.evidence}</p>
                </div>
              )}
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state">
          {recommendationStatus === "unavailable"
            ? "Team recommendation is currently unavailable."
            : "No suitable support team recommendation is available."}
        </div>
      )}

      {recommendationStatus === "provisional" && (
        <p className="detail-copy">
          This is a provisional recommendation. Confirm the ticket
          classification to finalize team routing.
        </p>
      )}

      {recommendationStatus === "confirmed" && (
        <p className="success-message">
          Team recommendation regenerated using the confirmed categories:
          {" "}
          {[confirmedPrimary, ...(confirmedSecondary || [])]
            .filter(Boolean)
            .join(", ")}
        </p>
      )}
    </section>
  );
}

export default TeamRecommendation;

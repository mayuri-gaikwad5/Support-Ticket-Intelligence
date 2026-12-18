
import React from "react";

function KnowledgeBase({
  knowledgeBaseResult,
  feedbackStatus,
  handleFeedback,
  percent,
}) {
  if (!knowledgeBaseResult) return null;

  const results = knowledgeBaseResult.results || [];

  return (
    <section className="panel results">
      <div className="section-heading">
        <div>
          <span className="eyebrow">05 / RECOMMENDATIONS</span>
          <h2>Knowledge base</h2>
          <p>
            Similar canonical issues and suggested resolution guidance.
          </p>
        </div>

        {results.length > 0 && (
          <span className="result-count">
            {results.length} results
          </span>
        )}
      </div>

      <div className="kb-summary">
        <strong>
          {knowledgeBaseResult.status === "candidate_match"
            ? "Potential knowledge-base matches found"
            : knowledgeBaseResult.status === "manual_review"
              ? "Manual review recommended"
              : "No matching verified issue found"}
        </strong>

        <p>{knowledgeBaseResult.message}</p>

        {knowledgeBaseResult.top_similarity_score !== undefined && (
          <span>
            Top similarity:{" "}
            {percent(knowledgeBaseResult.top_similarity_score)}
          </span>
        )}
      </div>

      {results.length > 0 ? (
        <div className="ticket-results">
          {results.map((item) => {
            const hasFeedback = Boolean(
              feedbackStatus?.[item.issue_id]
            );

            const isVerified =
              item.verification_status?.toLowerCase() === "verified";

            return (
              <article
                className="ticket-result"
                key={item.issue_id}
              >
                <div className="result-top">
                  <span>#{item.rank}</span>
                  <span>
                    Similarity: {percent(item.similarity_score)}
                  </span>
                </div>

                <h3>{item.issue_title}</h3>

                <div className="ticket-metadata">
                  <span>{item.category}</span>

                  {item.application && (
                    <span>{item.application}</span>
                  )}

                  {item.verification_status && (
                    <span>{item.verification_status}</span>
                  )}
                </div>

                {item.matched_query && (
                  <p className="detail-copy">
                    Matched issue: {item.matched_query}
                  </p>
                )}

                {item.diagnostic_steps && (
                  <div>
                    <h4>Diagnostic Steps</h4>
                    <p>{item.diagnostic_steps}</p>
                  </div>
                )}

                {isVerified && item.resolution_steps ? (
                  <div>
                    <h4>Resolution Steps</h4>
                    <p>{item.resolution_steps}</p>
                  </div>
                ) : (
                  <p className="detail-copy">
                    Resolution steps are not displayed because this
                    knowledge-base entry has not been verified.
                  </p>
                )}

                {item.escalation_conditions && (
                  <div>
                    <h4>Escalation Conditions</h4>
                    <p>{item.escalation_conditions}</p>
                  </div>
                )}

                <div className="feedback-actions">
                  {hasFeedback ? (
                    <p className="success-message">
                      Feedback submitted: {feedbackStatus[item.issue_id]}
                    </p>
                  ) : (
                    <>
                      <span>Was this recommendation helpful?</span>

                      <button
                        className="button button-accept"
                        onClick={() =>
                          handleFeedback(item, "accepted")
                        }
                      >
                        Accept
                      </button>

                      <button
                        className="button button-reject"
                        onClick={() =>
                          handleFeedback(item, "rejected")
                        }
                      >
                        Reject
                      </button>
                    </>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <div className="empty-state">
          <p>
            No knowledge-base recommendations available for this ticket.
          </p>
        </div>
      )}
    </section>
  );
}

export default KnowledgeBase;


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

        {knowledgeBaseResult.retrieval_mode === "hybrid" &&
          knowledgeBaseResult.top_rrf_score !== undefined ? (
          <span>
            Top hybrid rank score:{" "}
            {Number(knowledgeBaseResult.top_rrf_score).toFixed(4)}
          </span>
        ) : knowledgeBaseResult.top_similarity_score !== undefined ? (
          <span>
            Top dense similarity:{" "}
            {percent(knowledgeBaseResult.top_similarity_score)}
          </span>
        ) : null}
      </div>

      {results.length > 0 ? (
        <div className="ticket-results">
          {results.map((item) => {
            const hasFeedback = Boolean(
              feedbackStatus?.[item.issue_id]
            );

            const isVerified =
              item.verification_status?.toLowerCase() === "verified" &&
              item.guidance_eligible !== false;

            return (
              <article
                className="ticket-result"
                key={item.issue_id}
              >
                <div className="result-top">
                  <span>#{item.rank}</span>
                  <span>
                    {item.similarity_score != null
                      ? `Dense similarity: ${percent(item.similarity_score)}`
                      : item.rrf_score != null
                        ? `Hybrid rank score: ${Number(item.rrf_score).toFixed(4)}`
                        : "Similarity: N/A"}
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
                    {item.guidance_eligible === false
                      ? "Resolution steps are hidden because this result is discovery-only and has not met the relevance threshold."
                      : "Resolution steps are not displayed because this knowledge-base entry has not been verified."}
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

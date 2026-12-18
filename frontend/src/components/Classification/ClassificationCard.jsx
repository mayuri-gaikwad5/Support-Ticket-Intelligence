
import React from "react";
import {
  CATEGORIES,
  percent,
  statusLabel,
} from "../../hooks/useTicketAnalysis";

function ClassificationCard({
  categoryResult,
  confirmedPrimary,
  setConfirmedPrimary,
  confirmedSecondary,
  setConfirmedSecondary,
  confirmationStatus,
  setConfirmationStatus,
  confirmationLoading,
  handleConfirmClassification,
  toggleSecondaryCategory,
}) {
  if (!categoryResult) return null;

  const classificationStatus =
    categoryResult?.classification_status;

  const isOutOfScope =
    classificationStatus === "out_of_scope";

  const bart = categoryResult?.bart;
  const gemini = categoryResult?.gemini;

  const classificationReady =
    bart?.status === "classified" &&
    gemini?.status === "classified" &&
    !isOutOfScope;

  const primaryMatch =
    categoryResult?.comparison?.primary_match;

  return (
    <section className="panel analysis-panel">
      <div className="section-heading">
        <div>
          <span className="eyebrow">02 / CLASSIFICATION</span>
          <h2>Category classification</h2>
          <p>
            Independent predictions from BART and Gemini.
          </p>
        </div>

        <span
          className={`status-pill ${
            isOutOfScope
              ? "status-neutral"
              : classificationStatus === "matched"
                ? "status-success"
                : "status-warning"
          }`}
        >
          {statusLabel(classificationStatus)}
        </span>
      </div>

      {isOutOfScope ? (
        <div className="scope-banner">
          <div className="scope-icon">↗</div>
          <div>
            <strong>Request outside support scope</strong>
            <p>
              This request was identified as unrelated to
              organizational support.
            </p>
          </div>
        </div>
      ) : (
        <>
          <div className="model-grid">
            <article className="model-card">
              <div className="card-heading">
                <h3>BART prediction</h3>
                <span className="model-label">ZERO-SHOT</span>
              </div>

              {bart?.status === "classified" ? (
                <>
                  <div className="prediction-value">
                    {bart.predicted_category}
                  </div>

                  <div className="confidence-line">
                    <span>Top category score</span>
                    <strong>
                      {percent(bart.category_score)}
                    </strong>
                  </div>

                  <details className="expand-details">
                    <summary>View all category scores</summary>

                    <div className="score-list">
                      {Object.entries(
                        bart.category_scores || {}
                      )
                        .sort((a, b) => b[1] - a[1])
                        .map(([category, score]) => (
                          <div
                            className="score-item"
                            key={category}
                          >
                            <div className="score-label">
                              <span>{category}</span>
                              <strong>{percent(score)}</strong>
                            </div>

                            <div className="score-track">
                              <div
                                className="score-fill"
                                style={{
                                  width: `${Math.max(
                                    0,
                                    Math.min(100, score * 100)
                                  )}%`,
                                }}
                              />
                            </div>
                          </div>
                        ))}
                    </div>
                  </details>
                </>
              ) : (
                <div className="prediction-value muted">
                  {statusLabel(bart?.status)}
                </div>
              )}
            </article>

            <article className="model-card">
              <div className="card-heading">
                <h3>Gemini prediction</h3>
                <span className="model-label">VALIDATION</span>
              </div>

              <div className="prediction-value">
                {gemini?.primary_category || "Not available"}
              </div>

              <div className="gemini-meta">
                <span
                  className={`mini-status ${
                    gemini?.status === "classified"
                      ? "status-success"
                      : "status-warning"
                  }`}
                >
                  {statusLabel(gemini?.status)}
                </span>

                <span>
                  Secondary:{" "}
                  {gemini?.secondary_categories?.length
                    ? gemini.secondary_categories.join(", ")
                    : "None"}
                </span>
              </div>

              <details className="expand-details">
                <summary>
                  View reasoning and identified issues
                </summary>

                <p className="detail-copy">
                  {gemini?.reason || "No explanation available."}
                </p>

                <div className="identified-list">
                  <strong>Identified issues</strong>

                  {gemini?.identified_issues?.length ? (
                    gemini.identified_issues.map(
                      (issue, index) => (
                        <p key={index}>
                          {issue.issue} — {issue.category}
                        </p>
                      )
                    )
                  ) : (
                    <p>No individual issues identified.</p>
                  )}
                </div>
              </details>
            </article>
          </div>

          <div className="comparison-strip">
            <div>
              <strong>
                {primaryMatch === true
                  ? "Models agree"
                  : primaryMatch === false
                    ? "Model disagreement"
                    : "Human review required"}
              </strong>

              <p>
                {categoryResult?.comparison?.reason ||
                  "Review the model outputs before confirming classification."}
              </p>
            </div>

            <span className="status-pill status-warning">
              {primaryMatch === true ? "Matched" : "Review"}
            </span>
          </div>

          {classificationReady ? (
            <div className="confirmation-card">
              <div className="confirmation-heading">
                <div>
                  <span className="eyebrow">FINAL STEP</span>
                  <h3>Confirm classification</h3>
                  <p>
                    Choose the final categories based on the ticket.
                  </p>
                </div>
              </div>

              <div className="confirmation-controls">
                <div>
                  <label htmlFor="confirmed-primary">
                    Primary category
                  </label>

                  <select
                    id="confirmed-primary"
                    value={confirmedPrimary}
                    onChange={(event) => {
                      const value = event.target.value;
                      setConfirmedPrimary(value);
                      setConfirmationStatus("");
                      setConfirmedSecondary((previous) =>
                        previous.filter((item) => item !== value)
                      );
                    }}
                  >
                    <option value="">
                      Select primary category
                    </option>

                    {CATEGORIES.map((category) => (
                      <option key={category} value={category}>
                        {category}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <span className="field-label">
                    Secondary categories
                  </span>

                  <div className="category-options">
                    {CATEGORIES.filter(
                      (category) => category !== confirmedPrimary
                    ).map((category) => (
                      <label
                        className="category-option"
                        key={category}
                      >
                        <input
                          type="checkbox"
                          checked={confirmedSecondary.includes(category)}
                          onChange={(event) =>
                            toggleSecondaryCategory(
                              category,
                              event.target.checked
                            )
                          }
                        />
                        <span>{category}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>

              <div className="confirm-footer">
                <button
                  className="button button-primary"
                  onClick={handleConfirmClassification}
                  disabled={
                    confirmationLoading ||
                    !confirmedPrimary ||
                    confirmationStatus !== ""
                  }
                >
                  {confirmationLoading
                    ? "Saving..."
                    : confirmationStatus
                      ? "Confirmed"
                      : "Confirm classification"}
                </button>

                {confirmationStatus && (
                  <span className="success-message">
                    {confirmationStatus}
                  </span>
                )}
              </div>
            </div>
          ) : (
            <div className="review-notice">
              <strong>Human review required</strong>
              <p>
                One or both models did not return a valid
                in-scope classification. No final category
                can be confirmed.
              </p>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default ClassificationCard;


import React from "react";
import { PRIORITY_FIELDS, statusLabel } from "../hooks/useTicketAnalysis";

function PriorityCard({
  priorityResult,
  prioritySignals,
  priorityEditing,
  prioritySaving,
  priorityConfirmed,
  updatePrioritySignal,
  handleConfirmPriority,
  setPriorityEditing,
  setPrioritySignals,
}) {
  if (!priorityResult) return null;

  const displayedSignals = priorityEditing
    ? prioritySignals
    : priorityConfirmed
      ? priorityResult.confirmed_signals
      : priorityResult.signals;

  const startEditing = () => {
    setPrioritySignals({
      ...(priorityResult.confirmed_signals || priorityResult.signals),
    });
    setPriorityEditing(true);
  };

  const cancelEditing = () => {
    setPrioritySignals({
      ...(priorityResult.confirmed_signals || priorityResult.signals),
    });
    setPriorityEditing(false);
  };

  return (
    <article className="insight-card priority-card">
      <div className="priority-heading">
        <div>
          <span className="eyebrow">03 / URGENCY</span>
          <h2>Ticket priority</h2>
        </div>

        <span
          className={`large-tag ${
            priorityResult.status === "Review"
              ? "tag-warning"
              : "tag-primary"
          }`}
        >
          {priorityResult.status === "Review"
            ? "Review"
            : priorityResult.priority}
        </span>
      </div>

      <p className="priority-reason">{priorityResult.reason}</p>

      <div className="priority-signal-heading">
        <strong>Impact signals</strong>
        <span className="model-label">GEMINI EXTRACTION</span>
      </div>

      <div className="priority-signals-grid">
        {PRIORITY_FIELDS.map(({ field, label, options }) => (
          <div className="priority-signal" key={field}>
            <label>{label}</label>

            {priorityEditing ? (
              <select
                value={prioritySignals?.[field] || "Unknown"}
                onChange={(event) =>
                  updatePrioritySignal(field, event.target.value)
                }
              >
                {options.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            ) : (
              <strong>{displayedSignals?.[field] || "Unknown"}</strong>
            )}
          </div>
        ))}
      </div>

      {priorityEditing ? (
        <div className="priority-actions">
          <button
            className="button button-primary"
            onClick={handleConfirmPriority}
            disabled={prioritySaving}
          >
            {prioritySaving ? "Saving..." : "Save and recalculate"}
          </button>

          <button
            className="button button-reject"
            onClick={cancelEditing}
          >
            Cancel
          </button>
        </div>
      ) : (
        <div className="priority-actions">
          <button
            className="button button-accept"
            onClick={handleConfirmPriority}
            disabled={prioritySaving || priorityConfirmed}
          >
            {prioritySaving
              ? "Confirming..."
              : priorityConfirmed
                ? "Signals confirmed"
                : "Accept signals"}
          </button>

          <button
            className="button button-reject"
            onClick={startEditing}
          >
            Edit signals
          </button>
        </div>
      )}

      {priorityConfirmed && (
        <p className="success-message">
          Human-confirmed signals used for priority calculation.
        </p>
      )}

      {priorityResult.rule_fired && (
        <small className="priority-rule">
          Rule: {statusLabel(priorityResult.rule_fired)}
        </small>
      )}
    </article>
  );
}

export default PriorityCard;

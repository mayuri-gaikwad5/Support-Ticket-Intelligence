
import React, { useEffect, useState } from "react";
import { apiPatch, apiPost, apiGet } from "../services/api";



const SIGNAL_OPTIONS = {
  security: ["Yes", "Suspected", "No", "Unknown"],
  scope: ["Organization-wide", "Multiple users", "Individual", "Unknown"],
  severity: ["Total outage", "Degraded", "Minor", "Unknown"],
  business_impact: ["Critical", "Important", "Non-critical", "None", "Unknown"],
  workaround: ["Available", "Unavailable", "Unknown"],
};

const DEFAULT_SIGNALS = {
  security: "Unknown",
  scope: "Unknown",
  severity: "Unknown",
  business_impact: "Unknown",
  workaround: "Unknown",
};

function formatSimilarity(score) {
  if (score == null) return "N/A";
  return `${(Number(score) * 100).toFixed(1)}% match`;
}

function asArray(value) {
  return Array.isArray(value) ? value : [];
}

export default function TicketDetails({ ticket, onBack, onRefreshTicket, role = "supervisor" }) {
  const [status, setStatus] = useState(ticket?.ticket_status || "Open");
  const [categoryOptions, setCategoryOptions] = useState([]);
  const [resolutionDecisions, setResolutionDecisions] = useState({});

  const [confirmedCategory, setConfirmedCategory] = useState(
    ticket?.confirmed_primary_category ||
      ticket?.gemini_primary_category ||
      ticket?.bart_primary_category ||
      ""
  );

  const [secondaryCategories, setSecondaryCategories] = useState(
    asArray(ticket?.confirmed_secondary_categories)
  );

  const [classificationStatus, setClassificationStatus] = useState(
    ticket?.classification_status || "Pending"
  );

  const [recommendation, setRecommendation] = useState(
    ticket?.team_recommendation || {}
  );

  const [recommendationFeedback, setRecommendationFeedback] = useState("");
  const [recommendationStatus, setRecommendationStatus] = useState(
    ticket?.team_recommendation ? "available" : "unknown"
  );

  const [signals, setSignals] = useState({
    ...DEFAULT_SIGNALS,
    ...(ticket?.confirmed_priority_signals ||
      ticket?.priority_signals ||
      {}),
  });

  const [priority, setPriority] = useState(ticket?.priority || "");
  const [priorityStatus, setPriorityStatus] = useState(
    ticket?.priority_status || "Pending"
  );

  const [savingStatus, setSavingStatus] = useState(false);
  const [runningAnalysis, setRunningAnalysis] = useState(false);
  const [savingResolution, setSavingResolution] = useState(null);
  const [savingCategory, setSavingCategory] = useState(false);
  const [savingPriority, setSavingPriority] = useState(false);
  const [resolutionAttempts, setResolutionAttempts] = useState([]);
  const [supportUsers, setSupportUsers] = useState([]);
  const [assignedTo, setAssignedTo] = useState(ticket?.assigned_to || "");
  const [assignmentMessage, setAssignmentMessage] = useState("");
  const [rootCause, setRootCause] = useState("");
  const [resolutionSteps, setResolutionSteps] = useState("");
  const [verificationNotes, setVerificationNotes] = useState("");
  const [resolutionFeedback, setResolutionFeedback] = useState("");
  const [resolutionError, setResolutionError] = useState("");
  const [clientResolutionConfirmed, setClientResolutionConfirmed] = useState(
    ticket?.client_resolution_confirmed ?? null
  );
  const [clientResolutionFeedback, setClientResolutionFeedback] = useState(
    ticket?.client_resolution_feedback || ""
  );
  const [categoryFeedback, setCategoryFeedback] = useState("");
  const [priorityFeedback, setPriorityFeedback] = useState("");

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setStatus(ticket?.ticket_status || "Open");
    setResolutionDecisions({});
    setClientResolutionConfirmed(ticket?.client_resolution_confirmed ?? null);
    setClientResolutionFeedback(ticket?.client_resolution_feedback || "");

    setConfirmedCategory(
      ticket?.confirmed_primary_category ||
        ticket?.gemini_primary_category ||
        ticket?.bart_primary_category ||
        ""
    );

    setSecondaryCategories(
      asArray(ticket?.confirmed_secondary_categories)
    );

    setClassificationStatus(ticket?.classification_status || "Pending");
    setRecommendation(ticket?.team_recommendation || {});
    setRecommendationFeedback("");
    setRecommendationStatus(
      ticket?.team_recommendation ? "available" : "unknown"
    );

    setSignals({
      ...DEFAULT_SIGNALS,
      ...(ticket?.confirmed_priority_signals ||
        ticket?.priority_signals ||
        {}),
    });

    setPriority(ticket?.priority || "");
    setPriorityStatus(ticket?.priority_status || "Pending");

    setCategoryFeedback("");
    setPriorityFeedback("");
    setMessage("");
    setError("");
  }, [ticket]);

  useEffect(() => {
    let active = true;
    if (role !== "client") {
      apiGet("/classification-categories")
        .then((response) => {
          if (active) setCategoryOptions(response.categories || []);
        })
        .catch((err) => {
          if (active) setError(err.message || "Could not load classification categories.");
        });
    } else {
      setCategoryOptions([]);
    }
    return () => { active = false; };
  }, [role]);

  useEffect(() => {
    if (!ticket?.ticket_id) {
      setResolutionAttempts([]);
      setSupportUsers([]);
      return;
    }

    let active = true;
    setResolutionError("");
    setResolutionFeedback("");
    setAssignedTo(ticket.assigned_to ? String(ticket.assigned_to) : "");

    apiGet(`/tickets/${encodeURIComponent(ticket.ticket_id)}/resolutions`)
      .then((response) => {
        if (active) setResolutionAttempts(response.resolutions || []);
      })
      .catch((err) => {
        if (active) setResolutionError(err.message || "Could not load resolution history.");
      });

    if (role !== "client") {
      apiGet(`/tickets/${encodeURIComponent(ticket.ticket_id)}/resolution-feedback`)
        .then((response) => {
          if (!active) return;
          const decisions = {};
          (response.feedback || []).forEach((item) => {
            decisions[item.source_issue_id] = item;
          });
          setResolutionDecisions(decisions);
        })
        .catch((err) => {
          if (active) setResolutionError(err.message || "Could not load recommendation decisions.");
        });
    }

    if (role === "supervisor") {
      apiGet("/auth/support-users")
        .then((response) => {
          if (active) setSupportUsers(response.users || []);
        })
        .catch((err) => {
          if (active) setAssignmentMessage(err.message || "Could not load Support Team accounts.");
        });
    } else {
      setSupportUsers([]);
    }

    return () => {
      active = false;
    };
  }, [ticket?.ticket_id, ticket?.assigned_to, role]);

  if (!ticket) {
    return (
      <section className="content-panel empty-state">
        Select a ticket to view details.
      </section>
    );
  }

  const category = confirmedCategory || "Pending";
  const team = recommendation?.primary_team || "Not available";
  const additionalTeams = asArray(recommendation?.recommended_teams);

  const similarIssues = Array.isArray(ticket.similar_tickets)
    ? ticket.similar_tickets
    : [];

  const runAIAnalysis = async () => {
    setRunningAnalysis(true);
    setError("");
    setMessage("");
    try {
      const response = await apiPost(
        `/tickets/${encodeURIComponent(ticket.ticket_id)}/analyze`,
        {}
      );
      setMessage(response.message || "AI analysis completed.");
      if (onRefreshTicket) await onRefreshTicket(ticket.ticket_id);
    } catch (err) {
      setError(err.message || "Could not run AI analysis.");
    } finally {
      setRunningAnalysis(false);
    }
  };

  const updateStatus = async (newStatus) => {
    setSavingStatus(true);
    setError("");
    setMessage("");

    try {
      await apiPatch(`/tickets/${ticket.ticket_id}/status`, {
        status: newStatus,
      });

      setStatus(newStatus);
      setMessage("Ticket status updated successfully.");
    } catch (err) {
      setError(err.message || "Could not update ticket status.");
    } finally {
      setSavingStatus(false);
    }
  };

  const toggleSecondaryCategory = (value) => {
    setSecondaryCategories((current) =>
      current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value]
    );
  };

  const confirmCategory = async () => {
    if (!confirmedCategory) {
      setError("Please select a primary category.");
      return;
    }

    setSavingCategory(true);
    setCategoryFeedback("");
    setRecommendationFeedback("");
    setError("");
    setMessage("");

    try {
      const selectedSecondary = secondaryCategories.filter(
        (item) => item !== confirmedCategory
      );

      const response = await apiPost(
        `/tickets/${ticket.ticket_id}/confirm-classification`,
        {
          confirmed_primary_category: confirmedCategory,
          confirmed_secondary_categories: selectedSecondary,
        }
      );

      setConfirmedCategory(response.confirmed_primary_category);
      setSecondaryCategories(
        asArray(response.confirmed_secondary_categories)
      );
      setClassificationStatus("confirmed");

      if (response.team_recommendation) {
        setRecommendation(response.team_recommendation);
      } else {
        setRecommendation({});
      }

      const currentRecommendationStatus =
        response.team_recommendation_status || "unknown";

      setRecommendationStatus(currentRecommendationStatus);

      setCategoryFeedback(
        response.message || "Category confirmation saved successfully!"
      );

      if (currentRecommendationStatus !== "available") {
        setRecommendationFeedback(
          response.team_recommendation_message ||
            "The team recommendation could not be generated. Your category confirmation has been saved."
        );
      }
    } catch (err) {
      setError(err.message || "Could not save category confirmation.");
    } finally {
      setSavingCategory(false);
    }
  };

  const updateSignal = (key, value) => {
    setSignals((current) => ({
      ...current,
      [key]: value,
    }));
  };

  const confirmPriority = async () => {
    setSavingPriority(true);
    setPriorityFeedback("");
    setError("");
    setMessage("");

    try {
      const response = await apiPost(
        `/tickets/${ticket.ticket_id}/confirm-priority`,
        { signals }
      );

      setPriority(response.priority || "");
      setPriorityStatus(response.status || "Review");
      setSignals(response.confirmed_signals || signals);

      setPriorityFeedback(
        `Priority saved successfully! Calculated priority: ${
          response.priority || "Requires review"
        }.`
      );
    } catch (err) {
      setError(err.message || "Could not save priority confirmation.");
    } finally {
      setSavingPriority(false);
    }
  };

  const recordResolutionDecision = async (item, decision) => {
    setSavingResolution(item.issue_id);
    setError("");
    setMessage("");

    try {
      const response = await apiPost(
        `/tickets/${ticket.ticket_id}/resolution-feedback`,
        {
          source_issue_id: item.issue_id,
          source_ticket_id: item.source_ticket_id || null,
          source_resolution_id: item.source_resolution_id || null,
          decision,
        }
      );
      setResolutionDecisions((previous) => ({
        ...previous,
        [item.issue_id]: response.feedback,
      }));
      setMessage(
        decision === "accepted"
          ? "Historical resolution accepted as guidance. The current ticket remains open."
          : "Historical resolution declined. The current ticket remains unchanged."
      );
    } catch (err) {
      setError(err.message || "Could not save the recommendation decision.");
    } finally {
      setSavingResolution(null);
    }
  };

  const resolutionDecisionFor = (item) =>
    resolutionDecisions[item.issue_id]?.decision || null;

  return (
    <section className="ticket-details-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">TICKET DETAILS</span>
          <h1>{ticket.ticket_title || "Support Request"}</h1>
          <p className="ticket-id">{ticket.ticket_id}</p>
        </div>

        <button className="secondary-button" onClick={onBack}>
          Back to Tickets
        </button>
      </div>

      {error && <div className="error-message">{error}</div>}
      {message && <div className="success-message">{message}</div>}

      <div className="details-grid">
        <section className="content-panel">
          <span className="eyebrow">CUSTOMER REQUEST</span>
          <h2>Ticket Information</h2>

          <div className="detail-row">
            <span>Customer</span>
            <strong>{ticket.customer_name || "Not provided"}</strong>
          </div>

          <div className="detail-row">
            <span>Email</span>
            <strong>{ticket.customer_email || "Not provided"}</strong>
          </div>

          {role !== "client" && (
          <div className="detail-row status-management-row">
            <span>Ticket Status</span>
            <select
              value={status}
              onChange={(e) => updateStatus(e.target.value)}
              disabled={savingStatus}
              className="ticket-status-select"
            >
              <option value="Open">Open</option>
              <option value="In Progress">In Progress</option>
              {status === "Resolved" && <option value="Resolved" disabled>Resolved</option>}
              {role === "supervisor" && <option value="Closed">Closed</option>}
            </select>
          </div>
          )}

          {clientResolutionConfirmed !== null && clientResolutionConfirmed !== undefined && (
            <div className="detail-row">
              <span>Client resolution confirmation</span>
              <strong>{clientResolutionConfirmed ? "Confirmed resolved" : "Reported not resolved"}</strong>
            </div>
          )}
          {clientResolutionFeedback && (
            <div className="detail-description">
              <h3>Client feedback</h3>
              <p>{clientResolutionFeedback}</p>
            </div>
          )}

          <div className="detail-row">
            <span>Submitted</span>
            <strong>
              {ticket.created_at
                ? new Date(ticket.created_at).toLocaleString()
                : "Not available"}
            </strong>
          </div>

          <div className="detail-description">
            <h3>Description</h3>
            <p>{ticket.ticket_description || "No description available."}</p>
          </div>
        </section>

        {role !== "client" && <section className="content-panel">
          <span className="eyebrow">AI ANALYSIS</span>
          {role === "support_team" && ["pending", "partial"].includes(ticket.analysis_status) && (
            <div className="review-actions">
              <button className="primary-button" onClick={runAIAnalysis} disabled={runningAnalysis}>
                {runningAnalysis ? "Running AI Analysis..." : "Run AI Analysis"}
              </button>
              <span>Analysis has not been run for this ticket yet.</span>
            </div>
          )}
          {ticket.analysis_status && (
            <div className="detail-row">
              <span>Analysis status</span>
              <strong>{ticket.analysis_status}</strong>
            </div>
          )}
          <h2>Analysis Overview</h2>

          <div className="detail-row">
            <span>Category</span>
            <strong>{category}</strong>
          </div>

          <div className="detail-row">
            <span>Classification</span>
            <strong>{classificationStatus}</strong>
          </div>

          <div className="detail-row">
            <span>Priority</span>
            <strong>{priority || "Requires review"}</strong>
          </div>

          <div className="detail-row">
            <span>Priority status</span>
            <strong>{priorityStatus}</strong>
          </div>

          <div className="detail-row">
            <span>Sentiment</span>
            <strong>
              {asArray(ticket.sentiment_breakdown).length > 0
                ? asArray(ticket.sentiment_breakdown).join(" + ")
                : ticket.sentiment || "Pending"}
            </strong>
          </div>

          <div className="detail-row">
            <span>Primary Team</span>
            <strong>{team}</strong>
          </div>

          {recommendationFeedback && (
            <div
              className="recommendation-warning"
              role="status"
              style={{
                marginTop: "12px",
                padding: "12px",
                borderLeft: "4px solid #d69e36",
                borderRadius: "6px",
                background: "rgba(214, 158, 54, 0.10)",
              }}
            >
              <strong>
                {recommendationStatus === "temporarily_unavailable"
                  ? "Team recommendation temporarily unavailable"
                  : "Team recommendation unavailable"}
              </strong>
              <p style={{ margin: "6px 0 0" }}>
                {recommendationFeedback}
              </p>
            </div>
          )}

          {additionalTeams.length > 0 && (
            <div className="team-recommendations">
              <h3>Team Recommendation Details</h3>
              {additionalTeams.map((item, index) => (
                <div key={`${item.team}-${index}`} className="team-item">
                  <strong>{item.team}</strong>
                  <span>{item.role}</span>
                  <p>{item.reason}</p>
                </div>
              ))}
            </div>
          )}
        </section>}
      </div>

      <section className="content-panel human-review-panel">
      {role === "supervisor" && (
        <div className="supervisor-assignment-panel">
          <span className="eyebrow">SUPERVISOR ACTION</span>
          <h2>Assign Support Team</h2>
          <div className="review-field">
            <select value={assignedTo} onChange={(e) => setAssignedTo(e.target.value)}>
              <option value="">Unassigned</option>
              {supportUsers.map((member) => <option key={member.id} value={member.id}>{member.name} ({member.email})</option>)}
            </select>
            <button className="primary-button" onClick={async () => {
              try {
                await apiPatch(`/tickets/${ticket.ticket_id}/assign`, { assigned_to: assignedTo ? Number(assignedTo) : null });
                setAssignmentMessage("Ticket assignment updated.");
              } catch (err) { setAssignmentMessage(err.message || "Could not assign ticket."); }
            }}>Save assignment</button>
            {assignmentMessage && <span className="success-message">{assignmentMessage}</span>}
          </div>
        </div>
      )}

        <span className="eyebrow">RESOLUTION WORKFLOW</span>
        <h2>Resolution Attempts</h2>
        {resolutionAttempts.length === 0 ? <p>No resolution attempts recorded yet.</p> : resolutionAttempts.map((attempt) => (
          <article className="kb-card" key={attempt.id}>
            <strong>
              Attempt {attempt.attempt_number} · {
                attempt.knowledge_approval_status === "pending"
                  ? "Pending Supervisor approval"
                  : attempt.knowledge_approval_status === "approved"
                    ? "Supervisor approved"
                    : attempt.knowledge_approval_status === "rejected"
                      ? "Supervisor rejected"
                      : attempt.status
              }
            </strong>
            <p><strong>Root cause:</strong> {attempt.root_cause}</p>
            <p><strong>Resolution steps:</strong> {attempt.resolution_steps}</p>
            {attempt.verification_notes && <p><strong>Verification:</strong> {attempt.verification_notes}</p>}
            {attempt.supervisor_review_notes && <p><strong>Supervisor review:</strong> {attempt.supervisor_review_notes}</p>}
            {role === "support_team" && attempt.status === "attempted" && !attempt.knowledge_candidate_id && (
              <div className="review-field">
                <label>Verification notes<textarea value={verificationNotes} onChange={(e) => setVerificationNotes(e.target.value)} /></label>
                <button className="primary-button" disabled={verificationNotes.trim().length < 3} onClick={async () => {
                  try {
                    await apiPost(`/tickets/${ticket.ticket_id}/resolutions/${attempt.id}/verify`, { verification_notes: verificationNotes });
                    const refreshed = await apiGet(`/tickets/${ticket.ticket_id}/resolutions`);
                    setResolutionAttempts(refreshed.resolutions || []);
                    setResolutionFeedback("Resolution submitted for Supervisor approval. The ticket will be marked Resolved only after approval.");
                    setVerificationNotes("");
                  } catch (err) { setResolutionError(err.message); }
                }}>Submit for Supervisor review</button>
                <button className="button button-reject" disabled={verificationNotes.trim().length < 3} onClick={async () => {
                  try {
                    await apiPost(`/tickets/${ticket.ticket_id}/resolutions/${attempt.id}/unsuccessful`, { notes: verificationNotes });
                    const refreshed = await apiGet(`/tickets/${ticket.ticket_id}/resolutions`);
                    setResolutionAttempts(refreshed.resolutions || []);
                    setResolutionFeedback("Attempt marked unsuccessful. You can record another attempt.");
                    setVerificationNotes("");
                  } catch (err) { setResolutionError(err.message); }
                }}>Mark unsuccessful</button>
              </div>
            )}
          </article>
        ))}
        {role === "support_team" && (
          <div className="review-field">
            <label>Root cause<textarea value={rootCause} onChange={(e) => setRootCause(e.target.value)} placeholder="What caused the issue?" /></label>
            <label>Resolution steps<textarea value={resolutionSteps} onChange={(e) => setResolutionSteps(e.target.value)} placeholder="What actions were taken?" /></label>
            <button className="primary-button" disabled={!rootCause.trim() || !resolutionSteps.trim()} onClick={async () => {
              try {
                await apiPost(`/tickets/${ticket.ticket_id}/resolutions`, { root_cause: rootCause, resolution_steps: resolutionSteps });
                const refreshed = await apiGet(`/tickets/${ticket.ticket_id}/resolutions`);
                setResolutionAttempts(refreshed.resolutions || []);
                setRootCause(""); setResolutionSteps(""); setResolutionFeedback("Resolution attempt saved.");
              } catch (err) { setResolutionError(err.message); }
            }}>Save resolution attempt</button>
          </div>
        )}
        {role === "client" && status === "Resolved" && (
          <div className="review-field">
            <label>Confirm whether your issue is resolved</label>
            <textarea value={verificationNotes} onChange={(e) => setVerificationNotes(e.target.value)} placeholder="Optional feedback" />
            <div className="review-actions">
              <button className="primary-button" onClick={async () => {
                try {
                  const result = await apiPost(`/tickets/${ticket.ticket_id}/client-resolution-feedback`, { resolved: true, feedback: verificationNotes });
                  setClientResolutionConfirmed(result.confirmation.client_resolution_confirmed);
                  setClientResolutionFeedback(verificationNotes);
                  setResolutionFeedback("Thank you. Your confirmation has been recorded.");
                } catch (err) { setResolutionError(err.message); }
              }}>Yes, resolved</button>
              <button className="button" onClick={async () => {
                try {
                  const result = await apiPost(`/tickets/${ticket.ticket_id}/client-resolution-feedback`, { resolved: false, feedback: verificationNotes });
                  setClientResolutionConfirmed(result.confirmation.client_resolution_confirmed);
                  setClientResolutionFeedback(verificationNotes);
                  setStatus("In Progress");
                  setResolutionFeedback("Your feedback has been recorded. The ticket has returned to In Progress.");
                } catch (err) { setResolutionError(err.message); }
              }}>Not resolved</button>
            </div>
          </div>
        )}
        {resolutionFeedback && <p className="success-message">{resolutionFeedback}</p>}
        {resolutionError && <p className="message">{resolutionError}</p>}
      </section>

      {role !== "client" && ticket.analysis_status !== "pending" && <>
      {/* CATEGORY HUMAN REVIEW */}
      <section className="content-panel human-review-panel">
        <span className="eyebrow">HUMAN REVIEW</span>
        <h2>Category Confirmation</h2>
        <p>
          Review the AI predictions and confirm the correct ticket category.
          Your decision updates the saved classification and team recommendation.
        </p>

        <div className="detail-row">
          <span>BART prediction</span>
          <strong>{ticket.bart_primary_category || "Not available"}</strong>
        </div>

        <div className="detail-row">
          <span>Gemini prediction</span>
          <strong>{ticket.gemini_primary_category || "Not available"}</strong>
        </div>

        <label className="review-field">
          <strong>Confirmed primary category</strong>
          <select
            value={confirmedCategory}
            onChange={(e) => setConfirmedCategory(e.target.value)}
            disabled={savingCategory}
          >
            <option value="">Select primary category</option>
            {categoryOptions.map((item) => (
              <option key={item.name} value={item.name}>
                {item.name}
              </option>
            ))}
          </select>
        </label>

        <div className="review-field">
          <strong>Secondary categories</strong>
          <div className="review-checkbox-list">
            {categoryOptions.filter(
              (item) => item.name !== confirmedCategory
            ).map((item) => (
              <label key={item.name} className="review-checkbox">
                <input
                  type="checkbox"
                  checked={secondaryCategories.includes(item.name)}
                  onChange={() => toggleSecondaryCategory(item.name)}
                  disabled={savingCategory}
                />
                <span>{item.name}</span>
              </label>
            ))}
          </div>
        </div>

        <div className="review-actions">
          <button
            className="primary-button"
            onClick={confirmCategory}
            disabled={savingCategory || !confirmedCategory}
          >
            {savingCategory
              ? "Saving..."
              : classificationStatus === "confirmed"
                ? "Update Confirmation"
                : "Confirm Category"}
          </button>

          <span>
            {classificationStatus === "confirmed"
              ? "Category confirmed"
              : "Awaiting human confirmation"}
          </span>

          {categoryFeedback && (
            <span className="success-message">
              {categoryFeedback}
            </span>
          )}
        </div>
      </section>

      {/* PRIORITY HUMAN REVIEW */}
      <section className="content-panel human-review-panel">
        <span className="eyebrow">HUMAN REVIEW</span>
        <h2>Priority Confirmation</h2>
        <p>
          Review the impact signals extracted by AI. Adjust them if needed.
          The existing priority engine will calculate the final priority.
        </p>

        <div className="priority-review-grid">
          {Object.entries(SIGNAL_OPTIONS).map(([key, options]) => (
            <label className="review-field" key={key}>
              <strong>
                {key.replaceAll("_", " ").replace(/\b\w/g, (c) =>
                  c.toUpperCase()
                )}
              </strong>

              <select
                value={signals[key]}
                onChange={(e) => updateSignal(key, e.target.value)}
                disabled={savingPriority}
              >
                {options.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>

        <div className="detail-row">
          <span>Current calculated priority</span>
          <strong>{priority || "Requires review"}</strong>
        </div>

        <div className="detail-row">
          <span>Priority status</span>
          <strong>{priorityStatus}</strong>
        </div>

        <div className="review-actions">
          <button
            className="primary-button"
            onClick={confirmPriority}
            disabled={savingPriority}
          >
            {savingPriority ? "Saving..." : "Confirm Priority"}
          </button>

          <span>
            {ticket.confirmed_priority_signals
              ? "Previously confirmed signals are loaded"
              : "Review the AI-extracted signals before confirming"}
          </span>

          {priorityFeedback && (
            <span className="success-message">
              {priorityFeedback}
            </span>
          )}
        </div>
      </section>

      </>}

      {role !== "client" && ticket.analysis_status !== "pending" && <>
      <section className="content-panel">
        <span className="eyebrow">AI-GENERATED SUMMARY</span>
        <h2>Ticket Summary</h2>
        <p>{ticket.ticket_summary || "Summary not available."}</p>
      </section>

      <section className="content-panel">
        <span className="eyebrow">KNOWLEDGE BASE</span>
        <h2>Similar Issues & Historical Resolutions</h2>
        <p>Recommendations can come from the curated Knowledge Base or previously Supervisor-approved ticket resolutions. Accepting or declining a recommendation does not resolve this ticket.</p>

        {similarIssues.length > 0 ? (
          <div className="similar-tickets-list">
            {similarIssues.map((item, index) => (
              <article
                className="similar-ticket-item"
                key={item.issue_id || index}
              >
                <div className="similar-ticket-header">
                  <strong>
                    {item.issue_title ||
                      item.issue_id ||
                      `Related issue ${index + 1}`}
                  </strong>
                  <span className="similarity-score">
                    {formatSimilarity(item.similarity_score)}
                  </span>
                </div>

                <div className="similar-ticket-meta">
                  {item.source_ticket_id && <span>Historical ticket: {item.source_ticket_id}</span>}
                  {item.issue_id && <span>{item.issue_id}</span>}
                  {item.category && <span>{item.category}</span>}
                  {item.application && <span>{item.application}</span>}
                  {item.verification_status && (
                    <span>{item.verification_status}</span>
                  )}
                </div>

                <p className="similar-ticket-description">
                  <strong>Symptoms:</strong>{" "}
                  {item.symptoms || "Not available"}
                </p>

                <p className="similar-ticket-description">
                  <strong>Possible causes:</strong>{" "}
                  {item.possible_causes || "Not available"}
                </p>

                <p className="similar-ticket-description">
                  <strong>Resolution guidance:</strong>{" "}
                  {String(item.verification_status || "").toLowerCase() === "verified" &&
                  item.guidance_eligible !== false
                    ? item.resolution_steps || "Not available"
                    : item.guidance_eligible === false
                      ? "Not shown: this result is available for discovery only and has not met the relevance threshold for resolution guidance."
                      : "Not shown: this resolution has not been verified and approved."}
                </p>

                {resolutionDecisionFor(item) && (
                  <p className="resolution-decision-status">
                    Your team decision: <strong>{resolutionDecisionFor(item) === "accepted" ? "Accepted as guidance" : "Declined"}</strong>
                  </p>
                )}
                <div className="resolution-action">
                  {role !== "client" && (
                    <>
                      <button
                        className={resolutionDecisionFor(item) === "accepted" ? "accepted-button" : "primary-button"}
                        onClick={() => recordResolutionDecision(item, "accepted")}
                        disabled={savingResolution !== null}
                      >
                        {savingResolution === item.issue_id ? "Saving..." : resolutionDecisionFor(item) === "accepted" ? "Accepted" : "Accept"}
                      </button>
                      <button
                        className="button button-reject"
                        onClick={() => recordResolutionDecision(item, "declined")}
                        disabled={savingResolution !== null}
                      >
                        {resolutionDecisionFor(item) === "declined" ? "Declined" : "Decline"}
                      </button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <p>No sufficiently relevant resolution guidance was found. Please investigate the issue manually rather than relying on an unrelated recommendation.</p>
        )}
      </section>
      </>}

    </section>
  );
}

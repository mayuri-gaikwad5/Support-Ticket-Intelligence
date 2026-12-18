
import { useState } from "react";
import { apiPost } from "../services/api";

export const CATEGORIES = [
  "Technical Issue",
  "Payment / Billing",
  "Account / Authentication",
  "Application Performance",
  "Data / Reporting Issue",
  "General Inquiry",
  "Feature Request",
  "Other",
];

export const PRIORITY_FIELDS = [
  {
    field: "security",
    label: "Security",
    options: ["Yes", "Suspected", "No", "Unknown"],
  },
  {
    field: "scope",
    label: "Affected scope",
    options: ["Organization-wide", "Multiple users", "Individual", "Unknown"],
  },
  {
    field: "severity",
    label: "Severity",
    options: ["Total outage", "Degraded", "Minor", "Unknown"],
  },
  {
    field: "business_impact",
    label: "Business impact",
    options: ["Critical", "Important", "Non-critical", "None", "Unknown"],
  },
  {
    field: "workaround",
    label: "Workaround",
    options: ["Available", "Unavailable", "Unknown"],
  },
];

export function percent(value) {
  return typeof value === "number"
    ? `${(value * 100).toFixed(2)}%`
    : "—";
}

export function statusLabel(value) {
  return String(value || "Unavailable").replaceAll("_", " ");
}

export default function useTicketAnalysis() {
  const [ticket, setTicket] = useState("");
  const [title, setTitle] = useState("");
  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");

  const [createdTicket, setCreatedTicket] = useState(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const [categoryResult, setCategoryResult] = useState(null);
  const [sentimentResult, setSentimentResult] = useState(null);
  const [priorityResult, setPriorityResult] = useState(null);
  const [prioritySignals, setPrioritySignals] = useState(null);
  const [priorityEditing, setPriorityEditing] = useState(false);
  const [prioritySaving, setPrioritySaving] = useState(false);
  const [priorityConfirmed, setPriorityConfirmed] = useState(false);

  const [knowledgeBaseResult, setKnowledgeBaseResult] = useState(null);
  const [feedbackStatus, setFeedbackStatus] = useState({});

  const [confirmedPrimary, setConfirmedPrimary] = useState("");
  const [confirmedSecondary, setConfirmedSecondary] = useState([]);
  const [confirmationStatus, setConfirmationStatus] = useState("");
  const [confirmationLoading, setConfirmationLoading] = useState(false);

  const [teamRecommendation, setTeamRecommendation] = useState(null);
  const [recommendationStatus, setRecommendationStatus] =
    useState("provisional");

  const [ticketSummary, setTicketSummary] = useState(null);

  const resetResults = () => {
    setMessage("");
    setCreatedTicket(null);
    setCategoryResult(null);
    setSentimentResult(null);
    setPriorityResult(null);
    setPrioritySignals(null);
    setPriorityEditing(false);
    setPrioritySaving(false);
    setPriorityConfirmed(false);
    setKnowledgeBaseResult(null);
    setFeedbackStatus({});
    setConfirmedPrimary("");
    setConfirmedSecondary([]);
    setConfirmationStatus("");
    setTeamRecommendation(null);
    setRecommendationStatus("provisional");
    setTicketSummary(null);
  };

  const clearAnalysis = (value) => {
    setTicket(value);
    resetResults();
  };

  const handleAnalyze = async () => {
    if (!title.trim() || !ticket.trim() ||
        !customerName.trim() || !customerEmail.trim()) {
      setMessage("Please complete all ticket details.");
      return;
    }

    setLoading(true);
    resetResults();

    try {
      const data = await apiPost("/tickets", {
        title: title.trim(),
        description: ticket.trim(),
        customer_name: customerName.trim(),
        customer_email: customerEmail.trim(),
      });

      const savedTicket = data.ticket;
      const analysis = data.analysis || {};
      const classification = analysis.classification || {};
      const priority = analysis.priority || {};
      const sentiment = analysis.sentiment || {};
      const summary = analysis.summary || {};

      setCreatedTicket(savedTicket);
      setCategoryResult(classification);

      setPriorityResult(
        Object.keys(priority).length > 0 ? priority : null
      );
      setPrioritySignals(priority.signals || null);

      setSentimentResult(
        sentiment.sentiment ? sentiment : null
      );

      setTicketSummary(
        summary.summary ? summary : null
      );

      const results = analysis.similar_tickets || [];

      setKnowledgeBaseResult({
        status: results.length > 0 ? "candidate_match" : "manual_review",
        message: results.length > 0
          ? "Similar knowledge-base issues were found."
          : "No matching verified issue was found for this ticket.",
        results,
      });

      setTeamRecommendation(analysis.team_recommendation || null);

      setRecommendationStatus(
        analysis.team_recommendation ? "provisional" : "unavailable"
      );

      const gemini = classification.gemini;

      if (gemini?.status === "classified") {
        setConfirmedPrimary(gemini.primary_category || "");
        setConfirmedSecondary(gemini.secondary_categories || []);
      }

      if (data.warnings?.length > 0) {
        setMessage(data.warnings.join(" "));
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  const updatePrioritySignal = (field, value) => {
    setPrioritySignals((previous) => ({
      ...previous,
      [field]: value,
    }));
    setPriorityConfirmed(false);
  };

  const handleConfirmPriority = async () => {
    if (!prioritySignals) return;

    setPrioritySaving(true);
    setMessage("");

    try {
      const data = await apiPost("/confirm-priority", {
        signals: prioritySignals,
        category: categoryResult?.predicted_category || null,
      });

      setPriorityResult((previous) => ({
        ...previous,
        ...data,
        signals: previous?.signals || {},
        confirmed_signals: data.confirmed_signals,
      }));

      setPrioritySignals({ ...data.confirmed_signals });
      setPriorityEditing(false);
      setPriorityConfirmed(true);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setPrioritySaving(false);
    }
  };

  const handleConfirmClassification = async () => {
    const bart = categoryResult?.bart;
    const gemini = categoryResult?.gemini;

    if (
      bart?.status !== "classified" ||
      gemini?.status !== "classified" ||
      !bart.predicted_category ||
      !gemini.primary_category
    ) {
      setMessage(
        "Both models must provide valid predictions before confirmation."
      );
      return;
    }

    if (!confirmedPrimary) {
      setMessage("Please select a primary category.");
      return;
    }

    if (confirmedSecondary.includes(confirmedPrimary)) {
      setMessage("Primary category cannot also be a secondary category.");
      return;
    }

    setConfirmationLoading(true);
    setMessage("");
    setConfirmationStatus("");

    try {
      const data = await apiPost("/classification/confirm", {
        ticket_description: ticket,
        bart_primary_category: bart.predicted_category,
        gemini_primary_category: gemini.primary_category,
        gemini_secondary_categories: gemini.secondary_categories || [],
        identified_issues: gemini.identified_issues || [],
        confirmed_primary_category: confirmedPrimary,
        confirmed_secondary_categories: confirmedSecondary,
      });

      setTeamRecommendation(data.team_recommendation || null);

      setRecommendationStatus(
        data.team_recommendation_status === "available"
          ? "confirmed"
          : "unavailable"
      );

      setConfirmationStatus(
        `Classification saved successfully · Confirmation ID: ${data.confirmation_id}`
      );
    } catch (error) {
      setMessage(error.message);
    } finally {
      setConfirmationLoading(false);
    }
  };

  const handleFeedback = async (item, decision) => {
    try {
      await apiPost("/knowledge-base/feedback", {
        issue_id: item.issue_id,
        ticket_description: ticket,
        decision,
        similarity_score: item.similarity_score,
      });

      setFeedbackStatus((previous) => ({
        ...previous,
        [item.issue_id]: decision,
      }));
    } catch (error) {
      setMessage(error.message);
    }
  };

  const toggleSecondaryCategory = (category, checked) => {
    setConfirmedSecondary((previous) =>
      checked
        ? [...previous, category]
        : previous.filter((item) => item !== category)
    );
    setConfirmationStatus("");
  };

  const classificationStatus = categoryResult?.classification_status;
  const isOutOfScope = classificationStatus === "out_of_scope";

  const bart = categoryResult?.bart;
  const gemini = categoryResult?.gemini;

  const classificationReady =
    bart?.status === "classified" &&
    gemini?.status === "classified" &&
    !isOutOfScope;

  const primaryMatch = categoryResult?.comparison?.primary_match;

  const currentPrioritySignals = priorityEditing
    ? prioritySignals
    : priorityConfirmed
      ? priorityResult?.confirmed_signals
      : priorityResult?.signals;

  return {
    ticket,
    setTicket,
    title,
    setTitle,
    customerName,
    setCustomerName,
    customerEmail,
    setCustomerEmail,
    createdTicket,

    message,
    loading,

    categoryResult,
    sentimentResult,
    priorityResult,
    prioritySignals,
    priorityEditing,
    prioritySaving,
    priorityConfirmed,

    knowledgeBaseResult,
    feedbackStatus,

    confirmedPrimary,
    confirmedSecondary,
    confirmationStatus,
    confirmationLoading,

    teamRecommendation,
    recommendationStatus,
    ticketSummary,

    classificationStatus,
    isOutOfScope,
    bart,
    gemini,
    classificationReady,
    primaryMatch,
    currentPrioritySignals,

    setConfirmedPrimary,
    setConfirmedSecondary,
    setPrioritySignals,
    setPriorityEditing,

    clearAnalysis,
    handleAnalyze,
    updatePrioritySignal,
    handleConfirmPriority,
    handleConfirmClassification,
    handleFeedback,
    toggleSecondaryCategory,
  };
}

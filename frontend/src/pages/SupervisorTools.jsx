import React, { useEffect, useState } from "react";
import { apiGet, apiPatch, apiPost } from "../services/api";

export default function SupervisorTools() {
  const [users, setUsers] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [categories, setCategories] = useState([]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [reactivationPasswords, setReactivationPasswords] = useState({});
  const [categoryName, setCategoryName] = useState("");
  const [categoryDescription, setCategoryDescription] = useState("");
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [categoryBusy, setCategoryBusy] = useState(false);
  const [accountBusy, setAccountBusy] = useState(null);

  const refresh = async () => {
    const [team, knowledge, categoryResponse] = await Promise.all([
      apiGet("/auth/support-users"),
      apiGet("/knowledge-candidates"),
      apiGet("/classification-categories"),
    ]);
    setUsers(team.users || []);
    setCandidates(knowledge.candidates || []);
    setCategories(categoryResponse.categories || []);
  };

  useEffect(() => {
    refresh().catch((err) => setFeedback(err.message));
  }, []);

  const createUser = async (event) => {
    event.preventDefault();
    setBusy(true);
    setFeedback("");
    try {
      await apiPost("/auth/support-users", { name, email, password });
      setName("");
      setEmail("");
      setPassword("");
      await refresh();
      setFeedback("Support Team account created.");
    } catch (err) {
      setFeedback(err.message);
    } finally {
      setBusy(false);
    }
  };

  const updateSupportUser = async (member, isActive) => {
    const newPassword = reactivationPasswords[member.id] || "";
    if (isActive && newPassword.length < 8) {
      setFeedback("Enter a new password with at least 8 characters to reactivate this account.");
      return;
    }
    setAccountBusy(member.id);
    setFeedback("");
    try {
      await apiPatch("/auth/support-users/" + member.id + "/status", {
        is_active: isActive,
        new_password: isActive ? newPassword : null,
      });
      setReactivationPasswords((current) => ({ ...current, [member.id]: "" }));
      await refresh();
      setFeedback(isActive
        ? "Support Team account reactivated and password updated."
        : "Support Team account deactivated.");
    } catch (err) {
      setFeedback(err.message);
    } finally {
      setAccountBusy(null);
    }
  };

  const createCategory = async (event) => {
    event.preventDefault();
    setCategoryBusy(true);
    setFeedback("");
    try {
      await apiPost("/classification-categories", {
        name: categoryName,
        description: categoryDescription,
      });
      setCategoryName("");
      setCategoryDescription("");
      await refresh();
      setFeedback("Classification category created. It is now available to BART, Gemini, and ticket review.");
    } catch (err) {
      setFeedback(err.message);
    } finally {
      setCategoryBusy(false);
    }
  };

  const decide = async (candidateId, decision) => {
    const rejection_reason = decision === "rejected"
      ? window.prompt("Reason for rejecting this knowledge candidate:") || ""
      : "";
    if (decision === "rejected" && !rejection_reason.trim()) return;
    setFeedback("");
    try {
      await apiPost(`/knowledge-candidates/${candidateId}/decision`, { decision, rejection_reason });
      await refresh();
      setFeedback(decision === "approved"
        ? "Resolution approved. The ticket is now marked Resolved and its embedding is available for retrieval."
        : "Resolution rejected. The ticket remains unresolved and Support Team can submit another attempt.");
    } catch (err) {
      setFeedback(err.message);
    }
  };

  return (
    <div className="page-stack">
      <section className="content-panel human-review-panel">
        <span className="eyebrow">SUPERVISOR WORKSPACE</span>
        <h2>Create Support Team Account</h2>
        <form onSubmit={createUser} className="review-field">
          <label>Name<input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} /></label>
          <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <label>Temporary password
            <span className="password-input-wrap">
              <input type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
              <button type="button" className="password-visibility-button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} title={showPassword ? "Hide password" : "Show password"}>{showPassword ? "◉" : "◎"}</button>
            </span>
          </label>
          <button className="primary-button" disabled={busy}>{busy ? "Creating..." : "Create Support Team Account"}</button>
        </form>
        <h3>Support Team Accounts</h3>
        {users.map((member) => (
          <div className="detail-row support-user-row" key={member.id}>
            <div className="support-user-info">
              <span>{member.name} · {member.email}</span>
              <strong>{member.is_active ? "Active" : "Inactive"}</strong>
            </div>
            {member.is_active ? (
              <button type="button" className="button button-reject" disabled={accountBusy === member.id} onClick={() => updateSupportUser(member, false)}>
                {accountBusy === member.id ? "Updating..." : "Deactivate"}
              </button>
            ) : (
              <div className="support-user-reactivate">
                <input
                  type="password"
                  value={reactivationPasswords[member.id] || ""}
                  onChange={(event) => setReactivationPasswords((current) => ({ ...current, [member.id]: event.target.value }))}
                  placeholder="New password (8+ characters)"
                  minLength={8}
                  aria-label={"New password for " + member.name}
                />
                <button type="button" className="primary-button" disabled={accountBusy === member.id} onClick={() => updateSupportUser(member, true)}>
                  {accountBusy === member.id ? "Updating..." : "Reactivate & set password"}
                </button>
              </div>
            )}
          </div>
        ))}
      </section>

      <section className="content-panel human-review-panel">
        <span className="eyebrow">CLASSIFICATION CONFIGURATION</span>
        <h2>Manage Ticket Categories</h2>
        <p>Categories added here become available to both classification models and ticket confirmation. The original categories remain in place.</p>
        <form onSubmit={createCategory} className="review-field">
          <label>Category name<input value={categoryName} onChange={(e) => setCategoryName(e.target.value)} required minLength={2} maxLength={100} /></label>
          <label>Category description<textarea value={categoryDescription} onChange={(e) => setCategoryDescription(e.target.value)} required minLength={10} maxLength={1000} rows={3} /></label>
          <button className="primary-button" disabled={categoryBusy}>{categoryBusy ? "Adding..." : "Add Category"}</button>
        </form>
        <h3>Active Categories ({categories.length})</h3>
        <div className="category-accordion-list">
          {categories.map((category) => (
            <details className="category-accordion-item" key={category.name}>
              <summary>{category.name}</summary>
              <p>{category.description}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="content-panel human-review-panel">
        <span className="eyebrow">HUMAN KNOWLEDGE APPROVAL</span>
        <h2>Pending Resolution Knowledge</h2>
        <p>Support Team resolution submissions require your approval before the ticket is marked Resolved or the resolution becomes searchable. Approved resolutions are stored separately from the curated Knowledge Base.</p>
        {candidates.length === 0 ? <p>No pending knowledge candidates.</p> : candidates.map((candidate) => (
          <article className="kb-card" key={candidate.id}>
            <strong>{candidate.ticket_id} · Resolution candidate #{candidate.id}</strong>
            <p><strong>Root cause:</strong> {candidate.root_cause}</p>
            <p><strong>Actual resolution:</strong> {candidate.resolution_steps}</p>
            {candidate.searchable_text && <details><summary>Review submitted context</summary><p>{candidate.searchable_text}</p></details>}
            <div className="review-actions">
              <button className="primary-button" onClick={() => decide(candidate.id, "approved")}>Approve</button>
              <button className="button button-reject" onClick={() => decide(candidate.id, "rejected")}>Reject</button>
            </div>
          </article>
        ))}
      </section>
      {feedback && <p className="message">{feedback}</p>}
    </div>
  );
}

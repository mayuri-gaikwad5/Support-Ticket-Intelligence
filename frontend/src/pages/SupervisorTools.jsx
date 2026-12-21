import React, { useEffect, useState } from "react";
import { apiGet, apiPost } from "../services/api";

export default function SupervisorTools() {
  const [users, setUsers] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    const [team, knowledge] = await Promise.all([
      apiGet("/auth/support-users"),
      apiGet("/knowledge-candidates"),
    ]);
    setUsers(team.users || []);
    setCandidates(knowledge.candidates || []);
  };

  useEffect(() => { refresh().catch((err) => setFeedback(err.message)); }, []);

  const createUser = async (event) => {
    event.preventDefault();
    setBusy(true); setFeedback("");
    try {
      await apiPost("/auth/support-users", { name, email, password });
      setName(""); setEmail(""); setPassword("");
      await refresh();
      setFeedback("Support Team account created.");
    } catch (err) { setFeedback(err.message); }
    finally { setBusy(false); }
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
      setFeedback(decision === "approved" ? "Resolution approved. The ticket is now marked Resolved and its embedding is available for retrieval." : "Resolution rejected. The ticket remains unresolved and Support Team can submit another attempt.");
    } catch (err) { setFeedback(err.message); }
  };

  return (
    <div className="page-stack">
      <section className="content-panel human-review-panel">
        <span className="eyebrow">SUPERVISOR WORKSPACE</span>
        <h2>Create Support Team Account</h2>
        <form onSubmit={createUser} className="review-field">
          <label>Name<input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} /></label>
          <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <label>Temporary password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} /></label>
          <button className="primary-button" disabled={busy}>{busy ? "Creating..." : "Create Support Team Account"}</button>
        </form>
        <h3>Support Team Accounts</h3>
        {users.map((member) => <div className="detail-row" key={member.id}><span>{member.name} · {member.email}</span><strong>{member.is_active ? "Active" : "Inactive"}</strong></div>)}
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

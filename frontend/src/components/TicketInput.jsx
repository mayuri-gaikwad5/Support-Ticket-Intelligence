import React from "react";

function TicketInput({
  ticket,
  title,
  customerName,
  customerEmail,
  setTitle,
  setCustomerName,
  setCustomerEmail,
  clearAnalysis,
  loading,
  handleAnalyze,
  message,
}) {
  return (
    <section className="input-panel submit-ticket-panel">
      <div className="section-label">01 / NEW TICKET</div>

      <div className="submit-heading">
        <h2>Submit a support ticket</h2>
        <p>Provide the customer and issue details to begin AI analysis.</p>
      </div>

      <div className="ticket-form-grid">
        <div className="form-field full-width">
          <label htmlFor="ticket-title">Ticket title</label>
          <input
            id="ticket-title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Briefly describe the issue"
            maxLength={250}
            disabled={loading}
          />
        </div>

        <div className="form-field">
          <label htmlFor="customer-name">Customer name</label>
          <input
            id="customer-name"
            type="text"
            value={customerName}
            onChange={(e) => setCustomerName(e.target.value)}
            placeholder="Enter customer name"
            maxLength={150}
            disabled={loading}
          />
        </div>

        <div className="form-field">
          <label htmlFor="customer-email">Customer email</label>
          <input
            id="customer-email"
            type="email"
            value={customerEmail}
            onChange={(e) => setCustomerEmail(e.target.value)}
            placeholder="customer@example.com"
            maxLength={255}
            disabled={loading}
          />
        </div>

        <div className="form-field full-width">
          <label htmlFor="ticket-description">Ticket description</label>
          <textarea
            id="ticket-description"
            value={ticket}
            onChange={(e) => clearAnalysis(e.target.value)}
            placeholder="Describe the support issue, including any error messages or steps to reproduce..."
            rows={7}
            disabled={loading}
          />
          <span className="field-hint">
            Include enough detail to help the support team understand the issue.
          </span>
        </div>
      </div>

      <div className="form-footer">
        <span>{ticket.length} characters</span>

        <button
          type="button"
          className="primary-button submit-ticket-button"
          onClick={handleAnalyze}
          disabled={
            loading ||
            !title.trim() ||
            !customerName.trim() ||
            !customerEmail.trim() ||
            !ticket.trim()
          }
        >
          {loading ? "Submitting and analyzing..." : "Submit Ticket"}
        </button>
      </div>

      {message && <p className="message">{message}</p>}
    </section>
  );
}

export default TicketInput;

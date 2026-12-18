
import React from "react";

function TicketSummary({ ticketSummary }) {
  if (!ticketSummary) return null;

  return (
    <section className="panel results">
      <div className="section-heading">
        <div>
          <span className="eyebrow">04 / TICKET SUMMARY</span>
          <h2>AI-generated ticket summary</h2>
          <p>
            A concise overview of the reported issue and its stated impact.
          </p>
        </div>

        <span className="model-label">{ticketSummary.model}</span>
      </div>

      <p className="detail-copy">{ticketSummary.summary}</p>
    </section>
  );
}

export default TicketSummary;

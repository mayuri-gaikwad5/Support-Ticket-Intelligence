import React from "react";
import TicketInput from "../components/TicketInput";

export default function SubmitTicket({ analysis, role = "client" }) {
  return (
    <section className="page-content">
      <h1>Submit a Ticket</h1>
      <TicketInput
        ticket={analysis.ticket}
        title={analysis.title}
        customerName={analysis.customerName}
        customerEmail={analysis.customerEmail}
        setTitle={analysis.setTitle}
        setCustomerName={analysis.setCustomerName}
        setCustomerEmail={analysis.setCustomerEmail}
        clearAnalysis={analysis.clearAnalysis}
        handleAnalyze={analysis.handleAnalyze}
        loading={analysis.loading}
        message={analysis.message}
        role={role}
      />
    </section>
  );
}

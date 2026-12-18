import React from "react";

export default function AllTickets({
  tickets = [],
  loading,
  search,
  setSearch,
  onRefresh,
  onOpenTicket,
}) {
  return (
    <section>
      <div className="page-heading">
        <div>
          <span className="eyebrow">TICKET MANAGEMENT</span>
          <h1>All Tickets</h1>
          <p>Search and manage submitted support requests.</p>
        </div>
        <button className="secondary-button" onClick={onRefresh}>? Refresh</button>
      </div>

      <section className="content-panel">
        <div className="panel-heading">
          <h2>Ticket Records</h2>
          <span className="muted-text">{tickets.length} tickets</span>
        </div>

        <input
          className="search-input"
          type="search"
          placeholder="Search ticket ID, title, customer or status..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />

        {loading ? (
          <p className="empty-state">Loading tickets...</p>
        ) : tickets.length === 0 ? (
          <div className="empty-state">
            <h3>No tickets found</h3>
            <p>Try another search or submit a new ticket.</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table className="tickets-table">
              <thead>
                <tr>
                  <th>Ticket ID</th>
                  <th>Title</th>
                  <th>Customer</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Submitted</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {tickets.map((ticket) => (
                  <tr key={ticket.ticket_id}>
                    <td className="ticket-id">{ticket.ticket_id}</td>
                    <td>{ticket.ticket_title || "Untitled ticket"}</td>
                    <td>{ticket.customer_name || "—"}</td>
                    <td>{ticket.priority || "Under review"}</td>
                    <td>
                      <span className={`status-badge ${(ticket.ticket_status || "open").toLowerCase().replace(/\s+/g, "-")}`}>
                        {ticket.ticket_status || "Open"}
                      </span>
                    </td>
                    <td>{ticket.created_at ? new Date(ticket.created_at).toLocaleDateString() : "—"}</td>
                    <td>
                      <button className="text-button" onClick={() => onOpenTicket(ticket.ticket_id)}>
                        Details ?
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </section>
  );
}

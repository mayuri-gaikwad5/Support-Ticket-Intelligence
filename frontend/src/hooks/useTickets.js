import { useCallback, useEffect, useMemo, useState } from "react";
import { apiGet } from "../services/api";

export default function useTickets(enabled = true) {
  const [tickets, setTickets] = useState([]);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  const fetchTickets = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await apiGet("/tickets");
      setTickets(response.tickets || []);
    } catch (err) {
      setError(err.message || "Unable to load tickets.");
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchTicketDetails = useCallback(async (ticketId) => {
    setError("");

    try {
      const response = await apiGet(`/tickets/${ticketId}`);
      setSelectedTicket(response.ticket);
      return response.ticket;
    } catch (err) {
      setError(err.message || "Unable to load ticket details.");
      return null;
    }
  }, []);

  const filteredTickets = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) return tickets;

    return tickets.filter((ticket) =>
      [
        ticket.ticket_id,
        ticket.ticket_title,
        ticket.customer_name,
        ticket.customer_email,
        ticket.ticket_status,
      ].some((value) => String(value || "").toLowerCase().includes(query))
    );
  }, [tickets, search]);

  useEffect(() => {
    if (enabled) fetchTickets();
  }, [fetchTickets, enabled]);

  return {
    tickets,
    filteredTickets,
    selectedTicket,
    setSelectedTicket,
    loading,
    error,
    search,
    setSearch,
    fetchTickets,
    fetchTicketDetails,
  };
}

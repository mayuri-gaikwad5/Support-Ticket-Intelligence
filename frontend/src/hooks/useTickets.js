import { useCallback, useEffect, useMemo, useState } from "react";
import { apiGet } from "../services/api";

const TICKET_PAGE_SIZE = 100;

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
      const allTickets = [];
      let offset = 0;
      let total = Number.POSITIVE_INFINITY;

      while (offset < total) {
        const response = await apiGet(
          `/tickets?limit=${TICKET_PAGE_SIZE}&offset=${offset}`
        );
        const page = response.tickets || [];

        allTickets.push(...page);

        const reportedTotal = Number(response.total);
        total = Number.isFinite(reportedTotal)
          ? reportedTotal
          : offset + page.length;

        if (page.length === 0) {
          break;
        }

        offset += page.length;
      }

      setTickets(allTickets);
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

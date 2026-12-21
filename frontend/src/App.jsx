import React, { useEffect, useState } from "react";
import "./App.css";
import "./layout.css";

import useTicketAnalysis from "./hooks/useTicketAnalysis";
import useTickets from "./hooks/useTickets";

import Sidebar from "./components/layout/Sidebar";
import Topbar from "./components/layout/Topbar";

import Dashboard from "./pages/Dashboard";
import AllTickets from "./pages/AllTickets";
import SubmitTicket from "./pages/SubmitTicket";
import TicketDetails from "./pages/TicketDetails";
import BulkUpload from "./features/bulk-upload/BulkUpload";
import AuthPage from "./pages/AuthPage";
import { apiGet } from "./services/api";
import SupervisorTools from "./pages/SupervisorTools";

const SESSION_EXPIRED_EVENT = "supportiq:session-expired";

export default function App() {
  const [activePage, setActivePage] = useState("dashboard");
  const [previousPage, setPreviousPage] = useState("tickets");
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    const handleSessionExpired = () => {
      localStorage.removeItem("supportiq_token");
      setUser(null);
      setActivePage("dashboard");
      setPreviousPage("tickets");
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    };
  }, []);

  useEffect(() => {
    const token = localStorage.getItem("supportiq_token");
    if (!token) {
      setAuthLoading(false);
      return;
    }

    apiGet("/auth/me")
      .then((result) => setUser(result.user))
      .catch(() => {
        localStorage.removeItem("supportiq_token");
      })
      .finally(() => setAuthLoading(false));
  }, []);

  const logout = () => {
    localStorage.removeItem("supportiq_token");
    setUser(null);
    setActivePage("dashboard");
    setPreviousPage("tickets");
  };

  const analysis = useTicketAnalysis();
  const ticketData = useTickets(Boolean(user));

  useEffect(() => {
    if (user?.role === "client") {
      analysis.setCustomerName(user.name || "");
      analysis.setCustomerEmail(user.email || "");
    }
  }, [user?.id, user?.name, user?.email, user?.role]);

  const openTicket = async (ticketId, returnPage = "tickets") => {
    const ticket = await ticketData.fetchTicketDetails(ticketId);

    if (ticket) {
      setPreviousPage(returnPage);
      setActivePage("details");
    }
  };

  const openBulkTicket = (ticketId) => {
    return openTicket(ticketId, "bulk-upload");
  };

  const returnFromTicketDetails = () => {
    setActivePage(previousPage);
    ticketData.fetchTickets();
  };

  useEffect(() => {
    if (analysis.createdTicket?.ticket_id) {
      openTicket(analysis.createdTicket.ticket_id, "tickets");
      ticketData.fetchTickets();
    }
  }, [analysis.createdTicket]);

  useEffect(() => {
    const handleSubmitNavigation = () => {
      setActivePage("submit");
    };

    window.addEventListener("open-submit-ticket", handleSubmitNavigation);

    return () =>
      window.removeEventListener(
        "open-submit-ticket",
        handleSubmitNavigation
      );
  }, []);

  if (authLoading) return <div className="auth-screen">Loading SupportIQ...</div>;
  if (!user) return <AuthPage onAuthenticated={setUser} />;

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        role={user.role}
      />

      <div className="main-area">
        <Topbar user={user} onLogout={logout} />

        <main className="page-content">
          {ticketData.error && (
            <div className="error-message">{ticketData.error}</div>
          )}

          {activePage === "dashboard" && (
            <Dashboard
              tickets={ticketData.tickets}
              loading={ticketData.loading}
              onViewAll={() => setActivePage("tickets")}
              onOpenTicket={openTicket}
              role={user.role}
            />
          )}

          {activePage === "tickets" && (
            <AllTickets
              tickets={ticketData.filteredTickets}
              loading={ticketData.loading}
              search={ticketData.search}
              setSearch={ticketData.setSearch}
              onRefresh={ticketData.fetchTickets}
              onOpenTicket={openTicket}
            />
          )}

          {activePage === "supervisor-tools" && user.role === "supervisor" && <SupervisorTools />}

          {activePage === "submit" && (
            <SubmitTicket analysis={analysis} role={user.role} />
          )}

          {/* Keep BulkUpload mounted so its selected batch is preserved. */}
          <div
            style={{
              display: activePage === "bulk-upload" ? "block" : "none",
            }}
          >
            <BulkUpload
              onOpenTicket={openBulkTicket}
              isActive={activePage === "bulk-upload"}
            />
          </div>

          {activePage === "details" && (
            <TicketDetails
              ticket={ticketData.selectedTicket}
              onBack={returnFromTicketDetails}
              onRefreshTicket={ticketData.fetchTicketDetails}
              role={user.role}
            />
          )}

          <footer className="app-footer">
            SupportIQ - AI-Powered Support Ticket Intelligence
          </footer>
        </main>
      </div>
    </div>
  );
}

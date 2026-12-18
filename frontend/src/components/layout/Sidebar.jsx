
import React from "react";

const navItems = [
  { id: "dashboard", label: "Dashboard", icon: "⌂" },
  { id: "tickets", label: "All Tickets", icon: "▤" },
  { id: "submit", label: "Submit Ticket", icon: "+" },
  { id: "bulk-upload", label: "Bulk Upload", icon: "⇧" },
];

export default function Sidebar({ activePage, setActivePage }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">S</div>
        <span>Support<span className="brand-highlight">IQ</span></span>
      </div>

      <p className="sidebar-label">WORKSPACE</p>

      <nav className="side-nav">
        {navItems.map((item) => (
          <button
            key={item.id}
            className={`nav-item ${activePage === item.id ? "active" : ""}`}
            onClick={() => setActivePage(item.id)}
          >
            <span className="nav-icon">{item.icon}</span>
            {item.label}
          </button>
        ))}

        {activePage === "details" && (
          <button className="nav-item active">
            <span className="nav-icon">▤</span>
            Ticket Details
          </button>
        )}
      </nav>

      <div className="sidebar-bottom">
        <span className="online-dot"></span>
        SupportIQ System
        <small>AI-powered support</small>
      </div>
    </aside>
  );
}

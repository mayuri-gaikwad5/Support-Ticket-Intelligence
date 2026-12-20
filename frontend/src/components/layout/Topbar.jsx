import React from "react";

export default function Topbar({ user, onLogout }) {
  return (
    <header className="topbar">
      <span className="topbar-title">Support Intelligence Platform</span>
      <div className="topbar-account"><span>{user?.name} · {user?.role?.replace("_", " ")}</span><button type="button" onClick={onLogout}>Sign out</button></div>
      <span className="system-indicator">
        <span className="online-dot"></span>
        System Online
      </span>
    </header>
  );
}

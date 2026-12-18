import React from "react";

export default function Topbar() {
  return (
    <header className="topbar">
      <span className="topbar-title">Support Intelligence Platform</span>
      <span className="system-indicator">
        <span className="online-dot"></span>
        System Online
      </span>
    </header>
  );
}

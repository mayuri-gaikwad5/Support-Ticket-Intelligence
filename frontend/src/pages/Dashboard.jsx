import "./Dashboard.css";
import React, { useMemo, useState } from "react";
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  BarChart,
  Bar,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
} from "recharts";

const COLORS = [
  "#4263eb",
  "#16a085",
  "#f0a43c",
  "#8967d8",
  "#e16b75",
  "#64748b",
  "#26a6a1",
];

const getCategory = (ticket) =>
  ticket.confirmed_primary_category ||
  ticket.gemini_primary_category ||
  ticket.bart_primary_category ||
  "Unclassified";

const getPriority = (ticket) =>
  ticket.priority_status === "Review" || !ticket.priority
    ? "Needs Review"
    : ticket.priority;

const getSentiment = (ticket) => ticket.sentiment || "Not analyzed";

const getTeam = (ticket) =>
  ticket.team_recommendation?.primary_team ||
  ticket.team_recommendation?.recommended_teams?.find(
    (item) => item.role === "Primary"
  )?.team ||
  "Unassigned";

function buildDistribution(tickets, getter) {
  const counts = {};

  tickets.forEach((ticket) => {
    const label = getter(ticket) || "Unknown";
    counts[label] = (counts[label] || 0) + 1;
  });

  return Object.entries(counts)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);
}

function ChartCard({ title, subtitle, children, className = "" }) {
  return (
    <section className={`bi-card ${className}`}>
      <div className="bi-card-heading">
        <div>
          <h3>{title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

function DonutChart({ data }) {
  if (!data.length) {
    return <div className="bi-empty">No data available</div>;
  }

  return (
    <div className="bi-donut-layout">
      <div className="bi-donut">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius="57%"
              outerRadius="82%"
              paddingAngle={data.length > 1 ? 3 : 0}
              stroke="none"
            >
              {data.map((entry, index) => (
                <Cell
                  key={entry.name}
                  fill={COLORS[index % COLORS.length]}
                />
              ))}
            </Pie>
            <Tooltip
              formatter={(value, name) => [value, name]}
              contentStyle={{
                borderRadius: 9,
                border: "1px solid #e5eaf1",
                fontSize: 12,
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>

      <div className="bi-legend">
        {data.map((item, index) => (
          <div className="bi-legend-item" key={item.name}>
            <span className="bi-legend-name">
              <i style={{ background: COLORS[index % COLORS.length] }} />
              <span>{item.name}</span>
            </span>
            <strong>{item.value}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}

function EmptyChart() {
  return <div className="bi-empty">No data available yet</div>;
}

export default function Dashboard({
  tickets = [],
  loading,
  onViewAll,
  onOpenTicket,
  role = "supervisor",
}) {
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [priorityFilter, setPriorityFilter] = useState("All");
  const [sentimentFilter, setSentimentFilter] = useState("All");
  const [teamFilter, setTeamFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");

  const categories = useMemo(
    () => [...new Set(tickets.map(getCategory))].sort(),
    [tickets]
  );

  const priorities = useMemo(
    () => [...new Set(tickets.map(getPriority))].sort(),
    [tickets]
  );

  const sentiments = useMemo(
    () => [...new Set(tickets.map(getSentiment))].sort(),
    [tickets]
  );

  const teams = useMemo(
    () => [...new Set(tickets.map(getTeam))].sort(),
    [tickets]
  );

  const statuses = useMemo(
    () => [...new Set(tickets.map((ticket) => ticket.ticket_status || "Open"))].sort(),
    [tickets]
  );

  const filteredTickets = useMemo(() => {
    const query = search.trim().toLowerCase();

    return tickets.filter((ticket) => {
      const matchesSearch =
        !query ||
        [
          ticket.ticket_id,
          ticket.ticket_title,
          ticket.customer_name,
          ticket.customer_email,
          ticket.ticket_status,
        ].some((value) =>
          String(value || "").toLowerCase().includes(query)
        );

      const matchesCategory =
        categoryFilter === "All" ||
        getCategory(ticket) === categoryFilter;

      const matchesPriority =
        priorityFilter === "All" ||
        getPriority(ticket) === priorityFilter;

      const matchesSentiment =
        sentimentFilter === "All" ||
        getSentiment(ticket) === sentimentFilter;
      const matchesTeam =
        teamFilter === "All" || getTeam(ticket) === teamFilter;
      const matchesStatus =
        statusFilter === "All" ||
        (ticket.ticket_status || "Open") === statusFilter;

      return (
        matchesSearch &&
        matchesCategory &&
        matchesPriority &&
        matchesSentiment &&
        matchesTeam &&
        matchesStatus
      );
    });
  }, [
    tickets,
    search,
    categoryFilter,
    priorityFilter,
    sentimentFilter,
    teamFilter,
    statusFilter,
  ]);

  const hasActiveFilters =
    search.trim() !== "" ||
    categoryFilter !== "All" ||
    priorityFilter !== "All" ||
    sentimentFilter !== "All" ||
    teamFilter !== "All" ||
    statusFilter !== "All";

  const clearFilters = () => {
    setSearch("");
    setCategoryFilter("All");
    setPriorityFilter("All");
    setSentimentFilter("All");
    setTeamFilter("All");
    setStatusFilter("All");
  };

  const data = useMemo(() => {
    const resolved = filteredTickets.filter((ticket) =>
      ["Resolved", "Closed"].includes(ticket.ticket_status)
    ).length;

    const categories = buildDistribution(filteredTickets, getCategory);
    const priorities = buildDistribution(filteredTickets, getPriority);
    const sentiments = buildDistribution(filteredTickets, getSentiment);
    const teams = buildDistribution(filteredTickets, getTeam);
    const statuses = buildDistribution(
      filteredTickets,
      (ticket) => ticket.ticket_status || "Open"
    );

    const titleCounts = {};

    filteredTickets.forEach((ticket) => {
      const title = (ticket.ticket_title || "").trim();
      if (!title) return;

      const key = title.toLowerCase();

      if (!titleCounts[key]) {
        titleCounts[key] = { name: title, value: 0 };
      }

      titleCounts[key].value += 1;
    });

    const recurring = Object.values(titleCounts)
      .filter((item) => item.value > 1)
      .sort((a, b) => b.value - a.value)
      .slice(0, 7);

    const trendMap = {};

    filteredTickets.forEach((ticket) => {
      if (!ticket.created_at) return;

      const date = new Date(ticket.created_at);
      if (Number.isNaN(date.getTime())) return;

      const key = date.toLocaleDateString("en-CA");

      if (!trendMap[key]) {
        trendMap[key] = {
          date: key,
          label: date.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
          }),
          tickets: 0,
        };
      }

      trendMap[key].tickets += 1;
    });

    const trends = Object.values(trendMap).sort((a, b) =>
      a.date.localeCompare(b.date)
    );

    return {
      resolved,
      unresolved: filteredTickets.length - resolved,
      resolutionRate: filteredTickets.length
        ? Math.round((resolved / filteredTickets.length) * 100)
        : 0,
      categories,
      priorities,
      sentiments,
      teams,
      statuses,
      recurring,
      trends,
    };
  }, [filteredTickets]);

  const count = (status) =>
    filteredTickets.filter(
      (ticket) => ticket.ticket_status === status
    ).length;

  const stats = [
    {
      label: "Total Tickets",
      value: filteredTickets.length,
      note: "Matching submitted requests",
      icon: "T",
      color: "blue",
    },
    {
      label: "Open",
      value: count("Open"),
      note: "Awaiting action",
      icon: "O",
      color: "orange",
    },
    {
      label: "In Progress",
      value: count("In Progress"),
      note: "Currently being handled",
      icon: "P",
      color: "purple",
    },
    {
      label: "Resolved",
      value: data.resolved,
      note: "Completed requests",
      icon: "R",
      color: "green",
    },
  ];

  if (role === "client") {
    return (
      <section className="dashboard-page">
        <div className="page-heading">
          <div>
            <span className="eyebrow">CLIENT WORKSPACE</span>
            <h1>My Tickets</h1>
            <p>Track the status of your submitted support requests.</p>
          </div>
          <button className="primary-button" onClick={() => window.dispatchEvent(new Event("open-submit-ticket"))}>
            + Submit Ticket
          </button>
        </div>

        <section className="content-panel">
          <div className="panel-heading">
            <h2>My Support Requests</h2>
            <span className="muted-text">{tickets.length} tickets</span>
          </div>
          {loading ? (
            <p className="empty-state">Loading your tickets...</p>
          ) : tickets.length === 0 ? (
            <div className="empty-state">
              <h3>No tickets submitted yet</h3>
              <p>Your support requests and their progress will appear here.</p>
            </div>
          ) : (
            <div className="table-wrapper">
              <table className="tickets-table">
                <thead>
                  <tr><th>Ticket ID</th><th>Title</th><th>Status</th><th>Submitted</th><th></th></tr>
                </thead>
                <tbody>
                  {tickets.map((ticket) => (
                    <tr key={ticket.ticket_id}>
                      <td className="ticket-id">{ticket.ticket_id}</td>
                      <td>{ticket.ticket_title || "Support request"}</td>
                      <td>
                        <span className={`status-badge ${(ticket.ticket_status || "Open").toLowerCase().replace(/\s+/g, "-")}`}>
                          {ticket.ticket_status || "Open"}
                        </span>
                      </td>
                      <td>{ticket.created_at ? new Date(ticket.created_at).toLocaleDateString() : "—"}</td>
                      <td><button className="text-button" onClick={() => onOpenTicket(ticket.ticket_id)}>View →</button></td>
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

  return (
    <section className="dashboard-page bi-dashboard">
      <div className="page-heading">
        <div>
          <span className="eyebrow">OVERVIEW / ANALYTICS</span>
          <h1>Dashboard</h1>
          <p>Monitor support activity and ticket performance.</p>
        </div>

        {role === "client" && (
          <button
            className="primary-button"
            onClick={() => window.dispatchEvent(new Event("open-submit-ticket"))}
          >
            + Submit Ticket
          </button>
        )}
      </div>

      <section className="content-panel">
        <div className="panel-heading">
          <div>
            <h2>Search & Filter Tickets</h2>
            <p className="muted-text">
              Narrow down dashboard analytics using ticket attributes.
            </p>
          </div>

          {hasActiveFilters && (
            <button
              type="button"
              className="text-button"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          )}
        </div>

        <input
          className="search-input"
          type="search"
          placeholder="Search ticket ID, title, customer or email..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />

        <div className="dashboard-filter-grid">
          <label>
            <span>Category</span>
            <select
              value={categoryFilter}
              onChange={(event) => setCategoryFilter(event.target.value)}
            >
              <option value="All">All Categories</option>
              {categories.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Priority</span>
            <select
              value={priorityFilter}
              onChange={(event) => setPriorityFilter(event.target.value)}
            >
              <option value="All">All Priorities</option>
              {priorities.map((priority) => (
                <option key={priority} value={priority}>
                  {priority}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Sentiment</span>
            <select
              value={sentimentFilter}
              onChange={(event) => setSentimentFilter(event.target.value)}
            >
              <option value="All">All Sentiments</option>
              {sentiments.map((sentiment) => (
                <option key={sentiment} value={sentiment}>
                  {sentiment}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Team</span>
            <select
              value={teamFilter}
              onChange={(event) => setTeamFilter(event.target.value)}
            >
              <option value="All">All Teams</option>
              {teams.map((team) => (
                <option key={team} value={team}>
                  {team}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Status</span>
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="All">All Statuses</option>
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
          </label>
        </div>

        <p className="muted-text">
          Showing {filteredTickets.length} of {tickets.length} tickets
        </p>
      </section>

      <div className="bi-kpi-grid">
        {stats.map((stat) => (
          <article className="bi-kpi-card" key={stat.label}>
            <div className="bi-kpi-top">
              <span>{stat.label}</span>
              <span className={`bi-kpi-icon ${stat.color}`}>
                {stat.icon}
              </span>
            </div>
            <strong>{loading ? "—" : stat.value}</strong>
            <small>{stat.note}</small>
          </article>
        ))}

        <article className="bi-kpi-card bi-rate-card">
          <div className="bi-kpi-top">
            <span>Resolution Rate</span>
            <span className="bi-kpi-icon green">%</span>
          </div>
          <strong>{loading ? "—" : `${data.resolutionRate}%`}</strong>
          <small>Resolved / Closed tickets</small>
        </article>
      </div>

      <div className="bi-section-title">
        <div>
          <span className="eyebrow">BUSINESS INTELLIGENCE</span>
          <h2>Support Performance</h2>
        </div>
        <span className="bi-live-label">
          <i /> Based on saved tickets
        </span>
      </div>

      {loading ? (
        <div className="bi-no-data">Loading analytics...</div>
      ) : filteredTickets.length === 0 ? (
        <div className="bi-no-data">
          No tickets match the selected search and filters.
          {hasActiveFilters && (
            <button
              type="button"
              className="text-button"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="bi-chart-grid">
            <ChartCard
              title="Ticket Categories"
              subtitle="Distribution by classification"
            >
              <DonutChart data={data.categories} />
            </ChartCard>

            <ChartCard
              title="Priority Analysis"
              subtitle="Breakdown of ticket priority"
            >
              <DonutChart data={data.priorities} />
            </ChartCard>

            <ChartCard
              title="Sentiment Analysis"
              subtitle="Customer sentiment distribution"
            >
              <DonutChart data={data.sentiments} />
            </ChartCard>

            <ChartCard
              title="Ticket Status"
              subtitle="Current lifecycle distribution"
            >
              <DonutChart data={data.statuses} />
            </ChartCard>
          </div>

          <div className="bi-chart-grid bi-chart-grid-bottom">
            <ChartCard
              title="Team Workload"
              subtitle="Tickets assigned to each primary team"
              className="bi-wide-card"
            >
              {data.teams.length ? (
                <div className="bi-bar-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.teams}
                      layout="vertical"
                      margin={{ top: 5, right: 20, left: 15, bottom: 5 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        horizontal={false}
                        stroke="#edf0f5"
                      />
                      <XAxis type="number" allowDecimals={false} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={125}
                        tick={{ fontSize: 11, fill: "#667085" }}
                      />
                      <Tooltip />
                      <Bar
                        dataKey="value"
                        name="Tickets"
                        fill="#4263eb"
                        radius={[0, 6, 6, 0]}
                        barSize={23}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyChart />
              )}
            </ChartCard>

            <ChartCard
              title="Repeated Ticket Titles"
              subtitle="Exact title matches (not semantic issue grouping)"
              className="bi-wide-card"
            >
              {data.recurring.length ? (
                <div className="bi-bar-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.recurring}
                      layout="vertical"
                      margin={{ top: 5, right: 20, left: 10, bottom: 5 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        horizontal={false}
                        stroke="#edf0f5"
                      />
                      <XAxis type="number" allowDecimals={false} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={145}
                        tick={{ fontSize: 10, fill: "#667085" }}
                      />
                      <Tooltip />
                      <Bar
                        dataKey="value"
                        name="Occurrences"
                        fill="#16a085"
                        radius={[0, 6, 6, 0]}
                        barSize={23}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyChart />
              )}
            </ChartCard>
          </div>

          <ChartCard
            title="Ticket Submission Trend"
            subtitle="Number of tickets submitted per day"
            className="bi-trend-card"
          >
            {data.trends.length ? (
              <div className="bi-trend-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={data.trends}
                    margin={{ top: 15, right: 20, left: 0, bottom: 5 }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                      stroke="#edf0f5"
                    />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: "#667085" }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "#667085" }}
                    />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 9,
                        border: "1px solid #e5eaf1",
                        fontSize: 12,
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="tickets"
                      name="Tickets submitted"
                      stroke="#4263eb"
                      strokeWidth={3}
                      dot={{ r: 5, fill: "#4263eb" }}
                      activeDot={{ r: 7 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyChart />
            )}
          </ChartCard>

          <div className="bi-resolution-strip">
            <div>
              <span className="eyebrow">RESOLUTION PERFORMANCE</span>
              <h3>Ticket Resolution Overview</h3>
              <p>
                {data.resolved} resolved or closed out of{" "}
                {filteredTickets.length} tickets.
              </p>
            </div>
            <div className="bi-resolution-visual">
              <strong>{data.resolutionRate}%</strong>
              <div className="bi-resolution-track">
                <div style={{ width: `${data.resolutionRate}%` }} />
              </div>
              <span>{data.unresolved} tickets still unresolved</span>
            </div>
          </div>
        </>
      )}

      <section className="content-panel dash-recent-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">RECENT ACTIVITY</span>
            <h2>Recent Tickets</h2>
          </div>
          <button className="text-button" onClick={onViewAll}>
            View all tickets →
          </button>
        </div>

        {loading ? (
          <p className="empty-state">Loading tickets...</p>
        ) : filteredTickets.length === 0 ? (
          <div className="empty-state">
            <h3>No matching tickets</h3>
            <p>Change your filters or clear them to see tickets.</p>
          </div>
        ) : (
          <div className="table-wrapper">
            <table className="tickets-table">
              <thead>
                <tr>
                  <th>Ticket ID</th>
                  <th>Title</th>
                  <th>Customer</th>
                  <th>Status</th>
                  <th>Submitted</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {filteredTickets.slice(0, 5).map((ticket) => (
                  <tr key={ticket.ticket_id}>
                    <td className="ticket-id">{ticket.ticket_id}</td>
                    <td>{ticket.ticket_title || "Untitled ticket"}</td>
                    <td>{ticket.customer_name || "—"}</td>
                    <td>
                      <span
                        className={`status-badge ${(ticket.ticket_status || "Open")
                          .toLowerCase()
                          .replace(/\s+/g, "-")}`}
                      >
                        {ticket.ticket_status || "Open"}
                      </span>
                    </td>
                    <td>
                      {ticket.created_at
                        ? new Date(ticket.created_at).toLocaleDateString()
                        : "—"}
                    </td>
                    <td>
                      <button
                        className="text-button"
                        onClick={() => onOpenTicket(ticket.ticket_id)}
                      >
                        View →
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

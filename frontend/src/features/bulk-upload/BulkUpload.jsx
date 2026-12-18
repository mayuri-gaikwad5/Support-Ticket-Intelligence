
import React, { useCallback, useEffect, useState } from "react";
import { apiGet, apiUpload } from "../../services/api";
import "./BulkUpload.css";

const REQUIRED_COLUMNS = [
  "title",
  "description",
  "customer_name",
  "customer_email",
];

const API_BASE_URL = "http://127.0.0.1:8000/api";

export default function BulkUpload({ onOpenTicket, isActive = true }) {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [error, setError] = useState("");
  const [uploadResult, setUploadResult] = useState(null);
  const [batches, setBatches] = useState([]);
  const [selectedBatch, setSelectedBatch] = useState(null);
  const [batchTickets, setBatchTickets] = useState([]);
  const [loadingBatch, setLoadingBatch] = useState(false);

  const loadBatches = useCallback(async () => {
    setLoadingHistory(true);

    try {
      const data = await apiGet("/tickets/batches?limit=50&offset=0");
      setBatches(data.batches || []);
    } catch (err) {
      setError(err.message || "Could not load upload history.");
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  const openBatch = useCallback(async (batchId) => {
    setSelectedBatch(batchId);
    setLoadingBatch(true);
    setError("");

    try {
      const data = await apiGet(
        `/tickets/batches/${encodeURIComponent(batchId)}`
      );

      setBatchTickets(data.tickets || []);
    } catch (err) {
      setError(err.message || "Could not load batch details.");
    } finally {
      setLoadingBatch(false);
    }
  }, []);

  // Load history on first mount and refresh the selected batch
  // whenever the user returns from ticket details.
  useEffect(() => {
    if (!isActive) return;

    loadBatches();

    if (selectedBatch) {
      openBatch(selectedBatch);
    }
  }, [isActive, loadBatches, openBatch]);

  const handleFileChange = (event) => {
    const selected = event.target.files?.[0];

    setError("");
    setUploadResult(null);

    if (!selected) {
      setFile(null);
      return;
    }

    if (!selected.name.toLowerCase().endsWith(".csv")) {
      setError("Please select a CSV file.");
      setFile(null);
      event.target.value = "";
      return;
    }

    if (selected.size > 5 * 1024 * 1024) {
      setError("File exceeds the 5 MB limit.");
      setFile(null);
      event.target.value = "";
      return;
    }

    setFile(selected);
  };

  const handleUpload = async () => {
    if (!file) {
      setError("Please select a CSV file first.");
      return;
    }

    setUploading(true);
    setError("");
    setUploadResult(null);
    setSelectedBatch(null);
    setBatchTickets([]);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const result = await apiUpload("/tickets/bulk-upload", formData);

      setUploadResult(result);
      setFile(null);

      const input = document.getElementById("bulk-csv-input");
      if (input) input.value = "";

      await loadBatches();

      if (result.batch_id) {
        await openBatch(result.batch_id);
      }
    } catch (err) {
      setError(err.message || "CSV upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const exportBatch = async (batchId) => {
    setError("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/tickets/batches/${encodeURIComponent(batchId)}/export`
      );

      if (!response.ok) {
        let message = "Could not export this batch.";

        try {
          const data = await response.json();

          message =
            typeof data.detail === "string"
              ? data.detail
              : JSON.stringify(data.detail || data);
        } catch {
          // Keep the default message if the response isn't JSON.
        }

        throw new Error(message);
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = url;
      link.download = `analysed_${batchId}.csv`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message || "CSV export failed.");
    }
  };

  const formatDate = (value) => {
    if (!value) return "—";
    return new Date(value).toLocaleString();
  };

  const getClassificationStatus = (ticket) => {
    if (ticket.classification_status === "confirmed") {
      return "Confirmed";
    }

    if (ticket.classification_status === "out_of_scope") {
      return "Out of Scope";
    }

    if (ticket.classification_status === "unavailable") {
      return "Unavailable";
    }

    return "Pending Review";
  };

  const hasHumanConfirmedPriority = (ticket) => {
    const confirmedSignals = ticket.confirmed_priority_signals;

    return (
      confirmedSignals &&
      typeof confirmedSignals === "object" &&
      !Array.isArray(confirmedSignals) &&
      Object.keys(confirmedSignals).length > 0
    );
  };

  const getPriorityStatus = (ticket) => {
    if (hasHumanConfirmedPriority(ticket)) {
      return "Confirmed";
    }

    if (ticket.priority_status === "Review") {
      return "Pending Review";
    }

    if (ticket.priority_status === "Assigned") {
      return "Auto-assigned";
    }

    return ticket.priority_status || "Pending Review";
  };

  const needsClassificationReview = (ticket) => {
    return ![
      "confirmed",
      "out_of_scope",
      "unavailable",
    ].includes(ticket.classification_status);
  };

  const needsPriorityReview = (ticket) => {
    return !hasHumanConfirmedPriority(ticket);
  };

  const getReviewCount = () => {
    return batchTickets.filter(
      (ticket) =>
        needsClassificationReview(ticket) ||
        needsPriorityReview(ticket)
    ).length;
  };

  return (
    <div className="bulk-upload-page">
      <div className="bulk-page-header">
        <div>
          <h1>Bulk Upload</h1>
          <p>Upload and analyse multiple support tickets using a CSV file.</p>
        </div>

        <button
          className="bulk-secondary-button"
          onClick={() => {
            loadBatches();
            if (selectedBatch) openBatch(selectedBatch);
          }}
          disabled={loadingHistory || loadingBatch}
        >
          Refresh History
        </button>
      </div>

      {error && <div className="bulk-error">{error}</div>}

      <section className="bulk-card">
        <h2>Upload CSV File</h2>

        <p className="bulk-muted">
          Maximum file size: 5 MB · Maximum records: 100
        </p>

        <div className="bulk-format-box">
          <strong>Required CSV columns</strong>
          <p>{REQUIRED_COLUMNS.join(", ")}</p>
        </div>

        <input
          id="bulk-csv-input"
          type="file"
          accept=".csv,text/csv"
          onChange={handleFileChange}
        />

        {file && (
          <p className="bulk-selected-file">
            Selected: <strong>{file.name}</strong> (
            {(file.size / 1024).toFixed(1)} KB)
          </p>
        )}

        <button
          className="bulk-primary-button"
          onClick={handleUpload}
          disabled={!file || uploading}
        >
          {uploading ? "Processing tickets..." : "Upload and Analyse"}
        </button>

        {uploading && (
          <p className="bulk-muted">
            Each valid ticket is processed through the existing AI pipeline.
            Please keep this page open until processing finishes.
          </p>
        )}
      </section>

      {uploadResult && (
        <section className="bulk-card">
          <h2>Upload Results</h2>

          <p>
            <strong>Batch ID:</strong> {uploadResult.batch_id}
          </p>

          <p>
            <strong>File:</strong> {uploadResult.filename}
          </p>

          <div className="bulk-stats">
            <div>
              <strong>{uploadResult.total_rows}</strong>
              <span>Total</span>
            </div>

            <div>
              <strong>{uploadResult.successful_rows}</strong>
              <span>Successful</span>
            </div>

            <div>
              <strong>{uploadResult.failed_rows}</strong>
              <span>Failed</span>
            </div>

            <div>
              <strong>{uploadResult.skipped_rows}</strong>
              <span>Skipped</span>
            </div>
          </div>

          <p>
            <strong>Status:</strong>{" "}
            <span className={`bulk-status ${uploadResult.batch_status}`}>
              {uploadResult.batch_status}
            </span>
          </p>

          <div className="bulk-table-wrapper">
            <table className="bulk-table">
              <thead>
                <tr>
                  <th>CSV Row</th>
                  <th>Result</th>
                  <th>Ticket ID / Reason</th>
                </tr>
              </thead>

              <tbody>
                {(uploadResult.results || []).map((item, index) => (
                  <tr key={`${item.row}-${index}`}>
                    <td>{item.row}</td>
                    <td>{item.status}</td>
                    <td>
                      {item.ticket_id || (
                        <span>
                          {typeof item.reason === "string"
                            ? item.reason
                            : JSON.stringify(item.reason)}
                        </span>
                      )}

                      {item.warnings?.length > 0 && (
                        <p>{item.warnings.join("; ")}</p>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="bulk-card">
        <div className="bulk-section-heading">
          <div>
            <h2>Upload History</h2>
            <p className="bulk-muted">
              Previously processed CSV batches.
            </p>
          </div>
        </div>

        {loadingHistory ? (
          <p>Loading upload history...</p>
        ) : batches.length === 0 ? (
          <p className="bulk-muted">No upload batches found.</p>
        ) : (
          <div className="bulk-table-wrapper">
            <table className="bulk-table">
              <thead>
                <tr>
                  <th>Batch ID</th>
                  <th>Filename</th>
                  <th>Total</th>
                  <th>Successful</th>
                  <th>Failed</th>
                  <th>Skipped</th>
                  <th>Status</th>
                  <th>Uploaded</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {batches.map((batch) => (
                  <tr key={batch.batch_id}>
                    <td>{batch.batch_id}</td>
                    <td>{batch.original_filename}</td>
                    <td>{batch.total_rows}</td>
                    <td>{batch.successful_rows ?? 0}</td>
                    <td>{batch.failed_rows ?? 0}</td>
                    <td>{batch.skipped_rows ?? 0}</td>

                    <td>
                      <span className={`bulk-status ${batch.batch_status}`}>
                        {batch.batch_status}
                      </span>
                    </td>

                    <td>{formatDate(batch.uploaded_at)}</td>

                    <td>
                      <div className="bulk-actions">
                        <button
                          className="bulk-small-button"
                          onClick={() => openBatch(batch.batch_id)}
                        >
                          Details
                        </button>

                        <button
                          className="bulk-small-button"
                          onClick={() => exportBatch(batch.batch_id)}
                        >
                          Export
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selectedBatch && (
        <section className="bulk-card">
          <div className="bulk-section-heading">
            <div>
              <h2>Batch Details</h2>
              <p className="bulk-muted">{selectedBatch}</p>
            </div>

            <button
              className="bulk-secondary-button"
              onClick={() => {
                setSelectedBatch(null);
                setBatchTickets([]);
              }}
            >
              Close
            </button>
          </div>

          {loadingBatch ? (
            <p>Loading batch details...</p>
          ) : batchTickets.length === 0 ? (
            <p className="bulk-muted">
              No successfully stored tickets are associated with this batch.
              Failed and skipped rows are shown in the upload results.
            </p>
          ) : (
            <>
              <div className="bulk-stats">
                <div>
                  <strong>{batchTickets.length}</strong>
                  <span>Total Tickets</span>
                </div>

                <div>
                  <strong>{getReviewCount()}</strong>
                  <span>Needs Review</span>
                </div>

                <div>
                  <strong>
                    {batchTickets.length - getReviewCount()}
                  </strong>
                  <span>Completed</span>
                </div>
              </div>

              <div className="bulk-table-wrapper">
                <table className="bulk-table">
                  <thead>
                    <tr>
                      <th>CSV Row</th>
                      <th>Ticket</th>
                      <th>Classification Review</th>
                      <th>Priority Review</th>
                      <th>Ticket Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {batchTickets.map((ticket) => (
                      <tr key={ticket.ticket_id}>
                        <td>{ticket.source_row_number ?? "—"}</td>

                        <td>
                          <strong>{ticket.ticket_title}</strong>
                          <p className="bulk-muted">
                            {ticket.ticket_id}
                          </p>
                        </td>

                        <td>{getClassificationStatus(ticket)}</td>

                        <td>{getPriorityStatus(ticket)}</td>

                        <td>{ticket.ticket_status}</td>

                        <td>
                          <button
                            className="bulk-small-button"
                            onClick={() =>
                              onOpenTicket?.(ticket.ticket_id)
                            }
                            disabled={!onOpenTicket}
                          >
                            Review Ticket
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </div>
  );
}

const API_BASE_URL = "http://127.0.0.1:8000/api";

function authHeaders() {
  const token = localStorage.getItem("supportiq_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function readResponse(response, fallback) {
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : data?.message || (detail ? JSON.stringify(detail) : fallback)
    );
  }
  return data;
}

async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...authHeaders(),
      ...options.headers,
    },
  });
  return readResponse(response, "Something went wrong.");
}

export function apiPost(endpoint, payload) {
  return apiRequest(endpoint, { method: "POST", body: JSON.stringify(payload) });
}

export function apiGet(endpoint) {
  return apiRequest(endpoint, { method: "GET" });
}

export function apiPatch(endpoint, payload) {
  return apiRequest(endpoint, { method: "PATCH", body: JSON.stringify(payload) });
}

export async function apiUpload(endpoint, formData) {
  return apiRequest(endpoint, { method: "POST", body: formData });
}

export async function apiDownload(endpoint) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    headers: authHeaders(),
  });
  if (!response.ok) {
    await readResponse(response, "Download failed.");
  }
  return response.blob();
}

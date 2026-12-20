const API_BASE_URL = "http://127.0.0.1:8000/api";
const SESSION_EXPIRED_EVENT = "supportiq:session-expired";

function authHeaders(token = localStorage.getItem("supportiq_token")) {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function handleUnauthorized(response, endpoint, token) {
  const isAuthenticationRequest =
    endpoint === "/auth/login" || endpoint === "/auth/register";

  if (
    response.status !== 401 ||
    !token ||
    isAuthenticationRequest ||
    localStorage.getItem("supportiq_token") !== token
  ) {
    return;
  }

  localStorage.removeItem("supportiq_token");
  window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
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
  const token = localStorage.getItem("supportiq_token");
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...authHeaders(token),
      ...options.headers,
    },
  });

  handleUnauthorized(response, endpoint, token);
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
  const token = localStorage.getItem("supportiq_token");
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    headers: authHeaders(token),
  });

  handleUnauthorized(response, endpoint, token);

  if (!response.ok) {
    await readResponse(response, "Download failed.");
  }
  return response.blob();
}

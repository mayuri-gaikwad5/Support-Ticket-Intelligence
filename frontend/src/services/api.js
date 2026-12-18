const API_BASE_URL = "http://127.0.0.1:8000/api";

async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  const data = await response.json();

  if (!response.ok) {
    const detail = data.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : data.message || JSON.stringify(detail) || "Something went wrong."
    );
  }

  return data;
}

export function apiPost(endpoint, payload) {
  return apiRequest(endpoint, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function apiGet(endpoint) {
  return apiRequest(endpoint, {
    method: "GET",
  });
}

export function apiPatch(endpoint, payload) {
  return apiRequest(endpoint, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function apiUpload(endpoint, formData) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: "POST",
    body: formData,
  });

  const data = await response.json();

  if (!response.ok) {
    const detail = data.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : data.message || JSON.stringify(detail) || "Upload failed."
    );
  }

  return data;
}

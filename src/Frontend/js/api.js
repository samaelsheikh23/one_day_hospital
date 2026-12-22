// API origin, session tokens and the shared HTTP client.
const onGitHubPages = location.hostname.endsWith(".github.io");
const API_BASE_URL = (() => {
  if (onGitHubPages) return window.ODH_API_BASE;
  if (document.querySelector('meta[name="odh-api-origin"]')) return location.origin;
  if (location.protocol === "file:") return "http://127.0.0.1:8000";
  if (["localhost", "127.0.0.1"].includes(location.hostname)) {
    return `http://${location.hostname}:8000`;
  }
  return location.origin;
})();

const TOKEN_KEYS = {
  access: "odh_access_token",
  refresh: "odh_refresh_token",
};

let refreshTokenPromise = null;
let sessionExpiredHandled = false;
let sessionVersion = 0;

function getAccessToken() {
  try { return localStorage.getItem(TOKEN_KEYS.access); } catch (e) { return null; }
}

function getRefreshToken() {
  try { return localStorage.getItem(TOKEN_KEYS.refresh); } catch (e) { return null; }
}

function setTokens(access, refresh) {
  sessionExpiredHandled = false;
  try {
    if (access) localStorage.setItem(TOKEN_KEYS.access, access);
    if (refresh) localStorage.setItem(TOKEN_KEYS.refresh, refresh);
  } catch (e) {}
}

function clearAuthSession() {
  sessionVersion++;
  refreshTokenPromise = null;
  try {
    localStorage.removeItem(TOKEN_KEYS.access);
    localStorage.removeItem(TOKEN_KEYS.refresh);
  } catch (e) {}
  Object.assign(state, createSessionState());
  for (const target of Object.keys(slotsRequestSeq)) slotsRequestSeq[target]++;
  reportRequestSeq++;
  detailRequestSeq++;
  resetChatSession();
}

const FIELD_LABELS = {
  email: "Email",
  password: "Password",
  new_password: "New password",
  confirm_password: "Confirm password",
  current_password: "Current password",
  phone_number: "Phone number",
  national_id: "National ID",
  full_name: "Full name",
  code: "Verification code",
};

function formatFieldError(field, message) {
  const msg = String(message || "").trim();
  if (!msg) return "";
  // If the backend already sent a clear sentence, show it directly without a technical key prefix.
  if (Object.prototype.hasOwnProperty.call(AR, msg) && !/^this field/i.test(msg)) return msg;
  if (msg.length > 22 && !/^this field\b/i.test(msg) && !/^ensure this\b/i.test(msg)) {
    return msg;
  }
  const label = FIELD_LABELS[field] || String(field || "").replace(/_/g, " ").replace(/^\w/, c => c.toUpperCase());
  if (/^this field may not be blank\.?$|^this field is required\.?$/i.test(msg)) {
    return `${label} is required.`;
  }
  return label ? `${label}: ${msg}` : msg;
}

function extractApiError(data, statusCode) {
  if (!data) return "Something went wrong. Please try again.";
  if (typeof data === "string") {
    return /^\s*</.test(data) ? "Something went wrong on the server. Please try again in a moment." : data;
  }
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.non_field_errors) && data.non_field_errors.length) return data.non_field_errors[0];
  if (typeof data === "object") {
    const entries = Object.entries(data);
    for (const [k, v] of entries) {
      if (Array.isArray(v) && v.length) return formatFieldError(k, v[0]);
      if (typeof v === "string") return formatFieldError(k, v);
      if (v && typeof v === "object") {
        const nested = extractApiError(v, statusCode);
        if (nested) return nested;
      }
    }
  }
  return "Something went wrong. Please try again.";
}

// Exchange refresh token for a fresh access token once when 401 is encountered.
async function refreshAccessToken() {
  if (refreshTokenPromise) return refreshTokenPromise;
  const refresh = getRefreshToken();
  if (!refresh) return null;
  const session = sessionVersion;
  refreshTokenPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify({ refresh }),
      });
      if (!res.ok) return null;
      const data = await res.json();
      if (data?.access && session === sessionVersion) {
        setTokens(data.access, data.refresh || refresh);
        return data.access;
      }
      return null;
    } catch (e) {
      return null;
    } finally {
      if (session === sessionVersion) refreshTokenPromise = null;
    }
  })();
  return refreshTokenPromise;
}

// Core REST API helper: attaches JWT Bearer header, parses errors, and handles token refresh.
async function apiRequest(path, options = {}) {
  const {
    method = "GET",
    body = undefined,
    auth = true,
    optionalAuth = false,
    responseType = "json",
    silentAuthFail = false,
    _retried = false,
  } = options;

  // A response from a signed-out account must not restore it or redirect the guest.
  const session = sessionVersion;
  function checkSession() {
    if (auth && session !== sessionVersion) throw new DOMException("Session ended", "AbortError");
  }
  const headers = { Accept: responseType === "blob" ? "*/*" : "application/json" };
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isFormData) {
    headers["Content-Type"] = "application/json";
  }
  if (auth) {
    const token = getAccessToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }

  let res;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : (isFormData ? body : JSON.stringify(body)),
    });
  } catch (networkErr) {
    // Fallback between 127.0.0.1 and localhost if the other local host responds
    const altBase = API_BASE_URL === "http://127.0.0.1:8000"
      ? "http://localhost:8000"
      : (API_BASE_URL === "http://localhost:8000" ? "http://127.0.0.1:8000" : null);
    if (altBase) {
      try {
        res = await fetch(`${altBase}${path}`, {
          method,
          headers,
          body: body === undefined ? undefined : (isFormData ? body : JSON.stringify(body)),
        });
      } catch (e2) {
        res = null;
      }
    }
    if (!res) {
      console.error("Network request failed:", API_BASE_URL, networkErr);
      const err = new Error("Unable to connect to the server right now. Please make sure the app is running and try again.");
      err.status = 0;
      throw err;
    }
  }

  checkSession();
  if (res.status === 401 && auth) {
    if (!_retried && getRefreshToken()) {
      const newAccess = await refreshAccessToken();
      checkSession();
      if (newAccess) {
        return apiRequest(path, { ...options, _retried: true });
      }
    }
    if (optionalAuth) {
      clearAuthSession();
      return apiRequest(path, { ...options, auth: false, optionalAuth: false, _retried: true });
    }
    const role = state.loginRole;
    clearAuthSession();
    if (!silentAuthFail && !sessionExpiredHandled) {
      sessionExpiredHandled = true;
      showToast("Your session expired. Please sign in again.", "error");
      navigate("login", { role });
    }
    const err = new Error("Session expired.");
    err.status = 401;
    throw err;
  }

  if (responseType === "blob") {
    if (!res.ok) {
      let errData = null;
      try { errData = await res.json(); } catch (e) {}
      const err = new Error(extractApiError(errData, res.status));
      err.status = res.status;
      throw err;
    }
    return res.blob();
  }

  if (res.status === 204) return null;

  let data = null;
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try { data = await res.json(); } catch (e) { data = null; }
  } else {
    const text = await res.text();
    const isHtml = /^\s*<(?:!doctype|html)\b/i.test(text);
    data = text ? { detail: isHtml ? "Something went wrong on the server. Please try again in a moment." : text } : null;
  }

  checkSession();
  if (!res.ok) {
    const err = new Error(extractApiError(data, res.status));
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

async function downloadApiCsv(path, filename) {
  const blob = await apiRequest(path, { responseType: "blob" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Shared input checks, HTML escaping and date formatting.
function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function normalizeAsciiDigits(val) {
  return String(val ?? "").replace(/[٠-٩]/g, ch => String("٠١٢٣٤٥٦٧٨٩".indexOf(ch)))
    .replace(/[۰-۹]/g, ch => String("۰۱۲۳۴۵۶۷۸۹".indexOf(ch)));
}

function validateEmail(email) {
  const cleaned = String(email || "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleaned)) {
    return "Enter a valid email address.";
  }
  return null;
}

function validateEgyptianPhone(raw, { required = true } = {}) {
  const ascii = normalizeAsciiDigits(String(raw || "").trim());
  if (!ascii) {
    return {
      value: "",
      error: required ? "Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015." : null,
    };
  }
  if (/[A-Za-z]/.test(ascii)) {
    return {
      value: ascii,
      error: "Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015.",
    };
  }
  const compact = ascii.replace(/[\s\-()]+/g, "");
  if (!/^01[0125]\d{8}$/.test(compact)) {
    return {
      value: compact,
      error: "Phone number must be 11 Egyptian digits starting with 010, 011, 012, or 015.",
    };
  }
  return { value: compact, error: null };
}

function validateNationalId(raw, { required = false } = {}) {
  const nid = normalizeAsciiDigits(String(raw || "")).trim();
  if (!nid) {
    return { value: "", error: required ? "National ID must be exactly 14 digits." : null };
  }
  if (!/^\d{14}$/.test(nid)) {
    return { value: nid, error: "National ID must be exactly 14 digits." };
  }
  return { value: nid, error: null };
}

function validateStrongPassword(pw) {
  const s = String(pw || "");
  if (s.length > 128) return "Password must be at most 128 characters.";
  if (s.length < 8 || !/[A-Z]/.test(s) || !/[a-z]/.test(s) || !/\d/.test(s) || !/[^A-Za-z0-9\s]/.test(s)) {
    return "Password must be at least 8 characters and include uppercase, lowercase, a number, and a special character (e.g. \\, @, #, !).";
  }
  return null;
}

function validateFullName(raw) {
  const cleaned = String(raw || "").trim().replace(/\s+/g, " ");
  if (cleaned.length < 2 || !/[A-Za-z\u0600-\u06FF]/.test(cleaned)) {
    return { value: cleaned, error: "Enter a valid full name (at least 2 letters)." };
  }
  return { value: cleaned, error: null };
}

function getTodayIso() {
  try {
    return new Date().toLocaleDateString("en-CA", { timeZone: state?.timeZone || "Africa/Cairo" });
  } catch (e) {
    return new Date().toISOString().slice(0, 10);
  }
}

function getBookingMaxDateIso() {
  const days = Number(state.publicSettings?.booking_window_days || 30);
  try {
    const d = new Date(Date.now() + days * 86400000);
    return d.toLocaleDateString("en-CA", { timeZone: state?.timeZone || "Africa/Cairo" });
  } catch (e) {
    return new Date(Date.now() + days * 86400000).toISOString().slice(0, 10);
  }
}

function capitalize(str) {
  if (!str) return "";
  return String(str).charAt(0).toUpperCase() + String(str).slice(1);
}

function formatDoctorName(name) {
  const clean = (name || "").trim();
  if (!clean) return "Doctor";
  return /^dr\.?\s/i.test(clean) ? clean : `Dr. ${clean}`;
}

function specialtyIcon(name) {
  const n = (name || "").toLowerCase();
  if (n.includes("dent")) return "smile";
  if (n.includes("internal")) return "stethoscope";
  if (n.includes("ortho")) return "bone";
  if (n.includes("pediat")) return "baby";
  if (n.includes("gyne") || n.includes("obstet")) return "heart-handshake";
  if (n.includes("surg")) return "scissors";
  return "heart-pulse";
}

function formatIsoDate(iso) {
  if (!iso) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 10);
  return d.toLocaleDateString("en-CA", { timeZone: state.timeZone || "Africa/Cairo" });
}

function formatIsoTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: state.timeZone || "Africa/Cairo",
  });
}

function formatRelativeTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const diffMins = Math.floor((Date.now() - d.getTime()) / 60000);
  if (diffMins < 1) return "Just now";
  if (diffMins < 60) return `${diffMins} min${diffMins === 1 ? "" : "s"} ago`;
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours} hour${diffHours === 1 ? "" : "s"} ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays} day${diffDays === 1 ? "" : "s"} ago`;
  return formatIsoDate(iso);
}

function to12HourTime(hhmm) {
  if (!hhmm) return "09:00 AM";
  if (/am|pm/i.test(hhmm)) return hhmm;
  const [hStr, mStr] = hhmm.split(":");
  let h = parseInt(hStr, 10);
  const m = (mStr || "00").slice(0, 2);
  const suffix = h >= 12 ? "PM" : "AM";
  h = h % 12 || 12;
  return `${String(h).padStart(2, "0")}:${m} ${suffix}`;
}

function to24HourTime(str) {
  if (!str) return "09:00";
  const clean = str.trim().toUpperCase();
  const m = clean.match(/^(\d{1,2}):(\d{2})\s*(AM|PM)?$/);
  if (!m) return clean.slice(0, 5);
  let h = parseInt(m[1], 10);
  const min = m[2];
  const period = m[3];
  if (period === "PM" && h < 12) h += 12;
  if (period === "AM" && h === 12) h = 0;
  return `${String(h).padStart(2, "0")}:${min}`;
}

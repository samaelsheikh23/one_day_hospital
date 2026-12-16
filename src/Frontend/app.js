// Entry point. index.html loads shared helpers and screens before this file.
// =========================================================================
// MAIN RENDER & EVENT BINDING
// =========================================================================
let lastViewKey = "";

function renderApp() {
  renderHeaderAuth();
  const emailLink = document.getElementById("support-email");
  if (emailLink) {
    const email = state.publicSettings?.support_email || "";
    emailLink.classList.toggle("hidden", !email);
    emailLink.classList.toggle("inline-flex", Boolean(email));
    emailLink.querySelector("bdi").textContent = email;
    if (email) emailLink.href = "mailto:" + email;
    else emailLink.removeAttribute("href");
  }
  const supportLink = document.getElementById("support-phone");
  if (supportLink) {
    const phone = state.publicSettings?.support_phone || "01212100574";
    supportLink.href = "tel:" + phone.replace(/[^+0-9]/g, "");
    supportLink.querySelector("bdi").textContent = phone;
  }
  const root = document.getElementById("app-root");
  const routes = {
    "landing": renderLanding,
    "all-doctors": () => renderDoctorDirectory(true),
    "patient-portal": renderPatientPortal,
    "doctor-portal": renderDoctorPortal,
    "admin-portal": renderAdminPortal,
    "receptionist-portal": renderReceptionistPortal,
    "doctor-details": renderDoctorDetails,
    "login": renderLogin,
    "register": renderRegister,
    "complete-profile": renderCompleteProfile,
    "forgot-password": renderForgotPassword,
    "verify-email": renderVerifyEmail,
    "reset-password": renderResetPassword,
    "password-updated": renderPasswordUpdated
  };
  const viewKey = [state.route, state.patientTab, state.doctorTab, state.adminTab, state.recTab].join("|");
  const keepScroll = viewKey === lastViewKey ? document.getElementById("portal-main")?.scrollTop : 0;
  lastViewKey = viewKey;
  root.innerHTML = (routes[state.route] || renderLanding)();
  if (window.lucide) lucide.createIcons();
  const main = document.getElementById("portal-main");
  if (main) main.scrollTop = keepScroll || 0;
  decorateCards();
  bindDynamicEvents();
  if (state.lang === "ar") {
    translateTree(document.getElementById("main-header"));
    translateTree(root);
    translateTree(document.getElementById("main-footer"));
  }
}

function bindDynamicEvents() {
  bindNavigationEvents();
  bindReceptionEvents();
  bindAdminEvents();
  bindDoctorEvents();
  bindDirectoryEvents();
  bindPatientEvents();
  bindContactEvents();
  bindAuthEvents();
}

// =========================================================================
// SCROLLSPY & GLOBAL CONTROLS
// =========================================================================
const scrollContainer = document.getElementById("app-root");
scrollContainer.addEventListener("scroll", () => {
  if (state.route !== "landing") return;
  const sections = ["home", "about", "specialties", "doctors", "contact"];
  const scrollTop = scrollContainer.scrollTop + 120;
  let current = "home";
  for (const id of sections) {
    const el = document.getElementById(`sec-${id}`);
    if (el && el.offsetTop <= scrollTop) current = id;
  }
  if (state.activeSection !== current) {
    state.activeSection = current;
    updateActiveNavUI();
  }
});

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-lang-toggle]")) setLanguage(state.lang === "ar" ? "en" : "ar");
  if (e.target.closest("[data-theme-toggle]")) setTheme(state.theme === "dark" ? "light" : "dark");
});
document.addEventListener("change", (e) => {
  if (e.target.matches("[data-lang-select]")) setLanguage(e.target.value);
  if (e.target.matches("[data-theme-select]")) setTheme(e.target.value);
});

document.getElementById("confirm-keep").addEventListener("click", closeModal);
document.getElementById("confirm-yes").addEventListener("click", () => {
  const action = confirmAction;
  closeModal();
  if (action) action();
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || document.getElementById("guest-booking-dialog")?.open) return;
  if (!document.getElementById("booking-modal").classList.contains("hidden")) closeBookingModal();
  else if (!document.getElementById("confirm-modal").classList.contains("hidden")) closeModal();
  else setSidebar(false);
});

// Capture phase: ask before any form "Cancel" runs, then replay the click
scrollContainer.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-confirm-discard]");
  if (!btn || btn.dataset.confirmed) return;
  e.preventDefault();
  e.stopPropagation();
  openModal({
    title: "Cancel your changes?",
    message: "Anything you have not saved will be lost.",
    keep: "Keep editing", yes: "Yes, cancel",
    onYes: () => { btn.dataset.confirmed = "1"; btn.click(); }
  });
}, true);

// Sidebar: toggle button, backdrop, and auto-close on small screens
scrollContainer.addEventListener("click", (e) => {
  if (e.target.closest("#sidebar-toggle")) setSidebar(!state.sidebarOpen);
  else if (e.target.closest(".portal-backdrop")) setSidebar(false);
});
scrollContainer.addEventListener("click", (e) => {
  if (window.innerWidth < 768 && e.target.closest("#portal-sidebar nav button")) state.sidebarOpen = false;
}, true);

scrollContainer.addEventListener("change", (e) => {
  const input = e.target.closest("[data-photo-input]");
  if (input) { readPhoto(input, input.files[0]); input.value = ""; }
});
scrollContainer.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-photo-remove]");
  if (btn) previewPhoto(btn.closest("[data-photo-editor]"), "");
});

document.getElementById("staff-portal-btn").addEventListener("click", () => {
  navigate("login", { role: "doctor" });
});

document.getElementById("mobile-menu-btn").addEventListener("click", () => {
  document.getElementById("mobile-menu").classList.toggle("hidden");
});

document.getElementById("close-booking-modal").addEventListener("click", closeBookingModal);
document.getElementById("booking-modal").addEventListener("keydown", e => {
  if (e.key !== "Tab") return;
  e.preventDefault();
  const close = document.getElementById("close-booking-modal");
  const primary = document.getElementById("view-appointments-from-modal");
  (document.activeElement === close ? primary : close).focus();
});

function hideSplash() {
  const splash = document.getElementById("splash-screen");
  splash.style.opacity = "0";
  setTimeout(() => splash.classList.add("hidden"), 450);
}

function showSplash() {
  const splash = document.getElementById("splash-screen");
  splash.classList.remove("hidden");
  requestAnimationFrame(() => {
    splash.style.opacity = "1";
  });
  const prog = document.getElementById("splash-progress");
  prog.style.width = "15%";
  setTimeout(() => { prog.style.width = "100%"; }, 80);
}

document.getElementById("skip-splash-btn").addEventListener("click", hideSplash);
document.getElementById("replay-splash-btn").addEventListener("click", () => {
  showSplash();
  setTimeout(hideSplash, 2200);
});

async function restoreSessionAndBoot() {
  await loadPublicCatalog();
  state.pendingBooking = readPendingBooking();
  if (state.pendingBooking && !getAccessToken()) navigate("login", { role: "patient" });
  if (getAccessToken()) {
    try {
      const me = await apiRequest("/api/accounts/me/", { silentAuthFail: true });
      const u = applyUserProfile(me);
      if (u.role !== "patient") clearPendingBooking();
      if (u.role === "doctor") goDoctorTab("dashboard");
      else if (u.role === "admin") goAdminTab("dashboard");
      else if (u.role === "receptionist") goRecTab("dashboard");
      else openPatientHome();
      await loadPortalDataForRole(u.role);
    } catch (err) {
      clearAuthSession();
      renderApp();
    }
  }
  await loadChatbotHistory();
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest(".pw-toggle-btn");
  if (!btn) return;
  const targetId = btn.dataset.togglePw;
  const input = targetId ? document.getElementById(targetId) : btn.parentElement?.querySelector("input");
  if (!input) return;
  const showing = input.type === "text";
  input.type = showing ? "password" : "text";
  const label = showing ? "Show password" : "Hide password";
  const translatedLabel = state.lang === "ar" ? trText(label) : label;
  btn.setAttribute("aria-label", translatedLabel);
  btn.setAttribute("title", translatedLabel);
  btn.innerHTML = `<i data-lucide="${showing ? "eye" : "eye-off"}" class="w-4 h-4"></i>`;
  if (window.lucide) lucide.createIcons();
});

window.addEventListener("DOMContentLoaded", () => {
  applyTheme();
  applyDirection();
  startTranslator();
  renderApp();
  renderChatbot();
  const prog = document.getElementById("splash-progress");
  setTimeout(() => { prog.style.width = "100%"; }, 80);
  setTimeout(hideSplash, 1400);
  restoreSessionAndBoot();
});

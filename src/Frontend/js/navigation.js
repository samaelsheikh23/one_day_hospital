// Route and portal selection, headers and sign-out.
function scrollToSection(secId) {
  clearPendingBooking();
  state.activeSection = secId;
  if (state.route !== "landing") {
    state.route = "landing";
    renderApp();
  }
  document.getElementById("mobile-menu").classList.add("hidden");
  requestAnimationFrame(() => {
    const el = document.getElementById(`sec-${secId}`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    updateActiveNavUI();
  });
}

function navigate(route, opts = {}) {
  if (!["register", "complete-profile"].includes(route)) state.tempReg = null;
  if (route === "register" && state.route !== "complete-profile") {
    state.registerMethod = "email";
    state.tempReg = null;
  }
  if (opts.specialty !== undefined) state.selectedSpecialty = opts.specialty;
  if (opts.doctorId !== undefined) state.selectedDoctorId = opts.doctorId;
  if (opts.role !== undefined) {
    if (state.loginRole !== opts.role) {
      state.loginIdentity = "";
      state.loginEmail = null;
      state.loginPhone = null;
      state.loginOtpStep = "request";
    }
    state.loginRole = opts.role;
  }
  if (route === "login" && opts.resetEmail !== false && opts.role !== undefined) {
    state.loginIdentity = "";
    state.loginEmail = null;
    state.loginPhone = null;
    state.loginOtpStep = "request";
  }
  if (opts.patientTab !== undefined) state.patientTab = opts.patientTab;
  if (["landing", "all-doctors", "doctor-details"].includes(route) || (opts.role && opts.role !== "patient")) {
    clearPendingBooking();
  }
  if (route === "forgot-password" && !state.resetEmail && state.loginEmail) {
    state.resetEmail = state.loginEmail;
  }
  state.errors.auth = null;
  state.route = route;
  renderApp();
  document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
  document.getElementById("mobile-menu").classList.add("hidden");
  if (route === "doctor-details") {
    loadDoctorSlots(state.selectedDoctorId, state.selectedDate || getTodayIso(), "booking");
  }
}

function goPatientTab(tab, opts = {}) {
  if (opts.doctorId !== undefined) state.selectedDoctorId = opts.doctorId;
  if (opts.apptId !== undefined) state.selectedApptId = opts.apptId;
  if (opts.rescheduleApptId !== undefined) state.rescheduleApptId = opts.rescheduleApptId;
  if (opts.recordId !== undefined) state.selectedRecordId = opts.recordId;
  if (opts.apptFilter !== undefined) state.apptFilter = opts.apptFilter;
  state.route = "patient-portal";
  state.patientTab = tab;
  if (tab === "appointment-details" && state.selectedApptId) {
    const appt = state.appointments.find(a => a.id === state.selectedApptId);
    if (appt?.rawId) {
      loadAppointmentDetail(appt.rawId, "patient");
      document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
  }
  renderApp();
  document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
  if (tab === "book-step") {
    loadDoctorSlots(state.selectedDoctorId, state.selectedDate || getTodayIso(), "booking", opts.requestedSlot);
  } else if (tab === "reschedule") {
    const appt = state.appointments.find(a => a.id === state.rescheduleApptId);
    if (appt) {
      state.selectedDate = appt.date || getTodayIso();
      loadDoctorSlots(appt.doctorId, state.selectedDate, "reschedule");
    }
  }
}

function goDoctorTab(tab, opts = {}) {
  if (opts.apptId !== undefined) state.selectedDocApptId = opts.apptId;
  if (opts.apptFilter !== undefined) state.docApptFilter = opts.apptFilter;
  if (opts.editingReport !== undefined) state.editingDocReport = opts.editingReport;
  state.route = "doctor-portal";
  state.doctorTab = tab;
  if (tab === "appointment-details" && state.selectedDocApptId) {
    const appt = state.doctorAppointments.find(a => a.id === state.selectedDocApptId);
    if (appt?.rawId) {
      loadAppointmentDetail(appt.rawId, "doctor");
      document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
  }
  renderApp();
  document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
}

function goAdminTab(tab, opts = {}) {
  if (opts.userId !== undefined) state.selectedAdminUserId = opts.userId;
  if (opts.userRoleFilter !== undefined) state.adminUserRoleFilter = opts.userRoleFilter;
  if (opts.defaultUserRole !== undefined) state.adminUserDefaultRole = opts.defaultUserRole;
  else if (tab === "add-user" && opts.defaultUserRole === undefined) state.adminUserDefaultRole = "Patient";
  if (opts.apptDoctorId !== undefined) state.adminApptDoctorId = opts.apptDoctorId || null;
  else if (tab === "appointments" && !opts.preserveDoctorFilter) state.adminApptDoctorId = null;
  if (opts.apptFilter !== undefined) state.adminApptFilter = opts.apptFilter;
  if (opts.payFilter !== undefined) state.adminPayFilter = opts.payFilter;
  if (opts.reportTab !== undefined) state.adminReportTab = opts.reportTab;
  if (opts.roleTab !== undefined) state.adminRoleTab = opts.roleTab;
  if (opts.notifFilter !== undefined) state.adminNotifFilter = opts.notifFilter;
  state.route = "admin-portal";
  state.adminTab = tab;
  if (tab === "reports") {
    state.loading.reports = true;
    state.errors.reports = null;
    renderApp();
    loadAdminReport(state.adminReportTab).then(() => {
      if (state.route === "admin-portal" && state.adminTab === "reports") renderApp();
    });
    document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
    return;
  }
  renderApp();
  document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
}

function goRecTab(tab, opts = {}) {
  if (opts.apptId !== undefined) state.selectedRecApptId = opts.apptId;
  if (opts.apptFilter !== undefined) state.recApptFilter = opts.apptFilter;
  if (opts.docSpecFilter !== undefined) state.recDocSpecFilter = opts.docSpecFilter;
  if (opts.payFilter !== undefined) state.recPayFilter = opts.payFilter;
  if (opts.notifFilter !== undefined) state.recNotifFilter = opts.notifFilter;
  state.route = "receptionist-portal";
  state.recTab = tab;
  if (tab === "appointment-details" && state.selectedRecApptId) {
    const appt = state.doctorAppointments.find(a => a.id === state.selectedRecApptId);
    if (appt?.rawId) {
      loadAppointmentDetail(appt.rawId, "receptionist");
      document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
  }
  renderApp();
  document.getElementById("app-root").scrollTo({ top: 0, behavior: "smooth" });
  if (tab === "book") {
    loadDoctorSlots(state.recBookDoctorId, state.recBookDate || getTodayIso(), "recBook");
  }
}

function updateActiveNavUI() {
  document.querySelectorAll(".nav-link").forEach(btn => {
    const isActive = (state.route === "landing" && btn.dataset.scrollSec === state.activeSection)
      || (["all-doctors", "doctor-details"].includes(state.route) && btn.dataset.scrollSec === "doctors");
    btn.classList.toggle("bg-blue-50", isActive);
    btn.classList.toggle("text-[#0B2C52]", isActive);
    btn.classList.toggle("font-semibold", isActive);
  });
}

// =========================================================================
// HEADER & AUTH BAR
// =========================================================================
function renderHeaderAuth() {
  const desktop = document.getElementById("header-auth-area");
  const mobile = document.getElementById("mobile-auth-area");
  const mobileQuick = document.getElementById("mobile-quick-toggles");
  if (mobileQuick) {
    const isDark = state.theme === "dark";
    mobileQuick.innerHTML = `
      <button type="button" data-lang-toggle data-no-i18n class="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-semibold text-[#0B2C52] border border-slate-200 hover:bg-slate-50 transition">
        <i data-lucide="globe" class="w-3.5 h-3.5"></i><span>${state.lang === "ar" ? "الإنجليزية" : "العربية"}</span>
      </button>
      <button type="button" data-theme-toggle aria-label="${isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}" class="inline-flex items-center justify-center p-1.5 rounded-lg text-[#0B2C52] border border-slate-200 hover:bg-slate-50 transition">
        <i data-lucide="${isDark ? "sun" : "moon"}" class="w-3.5 h-3.5"></i>
      </button>
    `;
  }
  const isDoc = state.user?.role === "doctor";
  const isAdm = state.user?.role === "admin";
  const isRec = state.user?.role === "receptionist";
  const unreadCount = (isAdm ? state.adminNotifications : isRec ? state.recNotifications : isDoc ? state.doctorNotifications : state.notifications).filter(n => n.unread).length;

  if (state.user) {
    desktop.innerHTML = `
      ${langButtonHtml()}
      ${themeButtonHtml()}
      <button type="button" id="header-bell-btn" class="relative p-2 rounded-xl text-slate-600 hover:bg-slate-100 transition" title="Notifications">
        <i data-lucide="bell" class="w-5 h-5"></i>
        ${unreadCount > 0 ? `<span class="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-rose-500"></span>` : ""}
      </button>
      <button type="button" id="header-portal-btn" class="inline-flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 transition">
        ${avatarHtml(state.user.role, state.user.name, "w-7 h-7 text-xs")}
        <div class="text-left leading-tight">
          <div class="text-xs font-semibold text-slate-900">${state.user.name}</div>
          <div class="text-[10px] text-[#1D63B8] font-medium">${isAdm ? (state.route === "admin-portal" ? "Admin Portal" : "Open Admin Portal") : isRec ? (state.route === "receptionist-portal" ? "Receptionist Portal" : "Open Reception Portal") : isDoc ? (state.route === "doctor-portal" ? "Doctor Portal" : "Open Doctor Portal") : (state.route === "patient-portal" ? "Patient Portal" : "Open Dashboard")}</div>
        </div>
      </button>
      <button id="logout-btn" type="button" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition" title="Logout">
        <i data-lucide="log-out" class="w-4 h-4"></i>
      </button>
    `;
    mobile.innerHTML = `
      ${langButtonHtml()}
      ${themeButtonHtml()}
      <button type="button" id="mobile-portal-btn" class="flex-1 py-2 px-3 rounded-lg bg-[#0B2C52] text-white text-sm font-semibold">My Dashboard</button>
      <button type="button" id="mobile-logout-btn" class="py-2 px-3 rounded-lg bg-rose-50 text-rose-700 text-sm font-semibold">Logout</button>
    `;
  } else {
    desktop.innerHTML = `
      ${langButtonHtml()}
      ${themeButtonHtml()}
      <button type="button" data-route="login" class="nav-route px-4 py-1.5 rounded-xl text-sm font-semibold bg-[#0B2C52] text-white hover:bg-[#103D70] transition shadow-sm">Login</button>
      <button type="button" data-route="register" class="nav-route px-3.5 py-1.5 rounded-xl text-sm font-semibold text-[#0B2C52] border border-slate-200 hover:bg-slate-50 transition">Register</button>
    `;
    mobile.innerHTML = `
      ${langButtonHtml()}
      ${themeButtonHtml()}
      <button type="button" data-route="login" class="nav-route flex-1 py-2 px-3 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold">Login</button>
      <button type="button" data-route="register" class="nav-route flex-1 py-2 px-3 rounded-xl border border-slate-200 text-slate-800 text-sm font-semibold">Register</button>
    `;
  }
  updateActiveNavUI();
}

function bindNavigationEvents() {
  document.querySelectorAll("[data-retry-public]").forEach(btn => {
    btn.addEventListener("click", () => loadPublicCatalog());
  });
  document.querySelectorAll("[data-retry-portal]").forEach(btn => {
    btn.addEventListener("click", () => {
      if (state.user?.role) loadPortalDataForRole(state.user.role);
    });
  });

  document.querySelectorAll("[data-directory]").forEach(btn => {
    btn.onclick = () => navigate("all-doctors");
  });
  document.querySelectorAll(".scroll-nav-btn").forEach(btn => {
    btn.onclick = () => {
      if (btn.dataset.scrollSec === "doctors") {
        state.searchQuery = "";
        navigate("all-doctors", { specialty: "all" });
        return;
      }
      state.contactSource = btn.dataset.supportContact ? "it_support" : "contact";
      scrollToSection(btn.dataset.scrollSec);
    };
  });

  document.getElementById("guest-back-doctor")?.addEventListener("click", () => {
    const draft = state.pendingBooking;
    state.selectedDate = draft.date;
    state.selectedSlotIso = draft.startAt;
    state.selectedSlot = draft.startAt ? formatIsoTime(draft.startAt) : "";
    state.bookingVisitType = draft.visitType;
    navigate("doctor-details", { doctorId: draft.doctorId });
  });
  document.querySelectorAll(".nav-route").forEach(btn => {
    btn.addEventListener("click", () => {
      if (state.route === "doctor-details" && ["login", "register"].includes(btn.dataset.route)) {
        const doctor = DOCTORS.find(d => d.id === state.selectedDoctorId);
        if (doctor?.isAccepting) rememberGuestSelection(guestSelection(doctor, true));
      }
      navigate(btn.dataset.route, btn.dataset.route === "login" ? { role: "patient" } : {});
    });
  });

  const logout = () => {
    const wasAdmin = state.user?.role === "admin";
    clearAuthSession();
    state.sidebarOpen = false;
    clearPendingBooking();
    state.loginIdentity = "";
    state.loginEmail = null;
    state.loginPhone = null;
    state.loginOtpStep = "request";
    state.loginOtpMaskedPhone = "";
    showToast("Signed out successfully", "info");
    scrollToSection("home");
    if (wasAdmin) loadPublicCatalog();
    renderChatbot();
  };
  document.getElementById("logout-btn")?.addEventListener("click", logout);
  document.getElementById("pt-logout-btn")?.addEventListener("click", logout);
  document.getElementById("mobile-logout-btn")?.addEventListener("click", logout);

  document.getElementById("doc-logout-btn")?.addEventListener("click", logout);
  document.getElementById("adm-logout-btn")?.addEventListener("click", logout);
  document.getElementById("rec-logout-btn")?.addEventListener("click", logout);
  document.getElementById("header-portal-btn")?.addEventListener("click", () => state.user?.role === "admin" ? goAdminTab("dashboard") : state.user?.role === "receptionist" ? goRecTab("dashboard") : state.user?.role === "doctor" ? goDoctorTab("dashboard") : goPatientTab("dashboard"));
  document.getElementById("mobile-portal-btn")?.addEventListener("click", () => state.user?.role === "admin" ? goAdminTab("dashboard") : state.user?.role === "receptionist" ? goRecTab("dashboard") : state.user?.role === "doctor" ? goDoctorTab("dashboard") : goPatientTab("dashboard"));
  document.getElementById("header-bell-btn")?.addEventListener("click", () => state.user?.role === "admin" ? goAdminTab("notifications") : state.user?.role === "receptionist" ? goRecTab("notifications") : state.user?.role === "doctor" ? goDoctorTab("notifications") : goPatientTab("notifications"));
}

async function openRoleHome(role) {
  if (role === "doctor") goDoctorTab("dashboard");
  else if (role === "admin") goAdminTab("dashboard");
  else if (role === "receptionist") goRecTab("dashboard");
  else openPatientHome();
  await loadPortalDataForRole(role);
}

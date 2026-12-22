// Sign-in screens, guest booking and account recovery.
function authShell(leftTitle, leftSubtitle, rightHtml) {
  const pendingDoc = DOCTORS.find(d => d.id === state.pendingBooking?.doctorId);
  return `
    <section class="max-w-5xl mx-auto px-4 sm:px-6 py-5 sm:py-10 fade-in">
      <div class="bg-white rounded-3xl border border-slate-200 shadow-xl overflow-hidden grid grid-cols-1 lg:grid-cols-12 min-h-[480px]">
        <div class="lg:col-span-5 navy-gradient text-white ${pendingDoc ? "p-4 lg:p-8" : "p-8"} flex flex-col justify-between">
          <div>
            <div class="${pendingDoc ? "hidden lg:block" : ""}">
            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 text-blue-100 text-xs font-semibold mb-6">
              <i data-lucide="shield-check" class="w-3.5 h-3.5"></i> One Day Hospital
            </div>
            <h1 class="text-2xl sm:text-3xl font-extrabold leading-tight mb-3">${leftTitle}</h1>
            <p class="text-blue-100/90 text-sm leading-relaxed">${leftSubtitle}</p>
            </div>
            ${pendingDoc ? `<div class="lg:mt-6 lg:mb-5">${selectionSummary(pendingDoc, state.pendingBooking, true)}</div>` : ""}
          </div>
          <div class="${pendingDoc ? "hidden lg:block" : ""} pt-6 border-t border-white/15 text-xs text-blue-200/80">
            Damanhour University Hospital · Secure Portal
          </div>
        </div>
        <div class="lg:col-span-7 p-5 sm:p-9 flex flex-col justify-center">
          ${rightHtml}
        </div>
      </div>
    </section>
  `;
}


const LOGIN_ROLES = {
  patient: { label: "Patient", portal: "Patient Portal", hint: "Sign in with your patient account to book and manage appointments.", side: "Sign in to book appointments, view specialist schedules, and access your One Day Hospital patient portal." },
  doctor: { label: "Doctor", portal: "Doctor Portal", hint: "Sign in with your doctor account to manage your schedule and visits.", side: "Sign in to view your clinic queue, manage your schedule, and write visit reports." },
  receptionist: { label: "Receptionist", portal: "Reception Portal", hint: "Sign in with your reception account to manage bookings.", side: "Sign in to book visits and collect payments at the front desk." },
  admin: { label: "Admin", portal: "Admin Portal", hint: "Sign in with your admin account to manage the hospital system.", side: "Sign in to manage users, appointments, payments, and reports." }
};

function renderSocialAuthSection(portal = "patient") {
  if (!state.publicSettings?.google_oauth_enabled || !state.publicSettings?.google_client_id) return "";
  return `
    <div class="space-y-3.5">
      <div class="relative flex items-center gap-3">
        <div class="flex-1 h-px bg-slate-200"></div>
        <span class="text-xs font-medium text-slate-400">or</span>
        <div class="flex-1 h-px bg-slate-200"></div>
      </div>
      <button
        type="button"
        data-social-provider="google"
        data-social-portal="${escapeHtml(portal)}"
        aria-label="Continue With Google"
        class="social-auth-btn w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 hover:border-[#1D63B8] text-slate-700 font-semibold text-sm flex items-center justify-center gap-2.5 transition focus:outline-none focus:border-[#1D63B8]"
      >
        <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
          <path fill="#EA4335" d="M12 5.04c1.94 0 3.51.68 4.69 1.79l3.49-3.49C18.06 1.38 15.29.36 12 .36 7.36.36 3.35 3.02 1.39 6.91l4.06 3.15C6.43 7.12 9 5.04 12 5.04z"/>
          <path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58l3.76 2.91c2.2-2.03 3.66-5.02 3.66-8.73z"/>
          <path fill="#FBBC05" d="M5.45 14.94A6.97 6.97 0 0 1 5.08 12c0-1.02.18-2.01.49-2.94L1.51 5.91A11.96 11.96 0 0 0 .36 12c0 1.94.46 3.77 1.28 5.39l3.81-2.45z"/>
          <path fill="#34A853" d="M12 23.64c3.24 0 5.95-1.07 7.94-2.9l-3.76-2.91c-1.07.72-2.45 1.15-4.18 1.15-3 0-5.57-2.08-6.55-4.96l-4.06 3.15C3.35 20.98 7.36 23.64 12 23.64z"/>
        </svg>
        <span>Continue With Google</span>
      </button>
    </div>
  `;
}

// A guest can choose a doctor before signing in. This never reserves a slot.
const GUEST_BOOKING_KEY = "odh_pending_visit";

function clearPendingBooking() {
  state.pendingBooking = null;
  try { sessionStorage.removeItem(GUEST_BOOKING_KEY); } catch (e) {}
}

function readPendingBooking() {
  try {
    const draft = JSON.parse(sessionStorage.getItem(GUEST_BOOKING_KEY));
    if (!draft || !/^\d+$/.test(draft.doctorId) || !Object.hasOwn(VISIT_TYPES, draft.visitType)) return null;
    if (!/^\d{4}-\d\d-\d\d$/.test(draft.date) || draft.date > getBookingMaxDateIso() || draft.date < getTodayIso()) return null;
    if (draft.startAt && (!Number.isFinite(Date.parse(draft.startAt)) || formatIsoDate(draft.startAt) !== draft.date)) return null;
    return draft;
  } catch (e) {
    return null;
  }
}

function guestSelection(doc, withSlot) {
  return {
    doctorId: doc.id,
    date: withSlot && state.selectedDate ? state.selectedDate : getTodayIso(),
    startAt: withSlot ? state.selectedSlotIso : "",
    visitType: withSlot ? state.bookingVisitType : "new",
  };
}

function rememberGuestSelection(draft) {
  state.pendingBooking = draft;
  try { sessionStorage.setItem(GUEST_BOOKING_KEY, JSON.stringify(draft)); } catch (e) {}
}

function selectionSummary(doc, draft, dark = false) {
  return `<div class="rounded-xl p-4 border space-y-1.5 ${dark ? "bg-white/10 border-white/20 text-white" : "bg-[#EAF2FC] border-blue-100 text-[#0B2C52]"}">
    <div class="text-xs font-semibold ${dark ? "text-blue-100" : "text-[#1D63B8]"}">Your selection</div>
    <div class="font-bold text-base">${escapeHtml(doc.name)}</div>
    <div class="text-xs">${escapeHtml(doc.specialty)} · ${escapeHtml(doc.room)} · ${doc.fee} EGP</div>
    ${draft.startAt ? `<div class="text-xs font-semibold">${escapeHtml(draft.date)} · ${formatIsoTime(draft.startAt)}</div>
      <div class="text-xs">${VISIT_TYPES[draft.visitType]}</div>` : `<div class="text-xs">Choose a time after signing in</div>`}
  </div>`;
}

function showGuestBooking(doctorId, withSlot) {
  const doc = DOCTORS.find(d => d.id === doctorId);
  if (!doc?.isAccepting || state.user) return;
  const draft = guestSelection(doc, withSlot);
  const dialog = document.createElement("dialog");
  dialog.id = "guest-booking-dialog";
  dialog.setAttribute("aria-labelledby", "guest-booking-title");
  dialog.setAttribute("aria-describedby", "guest-booking-message");
  dialog.className = "p-0 rounded-2xl bg-white text-slate-900 shadow-2xl border border-slate-200";
  dialog.innerHTML = `
    <div class="p-6 sm:p-7">
      <div class="flex items-center justify-between mb-4">
        <span class="w-10 h-10 inline-flex items-center justify-center rounded-xl bg-[#EAF2FC] text-[#1D63B8]">
          <i data-lucide="calendar-check" class="w-5 h-5"></i>
        </span>
        <button type="button" data-close-guest aria-label="Close" class="p-2 text-slate-500 hover:bg-slate-100 rounded-xl">
          <i data-lucide="x" class="w-5 h-5"></i>
        </button>
      </div>
      <h2 id="guest-booking-title" class="text-xl font-bold text-[#0B2C52] leading-snug">Log in to view your profile and book an appointment</h2>
      <p id="guest-booking-message" class="mt-2 mb-4 text-sm text-slate-600">After login, you’ll return to this doctor to finish booking.</p>
      ${selectionSummary(doc, draft)}
      <button id="guest-login" type="button" autofocus class="w-full mt-5 py-3 rounded-xl bg-[#0B2C52] text-white font-bold text-sm hover:bg-[#103D70] transition">Login</button>
      <button id="guest-register" type="button" class="w-full mt-2 py-2 rounded-xl text-[#1D63B8] text-sm font-semibold hover:underline">Create an account</button>
    </div>`;
  document.body.appendChild(dialog);
  if (state.lang === "ar") translateTree(dialog);
  if (window.lucide) lucide.createIcons();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  dialog.querySelector("[data-close-guest]").onclick = () => dialog.close();
  dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
  const proceed = route => {
    dialog.close();
    rememberGuestSelection(draft);
    navigate(route, { role: "patient" });
  };
  dialog.querySelector("#guest-login").onclick = () => proceed("login");
  dialog.querySelector("#guest-register").onclick = () => proceed("register");
  dialog.showModal();
}

function openPatientHome() {
  const draft = state.pendingBooking;
  if (!draft) return goPatientTab("dashboard");
  const doc = DOCTORS.find(d => d.id === draft.doctorId);
  clearPendingBooking();
  if (!doc?.isAccepting) {
    showToast("This doctor is no longer available. Please choose another doctor.", "info");
    return goPatientTab("doctors");
  }
  state.selectedDate = draft.date >= getTodayIso() ? draft.date : getTodayIso();
  state.selectedSlotIso = draft.startAt;
  state.selectedSlot = draft.startAt ? formatIsoTime(draft.startAt) : "";
  state.bookingVisitType = draft.visitType;
  goPatientTab("book-step", { doctorId: doc.id, requestedSlot: draft.startAt });
}

function renderLogin() {
  if (!LOGIN_ROLES[state.loginRole]) state.loginRole = "patient";
  const isStaff = state.loginRole !== "patient";
  const role = LOGIN_ROLES[state.loginRole];
  const pendingDoc = state.loginRole === "patient" && state.pendingBooking
    ? DOCTORS.find(d => d.id === state.pendingBooking.doctorId)
    : null;
  const methods = [{ id: "email", label: isStaff ? "Email & Password" : "Password", icon: "key-round" }];
  if (state.publicSettings?.email_enabled) methods.push({ id: "email-otp", label: "Email OTP", icon: "mail" });
  if (state.publicSettings?.phone_otp_enabled) methods.push({ id: "phone", label: "SMS OTP", icon: "smartphone" });
  const selected = methods.some(m => m.id === state.loginMethod) ? state.loginMethod : "email";
  const emailCode = selected === "email-otp";

  const rightHtml = `
    <div class="space-y-4">
      ${isStaff ? `
        <div class="grid grid-cols-3 gap-1 p-1 bg-slate-100 rounded-xl">
          ${Object.entries(LOGIN_ROLES).filter(([id]) => id !== "patient").map(([id, r]) => `
            <button type="button" data-login-role="${id}" aria-pressed="${state.loginRole === id}" class="role-tab-btn py-2 px-2 rounded-lg text-xs font-semibold transition ${state.loginRole === id ? "bg-white text-[#0B2C52] shadow-sm" : "text-slate-500 hover:text-slate-800"}">${r.label}</button>
          `).join("")}
        </div>
      ` : ""}

      <div>
        <span class="inline-block px-2.5 py-0.5 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-[11px] font-semibold mb-2">${role.portal}</span>
        <h2 class="text-xl sm:text-2xl font-bold text-slate-900">${pendingDoc ? `Continue booking with ${escapeHtml(pendingDoc.name)}` : "Log in to One Day Hospital"}</h2>
        ${pendingDoc ? `
          <p class="text-xs mt-2 rounded-lg bg-[#EAF2FC] text-[#0B2C52] p-3">Your time will be checked again before you confirm.</p>
          <button type="button" id="guest-back-doctor" class="mt-2 text-xs text-[#1D63B8] font-semibold hover:underline">Back to doctor profile</button>
        ` : `<p class="text-xs text-slate-500 mt-1">${role.hint}</p>`}
      </div>

      ${methods.length > 1 ? `
        <div class="grid ${methods.length === 3 ? "grid-cols-3" : "grid-cols-2"} gap-1 p-1 bg-slate-100 rounded-xl">
          ${methods.map(m => `
            <button type="button" data-login-method="${m.id}" aria-pressed="${selected === m.id}"
              class="login-method-tab py-2 px-1 rounded-lg text-xs font-semibold transition flex flex-col sm:flex-row items-center justify-center gap-1 ${selected === m.id ? "bg-white text-[#0B2C52] shadow-sm" : "text-slate-500 hover:text-slate-800"}">
              <i data-lucide="${m.icon}" class="w-3.5 h-3.5 shrink-0"></i><span>${escapeHtml(m.label)}</span>
            </button>`).join("")}
        </div>
      ` : ""}

      ${renderErrorBanner(state.errors.auth)}

      ${selected === "email" ? `
        <form id="login-form" class="space-y-3.5">
          <div>
            <label for="login-email" class="block text-xs font-semibold text-slate-700 mb-1">${isStaff ? "Email Address" : "Email, national ID or phone number"}</label>
            <input id="login-email" type="${isStaff ? "email" : "text"}" autocomplete="username" required value="${escapeHtml(state.loginIdentity)}" placeholder="${isStaff ? "Enter your email address" : "Enter your email, national ID or phone"}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
          </div>
          <div>
            <div class="flex justify-between items-center mb-1">
              <label class="text-xs font-semibold text-slate-700">Password</label>
              ${(!onGitHubPages || state.publicSettings?.email_enabled) ? `<button type="button" data-route="forgot-password" class="nav-route text-xs font-semibold text-[#1D63B8] hover:underline">Forgot password?</button>` : ""}
            </div>
            ${passwordInputHtml({ id: "login-password", attrs: 'autocomplete="current-password" required', placeholder: "Enter your password", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
          </div>
          <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
            ${pendingDoc ? "Log in and continue" : "Sign In"}
          </button>
        </form>
      ` : state.loginOtpStep === "verify" ? `
        <div class="space-y-3.5">
          <div class="bg-[#EAF2FC] border border-blue-200 rounded-xl p-3 text-xs text-slate-700">
            ${emailCode ? "Enter the 6-digit code sent to your registered email" : state.loginOtpChannel === "whatsapp" ? "Enter the 6-digit OTP sent via WhatsApp to" : "SMS verification for"}
            <bdi class="font-semibold break-all">${escapeHtml(emailCode ? state.loginEmail : state.loginOtpMaskedPhone || state.loginPhone)}</bdi>
            ${!emailCode && state.loginOtpChannel === "sms" ? '<p id="sms-delivery" role="status" class="mt-1 font-semibold"></p>' : ""}
            <p class="mt-1">Codes expire after 10 minutes. Wait one minute before requesting another.</p>
          </div>
          <form id="login-otp-verify-form" class="space-y-4">
            <div class="flex gap-2 justify-between" dir="ltr">
              ${[0, 1, 2, 3, 4, 5].map(i => `
                <input type="text" maxlength="1" inputmode="numeric" aria-label="${state.lang === "ar" ? "رقم" : "Digit"} ${i + 1}" class="login-otp-input otp-input min-w-0 w-11 h-12 sm:w-12 sm:h-13 text-center text-lg font-bold rounded-xl border border-slate-200 bg-slate-50 text-[#0B2C52]" data-login-otp-idx="${i}" value="" />
              `).join("")}
            </div>
            <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
              Verify &amp; Sign In
            </button>
          </form>
          <div class="flex items-center justify-between text-xs pt-1">
            <button type="button" id="resend-login-otp-btn" class="font-semibold text-[#1D63B8] hover:underline disabled:opacity-60 disabled:cursor-not-allowed">Resend OTP</button>
            <button type="button" id="change-login-phone-btn" class="text-slate-500 hover:text-[#0B2C52]">${emailCode ? "Change email address" : "Change phone number"}</button>
          </div>
        </div>
      ` : `
        <form id="login-otp-request-form" class="space-y-3.5">
          <div>
            ${emailCode ? `
              <label for="login-email" class="block text-xs font-semibold text-slate-700 mb-1">Registered Email Address</label>
              <input id="login-email" type="email" autocomplete="email" required value="${escapeHtml(state.loginEmail || "")}" placeholder="name@example.com" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            ` : `
            <label class="block text-xs font-semibold text-slate-700 mb-1">Registered Phone Number</label>
            <input id="login-phone" type="tel" autocomplete="tel" required value="${escapeHtml(state.loginPhone || "")}" placeholder="Enter your phone number" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            `}
          </div>
          <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
            Send OTP Code
          </button>
        </form>
      `}

      ${renderSocialAuthSection(state.loginRole || "patient")}

      <p class="text-xs text-center text-slate-500 pt-1">
        ${state.loginRole === "patient" ? `Don't have an account?
        <button type="button" data-route="register" class="nav-route font-semibold text-[#1D63B8] hover:underline">Create an account</button>` : "Staff accounts are created by the hospital admin."}
      </p>
    </div>
  `;

  return authShell("Welcome back.<br/>Your health, within reach.", role.side, rightHtml);
}

const REGISTER_METHODS = [
  { key: "email", label: "Email", icon: "mail", id: "reg-email", type: "email", hint: "Enter your email address" },
  { key: "national_id", label: "National ID", icon: "id-card", id: "reg-nid", type: "text", hint: "14-digit Egyptian National ID" },
  { key: "phone_number", label: "Phone Number", icon: "smartphone", id: "reg-phone", type: "tel", hint: "01012345678" },
];

function checkIdentifier(key, value) {
  if (key === "national_id") return validateNationalId(value, { required: true });
  if (key === "phone_number") return validateEgyptianPhone(value);
  return { value: value.trim().toLowerCase(), error: validateEmail(value) };
}

function renderRegister() {
  const draft = state.tempReg || {};
  const values = { email: draft.email, national_id: draft.nationalId, phone_number: draft.phone };
  const rightHtml = `
    <div class="space-y-4">
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Create your account</h2>
        <p class="text-xs text-slate-500 mt-1">Register as a patient to book appointments and track your care.</p>
      </div>
      ${renderErrorBanner(state.errors.auth)}
      <form id="register-form" class="space-y-3.5">
        <fieldset>
          <legend class="text-xs font-semibold text-slate-700 mb-2">Register with</legend>
          <div class="grid grid-cols-3 gap-1 p-1 bg-slate-100 rounded-xl">
            ${REGISTER_METHODS.map(m => `
              <label class="cursor-pointer">
                <input type="radio" name="register-method" class="peer sr-only" value="${m.key}" ${state.registerMethod === m.key ? "checked" : ""} />
                <span class="flex flex-col items-center gap-1 py-2 rounded-lg text-xs font-semibold text-slate-500 peer-checked:bg-white peer-checked:text-[#1D63B8] peer-checked:shadow-sm peer-focus-visible:ring-2 peer-focus-visible:ring-blue-500">
                  <i data-lucide="${m.icon}" class="w-4 h-4"></i>${m.label}
                </span>
              </label>`).join("")}
          </div>
        </fieldset>
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
          <input id="reg-name" type="text" autocomplete="name" required value="${escapeHtml(state.tempReg?.name || "")}" placeholder="Enter your full name" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
        </div>
        ${REGISTER_METHODS.map(m => `
          <div data-register-field="${m.key}" ${state.registerMethod === m.key ? "" : "hidden"}>
            <label for="${m.id}" class="block text-xs font-semibold text-slate-700 mb-1">${m.key === "email" ? "Email Address" : m.label}</label>
            <input id="${m.id}" type="${m.type}" required dir="ltr" ${state.registerMethod === m.key ? "" : "disabled"}
              ${m.key === "email" ? 'autocomplete="email"' : m.key === "phone_number" ? 'inputmode="numeric" maxlength="11" autocomplete="tel"' : 'inputmode="numeric" maxlength="14" autocomplete="off"'}
              value="${escapeHtml(values[m.key] || "")}" placeholder="${m.hint}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
          </div>`).join("")}
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            ${passwordInputHtml({ id: "reg-pass", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">Confirm Password</label>
            ${passwordInputHtml({ id: "reg-pass-confirm", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Repeat password", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
          </div>
        </div>
        <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
          Continue to Profile
        </button>
      </form>
      ${renderSocialAuthSection("patient")}

      <p class="text-xs text-center text-slate-500">
        Already have an account?
        <button type="button" data-route="login" class="nav-route font-semibold text-[#1D63B8] hover:underline">Sign In</button>
      </p>
    </div>
  `;
  return authShell(
    "Your care journey<br/>starts here.",
    "Create your patient account in seconds to unlock same-day clinic booking across all specialties.",
    rightHtml
  );
}

function renderCompleteProfile() {
  const tr = state.tempReg || {};
  const isOAuth = Boolean(tr.oauth);
  const needsPhone = isOAuth || tr.method === "phone_number";
  const needsId = isOAuth || tr.method === "national_id";
  const selectedBlood = tr.bloodType || "A+";
  const selectedGender = tr.gender || "Female";
  const rightHtml = `
    <div class="space-y-4">
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Complete your profile</h2>
        <p class="text-xs text-slate-500 mt-1">${isOAuth ? "Almost done. Complete your patient profile to book appointments." : "Provide your medical basics so our doctors are prepared for your visit."}</p>
      </div>
      ${renderErrorBanner(state.errors.auth)}
      <form id="complete-profile-form" class="space-y-3.5">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">${needsPhone ? "Phone Number" : "Phone Number (optional)"}</label>
            <input id="prof-phone" type="tel" autocomplete="tel" ${needsPhone ? "required" : ""} maxlength="11" inputmode="numeric" value="${escapeHtml(tr.phone || "")}" placeholder="01012345678" class="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">Governorate</label>
            <select id="prof-gov" required class="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:border-[#1D63B8]">
              <option value="">Select governorate</option>
              ${GOVERNORATES.map(g => `<option value="${g}" ${tr.governorate === g ? "selected" : ""}>${g}</option>`).join("")}
            </select>
          </div>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">${needsId ? "National ID (14 digits)" : "National ID (optional)"}</label>
          <input id="prof-nid" type="text" ${needsId ? "required" : ""} maxlength="14" inputmode="numeric" value="${escapeHtml(tr.nationalId || "")}" placeholder="14-digit Egyptian National ID" class="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1.5">Blood Type</label>
          <div class="grid grid-cols-4 gap-2">
            ${BLOOD_TYPES.filter(bt => bt !== "Unknown").map(bt => `
              <label class="cursor-pointer">
                <input type="radio" name="bloodType" value="${bt}" ${selectedBlood === bt ? "checked" : ""} class="peer sr-only" />
                <div class="py-1.5 text-center rounded-xl border border-slate-200 text-xs font-bold text-slate-700 peer-checked:bg-[#0B2C52] peer-checked:text-white peer-checked:border-[#0B2C52] transition">${bt}</div>
              </label>
            `).join("")}
          </div>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1.5">Gender</label>
          <div class="grid grid-cols-2 gap-3">
            <label class="cursor-pointer">
              <input type="radio" name="gender" value="Female" ${selectedGender === "Female" ? "checked" : ""} class="peer sr-only" />
              <div class="py-2 text-center rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 peer-checked:bg-[#0B2C52] peer-checked:text-white peer-checked:border-[#0B2C52] transition">Female</div>
            </label>
            <label class="cursor-pointer">
              <input type="radio" name="gender" value="Male" ${selectedGender === "Male" ? "checked" : ""} class="peer sr-only" />
              <div class="py-2 text-center rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 peer-checked:bg-[#0B2C52] peer-checked:text-white peer-checked:border-[#0B2C52] transition">Male</div>
            </label>
          </div>
        </div>
        <div class="flex gap-2.5">
          ${isOAuth ? `
            <button type="button" id="skip-complete-profile-btn" class="px-4 py-2.5 rounded-xl border border-slate-200 text-slate-700 font-semibold text-sm hover:bg-slate-50 transition">
              Skip for now
            </button>
          ` : `
            <button type="button" data-route="register" class="nav-route px-4 py-2.5 rounded-xl border border-slate-200 text-slate-700 font-semibold text-sm hover:bg-slate-50 transition">
              Back to Step 1
            </button>
          `}
          <button type="submit" class="flex-1 py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
            Save &amp; Complete Registration
          </button>
        </div>
      </form>
    </div>
  `;
  return authShell(
    "Almost there.<br/>Tell us about you.",
    "Your governorate, blood type, and contact details help our medical staff serve you faster.",
    rightHtml
  );
}

function renderForgotPassword() {
  const rightHtml = `
    <div class="space-y-4">
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Forgot your password?</h2>
        <p class="text-xs text-slate-500 mt-1">Enter your registered email address and we'll send you a 6-digit verification code.</p>
      </div>
      ${renderErrorBanner(state.errors.auth)}
      <form id="forgot-form" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
          <input id="forgot-email" type="email" required placeholder="Enter your email address" value="${escapeHtml(state.resetEmail || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
        </div>
        <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition">Send Verification Code</button>
      </form>
      <button type="button" data-route="login" class="nav-route text-xs font-semibold text-slate-500 hover:text-[#0B2C52] inline-flex items-center gap-1">
        <i data-lucide="arrow-left" class="w-3.5 h-3.5"></i> Back to Login
      </button>
    </div>
  `;
  return authShell("Forgot your<br/>password?", "No worries—we'll help you reset it in a few quick steps.", rightHtml);
}

function renderVerifyEmail() {
  const rightHtml = `
    <div class="space-y-4">
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Verify your email</h2>
        <p class="text-xs text-slate-500 mt-1">We sent a 6-digit code to <strong class="text-slate-800">${escapeHtml(state.resetEmail)}</strong>.</p>
      </div>
      ${renderErrorBanner(state.errors.auth)}
      <form id="verify-form" class="space-y-4">
        <div class="flex gap-2 sm:gap-3 justify-between" dir="ltr">
          ${[0, 1, 2, 3, 4, 5].map(i => `
            <input type="text" maxlength="1" inputmode="numeric" class="email-otp-input otp-input w-11 h-12 sm:w-12 sm:h-14 text-center text-lg font-bold rounded-xl border border-slate-200 bg-slate-50 text-[#0B2C52]" data-otp-idx="${i}" value="" />
          `).join("")}
        </div>
        <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition">Verify Code</button>
      </form>
      <div class="flex items-center justify-between text-xs">
        <button id="resend-otp-btn" type="button" class="font-semibold text-[#1D63B8] hover:underline">Resend code</button>
        <button type="button" data-route="login" class="nav-route text-slate-500 hover:text-[#0B2C52]">Back to Login</button>
      </div>
    </div>
  `;
  return authShell("Check your<br/>inbox", "Enter the 6-digit security code we sent to confirm your identity.", rightHtml);
}

function renderResetPassword() {
  const rightHtml = `
    <div class="space-y-4">
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Create a new password</h2>
        <p class="text-xs text-slate-500 mt-1">Choose a strong password of at least 8 characters (uppercase, lowercase, number, and symbol like @, #, !).</p>
      </div>
      ${renderErrorBanner(state.errors.auth)}
      <form id="reset-form" class="space-y-3.5">
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">New Password</label>
          ${passwordInputHtml({ id: "reset-pass", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "••••••••", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">Confirm New Password</label>
          ${passwordInputHtml({ id: "reset-pass-confirm", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "••••••••", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
        </div>
        <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition">Update Password</button>
      </form>
    </div>
  `;
  return authShell("Create a new<br/>password", "Your new password must be different from your previous one.", rightHtml);
}

function renderPasswordUpdated() {
  const rightHtml = `
    <div class="text-center space-y-5 py-4">
      <div class="w-16 h-16 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto">
        <i data-lucide="check-circle-2" class="w-8 h-8"></i>
      </div>
      <div>
        <h2 class="text-2xl font-bold text-slate-900">Password Updated!</h2>
        <p class="text-sm text-slate-500 mt-1">Your password has been changed successfully. You can now sign in with your new credentials.</p>
      </div>
      <button type="button" data-route="login" class="nav-route w-full py-3 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition">Back to Login</button>
    </div>
  `;
  return authShell("You're all set.<br/>Welcome back.", "Your account security has been updated.", rightHtml);
}

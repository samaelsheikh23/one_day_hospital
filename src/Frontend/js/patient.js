// =========================================================================
// PATIENT PORTAL (Sidebar + All Patient Screens from Figma)
// =========================================================================
function renderSlotPickerHtml(slots, selectedIso, btnClass = "slot-btn", target = "booking") {
  if (state.loading.slots) {
    return `<div class="py-4 text-xs text-slate-500 flex items-center gap-2"><span class="w-4 h-4 rounded-full border-2 border-[#0B2C52] border-t-transparent animate-spin"></span> Loading available slots...</div>`;
  }
  if (state.errors.slots) {
    return renderErrorBanner(state.errors.slots);
  }
  const available = (slots || []).filter(s => s.status === "available");
  if (!available.length) {
    return `<div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500">No available time slots on this date. Please select another working day (Sat – Thu).</div>`;
  }
  return `
    <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
      ${available.map(s => `
        <button type="button" data-slot="${s.label}" data-slot-iso="${s.start_at}" data-slot-target="${target}" aria-pressed="${selectedIso === s.start_at}" class="${btnClass} py-2 px-3 rounded-xl text-xs font-semibold border transition ${selectedIso === s.start_at ? "bg-[#0B2C52] text-white border-[#0B2C52]" : "bg-white text-slate-700 border-slate-200 hover:border-[#1D63B8]"}">
          ${s.label}
        </button>
      `).join("")}
    </div>
  `;
}

function renderPatientPortal() {
  if (!state.user || state.user.role !== "patient") {
    return renderLoadingState("Loading patient portal...");
  }
  const u = state.user;
  const unreadCount = state.notifications.filter(n => n.unread).length;
  const upcoming = state.appointments.filter(a => a.status === "upcoming");
  const completed = state.appointments.filter(a => a.status === "completed");
  const cancelled = state.appointments.filter(a => a.status === "cancelled");

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: "layout-dashboard" },
    { id: "profile", label: "My Profile", icon: "user" },
    { id: "doctors", label: "Doctors", icon: "stethoscope" },
    { id: "appointments", label: "My Appointments", icon: "calendar" },
    { id: "records", label: "Medical Records", icon: "file-text" },
    { id: "notifications", label: "Notifications", icon: "bell", badge: unreadCount },
    { id: "settings", label: "Settings", icon: "settings" }
  ];

  let contentHtml = "";

  if (state.loading.portal) {
    contentHtml = renderLoadingState("Syncing your appointments and records...");
  } else if (state.errors.portal) {
    contentHtml = renderErrorBanner(state.errors.portal, "data-retry-portal");
  } else if (state.patientTab === "dashboard") {
    const dashNext = state.patientDashboard?.next_appointment ? mapPatientAppointment(state.patientDashboard.next_appointment) : null;
    const nextAppt = dashNext || upcoming.find(a => new Date(a.startAt).getTime() >= Date.now()) || upcoming[0];
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Welcome back, ${escapeHtml(u.name.split(" ")[0])}</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Here is an overview of your upcoming care and recent activity.</p>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <!-- Next Appointment Card -->
          <div class="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 flex flex-col justify-between">
            <div>
              <span class="text-xs font-bold uppercase tracking-wider text-[#1D63B8]">Next Appointment</span>
              ${nextAppt ? `
                <h2 class="text-xl font-bold text-[#0B2C52] mt-2">${nextAppt.doctorName}</h2>
                <p class="text-xs text-slate-500">${nextAppt.specialty} · ${nextAppt.room}</p>
                <div class="mt-4 inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-xs font-semibold">
                  <i data-lucide="calendar" class="w-4 h-4 text-[#1D63B8]"></i>
                  ${nextAppt.date} · ${nextAppt.slot}
                </div>
              ` : `
                <h2 class="text-lg font-bold text-slate-800 mt-2">No upcoming appointments</h2>
                <p class="text-xs text-slate-500 mt-1">Book a consultation with one of our specialists.</p>
              `}
            </div>
            <div class="flex flex-wrap gap-2.5 mt-5 pt-4 border-t border-slate-100">
              ${nextAppt ? `
                <button type="button" data-reschedule-id="${nextAppt.id}" class="pt-reschedule-btn px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition">Reschedule</button>
                <button type="button" data-cancel-id="${nextAppt.id}" class="pt-cancel-btn px-4 py-2 rounded-xl border border-rose-200 text-xs font-semibold text-rose-600 hover:bg-rose-50 transition">Cancel</button>
              ` : `
                <button type="button" data-pt-tab="doctors" class="pt-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold">Book Appointment</button>
              `}
            </div>
          </div>

          <!-- Before you arrive -->
          <div class="lg:col-span-5 bg-[#EAF2FC] rounded-2xl border border-blue-100 p-6 space-y-3">
            <h3 class="font-bold text-[#0B2C52] text-base">Before you arrive</h3>
            <ul class="space-y-2.5 text-xs text-slate-700">
              <li class="flex items-start gap-2"><i data-lucide="clock" class="w-4 h-4 text-[#1D63B8] shrink-0 mt-0.5"></i> Please arrive 15 minutes early.</li>
              <li class="flex items-start gap-2"><i data-lucide="id-card" class="w-4 h-4 text-[#1D63B8] shrink-0 mt-0.5"></i> Bring your National ID and any recent lab results.</li>
              <li class="flex items-start gap-2"><i data-lucide="map-pin" class="w-4 h-4 text-[#1D63B8] shrink-0 mt-0.5"></i> Check your clinic floor at the main reception desk.</li>
            </ul>
          </div>
        </div>

        <!-- Action Buttons Row -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <button type="button" data-pt-tab="doctors" class="pt-tab-btn py-3 px-4 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
            Book Appointment
          </button>
          <button type="button" data-pt-tab="appointments" class="pt-tab-btn py-3 px-4 rounded-xl bg-white border border-slate-200 text-[#0B2C52] font-semibold text-sm hover:bg-slate-50 transition">
            Manage Visits
          </button>
          <button type="button" data-pt-tab="records" class="pt-tab-btn py-3 px-4 rounded-xl bg-white border border-slate-200 text-[#0B2C52] font-semibold text-sm hover:bg-slate-50 transition">
            View My Records
          </button>
        </div>

        <!-- 3 KPI Cards -->
        <div class="grid grid-cols-3 gap-4">
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-2xl font-extrabold text-[#0B2C52]">${upcoming.length}</div>
            <div class="text-xs text-slate-500 mt-0.5">Upcoming</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-2xl font-extrabold text-emerald-700">${completed.length}</div>
            <div class="text-xs text-slate-500 mt-0.5">Completed</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-2xl font-extrabold text-slate-500">${cancelled.length}</div>
            <div class="text-xs text-slate-500 mt-0.5">Cancelled</div>
          </div>
        </div>

        <!-- Recent Activity -->
        <div class="bg-white rounded-2xl border border-slate-200 p-5">
          <div class="flex items-center justify-between mb-4">
            <h3 class="font-bold text-[#0B2C52] text-base">Recent Activity</h3>
            <button type="button" data-pt-tab="notifications" class="pt-tab-btn text-xs font-semibold text-[#1D63B8] hover:underline">View all notifications</button>
          </div>
          <div class="divide-y divide-slate-100">
            ${state.notifications.slice(0, 3).map(n => `
              <div class="py-3 flex items-start justify-between gap-4">
                <div>
                  <div class="text-sm font-semibold text-slate-800">${n.title}</div>
                  <div class="text-xs text-slate-500">${n.body}</div>
                </div>
                <span class="text-[11px] text-slate-400 shrink-0">${n.time}</span>
              </div>
            `).join("")}
          </div>
        </div>
      </div>
    `;
  } else if (state.patientTab === "profile") {
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">My Profile</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">View and manage your personal and medical information.</p>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div class="flex items-center gap-4 pb-6 border-b border-slate-100">
            ${avatarHtml("patient", u.name, "w-20 h-20 text-xl")}
            <div>
              <h2 class="text-xl font-bold text-[#0B2C52]">${escapeHtml(u.name)}</h2>
              <p class="text-xs text-slate-500">Patient ID: ${u.patientId || "#ODH-2041"}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 text-sm">
            <div><div class="text-xs text-slate-400">Full Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.name)}</div></div>
            <div><div class="text-xs text-slate-400">Phone Number</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.phone || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Email Address</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.email || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Age</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.age || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Gender</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.gender || "—")}</div></div>
            <div><div class="text-xs text-slate-400">National ID</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.nationalId || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Governorate</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.governorate || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Blood Type</div><div class="font-semibold text-[#0B2C52] mt-0.5">${escapeHtml(u.bloodType || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Address</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.address || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Emergency Contact Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.emergencyContactName || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Emergency Contact Phone</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.emergencyContactPhone || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Allergies</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.allergies || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Chronic Conditions</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.chronicConditions || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Current Medications</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(u.currentMedications || "—")}</div></div>
          </div>
          <div class="flex justify-end pt-4 border-t border-slate-100">
            <button type="button" data-pt-tab="edit-profile" class="pt-tab-btn px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">
              Edit Profile
            </button>
          </div>
        </div>
      </div>
    `;
  } else if (state.patientTab === "edit-profile") {
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Edit Profile</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Keep your personal and medical details up to date.</p>
        </div>
        <form id="pt-edit-profile-form" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-5">
          <div class="flex">${photoEditorHtml("patient", u.name)}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input id="ep-name" type="text" required value="${escapeHtml(u.name)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Phone Number</label>
              <input id="ep-phone" type="tel" ${u.phone ? "required" : ""} maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(u.phone || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
              <input id="ep-email" type="email" ${u.email ? "required" : ""} placeholder="Enter your email address" value="${escapeHtml(u.email)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Date of Birth</label>
              <input id="ep-dob" type="date" max="${getTodayIso()}" value="${escapeHtml(u.dateOfBirth || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Gender</label>
              <select id="ep-gender" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                <option value="" ${!u.gender ? "selected" : ""}>Not set</option>
                <option value="Female" ${u.gender === "Female" ? "selected" : ""}>Female</option>
                <option value="Male" ${u.gender === "Male" ? "selected" : ""}>Male</option>
                <option value="Other" ${u.gender === "Other" ? "selected" : ""}>Other</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Governorate</label>
              <select id="ep-gov" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                ${!GOVERNORATES.includes(u.governorate) ? `<option value="${escapeHtml(u.governorate)}" selected>${escapeHtml(u.governorate || "Not set")}</option>` : ""}
                ${GOVERNORATES.map(g => `<option value="${g}" ${u.governorate === g ? "selected" : ""}>${g}</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Blood Type</label>
              <select id="ep-blood" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                <option value="" ${!u.bloodType ? "selected" : ""}>Not set</option>
                ${BLOOD_TYPES.map(bt => `<option value="${bt}" ${u.bloodType === bt ? "selected" : ""}>${bt}</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">National ID (14 digits)</label>
              <input id="ep-nid" type="text" ${u.nationalId ? "required" : ""} minlength="14" maxlength="14" inputmode="numeric" pattern="\\d{14}" placeholder="14-digit Egyptian National ID" value="${escapeHtml(u.nationalId || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div class="sm:col-span-2">
              <label class="block text-xs font-semibold text-slate-700 mb-1">Address</label>
              <input id="ep-address" type="text" placeholder="Street, city or neighborhood" value="${escapeHtml(u.address || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Emergency Contact Name</label>
              <input id="ep-ec-name" type="text" placeholder="Full name" value="${escapeHtml(u.emergencyContactName || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Emergency Contact Phone</label>
              <input id="ep-ec-phone" type="tel" maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(u.emergencyContactPhone || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Allergies</label>
              <input id="ep-allergies" type="text" placeholder="e.g. Penicillin, none" value="${escapeHtml(u.allergies || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Chronic Conditions</label>
              <input id="ep-chronic" type="text" placeholder="e.g. Diabetes, Hypertension" value="${escapeHtml(u.chronicConditions || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div class="sm:col-span-2">
              <label class="block text-xs font-semibold text-slate-700 mb-1">Current Medications</label>
              <input id="ep-meds" type="text" placeholder="List any current medications" value="${escapeHtml(u.currentMedications || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
            </div>
            <div class="sm:col-span-2">
              <label class="block text-xs font-semibold text-slate-700 mb-1">Current Password <span class="text-slate-400 font-normal">(only required if changing email)</span></label>
              ${passwordInputHtml({ id: "ep-current-pass", placeholder: "Leave blank unless updating email", cls: "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" })}
            </div>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-pt-tab="profile" class="pt-tab-btn px-5 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50">Cancel</button>
            <button type="submit" class="px-6 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Changes</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.patientTab === "doctors") {
    contentHtml = `
      <div class="space-y-5 fade-in">
        <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Find a Doctor</h1>
            <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Select a specialist to book your appointment.</p>
          </div>
          <div class="relative w-full sm:w-72">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
            <input id="doctor-search-input" type="text" value="${escapeHtml(state.searchQuery)}" placeholder="Search doctor..." class="w-full pl-10 pr-4 py-2 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
          </div>
        </div>
        <div class="flex flex-wrap gap-2" id="doctor-pills-bar">
          <button type="button" data-filter-spec="all" class="doc-filter-pill px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${state.selectedSpecialty === "all" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">All</button>
          ${SPECIALTIES.map(s => `
            <button type="button" data-filter-spec="${s.id}" class="doc-filter-pill px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${state.selectedSpecialty === s.id ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${s.name}</button>
          `).join("")}
        </div>
        <div id="doctors-grid-container">${renderDoctorsGridHtml(true)}</div>
      </div>
    `;
  } else if (state.patientTab === "book-step") {
    const doc = DOCTORS.find(d => d.id === state.selectedDoctorId) || DOCTORS[0];
    if (!doc) {
      contentHtml = renderErrorBanner("No doctors available to book right now.");
    } else {
      contentHtml = `
      <div class="space-y-6 fade-in">
        <button type="button" data-pt-tab="doctors" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Doctors
        </button>
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Book Appointment</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Choose your preferred date and time slot with ${doc.name}.</p>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div class="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 space-y-5">
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Select Date</label>
              <input id="pt-book-date" type="date" value="${state.selectedDate}" min="${getTodayIso()}" max="${getBookingMaxDateIso()}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-2">Available Time Slots</label>
              ${!doc.isAccepting ? `<div class="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800">This doctor is currently not accepting new appointments.</div>` : renderSlotPickerHtml(state.availableSlots, state.selectedSlotIso, "slot-btn", "booking")}
            </div>
            ${visitTypePicker("pt-book-type", state.bookingVisitType)}
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Visit Notes (Optional)</label>
              <textarea id="pt-book-notes" rows="2" placeholder="Describe any symptoms or reason for visit..." class="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm">${escapeHtml(state.bookingNotes)}</textarea>
            </div>
          </div>
          <div class="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-6 flex flex-col justify-between space-y-5">
            <div class="space-y-3">
              <span class="inline-block px-2.5 py-0.5 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-[11px] font-semibold">${doc.specialty}</span>
              <h3 class="text-lg font-bold text-[#0B2C52]">${doc.name}</h3>
              <p class="text-xs text-slate-500">${doc.room}</p>
              <div class="border-t border-slate-100 pt-3 flex justify-between text-sm">
                <span class="text-slate-500">Consultation Fee</span>
                <span class="font-bold text-[#0B2C52]">${doc.fee} EGP</span>
              </div>
            </div>
            <button id="pt-review-booking-btn" type="button" ${state.loading.slots || !state.selectedSlotIso || !doc.isAccepting ? "disabled" : ""} class="w-full py-3 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] disabled:opacity-50 disabled:cursor-not-allowed">
              Review Appointment
            </button>
          </div>
        </div>
      </div>
    `;
    }
  } else if (state.patientTab === "review-booking") {
    const doc = DOCTORS.find(d => d.id === state.selectedDoctorId) || DOCTORS[0];
    contentHtml = doc ? `
      <div class="space-y-6 fade-in max-w-2xl">
        <button type="button" data-pt-tab="book-step" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Edit Date &amp; Time
        </button>
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Review Appointment</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Please verify your booking details before confirming.</p>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4 text-sm">
          <div class="flex justify-between"><span class="text-slate-500">Doctor</span><span class="font-bold text-[#0B2C52]">${doc.name}</span></div>
          <div class="flex justify-between"><span class="text-slate-500">Specialty</span><span class="font-semibold text-slate-800">${doc.specialty}</span></div>
          <div class="flex justify-between"><span class="text-slate-500">Visit Type</span><span class="font-semibold text-slate-800">${VISIT_TYPES[state.bookingVisitType]}</span></div>
          <div class="flex justify-between"><span class="text-slate-500">Date &amp; Time</span><span class="font-semibold text-slate-800">${state.selectedDate} · ${state.selectedSlot}</span></div>
          <div class="flex justify-between"><span class="text-slate-500">Location</span><span class="font-semibold text-slate-800">${doc.room}</span></div>
          <div class="flex justify-between border-t border-slate-100 pt-3"><span class="text-slate-500">Consultation Fee</span><span class="font-extrabold text-[#0B2C52]">${doc.fee} EGP</span></div>
          ${state.bookingNotes ? `<div class="bg-[#EAF2FC]/60 rounded-xl p-3 text-xs text-slate-700"><strong>Notes:</strong> ${escapeHtml(state.bookingNotes)}</div>` : ""}
          <div class="flex gap-3 pt-2">
            <button type="button" data-pt-tab="book-step" class="pt-tab-btn flex-1 py-2.5 rounded-xl border border-slate-200 font-semibold text-slate-700">Back</button>
            <button id="pt-confirm-final-btn" type="button" class="flex-1 py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold hover:bg-[#103D70]">Confirm Booking</button>
          </div>
        </div>
      </div>
    ` : renderErrorBanner("Doctor not selected.");
  } else if (state.patientTab === "appointments") {
    const list = state.appointments.filter(a => a.status === state.apptFilter);
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">My Appointments</h1>
            <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Track upcoming, completed, and cancelled visits.</p>
          </div>
          <button type="button" data-pt-tab="doctors" class="pt-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">+ Book Appointment</button>
        </div>

        <div class="flex gap-2 border-b border-slate-200 pb-3">
          ${["upcoming", "completed", "cancelled"].map(f => `
            <button type="button" data-appt-filter="${f}" class="appt-filter-tab px-4 py-1.5 rounded-full text-xs font-semibold capitalize transition ${state.apptFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"}">
              ${f} (${state.appointments.filter(a => a.status === f).length})
            </button>
          `).join("")}
        </div>

        ${list.length === 0 ? `
          <div class="bg-white rounded-2xl border border-slate-200 p-10 text-center">
            <i data-lucide="calendar" class="w-10 h-10 text-slate-300 mx-auto mb-3"></i>
            <h3 class="font-bold text-slate-800">No ${state.apptFilter} appointments</h3>
            <p class="text-xs text-slate-500 mt-1 mb-4">You have no ${state.apptFilter} visits at the moment.</p>
            <button type="button" data-pt-tab="doctors" class="pt-tab-btn px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold">Book Appointment</button>
          </div>
        ` : `
          <div class="space-y-3.5">
            ${list.map(a => `
              <div class="bg-white rounded-2xl border border-slate-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <span class="inline-block px-2.5 py-0.5 rounded-full text-[11px] font-semibold mb-1.5 ${a.status === "upcoming" ? "bg-[#EAF2FC] text-[#1D63B8]" : a.status === "completed" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"} capitalize">${a.status}</span>
                  <h3 class="font-bold text-[#0B2C52] text-base">${a.doctorName}</h3>
                  <p class="text-xs text-slate-500">${a.specialty} · ${a.date} at ${a.slot}</p>
                </div>
                <div class="flex flex-wrap gap-2">
                  <button type="button" data-view-appt="${a.id}" class="pt-view-appt-btn px-3.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50">View Details</button>
                  ${a.status === "upcoming" ? `
                    <button type="button" data-reschedule-id="${a.id}" class="pt-reschedule-btn px-3.5 py-1.5 rounded-lg border border-blue-200 text-xs font-semibold text-[#1D63B8] hover:bg-blue-50">Reschedule</button>
                    <button type="button" data-cancel-id="${a.id}" class="pt-cancel-btn px-3.5 py-1.5 rounded-lg border border-rose-200 text-xs font-semibold text-rose-600 hover:bg-rose-50">Cancel</button>
                  ` : ""}
                </div>
              </div>
            `).join("")}
          </div>
        `}
      </div>
    `;
  } else if (state.patientTab === "reschedule") {
    const appt = state.appointments.find(a => a.id === state.rescheduleApptId) || upcoming[0];
    const doc = DOCTORS.find(d => d.id === appt?.doctorId) || DOCTORS[0];
    contentHtml = `
      <div class="space-y-6 fade-in max-w-2xl">
        <button type="button" data-pt-tab="appointments" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Appointments
        </button>
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Reschedule Appointment</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Select a new date and time for ${appt?.doctorName || doc?.name || "your visit"}.</p>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">New Date</label>
            <input id="resched-date" type="date" value="${state.selectedDate || appt?.date || getTodayIso()}" min="${getTodayIso()}" max="${getBookingMaxDateIso()}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-2">New Time Slot</label>
            ${renderSlotPickerHtml(state.rescheduleSlots, state.selectedSlotIso, "slot-btn", "reschedule")}
          </div>
          <button id="confirm-resched-btn" type="button" ${state.loading.slots || !state.selectedSlotIso ? "disabled" : ""} class="w-full py-3 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] disabled:opacity-50 disabled:cursor-not-allowed">
            Confirm Reschedule
          </button>
        </div>
      </div>
    `;
  } else if (state.patientTab === "appointment-details") {
    const appt = state.appointments.find(a => a.id === state.selectedApptId) || state.appointments[0];
    contentHtml = `
      <div class="space-y-6 fade-in max-w-2xl">
        <button type="button" data-pt-tab="appointments" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Appointments
        </button>
        <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Appointment Details</h1>
        ${state.loading.detail ? renderLoadingState("Loading appointment details...") : appt ? `
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4 text-sm">
            <div class="flex items-center justify-between border-b border-slate-100 pb-4">
              <div>
                <div class="font-bold text-lg text-[#0B2C52]">${escapeHtml(appt.doctorName)}</div>
                <div class="text-xs text-slate-500">${escapeHtml(appt.specialty)} · ${escapeHtml(appt.code)}</div>
              </div>
              <span class="px-3 py-1 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-xs font-semibold capitalize">${escapeHtml(appt.backendStatus || appt.status)}</span>
            </div>
            <div class="grid grid-cols-2 gap-4">
              <div><div class="text-xs text-slate-400">Date</div><div class="font-semibold">${escapeHtml(appt.date)}</div></div>
              <div><div class="text-xs text-slate-400">Time</div><div class="font-semibold">${escapeHtml(appt.slot)}</div></div>
              <div><div class="text-xs text-slate-400">Clinic</div><div class="font-semibold">${escapeHtml(appt.room)}</div></div>
              <div><div class="text-xs text-slate-400">Visit Type</div><div class="font-semibold">${appt.type}</div></div>
              <div><div class="text-xs text-slate-400">Fee &amp; Payment</div><div class="font-semibold">${appt.fee} EGP · ${capitalize(appt.paymentStatus)}</div></div>
            </div>
            ${appt.notes ? `<div class="bg-[#EAF2FC]/60 rounded-xl p-3.5 text-xs text-slate-700"><strong>Notes:</strong> ${escapeHtml(appt.notes)}</div>` : ""}
            ${appt.status === "upcoming" ? `
              <div class="flex flex-wrap gap-2.5 pt-2 border-t border-slate-100">
                <button type="button" data-reschedule-id="${appt.id}" class="pt-reschedule-btn px-4 py-2 rounded-xl border border-blue-200 text-xs font-semibold text-[#1D63B8] hover:bg-blue-50">Reschedule</button>
                <button type="button" data-cancel-id="${appt.id}" class="pt-cancel-btn px-4 py-2 rounded-xl border border-rose-200 text-xs font-semibold text-rose-600 hover:bg-rose-50">Cancel</button>
              </div>
            ` : ""}
          </div>
        ` : renderErrorBanner(state.errors.detail || "Appointment not found.")}
      </div>
    `;
  } else if (state.patientTab === "records") {
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Medical Records</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Access your past visit diagnoses, prescriptions, and clinical notes.</p>
        </div>
        <div class="space-y-3.5">
          ${state.records.length === 0 ? `
            <div class="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              No completed visit records yet.
            </div>
          ` : state.records.map(r => `
            <div class="bg-white rounded-2xl border border-slate-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <span class="inline-block px-2.5 py-0.5 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-[11px] font-semibold mb-1.5">${r.specialty}</span>
                <h3 class="font-bold text-[#0B2C52] text-base">${r.diagnosis}</h3>
                <p class="text-xs text-slate-500">${r.doctorName} · ${r.date}</p>
              </div>
              <button type="button" data-record-id="${r.id}" class="pt-view-record-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">
                View Visit Report
              </button>
            </div>
          `).join("")}
        </div>
      </div>
    `;
  } else if (state.patientTab === "visit-report") {
    const rec = state.records.find(r => r.id === state.selectedRecordId) || state.records[0];
    contentHtml = rec ? `
      <div class="space-y-6 fade-in max-w-3xl">
        <button type="button" data-pt-tab="records" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Medical Records
        </button>
        <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Visit Report</h1>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-5 text-sm">
          <div class="flex justify-between items-start border-b border-slate-100 pb-4">
            <div>
              <div class="font-bold text-lg text-[#0B2C52]">${rec.doctorName}</div>
              <div class="text-xs text-slate-500">${rec.specialty} · ${rec.date}</div>
            </div>
            <span class="px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold">Finalized</span>
          </div>
          <div>
            <div class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1">Diagnosis</div>
            <div class="font-semibold text-slate-900">${rec.diagnosis}</div>
          </div>
          <div>
            <div class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">Prescribed Medications</div>
            <ul class="space-y-1.5">
              ${rec.medications.length ? rec.medications.map(m => `<li class="flex items-center gap-2 text-slate-700"><i data-lucide="pill" class="w-4 h-4 text-[#1D63B8]"></i> ${m}</li>`).join("") : `<li class="text-slate-500 text-xs">No medications prescribed.</li>`}
            </ul>
          </div>
          <div>
            <div class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1">Doctor's Notes</div>
            <p class="text-slate-600 leading-relaxed">${rec.notes}</p>
          </div>
          <div class="bg-[#EAF2FC] rounded-xl p-4 text-xs text-[#0B2C52]">
            <strong>Follow-Up:</strong> ${rec.followUp}
          </div>
        </div>
      </div>
    ` : renderErrorBanner("Visit report not found.");
  } else if (state.patientTab === "notifications") {
    const list = state.notifFilter === "unread" ? state.notifications.filter(n => n.unread) : state.notifications;
    contentHtml = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Notifications</h1>
            <p class="text-sm text-slate-500 mt-0.5">Stay updated on your appointments and medical reports.</p>
          </div>
          <button id="mark-all-read-btn" type="button" class="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">
            Mark all as read
          </button>
        </div>
        <div class="flex gap-2">
          <button type="button" data-notif-filter="all" class="notif-filter-btn px-4 py-1.5 rounded-xl text-xs font-semibold ${state.notifFilter === "all" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">All</button>
          <button type="button" data-notif-filter="unread" class="notif-filter-btn px-4 py-1.5 rounded-xl text-xs font-semibold ${state.notifFilter === "unread" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">Unread (${unreadCount})</button>
        </div>
        <div class="space-y-2.5">
          ${list.length === 0 ? `
            <div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No unread notifications.</div>
          ` : list.map(n => `
            <button type="button" data-read-notif="${n.id}" class="read-notif-btn w-full text-left p-4 rounded-2xl border transition flex items-start justify-between gap-4 ${n.unread ? "bg-[#EAF2FC] border-blue-200" : "bg-white border-slate-200"}">
              <div class="flex items-start gap-3">
                <span class="w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${n.unread ? "bg-[#1D63B8]" : "bg-slate-300"}"></span>
                <div>
                  <div class="text-sm font-bold text-slate-900">${n.title}</div>
                  <div class="text-xs text-slate-600 mt-0.5">${n.body}</div>
                </div>
              </div>
              <span class="text-[11px] text-slate-400 whitespace-nowrap">${n.time}</span>
            </button>
          `).join("")}
        </div>
      </div>
    `;
  } else if (state.patientTab === "settings") {
    contentHtml = `
      <div class="space-y-6 fade-in">
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">Settings</h1>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">Manage your notification preferences and account security.</p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <h3 class="font-bold text-[#0B2C52]">Notification Preferences</h3>
            <label class="flex items-center justify-between text-sm cursor-pointer">
              <span class="text-slate-700">SMS Reminders</span>
              <input type="checkbox" data-setting="smsReminders" class="setting-toggle w-4 h-4 accent-[#0B2C52]" ${state.settings.smsReminders ? "checked" : ""} />
            </label>
            <label class="flex items-center justify-between text-sm cursor-pointer">
              <span class="text-slate-700">Email Updates</span>
              <input type="checkbox" data-setting="emailUpdates" class="setting-toggle w-4 h-4 accent-[#0B2C52]" ${state.settings.emailUpdates ? "checked" : ""} />
            </label>
            <label class="flex items-center justify-between text-sm cursor-pointer">
              <span class="text-slate-700">Appointment Alerts</span>
              <input type="checkbox" data-setting="apptAlerts" class="setting-toggle w-4 h-4 accent-[#0B2C52]" ${state.settings.apptAlerts ? "checked" : ""} />
            </label>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <h3 class="font-bold text-[#0B2C52]">Account &amp; Security</h3>
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">Preferred Language</label>
              ${langSelectHtml()}
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-600 mb-1">Portal Theme</label>
              ${themeSelectHtml()}
            </div>
            <button type="button" data-pt-tab="change-password" class="pt-tab-btn w-full py-2.5 rounded-xl border border-slate-200 text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">
              ${state.user?.hasPassword === false ? "Set Password" : "Change Password"}
            </button>
          </div>
        </div>
        <div class="flex justify-end">
          <button id="save-settings-btn" type="button" class="px-6 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Settings</button>
        </div>
      </div>
    `;
  } else if (state.patientTab === "change-password") {
    const hasPw = state.user?.hasPassword !== false;
    contentHtml = `
      <div class="space-y-6 fade-in max-w-xl">
        <button type="button" data-pt-tab="settings" class="pt-tab-btn inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0B2C52]">
          <i data-lucide="arrow-left" class="w-4 h-4"></i> Back to Settings
        </button>
        <div>
          <h1 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">${hasPw ? "Change Password" : "Set Password"}</h1>
          ${!hasPw ? `<p class="text-xs sm:text-sm text-slate-500 mt-1">Create a password for your account so you can also sign in with email and password.</p>` : ""}
        </div>
        <form id="pt-change-pass-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          ${hasPw ? `
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1">Current Password</label>
              ${passwordInputHtml({ id: "pt-current-pass", attrs: "required", placeholder: "••••••••" })}
            </div>
          ` : ""}
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">New Password</label>
            ${passwordInputHtml({ id: "pt-new-pass", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1">Confirm New Password</label>
            ${passwordInputHtml({ id: "pt-confirm-pass", attrs: 'required minlength="8"', placeholder: "Repeat new password" })}
          </div>
          <button type="submit" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">${hasPw ? "Update Password" : "Save Password"}</button>
        </form>
      </div>
    `;
  }

  const ptActive = (id) => state.patientTab === id ||
    (id === "profile" && state.patientTab === "edit-profile") ||
    (id === "doctors" && (state.patientTab === "book-step" || state.patientTab === "review-booking")) ||
    (id === "appointments" && (state.patientTab === "reschedule" || state.patientTab === "appointment-details")) ||
    (id === "records" && state.patientTab === "visit-report") ||
    (id === "settings" && state.patientTab === "change-password");

  return portalShell({
    role: "patient", roleLabel: "Patient Portal", name: u.name, subtitle: `Patient · ${u.patientId || "#ODH-2041"}`,
    items: navItems, tabAttr: "data-pt-tab", tabClass: "pt-tab-btn", isActive: ptActive,
    logoutId: "pt-logout-btn", body: contentHtml
  });
}

function bindPatientEvents() {
  // Patient sidebar & tab navigation
  document.querySelectorAll(".pt-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => goPatientTab(btn.dataset.ptTab));
  });

  // Patient Portal Booking Flow
  document.getElementById("pt-book-date")?.addEventListener("change", (e) => {
    state.selectedDate = e.target.value;
    loadDoctorSlots(state.selectedDoctorId, state.selectedDate, "booking");
  });
  document.getElementById("pt-book-type")?.addEventListener("change", e => {
    state.bookingVisitType = e.target.value;
  });
  document.getElementById("pt-book-notes")?.addEventListener("input", (e) => {
    state.bookingNotes = e.target.value;
  });
  document.getElementById("pt-review-booking-btn")?.addEventListener("click", () => {
    goPatientTab("review-booking");
  });
  document.getElementById("pt-confirm-final-btn")?.addEventListener("click", async (e) => {
    const ok = await bookCurrentDoctor(e.currentTarget);
    if (ok) goPatientTab("appointments", { apptFilter: "upcoming" });
  });

  // Patient Appointments Tabs & Actions
  document.querySelectorAll(".appt-filter-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      state.apptFilter = btn.dataset.apptFilter;
      renderApp();
    });
  });
  document.querySelectorAll(".pt-view-appt-btn").forEach(btn => {
    btn.addEventListener("click", () => goPatientTab("appointment-details", { apptId: btn.dataset.viewAppt }));
  });
  document.querySelectorAll(".pt-reschedule-btn").forEach(btn => {
    btn.addEventListener("click", () => goPatientTab("reschedule", { rescheduleApptId: btn.dataset.rescheduleId }));
  });
  document.querySelectorAll(".pt-cancel-btn").forEach(btn => {
    btn.addEventListener("click", () => confirmCancelAppointment(state.appointments.find(a => a.id === btn.dataset.cancelId)));
  });
  document.getElementById("resched-date")?.addEventListener("change", (e) => {
    state.selectedDate = e.target.value;
    const appt = state.appointments.find(a => a.id === state.rescheduleApptId);
    if (appt) loadDoctorSlots(appt.doctorId, state.selectedDate, "reschedule");
  });
  document.getElementById("confirm-resched-btn")?.addEventListener("click", async (e) => {
    const appt = state.appointments.find(a => a.id === state.rescheduleApptId);
    if (state.loading.slots || !appt?.rawId || !state.selectedSlotIso) {
      showToast("Please select an available time slot.", "error");
      return;
    }
    const btn = e.currentTarget;
    setButtonLoading(btn, true, "Rescheduling...");
    try {
      const updated = await apiRequest(`/api/appointments/${appt.rawId}/reschedule/`, {
        method: "POST",
        body: { start_at: state.selectedSlotIso, reason: "Rescheduled by patient" },
      });
      state.selectedSlot = "";
      state.selectedSlotIso = "";
      await loadPortalDataForRole("patient");
      goPatientTab("appointments", { apptFilter: "upcoming" });
      showVisitConfirmation(mapPatientAppointment(updated), appt);
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(btn, false);
    }
  });

  // Medical Records
  document.querySelectorAll(".pt-view-record-btn").forEach(btn => {
    btn.addEventListener("click", () => goPatientTab("visit-report", { recordId: btn.dataset.recordId }));
  });

  // Notifications
  document.querySelectorAll(".notif-filter-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      state.notifFilter = btn.dataset.notifFilter;
      renderApp();
    });
  });
  document.getElementById("mark-all-read-btn")?.addEventListener("click", async () => {
    try {
      await apiRequest("/api/notifications/read-all/", { method: "POST" });
      state.notifications.forEach(n => { n.unread = false; });
      showToast("All notifications marked as read", "info");
      renderApp();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll(".read-notif-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      const n = state.notifications.find(x => x.id === btn.dataset.readNotif);
      if (n?.unread) {
        try {
          await apiRequest(`/api/notifications/${n.rawId}/read/`, { method: "POST" });
          n.unread = false;
          renderApp();
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });
  });

  // Edit Profile
  document.getElementById("pt-edit-profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const nameCheck = validateFullName(document.getElementById("ep-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const newEmail = document.getElementById("ep-email").value.trim();
    const emailChanged = newEmail.toLowerCase() !== (state.user.email || "").toLowerCase();
    if (emailChanged) {
      const emailErr = validateEmail(newEmail);
      if (emailErr) { showToast(emailErr, "error"); return; }
    }
    const phoneCheck = validateEgyptianPhone(document.getElementById("ep-phone").value, { required: Boolean(state.user.phone) });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const currentPassword = document.getElementById("ep-current-pass")?.value || "";
    if (emailChanged && state.user?.hasPassword === false) {
      showToast("Set a password in Settings before changing your email address.", "error");
      return;
    }
    if (emailChanged && !currentPassword) {
      showToast("Enter your current password to change your email.", "error");
      return;
    }
    const nidCheck = validateNationalId(document.getElementById("ep-nid").value, { required: Boolean(state.user.nationalId) });
    if (nidCheck.error) { showToast(nidCheck.error, "error"); return; }
    const ecPhoneCheck = validateEgyptianPhone(document.getElementById("ep-ec-phone")?.value || "", { required: false });
    if (ecPhoneCheck.error) { showToast(ecPhoneCheck.error, "error"); return; }
    const payload = {
      ...photoChanges(e.target),
      full_name: nameCheck.value,
      phone_number: phoneCheck.value,
      national_id: nidCheck.value,
      patient_profile: {
        date_of_birth: document.getElementById("ep-dob").value || null,
        gender: document.getElementById("ep-gender").value.toLowerCase(),
        governorate: document.getElementById("ep-gov").value,
        blood_type: document.getElementById("ep-blood").value,
        address: document.getElementById("ep-address")?.value.trim() || "",
        emergency_contact_name: document.getElementById("ep-ec-name")?.value.trim() || "",
        emergency_contact_phone: ecPhoneCheck.value,
        allergies: document.getElementById("ep-allergies")?.value.trim() || "",
        chronic_conditions: document.getElementById("ep-chronic")?.value.trim() || "",
        current_medications: document.getElementById("ep-meds")?.value.trim() || "",
      },
    };
    if (emailChanged) {
      payload.email = newEmail;
      payload.current_password = currentPassword;
    }
    setButtonLoading(submitBtn, true, "Saving...");
    try {
      const updated = await apiRequest("/api/accounts/me/", { method: "PATCH", body: payload });
      applyUserProfile(updated);
      showToast("Changes saved!");
      goPatientTab("profile");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });

  // Settings & Change Password
  document.getElementById("save-settings-btn")?.addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    const toggles = Array.from(document.querySelectorAll(".setting-toggle"));
    const preferences = Object.fromEntries(toggles.map(chk => [chk.dataset.setting, chk.checked]));
    setButtonLoading(btn, true, "Saving...");
    try {
      await apiRequest("/api/accounts/me/", { method: "PATCH", body: { preferences } });
      Object.assign(state.settings, preferences);
      showToast("Settings saved!");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(btn, false);
    }
  });
  document.getElementById("pt-change-pass-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const hasPw = state.user?.hasPassword !== false;
    const cp = document.getElementById("pt-current-pass")?.value || "";
    const p1 = document.getElementById("pt-new-pass").value;
    const p2 = document.getElementById("pt-confirm-pass").value;
    const pwErr = validateStrongPassword(p1);
    if (pwErr) { showToast(pwErr, "error"); return; }
    if (p1 !== p2) {
      showToast("Passwords do not match", "error");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Updating...");
    try {
      const payload = { new_password: p1, confirm_password: p2 };
      if (hasPw) payload.current_password = cp;
      await apiRequest("/api/accounts/change-password/", {
        method: "POST",
        body: payload,
      });
      if (state.user) state.user.hasPassword = true;
      showToast(hasPw ? "Password updated successfully!" : "Password set successfully!");
      goPatientTab("settings");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });

}

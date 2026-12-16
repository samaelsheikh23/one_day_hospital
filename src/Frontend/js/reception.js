// =========================================================================
// RECEPTIONIST PORTAL (Dashboard, Book Appointment, Appointments, Patients, Doctors Schedule, Payments, Notifications, Profile)
// =========================================================================
function renderReceptionistPortal() {
  if (!state.user || state.user.role !== "receptionist") {
    return renderLoadingState("Loading reception portal...");
  }
  const rec = state.recProfile;
  const unreadCount = state.recNotifications.filter(n => n.unread).length;
  const appts = state.doctorAppointments;
  const upcomingCount = appts.filter(a => a.status === "upcoming").length;
  const completedCount = appts.filter(a => a.status === "completed").length;
  const cancelledCount = appts.filter(a => a.status === "cancelled").length;
  const pendingPayCount = state.adminPayments.filter(p => p.status === "Pending").length;

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: "layout-dashboard" },
    { id: "book", label: "Book Appointment", icon: "calendar-plus" },
    { id: "appointments", label: "Appointments", icon: "clipboard-list" },
    { id: "patients", label: "Patients", icon: "users" },
    { id: "doctors", label: "Doctors Schedule", icon: "stethoscope" },
    { id: "payments", label: "Payments", icon: "credit-card" },
    { id: "notifications", label: "Notifications", icon: "bell", badge: unreadCount },
    { id: "profile", label: "My Profile", icon: "user-round" },
    { id: "settings", label: "Settings", icon: "settings" }
  ];

  const isTabActive = (id) => {
    if (id === "appointments" && state.recTab === "appointment-details") return true;
    if (id === "patients" && state.recTab === "add-patient") return true;
    if (id === "profile" && state.recTab === "edit-profile") return true;
    if (id === "settings" && state.recTab === "change-password") return true;
    return state.recTab === id;
  };

  const statusBadge = (st) => {
    const s = st.toLowerCase();
    if (s === "upcoming") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 text-[#1D63B8]">Upcoming</span>`;
    if (["completed", "paid", "active"].includes(s)) return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700">${st}</span>`;
    if (s === "pending") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700">Pending</span>`;
    return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700">${st}</span>`;
  };

  let mainBody = "";

  if (state.loading.portal) {
    mainBody = renderLoadingState("Loading front desk queue and patients...");
  } else if (state.errors.portal) {
    mainBody = renderErrorBanner(state.errors.portal, "data-retry-portal");
  } else if (state.recTab === "dashboard") {
    const todayQueue = appts.filter(a => a.date === getTodayIso());
    mainBody = `
      <div class="space-y-6 fade-in">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Reception Desk Overview</h1>
            <p class="text-sm text-slate-500 mt-0.5">${rec.desk} · Shift ${rec.shift}</p>
          </div>
          <div class="flex gap-2.5">
            <button type="button" data-rec-tab="book" class="rec-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">+ Book Appointment</button>
            <button type="button" data-rec-tab="add-patient" class="rec-tab-btn px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">+ Register Patient</button>
          </div>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          <div class="bg-white rounded-2xl border border-slate-200 p-4"><div class="text-[11px] text-slate-500">Today's Total</div><div class="text-xl font-bold text-slate-900 mt-1">${todayQueue.length}</div></div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4"><div class="text-[11px] text-slate-500">Upcoming</div><div class="text-xl font-bold text-[#1D63B8] mt-1">${upcomingCount}</div></div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4"><div class="text-[11px] text-slate-500">Completed</div><div class="text-xl font-bold text-emerald-600 mt-1">${completedCount}</div></div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4"><div class="text-[11px] text-slate-500">Cancelled</div><div class="text-xl font-bold text-rose-600 mt-1">${cancelledCount}</div></div>
          <div class="bg-[#EAF2FC] rounded-2xl border border-blue-100 p-4"><div class="text-[11px] text-[#0B2C52]">Pending Pay</div><div class="text-xl font-bold text-[#0B2C52] mt-1">${pendingPayCount}</div></div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 sm:p-6">
            <div class="flex items-center justify-between mb-4">
              <h3 class="text-base font-bold text-slate-900">Today's Appointments</h3>
              <button type="button" data-rec-tab="appointments" class="rec-tab-btn text-xs font-semibold text-[#1D63B8] hover:underline">View all</button>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-sm">
                <thead>
                  <tr class="border-b border-slate-100 text-[11px] font-semibold text-slate-400 uppercase">
                    <th class="pb-3 pr-3">Patient</th>
                    <th class="pb-3 pr-3">Time</th>
                    <th class="pb-3 pr-3">Status</th>
                    <th class="pb-3 text-right">Quick Action</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  ${todayQueue.map(a => `
                    <tr class="hover:bg-slate-50/70">
                      <td class="py-3 pr-3">
                        <div class="font-semibold text-slate-900">${a.patientName}</div>
                        <div class="text-xs text-slate-500">${a.patientId} · ${a.type}</div>
                      </td>
                      <td class="py-3 pr-3 text-xs font-medium text-slate-700">${a.time}</td>
                      <td class="py-3 pr-3">${statusBadge(a.status)}</td>
                      <td class="py-3 text-right space-x-1.5">
                        <button type="button" data-rec-view-appt="${a.id}" class="px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50">Details</button>
                      </td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="space-y-4">
            <div class="bg-[#EAF2FC] rounded-2xl border border-blue-100 p-5 space-y-3">
              <h3 class="text-sm font-bold text-[#0B2C52]">Front Desk Quick Actions</h3>
              <button type="button" data-rec-tab="book" class="rec-tab-btn w-full py-2.5 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">Book Walk-in / Phone Visit</button>
              <button type="button" data-rec-tab="payments" class="rec-tab-btn w-full py-2.5 rounded-xl bg-white text-[#0B2C52] border border-blue-200 text-xs font-semibold hover:bg-blue-50">Collect Pending Payment</button>
              <button type="button" data-rec-tab="doctors" class="rec-tab-btn w-full py-2.5 rounded-xl bg-white text-[#0B2C52] border border-blue-200 text-xs font-semibold hover:bg-blue-50">Check Doctor Availability</button>
            </div>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "book") {
    const patientOpts = state.recPatients;
    const selectedDoc = DOCTORS.find(d => d.id === state.recBookDoctorId) || DOCTORS[0];
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div>
          <h1 class="text-2xl font-bold text-[#0B2C52]">Book Appointment</h1>
          <p class="text-sm text-slate-500 mt-0.5">Schedule an outpatient consultation for a walk-in or phone patient.</p>
        </div>
        ${!patientOpts.length || !selectedDoc ? renderErrorBanner("Ensure at least one patient and one doctor exist before booking.") : `
        <form id="rec-book-form" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-5">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Select Patient</label>
              <select id="rbf-patient" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                ${patientOpts.map(p => `<option value="${p.id}" ${state.recBookPatientId === p.id ? "selected" : ""}>${p.name} (${p.phone})</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Select Doctor</label>
              <select id="rbf-doctor" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                ${DOCTORS.map(d => `<option value="${d.id}" ${state.recBookDoctorId === d.id ? "selected" : ""}>${d.name} — ${d.specialty} (${d.fee} EGP)</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Appointment Date</label>
              <input type="date" id="rbf-date" required min="${getTodayIso()}" max="${getBookingMaxDateIso()}" value="${state.recBookDate}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            ${visitTypePicker("rbf-type", state.recBookVisitType)}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-2">Available Time Slots (${selectedDoc.room})</label>
            ${renderSlotPickerHtml(state.recBookSlots, state.recBookSlotIso, "rec-slot-btn", "recBook")}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">Reception Notes (Optional)</label>
            <textarea id="rbf-notes" rows="2" placeholder="Symptoms or visit notes..." class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm">${escapeHtml(state.recBookNotes)}</textarea>
          </div>
          <div class="flex items-center justify-between pt-2 border-t border-slate-100">
            <div class="text-sm text-slate-600">Consultation Fee: <span class="font-bold text-[#0B2C52]">${selectedDoc.fee} EGP</span></div>
            <button type="submit" ${state.loading.slots || !state.recBookSlotIso ? "disabled" : ""} class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] disabled:opacity-50 disabled:cursor-not-allowed">Confirm & Book</button>
          </div>
        </form>
        `}
      </div>
    `;
  } else if (state.recTab === "appointments") {
    const q = state.recApptSearch.trim().toLowerCase();
    const filtered = appts.filter(a => {
      const matchSt = state.recApptFilter === "all" || a.status === state.recApptFilter;
      const matchQ = !q || matchesDisplayText(q, a.patientName) || a.id.toLowerCase().includes(q) || a.patientId.toLowerCase().includes(q);
      return matchSt && matchQ;
    });
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Appointments Queue</h1>
            <p class="text-sm text-slate-500 mt-0.5">Review scheduled visits and manage appointments.</p>
          </div>
          <input type="text" id="rec-appt-search" value="${state.recApptSearch}" placeholder="Search patient or ID..." class="w-full sm:w-64 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
        </div>
        <div class="flex flex-wrap gap-2">
          ${["all", "upcoming", "completed", "cancelled"].map(f => `
            <button type="button" data-rec-appt-filter="${f}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold capitalize ${state.recApptFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f}</button>
          `).join("")}
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-sm">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                  <th class="py-3.5 px-5">Patient</th>
                  <th class="py-3.5 px-4">Date & Time</th>
                  <th class="py-3.5 px-4">Type</th>
                  <th class="py-3.5 px-4">Status</th>
                  <th class="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${filtered.map(a => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="py-3.5 px-5">
                      <div class="font-semibold text-slate-900">${a.patientName}</div>
                      <div class="text-xs text-slate-500">${a.id} · ${a.patientId}</div>
                    </td>
                    <td class="py-3.5 px-4 text-xs text-slate-700">${a.date} · ${a.time}</td>
                    <td class="py-3.5 px-4 text-xs text-slate-600">${a.type}</td>
                    <td class="py-3.5 px-4">${statusBadge(a.status)}</td>
                    <td class="py-3.5 px-5 text-right space-x-1.5">
                      <button type="button" data-rec-view-appt="${a.id}" class="px-2.5 py-1 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-xs font-semibold">Details</button>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "appointment-details") {
    const appt = appts.find(a => a.id === state.selectedRecApptId) || appts[0];
    mainBody = state.loading.detail ? renderLoadingState("Loading appointment details...") : appt ? `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <button type="button" data-rec-tab="appointments" class="rec-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
            <div>
              <h1 class="text-2xl font-bold text-[#0B2C52]">Appointment Details</h1>
              <p class="text-sm text-slate-500">${appt.id} · ${appt.patientName}</p>
            </div>
          </div>
          ${statusBadge(appt.status)}
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-2 text-sm">
            <h3 class="font-bold text-[#0B2C52] pb-2 border-b border-slate-100">Patient Info</h3>
            <div><span class="text-slate-400">Name:</span> <span class="font-semibold">${appt.patientName}</span></div>
            <div><span class="text-slate-400">ID:</span> <span class="font-semibold">${appt.patientId}</span></div>
            <div><span class="text-slate-400">Phone:</span> <span class="font-semibold">${appt.phone}</span></div>
            <div><span class="text-slate-400">Notes:</span> <span class="text-slate-600">${escapeHtml(appt.patientNotes || "—")}</span></div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3 text-sm">
            <h3 class="font-bold text-[#0B2C52] pb-2 border-b border-slate-100">Front Desk Actions</h3>
            <div><span class="text-slate-400">Date & Time:</span> <span class="font-semibold">${appt.date} at ${appt.time}</span></div>
            <div><span class="text-slate-400">Visit Type:</span> <span class="font-semibold">${appt.type}</span></div>
            <div class="flex flex-wrap gap-2 pt-2">
              ${appt.status === "upcoming" ? `<button type="button" id="rec-cancel-appt-btn" class="px-4 py-2 rounded-xl border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-50">Cancel Visit</button>` : ""}
            </div>
          </div>
        </div>
      </div>
    ` : renderErrorBanner("Appointment not found.");
  } else if (state.recTab === "patients") {
    const q = state.recPatientSearch.trim().toLowerCase();
    const patients = state.recPatients.filter(u => !q || matchesDisplayText(q, u.name) || (u.phone || "").includes(q) || (u.patientId || "").toLowerCase().includes(q));
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Patients Directory</h1>
            <p class="text-sm text-slate-500 mt-0.5">Look up registered patients or register a new walk-in patient.</p>
          </div>
          <div class="flex flex-wrap gap-2.5">
            <input type="text" id="rec-patient-search" value="${state.recPatientSearch}" placeholder="Search name or phone..." class="flex-1 min-w-[180px] px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
            <button type="button" data-rec-tab="add-patient" class="rec-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold shrink-0">+ New Patient</button>
          </div>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm">
            <thead>
              <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                <th class="py-3.5 px-5">Patient</th>
                <th class="py-3.5 px-4">Phone</th>
                <th class="py-3.5 px-4">Governorate</th>
                <th class="py-3.5 px-5 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${patients.map(p => `
                <tr class="hover:bg-slate-50/70">
                  <td class="py-3.5 px-5"><div class="font-semibold text-slate-900">${p.name}</div><div class="text-xs text-slate-500">${p.email}</div></td>
                  <td class="py-3.5 px-4 text-slate-700 text-xs">${p.phone}</td>
                  <td class="py-3.5 px-4 text-slate-600 text-xs">${p.governorate}</td>
                  <td class="py-3.5 px-5 text-right"><button type="button" data-rec-book-for="${p.id}" class="px-3 py-1.5 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-xs font-semibold">Book Visit</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "add-patient") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-2xl">
        <div class="flex items-center gap-3">
          <button type="button" data-rec-tab="patients" class="rec-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Register Walk-in Patient</h1>
            <p class="text-sm text-slate-500">Create a patient profile at the reception desk.</p>
          </div>
        </div>
        <form id="rec-add-patient-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label><input type="text" id="rpf-name" required class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Phone Number</label><input type="tel" id="rpf-phone" required maxlength="11" inputmode="numeric" placeholder="01012345678" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Email Address <span class="text-slate-400 font-normal">(optional for walk-in)</span></label><input type="email" id="rpf-email" placeholder="Enter email address" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Governorate</label>
              <select id="rpf-gov" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">${GOVERNORATES.map(g => `<option value="${g}">${g}</option>`).join("")}</select>
            </div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">National ID (optional)</label><input type="text" id="rpf-nid" maxlength="14" inputmode="numeric" placeholder="14-digit Egyptian National ID" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Initial Password <span class="text-slate-400 font-normal">(optional)</span></label>${passwordInputHtml({ id: "rpf-password", attrs: 'autocomplete="new-password" minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}</div>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-rec-tab="patients" class="rec-tab-btn px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Cancel</button>
            <button type="submit" class="px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Register Patient</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.recTab === "doctors") {
    const overview = state.recScheduleOverview || [];
    const docs = overview.length
      ? (state.recDocSpecFilter === "all" ? overview : overview.filter(d => String(d.specialty?.id) === state.recDocSpecFilter))
      : (state.recDocSpecFilter === "all" ? DOCTORS : DOCTORS.filter(d => d.specialtyId === state.recDocSpecFilter));
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div>
          <h1 class="text-2xl font-bold text-[#0B2C52]">Doctors Schedule & Availability</h1>
          <p class="text-sm text-slate-500 mt-0.5">Today's clinic availability (${getTodayIso()}) before booking.</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button type="button" data-rec-doc-spec="all" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold ${state.recDocSpecFilter === "all" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">All Specialties</button>
          ${SPECIALTIES.map(s => `
            <button type="button" data-rec-doc-spec="${s.id}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold ${state.recDocSpecFilter === s.id ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${s.name}</button>
          `).join("")}
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          ${docs.map(d => {
            const name = formatDoctorName(d.full_name || d.name);
            const specName = d.specialty?.name || d.specialty || "";
            const room = d.clinic || d.room || "Main Clinic";
            const slots = (d.slots || []).filter(s => s.status === "available");
            const hours = (d.hours || []).map(h => `${to12HourTime(h.start)} – ${to12HourTime(h.end)}`).join(", ");
            return `
            <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-bold text-slate-900">${name}</h3>
                  <p class="text-xs text-[#1D63B8] font-medium">${specName} · ${room}</p>
                </div>
                <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${d.on_duty === false ? "bg-slate-100 text-slate-500" : "bg-emerald-50 text-emerald-700"}">${d.on_duty === false ? "Off Duty" : `${d.available ?? slots.length} open`}</span>
              </div>
              ${hours ? `<div class="text-xs text-slate-500">Hours: ${hours}</div>` : ""}
              <div class="flex flex-wrap gap-1.5">
                ${slots.length ? slots.map(sl => `<span class="px-2.5 py-1 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-[11px] font-semibold">${formatIsoTime(sl.start_at)}</span>`).join("") : `<span class="text-xs text-slate-400">No open slots today</span>`}
              </div>
            </div>
          `;}).join("")}
        </div>
      </div>
    `;
  } else if (state.recTab === "payments") {
    const q = state.recPaySearch.trim().toLowerCase();
    const filtered = state.adminPayments.filter(p => {
      const matchSt = state.recPayFilter === "all" || p.status === state.recPayFilter;
      const matchQ = !q || matchesDisplayText(q, p.patient) || p.id.toLowerCase().includes(q);
      return matchSt && matchQ;
    });
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Desk Payments</h1>
            <p class="text-sm text-slate-500 mt-0.5">Collect pending consultation fees and verify receipts.</p>
          </div>
          <input type="text" id="rec-pay-search" value="${state.recPaySearch}" placeholder="Search invoice or patient..." class="w-full sm:w-64 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
        </div>
        <div class="flex gap-2">
          ${["all", "Paid", "Pending", "Refunded"].map(f => `
            <button type="button" data-rec-pay-filter="${f}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold ${state.recPayFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f === "all" ? "All" : f}</button>
          `).join("")}
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm">
            <thead>
              <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                <th class="py-3.5 px-5">Invoice</th>
                <th class="py-3.5 px-4">Patient</th>
                <th class="py-3.5 px-4">Amount</th>
                <th class="py-3.5 px-4">Status</th>
                <th class="py-3.5 px-5 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${filtered.map(p => `
                <tr class="hover:bg-slate-50/70">
                  <td class="py-3.5 px-5 font-semibold text-[#0B2C52]">${p.id}</td>
                  <td class="py-3.5 px-4 text-slate-900">${p.patient}</td>
                  <td class="py-3.5 px-4 font-bold text-slate-900">${p.amount} EGP</td>
                  <td class="py-3.5 px-4">${statusBadge(p.status)}</td>
                  <td class="py-3.5 px-5 text-right">
                    ${p.status === "Pending" && p.apptStatus === "pending" ? `<button type="button" data-rec-mark-paid="${p.apptId}" class="px-3 py-1 rounded-lg bg-[#0B2C52] text-white text-xs font-semibold">Collect Cash</button>` : `<span class="text-xs text-slate-400">Settled</span>`}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "notifications") {
    const list = state.recNotifications.filter(n => state.recNotifFilter === "all" || (state.recNotifFilter === "unread" ? n.unread : n.category === state.recNotifFilter));
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Notifications</h1>
            <p class="text-sm text-slate-500 mt-0.5">Appointment alerts and billing reminders.</p>
          </div>
          <button type="button" id="rec-mark-all-read" class="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52]">Mark all as read</button>
        </div>
        <div class="flex flex-wrap gap-2">
          ${["all", "unread", "Booking", "Payment", "Schedule", "System"].map(f => `
            <button type="button" data-rec-notif-filter="${f}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold capitalize ${state.recNotifFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f}</button>
          `).join("")}
        </div>
        <div class="space-y-2.5">
          ${list.length ? list.map(n => `
            <button type="button" data-rec-read-notif="${n.id}" class="w-full text-left p-4 rounded-2xl border transition flex items-start justify-between gap-4 ${n.unread ? "bg-[#EAF2FC] border-blue-200" : "bg-white border-slate-200"}">
              <div class="flex items-start gap-3">
                <span class="w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${n.unread ? "bg-[#1D63B8]" : "bg-slate-300"}"></span>
                <div><div class="text-sm font-bold text-slate-900">${n.title}</div><div class="text-xs text-slate-600 mt-0.5">${n.body}</div></div>
              </div>
              <span class="text-[11px] text-slate-400 whitespace-nowrap">${n.time}</span>
            </button>
          `).join("") : `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No notifications.</div>`}
        </div>
      </div>
    `;
  } else if (state.recTab === "profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-3xl">
        <div><h1 class="text-2xl font-bold text-[#0B2C52]">My Profile</h1><p class="text-sm text-slate-500">Manage your receptionist account details and security.</p></div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div class="flex items-center gap-4 pb-6 border-b border-slate-100">
            ${avatarHtml("receptionist", rec.name, "w-20 h-20 text-xl")}
            <div>
              <h2 class="text-xl font-bold text-[#0B2C52]">${escapeHtml(rec.name)}</h2>
              <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(rec.title || "Front Desk Receptionist")} · Account ID: ${escapeHtml(rec.id)}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 text-sm">
            <div><div class="text-xs text-slate-400">Full Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(rec.name)}</div></div>
            <div><div class="text-xs text-slate-400">Phone</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(rec.phone || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Email</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(rec.email)}</div></div>
            <div><div class="text-xs text-slate-400">Desk Location</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(rec.desk || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Shift</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(rec.shift || "—")}</div></div>
          </div>
          <div class="flex justify-end pt-4 border-t border-slate-100">
            <button type="button" data-rec-tab="edit-profile" class="rec-tab-btn px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">Edit Profile</button>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "edit-profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-3xl">
        <div class="flex items-center gap-3">
          <button type="button" data-rec-tab="profile" class="rec-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div><h1 class="text-2xl font-bold text-[#0B2C52]">Edit Profile</h1><p class="text-sm text-slate-500">Your photo and contact details.</p></div>
        </div>
        <form id="rec-profile-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div class="flex">${photoEditorHtml("receptionist", rec.name)}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label><input type="text" id="rpf-edit-name" required value="${escapeHtml(rec.name)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Phone</label><input type="tel" id="rpf-edit-phone" required maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(rec.phone)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Email</label><input type="email" id="rpf-edit-email" required placeholder="Enter your email address" value="${escapeHtml(rec.email)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Desk Location</label><input type="text" id="rpf-edit-desk" value="${escapeHtml(rec.rawDesk)}" placeholder="${escapeHtml(rec.desk)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div class="sm:col-span-2">
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password <span class="text-slate-400 font-normal">(only required if changing email)</span></label>
              ${passwordInputHtml({ id: "rpf-current-pass", placeholder: "Leave blank unless updating email" })}
            </div>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-rec-tab="profile" class="rec-tab-btn px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Changes</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.recTab === "settings") {
    const rs = state.recSettings;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div><h1 class="text-2xl font-bold text-[#0B2C52]">Settings</h1><p class="text-sm text-slate-500">Desk alerts, language and account security.</p></div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <h3 class="text-base font-bold text-slate-900">Notifications</h3>
            ${[
              { key: "deskAlerts", title: "Desk Alerts", desc: "Notify me of new bookings." },
              { key: "paymentSound", title: "Payment Sound", desc: "Play a sound when a payment is collected." }
            ].map(item => `
              <label class="flex items-center justify-between gap-3 py-1 cursor-pointer">
                <span><span class="block text-sm font-semibold text-slate-800">${item.title}</span><span class="block text-xs text-slate-500">${item.desc}</span></span>
                <input type="checkbox" data-rec-setting="${item.key}" ${rs[item.key] ? "checked" : ""} class="w-4 h-4 accent-[#0B2C52]" />
              </label>
            `).join("")}
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <h3 class="text-base font-bold text-slate-900">Account & Security</h3>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Portal Language</label>
              ${langSelectHtml()}
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Portal Theme</label>
              ${themeSelectHtml()}
            </div>
            <button type="button" data-rec-tab="change-password" class="rec-tab-btn w-full py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-[#0B2C52] hover:bg-slate-50">Change Password</button>
          </div>
        </div>
      </div>
    `;
  } else if (state.recTab === "change-password") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-xl">
        <div class="flex items-center gap-3">
          <button type="button" data-rec-tab="settings" class="rec-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div><h1 class="text-2xl font-bold text-[#0B2C52]">Change Password</h1><p class="text-sm text-slate-500">Update your Receptionist Portal password.</p></div>
        </div>
        <form id="rec-change-pass-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password</label>${passwordInputHtml({ id: "rcp-current", attrs: "required" })}</div>
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">New Password</label>${passwordInputHtml({ id: "rcp-new", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}</div>
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Confirm New Password</label>${passwordInputHtml({ id: "rcp-confirm", attrs: 'required minlength="8"' })}</div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-rec-tab="settings" class="rec-tab-btn px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Cancel</button>
            <button type="submit" class="px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Update Password</button>
          </div>
        </form>
      </div>
    `;
  }

  return portalShell({
    role: "receptionist", roleLabel: "Reception Portal", name: rec.name, subtitle: `Receptionist · ${rec.id}`,
    items: navItems, tabAttr: "data-rec-tab", tabClass: "rec-tab-btn", isActive: isTabActive,
    logoutId: "rec-logout-btn", body: mainBody
  });
}

function bindReceptionEvents() {
  // Receptionist portal navigation & actions
  document.querySelectorAll(".rec-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => goRecTab(btn.dataset.recTab));
  });
  document.querySelectorAll("[data-rec-appt-filter]").forEach(btn => {
    btn.addEventListener("click", () => goRecTab("appointments", { apptFilter: btn.dataset.recApptFilter }));
  });
  document.getElementById("rec-appt-search")?.addEventListener("input", (e) => {
    state.recApptSearch = e.target.value;
    renderApp();
    const el = document.getElementById("rec-appt-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.querySelectorAll("[data-rec-view-appt]").forEach(btn => {
    btn.addEventListener("click", () => goRecTab("appointment-details", { apptId: btn.dataset.recViewAppt }));
  });
  document.getElementById("rec-cancel-appt-btn")?.addEventListener("click", () => {
    confirmCancelAppointment(state.doctorAppointments.find(x => x.id === state.selectedRecApptId) || state.doctorAppointments[0]);
  });
  document.getElementById("rbf-type")?.addEventListener("change", e => {
    state.recBookVisitType = e.target.value;
  });
  document.getElementById("rbf-notes")?.addEventListener("input", e => {
    state.recBookNotes = e.target.value;
  });
  document.getElementById("rbf-patient")?.addEventListener("change", (e) => {
    state.recBookPatientId = e.target.value;
  });
  document.getElementById("rbf-doctor")?.addEventListener("change", (e) => {
    state.recBookDoctorId = e.target.value;
    loadDoctorSlots(state.recBookDoctorId, state.recBookDate || getTodayIso(), "recBook");
  });
  document.getElementById("rbf-date")?.addEventListener("change", (e) => {
    state.recBookDate = e.target.value;
    loadDoctorSlots(state.recBookDoctorId, state.recBookDate, "recBook");
  });
  document.querySelectorAll(".rec-slot-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      state.recBookSlot = btn.dataset.slot;
      state.recBookSlotIso = btn.dataset.slotIso;
      renderApp();
    });
  });
  document.getElementById("rec-book-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const pId = document.getElementById("rbf-patient").value;
    const dId = document.getElementById("rbf-doctor").value;
    const type = document.getElementById("rbf-type").value;
    const notes = document.getElementById("rbf-notes").value.trim();
    if (state.loading.slots || !state.recBookSlotIso) {
      showToast("Please select an available time slot.", "error");
      return;
    }
    setButtonLoading(submitBtn, true, "Booking...");
    try {
      const created = await apiRequest("/api/appointments/", {
        method: "POST",
        body: {
          patient: Number(pId),
          doctor: Number(dId),
          start_at: state.recBookSlotIso,
          visit_type: type,
          reason_for_visit: notes,
        },
      });
      showToast(`Booked ${created.code} successfully`);
      state.recBookVisitType = "new";
      state.recBookNotes = "";
      state.recBookSlot = "";
      state.recBookSlotIso = "";
      await loadPortalDataForRole("receptionist");
      goRecTab("appointments", { apptFilter: "upcoming" });
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });
  document.getElementById("rec-patient-search")?.addEventListener("input", (e) => {
    state.recPatientSearch = e.target.value;
    renderApp();
    const el = document.getElementById("rec-patient-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.querySelectorAll("[data-rec-book-for]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.recBookPatientId = btn.dataset.recBookFor;
      goRecTab("book");
    });
  });
  document.getElementById("rec-add-patient-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const nameCheck = validateFullName(document.getElementById("rpf-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const phoneCheck = validateEgyptianPhone(document.getElementById("rpf-phone").value, { required: true });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const emailVal = document.getElementById("rpf-email").value.trim();
    if (emailVal) {
      const emailErr = validateEmail(emailVal);
      if (emailErr) { showToast(emailErr, "error"); return; }
    }
    const nidCheck = validateNationalId(document.getElementById("rpf-nid")?.value || "", { required: false });
    if (nidCheck.error) { showToast(nidCheck.error, "error"); return; }
    const passVal = document.getElementById("rpf-password")?.value || "";
    if (passVal) {
      const pwErr = validateStrongPassword(passVal);
      if (pwErr) { showToast(pwErr, "error"); return; }
    }

    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Registering...");
    try {
      const payload = {
        full_name: nameCheck.value,
        phone_number: phoneCheck.value,
        email: emailVal.toLowerCase(),
        governorate: document.getElementById("rpf-gov").value,
        national_id: nidCheck.value,
      };
      if (passVal) payload.password = passVal;
      const createdRes = await apiRequest("/api/accounts/patients/", {
        method: "POST",
        body: payload,
      });
      if (createdRes?.invitation_email_sent === false) {
        showToast("Patient registered (invitation email could not be sent right now)", "info");
      } else {
        showToast("Patient registered");
      }
      await loadPortalDataForRole("receptionist");
      goRecTab("patients");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      if (submitBtn?.isConnected) setButtonLoading(submitBtn, false);
    }
  });
  document.querySelectorAll("[data-rec-doc-spec]").forEach(btn => {
    btn.addEventListener("click", () => goRecTab("doctors", { docSpecFilter: btn.dataset.recDocSpec }));
  });
  document.querySelectorAll("[data-rec-pay-filter]").forEach(btn => {
    btn.addEventListener("click", () => goRecTab("payments", { payFilter: btn.dataset.recPayFilter }));
  });
  document.getElementById("rec-pay-search")?.addEventListener("input", (e) => {
    state.recPaySearch = e.target.value;
    renderApp();
    const el = document.getElementById("rec-pay-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.querySelectorAll("[data-rec-mark-paid]").forEach(btn => {
    btn.addEventListener("click", () => {
      const invoice = state.adminPayments.find(p => String(p.apptId) === btn.dataset.recMarkPaid);
      if (invoice?.status === "Pending") confirmCashPayment(invoice);
    });
  });
  document.querySelectorAll("[data-rec-notif-filter]").forEach(btn => {
    btn.addEventListener("click", () => goRecTab("notifications", { notifFilter: btn.dataset.recNotifFilter }));
  });
  document.getElementById("rec-mark-all-read")?.addEventListener("click", async () => {
    try {
      await apiRequest("/api/notifications/read-all/", { method: "POST" });
      state.recNotifications.forEach(n => { n.unread = false; });
      showToast("All notifications marked as read");
      renderApp();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-rec-read-notif]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const item = state.recNotifications.find(n => n.id === btn.dataset.recReadNotif);
      if (!item) return;
      if (item.unread) {
        try {
          await apiRequest(`/api/notifications/${item.rawId}/read/`, { method: "POST" });
          item.unread = false;
          renderApp();
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });
  });
  document.getElementById("rec-profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const nameCheck = validateFullName(document.getElementById("rpf-edit-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const newEmail = document.getElementById("rpf-edit-email").value.trim();
    const emailChanged = newEmail.toLowerCase() !== (state.user.email || "").toLowerCase();
    if (emailChanged) {
      const emailErr = validateEmail(newEmail);
      if (emailErr) { showToast(emailErr, "error"); return; }
    }
    const phoneCheck = validateEgyptianPhone(document.getElementById("rpf-edit-phone").value, { required: true });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const currentPassword = document.getElementById("rpf-current-pass")?.value || "";
    if (emailChanged && state.user?.hasPassword === false) {
      showToast("Set a password in Settings before changing your email address.", "error");
      return;
    }
    if (emailChanged && !currentPassword) {
      showToast("Enter your current password to change your email.", "error");
      return;
    }
    const payload = {
      ...photoChanges(e.target),
      full_name: nameCheck.value,
      phone_number: phoneCheck.value,
      work_location: document.getElementById("rpf-edit-desk").value.trim(),
    };
    if (emailChanged) {
      payload.email = newEmail;
      payload.current_password = currentPassword;
    }
    setButtonLoading(submitBtn, true, "Saving...");
    try {
      const updated = await apiRequest("/api/accounts/me/", {
        method: "PATCH",
        body: payload,
      });
      applyUserProfile(updated);
      showToast("Profile updated");
      goRecTab("profile");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });
  document.getElementById("rec-change-pass-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cp = document.getElementById("rcp-current").value;
    const np = document.getElementById("rcp-new").value;
    const conf = document.getElementById("rcp-confirm").value;
    const pwErr = validateStrongPassword(np);
    if (pwErr) { showToast(pwErr, "error"); return; }
    if (np !== conf) {
      showToast("Passwords do not match", "error");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Updating...");
    try {
      await apiRequest("/api/accounts/change-password/", {
        method: "POST",
        body: { current_password: cp, new_password: np, confirm_password: conf },
      });
      showToast("Password updated");
      goRecTab("settings");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });

  document.querySelectorAll("[data-rec-setting]").forEach(chk => {
    chk.addEventListener("change", async () => {
      const key = chk.dataset.recSetting;
      chk.disabled = true;
      try {
        await apiRequest("/api/accounts/me/", {
          method: "PATCH",
          body: { preferences: { [key]: chk.checked } },
        });
        state.recSettings[key] = chk.checked;
        showToast("Preference updated");
      } catch (err) {
        chk.checked = !chk.checked;
        showToast(err.message, "error");
      } finally {
        chk.disabled = false;
      }
    });
  });

}

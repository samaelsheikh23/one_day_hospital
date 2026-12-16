// =========================================================================
// DOCTOR PORTAL (Dashboard, Profile, Schedule, Appointments, Notifications, Settings)
// =========================================================================
function renderDoctorPortal() {
  if (!state.user || state.user.role !== "doctor") {
    return renderLoadingState("Loading doctor portal...");
  }
  const d = state.doctorProfile;
  const unreadCount = state.doctorNotifications.filter(n => n.unread).length;
  const todayDate = getTodayIso();
  const todayAppts = state.doctorAppointments.filter(a => a.date === todayDate && a.status !== "cancelled");
  const upcomingAppts = state.doctorAppointments.filter(a => a.status === "upcoming");
  const completedAppts = state.doctorAppointments.filter(a => a.status === "completed");
  const cancelledAppts = state.doctorAppointments.filter(a => a.status === "cancelled");

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: "layout-dashboard" },
    { id: "profile", label: "My Profile", icon: "user-round" },
    { id: "schedule", label: "My Schedule", icon: "calendar-clock" },
    { id: "appointments", label: "My Appointments", icon: "clipboard-list" },
    { id: "notifications", label: "Notifications", icon: "bell", badge: unreadCount },
    { id: "settings", label: "Settings", icon: "settings" }
  ];

  const isTabActive = (id) => {
    if (id === "profile" && state.doctorTab === "edit-profile") return true;
    if (id === "appointments" && state.doctorTab === "appointment-details") return true;
    if (id === "settings" && state.doctorTab === "change-password") return true;
    return state.doctorTab === id;
  };

  const statusBadge = (st) => {
    if (st === "upcoming") return `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 text-[#1D63B8]">Upcoming</span>`;
    if (st === "completed") return `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700">Completed</span>`;
    return `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700">Cancelled</span>`;
  };

  let mainBody = "";

  if (state.loading.portal) {
    mainBody = renderLoadingState("Loading your clinic schedule and appointments...");
  } else if (state.errors.portal) {
    mainBody = renderErrorBanner(state.errors.portal, "data-retry-portal");
  } else if (state.doctorTab === "dashboard") {
    const nextPatient = upcomingAppts.find(a => new Date(a.startAt).getTime() >= Date.now()) || upcomingAppts[0];
    mainBody = `
      <div class="space-y-6 fade-in">
        <div class="bg-[#0B2C52] rounded-2xl p-6 sm:p-7 text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-sm">
          <div>
            <span class="inline-block px-2.5 py-1 rounded-full bg-white/10 text-blue-100 text-[11px] font-semibold mb-2">${d.specialty} · ${d.room}</span>
            <h1 class="text-2xl sm:text-3xl font-bold">Welcome back, ${escapeHtml(d.name.split(" ").slice(0, 2).join(" "))}</h1>
            <p class="text-sm text-blue-100/85 mt-1">You have ${todayAppts.length} appointments scheduled for today (${todayDate}).</p>
          </div>
          <div class="flex flex-wrap gap-2.5 shrink-0">
            <button type="button" data-doc-tab="schedule" class="doc-tab-btn px-4 py-2.5 rounded-xl bg-white text-[#0B2C52] text-sm font-semibold hover:bg-blue-50 transition">View Schedule</button>
            <button type="button" data-doc-tab="appointments" class="doc-tab-btn px-4 py-2.5 rounded-xl border border-white/25 text-white text-sm font-semibold hover:bg-white/10 transition">All Appointments</button>
          </div>
        </div>

        <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white rounded-2xl border border-slate-200 p-4 flex items-center gap-3.5">
            <div class="w-10 h-10 rounded-xl bg-[#EAF2FC] text-[#1D63B8] flex items-center justify-center shrink-0"><i data-lucide="calendar-days" class="w-5 h-5"></i></div>
            <div>
              <div class="text-2xl font-bold text-slate-900">${todayAppts.length}</div>
              <div class="text-xs text-slate-500 font-medium">Today's Queue</div>
            </div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4 flex items-center gap-3.5">
            <div class="w-10 h-10 rounded-xl bg-blue-50 text-[#0B2C52] flex items-center justify-center shrink-0"><i data-lucide="clock" class="w-5 h-5"></i></div>
            <div>
              <div class="text-2xl font-bold text-slate-900">${upcomingAppts.length}</div>
              <div class="text-xs text-slate-500 font-medium">Upcoming</div>
            </div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4 flex items-center gap-3.5">
            <div class="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center shrink-0"><i data-lucide="check-circle-2" class="w-5 h-5"></i></div>
            <div>
              <div class="text-2xl font-bold text-slate-900">${completedAppts.length}</div>
              <div class="text-xs text-slate-500 font-medium">Completed</div>
            </div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4 flex items-center gap-3.5">
            <div class="w-10 h-10 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center shrink-0"><i data-lucide="x-circle" class="w-5 h-5"></i></div>
            <div>
              <div class="text-2xl font-bold text-slate-900">${cancelledAppts.length}</div>
              <div class="text-xs text-slate-500 font-medium">Cancelled</div>
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 sm:p-6">
            <div class="flex items-center justify-between mb-4">
              <div>
                <h3 class="text-base font-bold text-slate-900">Today's Schedule</h3>
                <p class="text-xs text-slate-500 mt-0.5">Patients queued for ${d.room}</p>
              </div>
              <button type="button" data-doc-tab="appointments" class="doc-tab-btn text-xs font-semibold text-[#1D63B8] hover:underline">See all</button>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="border-b border-slate-100 text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                    <th class="pb-3 pr-3">Patient</th>
                    <th class="pb-3 pr-3">Time</th>
                    <th class="pb-3 pr-3">Visit Type</th>
                    <th class="pb-3 pr-3">Status</th>
                    <th class="pb-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-sm">
                  ${todayAppts.length ? todayAppts.map(a => `
                    <tr class="hover:bg-slate-50/70 transition">
                      <td class="py-3 pr-3">
                        <div class="font-semibold text-slate-900">${a.patientName}</div>
                        <div class="text-xs text-slate-500">${a.patientId} · ${a.age}</div>
                      </td>
                      <td class="py-3 pr-3 text-slate-700 font-medium whitespace-nowrap">${a.time}</td>
                      <td class="py-3 pr-3 text-slate-600 text-xs">${a.type}</td>
                      <td class="py-3 pr-3">${statusBadge(a.status)}</td>
                      <td class="py-3 text-right">
                        <button type="button" data-doc-view-appt="${a.id}" class="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-[#0B2C52] hover:bg-slate-50 transition">Open</button>
                      </td>
                    </tr>
                  `).join("") : `<tr><td colspan="5" class="py-8 text-center text-sm text-slate-500">No appointments scheduled for today.</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>

          <div class="space-y-4">
            <div class="bg-white rounded-2xl border border-slate-200 p-5">
              <h3 class="text-sm font-bold text-slate-900 mb-3">Next Patient</h3>
              ${nextPatient ? `
                <div class="p-3.5 rounded-xl bg-[#EAF2FC] border border-blue-100 space-y-1.5 mb-4">
                  <div class="flex items-center justify-between">
                    <span class="font-bold text-[#0B2C52] text-sm">${nextPatient.patientName}</span>
                    <span class="text-xs font-semibold text-[#1D63B8]">${nextPatient.time}</span>
                  </div>
                  <div class="text-xs text-slate-600">${nextPatient.patientId} · ${nextPatient.gender}, ${nextPatient.age}</div>
                  <div class="text-xs text-slate-600 pt-1">${nextPatient.patientNotes}</div>
                </div>
                <button type="button" data-doc-view-appt="${nextPatient.id}" class="w-full py-2.5 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70] transition">Start Consultation</button>
              ` : `<p class="text-xs text-slate-500">All upcoming consultations are completed.</p>`}
            </div>

            <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-2.5">
              <h3 class="text-sm font-bold text-slate-900">Clinic Overview</h3>
              <div class="flex justify-between text-xs"><span class="text-slate-500">Clinic</span><span class="font-semibold text-slate-800">${d.room}</span></div>
              <div class="flex justify-between text-xs"><span class="text-slate-500">Consultation Fee</span><span class="font-semibold text-slate-800">${d.fee} EGP</span></div>
              <div class="flex justify-between text-xs"><span class="text-slate-500">Active Days</span><span class="font-semibold text-slate-800">${state.doctorSchedule.filter(s => s.active).length} days / week</span></div>
              <button type="button" data-doc-tab="schedule" class="doc-tab-btn w-full mt-2 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition">Manage Weekly Schedule</button>
            </div>
          </div>
        </div>
      </div>
    `;
  } else if (state.doctorTab === "profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div>
          <h1 class="text-2xl font-bold text-[#0B2C52]">My Profile</h1>
          <p class="text-sm text-slate-500 mt-0.5">Review and manage your professional clinic details.</p>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div class="flex items-center gap-4 pb-6 border-b border-slate-100">
            ${avatarHtml("doctor", d.name, "w-20 h-20 text-xl")}
            <div>
              <h2 class="text-xl font-bold text-slate-900">${escapeHtml(d.name)}</h2>
              <p class="text-sm text-[#1D63B8] font-medium">${escapeHtml(d.title)}</p>
              <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(d.specialty)} · Doctor ID: ${escapeHtml(d.id)}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5 text-sm">
            <div><div class="text-xs text-slate-400 font-medium">Specialty</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.specialty)}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Experience</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.experience)}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Clinic & Floor</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.room)}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Consultation Fee</div><div class="font-semibold text-slate-900 mt-1">${d.fee} EGP</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Phone Number</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.phone || "—")}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Email Address</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.email)}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Education</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.education)}</div></div>
            <div><div class="text-xs text-slate-400 font-medium">Languages</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(d.languages)}</div></div>
          </div>
          <div class="pt-4 border-t border-slate-100">
            <div class="text-xs text-slate-400 font-medium">Biography</div>
            <p class="text-sm text-slate-600 mt-1 leading-relaxed">${escapeHtml(d.bio)}</p>
          </div>
          <div class="flex justify-end pt-4 border-t border-slate-100">
            <button type="button" data-doc-tab="edit-profile" class="doc-tab-btn px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">Edit Profile</button>
          </div>
        </div>
      </div>
    `;
  } else if (state.doctorTab === "edit-profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex items-center gap-3">
          <button type="button" data-doc-tab="profile" class="doc-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Edit Profile</h1>
            <p class="text-sm text-slate-500">Keep your clinic and contact information up to date.</p>
          </div>
        </div>
        <form id="doc-edit-profile-form" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-5">
          <div class="flex">${photoEditorHtml("doctor", d.name)}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label>
              <input type="text" id="dep-name" required value="${escapeHtml(d.rawName || d.name)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Specialty</label>
              <select id="dep-specialty" required class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20">
                ${SPECIALTIES.map(sp => `<option value="${sp.rawId}" ${String(sp.rawId) === String(d.specialtyId) ? "selected" : ""}>${escapeHtml(sp.name)}</option>`).join("")}
              </select>
            </div>
            <div>
              <label for="dep-email" class="block text-xs font-semibold text-slate-700 mb-1.5">Email</label>
              <input type="email" id="dep-email" required value="${escapeHtml(d.email)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label for="dep-current-pass" class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password</label>
              ${passwordInputHtml({ id: "dep-current-pass", placeholder: "Leave blank unless updating email" })}
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Clinical Interests / Title</label>
              <input type="text" id="dep-title" value="${escapeHtml(d.rawTitle)}" placeholder="${escapeHtml(d.title)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Clinic &amp; Floor</label>
              <input type="text" id="dep-room" value="${escapeHtml(d.rawRoom)}" placeholder="${escapeHtml(d.room)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Phone Number</label>
              <input type="tel" id="dep-phone" required maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(d.phone)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">National ID (14 digits)</label>
              <input type="text" id="dep-nid" maxlength="14" inputmode="numeric" placeholder="14-digit Egyptian National ID" value="${escapeHtml(d.nationalId || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Languages</label>
              <input type="text" id="dep-langs" value="${escapeHtml(d.rawLanguages)}" placeholder="${escapeHtml(d.languages)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Qualifications</label>
              <input type="text" id="dep-qual" value="${escapeHtml(d.education)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Years of Experience</label>
              <input type="number" id="dep-exp" min="0" max="80" value="${Number(d.yearsOfExperience || 0)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Consultation Fee (EGP)</label>
              <input type="number" id="dep-fee" required min="0" value="${d.fee}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
            </div>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">Biography</label>
            <textarea id="dep-bio" rows="3" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20">${escapeHtml(d.bio)}</textarea>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-doc-tab="profile" class="doc-tab-btn px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Changes</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.doctorTab === "schedule") {
    const editingDayObj = state.editingScheduleDay ? state.doctorSchedule.find(s => s.day === state.editingScheduleDay) : null;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">My Schedule</h1>
            <p class="text-sm text-slate-500 mt-0.5">Configure your weekly clinic hours and slot duration for ${d.room}.</p>
          </div>
          <button type="button" id="doc-save-schedule-btn" class="px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">Save Schedule</button>
        </div>

        ${editingDayObj ? `
          <form id="doc-edit-day-form" class="bg-[#EAF2FC] border border-blue-200 rounded-2xl p-5 space-y-4">
            <div class="flex items-center justify-between">
              <h3 class="text-sm font-bold text-[#0B2C52]">Edit ${editingDayObj.day} Hours</h3>
              <button type="button" id="doc-cancel-day-edit" class="text-xs font-semibold text-slate-600 hover:underline">Close</button>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1">Start Time</label>
                <input type="time" min="09:00" max="22:00" id="sched-start" required value="${to24HourTime(editingDayObj.start)}" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1">End Time</label>
                <input type="time" min="09:00" max="22:00" id="sched-end" required value="${to24HourTime(editingDayObj.end)}" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1">Slot Duration (Clinic)</label>
                <select id="sched-dur" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm">
                  ${["15 mins", "20 mins", "30 mins", "45 mins", "60 mins"].map(opt => `<option value="${opt}" ${editingDayObj.slotDuration === opt ? "selected" : ""}>${opt}</option>`).join("")}
                </select>
              </div>
            </div>
            <div class="flex justify-end">
              <button type="submit" class="px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">Apply Hours</button>
            </div>
          </form>
        ` : ""}

        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th class="py-3.5 px-5">Day</th>
                  <th class="py-3.5 px-4">Working Hours</th>
                  <th class="py-3.5 px-4">Slot Duration</th>
                  <th class="py-3.5 px-4">Status</th>
                  <th class="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 text-sm">
                ${state.doctorSchedule.map(s => `
                  <tr class="hover:bg-slate-50/70 transition">
                    <td class="py-3.5 px-5 font-semibold text-slate-900">${s.day}</td>
                    <td class="py-3.5 px-4 text-slate-700">${s.active ? `${s.start} – ${s.end}` : "—"}</td>
                    <td class="py-3.5 px-4 text-slate-600">${s.active ? s.slotDuration : "—"}</td>
                    <td class="py-3.5 px-4">
                      <button type="button" data-toggle-day="${s.day}" class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold transition ${s.active ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100" : "bg-slate-100 text-slate-500 hover:bg-slate-200"}">
                        ${s.active ? "Active" : "Day Off"}
                      </button>
                    </td>
                    <td class="py-3.5 px-5 text-right">
                      <button type="button" data-edit-day="${s.day}" class="px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-[#0B2C52] hover:bg-slate-50 transition">Edit</button>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.doctorTab === "appointments") {
    const q = state.docApptSearch.trim().toLowerCase();
    const filtered = state.doctorAppointments.filter(a => {
      const matchTab = state.docApptFilter === "all" || a.status === state.docApptFilter;
      const matchQ = !q || matchesDisplayText(q, a.patientName) || a.patientId.toLowerCase().includes(q) || a.id.toLowerCase().includes(q);
      return matchTab && matchQ;
    });
    const counts = {
      all: state.doctorAppointments.length,
      upcoming: upcomingAppts.length,
      completed: completedAppts.length,
      cancelled: cancelledAppts.length
    };

    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">My Appointments</h1>
            <p class="text-sm text-slate-500 mt-0.5">Manage patient consultations, visit notes, and statuses.</p>
          </div>
          <div class="relative w-full sm:w-64">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
            <input type="text" id="doc-appt-search" value="${state.docApptSearch}" placeholder="Search patient or ID..." class="w-full pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
          </div>
        </div>

        <div class="flex flex-wrap gap-2">
          ${["all", "upcoming", "completed", "cancelled"].map(f => `
            <button type="button" data-doc-appt-filter="${f}" class="px-4 py-2 rounded-xl text-xs font-semibold capitalize transition ${state.docApptFilter === f ? "bg-[#0B2C52] text-white shadow-sm" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"}">
              ${f} (${counts[f]})
            </button>
          `).join("")}
        </div>

        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th class="py-3.5 px-5">Patient</th>
                  <th class="py-3.5 px-4">Date & Time</th>
                  <th class="py-3.5 px-4">Visit Type</th>
                  <th class="py-3.5 px-4">Status</th>
                  <th class="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 text-sm">
                ${filtered.length ? filtered.map(a => `
                  <tr class="hover:bg-slate-50/70 transition">
                    <td class="py-3.5 px-5">
                      <div class="font-semibold text-slate-900">${a.patientName}</div>
                      <div class="text-xs text-slate-500">${a.patientId} · ${a.gender}, ${a.age}</div>
                    </td>
                    <td class="py-3.5 px-4 text-slate-700 whitespace-nowrap">
                      <div class="font-medium">${a.date}</div>
                      <div class="text-xs text-slate-500">${a.time}</div>
                    </td>
                    <td class="py-3.5 px-4 text-slate-600 text-xs">${a.type}</td>
                    <td class="py-3.5 px-4">${statusBadge(a.status)}</td>
                    <td class="py-3.5 px-5 text-right">
                      <button type="button" data-doc-view-appt="${a.id}" class="px-3 py-1.5 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-xs font-semibold hover:bg-blue-100 transition">View Details</button>
                    </td>
                  </tr>
                `).join("") : `<tr><td colspan="5" class="py-10 text-center text-sm text-slate-500">No appointments match this filter.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.doctorTab === "appointment-details") {
    const appt = state.doctorAppointments.find(a => a.id === state.selectedDocApptId) || state.doctorAppointments[0];
    if (state.loading.detail) {
      mainBody = renderLoadingState("Loading appointment details...");
    } else if (!appt) {
      mainBody = renderErrorBanner(state.errors.detail || "Appointment not found.");
    } else {
      const canWriteRecord = appt.backendStatus === "confirmed" || appt.backendStatus === "completed";
      const showForm = (appt.backendStatus === "confirmed") || state.editingDocReport;
      mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <button type="button" data-doc-tab="appointments" class="doc-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
            <div>
              <h1 class="text-2xl font-bold text-[#0B2C52]">Appointment Details</h1>
              <p class="text-sm text-slate-500">Appointment ID: ${appt.id} · Status: ${capitalize(appt.backendStatus || appt.status)}</p>
            </div>
          </div>
          ${statusBadge(appt.status)}
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
            <h3 class="text-sm font-bold text-[#0B2C52] border-b border-slate-100 pb-2">Patient Information</h3>
            <div class="grid grid-cols-2 gap-3 text-sm">
              <div><div class="text-xs text-slate-400">Name</div><div class="font-semibold text-slate-900">${appt.patientName}</div></div>
              <div><div class="text-xs text-slate-400">Patient ID</div><div class="font-semibold text-slate-900">${appt.patientId}</div></div>
              <div><div class="text-xs text-slate-400">Age & Gender</div><div class="font-semibold text-slate-900">${appt.age} · ${appt.gender}</div></div>
              <div><div class="text-xs text-slate-400">Blood Type</div><div class="font-semibold text-slate-900">${appt.bloodType}</div></div>
              <div class="col-span-2"><div class="text-xs text-slate-400">Phone</div><div class="font-semibold text-slate-900">${appt.phone}</div></div>
            </div>
          </div>

          <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
            <h3 class="text-sm font-bold text-[#0B2C52] border-b border-slate-100 pb-2">Visit Summary</h3>
            <div class="grid grid-cols-2 gap-3 text-sm">
              <div><div class="text-xs text-slate-400">Date</div><div class="font-semibold text-slate-900">${appt.date}</div></div>
              <div><div class="text-xs text-slate-400">Time Slot</div><div class="font-semibold text-slate-900">${appt.time}</div></div>
              <div><div class="text-xs text-slate-400">Clinic</div><div class="font-semibold text-slate-900">${d.room}</div></div>
              <div><div class="text-xs text-slate-400">Visit Type</div><div class="font-semibold text-slate-900">${appt.type}</div></div>
              <div class="col-span-2">
                <div class="text-xs text-slate-400">Patient Notes</div>
                <div class="text-xs text-slate-600 mt-0.5 bg-slate-50 p-2.5 rounded-xl">${appt.patientNotes || "No notes provided."}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-slate-200 p-6">
          <div class="flex items-center justify-between mb-4">
            <h3 class="text-base font-bold text-[#0B2C52]">Consultation & Visit Report</h3>
            ${appt.status === "completed" && !state.editingDocReport ? `<button type="button" id="doc-edit-report-btn" class="px-3.5 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">Edit Report</button>` : ""}
          </div>

          ${appt.status === "cancelled" ? `
            <div class="p-4 rounded-xl bg-rose-50 border border-rose-100 text-sm text-rose-700">
              This appointment was cancelled and has no consultation report.
            </div>
          ` : !canWriteRecord ? `
            <div class="space-y-4">
              <div class="p-4 rounded-xl bg-amber-50 border border-amber-200 text-sm text-amber-800">
                Payment is pending. You can write a visit report once reception confirms payment.
              </div>
              <button type="button" id="doc-cancel-appt-btn" class="px-4 py-2.5 rounded-xl border border-rose-200 text-rose-700 text-sm font-semibold hover:bg-rose-50 transition">Reject / Cancel Appointment</button>
            </div>
          ` : showForm ? `
            <form id="doc-visit-report-form" class="space-y-4">
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1.5">Diagnosis</label>
                <input type="text" id="dvr-diag" required value="${appt.diagnosis || ""}" placeholder="e.g. Controlled Essential Hypertension" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1.5">Prescribed Medications</label>
                <textarea id="dvr-meds" rows="2" placeholder="Medication, dosage, and duration..." class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20">${appt.medications || ""}</textarea>
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1.5">Doctor's Clinical Notes</label>
                <textarea id="dvr-notes" rows="3" placeholder="Examination findings and lifestyle recommendations..." class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20">${appt.doctorNotes || ""}</textarea>
              </div>
              <div class="flex flex-wrap items-center justify-between gap-3 pt-2">
                ${appt.status === "upcoming" ? `<button type="button" id="doc-cancel-appt-btn" class="px-4 py-2.5 rounded-xl border border-rose-200 text-rose-700 text-sm font-semibold hover:bg-rose-50 transition">Cancel Appointment</button>` : `<div></div>`}
                <div class="flex gap-2.5">
                  ${state.editingDocReport ? `<button type="button" data-confirm-discard id="doc-cancel-edit-report" class="px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancel</button>` : ""}
                  <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">
                    ${appt.status === "upcoming" ? "Save & Complete Visit" : "Update Report"}
                  </button>
                </div>
              </div>
            </form>
          ` : `
            <div class="space-y-4 text-sm">
              <div><div class="text-xs text-slate-400 font-medium">Diagnosis</div><div class="font-semibold text-slate-900 mt-1">${appt.diagnosis || "—"}</div></div>
              <div><div class="text-xs text-slate-400 font-medium">Prescribed Medications</div><div class="text-slate-700 mt-1">${appt.medications || "None"}</div></div>
              <div><div class="text-xs text-slate-400 font-medium">Doctor's Notes</div><div class="text-slate-700 mt-1">${appt.doctorNotes || "None"}</div></div>
              ${appt.followUp ? `<div><div class="text-xs text-slate-400 font-medium">Updated</div><div class="font-semibold text-[#1D63B8] mt-1">${appt.followUp}</div></div>` : ""}
            </div>
          `}
        </div>
      </div>
    `;
    }
  } else if (state.doctorTab === "notifications") {
    const list = state.docNotifFilter === "unread" ? state.doctorNotifications.filter(n => n.unread) : state.doctorNotifications;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Notifications</h1>
            <p class="text-sm text-slate-500 mt-0.5">Stay updated on new bookings, lab results, and schedule changes.</p>
          </div>
          <button type="button" id="doc-mark-all-read" class="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">Mark all as read</button>
        </div>
        <div class="flex gap-2">
          <button type="button" data-doc-notif-filter="all" class="px-4 py-1.5 rounded-xl text-xs font-semibold ${state.docNotifFilter === "all" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">All</button>
          <button type="button" data-doc-notif-filter="unread" class="px-4 py-1.5 rounded-xl text-xs font-semibold ${state.docNotifFilter === "unread" ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">Unread (${unreadCount})</button>
        </div>
        <div class="space-y-2.5">
          ${list.length ? list.map(n => `
            <button type="button" data-doc-read-notif="${n.id}" class="w-full text-left p-4 rounded-2xl border transition flex items-start justify-between gap-4 ${n.unread ? "bg-[#EAF2FC] border-blue-200" : "bg-white border-slate-200"}">
              <div class="flex items-start gap-3">
                <span class="w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${n.unread ? "bg-[#1D63B8]" : "bg-slate-300"}"></span>
                <div>
                  <div class="text-sm font-bold text-slate-900">${n.title}</div>
                  <div class="text-xs text-slate-600 mt-0.5">${n.body}</div>
                </div>
              </div>
              <span class="text-[11px] text-slate-400 whitespace-nowrap">${n.time}</span>
            </button>
          `).join("") : `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No unread notifications.</div>`}
        </div>
      </div>
    `;
  } else if (state.doctorTab === "settings") {
    const s = state.doctorSettings;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div>
          <h1 class="text-2xl font-bold text-[#0B2C52]">Settings</h1>
          <p class="text-sm text-slate-500 mt-0.5">Manage your clinic notification preferences and account security.</p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <h3 class="text-base font-bold text-slate-900">Notifications</h3>
            ${[
              { key: "smsReminders", title: "SMS Reminders", desc: "Receive SMS alerts for urgent schedule changes." },
              { key: "emailUpdates", title: "Email Updates", desc: "Daily clinic summary and lab upload alerts." },
              { key: "queueAlerts", title: "Queue Alerts", desc: "Notify when the next patient checks in." }
            ].map(item => `
              <div class="flex items-center justify-between gap-3 py-1">
                <div>
                  <div class="text-sm font-semibold text-slate-800">${item.title}</div>
                  <div class="text-xs text-slate-500">${item.desc}</div>
                </div>
                <input type="checkbox" data-doc-setting-toggle="${item.key}" ${s[item.key] ? "checked" : ""} class="w-4 h-4 accent-[#0B2C52] cursor-pointer" />
              </div>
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
            <div class="pt-2">
              <button type="button" data-doc-tab="change-password" class="doc-tab-btn w-full py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-[#0B2C52] hover:bg-slate-50 transition">Change Password</button>
            </div>
          </div>
        </div>
      </div>
    `;
  } else if (state.doctorTab === "change-password") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-xl">
        <div class="flex items-center gap-3">
          <button type="button" data-doc-tab="settings" class="doc-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Change Password</h1>
            <p class="text-sm text-slate-500">Update your Doctor Portal sign-in password.</p>
          </div>
        </div>
        <form id="doc-change-pass-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password</label>
            ${passwordInputHtml({ id: "dcp-current", attrs: "required" })}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">New Password</label>
            ${passwordInputHtml({ id: "dcp-new", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 mb-1.5">Confirm New Password</label>
            ${passwordInputHtml({ id: "dcp-confirm", attrs: 'required minlength="8"' })}
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-doc-tab="settings" class="doc-tab-btn px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Cancel</button>
            <button type="submit" class="px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Update Password</button>
          </div>
        </form>
      </div>
    `;
  }

  return portalShell({
    role: "doctor", roleLabel: "Doctor Portal", name: d.name, subtitle: `${d.specialty} · ${d.id}`,
    items: navItems, tabAttr: "data-doc-tab", tabClass: "doc-tab-btn", isActive: isTabActive,
    logoutId: "doc-logout-btn", body: mainBody
  });
}


function bindDoctorEvents() {
  // Doctor portal navigation & actions
  document.querySelectorAll(".doc-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => goDoctorTab(btn.dataset.docTab));
  });
  document.querySelectorAll("[data-doc-view-appt]").forEach(btn => {
    btn.addEventListener("click", () => goDoctorTab("appointment-details", { apptId: btn.dataset.docViewAppt, editingReport: false }));
  });
  document.querySelectorAll("[data-doc-appt-filter]").forEach(btn => {
    btn.addEventListener("click", () => goDoctorTab("appointments", { apptFilter: btn.dataset.docApptFilter }));
  });
  document.getElementById("doc-appt-search")?.addEventListener("input", (e) => {
    state.docApptSearch = e.target.value;
    renderApp();
    const el = document.getElementById("doc-appt-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.getElementById("doc-edit-profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const nameCheck = validateFullName(document.getElementById("dep-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const phoneCheck = validateEgyptianPhone(document.getElementById("dep-phone").value, { required: true });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const nidCheck = validateNationalId(document.getElementById("dep-nid")?.value || "", { required: false });
    if (nidCheck.error) { showToast(nidCheck.error, "error"); return; }
    const newEmail = document.getElementById("dep-email").value.trim();
    const emailChanged = newEmail.toLowerCase() !== state.user.email.toLowerCase();
    const currentPassword = document.getElementById("dep-current-pass").value;
    if (emailChanged && !currentPassword) {
      showToast("Enter your current password to change your email.", "error");
      return;
    }
    const specialtyVal = Number(document.getElementById("dep-specialty")?.value);
    if (!specialtyVal) {
      showToast("Please select a specialty.", "error");
      return;
    }
    const expVal = Number(document.getElementById("dep-exp")?.value || 0);
    if (Number.isNaN(expVal) || expVal < 0) {
      showToast("Years of experience cannot be negative.", "error");
      return;
    }
    const feeVal = Number(document.getElementById("dep-fee").value || 0);
    if (Number.isNaN(feeVal) || feeVal < 0) {
      showToast("Consultation fee cannot be negative.", "error");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Saving...");
    try {
      const me = await apiRequest("/api/accounts/me/", {
        method: "PATCH",
        body: {
          ...photoChanges(e.target),
          ...(emailChanged ? { email: newEmail, current_password: currentPassword } : {}),
          full_name: nameCheck.value,
          phone_number: phoneCheck.value,
          national_id: nidCheck.value,
          doctor_profile: {
            specialty: specialtyVal,
            clinical_interests: document.getElementById("dep-title").value.trim(),
            clinic: document.getElementById("dep-room").value.trim(),
            languages: document.getElementById("dep-langs").value.trim(),
            qualifications: document.getElementById("dep-qual").value.trim(),
            years_of_experience: expVal,
            consultation_fee: feeVal,
            bio: document.getElementById("dep-bio").value.trim(),
          },
        },
      });
      applyUserProfile(me);
      await loadPublicCatalog();
      showToast("Doctor profile updated");
      goDoctorTab("profile");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });
  async function saveDoctorScheduleToApi(btn = null, successMsg = "Weekly clinic schedule saved") {
    const windows = state.doctorSchedule
      .filter(s => s.active)
      .map(s => ({
        weekday: s.weekday,
        start_time: to24HourTime(s.start),
        end_time: to24HourTime(s.end),
        is_active: true,
      }));
    const firstActive = state.doctorSchedule.find(s => s.slotDuration);
    const durMins = parseInt(firstActive?.slotDuration || state.doctorProfile.slotDuration || 30, 10) || 30;
    if (btn) setButtonLoading(btn, true, "Saving...");
    try {
      if (durMins !== state.doctorProfile.slotDuration) {
        await apiRequest(`/api/doctors/${state.doctorProfile.rawId}/`, {
          method: "PATCH",
          body: { slot_duration_minutes: durMins },
        });
        state.doctorProfile.slotDuration = durMins;
      }
      const res = await apiRequest(`/api/doctors/${state.doctorProfile.rawId}/schedule/`, {
        method: "PUT",
        body: { windows },
      });
      const affected = res?.affected_appointments?.length || 0;
      showToast(affected ? `Schedule saved (${affected} existing appointments outside new hours)` : successMsg);
      loadPublicCatalog();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      if (btn) setButtonLoading(btn, false);
    }
  }
  document.querySelectorAll("[data-toggle-day]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const item = state.doctorSchedule.find(s => s.day === btn.dataset.toggleDay);
      if (item) item.active = !item.active;
      renderApp();
      await saveDoctorScheduleToApi(null, "Schedule updated");
    });
  });
  document.querySelectorAll("[data-edit-day]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.editingScheduleDay = btn.dataset.editDay;
      renderApp();
    });
  });
  document.getElementById("doc-cancel-day-edit")?.addEventListener("click", () => {
    state.editingScheduleDay = null;
    renderApp();
  });
  document.getElementById("doc-edit-day-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const startRaw = document.getElementById("sched-start").value;
    const endRaw = document.getElementById("sched-end").value;
    const dur = document.getElementById("sched-dur").value;
    if (!startRaw || !endRaw || endRaw <= startRaw) {
      showToast("End time must be after start time.", "error");
      return;
    }
    const item = state.doctorSchedule.find(s => s.day === state.editingScheduleDay);
    if (item) {
      item.start = to12HourTime(startRaw);
      item.end = to12HourTime(endRaw);
      item.active = true;
    }
    state.doctorSchedule.forEach(s => { s.slotDuration = dur; });
    state.editingScheduleDay = null;
    const submitBtn = e.target.querySelector('[type="submit"]');
    await saveDoctorScheduleToApi(submitBtn, "Weekly clinic schedule saved");
    renderApp();
  });
  document.getElementById("doc-save-schedule-btn")?.addEventListener("click", async (e) => {
    await saveDoctorScheduleToApi(e.currentTarget, "Weekly clinic schedule saved");
  });
  document.getElementById("doc-edit-report-btn")?.addEventListener("click", () => {
    state.editingDocReport = true;
    renderApp();
  });
  document.getElementById("doc-cancel-edit-report")?.addEventListener("click", () => {
    state.editingDocReport = false;
    renderApp();
  });
  document.getElementById("doc-visit-report-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const appt = state.doctorAppointments.find(a => a.id === state.selectedDocApptId);
    if (!appt?.rawId) return;
    const diag = document.getElementById("dvr-diag").value.trim();
    if (!diag) {
      showToast("Please enter a valid diagnosis.", "error");
      return;
    }
    const wasConfirmed = appt.backendStatus === "confirmed";
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Saving...");
    try {
      await apiRequest(`/api/appointments/${appt.rawId}/record/`, {
        method: "PUT",
        body: {
          diagnosis: diag,
          prescription: document.getElementById("dvr-meds").value.trim(),
          notes: document.getElementById("dvr-notes").value.trim(),
        },
      });
      if (wasConfirmed) {
        await apiRequest(`/api/appointments/${appt.rawId}/complete/`, { method: "POST" });
      }
      state.editingDocReport = false;
      showToast(wasConfirmed ? "Visit report saved & appointment completed" : "Visit report updated");
      await loadPortalDataForRole("doctor");
      await loadAppointmentDetail(appt.rawId, "doctor");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });
  document.getElementById("doc-cancel-appt-btn")?.addEventListener("click", () => {
    confirmCancelAppointment(state.doctorAppointments.find(a => a.id === state.selectedDocApptId) || state.doctorAppointments[0]);
  });
  document.querySelectorAll("[data-doc-notif-filter]").forEach(btn => {
    btn.addEventListener("click", () => {
      state.docNotifFilter = btn.dataset.docNotifFilter;
      renderApp();
    });
  });
  document.getElementById("doc-mark-all-read")?.addEventListener("click", async () => {
    try {
      await apiRequest("/api/notifications/read-all/", { method: "POST" });
      state.doctorNotifications.forEach(n => { n.unread = false; });
      showToast("All notifications marked as read");
      renderApp();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-doc-read-notif]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const item = state.doctorNotifications.find(n => n.id === btn.dataset.docReadNotif);
      if (item?.unread) {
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
  document.querySelectorAll("[data-doc-setting-toggle]").forEach(chk => {
    chk.addEventListener("change", async () => {
      const key = chk.dataset.docSettingToggle;
      chk.disabled = true;
      try {
        await apiRequest("/api/accounts/me/", {
          method: "PATCH",
          body: { preferences: { [key]: chk.checked } },
        });
        state.doctorSettings[key] = chk.checked;
        showToast("Preference updated");
      } catch (err) {
        chk.checked = !chk.checked;
        showToast(err.message, "error");
      } finally {
        chk.disabled = false;
      }
    });
  });
  document.getElementById("doc-change-pass-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cp = document.getElementById("dcp-current").value;
    const np = document.getElementById("dcp-new").value;
    const conf = document.getElementById("dcp-confirm").value;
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
      showToast("Password updated successfully");
      goDoctorTab("settings");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });

}

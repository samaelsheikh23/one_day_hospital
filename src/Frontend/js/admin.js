// =========================================================================
// ADMIN PORTAL (Dashboard, Users, Doctors, Appointments, Payments, Reports, Roles, Notifications, System Settings, Admin Profile)
// =========================================================================
function renderAdminPortal() {
  if (!state.user || state.user.role !== "admin") {
    return renderLoadingState("Loading admin portal...");
  }
  const adm = state.adminProfile;
  const unreadCount = state.adminNotifications.filter(n => n.unread).length;

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: "layout-dashboard" },
    { id: "users", label: "Users", icon: "users" },
    { id: "doctors", label: "Doctors", icon: "stethoscope" },
    { id: "appointments", label: "Appointments", icon: "calendar-check-2" },
    { id: "payments", label: "Payments", icon: "credit-card" },
    { id: "reports", label: "Reports", icon: "bar-chart-3" },
    { id: "roles", label: "Roles & Permissions", icon: "shield-check" },
    { id: "notifications", label: "Notifications", icon: "bell", badge: unreadCount },
    { id: "system-settings", label: "System Settings", icon: "sliders-horizontal" },
    { id: "admin-profile", label: "Admin Profile", icon: "user-cog" }
  ];

  const isTabActive = (id) => {
    if (id === "users" && ["user-profile", "add-user", "edit-user"].includes(state.adminTab)) return true;
    if (id === "appointments" && state.adminTab === "appointment-details") return true;
    if (id === "system-settings" && state.adminTab === "edit-system-settings") return true;
    if (id === "admin-profile" && ["change-password", "edit-admin-profile"].includes(state.adminTab)) return true;
    return state.adminTab === id;
  };

  const roleBadge = (r) => {
    if (r === "Admin") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#0B2C52] text-white">Admin</span>`;
    if (r === "Doctor") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 text-[#1D63B8]">Doctor</span>`;
    if (r === "Receptionist") return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700">Receptionist</span>`;
    return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700">Patient</span>`;
  };

  const statusBadge = (st) => {
    const s = st.toLowerCase();
    if (["upcoming", "paid", "active"].includes(s)) return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700">${st}</span>`;
    if (["pending"].includes(s)) return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700">${st}</span>`;
    if (["completed"].includes(s)) return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 text-[#1D63B8]">${st}</span>`;
    return `<span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-50 text-rose-700">${st}</span>`;
  };

  let mainBody = "";

  if (state.loading.portal) {
    mainBody = renderLoadingState("Loading hospital administration data...");
  } else if (state.errors.portal) {
    mainBody = renderErrorBanner(state.errors.portal, "data-retry-portal");
  } else if (state.adminTab === "dashboard") {
    const dash = state.adminDashboard || {};
    const st = dash.stats || {};
    const todayCounts = dash.today || { total: 0, pending: 0, confirmed: 0, completed: 0, cancelled: 0 };
    const totalRev = Number(st.revenue_this_month ?? state.adminPayments.filter(p => p.status === "Paid").reduce((s, p) => s + p.amount, 0));
    const rawDays = dash.last_7_days || [];
    const maxDayVal = Math.max(1, ...rawDays.map(d => d.scheduled || 0));
    const weekBars = rawDays.map(d => {
      const dtObj = new Date(`${d.date}T12:00:00`);
      const label = Number.isNaN(dtObj.getTime()) ? d.date : dtObj.toLocaleDateString("en-US", { weekday: "short" });
      const val = d.scheduled || 0;
      return { label, val, h: `${Math.max(8, Math.round((val / maxDayVal) * 100))}%` };
    });
    const weekTotal = weekBars.reduce((s, b) => s + b.val, 0);
    const todayTotal = Math.max(1, todayCounts.total || 0);
    const pctConfirmed = Math.round(((todayCounts.confirmed || 0) / todayTotal) * 100);
    const pctCompleted = Math.round(((todayCounts.completed || 0) / todayTotal) * 100);
    const pctCancelled = Math.round(((todayCounts.cancelled || 0) / todayTotal) * 100);
    mainBody = `
      <div class="space-y-6 fade-in">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Hospital Overview</h1>
            <p class="text-sm text-slate-500 mt-0.5">Real-time operational summary for One Day Hospital · Damanhour</p>
          </div>
          <div class="flex gap-2.5">
            <button type="button" data-adm-tab="add-user" class="adm-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70] transition">+ Add User</button>
            <button type="button" data-adm-tab="reports" class="adm-tab-btn px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50 transition">View Reports</button>
          </div>
        </div>

        <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Total Patients</div>
            <div class="text-2xl font-bold text-slate-900 mt-1">${st.total_patients ?? 0}</div>
            <div class="text-[11px] text-emerald-600 font-semibold mt-1">+${st.new_patients_this_month ?? 0} this month</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Active Doctors</div>
            <div class="text-2xl font-bold text-slate-900 mt-1">${st.doctors ?? DOCTORS.length}</div>
            <div class="text-[11px] text-[#1D63B8] font-semibold mt-1">Across ${SPECIALTIES.length} specialties</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Month Appointments</div>
            <div class="text-2xl font-bold text-slate-900 mt-1">${st.appointments_this_month ?? state.doctorAppointments.length}</div>
            <div class="text-[11px] text-emerald-600 font-semibold mt-1">${todayCounts.total || 0} scheduled today</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Monthly Revenue</div>
            <div class="text-2xl font-bold text-[#0B2C52] mt-1">EGP ${totalRev.toLocaleString()}</div>
            <div class="text-[11px] text-slate-500 mt-1">${st.payments_this_month ?? 0} settled invoices</div>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-5 sm:p-6">
            <div class="flex items-center justify-between mb-5">
              <div>
                <h3 class="text-base font-bold text-slate-900">Last 7 Days Appointments</h3>
                <p class="text-xs text-slate-500">Outpatient visits volume</p>
              </div>
              <span class="px-2.5 py-1 rounded-full bg-[#EAF2FC] text-[#0B2C52] text-[11px] font-semibold">${weekTotal} Total</span>
            </div>
            <div class="h-44 flex items-end justify-between gap-3 pt-4 px-2 border-b border-slate-100">
              ${weekBars.length ? weekBars.map(b => `
                <div class="flex-1 flex flex-col items-center gap-2 h-full justify-end">
                  <span class="text-[11px] font-bold text-slate-600">${b.val}</span>
                  <div class="w-full max-w-[40px] rounded-t-xl bg-[#0B2C52] hover:bg-[#1D63B8] transition" style="height:${b.h}"></div>
                </div>
              `).join("") : `<div class="w-full text-center text-xs text-slate-400 self-center">No activity data</div>`}
            </div>
            <div class="flex justify-between gap-3 px-2 pt-2 text-xs font-semibold text-slate-500">
              ${weekBars.map(b => `<div class="flex-1 text-center">${b.label}</div>`).join("")}
            </div>
          </div>

          <div class="space-y-4">
            <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
              <h3 class="text-sm font-bold text-slate-900">Today's Status Breakdown</h3>
              <div class="space-y-2.5 text-xs">
                <div>
                  <div class="flex justify-between mb-1"><span class="text-slate-600">Confirmed</span><span class="font-bold text-slate-900">${pctConfirmed}%</span></div>
                  <div class="h-2 rounded-full bg-slate-100 overflow-hidden"><div class="h-full bg-[#1D63B8]" style="width:${pctConfirmed}%"></div></div>
                </div>
                <div>
                  <div class="flex justify-between mb-1"><span class="text-slate-600">Completed</span><span class="font-bold text-slate-900">${pctCompleted}%</span></div>
                  <div class="h-2 rounded-full bg-slate-100 overflow-hidden"><div class="h-full bg-emerald-500" style="width:${pctCompleted}%"></div></div>
                </div>
                <div>
                  <div class="flex justify-between mb-1"><span class="text-slate-600">Cancelled</span><span class="font-bold text-slate-900">${pctCancelled}%</span></div>
                  <div class="h-2 rounded-full bg-slate-100 overflow-hidden"><div class="h-full bg-rose-500" style="width:${pctCancelled}%"></div></div>
                </div>
              </div>
            </div>

            <div class="bg-[#EAF2FC] rounded-2xl border border-blue-100 p-5 space-y-2.5">
              <h3 class="text-sm font-bold text-[#0B2C52]">Quick Actions</h3>
              <div class="grid grid-cols-2 gap-2">
                <button type="button" data-adm-tab="users" class="adm-tab-btn py-2 px-3 rounded-xl bg-white text-[#0B2C52] text-xs font-semibold hover:bg-blue-50">Manage Users</button>
                <button type="button" data-adm-tab="payments" class="adm-tab-btn py-2 px-3 rounded-xl bg-white text-[#0B2C52] text-xs font-semibold hover:bg-blue-50">Payments</button>
                <button type="button" data-adm-tab="roles" class="adm-tab-btn py-2 px-3 rounded-xl bg-white text-[#0B2C52] text-xs font-semibold hover:bg-blue-50">Permissions</button>
                <button type="button" data-adm-tab="system-settings" class="adm-tab-btn py-2 px-3 rounded-xl bg-white text-[#0B2C52] text-xs font-semibold hover:bg-blue-50">Settings</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "users") {
    const q = state.adminUserSearch.trim().toLowerCase();
    const filtered = state.adminUsers.filter(u => {
      const matchRole = state.adminUserRoleFilter === "all" || u.role === state.adminUserRoleFilter;
      const matchQ = !q || matchesDisplayText(q, u.name) || u.email.toLowerCase().includes(q) || u.phone.toLowerCase().includes(q) || (u.displayId || "").toLowerCase().includes(q);
      return matchRole && matchQ;
    });
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Users Management</h1>
            <p class="text-sm text-slate-500 mt-0.5">Search, filter, create, and manage hospital accounts.</p>
          </div>
          <button type="button" data-adm-tab="add-user" class="adm-tab-btn px-4 py-2.5 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">+ Add User</button>
        </div>

        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex flex-wrap gap-2">
            ${["all", "Patient", "Doctor", "Receptionist", "Admin"].map(r => `
              <button type="button" data-adm-user-role="${r}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold transition ${state.adminUserRoleFilter === r ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"}">${r === "all" ? "All Users" : r + "s"}</button>
            `).join("")}
          </div>
          <div class="relative w-full sm:w-64">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
            <input type="text" id="adm-user-search" value="${state.adminUserSearch}" placeholder="Search name, email, phone..." class="w-full pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-[#0B2C52]/20" />
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                  <th class="py-3.5 px-5">User</th>
                  <th class="py-3.5 px-4">Phone</th>
                  <th class="py-3.5 px-4">Role</th>
                  <th class="py-3.5 px-4">Status</th>
                  <th class="py-3.5 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 text-sm">
                ${filtered.length ? filtered.map(u => `
                  <tr class="hover:bg-slate-50/70 transition">
                    <td class="py-3.5 px-5">
                      <div class="font-semibold text-slate-900">${u.name}</div>
                      <div class="text-xs text-slate-500">${u.email}</div>
                    </td>
                    <td class="py-3.5 px-4 text-slate-600 text-xs">${u.phone}</td>
                    <td class="py-3.5 px-4">${roleBadge(u.role)}</td>
                    <td class="py-3.5 px-4">${statusBadge(u.status)}</td>
                    <td class="py-3.5 px-5 text-right">
                      <button type="button" data-adm-view-user="${u.id}" class="px-3 py-1.5 rounded-lg bg-[#EAF2FC] text-[#0B2C52] text-xs font-semibold hover:bg-blue-100">View</button>
                    </td>
                  </tr>
                `).join("") : `<tr><td colspan="5" class="py-8 text-center text-sm text-slate-500">No users found.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "user-profile") {
    const u = state.adminUsers.find(x => x.id === state.selectedAdminUserId) || state.adminUsers[0];
    mainBody = u ? `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <button type="button" data-adm-tab="users" class="adm-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
            <div>
              <h1 class="text-2xl font-bold text-[#0B2C52]">User Profile</h1>
              <p class="text-sm text-slate-500">Account ID: ${u.displayId || u.id}</p>
            </div>
          </div>
          <div class="flex gap-2">
            <button type="button" data-adm-tab="edit-user" class="adm-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">Edit User</button>
            ${u.role !== "Admin" ? `<button type="button" id="adm-delete-user-btn" class="px-4 py-2 rounded-xl border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-50">Delete User</button>` : ""}
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div class="flex items-center gap-4 pb-5 border-b border-slate-100">
            <div class="w-14 h-14 rounded-full bg-[#0B2C52] text-white font-bold flex items-center justify-center text-lg">${u.name.split(" ").map(n => n[0]).join("").slice(0, 2).toUpperCase()}</div>
            <div>
              <div class="flex items-center gap-2.5">
                <h2 class="text-xl font-bold text-slate-900">${u.name}</h2>
                ${roleBadge(u.role)}
              </div>
              <p class="text-xs text-slate-500 mt-1">${u.email}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-5 text-sm">
            <div><div class="text-xs text-slate-400">Phone</div><div class="font-semibold text-slate-900 mt-1">${u.phone}</div></div>
            <div><div class="text-xs text-slate-400">National ID</div><div class="font-semibold text-slate-900 mt-1">${escapeHtml(u.nationalId || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Location</div><div class="font-semibold text-slate-900 mt-1">${u.governorate}</div></div>
            <div><div class="text-xs text-slate-400">Joined Date</div><div class="font-semibold text-slate-900 mt-1">${u.joined}</div></div>
            <div><div class="text-xs text-slate-400">Account Status</div><div class="mt-1">${statusBadge(u.status)}</div></div>
          </div>
        </div>
      </div>
    ` : renderErrorBanner("User not found.");
  } else if (state.adminTab === "add-user" || state.adminTab === "edit-user") {
    const isEdit = state.adminTab === "edit-user";
    const u = isEdit ? (state.adminUsers.find(x => x.id === state.selectedAdminUserId) || state.adminUsers[0]) : { name: "", email: "", phone: "", role: state.adminUserDefaultRole || "Patient", status: "Active", governorate: "Beheira" };
    mainBody = `
      <div class="space-y-5 fade-in max-w-3xl">
        <div class="flex items-center gap-3">
          <button type="button" data-adm-tab="${isEdit ? "user-profile" : "users"}" class="adm-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">${isEdit ? "Edit User Profile" : "Add New User"}</h1>
            <p class="text-sm text-slate-500">${isEdit ? "Update user account details and role." : "Create a new patient, doctor, or staff account."}</p>
          </div>
        </div>
        <form id="adm-user-form" data-mode="${isEdit ? "edit" : "add"}" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-4">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label>
              <input type="text" id="auf-name" required value="${escapeHtml(u.name || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Email Address</label>
              <input type="email" id="auf-email" ${!isEdit || u.email ? "required" : ""} placeholder="Enter email address" value="${escapeHtml(u.email)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Phone Number</label>
              <input type="tel" id="auf-phone" ${!isEdit || u.phone !== "—" ? "required" : ""} maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(u.phone === "—" ? "" : u.phone)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">National ID (14 digits)</label>
              <input type="text" id="auf-nid" maxlength="14" inputmode="numeric" placeholder="14-digit Egyptian National ID" value="${escapeHtml(u.nationalId || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Role</label>
              <select id="auf-role" ${isEdit && ["Doctor", "Patient"].includes(u.role) ? "disabled" : ""} class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white disabled:bg-slate-100">
                ${["Patient", "Doctor", "Receptionist", "Admin"].map(r => `<option value="${r}" ${u.role === r ? "selected" : ""}>${r}</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Work Location / Governorate</label>
              <input type="text" id="auf-gov" list="auf-gov-list" value="${escapeHtml(u.governorate || "Beheira")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white" />
              <datalist id="auf-gov-list">
                ${GOVERNORATES.map(g => `<option value="${g}">`).join("")}
              </datalist>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Status</label>
              <select id="auf-status" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                ${["Active", "Inactive", "Suspended"].map(st => `<option value="${st}" ${u.status === st ? "selected" : ""}>${st}</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">${isEdit ? "New Password (optional)" : "Initial Password"} <span class="text-slate-400 font-normal">${isEdit ? "(leave blank to keep current)" : "(optional; blank sends invite)"}</span></label>
              ${passwordInputHtml({ id: "auf-password", attrs: 'autocomplete="new-password" minlength="8"', placeholder: isEdit ? "Leave blank to keep current password" : "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}
            </div>
            ${(() => {
              const docRec = isEdit && u.role === "Doctor" ? DOCTORS.find(x => x.rawId === u.rawId) : null;
              return `
                <div id="auf-doctor-fields" class="${u.role === "Doctor" ? "" : "hidden"} sm:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 mb-1.5">Doctor Specialty</label>
                    <select id="auf-doc-spec" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                      ${SPECIALTIES.map(sp => `<option value="${sp.rawId}" ${docRec && String(sp.rawId) === String(docRec.specialtyId) ? "selected" : ""}>${sp.name}</option>`).join("")}
                    </select>
                  </div>
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 mb-1.5">Consultation Fee (EGP)</label>
                    <input type="number" id="auf-doc-fee" value="${docRec ? docRec.fee : 250}" min="0" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" />
                  </div>
                </div>
              `;
            })()}
          </div>
          <div class="flex justify-end gap-3 pt-3">
            <button type="button" data-confirm-discard data-adm-tab="${isEdit ? "user-profile" : "users"}" class="adm-tab-btn px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">${isEdit ? "Save Changes" : "Create User"}</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.adminTab === "doctors") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Doctors Directory</h1>
            <p class="text-sm text-slate-500 mt-0.5">Click any doctor card to view their appointments.</p>
          </div>
          <button type="button" data-adm-tab="add-user" data-adm-default-role="Doctor" class="adm-tab-btn px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">+ Add Doctor</button>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          ${DOCTORS.map(doc => {
            const docState = doc.userStatus !== "active" ? capitalize(doc.userStatus) : (doc.approvalStatus !== "approved" ? capitalize(doc.approvalStatus) : "Active");
            const docStateCls = docState === "Active" ? "text-emerald-600" : (docState === "Pending" ? "text-amber-600" : "text-rose-600");
            return `
            <div role="button" tabindex="0" data-adm-doc-appts="${doc.id}" class="adm-doc-card cursor-pointer hover-card bg-white rounded-2xl border border-slate-200 p-5 flex flex-col justify-between gap-3">
              <div>
                <div class="flex items-center justify-between gap-2">
                  <span class="px-2.5 py-0.5 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-[11px] font-semibold">${doc.specialty}</span>
                  <span class="text-xs font-bold text-slate-700">${doc.fee} EGP</span>
                </div>
                <h3 class="text-base font-bold text-slate-900 mt-2.5">${doc.name}</h3>
                <p class="text-xs text-slate-500 mt-0.5">${doc.title}</p>
                <div class="text-xs text-slate-600 mt-3 space-y-1">
                  <div><span class="text-slate-400">Clinic:</span> ${doc.room}</div>
                  <div><span class="text-slate-400">Experience:</span> ${doc.experience}</div>
                </div>
              </div>
              <div class="pt-3 border-t border-slate-100 flex justify-between items-center text-xs">
                <span class="${docStateCls} font-semibold">${docState}</span>
                <span class="text-[#1D63B8] font-semibold">View Queue →</span>
              </div>
            </div>
          `;}).join("")}
        </div>
      </div>
    `;
  } else if (state.adminTab === "appointments") {
    const allAppts = state.doctorAppointments;
    const selectedDoc = state.adminApptDoctorId ? DOCTORS.find(d => d.id === state.adminApptDoctorId) : null;
    const q = state.adminApptSearch.trim().toLowerCase();
    const filtered = allAppts.filter(a => {
      const matchDoc = !state.adminApptDoctorId || a.doctorId === state.adminApptDoctorId;
      const matchSt = state.adminApptFilter === "all" || a.status === state.adminApptFilter;
      const matchQ = !q || matchesDisplayText(q, a.patientName) || a.id.toLowerCase().includes(q) || (a.patientId || "").toLowerCase().includes(q) || matchesDisplayText(q, a.doctorName);
      return matchDoc && matchSt && matchQ;
    });
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">${selectedDoc ? escapeHtml(selectedDoc.name) : "All Appointments"}</h1>
            <p class="text-sm text-slate-500 mt-0.5">${selectedDoc ? `Showing appointments for ${escapeHtml(selectedDoc.name)} (${escapeHtml(selectedDoc.specialty)}).` : "Monitor and manage outpatient bookings across all departments."}</p>
          </div>
          <div class="relative w-full sm:w-64">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
            <input type="text" id="adm-appt-search" value="${state.adminApptSearch}" placeholder="Search patient or ID..." class="w-full pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
          </div>
        </div>
        ${selectedDoc ? `
          <div class="bg-[#EAF2FC] border border-blue-200 rounded-2xl px-4 py-3 flex flex-wrap items-center justify-between gap-3">
            <div class="text-xs sm:text-sm font-medium text-[#0B2C52]">
              Showing appointments for <span class="font-bold">${escapeHtml(selectedDoc.name)}</span>
            </div>
            <button type="button" id="adm-clear-doc-filter" class="px-3.5 py-1.5 rounded-xl bg-white border border-blue-200 text-xs font-semibold text-[#0B2C52] hover:bg-blue-50 transition">Show All Doctors</button>
          </div>
        ` : ""}
        <div class="flex flex-wrap gap-2">
          ${["all", "upcoming", "completed", "cancelled"].map(f => `
            <button type="button" data-adm-appt-filter="${f}" class="px-4 py-1.5 rounded-xl text-xs font-semibold capitalize ${state.adminApptFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f}</button>
          `).join("")}
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                  <th class="py-3.5 px-5">ID & Patient</th>
                  <th class="py-3.5 px-4">Doctor</th>
                  <th class="py-3.5 px-4">Date & Time</th>
                  <th class="py-3.5 px-4">Type</th>
                  <th class="py-3.5 px-4">Status</th>
                  <th class="py-3.5 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 text-sm">
                ${filtered.length ? filtered.map(a => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="py-3.5 px-5">
                      <div class="font-semibold text-slate-900">${escapeHtml(a.patientName)}</div>
                      <div class="text-xs text-slate-500">${escapeHtml(a.id)} · ${escapeHtml(a.patientId)}</div>
                    </td>
                    <td class="py-3.5 px-4 text-xs font-medium text-slate-700">${escapeHtml(a.doctorName || "—")}</td>
                    <td class="py-3.5 px-4 text-xs text-slate-700">${a.date} · ${a.time}</td>
                    <td class="py-3.5 px-4 text-xs text-slate-600">${a.type}</td>
                    <td class="py-3.5 px-4">${statusBadge(a.status)}</td>
                    <td class="py-3.5 px-5 text-right">
                      ${a.status === "upcoming" ? `<button type="button" data-adm-cancel-appt="${a.id}" class="px-3 py-1 rounded-lg border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-50">Cancel</button>` : `<span class="text-xs text-slate-400">—</span>`}
                    </td>
                  </tr>
                `).join("") : `
                  <tr>
                    <td colspan="6" class="py-8 px-5 text-center text-sm text-slate-500">${selectedDoc ? "No appointments found for this doctor." : "No appointments match this filter."}</td>
                  </tr>
                `}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "payments") {
    const q = state.adminPaySearch.trim().toLowerCase();
    const filtered = state.adminPayments.filter(p => {
      const matchSt = state.adminPayFilter === "all" || p.status === state.adminPayFilter;
      const matchQ = !q || matchesDisplayText(q, p.patient) || p.id.toLowerCase().includes(q);
      return matchSt && matchQ;
    });
    const sumObj = state.adminPaymentsSummary;
    const paidSum = sumObj?.total_revenue != null ? Number(sumObj.total_revenue) : state.adminPayments.filter(p => p.status === "Paid").reduce((s, p) => s + p.amount, 0);
    const pendingSum = sumObj?.outstanding_amount != null ? Number(sumObj.outstanding_amount) : state.adminPayments.filter(p => p.status === "Pending").reduce((s, p) => s + p.amount, 0);
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Payments & Billing</h1>
            <p class="text-sm text-slate-500 mt-0.5">Track outpatient invoices, payment methods, and refunds.</p>
          </div>
          <button type="button" id="adm-export-payments" class="px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">Export CSV</button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div class="bg-[#EAF2FC] rounded-2xl border border-blue-100 p-4">
            <div class="text-xs text-slate-600 font-medium">Collected This Month</div>
            <div class="text-2xl font-bold text-[#0B2C52] mt-1">EGP ${paidSum.toLocaleString()}</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Pending Invoices</div>
            <div class="text-2xl font-bold text-amber-600 mt-1">EGP ${pendingSum.toLocaleString()}</div>
          </div>
          <div class="bg-white rounded-2xl border border-slate-200 p-4">
            <div class="text-xs text-slate-500 font-medium">Total Transactions</div>
            <div class="text-2xl font-bold text-slate-900 mt-1">${state.adminPayments.length}</div>
          </div>
        </div>
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex gap-2">
            ${["all", "Paid", "Pending", "Refunded"].map(f => `
              <button type="button" data-adm-pay-filter="${f}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold ${state.adminPayFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f === "all" ? "All" : f}</button>
            `).join("")}
          </div>
          <input type="text" id="adm-pay-search" value="${state.adminPaySearch}" placeholder="Search invoice or patient..." class="w-full sm:w-64 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-sm" />
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                  <th class="py-3.5 px-5">Invoice</th>
                  <th class="py-3.5 px-4">Patient</th>
                  <th class="py-3.5 px-4">Department</th>
                  <th class="py-3.5 px-4">Amount</th>
                  <th class="py-3.5 px-4">Method</th>
                  <th class="py-3.5 px-5">Status</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 text-sm">
                ${filtered.map(p => `
                  <tr class="hover:bg-slate-50/70">
                    <td class="py-3.5 px-5 font-semibold text-[#0B2C52]">${p.id}</td>
                    <td class="py-3.5 px-4 text-slate-900">${p.patient}</td>
                    <td class="py-3.5 px-4 text-xs text-slate-600">${p.service}</td>
                    <td class="py-3.5 px-4 font-bold text-slate-900">${p.amount} EGP</td>
                    <td class="py-3.5 px-4 text-xs text-slate-600">${p.method}</td>
                    <td class="py-3.5 px-5">${statusBadge(p.status)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "reports") {
    const tabs = [
      { id: "departments", label: "Departments Report" },
      { id: "payments", label: "Payments Report" },
      { id: "patients", label: "Patients Report" },
      { id: "appointments", label: "Appointments Report" }
    ];
    const rep = state.adminReportData;
    const cols = rep?.columns || ["Department", "Appointments", "Completed", "Cancelled", "Revenue (EGP)"];
    const rows = rep?.rows || [];
    mainBody = `
      <div class="space-y-5 fade-in max-w-5xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Hospital Reports</h1>
            <p class="text-sm text-slate-500 mt-0.5">Analytical summaries across departments, patients, and revenue.</p>
          </div>
          <button type="button" id="adm-export-report" class="px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70]">Download Report</button>
        </div>
        <div class="flex flex-wrap gap-2">
          ${tabs.map(t => `
            <button type="button" data-adm-report-tab="${t.id}" class="px-4 py-2 rounded-xl text-xs font-semibold ${state.adminReportTab === t.id ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${t.label}</button>
          `).join("")}
        </div>
        ${state.loading.reports ? renderLoadingState("Generating report...") : state.errors.reports ? renderErrorBanner(state.errors.reports, `data-adm-report-tab="${state.adminReportTab}"`) : `
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-sm">
              <thead>
                <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                  ${cols.map(c => `<th class="py-3.5 px-4">${c}</th>`).join("")}
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${rows.length ? rows.map(r => `
                  <tr class="hover:bg-slate-50/70">
                    ${r.map((cell, idx) => `<td class="py-3.5 px-4 ${idx === 0 ? "font-semibold text-slate-900" : "text-slate-600"}">${cell}</td>`).join("")}
                  </tr>
                `).join("") : `<tr><td colspan="${cols.length}" class="py-8 text-center text-sm text-slate-500">No report rows for this period.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
        `}
      </div>
    `;
  } else if (state.adminTab === "roles") {
    const meta = state.rolePermissionsMeta || {
      roles: ["admin", "doctor", "receptionist", "patient"],
      resources: Object.keys(state.adminPermissions.doctor || {}),
      actions: ["view", "create", "edit", "delete"],
    };
    const activeRoleKey = (state.adminRoleTab || "doctor").toLowerCase();
    const perms = state.adminPermissions[activeRoleKey] || {};
    const isAdminRole = activeRoleKey === "admin";
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Roles & Permissions</h1>
            <p class="text-sm text-slate-500 mt-0.5">Configure module-level access control for each hospital role.</p>
          </div>
          <button type="button" id="adm-save-perms" ${isAdminRole ? "disabled" : ""} class="px-4 py-2 rounded-xl bg-[#0B2C52] text-white text-xs font-semibold hover:bg-[#103D70] disabled:opacity-50">Save Permissions</button>
        </div>
        <div class="flex flex-wrap gap-2">
          ${meta.roles.map(r => `
            <button type="button" data-adm-role-tab="${r}" class="px-4 py-2 rounded-xl text-xs font-semibold capitalize ${activeRoleKey === r ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${capitalize(r)}</button>
          `).join("")}
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 overflow-hidden">
          <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm">
            <thead>
              <tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase">
                <th class="py-3.5 px-5">Module</th>
                ${meta.actions.map(act => `<th class="py-3.5 px-4 text-center capitalize">${act}</th>`).join("")}
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${Object.entries(perms).map(([mod, p]) => `
                <tr class="hover:bg-slate-50/70">
                  <td class="py-3.5 px-5 font-semibold text-slate-900 capitalize">${mod.replace(/_/g, " ")}</td>
                  ${meta.actions.map(act => `
                    <td class="py-3.5 px-4 text-center">
                      <input type="checkbox" data-adm-perm="${mod}::${act}" ${p[act] ? "checked" : ""} ${isAdminRole ? "disabled" : ""} class="w-4 h-4 accent-[#0B2C52] cursor-pointer disabled:opacity-60" />
                    </td>
                  `).join("")}
                </tr>
              `).join("")}
            </tbody>
          </table>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "notifications") {
    const list = state.adminNotifications.filter(n => {
      if (state.adminNotifFilter === "all") return true;
      if (state.adminNotifFilter === "unread") return n.unread;
      return n.category === state.adminNotifFilter;
    });
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Admin Notifications</h1>
            <p class="text-sm text-slate-500 mt-0.5">System alerts, billing updates, and user activity.</p>
          </div>
          <button type="button" id="adm-mark-all-read" class="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">Mark all as read</button>
        </div>
        <div class="flex flex-wrap gap-2">
          ${["all", "unread", "Booking", "Payment", "Schedule", "System"].map(f => `
            <button type="button" data-adm-notif-filter="${f}" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold capitalize ${state.adminNotifFilter === f ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-600"}">${f}</button>
          `).join("")}
        </div>
        <div class="space-y-2.5">
          ${list.length ? list.map(n => `
            <button type="button" data-adm-read-notif="${n.id}" class="w-full text-left p-4 rounded-2xl border transition flex items-start justify-between gap-4 ${n.unread ? "bg-[#EAF2FC] border-blue-200" : "bg-white border-slate-200"}">
              <div class="flex items-start gap-3">
                <span class="w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${n.unread ? "bg-[#1D63B8]" : "bg-slate-300"}"></span>
                <div>
                  <div class="text-sm font-bold text-slate-900">${n.title}</div>
                  <div class="text-xs text-slate-600 mt-0.5">${n.body}</div>
                </div>
              </div>
              <span class="text-[11px] text-slate-400 whitespace-nowrap">${n.time}</span>
            </button>
          `).join("") : `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No notifications in this category.</div>`}
        </div>
      </div>
    `;
  } else if (state.adminTab === "system-settings") {
    const ss = state.adminSystemSettings;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div>
          <h1 class="text-2xl font-bold text-[#0B2C52]">System Settings</h1>
          <p class="text-sm text-slate-500 mt-0.5">Manage website configuration, contact details, and notification preferences.</p>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div>
            <h3 class="text-base font-bold text-[#0B2C52] mb-4">General &amp; Website Settings</h3>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 text-sm">
              <div><div class="text-xs text-slate-400">Hospital Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.hospitalName)}</div></div>
              <div><div class="text-xs text-slate-400">Website / Display Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.displayName)}</div></div>
              <div><div class="text-xs text-slate-400">Support Email</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.supportEmail || "—")}</div></div>
              <div><div class="text-xs text-slate-400">Support Phone</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.supportPhone || "01212100574")}</div></div>
              <div><div class="text-xs text-slate-400">Working Hours</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.workingHours || "Saturday – Thursday · 09:00 AM – 10:00 PM")}</div></div>
              <div><div class="text-xs text-slate-400">Currency</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(ss.currency)}</div></div>
            </div>
          </div>
          <div class="pt-5 border-t border-slate-100">
            <h3 class="text-base font-bold text-[#0B2C52] mb-4">Preferences &amp; Notifications</h3>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 text-sm">
              <div><div class="text-xs text-slate-400">Portal Language</div><div class="font-semibold text-slate-900 mt-0.5">${state.lang === "ar" ? "العربية" : "English"}</div></div>
              <div><div class="text-xs text-slate-400">Portal Theme</div><div class="font-semibold text-slate-900 mt-0.5">${state.theme === "dark" ? "Dark Mode" : "Light Mode"}</div></div>
              <div><div class="text-xs text-slate-400">Notify Patients on Appointment Updates</div><div class="font-semibold ${ss.notifyPatients ? "text-emerald-600" : "text-slate-500"} mt-0.5">${ss.notifyPatients ? "Enabled" : "Disabled"}</div></div>
              <div><div class="text-xs text-slate-400">Email Updates &amp; Alerts</div><div class="font-semibold ${ss.emailNotifications !== false ? "text-emerald-600" : "text-slate-500"} mt-0.5">${ss.emailNotifications !== false ? "Enabled" : "Disabled"}</div></div>
              <div><div class="text-xs text-slate-400">SMS Reminders</div><div class="font-semibold ${ss.smsNotifications !== false ? "text-emerald-600" : "text-slate-500"} mt-0.5">${ss.smsNotifications !== false ? "Enabled" : "Disabled"}</div></div>
            </div>
          </div>
          <div class="flex justify-end pt-4 border-t border-slate-100">
            <button type="button" data-adm-tab="edit-system-settings" class="adm-tab-btn px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">Edit Settings</button>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "edit-system-settings") {
    const ss = state.adminSystemSettings;
    mainBody = `
      <div class="space-y-5 fade-in max-w-4xl">
        <div class="flex items-center gap-3">
          <button type="button" data-adm-tab="system-settings" class="adm-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Edit Settings</h1>
            <p class="text-sm text-slate-500 mt-0.5">Manage website configuration, contact details, and notification preferences.</p>
          </div>
        </div>
        <form id="adm-sys-settings-form" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-5">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Hospital Name</label><input type="text" id="ass-name" required value="${escapeHtml(ss.hospitalName)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Website / Display Name</label><input type="text" id="ass-display" required value="${escapeHtml(ss.displayName)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Support Email</label><input type="email" id="ass-email" value="${escapeHtml(ss.supportEmail || "")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Support Phone</label><input type="text" id="ass-phone" required value="${escapeHtml(ss.supportPhone || "01212100574")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Working Hours</label><input type="text" id="ass-hours" required value="${escapeHtml(ss.workingHours || "Saturday – Thursday · 09:00 AM – 10:00 PM")}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Currency</label>
              <select id="ass-currency" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
                ${["EGP", "USD", "EUR"].map(c => `<option value="${c}" ${ss.currency === c ? "selected" : ""}>${c}</option>`).join("")}
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Portal Language</label>
              ${langSelectHtml()}
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Portal Theme</label>
              ${themeSelectHtml()}
            </div>
          </div>
          <div class="flex flex-col sm:flex-row flex-wrap gap-5 pt-3 border-t border-slate-100">
            <label class="flex items-center gap-2.5 text-sm font-medium text-slate-700 cursor-pointer">
              <input type="checkbox" id="ass-notify" ${ss.notifyPatients ? "checked" : ""} class="w-4 h-4 accent-[#0B2C52]" />
              Notify Patients on Appointment Updates
            </label>
            <label class="flex items-center gap-2.5 text-sm font-medium text-slate-700 cursor-pointer">
              <input type="checkbox" id="ass-email-notif" ${ss.emailNotifications !== false ? "checked" : ""} class="w-4 h-4 accent-[#0B2C52]" />
              Email Updates &amp; Alerts
            </label>
            <label class="flex items-center gap-2.5 text-sm font-medium text-slate-700 cursor-pointer">
              <input type="checkbox" id="ass-sms-notif" ${ss.smsNotifications !== false ? "checked" : ""} class="w-4 h-4 accent-[#0B2C52]" />
              SMS Reminders
            </label>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-adm-tab="system-settings" class="adm-tab-btn px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Changes</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.adminTab === "admin-profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-3xl">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">My Profile</h1>
            <p class="text-sm text-slate-500 mt-0.5">Manage your administrator account details and security.</p>
          </div>
          <button type="button" data-adm-tab="change-password" class="adm-tab-btn px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-[#0B2C52] hover:bg-slate-50">Change Password</button>
        </div>
        <div class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-6">
          <div class="flex items-center gap-4 pb-6 border-b border-slate-100">
            ${avatarHtml("admin", adm.name, "w-20 h-20 text-xl")}
            <div>
              <h2 class="text-xl font-bold text-[#0B2C52]">${escapeHtml(adm.name)}</h2>
              <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(adm.title || "Hospital Chief Administrator")} · Account ID: ${escapeHtml(adm.id)}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 text-sm">
            <div><div class="text-xs text-slate-400">Full Name</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.name)}</div></div>
            <div><div class="text-xs text-slate-400">Title</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.title || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Email</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.email)}</div></div>
            <div><div class="text-xs text-slate-400">Phone</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.phone || "—")}</div></div>
            <div><div class="text-xs text-slate-400">Department</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.department || "Hospital Administration")}</div></div>
            <div><div class="text-xs text-slate-400">Last login</div><div class="font-semibold text-slate-900 mt-0.5">${escapeHtml(adm.lastLogin || "Active session")}</div></div>
          </div>
          <div class="flex justify-end pt-4 border-t border-slate-100">
            <button type="button" data-adm-tab="edit-admin-profile" class="adm-tab-btn px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70] transition">Edit Profile</button>
          </div>
        </div>
      </div>
    `;
  } else if (state.adminTab === "edit-admin-profile") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-3xl">
        <div class="flex items-center gap-3">
          <button type="button" data-adm-tab="admin-profile" class="adm-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Edit Profile</h1>
            <p class="text-sm text-slate-500 mt-0.5">Manage your administrator account details and security.</p>
          </div>
        </div>
        <form id="adm-profile-form" class="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 space-y-4">
          <div class="flex">${photoEditorHtml("admin", adm.name)}</div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Full Name</label><input type="text" id="apf-name" required value="${escapeHtml(adm.name)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Title</label><input type="text" id="apf-title" value="${escapeHtml(adm.rawTitle)}" placeholder="${escapeHtml(adm.title)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Email</label><input type="email" id="apf-email" required placeholder="Enter your email address" value="${escapeHtml(adm.email)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Phone</label><input type="tel" id="apf-phone" required maxlength="11" inputmode="numeric" placeholder="01012345678" value="${escapeHtml(adm.phone)}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" /></div>
            <div class="sm:col-span-2">
              <label class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password <span class="text-slate-400 font-normal">(only required if changing email)</span></label>
              ${passwordInputHtml({ id: "apf-current-pass", placeholder: "Leave blank unless updating email" })}
            </div>
          </div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-adm-tab="admin-profile" class="adm-tab-btn px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancel</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Save Changes</button>
          </div>
        </form>
      </div>
    `;
  } else if (state.adminTab === "change-password") {
    mainBody = `
      <div class="space-y-5 fade-in max-w-xl">
        <div class="flex items-center gap-3">
          <button type="button" data-adm-tab="admin-profile" class="adm-tab-btn p-2 rounded-xl border border-slate-200 bg-white text-slate-600"><i data-lucide="arrow-left" class="w-4 h-4"></i></button>
          <div>
            <h1 class="text-2xl font-bold text-[#0B2C52]">Change Password</h1>
            <p class="text-sm text-slate-500">Update your Admin Portal password.</p>
          </div>
        </div>
        <form id="adm-change-pass-form" class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Current Password</label>${passwordInputHtml({ id: "acp-current", attrs: "required" })}</div>
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">New Password</label>${passwordInputHtml({ id: "acp-new", attrs: 'autocomplete="new-password" required minlength="8"', placeholder: "Min 8 chars, A-Z, a-z, 0-9 &amp; symbol (e.g. @, #, !)" })}</div>
          <div><label class="block text-xs font-semibold text-slate-700 mb-1.5">Confirm New Password</label>${passwordInputHtml({ id: "acp-confirm", attrs: 'required minlength="8"' })}</div>
          <div class="flex justify-end gap-3 pt-2">
            <button type="button" data-confirm-discard data-adm-tab="admin-profile" class="adm-tab-btn px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700">Cancel</button>
            <button type="submit" class="px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold hover:bg-[#103D70]">Update Password</button>
          </div>
        </form>
      </div>
    `;
  }

  return portalShell({
    role: "admin", roleLabel: "Admin Portal", name: adm.name, subtitle: `${adm.id} · Administration`,
    items: navItems, tabAttr: "data-adm-tab", tabClass: "adm-tab-btn", isActive: isTabActive,
    logoutId: "adm-logout-btn", body: mainBody
  });
}


function bindAdminEvents() {
  // Admin portal navigation & actions
  document.querySelectorAll(".adm-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab(btn.dataset.admTab, {
      defaultUserRole: btn.dataset.admDefaultRole,
    }));
  });
  document.querySelectorAll("[data-adm-user-role]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("users", { userRoleFilter: btn.dataset.admUserRole }));
  });
  document.getElementById("adm-user-search")?.addEventListener("input", (e) => {
    state.adminUserSearch = e.target.value;
    renderApp();
    const el = document.getElementById("adm-user-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.querySelectorAll("[data-adm-view-user]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("user-profile", { userId: btn.dataset.admViewUser }));
  });
  document.getElementById("adm-delete-user-btn")?.addEventListener("click", (e) => {
    const u = state.adminUsers.find(x => x.id === state.selectedAdminUserId);
    if (!u?.rawId) return;
    const btn = e.currentTarget;
    openModal({
      title: "Delete this user?",
      message: `Account ${u.name} (${u.email}) will be deactivated and soft-deleted.`,
      keep: "Cancel",
      yes: "Yes, delete",
      onYes: async () => {
        setButtonLoading(btn, true, "Deleting...");
        try {
          await apiRequest(`/api/accounts/users/${u.rawId}/`, { method: "DELETE" });
          showToast("User deleted", "info");
          await loadPortalDataForRole("admin");
          goAdminTab("users");
        } catch (err) {
          showToast(err.message, "error");
          setButtonLoading(btn, false);
        }
      },
    });
  });
  document.getElementById("auf-role")?.addEventListener("change", (e) => {
    const docBox = document.getElementById("auf-doctor-fields");
    if (docBox) docBox.classList.toggle("hidden", e.target.value !== "Doctor");
  });
  document.getElementById("adm-user-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const mode = e.target.dataset.mode;
    const roleVal = document.getElementById("auf-role").value.toLowerCase();
    const nameCheck = validateFullName(document.getElementById("auf-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const emailVal = document.getElementById("auf-email").value.trim();
    const emailErr = (emailVal || mode !== "edit") && validateEmail(emailVal);
    if (emailErr) { showToast(emailErr, "error"); return; }
    const phoneCheck = validateEgyptianPhone(document.getElementById("auf-phone").value, { required: mode !== "edit" });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const nidCheck = validateNationalId(document.getElementById("auf-nid")?.value || "", { required: false });
    if (nidCheck.error) { showToast(nidCheck.error, "error"); return; }
    const passEl = document.getElementById("auf-password");
    if (passEl && passEl.value) {
      const pwErr = validateStrongPassword(passEl.value);
      if (pwErr) { showToast(pwErr, "error"); return; }
    }
    const docFeeVal = Number(document.getElementById("auf-doc-fee")?.value || 0);
    if (roleVal === "doctor" && (Number.isNaN(docFeeVal) || docFeeVal < 0)) {
      showToast("Consultation fee cannot be negative.", "error");
      return;
    }
    const payload = {
      full_name: nameCheck.value,
      ...(emailVal && { email: emailVal.toLowerCase() }),
      phone_number: phoneCheck.value,
      national_id: nidCheck.value,
      role: roleVal,
      ...(roleVal === "patient" ? {} : { work_location: document.getElementById("auf-gov").value }),
      status: document.getElementById("auf-status").value.toLowerCase(),
    };
    if (passEl && passEl.value) {
      payload.password = passEl.value;
      if (mode !== "edit") payload.send_invitation = false;
    }
    if (roleVal === "doctor") {
      const specVal = Number(document.getElementById("auf-doc-spec")?.value);
      payload.doctor = {
        consultation_fee: docFeeVal,
      };
      if (specVal) payload.doctor.specialty = specVal;
    } else if (roleVal === "patient") {
      payload.patient_profile = { governorate: document.getElementById("auf-gov").value };
    }
    setButtonLoading(submitBtn, true, mode === "edit" ? "Saving..." : "Creating...");
    try {
      if (mode === "edit") {
        const u = state.adminUsers.find(x => x.id === state.selectedAdminUserId);
        if (!u?.rawId) {
          showToast("User not found.", "error");
          setButtonLoading(submitBtn, false);
          return;
        }
        await apiRequest(`/api/accounts/users/${u.rawId}/`, { method: "PATCH", body: payload });
        showToast("User profile updated");
        await loadPortalDataForRole("admin");
        goAdminTab("user-profile");
      } else {
        if (roleVal === "doctor" && !payload.doctor?.specialty) {
          showToast("Select a specialty before creating a doctor.", "error");
          setButtonLoading(submitBtn, false);
          return;
        }
        const createdRes = await apiRequest("/api/accounts/users/", { method: "POST", body: payload });
        if (createdRes?.invitation_email_sent === false) {
          showToast("New user created (invitation email could not be sent; you can reset their password anytime)", "info");
        } else {
          showToast("New user created");
        }
        await loadPortalDataForRole("admin");
        goAdminTab("users");
      }
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });
  document.querySelectorAll("[data-adm-doc-appts]").forEach(card => {
    const openDocAppts = () => goAdminTab("appointments", { apptDoctorId: card.dataset.admDocAppts, apptFilter: "all" });
    card.addEventListener("click", openDocAppts);
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openDocAppts();
      }
    });
  });
  document.getElementById("adm-clear-doc-filter")?.addEventListener("click", () => {
    goAdminTab("appointments", { apptDoctorId: null });
  });
  document.querySelectorAll("[data-adm-appt-filter]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("appointments", { apptFilter: btn.dataset.admApptFilter, preserveDoctorFilter: true }));
  });
  document.getElementById("adm-appt-search")?.addEventListener("input", (e) => {
    state.adminApptSearch = e.target.value;
    renderApp();
    const el = document.getElementById("adm-appt-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.querySelectorAll("[data-adm-cancel-appt]").forEach(btn => {
    btn.addEventListener("click", () => confirmCancelAppointment(state.doctorAppointments.find(x => x.id === btn.dataset.admCancelAppt)));
  });
  document.querySelectorAll("[data-adm-pay-filter]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("payments", { payFilter: btn.dataset.admPayFilter }));
  });
  document.getElementById("adm-pay-search")?.addEventListener("input", (e) => {
    state.adminPaySearch = e.target.value;
    renderApp();
    const el = document.getElementById("adm-pay-search");
    if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
  });
  document.getElementById("adm-export-payments")?.addEventListener("click", async () => {
    try {
      await downloadApiCsv("/api/payments/export/", "payments.csv");
      showToast("Payments CSV exported");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-adm-report-tab]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("reports", { reportTab: btn.dataset.admReportTab }));
  });
  document.getElementById("adm-export-report")?.addEventListener("click", async () => {
    const kindMap = { departments: "specialties", payments: "payments", patients: "patients", appointments: "appointments" };
    const kind = kindMap[state.adminReportTab] || "specialties";
    try {
      await downloadApiCsv(`/api/reports/${kind}/export/`, `${kind}-report.csv`);
      showToast("Report downloaded");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-adm-role-tab]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("roles", { roleTab: btn.dataset.admRoleTab }));
  });
  document.querySelectorAll("[data-adm-perm]").forEach(chk => {
    chk.addEventListener("change", () => {
      const roleKey = (state.adminRoleTab || "doctor").toLowerCase();
      const [mod, act] = chk.dataset.admPerm.split("::");
      if (state.adminPermissions[roleKey]?.[mod]) {
        state.adminPermissions[roleKey][mod][act] = chk.checked;
      }
    });
  });
  document.getElementById("adm-save-perms")?.addEventListener("click", async (e) => {
    const roleKey = (state.adminRoleTab || "doctor").toLowerCase();
    if (roleKey === "admin") return;
    setButtonLoading(e.currentTarget, true, "Saving...");
    try {
      const res = await apiRequest("/api/settings/role-permissions/", {
        method: "PUT",
        body: { [roleKey]: state.adminPermissions[roleKey] },
      });
      if (res?.permissions) state.adminPermissions = res.permissions;
      showToast(`Permissions saved for ${capitalize(roleKey)}`);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(e.currentTarget, false);
    }
  });
  document.querySelectorAll("[data-adm-notif-filter]").forEach(btn => {
    btn.addEventListener("click", () => goAdminTab("notifications", { notifFilter: btn.dataset.admNotifFilter }));
  });
  document.getElementById("adm-mark-all-read")?.addEventListener("click", async () => {
    try {
      await apiRequest("/api/notifications/read-all/", { method: "POST" });
      state.adminNotifications.forEach(n => { n.unread = false; });
      showToast("All notifications marked as read");
      renderApp();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-adm-read-notif]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const item = state.adminNotifications.find(n => n.id === btn.dataset.admReadNotif);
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
  document.getElementById("adm-sys-settings-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Saving...");
    try {
      const res = await apiRequest("/api/settings/", {
        method: "PUT",
        body: {
          hospital_name: document.getElementById("ass-name").value.trim(),
          display_name: document.getElementById("ass-display").value.trim(),
          support_email: document.getElementById("ass-email").value.trim(),
          support_phone: document.getElementById("ass-phone").value.trim(),
          working_hours: document.getElementById("ass-hours").value.trim(),
          currency: document.getElementById("ass-currency").value,
          notify_patients: document.getElementById("ass-notify").checked,
          email_notifications: document.getElementById("ass-email-notif").checked,
          sms_notifications: document.getElementById("ass-sms-notif").checked,
        },
      });
      state.adminSystemSettings = {
        ...state.adminSystemSettings,
        hospitalName: res.hospital_name,
        displayName: res.display_name,
        supportEmail: res.support_email,
        supportPhone: res.support_phone,
        workingHours: res.working_hours,
        currency: res.currency,
        notifyPatients: res.notify_patients,
        emailNotifications: res.email_notifications,
        smsNotifications: res.sms_notifications,
      };
      if (state.publicSettings) {
        state.publicSettings = {
          ...state.publicSettings,
          hospital_name: res.hospital_name,
          display_name: res.display_name,
          support_email: res.support_email,
          support_phone: res.support_phone,
          working_hours: res.working_hours,
          currency: res.currency,
        };
      }
      showToast("System settings saved");
      goAdminTab("system-settings");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });
  document.getElementById("adm-profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const nameCheck = validateFullName(document.getElementById("apf-name").value);
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const newEmail = document.getElementById("apf-email").value.trim();
    const emailChanged = newEmail.toLowerCase() !== (state.user.email || "").toLowerCase();
    if (emailChanged) {
      const emailErr = validateEmail(newEmail);
      if (emailErr) { showToast(emailErr, "error"); return; }
    }
    const phoneCheck = validateEgyptianPhone(document.getElementById("apf-phone").value, { required: true });
    if (phoneCheck.error) { showToast(phoneCheck.error, "error"); return; }
    const currentPassword = document.getElementById("apf-current-pass")?.value || "";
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
      job_title: document.getElementById("apf-title").value.trim(),
      phone_number: phoneCheck.value,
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
      showToast("Admin profile updated");
      goAdminTab("admin-profile");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });
  document.getElementById("adm-change-pass-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cp = document.getElementById("acp-current").value;
    const np = document.getElementById("acp-new").value;
    const conf = document.getElementById("acp-confirm").value;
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
      showToast("Admin password updated");
      goAdminTab("admin-profile");
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(submitBtn, false);
    }
  });

}

// Backend -> Frontend object mappers
function mapSpecialty(s) {
  return {
    id: String(s.id),
    rawId: s.id,
    name: s.name,
    icon: specialtyIcon(s.name),
    count: s.doctor_count ?? 0,
    desc: s.description || "",
  };
}

function mapDoctor(d) {
  rememberDisplayName(d, true);
  const langs = (d.languages || "Arabic, English")
    .split(/,| and /i)
    .map(x => x.trim())
    .filter(Boolean);
  const quals = (d.qualifications || "")
    .split(/\r?\n|;/)
    .map(x => x.trim())
    .filter(Boolean);
  return {
    id: String(d.id),
    rawId: d.id,
    doctorCode: d.doctor_id || `DOC-${d.id}`,
    name: formatDoctorName(d.full_name),
    rawName: d.full_name || "",
    specialtyId: String(d.specialty?.id ?? ""),
    specialty: d.specialty?.name || "General",
    title: d.clinical_interests || (d.specialty?.name ? `${d.specialty.name} Specialist` : "Medical Specialist"),
    experience: `${d.years_of_experience ?? 0} Years`,
    yearsOfExperience: d.years_of_experience ?? 0,
    fee: Number(d.consultation_fee || 0),
    room: d.clinic || "Main Clinic",
    languages: langs.length ? langs : ["Arabic", "English"],
    rawLanguages: d.languages || "Arabic, English",
    education: quals.length ? quals : ["Board-Certified Specialist · Damanhour University Hospital"],
    rawQualifications: d.qualifications || "",
    bio: d.bio || "Specialist physician at One Day Hospital, Damanhour University Hospital.",
    slotDuration: d.slot_duration_minutes || 30,
    isAccepting: d.is_accepting_appointments !== false,
    userStatus: d.user_status || "active",
    approvalStatus: d.approval_status || "approved",
    workingDays: d.working_days || [],
    slots: [],
  };
}

const VISIT_TYPES = {
  new: "New Consultation",
  follow_up: "Follow-up Consultation",
  urgent: "Walk-in Urgent",
};

function visitTypePicker(id, selected) {
  return `<div>
    <label for="${id}" class="block text-xs font-semibold text-slate-700 mb-1.5">Visit Type</label>
    <select id="${id}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
      ${Object.entries(VISIT_TYPES).map(([key, label]) =>
        `<option value="${key}" ${key === selected ? "selected" : ""}>${label}</option>`).join("")}
    </select>
  </div>`;
}

function mapPatientAppointment(a) {
  const st = a.status === "pending" || a.status === "confirmed" ? "upcoming" : a.status;
  return {
    id: String(a.id),
    rawId: a.id,
    code: a.code || `APT-${a.id}`,
    doctorId: String(a.doctor?.id || ""),
    doctorName: formatDoctorName(a.doctor?.full_name || ""),
    specialty: a.doctor?.specialty?.name || "",
    room: a.doctor?.clinic || "Main Clinic",
    fee: Number(a.fee || 0),
    date: formatIsoDate(a.start_at),
    slot: formatIsoTime(a.start_at),
    startAt: a.start_at,
    backendStatus: a.status,
    status: st,
    paymentStatus: a.payment_status || "unpaid",
    type: VISIT_TYPES[a.visit_type] || VISIT_TYPES.new,
    notes: a.reason_for_visit || "",
    history: a.history || [],
    payment: a.payment || null,
    actions: a.actions || [],
  };
}

function mapStaffAppointment(a) {
  rememberDisplayName(a.patient);
  const uiStatus = ["pending", "confirmed"].includes(a.status) ? "upcoming" : a.status;
  return {
    id: a.code || String(a.id),
    rawId: a.id,
    code: a.code || `APT-${a.id}`,
    patientName: a.patient?.full_name || "Patient",
    patientId: a.patient?.patient_id || `#${a.patient?.id || ""}`,
    age: a.patient?.age != null ? `${a.patient.age} years` : "—",
    gender: capitalize(a.patient?.gender) || "—",
    bloodType: a.patient_profile?.blood_type || "—",
    phone: a.patient?.phone_number || "—",
    doctorId: String(a.doctor?.id || ""),
    doctorName: formatDoctorName(a.doctor?.full_name || ""),
    specialty: a.doctor?.specialty?.name || "",
    room: a.doctor?.clinic || "Main Clinic",
    date: formatIsoDate(a.start_at),
    time: formatIsoTime(a.start_at),
    startAt: a.start_at,
    type: VISIT_TYPES[a.visit_type] || VISIT_TYPES.new,
    backendStatus: a.status,
    status: uiStatus,
    paymentStatus: a.payment_status || "unpaid",
    fee: Number(a.fee || 0),
    patientNotes: a.reason_for_visit || "",
    diagnosis: a.record?.diagnosis || "",
    medications: a.record?.prescription || "",
    doctorNotes: a.record?.notes || "",
    followUp: a.record?.updated_at ? formatIsoDate(a.record.updated_at) : "",
    actions: a.actions || [],
  };
}

function mapNotification(n) {
  return {
    id: String(n.id),
    rawId: n.id,
    category: capitalize(n.kind || "system"),
    title: n.title,
    body: n.message,
    time: formatRelativeTime(n.created_at),
    unread: !n.is_read,
  };
}

function mapPaymentRow(p) {
  rememberDisplayName(p.patient);
  const payStatus = p.payment_status === "unpaid" ? "Pending" : capitalize(p.payment_status);
  return {
    id: p.receipt_number || p.code || `APT-${p.id}`,
    apptId: p.id,
    code: p.code,
    patient: p.patient?.full_name || "Patient",
    doctor: formatDoctorName(p.doctor?.full_name || ""),
    service: p.doctor?.specialty?.name || "",
    amount: Number(p.fee || 0),
    method: p.method ? capitalize(p.method) : "—",
    startAt: p.start_at,
    date: formatIsoDate(p.paid_at || p.start_at),
    status: payStatus,
    apptStatus: p.status,
  };
}

function mapAdminUser(u) {
  rememberDisplayName(u);
  return {
    id: String(u.id),
    rawId: u.id,
    displayId: u.display_id || String(u.id),
    name: u.full_name || u.username,
    email: u.email || "",
    phone: u.phone_number || "—",
    nationalId: u.national_id || "",
    role: capitalize(u.role),
    rawRole: u.role,
    status: capitalize(u.status),
    rawStatus: u.status,
    joined: formatIsoDate(u.date_joined),
    governorate: u.governorate || u.work_location || "Beheira",
  };
}

function applyUserProfile(me) {
  if (state.user?.id !== me.id && state.chatbotMessages.length) resetChatSession();
  const pp = me.patient_profile || {};
  const dp = me.doctor_profile || null;
  rememberDisplayName(me, me.role === "doctor");
  if (me.first_name && me.full_name_ar) {
    namesAr.set(me.first_name.toLowerCase(), me.full_name_ar.split(/\s+/)[0]);
  }
  const prefs = (me.preferences && typeof me.preferences === "object") ? me.preferences : {};
  state.profilePhoto = me.profile_photo || "";
  if (["dark", "light"].includes(prefs.theme)) {
    state.theme = prefs.theme;
    applyTheme();
  }
  if (["ar", "en"].includes(prefs.lang) && prefs.lang !== state.lang) {
    state.lang = prefs.lang;
    state.chatbotSuggestions = defaultChatSuggestions();
    applyDirection();
    renderChatbot();
    translateTree(document.body);
  }
  if (me.role === "patient") {
    state.settings = {
      smsReminders: prefs.smsReminders !== undefined ? Boolean(prefs.smsReminders) : true,
      emailUpdates: prefs.emailUpdates !== undefined ? Boolean(prefs.emailUpdates) : true,
      apptAlerts: prefs.apptAlerts !== undefined ? Boolean(prefs.apptAlerts) : true,
    };
    state.user = {
      id: me.id,
      name: me.full_name || me.username,
      patientId: me.display_id ? `#${me.display_id}` : `#${me.id}`,
      email: me.email || "",
      role: "patient",
      phone: me.phone_number || "",
      age: pp.age != null ? `${pp.age} years` : "—",
      dateOfBirth: pp.date_of_birth || "",
      gender: pp.gender ? capitalize(pp.gender) : "",
      nationalId: me.national_id || "",
      governorate: pp.governorate || "",
      address: pp.address || "",
      emergencyContactName: pp.emergency_contact_name || "",
      emergencyContactPhone: pp.emergency_contact_phone || "",
      bloodType: pp.blood_type || "",
      allergies: pp.allergies || "",
      chronicConditions: pp.chronic_conditions || "",
      currentMedications: pp.current_medications || "",
      medicalHistory: pp.medical_history || "",
      hasPassword: me.has_password !== false,
    };
  } else if (me.role === "doctor") {
    state.doctorSettings = {
      smsReminders: prefs.smsReminders !== undefined ? Boolean(prefs.smsReminders) : true,
      emailUpdates: prefs.emailUpdates !== undefined ? Boolean(prefs.emailUpdates) : true,
      queueAlerts: prefs.queueAlerts !== undefined ? Boolean(prefs.queueAlerts) : true,
    };
    state.doctorProfile = {
      id: me.display_id || `#DOC-${me.id}`,
      rawId: me.id,
      name: formatDoctorName(me.full_name || me.username),
      rawName: me.full_name || me.username,
      specialtyId: dp?.specialty?.id != null ? String(dp.specialty.id) : "",
      specialty: dp?.specialty?.name || me.department || "Specialist",
      rawTitle: dp?.clinical_interests || "",
      title: dp?.clinical_interests || (dp?.specialty?.name ? `Consultant of ${dp.specialty.name}` : "Medical Consultant"),
      experience: `${dp?.years_of_experience ?? 0} Years`,
      yearsOfExperience: dp?.years_of_experience ?? 0,
      rawRoom: dp?.clinic || "",
      room: dp?.clinic || me.work_location || "Main Clinic",
      fee: Number(dp?.consultation_fee || 0),
      phone: me.phone_number || "",
      nationalId: me.national_id || "",
      email: me.email,
      bio: dp?.bio || "",
      education: dp?.qualifications || "",
      rawLanguages: dp?.languages || "",
      languages: dp?.languages || "Arabic, English",
      slotDuration: dp?.slot_duration_minutes || 30,
    };
    state.user = { ...state.doctorProfile, role: "doctor", hasPassword: me.has_password !== false };
  } else if (me.role === "admin") {
    state.adminProfile = {
      id: me.display_id || `#ADM-${me.id}`,
      rawId: me.id,
      name: me.full_name || me.username,
      rawTitle: me.job_title || "",
      title: me.job_title || "Hospital Chief Administrator",
      email: me.email,
      phone: me.phone_number || "",
      department: me.department || "Hospital Administration",
      lastLogin: me.last_login ? `${formatIsoDate(me.last_login)} · ${formatIsoTime(me.last_login)}` : "Active session",
    };
    state.user = { ...state.adminProfile, role: "admin", hasPassword: me.has_password !== false };
  } else if (me.role === "receptionist") {
    state.recSettings = {
      deskAlerts: prefs.deskAlerts !== undefined ? Boolean(prefs.deskAlerts) : true,
      paymentSound: prefs.paymentSound !== undefined ? Boolean(prefs.paymentSound) : true,
    };
    state.recProfile = {
      id: me.display_id || `#REC-${me.id}`,
      rawId: me.id,
      name: me.full_name || me.username,
      title: me.job_title || "Front Desk Receptionist",
      email: me.email,
      phone: me.phone_number || "",
      rawDesk: me.work_location || "",
      desk: me.work_location || "Main Reception · Ground Floor",
      shift: me.department || "09:00 AM – 10:00 PM",
    };
    state.user = { ...state.recProfile, role: "receptionist", hasPassword: me.has_password !== false };
  }
  return state.user;
}

// Async API loaders
async function loadPublicCatalog() {
  state.loading.public = true;
  state.errors.public = null;
  if (onGitHubPages) renderApp();
  try {
    const [pubSettings, specsRes, docsRes] = await Promise.all([
      apiRequest("/api/settings/public/", { auth: false }).catch(() => null),
      apiRequest("/api/specialties/?page_size=200", { auth: false }),
      apiRequest("/api/doctors/?page_size=200", { auth: false }),
    ]);
    if (pubSettings) {
      state.publicSettings = pubSettings;
      renderChatbot();
      if (pubSettings.time_zone) state.timeZone = pubSettings.time_zone;
    }
    SPECIALTIES = (specsRes?.results || specsRes || []).map(mapSpecialty);
    DOCTORS = (docsRes?.results || docsRes || []).map(mapDoctor);
    if (DOCTORS.length && !DOCTORS.some(d => d.id === state.selectedDoctorId)) {
      state.selectedDoctorId = DOCTORS[0].id;
    }
    if (DOCTORS.length && !DOCTORS.some(d => d.id === state.recBookDoctorId)) {
      state.recBookDoctorId = DOCTORS[0].id;
    }
  } catch (err) {
    state.errors.public = err.message;
  } finally {
    state.loading.public = false;
    renderApp();
  }
}

async function loadDoctorSlots(doctorId, date, target = "booking", requestedSlot = "") {
  const seq = ++slotsRequestSeq[target] || (slotsRequestSeq[target] = 1);
  const clearTarget = () => {
    if (target === "reschedule") {
      state.rescheduleSlots = [];
      state.selectedSlot = "";
      state.selectedSlotIso = "";
    } else if (target === "recBook") {
      state.recBookSlots = [];
      state.recBookSlotIso = "";
    } else {
      state.availableSlots = [];
      state.selectedSlot = "";
      state.selectedSlotIso = "";
    }
  };
  if (!doctorId || !date) {
    clearTarget();
    state.loading.slots = false;
    state.errors.slots = null;
    renderApp();
    return;
  }
  state.loading.slots = true;
  state.errors.slots = null;
  renderApp();
  try {
    const data = await apiRequest(`/api/doctors/${doctorId}/slots/?date=${encodeURIComponent(date)}`, { auth: false });
    if (seq !== slotsRequestSeq[target]) return;
    const mapped = (data?.slots || []).map(s => ({
      start_at: s.start_at,
      end_at: s.end_at,
      label: formatIsoTime(s.start_at),
      status: s.status,
    }));
    const firstAvail = mapped.find(s => s.status === "available");
    if (target === "reschedule") {
      state.rescheduleSlots = mapped;
      if (!mapped.some(s => s.start_at === state.selectedSlotIso && s.status === "available")) {
        state.selectedSlot = firstAvail ? firstAvail.label : "";
        state.selectedSlotIso = firstAvail ? firstAvail.start_at : "";
      }
    } else if (target === "recBook") {
      state.recBookSlots = mapped;
      if (!mapped.some(s => s.start_at === state.recBookSlotIso && s.status === "available")) {
        state.recBookSlotIso = firstAvail ? firstAvail.start_at : "";
      }
    } else {
      state.availableSlots = mapped;
      if (requestedSlot && !mapped.some(slot => slot.start_at === requestedSlot && slot.status === "available")) {
        state.selectedSlot = "";
        state.selectedSlotIso = "";
        showToast("That time is no longer available. Please choose another slot.", "info");
      } else if (!mapped.some(s => s.start_at === state.selectedSlotIso && s.status === "available")) {
        state.selectedSlot = firstAvail ? firstAvail.label : "";
        state.selectedSlotIso = firstAvail ? firstAvail.start_at : "";
      }
    }
  } catch (err) {
    if (seq !== slotsRequestSeq[target]) return;
    state.errors.slots = err.message;
    clearTarget();
  } finally {
    if (seq === slotsRequestSeq[target]) {
      state.loading.slots = false;
      renderApp();
    }
  }
}

// Return false when the caller must stop before opening a tab or confirmation.
async function loadPortalDataForRole(role) {
  if (!state.user || role !== state.user.role) return false;
  const session = sessionVersion;
  state.loading.portal = true;
  state.errors.portal = null;
  renderApp();
  try {
    if (role === "patient") {
      const [dashRes, apptRes, recRes, notifRes] = await Promise.all([
        apiRequest("/api/dashboard/").catch(() => null),
        apiRequest("/api/appointments/?page_size=200"),
        apiRequest("/api/medical-record/"),
        apiRequest("/api/notifications/?page_size=100"),
      ]);
      if (session !== sessionVersion) return false;
      state.patientDashboard = dashRes;
      state.appointments = (apptRes?.results || []).map(mapPatientAppointment);
      state.records = (recRes?.results || []).map(r => ({
        id: String(r.appointment),
        code: r.code,
        doctorName: formatDoctorName(r.doctor || ""),
        specialty: r.specialty || "",
        date: formatIsoDate(r.start_at),
        diagnosis: r.record?.diagnosis || "Completed Consultation",
        medications: (r.record?.prescription || "").split(/\r?\n|;/).map(x => x.trim()).filter(Boolean),
        notes: r.record?.notes || "No additional clinical notes recorded.",
        followUp: r.record?.updated_at ? `Updated on ${formatIsoDate(r.record.updated_at)}` : "As advised by physician",
      }));
      state.notifications = (notifRes?.results || []).map(mapNotification);
    } else if (role === "doctor") {
      const docId = state.doctorProfile.rawId;
      const [apptRes, schedRes, notifRes] = await Promise.all([
        apiRequest("/api/appointments/?page_size=200"),
        apiRequest(`/api/doctors/${docId}/schedule/`),
        apiRequest("/api/notifications/?page_size=100"),
      ]);
      if (session !== sessionVersion) return false;
      state.doctorAppointments = (apptRes?.results || []).map(mapStaffAppointment);
      const windows = Array.isArray(schedRes) ? schedRes : [];
      const durLabel = `${state.doctorProfile.slotDuration || 30} mins`;
      state.doctorSchedule = WEEKDAYS_ORDERED.map(w => {
        const found = windows.find(win => win.weekday === w.weekday);
        return {
          weekday: w.weekday,
          day: w.day,
          active: found ? Boolean(found.is_active) : false,
          start: found ? to12HourTime(found.start_time) : "09:00 AM",
          end: found ? to12HourTime(found.end_time) : "10:00 PM",
          slotDuration: durLabel,
        };
      });
      state.doctorNotifications = (notifRes?.results || []).map(mapNotification);
    } else if (role === "receptionist") {
      const today = getTodayIso();
      const [apptRes, patRes, payRes, notifRes, schedRes] = await Promise.all([
        apiRequest("/api/appointments/?page_size=200"),
        apiRequest("/api/accounts/patients/?page_size=200"),
        apiRequest("/api/payments/?page_size=200"),
        apiRequest("/api/notifications/?page_size=100"),
        apiRequest(`/api/doctors/schedules/overview/?date=${today}&include_slots=1`).catch(() => null),
      ]);
      if (session !== sessionVersion) return false;
      state.doctorAppointments = (apptRes?.results || []).map(mapStaffAppointment);
      const patients = patRes?.results || [];
      patients.forEach(p => rememberDisplayName(p));
      state.recPatients = patients.map(p => ({
        id: String(p.id),
        patientId: p.patient_id,
        name: p.full_name,
        email: (p.email && !p.email.endsWith("@no-email.invalid")) ? p.email : "No email on file",
        phone: p.phone_number || "—",
        governorate: p.governorate || "Beheira",
        role: "Patient",
        status: capitalize(p.status),
      }));
      if (state.recPatients.length && !state.recPatients.some(p => p.id === state.recBookPatientId)) {
        state.recBookPatientId = state.recPatients[0].id;
      }
      state.adminPayments = (payRes?.results || []).map(mapPaymentRow);
      state.recNotifications = (notifRes?.results || []).map(mapNotification);
      state.recScheduleOverview = schedRes?.doctors || [];
    } else if (role === "admin") {
      const [dashRes, usersRes, docsRes, apptRes, payRes, paySumRes, notifRes, permsRes, sysRes] = await Promise.all([
        apiRequest("/api/dashboard/").catch(() => null),
        apiRequest("/api/accounts/users/?page_size=200"),
        apiRequest("/api/doctors/?page_size=200"),
        apiRequest("/api/appointments/?page_size=200"),
        apiRequest("/api/payments/?page_size=200"),
        apiRequest("/api/payments/summary/").catch(() => null),
        apiRequest("/api/notifications/?page_size=100"),
        apiRequest("/api/settings/role-permissions/").catch(() => null),
        apiRequest("/api/settings/").catch(() => null),
      ]);
      if (session !== sessionVersion) return false;
      state.adminDashboard = dashRes;
      state.adminUsers = (usersRes?.results || []).map(mapAdminUser);
      // The admin list includes doctors who aren't in the public directory.
      state.adminDoctors = (docsRes?.results || []).map(mapDoctor);
      state.doctorAppointments = (apptRes?.results || []).map(mapStaffAppointment);
      state.adminPayments = (payRes?.results || []).map(mapPaymentRow);
      state.adminPaymentsSummary = paySumRes;
      state.adminNotifications = (notifRes?.results || []).map(mapNotification);
      if (permsRes) {
        state.rolePermissionsMeta = {
          roles: permsRes.roles || [],
          resources: permsRes.resources || [],
          actions: permsRes.actions || [],
        };
        state.adminPermissions = permsRes.permissions || state.adminPermissions;
      }
      if (sysRes) {
        state.adminSystemSettings = {
          hospitalName: sysRes.hospital_name || "Damanhour University Hospital",
          displayName: sysRes.display_name || "One Day Hospital",
          supportEmail: sysRes.support_email || "",
          supportPhone: sysRes.support_phone || "01212100574",
          workingHours: sysRes.working_hours || "Saturday – Thursday · 09:00 AM – 10:00 PM",
          currency: sysRes.currency || "EGP",
          notifyPatients: sysRes.notify_patients !== false,
          emailNotifications: sysRes.email_notifications !== false,
          smsNotifications: sysRes.sms_notifications !== false,
        };
      }
      await loadAdminReport(state.adminReportTab);
    }
  } catch (err) {
    if (session !== sessionVersion) return false;
    state.errors.portal = err.message;
    showToast(err.message, "error");
  } finally {
    if (session === sessionVersion) {
      state.loading.portal = false;
      renderApp();
    }
  }
  return session === sessionVersion;
}

async function loadAdminReport(tabKey) {
  const seq = ++reportRequestSeq;
  const kindMap = {
    departments: "specialties",
    payments: "payments",
    patients: "patients",
    appointments: "appointments",
  };
  const kind = kindMap[tabKey] || "specialties";
  state.loading.reports = true;
  state.errors.reports = null;
  try {
    const data = await apiRequest(`/api/reports/${kind}/`);
    if (seq !== reportRequestSeq) return;
    state.adminReportData = data;
  } catch (err) {
    if (seq !== reportRequestSeq) return;
    state.adminReportData = null;
    state.errors.reports = err.message;
  } finally {
    if (seq === reportRequestSeq) {
      state.loading.reports = false;
    }
  }
}

async function loadAppointmentDetail(rawId, targetPortal) {
  if (!rawId) return;
  const seq = ++detailRequestSeq;
  state.loading.detail = true;
  state.errors.detail = null;
  renderApp();
  try {
    const detail = await apiRequest(`/api/appointments/${rawId}/`);
    if (seq !== detailRequestSeq) return;
    if (targetPortal === "patient") {
      const mapped = mapPatientAppointment(detail);
      const idx = state.appointments.findIndex(x => x.rawId === mapped.rawId);
      if (idx >= 0) state.appointments[idx] = mapped;
      else state.appointments.push(mapped);
    } else {
      const mapped = mapStaffAppointment(detail);
      const idx = state.doctorAppointments.findIndex(x => x.rawId === mapped.rawId);
      if (idx >= 0) state.doctorAppointments[idx] = mapped;
      else state.doctorAppointments.push(mapped);
    }
  } catch (err) {
    if (seq !== detailRequestSeq) return;
    state.errors.detail = err.message;
    showToast(err.message, "error");
  } finally {
    if (seq === detailRequestSeq) {
      state.loading.detail = false;
      renderApp();
    }
  }
}

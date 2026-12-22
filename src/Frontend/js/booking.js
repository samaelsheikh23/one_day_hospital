// ----- Centered confirmation modal -----
let confirmAction = null;

function openModal({ title, message, details = "", keep = "", yes, done = false, onYes = null }) {
  const icon = document.getElementById("confirm-icon");
  icon.className = `w-12 h-12 rounded-full flex items-center justify-center mx-auto mb-4 ${done ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-600"}`;
  icon.innerHTML = `<i data-lucide="${done ? "calendar-x" : "alert-triangle"}" class="w-6 h-6"></i>`;
  document.getElementById("confirm-title").textContent = title;
  document.getElementById("confirm-message").textContent = message;
  const box = document.getElementById("confirm-details");
  box.innerHTML = details;
  box.classList.toggle("hidden", !details);
  const keepBtn = document.getElementById("confirm-keep");
  keepBtn.textContent = keep;
  keepBtn.classList.toggle("hidden", !keep);
  const yesBtn = document.getElementById("confirm-yes");
  yesBtn.textContent = yes;
  yesBtn.className = `flex-1 py-2.5 px-4 rounded-xl text-white font-semibold text-sm transition ${done ? "bg-[#0B2C52] hover:bg-[#103D70]" : "bg-rose-600 hover:bg-rose-700"}`;
  confirmAction = onYes;
  const modal = document.getElementById("confirm-modal");
  modal.classList.remove("hidden");
  modal.classList.add("flex");
  if (window.lucide) lucide.createIcons();
  if (state.lang === "ar") translateTree(modal);
  (keep ? keepBtn : yesBtn).focus();
}

function closeModal() {
  const modal = document.getElementById("confirm-modal");
  modal.classList.add("hidden");
  modal.classList.remove("flex");
  confirmAction = null;
}

function confirmCancelAppointment(appt) {
  if (!appt) return;
  const row = (k, v) => `<div class="flex justify-between gap-3"><span class="text-slate-500">${k}</span><span class="font-semibold text-slate-900 text-right">${v}</span></div>`;
  const details = row(appt.patientName ? "Patient" : "Doctor", appt.patientName || appt.doctorName)
    + row("Date &amp; Time", `${appt.date} · ${appt.time || appt.slot}`)
    + row("Reference", appt.code || appt.id);
  openModal({
    title: "Cancel this appointment?",
    message: "This visit will be removed from the upcoming schedule.",
    details, keep: "Keep it", yes: "Yes, cancel",
    onYes: async () => {
      const reason = state.user?.role === "doctor" ? "doctor_request" : (state.user?.role === "patient" ? "patient_request" : "hospital");
      try {
        await apiRequest(`/api/appointments/${appt.rawId}/cancel/`, {
          method: "POST",
          body: { reason, note: "Cancelled via portal", refund: false },
        });
        appt.status = "cancelled";
        appt.backendStatus = "cancelled";
        const session = sessionVersion;
        if (!await loadPortalDataForRole(state.user?.role)) return;
        if (
          (state.route === "patient-portal" && state.patientTab === "appointment-details") ||
          (state.route === "doctor-portal" && state.doctorTab === "appointment-details") ||
          (state.route === "receptionist-portal" && state.recTab === "appointment-details")
        ) {
          await loadAppointmentDetail(appt.rawId, state.user?.role);
        }
        if (session !== sessionVersion) return;
        openModal({ title: "Your appointment is cancelled", message: "The cancellation was completed successfully.", details, yes: "Done", done: true });
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });
}

function closeBookingModal() {
  const modal = document.getElementById("booking-modal");
  if (modal.getAttribute("aria-busy") === "true") return;
  modal.classList.add("hidden");
  modal.classList.remove("flex");
  document.getElementById("view-appointments-from-modal").onclick = null;
  document.getElementById("booking-modal-details").replaceChildren();
}

function showBookingModal({ title, message, rows, total, icon = "calendar-check", action, onAction }) {
  const modal = document.getElementById("booking-modal");
  document.getElementById("booking-title").textContent = title;
  document.getElementById("booking-message").textContent = message;
  document.getElementById("booking-icon").innerHTML = `<i data-lucide="${icon}" class="w-6 h-6"></i>`;
  document.getElementById("booking-modal-details").innerHTML = [...rows, total].map(([label, value], i) => `
    <div class="flex justify-between gap-2 sm:gap-3 ${i === rows.length ? "border-t border-blue-200 pt-2" : ""}">
      <span class="text-slate-500 shrink-0">${escapeHtml(label)}</span>
      <span class="text-end break-words min-w-0 text-balance ${i === rows.length ? "font-bold text-[#0B2C52]" : "font-semibold text-slate-900"}">${escapeHtml(value)}</span>
    </div>`).join("");
  const primary = document.getElementById("view-appointments-from-modal");
  primary.textContent = action;
  primary.onclick = onAction;
  modal.classList.remove("hidden");
  modal.classList.add("flex");
  if (window.lucide) lucide.createIcons();
  translateTree(modal);
  document.getElementById("close-booking-modal").focus();
}

function showVisitConfirmation(appt, previous = null) {
  showBookingModal({
    title: previous ? "Your appointment has been rescheduled" : "Your appointment is booked",
    message: previous ? "Your new visit time has been saved." : "Your visit has been scheduled successfully.",
    rows: [
      ["Reference", appt.code], ["Doctor", appt.doctorName], ["Specialty", appt.specialty],
      ["Visit Type", appt.type],
      ...(previous ? [["Previous time", `${previous.date} · ${previous.slot}`]] : []),
      [previous ? "New date & time" : "Date & Time", `${appt.date} · ${appt.slot}`],
      ["Location", appt.room],
    ],
    total: ["Fee", `${appt.fee} EGP`],
    action: "My Appointments",
    onAction: () => {
      closeBookingModal();
      goPatientTab("appointments", { apptFilter: "upcoming" });
    },
  });
}

function confirmCashPayment(invoice) {
  showBookingModal({
    title: "Collect cash?",
    message: "Confirm that you received the consultation fee.",
    icon: "banknote",
    rows: [
      ["Reference", invoice.code], ["Patient", invoice.patient], ["Doctor", invoice.doctor],
      ["Date & Time", `${formatIsoDate(invoice.startAt)} · ${formatIsoTime(invoice.startAt)}`],
    ],
    total: ["Fee", `${invoice.amount} EGP`],
    action: "Confirm Payment",
    onAction: async (event) => {
      const button = event.currentTarget;
      const modal = document.getElementById("booking-modal");
      const close = document.getElementById("close-booking-modal");
      modal.setAttribute("aria-busy", "true");
      close.disabled = true;
      setButtonLoading(button, true, "Collecting...");
      let result;
      try {
        result = await apiRequest(`/api/appointments/${invoice.apptId}/confirm/`, {
          method: "POST", body: { method: "cash" },
        });
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        setButtonLoading(button, false);
        close.disabled = false;
        modal.removeAttribute("aria-busy");
      }
      if (!result) {
        closeBookingModal();
        await loadPortalDataForRole("receptionist");
        return;
      }
      const payment = result.payment;
      showBookingModal({
        title: "Cash collected",
        message: "Payment recorded and appointment confirmed.",
        icon: "receipt",
        rows: [
          ["Receipt", payment.receipt_number], ["Reference", result.code],
          ["Patient", result.patient.full_name], ["Doctor", formatDoctorName(result.doctor.full_name)],
          ["Paid at", `${formatIsoDate(payment.paid_at)} · ${formatIsoTime(payment.paid_at)}`],
        ],
        total: ["Amount paid", `${Number(payment.amount)} EGP`],
        action: "View Payments",
        onAction: () => {
          closeBookingModal();
          goRecTab("payments", { payFilter: "Paid" });
        },
      });
      await loadPortalDataForRole("receptionist");
    },
  });
}

async function bookCurrentDoctor(triggerBtn = null) {
  const doc = DOCTORS.find(d => d.id === state.selectedDoctorId) || DOCTORS[0];
  if (!doc || !state.selectedSlotIso) {
    showToast("Please select an available date and time slot.", "error");
    return false;
  }
  setButtonLoading(triggerBtn, true, "Booking...");
  try {
    const created = await apiRequest("/api/appointments/", {
      method: "POST",
      body: {
        doctor: doc.rawId,
        start_at: state.selectedSlotIso,
        visit_type: state.bookingVisitType,
        reason_for_visit: state.bookingNotes,
      },
    });
    const appt = mapPatientAppointment(created);
    clearPendingBooking();
    state.bookingNotes = "";
    state.bookingVisitType = "new";
    state.selectedSlot = "";
    state.selectedSlotIso = "";
    if (!await loadPortalDataForRole("patient")) return false;
    if (state.route === "doctor-details") {
      loadDoctorSlots(doc.id, state.selectedDate || getTodayIso(), "booking");
    }

    showVisitConfirmation(appt);
    return true;
  } catch (err) {
    showToast(err.message, "error");
    return false;
  } finally {
    setButtonLoading(triggerBtn, false);
  }
}

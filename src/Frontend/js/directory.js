// =========================================================================
// PUBLIC LANDING PAGE (Home, Specialties, Doctors, About, Contact)
// =========================================================================
function renderDoctorsGridHtml(inPortal = false) {
  if (state.loading.public) {
    return renderLoadingState("Loading doctors from server...");
  }
  if (state.errors.public) {
    return renderErrorBanner(state.errors.public, "data-retry-public");
  }
  const q = state.searchQuery.trim().toLowerCase();
  const filtered = DOCTORS.filter(d => {
    const matchSpec = state.selectedSpecialty === "all" || d.specialtyId === state.selectedSpecialty;
    const matchSearch = !q || matchesDisplayText(q, d.name, d.specialty, d.title);
    return matchSpec && matchSearch;
  });
  const activeSpecObj = SPECIALTIES.find(s => s.id === state.selectedSpecialty);
  const heading = activeSpecObj?.name || "all specialties";

  return `
    <p class="text-slate-500 text-xs sm:text-sm mb-4">${state.lang === "ar"
      ? `عدد الأطباء في ${activeSpecObj ? escapeHtml(trText(activeSpecObj.name)) : "كل التخصصات"}: <span class="font-semibold text-slate-800">${filtered.length}</span>`
      : `Showing <span class="font-semibold text-slate-800">${filtered.length}</span> ${filtered.length === 1 ? "doctor" : "doctors"} ${activeSpecObj ? "in" : "across"} <span class="font-semibold text-slate-800">${escapeHtml(heading)}</span>`}</p>
    ${filtered.length === 0 ? `
      <div class="bg-white rounded-2xl border border-slate-200 p-10 text-center">
        <i data-lucide="user-x" class="w-10 h-10 text-slate-300 mx-auto mb-3"></i>
        <h3 class="font-bold text-slate-800 text-lg">No doctors matched your filter</h3>
        <p class="text-sm text-slate-500 mt-1 mb-4">Try clearing your search or selecting "All" specialties.</p>
        <button id="reset-doc-filters" type="button" class="px-5 py-2 rounded-xl bg-[#0B2C52] text-white text-sm font-semibold">Reset Filters</button>
      </div>
    ` : `
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        ${filtered.map(d => `
          <div class="bg-white rounded-2xl border border-slate-200 p-5 hover:shadow-md hover:border-blue-200 transition flex flex-col justify-between gap-4">
            <div>
              <span class="inline-block px-2.5 py-0.5 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-[11px] font-semibold mb-2.5">${escapeHtml(d.specialty)}</span>
              <h3 class="font-bold text-[#0B2C52] text-base">${escapeHtml(d.name)}</h3>
              <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(d.title)}</p>
              <div class="flex items-center gap-3 mt-3 text-xs text-slate-600">
                ${d.yearsOfExperience ? `<span>${d.experience} Exp.</span><span>·</span>` : ""}
                <span class="font-semibold text-slate-800">${d.fee} EGP</span>
              </div>
            </div>
            <div class="flex items-center justify-between pt-3 border-t border-slate-100">
              ${state.route === "all-doctors" && (!state.user || state.user.role === "patient") ? `
                <button type="button" data-book-doctor="${d.id}" ${d.isAccepting ? "" : "disabled"} class="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold rounded-xl bg-[#0B2C52] text-white hover:bg-[#103D70] transition disabled:opacity-50">
                  <i data-lucide="calendar-plus" class="w-4 h-4"></i>
                  ${d.isAccepting ? "Book Appointment" : "Unavailable"}
                </button>
              ` : `<span class="text-[11px] text-slate-500">${escapeHtml(d.room)}</span>`}
              <button type="button" data-doc-id="${d.id}" data-in-portal="${inPortal}" class="view-doc-btn px-3.5 py-1.5 rounded-lg bg-[#EAF2FC] text-[#0B2C52] font-semibold text-xs hover:bg-[#0B2C52] hover:text-white transition">
                View Details
              </button>
            </div>
          </div>
        `).join("")}
      </div>
    `}
  `;
}

function renderDoctorDirectory(standalone) {
  return `
    <section id="sec-doctors" class="scroll-section ${standalone ? "py-7 sm:py-10 fade-in" : "py-12 lg:py-16"}">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-5">
          <div>
            ${standalone ? `
              <div class="flex items-center gap-2 text-xs text-slate-500 mb-3">
                <button type="button" data-scroll-sec="home" class="scroll-nav-btn text-[#1D63B8] font-semibold hover:underline">Home</button>
                <span aria-hidden="true">/</span> <span>Doctors</span>
              </div>
              <h1 class="text-3xl sm:text-4xl font-extrabold text-[#0B2C52]">All doctors</h1>
              <p class="mt-2 text-sm text-slate-500">Choose a specialty or search for a doctor to book an in-person visit.</p>
            ` : `
              <span class="text-xs font-bold uppercase tracking-wider text-[#1D63B8]">Doctors</span>
              <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52] mt-1">Find a doctor you can trust</h2>
            `}
          </div>
          <div class="relative w-full md:w-80">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"></i>
            <input id="doctor-search-input" type="text" value="${escapeHtml(state.searchQuery)}" placeholder="Search doctor name or specialty..." class="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
          </div>
        </div>

        <div class="flex flex-wrap gap-2 mb-6" id="doctor-pills-bar">
          <button type="button" data-filter-spec="all" class="doc-filter-pill px-4 py-1.5 rounded-full text-xs sm:text-sm font-semibold transition ${state.selectedSpecialty === "all" ? "bg-[#0B2C52] text-white shadow-sm" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"}">
            All
          </button>
          ${SPECIALTIES.map(s => `
            <button type="button" data-filter-spec="${s.id}" class="doc-filter-pill px-4 py-1.5 rounded-full text-xs sm:text-sm font-semibold transition ${state.selectedSpecialty === s.id ? "bg-[#0B2C52] text-white shadow-sm" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"}">
              ${s.name}
            </button>
          `).join("")}
        </div>

        <div id="doctors-grid-container">
          ${renderDoctorsGridHtml(false)}
        </div>
        ${standalone ? "" : `
          <div class="text-center mt-6">
            <button type="button" data-directory class="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold rounded-xl border border-blue-200 bg-white text-[#1D63B8] hover:bg-blue-50 transition">
              View all doctors <i data-lucide="arrow-right" class="w-4 h-4 rtl:rotate-180"></i>
            </button>
          </div>`}
      </div>
    </section>`;
}

function renderLanding() {
  return `
    <!-- 1. HOME SECTION -->
    <section id="sec-home" class="scroll-section bg-white border-b border-slate-200/70 min-h-[calc(100dvh-8rem)] flex items-center">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 w-full space-y-5">
        <div class="bg-[#EAF2FC] rounded-2xl p-6 sm:p-10 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center border border-blue-100/80">
          <div class="lg:col-span-7 space-y-4">
            <h1 class="text-3xl sm:text-5xl font-extrabold text-[#0B2C52] tracking-tight leading-[1.12]">
              Expert care.<br />One day at a time.
            </h1>
            <p class="text-slate-600 text-sm sm:text-base max-w-lg leading-relaxed">
              Book trusted specialists at Damanhour University Hospital. Simple scheduling from your first click to feeling better.
            </p>
            <div class="flex flex-wrap gap-3 pt-1">
              <button type="button" data-scroll-sec="doctors" class="scroll-nav-btn hover-card group flex items-center gap-3 bg-white border border-slate-200 rounded-xl pl-2 pr-3 py-2 text-left">
                <span class="w-9 h-9 rounded-lg bg-[#0B2C52] text-white flex items-center justify-center shrink-0"><i data-lucide="stethoscope" class="w-4 h-4"></i></span>
                <span class="leading-tight">
                  <span class="block text-sm font-bold text-[#0B2C52]">Our Doctors</span>
                  <span class="block text-[11px] text-slate-500">${DOCTORS.length} specialists</span>
                </span>
                <i data-lucide="arrow-right" class="w-4 h-4 text-[#1D63B8] ml-1"></i>
              </button>
              <button type="button" data-scroll-sec="specialties" class="scroll-nav-btn hover-card group flex items-center gap-3 bg-white border border-slate-200 rounded-xl pl-2 pr-3 py-2 text-left">
                <span class="w-9 h-9 rounded-lg bg-[#0B2C52] text-white flex items-center justify-center shrink-0"><i data-lucide="heart-pulse" class="w-4 h-4"></i></span>
                <span class="leading-tight">
                  <span class="block text-sm font-bold text-[#0B2C52]">Specialties</span>
                  <span class="block text-[11px] text-slate-500">${SPECIALTIES.length} departments</span>
                </span>
                <i data-lucide="arrow-right" class="w-4 h-4 text-[#1D63B8] ml-1"></i>
              </button>
            </div>
          </div>

          <div class="lg:col-span-5">
            <div class="bg-white rounded-2xl p-6 shadow-sm border border-slate-100 space-y-4">
              <h3 class="font-bold text-[#0B2C52] text-base sm:text-lg leading-snug">
                Getting the healthcare you need has never been easier.
              </h3>
              <div class="space-y-3.5 pt-1">
                <div class="flex items-start gap-3">
                  <span class="w-7 h-7 rounded-lg bg-[#EAF2FC] text-[#1D63B8] text-xs font-bold flex items-center justify-center shrink-0">01</span>
                  <div>
                    <div class="font-bold text-slate-900 text-xs sm:text-sm">Choose Your Doctor</div>
                    <p class="text-xs text-slate-500">Browse specialists across 6 medical departments.</p>
                  </div>
                </div>
                <div class="flex items-start gap-3">
                  <span class="w-7 h-7 rounded-lg bg-[#EAF2FC] text-[#1D63B8] text-xs font-bold flex items-center justify-center shrink-0">02</span>
                  <div>
                    <div class="font-bold text-slate-900 text-xs sm:text-sm">Pick Date &amp; Time</div>
                    <p class="text-xs text-slate-500">Select an available clinic slot that fits your day.</p>
                  </div>
                </div>
                <div class="flex items-start gap-3">
                  <span class="w-7 h-7 rounded-lg bg-[#EAF2FC] text-[#1D63B8] text-xs font-bold flex items-center justify-center shrink-0">03</span>
                  <div>
                    <div class="font-bold text-slate-900 text-xs sm:text-sm">Confirm Your Booking</div>
                    <p class="text-xs text-slate-500">Receive instant confirmation with clinic details.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-slate-200 px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm">
          <div>
            <h2 class="font-bold text-[#0B2C52] text-lg">Ready to book your appointment?</h2>
            <p class="text-xs sm:text-sm text-slate-500">Your health deserves the best care. Find your doctor today.</p>
          </div>
          <button id="banner-book-btn" type="button" class="px-5 py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shrink-0">
            Book an Appointment
          </button>
        </div>
      </div>
    </section>

    <!-- 2. ABOUT US SECTION -->
    <section id="sec-about" class="scroll-section max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-16 space-y-8">
      <div class="text-center max-w-2xl mx-auto space-y-2">
        <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52]">About Our Hospital</h2>
        <p class="text-sm font-semibold text-[#1D63B8]">Providing Quality Healthcare with Compassion and Excellence.</p>
        <p class="text-slate-600 text-xs sm:text-sm leading-relaxed pt-1">
          Welcome to One Day Hospital at Damanhour University Hospital, where your health and comfort come first. We are committed to delivering high-quality medical care through experienced doctors, modern facilities, and a patient-centered approach.
        </p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="navy-gradient text-white rounded-2xl p-7 shadow-md">
          <h3 class="text-xl font-bold mb-2">Our Mission</h3>
          <p class="text-blue-100 text-sm leading-relaxed">
            To deliver safe, accessible, and high-quality healthcare while ensuring every patient receives compassionate and personalized attention.
          </p>
        </div>
        <div class="bg-[#EAF2FC] text-[#0B2C52] rounded-2xl p-7 border border-blue-100">
          <h3 class="text-xl font-bold mb-2">Our Vision</h3>
          <p class="text-slate-600 text-sm leading-relaxed">
            To become a leading healthcare provider through medical excellence, innovation, and exceptional patient experience.
          </p>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div class="bg-[#EAF2FC] rounded-2xl p-5 border border-blue-100">
          <span class="inline-block px-2 py-0.5 rounded bg-white text-[#1D63B8] text-xs font-bold mb-2">01</span>
          <h4 class="font-bold text-[#0B2C52] text-sm">Expert Doctors</h4>
          <p class="text-xs text-slate-600 mt-1">Qualified specialists across key medical departments.</p>
        </div>
        <div class="bg-[#EAF2FC] rounded-2xl p-5 border border-blue-100">
          <span class="inline-block px-2 py-0.5 rounded bg-white text-[#1D63B8] text-xs font-bold mb-2">02</span>
          <h4 class="font-bold text-[#0B2C52] text-sm">Patient Care</h4>
          <p class="text-xs text-slate-600 mt-1">Your health and comfort are always our top priority.</p>
        </div>
        <div class="bg-[#EAF2FC] rounded-2xl p-5 border border-blue-100">
          <span class="inline-block px-2 py-0.5 rounded bg-white text-[#1D63B8] text-xs font-bold mb-2">03</span>
          <h4 class="font-bold text-[#0B2C52] text-sm">Easy Booking</h4>
          <p class="text-xs text-slate-600 mt-1">Book an in-person visit at the hospital.</p>
        </div>
      </div>
    </section>

    <!-- 3. SPECIALTIES SECTION -->
    <section id="sec-specialties" class="scroll-section bg-white border-y border-slate-200/70 py-12 lg:py-16">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      <div class="max-w-2xl mb-8">
        <span class="text-xs font-bold uppercase tracking-wider text-[#1D63B8]">Specialties</span>
        <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52] mt-1 mb-2">The right care, in one place</h2>
        <p class="text-slate-600 text-sm">Select a department to filter our board-certified physicians below.</p>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        ${state.loading.public ? `<div class="sm:col-span-2 lg:col-span-3">${renderLoadingState("Loading specialties...")}</div>` : state.errors.public ? `<div class="sm:col-span-2 lg:col-span-3">${renderErrorBanner(state.errors.public, "data-retry-public")}</div>` : SPECIALTIES.map(s => `
          <button type="button" data-specialty-jump="${s.id}" class="specialty-jump-btn text-left bg-white p-5 rounded-2xl border border-slate-200/80 hover:border-[#1D63B8] hover:shadow-md transition group">
            <div class="w-10 h-10 rounded-xl bg-[#EAF2FC] text-[#1D63B8] flex items-center justify-center mb-3 group-hover:bg-[#0B2C52] group-hover:text-white transition">
              <i data-lucide="${s.icon}" class="w-5 h-5"></i>
            </div>
            <h3 class="font-bold text-[#0B2C52] text-base mb-1">${s.name}</h3>
            <p class="text-xs text-slate-500 leading-relaxed mb-3">${s.desc}</p>
            <span class="text-xs font-semibold text-[#1D63B8] inline-flex items-center gap-1">
              ${s.count} Doctors <i data-lucide="arrow-down" class="w-3.5 h-3.5"></i>
            </span>
          </button>
        `).join("")}
      </div>
      </div>
    </section>

    ${renderDoctorDirectory(false)}

    <!-- 5. CONTACT US SECTION -->
    <section id="sec-contact" class="scroll-section bg-white border-t border-slate-200/70 py-12 pb-24 sm:pb-16 lg:py-16">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="max-w-2xl mb-8">
          <span class="text-xs font-bold uppercase tracking-wider text-[#1D63B8]">Contact Us</span>
          <h2 class="text-2xl sm:text-3xl font-extrabold text-[#0B2C52] mt-1 mb-2">We're here to help</h2>
          <p class="text-slate-600 text-sm">Questions about your visit? Reach out to our hospital support team.</p>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div class="lg:col-span-5 navy-gradient text-white rounded-2xl p-7 flex flex-col justify-between shadow-lg">
            <div class="space-y-5">
              <h3 class="text-xl font-bold">Let's talk about your care</h3>
              <div class="space-y-4 pt-1 text-sm">
                <div>
                  <div class="text-xs uppercase tracking-wider text-blue-200 font-semibold">Address</div>
                  <div class="text-blue-50 mt-0.5">Damanhour University Hospital<br />Damanhour, Beheira, Egypt</div>
                </div>
                ${state.publicSettings?.support_email ? `<div>
                  <div class="text-xs uppercase tracking-wider text-blue-200 font-semibold">Email</div>
                  <a href="mailto:${escapeHtml(state.publicSettings.support_email)}" dir="ltr" data-no-i18n class="text-blue-50 mt-0.5 inline-block break-all hover:underline">${escapeHtml(state.publicSettings.support_email)}</a>
                </div>` : ""}
                <div>
                  <div class="text-xs uppercase tracking-wider text-blue-200 font-semibold">Working Hours</div>
                  <div class="text-blue-50 mt-0.5">${escapeHtml(state.publicSettings?.working_hours || "Saturday – Thursday · 09:00 AM – 10:00 PM")}</div>
                </div>
              </div>
            </div>
            <p class="text-xs text-blue-200/80 pt-6 border-t border-white/15">We respond to all inquiries within 24 hours.</p>
          </div>

          <div class="lg:col-span-7 bg-slate-50 rounded-2xl border border-slate-200 p-6 sm:p-7">
            <h3 class="text-lg font-bold text-[#0B2C52] mb-4">Send an inquiry</h3>
            <form id="contact-form" class="space-y-3.5">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label class="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                  <input id="contact-name" type="text" required value="${escapeHtml(state.user ? (state.user.rawName || state.user.name || "") : "")}" placeholder="Your name" class="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
                </div>
                <div>
                  <label class="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
                  <input id="contact-email" type="email" required value="${escapeHtml(state.user?.email || "")}" placeholder="Enter your email address" class="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
                </div>
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
                <input id="contact-subject" type="text" required value="${state.contactSource === "it_support" ? "IT Support / Help Request" : ""}" placeholder="Appointment inquiry, feedback..." class="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1">Message</label>
                <textarea id="contact-msg" rows="3" required placeholder="How can we help you?" class="w-full px-3.5 py-2.5 rounded-xl bg-white border border-slate-200 text-sm focus:outline-none focus:border-[#1D63B8]"></textarea>
              </div>
              <button type="submit" class="w-full sm:w-auto px-8 py-2.5 rounded-xl bg-[#0B2C52] text-white font-semibold text-sm hover:bg-[#103D70] transition shadow-sm">
                Send Message
              </button>
            </form>
          </div>
        </div>
      </div>
    </section>
  `;
}

// =========================================================================
// SUB-VIEWS (Public Doctor Details, Auth Flow)
// =========================================================================
function renderClinicSchedule(doc) {
  const rows = new Map();
  for (const slot of doc.workingDays) {
    const range = `${to12HourTime(slot.start_time)} – ${to12HourTime(slot.end_time)}`;
    if (!rows.has(range)) rows.set(range, new Set());
    rows.get(range).add(slot.weekday);
  }
  if (!rows.size) return "";
  return `<div class="border-t border-slate-100 pt-4">
    <h3 class="text-xs font-bold text-slate-900 uppercase tracking-wider mb-3">Clinic schedule</h3>
    <div class="space-y-3">${Array.from(rows, ([range, weekdays]) => `
      <div class="flex flex-wrap items-center justify-between gap-2 text-xs font-medium">
        <div class="flex flex-wrap gap-1.5">${WEEKDAYS_ORDERED.filter(w => weekdays.has(w.weekday)).map(w =>
          `<span class="rounded-lg bg-[#EAF2FC] px-2 py-1.5 text-[#1D63B8]">${w.day}</span>`).join("")}
        </div>
        <span class="text-slate-600">${escapeHtml(range)}</span>
      </div>`).join("")}</div>
  </div>`;
}

function renderDoctorDetails() {
  const doc = DOCTORS.find(d => d.id === state.selectedDoctorId);
  if (!doc) {
    return `<section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">${state.loading.public ? renderLoadingState("Loading doctor details...") : renderErrorBanner(state.errors.public || "Doctor not found.", "data-retry-public")}</section>`;
  }
  return `
    <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 fade-in">
      <div class="flex flex-wrap items-start justify-between gap-4 mb-6">
        <div>
          <div class="flex items-center gap-2 text-xs font-medium text-slate-500 mb-3">
            <button type="button" data-directory class="text-[#1D63B8] hover:underline">All doctors</button>
            <span aria-hidden="true">/</span><span>Doctor profile</span>
          </div>
          <h1 class="text-3xl sm:text-4xl font-extrabold text-[#0B2C52]">${escapeHtml(doc.name)}</h1>
          <p class="text-sm text-slate-600 mt-2">${escapeHtml(doc.title)} · Damanhour University Hospital</p>
        </div>
        <button type="button" data-directory class="inline-flex items-center gap-1.5 text-sm font-semibold text-[#1D63B8] hover:underline">
          <i data-lucide="arrow-left" class="w-4 h-4 rtl:rotate-180"></i> Back to Doctors
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div class="lg:col-span-7">
          <div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
            <div>
              <span class="inline-block px-3 py-1 rounded-full bg-[#EAF2FC] text-[#1D63B8] text-xs font-semibold mb-3">${escapeHtml(doc.specialty)}</span>
              <h2 class="text-xl font-bold text-[#0B2C52] mb-1.5">About the Doctor</h2>
              <p class="text-sm text-slate-600 leading-relaxed">${escapeHtml(doc.bio)}</p>
              <div class="flex flex-wrap gap-4 mt-4 text-xs font-medium text-slate-600">
                <span class="inline-flex items-center gap-1.5"><i data-lucide="clock" class="w-4 h-4 text-[#1D63B8]"></i> ${doc.slotDuration} min consultation</span>
                ${doc.yearsOfExperience ? `<span class="inline-flex items-center gap-1.5"><i data-lucide="award" class="w-4 h-4 text-[#1D63B8]"></i> ${doc.experience} Exp.</span>` : ""}
                <span class="inline-flex items-center gap-1.5"><i data-lucide="map-pin" class="w-4 h-4 text-[#1D63B8]"></i> ${escapeHtml(doc.room)}</span>
              </div>
            </div>
            ${renderClinicSchedule(doc)}
            <div class="border-t border-slate-100 pt-4">
              <h3 class="text-xs font-bold text-slate-900 uppercase tracking-wider mb-2.5">Qualifications &amp; Education</h3>
              <ul class="space-y-1.5">
                ${doc.education.map(e => `
                  <li class="flex items-center gap-2 text-sm text-slate-700">
                    <i data-lucide="check-circle-2" class="w-4 h-4 text-emerald-600 shrink-0"></i> ${escapeHtml(e)}
                  </li>
                `).join("")}
              </ul>
            </div>
            <div class="border-t border-slate-100 pt-4 flex items-center justify-between text-sm">
              <span class="text-slate-500">Languages Spoken</span>
              <span class="font-semibold text-slate-800">${escapeHtml(doc.languages.join(" · "))}</span>
            </div>
          </div>
        </div>

        <div class="lg:col-span-5">
          <div class="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
            <div class="flex items-center justify-between pb-4 border-b border-slate-100 mb-4">
              <div>
                <span class="text-xs text-slate-500">Consultation Fee</span>
                <div class="text-2xl font-extrabold text-[#0B2C52]">${doc.fee} EGP</div>
              </div>
              <span class="px-3 py-1 rounded-full ${doc.isAccepting ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"} text-xs font-semibold">${doc.isAccepting ? "Accepting Bookings" : "Unavailable"}</span>
            </div>

            <div class="space-y-4">
              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-1.5">Select Visit Date</label>
                <input id="booking-date-input" type="date" value="${state.selectedDate}" min="${getTodayIso()}" max="${getBookingMaxDateIso()}" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-800 focus:outline-none focus:border-[#1D63B8]" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-700 mb-2">Available Time Slots</label>
                ${!doc.isAccepting ? `<div class="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800">This doctor is currently not accepting new appointments.</div>` : `<div data-public-slot-list class="max-h-[10.5rem] overflow-y-auto p-0.5">${renderSlotPickerHtml(state.availableSlots, state.selectedSlotIso, "slot-btn", "booking")}</div>`}
              </div>

              ${state.user && state.user.role !== "patient" ? `
                <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600 text-center">
                  Signed in as ${capitalize(state.user.role)}. ${state.user.role === "receptionist" ? "Use the Reception Portal to book for a patient." : "Use a patient account to book a clinic visit."}
                </div>
              ` : `
                ${visitTypePicker("pt-book-type", state.bookingVisitType)}
                <button id="confirm-book-btn" type="button" ${state.loading.slots || (state.user && !state.selectedSlotIso) || !doc.isAccepting ? "disabled" : ""} class="w-full py-3 rounded-xl bg-[#0B2C52] text-white font-bold text-sm hover:bg-[#103D70] transition shadow-md flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed">
                  <i data-lucide="calendar-check" class="w-4 h-4"></i>
                  Book Appointment
                </button>
                ${!state.user ? `<p class="text-xs text-center text-slate-500">You will be asked to sign in to complete your booking with ${escapeHtml(doc.name)}.</p>` : ""}
              `}
            </div>
          </div>
        </div>
      </div>
    </section>
  `;
}

function refreshDoctorsOnly(inPortal = false) {
  const grid = document.getElementById("doctors-grid-container");
  const pills = document.getElementById("doctor-pills-bar");
  if (pills) {
    pills.querySelectorAll(".doc-filter-pill").forEach(btn => {
      const active = btn.dataset.filterSpec === state.selectedSpecialty;
      btn.className = `doc-filter-pill px-4 py-1.5 rounded-full text-xs sm:text-sm font-semibold transition ${active ? "bg-[#0B2C52] text-white shadow-sm" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"}`;
    });
  }
  if (grid) {
    grid.innerHTML = renderDoctorsGridHtml(inPortal);
    if (window.lucide) lucide.createIcons();
    decorateCards();
    bindDoctorGridActions();
    if (state.lang === "ar") translateTree(grid);
  }
}

function bindDoctorGridActions() {
  document.getElementById("reset-doc-filters")?.addEventListener("click", () => {
    state.selectedSpecialty = "all";
    state.searchQuery = "";
    const inp = document.getElementById("doctor-search-input");
    if (inp) inp.value = "";
    refreshDoctorsOnly(state.route === "patient-portal");
  });

  document.querySelectorAll("[data-book-doctor]").forEach(btn => {
    btn.addEventListener("click", () => {
      const doctorId = btn.dataset.bookDoctor;
      if (!state.user) showGuestBooking(doctorId, false);
      else if (state.user.role === "patient") goPatientTab("book-step", { doctorId });
    });
  });
  document.querySelectorAll(".view-doc-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      if (btn.dataset.inPortal === "true" || (state.user?.role === "patient" && state.route !== "all-doctors")) {
        goPatientTab("book-step", { doctorId: btn.dataset.docId });
      } else {
        navigate("doctor-details", { doctorId: btn.dataset.docId });
      }
    });
  });
}

function bindDirectoryEvents() {
  const handleBookEntry = () => {
    state.searchQuery = "";
    state.selectedSpecialty = "all";
    if (state.user?.role === "patient") goPatientTab("doctors");
    else navigate("all-doctors");
  };
  document.getElementById("hero-book-btn")?.addEventListener("click", handleBookEntry);
  document.getElementById("banner-book-btn")?.addEventListener("click", handleBookEntry);

  document.querySelectorAll(".specialty-jump-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      state.searchQuery = "";
      navigate("all-doctors", { specialty: btn.dataset.specialtyJump });
    });
  });

  document.querySelectorAll(".doc-filter-pill").forEach(btn => {
    btn.addEventListener("click", () => {
      state.selectedSpecialty = btn.dataset.filterSpec;
      refreshDoctorsOnly(state.route === "patient-portal");
    });
  });

  document.getElementById("doctor-search-input")?.addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    refreshDoctorsOnly(state.route === "patient-portal");
  });

  bindDoctorGridActions();

  // Public Doctor Details & Slot Picker
  document.getElementById("booking-date-input")?.addEventListener("change", (e) => {
    state.selectedDate = e.target.value;
    loadDoctorSlots(state.selectedDoctorId, state.selectedDate, "booking");
  });
  document.querySelectorAll(".slot-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      state.selectedSlot = btn.dataset.slot;
      state.selectedSlotIso = btn.dataset.slotIso || "";
      const offset = btn.closest("[data-public-slot-list]")?.scrollTop;
      renderApp();
      const selected = document.querySelector(".slot-btn[aria-pressed=true]");
      if (selected && offset !== undefined) {
        selected.closest("[data-public-slot-list]").scrollTop = offset;
        selected.focus({ preventScroll: true });
      }
    });
  });
  document.getElementById("confirm-book-btn")?.addEventListener("click", (e) => {
    if (!state.user) {
      showGuestBooking(state.selectedDoctorId, true);
      return;
    }
    goPatientTab("book-step", { doctorId: state.selectedDoctorId, requestedSlot: state.selectedSlotIso });
  });

}

function bindContactEvents() {
  // Contact / IT Support / Help form
  document.getElementById("contact-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const nameCheck = validateFullName(document.getElementById("contact-name")?.value || "");
    if (nameCheck.error) { showToast(nameCheck.error, "error"); return; }
    const emailVal = (document.getElementById("contact-email")?.value || "").trim();
    const emailErr = validateEmail(emailVal);
    if (emailErr) { showToast(emailErr, "error"); return; }
    const subject = (document.getElementById("contact-subject")?.value || "").trim();
    if (subject.length < 2) { showToast("Please enter a subject (at least 2 characters).", "error"); return; }
    const message = (document.getElementById("contact-msg")?.value || "").trim();
    if (message.length < 5) { showToast("Please enter your message (at least 5 characters).", "error"); return; }
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Sending...");
    try {
      const contactResponse = await apiRequest("/api/contact/", {
        method: "POST",
        optionalAuth: true,
        body: {
          name: nameCheck.value,
          email: emailVal.toLowerCase(),
          subject,
          message,
          source: state.contactSource === "it_support" ? "it_support" : "contact",
        },
      });
      state.contactSource = "contact";
      showToast(contactResponse?.detail || "Message sent! Our support team will reply shortly.");
      e.target.reset();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });

}

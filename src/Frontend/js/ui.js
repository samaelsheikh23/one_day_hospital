// Shared UI state helpers for Loading, Error, and Button feedback
function renderLoadingState(message = "Loading from server...") {
  return `
    <div class="bg-white rounded-2xl border border-slate-200 p-8 flex flex-col items-center justify-center gap-3 text-center">
      <div class="w-8 h-8 rounded-full border-2 border-[#0B2C52] border-t-transparent animate-spin"></div>
      <p class="text-sm font-medium text-slate-600">${message}</p>
    </div>
  `;
}

function renderErrorBanner(message, retryAttr = "") {
  if (!message) return "";
  return `
    <div class="bg-rose-50 border border-rose-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-rose-800 text-xs sm:text-sm">
      <div class="flex items-center gap-2.5">
        <i data-lucide="alert-circle" class="w-4 h-4 text-rose-600 shrink-0"></i>
        <span>${message}</span>
      </div>
      ${retryAttr ? `<button type="button" ${retryAttr} class="px-3 py-1.5 rounded-lg bg-white border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 transition">Retry</button>` : ""}
    </div>
  `;
}

function setButtonLoading(btn, isLoading, loadingText = "Please wait...") {
  if (!btn) return;
  if (isLoading) {
    if (!btn.dataset.origHtml) btn.dataset.origHtml = btn.innerHTML;
    btn.disabled = true;
    btn.classList.add("opacity-70", "cursor-not-allowed");
    btn.innerHTML = `<span class="inline-flex items-center justify-center gap-2"><span class="w-3.5 h-3.5 rounded-full border-2 border-current border-t-transparent animate-spin"></span><span>${loadingText}</span></span>`;
  } else {
    btn.disabled = false;
    btn.classList.remove("opacity-70", "cursor-not-allowed");
    if (btn.dataset.origHtml) {
      btn.innerHTML = btn.dataset.origHtml;
      delete btn.dataset.origHtml;
    }
  }
}

// =========================================================================
// HELPERS
// =========================================================================
function showToast(message, type = "success") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  const colors = type === "error"
    ? "bg-rose-600 text-white"
    : type === "info"
    ? "bg-[#0B2C52] text-white"
    : "bg-emerald-600 text-white";
  toast.className = `flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-lg text-sm font-medium fade-in ${colors}`;
  const text = state.lang === "ar" ? trText(String(message ?? "")) : String(message ?? "");
  toast.innerHTML = `<i data-lucide="${type === "error" ? "alert-circle" : "check-circle-2"}" class="w-4 h-4 shrink-0"></i><span>${escapeHtml(text)}</span>`;
  container.appendChild(toast);
  if (window.lucide) lucide.createIcons();
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transition = "opacity 0.3s ease";
    setTimeout(() => toast.remove(), 300);
  }, 3200);
}

// ----- Theme (Light Mode / Dark Mode) -----
const THEME_KEY = "odh-theme";
try { state.theme = localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light"; } catch (e) { state.theme = "light"; }

function applyTheme() {
  const isDark = state.theme === "dark";
  document.documentElement.classList.toggle("dark", isDark);
  document.documentElement.setAttribute("data-theme", state.theme);
}

function themeSelectHtml() {
  return `
    <select data-theme-select aria-label="Theme" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
      <option value="light" ${state.theme === "light" ? "selected" : ""}>Light Mode</option>
      <option value="dark" ${state.theme === "dark" ? "selected" : ""}>Dark Mode</option>
    </select>`;
}

function themeButtonHtml(extra = "") {
  const isDark = state.theme === "dark";
  const label = isDark ? "Light" : "Dark";
  const tip = isDark ? "Switch to Light Mode" : "Switch to Dark Mode";
  return `<button type="button" data-theme-toggle title="${tip}" aria-label="${tip}" class="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl text-sm font-semibold text-[#0B2C52] border border-slate-200 hover:bg-slate-50 transition ${extra}"><i data-lucide="${isDark ? "sun" : "moon"}" class="w-4 h-4"></i><span>${label}</span></button>`;
}

function syncUserPreferencesToApi(prefs) {
  if (!state.user || !getAccessToken()) return Promise.resolve();
  return apiRequest("/api/accounts/me/", {
    method: "PATCH",
    body: { preferences: prefs },
  }).catch(err => showToast(err.message, "error"));
}

function setTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  try { localStorage.setItem(THEME_KEY, state.theme); } catch (e) {}
  applyTheme();
  renderApp();
  renderChatbot();
  if (state.lang === "ar") translateTree(document.body);
  syncUserPreferencesToApi({ theme: state.theme });
}

function passwordInputHtml({ id, attrs = "", placeholder = "", cls = "w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm" }) {
  const phAttr = placeholder ? ` placeholder="${placeholder}"` : "";
  return `
    <div class="relative">
      <input id="${id}" type="password" ${attrs}${phAttr} class="${cls} pw-input pr-10" />
      <button type="button" data-toggle-pw="${id}" aria-label="Show password" title="Show password"
        class="pw-toggle-btn absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none">
        <i data-lucide="eye" class="w-4 h-4"></i>
      </button>
    </div>
  `;
}

// ----- Language (one choice for the whole site) -----
const LANG_KEY = "odh-lang";
try { state.lang = localStorage.getItem(LANG_KEY) === "ar" ? "ar" : "en"; } catch (e) { state.lang = "en"; }

function langSelectHtml() {
  return `
    <select data-lang-select aria-label="Language" class="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white">
      <option value="en" ${state.lang === "en" ? "selected" : ""}>English</option>
      <option value="ar" ${state.lang === "ar" ? "selected" : ""}>العربية</option>
    </select>`;
}

function langButtonHtml(extra = "") {
  return `<button type="button" data-lang-toggle data-no-i18n class="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl text-sm font-semibold text-[#0B2C52] border border-slate-200 hover:bg-slate-50 transition ${extra}"><i data-lucide="globe" class="w-4 h-4"></i>${state.lang === "ar" ? "الإنجليزية" : "العربية"}</button>`;
}

function setLanguage(lang) {
  state.lang = lang === "ar" ? "ar" : "en";
  try { localStorage.setItem(LANG_KEY, state.lang); } catch (e) {}
  state.chatbotSuggestions = defaultChatSuggestions();
  applyDirection();
  renderApp();
  renderChatbot();
  translateTree(document.body);
  syncUserPreferencesToApi({ lang: state.lang });
}

// ----- Profile photos -----
// Older versions cached images by role, which could show another user's photo.
try { localStorage.removeItem("odh-photos"); } catch (e) {}

function initialsOf(name) {
  const displayName = state.lang === "ar" ? trText(String(name)) : String(name);
  const cleanName = displayName.trim().replace(/^(?:Dr|د)\.\s*/i, "");
  return (Array.from(cleanName)[0] || "?").toUpperCase();
}

function avatarHtml(role, name, cls, photo = state.profilePhoto) {
  const attr = `data-avatar="${role}"`;
  return photo
    ? `<img ${attr} src="${escapeHtml(photo)}" alt="${escapeHtml(name)}" class="${cls} rounded-full object-cover shrink-0" />`
    : `<div ${attr} class="${cls} rounded-full bg-[#0B2C52] text-white font-bold flex items-center justify-center shrink-0">${escapeHtml(initialsOf(name))}</div>`;
}

function photoEditorHtml(role, name) {
  return `
    <div data-photo-editor class="flex flex-col items-center gap-1.5 shrink-0">
      <label class="relative cursor-pointer group flex flex-col items-center gap-2" title="Change photo">
        <span data-photo-preview class="relative">
          ${avatarHtml(role, name, "w-20 h-20 text-xl")}
          <span class="absolute -bottom-1 -right-1 w-8 h-8 rounded-full bg-[#1D63B8] text-white border-2 border-white flex items-center justify-center group-hover:bg-[#0B2C52]"><i data-lucide="camera" class="w-4 h-4"></i></span>
        </span>
        <input type="file" accept="image/*" data-photo-input="${role}" class="sr-only" aria-label="Upload profile photo" />
        <span class="text-[11px] font-semibold text-[#1D63B8]">Change photo</span>
      </label>
      <button type="button" data-photo-remove="${role}" class="text-[11px] text-rose-600 hover:underline ${state.profilePhoto ? "" : "hidden"}">Remove</button>
    </div>
  `;
}

// Keep the draft on the edit form. Cancel or navigation discards it automatically.
function previewPhoto(editor, dataUrl) {
  if (!editor.isConnected) return;
  editor.dataset.draft = dataUrl;
  editor.querySelector("[data-avatar]").outerHTML =
    avatarHtml(state.user.role, state.user.name, "w-20 h-20 text-xl", dataUrl);
  editor.querySelector("[data-photo-remove]").classList.toggle("hidden", !dataUrl);
}

function photoChanges(form) {
  const draft = form.querySelector("[data-photo-editor]")?.dataset.draft;
  return draft === undefined ? {} : { profile_photo: draft };
}

async function readPhoto(input, file) {
  if (!file) return;
  const editor = input.closest("[data-photo-editor]");
  const submit = input.form.querySelector('[type="submit"]');
  const remove = editor.querySelector("[data-photo-remove]");
  const url = URL.createObjectURL(file);
  input.disabled = submit.disabled = remove.disabled = true;
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const side = Math.min(img.width, img.height);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 256;
    canvas.getContext("2d").drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 256, 256);
    previewPhoto(editor, canvas.toDataURL("image/jpeg", 0.85));
  } catch (err) {
    showToast("Please choose a valid image file", "error");
  } finally {
    URL.revokeObjectURL(url);
    input.disabled = submit.disabled = remove.disabled = false;
  }
}

// ----- Shared portal layout (patient, doctor, receptionist, admin) -----
function portalShell({ role, roleLabel, name, subtitle, items, tabAttr, tabClass, isActive, logoutId, body }) {
  const current = items.find(i => isActive(i.id));
  return `
    <div class="portal ${state.sidebarOpen ? "open" : ""} h-full min-h-0 flex relative overflow-hidden bg-[#F8FAFC]">
      <div class="portal-backdrop"></div>
      <aside id="portal-sidebar" class="portal-sidebar">
        <div class="portal-sidebar-inner flex flex-col justify-between gap-4 p-4 overflow-y-auto">
          <div>
            <div class="flex flex-col items-center text-center pb-4 mb-3 border-b border-slate-100">
              ${avatarHtml(role, name, "w-14 h-14 text-base")}
              <div class="text-sm font-bold text-slate-900 mt-2">${name}</div>
              <div class="text-[11px] text-slate-500">${subtitle}</div>
            </div>
            <nav class="space-y-1" aria-label="${roleLabel}">
              ${items.map(item => {
                const active = isActive(item.id);
                return `
                  <button type="button" ${tabAttr}="${item.id}" class="${tabClass} w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-semibold transition ${active ? "bg-[#EAF2FC] text-[#0B2C52]" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"}">
                    <span class="flex items-center gap-2.5">
                      <i data-lucide="${item.icon}" class="w-4 h-4 ${active ? "text-[#1D63B8]" : "text-slate-400"}"></i>
                      <span>${item.label}</span>
                    </span>
                    ${item.id === "notifications" ? `<span data-notification-count ${item.badge ? "" : "hidden"} class="px-1.5 py-0.5 rounded-full bg-[#0B2C52] text-white text-[10px]">${item.badge}</span>` : ""}
                  </button>`;
              }).join("")}
            </nav>
          </div>
          <div class="space-y-3 pt-3 border-t border-slate-100">
            <div class="hover-card p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-xs font-bold text-slate-800">IT Support &amp; Help</div>
              <div class="text-[11px] text-slate-500 mt-0.5">Need help with the system?</div>
              ${state.publicSettings?.support_email ? `
                <a href="mailto:${escapeHtml(state.publicSettings.support_email)}" class="block text-[11px] text-[#1D63B8] mt-1 break-all hover:underline">
                  <bdi dir="ltr" data-no-i18n>${escapeHtml(state.publicSettings.support_email)}</bdi>
                </a>` : ""}
              <button type="button" data-scroll-sec="contact" data-support-contact="1" class="scroll-nav-btn text-[11px] font-semibold text-[#1D63B8] hover:underline mt-1.5 inline-block"><span>Contact Support</span> <span class="rtl-flip inline-block">→</span></button>
            </div>
            <button id="${logoutId}" data-logout type="button" class="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-semibold text-rose-600 hover:bg-rose-50 transition">
              <i data-lucide="log-out" class="w-4 h-4"></i><span>Logout</span>
            </button>
          </div>
        </div>
      </aside>
      <div class="flex-1 min-w-0 min-h-0 flex flex-col overflow-hidden">
        <div class="shrink-0 bg-white border-b border-slate-200 px-3 py-2 flex items-center gap-3">
          <button id="sidebar-toggle" type="button" aria-controls="portal-sidebar" aria-expanded="${state.sidebarOpen}" aria-label="Show or hide menu" class="p-2 rounded-lg border border-slate-200 text-[#0B2C52] hover:bg-slate-100 transition shrink-0">
            <i data-lucide="menu" class="w-5 h-5"></i>
          </button>
          <div class="text-xs text-slate-500 truncate min-w-0">${roleLabel}${current ? ` / <span class="font-semibold text-[#0B2C52]">${current.label}</span>` : ""}</div>
        </div>
        <div id="portal-main" class="flex-1 min-h-0 overflow-y-auto overflow-x-hidden p-3.5 sm:p-6 lg:p-8 pb-20 sm:pb-8">
          <div class="max-w-6xl mx-auto">${body}</div>
        </div>
      </div>
    </div>
  `;
}

function setSidebar(open) {
  state.sidebarOpen = open;
  document.querySelector(".portal")?.classList.toggle("open", open);
  document.getElementById("sidebar-toggle")?.setAttribute("aria-expanded", open);
}

function decorateCards() {
  document.querySelectorAll("#app-root .rounded-2xl, #app-root .rounded-3xl").forEach(el => {
    if (el.classList.contains("hover-card")) return;
    const big = el.offsetHeight > 330 || el.matches("form") || el.querySelector("form, table, input, select, textarea");
    el.classList.add(big ? "hover-card-soft" : "hover-card");
  });
}

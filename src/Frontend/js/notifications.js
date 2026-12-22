// The bell uses the same account-specific list as the portal.
function accountNotifications() {
  switch (state.user?.role) {
    case "admin": return state.adminNotifications;
    case "doctor": return state.doctorNotifications;
    case "receptionist": return state.recNotifications;
    default: return state.notifications;
  }
}

function renderNotificationRows(items, emptyMessage) {
  if (!items.length) {
    return `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">${emptyMessage}</div>`;
  }
  return items.map(n => `
    <button type="button" data-notification-id="${escapeHtml(n.id)}" class="w-full text-left p-4 rounded-2xl border transition flex items-start justify-between gap-4 ${n.unread ? "bg-[#EAF2FC] border-blue-200" : "bg-white border-slate-200"}">
      <div class="flex items-start gap-3">
        <span class="w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${n.unread ? "bg-[#1D63B8]" : "bg-slate-300"}"></span>
        <div>
          <div class="text-sm font-bold text-slate-900">${escapeHtml(n.title)}</div>
          <div class="text-xs text-slate-600 mt-0.5">${escapeHtml(n.body)}</div>
        </div>
      </div>
      <span class="text-[11px] text-slate-400 whitespace-nowrap">${escapeHtml(n.time)}</span>
    </button>
  `).join("");
}

const notificationMenu = (() => {
  const panel = document.getElementById("notification-dropdown");
  const list = document.getElementById("notification-list");
  const status = document.getElementById("notification-status");
  const readAll = document.getElementById("notification-read-all");
  const dismiss = document.getElementById("notification-close");
  const icons = { Booking: "calendar-check", Payment: "receipt", Schedule: "clock", System: "bell" };
  let anchor = null;
  let request = 0;

  function position() {
    if (!anchor) return;
    if (!anchor.offsetWidth) return close();
    const bell = anchor.getBoundingClientRect();
    const width = panel.offsetWidth;
    const left = Math.max(12, Math.min(bell.left + bell.width / 2 - width / 2, innerWidth - width - 12));
    panel.style.left = `${left}px`;
    panel.style.top = `${bell.bottom + 10}px`;
  }

  function close(restoreFocus = false) {
    if (!anchor) return false;
    request++;
    anchor.setAttribute("aria-expanded", "false");
    if (restoreFocus) anchor.focus({ preventScroll: true });
    anchor = null;
    panel.hidden = true;
    list.replaceChildren();
    status.textContent = "";
    return true;
  }

  function updateIndicators(items) {
    const unread = items.filter(n => n.unread).length;
    document.querySelectorAll("[data-unread-dot]").forEach(dot => { dot.hidden = !unread; });
    const badge = document.querySelector("[data-notification-count]");
    if (badge) {
      badge.hidden = !unread;
      badge.textContent = unread;
    }
    readAll.hidden = !unread;
  }

  function render() {
    const items = accountNotifications();
    updateIndicators(items);
    const scroll = list.scrollTop;
    list.innerHTML = items.map(n => `
      <button type="button" data-notification-id="${escapeHtml(n.id)}" ${n.unread ? "" : "disabled"}
        class="w-full flex items-start gap-3 text-start px-4 py-3 ${n.unread ? "bg-blue-50 hover:bg-slate-100" : "bg-white"}">
        <span class="rounded-full p-2 shrink-0 ${n.unread ? "bg-white text-[#1D63B8]" : "bg-slate-100 text-slate-500"}">
          <i data-lucide="${icons[n.category] || "bell"}" class="w-4 h-4"></i>
        </span>
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-semibold text-slate-900">${escapeHtml(n.title)}</span>
          <span class="block text-xs text-slate-600 mt-1 leading-relaxed">${escapeHtml(n.body)}</span>
          <span class="block text-[11px] text-slate-500 mt-1">${escapeHtml(n.time)}</span>
        </span>
        ${n.unread ? '<span class="mt-1.5 rounded-full bg-[#1D63B8] w-2 h-2 shrink-0"><span class="sr-only">unread</span></span>' : ""}
      </button>`).join("");
    if (window.lucide) lucide.createIcons();
    if (state.lang === "ar") translateTree(panel);
    list.scrollTop = scroll;
  }

  async function refresh() {
    const id = ++request;
    const items = accountNotifications();
    const results = new Map();
    panel.setAttribute("aria-busy", "true");
    if (!items.length) status.textContent = "Loading from server...";
    try {
      // Use our own API path for each page, even when the server returns an absolute next URL.
      for (let page = 1; ; page++) {
        const data = await apiRequest(`/api/notifications/?page_size=200&page=${page}`);
        if (id !== request) return;
        const previousSize = results.size;
        for (const row of data.results) results.set(row.id, mapNotification(row));
        if (!data.next || results.size === previousSize) break;
      }
      items.splice(0, items.length, ...results.values());
      status.textContent = items.length ? "" : "No notifications.";
      render();
    } catch (err) {
      if (id === request) status.textContent = err.message;
    } finally {
      if (id === request) panel.removeAttribute("aria-busy");
    }
  }

  function toggle(button) {
    if (anchor === button) return close();
    document.getElementById("mobile-menu").classList.add("hidden");
    anchor = button;
    anchor.setAttribute("aria-expanded", "true");
    panel.hidden = false;
    render();
    position();
    dismiss.focus({ preventScroll: true });
    refresh();
  }

  async function markRead(item = null, announce = false) {
    const items = accountNotifications();
    const session = sessionVersion;
    try {
      const action = item ? `${item.rawId}/read` : "read-all";
      await apiRequest(`/api/notifications/${action}/`, { method: "POST" });
      if (session !== sessionVersion) return;
      items.forEach(n => { if (!item || n.id === item.id) n.unread = false; });
      if (announce) {
        showToast("All notifications marked as read", state.user.role === "patient" ? "info" : "success");
      }
      // Only the full notifications screen needs a redraw. Leave forms and scroll positions intact.
      const tab = {patient: state.patientTab, doctor: state.doctorTab, admin: state.adminTab, receptionist: state.recTab};
      if (state.route.endsWith("-portal") && tab[state.user.role] === "notifications") {
        const buttonId = anchor?.id;
        const scroll = list.scrollTop;
        renderApp();
        if (buttonId) {
          toggle(document.getElementById(buttonId));
          list.scrollTop = scroll;
        }
      } else if (anchor) {
        render();
        // An earlier list response may still contain the previous unread status.
        if (panel.hasAttribute("aria-busy")) refresh();
      } else {
        updateIndicators(items);
      }
    } catch (err) {
      if (session === sessionVersion) showToast(err.message, "error");
    }
  }

  readAll.addEventListener("click", () => markRead());
  function onNotificationClick(e) {
    if (e.target.closest("[data-mark-all-read]")) return markRead(null, true);
    const row = e.target.closest("[data-notification-id]");
    if (!row) return;
    const item = accountNotifications().find(n => n.id === row.dataset.notificationId);
    if (item?.unread) markRead(item);
  }

  list.addEventListener("click", onNotificationClick);
  document.getElementById("app-root").addEventListener("click", onNotificationClick);
  dismiss.addEventListener("click", () => close(true));
  document.addEventListener("click", e => {
    if (anchor && !e.composedPath().includes(panel) && !e.composedPath().includes(anchor)) close();
  });
  window.addEventListener("resize", position);
  return { toggle, close };
})();

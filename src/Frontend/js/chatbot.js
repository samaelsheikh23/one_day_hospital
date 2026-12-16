// =========================================================================
// FLOATING HOSPITAL ASSISTANT CHATBOT (BOTTOM-LEFT)
// =========================================================================
function resetChatSession() {
  state.chatbotOpen = false;
  state.chatbotUseAI = false;
  state.chatbotSessionId = "";
  state.chatbotMessages = [];
  state.chatbotSuggestions = defaultChatSuggestions();
  try { localStorage.removeItem("odh_chat_sid"); } catch (e) {}
  renderChatbot();
}

function saveChatSessionId(sid) {
  if (!sid) return;
  state.chatbotSessionId = sid;
  try { localStorage.setItem("odh_chat_sid", sid); } catch (e) {}
}

function hasArabicText(raw) {
  return /[\u0600-\u06FF]/.test(String(raw || ""));
}

function formatChatText(raw) {
  return escapeHtml(raw)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^\*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/\n/g, "<br/>");
}

function defaultChatSuggestions() {
  if (state.lang === "ar") {
    const list = ["إيه التخصصات المتاحة؟", "أسعار الكشف والأطباء", "المواعيد المتاحة بكرة", "إزاي أحجز موعد؟"];
    if (state.user) list.unshift("مواعيدي القادمة");
    return list;
  }
  const list = ["Available specialties", "Doctors & consultation fees", "Available slots tomorrow", "How do I book?"];
  if (state.user) list.unshift("My upcoming appointments");
  return list;
}

async function loadChatbotHistory() {
  const session = state.chatbotSessionId;
  const owner = state.user?.id;
  try {
    const sid = state.chatbotSessionId ? `&session_id=${encodeURIComponent(state.chatbotSessionId)}` : "";
    const data = await apiRequest(`/api/assistant/chat/?lang=${state.lang}${sid}`, {
      optionalAuth: true,
    });
    if (session !== state.chatbotSessionId || owner !== state.user?.id || state.chatbotLoading) return;
    if (data?.session_id) saveChatSessionId(data.session_id);
    state.chatbotMessages = Array.isArray(data?.messages) ? data.messages : [];
    if (data?.suggestions?.length && hasArabicText(data.suggestions[0]) === (state.lang === "ar")) {
      state.chatbotSuggestions = data.suggestions;
    }
  } catch (e) {
    // Non-blocking on initial boot
  } finally {
    renderChatbot();
  }
}

async function sendChatbotMessage(rawText) {
  const msg = (rawText || "").trim();
  const session = state.chatbotSessionId;
  const owner = state.user?.id;
  if (!msg || state.chatbotLoading) return;
  const input = document.getElementById("chatbot-input");
  if (input) input.value = "";
  state.chatbotMessages.push({
    id: `tmp-${Date.now()}`,
    sender: "user",
    message: msg,
    actions: [],
  });
  state.chatbotLoading = true;
  renderChatbot();
  try {
    const data = await apiRequest("/api/assistant/chat/", {
      method: "POST",
      optionalAuth: true,
      body: {
        message: msg,
        use_ai: state.chatbotUseAI,
        session_id: state.chatbotSessionId || undefined,
        lang: state.lang,
      },
    });
    if (session !== state.chatbotSessionId || owner !== state.user?.id) return;
    if (data?.session_id) saveChatSessionId(data.session_id);
    state.chatbotMessages.push({
      id: data?.message_id || `bot-${Date.now()}`,
      sender: "bot",
      message: data?.reply || "",
      source: data?.source,
      actions: data?.actions || [],
    });
    if (data?.suggestions?.length && hasArabicText(data.suggestions[0]) === (state.lang === "ar")) {
      state.chatbotSuggestions = data.suggestions;
    }
  } catch (err) {
    state.chatbotMessages.push({
      id: `err-${Date.now()}`,
      sender: "bot",
      message: state.lang === "ar" ? "تعذّر الوصول للمساعد حالياً. جرّب مرة تانية." : "Could not reach the assistant right now. Please try again.",
      actions: [],
    });
  } finally {
    state.chatbotLoading = false;
    const wasTyping = document.activeElement?.id === "chatbot-input";
    renderChatbot();
    if (wasTyping) document.getElementById("chatbot-input")?.focus({ preventScroll: true });
  }
}

async function clearChatbotHistory() {
  const input = document.getElementById("chatbot-input");
  if (input) input.value = "";
  const sid = state.chatbotSessionId;
  state.chatbotUseAI = false;
  state.chatbotSessionId = "";
  try { localStorage.removeItem("odh_chat_sid"); } catch (e) {}
  state.chatbotMessages = [];
  state.chatbotSuggestions = defaultChatSuggestions();
  renderChatbot();
  if (sid) {
    try {
      await apiRequest(`/api/assistant/chat/?session_id=${encodeURIComponent(sid)}`, {
        method: "DELETE",
        optionalAuth: true,
      });
    } catch (e) {}
  }
}

function handleChatAction(action) {
  if (!action) return;
  state.chatbotOpen = false;
  renderChatbot();
  if (action.type === "doctor" && action.doctor_id) {
    if (state.user?.role === "patient") {
      goPatientTab("book-step", { doctorId: String(action.doctor_id) });
    } else {
      navigate("doctor-details", { doctorId: String(action.doctor_id) });
    }
  } else if (action.type === "specialty" && action.specialty) {
    state.selectedSpecialty = String(action.specialty_id || SPECIALTIES.find(sp => sp.name === action.specialty)?.id || "all");
    state.searchQuery = "";
    if (state.user?.role === "patient") {
      goPatientTab("doctors");
      return;
    }
    navigate("all-doctors");
  } else if (action.type === "portal_tab" && action.tab) {
    if (state.user?.role === "patient") goPatientTab(action.tab);
    else navigate("login", { role: "patient" });
  } else if (action.type === "route" && action.route) {
    navigate(action.route, action.route === "login" ? { role: "patient" } : {});
  }
}

function renderChatbot() {
  const root = document.getElementById("chatbot-root");
  if (!root) return;
  const ar = state.lang === "ar";
  const dir = ar ? "rtl" : "ltr";
  const suggestions = state.chatbotSuggestions.length ? state.chatbotSuggestions : defaultChatSuggestions();
  const msgs = state.chatbotMessages;
  const draft = document.getElementById("chatbot-input")?.value || "";

  if (!state.chatbotOpen) {
    root.innerHTML = `
      <button id="chatbot-toggle-btn" type="button" dir="${dir}" aria-label="${ar ? "مساعد المستشفى" : "Hospital Assistant"}"
        title="${ar ? "مساعد المستشفى" : "Hospital Assistant"}"
        class="flex items-center justify-center w-11 h-11 rounded-full bg-[#1D63B8] text-white shadow-lg hover:bg-[#174F93] border border-white/20 transition hover:scale-105 focus-visible:ring-2 focus-visible:ring-blue-300">
        <i data-lucide="bot" aria-hidden="true" class="w-5 h-5"></i>
      </button>
    `;
    if (window.lucide) lucide.createIcons();
    document.getElementById("chatbot-toggle-btn")?.addEventListener("click", () => {
      state.chatbotOpen = true;
      renderChatbot();
    });
    return;
  }

  const boxWidth = state.chatbotExpanded
    ? "w-[calc(100vw-1.5rem)] sm:w-[460px] md:w-[520px]"
    : "w-[calc(100vw-1.5rem)] sm:w-[390px]";
  const bodyHeight = state.chatbotExpanded ? "min-h-[220px] max-h-[48dvh]" : "min-h-[200px] max-h-[42dvh]";

  root.innerHTML = `
    <div dir="${dir}" class="${boxWidth} max-h-[calc(100dvh-8.5rem)] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden fade-in transition-all duration-200">
      <div class="navy-gradient text-white px-4 py-3 flex items-center justify-between gap-2 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-9 h-9 rounded-xl bg-white/15 flex items-center justify-center shrink-0">
            <i data-lucide="sparkles" class="w-5 h-5 text-blue-200"></i>
          </div>
          <div class="min-w-0">
            <div class="text-sm font-bold truncate">
              <span class="sm:hidden">${ar ? "مساعد المستشفى" : "Hospital Assistant"}</span>
              <span class="hidden sm:inline">${ar ? "مساعد مستشفى اليوم الواحد" : "One Day Hospital AI"}</span>
            </div>
            <div class="text-[11px] text-blue-200 flex items-center gap-1.5">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              <span>${ar ? "اسأل عن الأطباء والمواعيد والحجز" : "Doctors, schedules and bookings"}</span>
            </div>
          </div>
        </div>
        <div class="flex items-center gap-1">
          <button id="chatbot-expand-btn" type="button" title="${state.chatbotExpanded ? (ar ? "تصغير" : "Compact") : (ar ? "توسيع" : "Expand")}" class="p-1.5 rounded-lg text-blue-200 hover:text-white hover:bg-white/10 transition">
            <i data-lucide="${state.chatbotExpanded ? "minimize-2" : "maximize-2"}" class="w-4 h-4"></i>
          </button>
          <button id="chatbot-clear-btn" type="button" title="${ar ? "محادثة جديدة" : "New chat"}" class="p-1.5 rounded-lg text-blue-200 hover:text-white hover:bg-white/10 transition">
            <i data-lucide="square-pen" class="w-4 h-4"></i>
          </button>
          <button id="chatbot-close-btn" type="button" aria-label="${ar ? "إغلاق" : "Close"}" class="p-1.5 rounded-lg text-blue-200 hover:text-white hover:bg-white/10 transition">
            <i data-lucide="x" class="w-4 h-4"></i>
          </button>
        </div>
      </div>

      <div id="chatbot-messages" class="flex-1 overflow-y-auto p-3.5 space-y-3.5 bg-slate-50/70 ${bodyHeight}">
        ${!msgs.length ? `
          <div class="bg-white border border-slate-200 rounded-2xl p-4 text-xs text-slate-700 leading-relaxed shadow-sm space-y-1.5">
            <div class="font-bold text-[#0B2C52] flex items-center gap-1.5">
              <i data-lucide="sparkles" class="w-3.5 h-3.5 text-[#1D63B8]"></i>
              <span>${ar ? "أهلاً بك في مساعد مستشفى اليوم الواحد 👋" : "Welcome to One Day Hospital AI 👋"}</span>
            </div>
            <p>${ar
              ? "أقدر أساعدك في اختيار التخصص ومعرفة أسعار الكشف والمواعيد وخطوات الحجز. بلاش تبعت بيانات شخصية أو تقارير طبية."
              : "Ask me about specialties, fees, available appointments or booking steps. Please keep personal information and medical records out of the chat."}</p>
          </div>
        ` : msgs.map((m, idx) => {
          const isUser = m.sender === "user";
          const actions = Array.isArray(m.actions) ? m.actions : [];
          const source = m.source === "database" ? (ar ? "دليل المستشفى" : "Hospital directory")
            : m.source === "appointments" ? (ar ? "سجل المواعيد" : "Appointment records")
            : m.source === "gemini" ? "Google Gemini"
            : m.source ? (ar ? "رد بالذكاء الاصطناعي" : "AI response") : "";
          const msgAr = hasArabicText(m.message);
          const msgDir = msgAr ? "rtl" : "ltr";
          return `
            <div class="flex flex-col ${isUser ? "items-end" : "items-start"} gap-1.5">
              <div class="flex items-end gap-2 max-w-[92%] ${isUser ? "flex-row-reverse" : ""}">
                <span class="w-6 h-6 rounded-full shrink-0 flex items-center justify-center text-[10px] font-bold ${isUser ? "bg-[#1D63B8] text-white" : "bg-[#EAF2FC] text-[#0B2C52] border border-blue-200"}">
                  <i data-lucide="${isUser ? "user" : "sparkles"}" class="w-3.5 h-3.5"></i>
                </span>
                <div dir="${msgDir}" class="chat-msg-body rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-sm ${msgAr ? "text-right" : "text-left"} ${isUser ? "bg-[#0B2C52] text-white" : "bg-white border border-slate-200 text-slate-800"}">
                  ${formatChatText(m.message)}
                  ${!isUser && m.message ? `
                    <div dir="${dir}" class="mt-1.5 pt-1 border-t border-slate-100 flex items-center justify-between gap-3">
                      <span class="text-[10px] text-slate-500">${source}</span>
                      <button type="button" data-chat-copy-idx="${idx}" title="${ar ? "نسخ الرد" : "Copy reply"}"
                        class="chat-copy-btn inline-flex items-center gap-1 text-[10px] text-slate-400 hover:text-[#1D63B8] transition">
                        <i data-lucide="copy" class="w-3 h-3"></i>
                        <span>${ar ? "نسخ" : "Copy"}</span>
                      </button>
                    </div>
                  ` : ""}
                </div>
              </div>
              ${actions.length ? `
                <div class="flex flex-wrap gap-1.5 max-w-[92%] px-8">
                  ${actions.map((act, aIdx) => `
                    <button type="button" data-chat-msg-idx="${idx}" data-chat-act-idx="${aIdx}"
                      class="chat-action-btn px-2.5 py-1 rounded-lg bg-[#EAF2FC] text-[#0B2C52] border border-blue-200 text-[11px] font-semibold hover:bg-[#1D63B8] hover:text-white transition">
                      ${escapeHtml(ar ? trText(act.label) : act.label)}
                    </button>
                  `).join("")}
                </div>
              ` : ""}
            </div>
          `;
        }).join("")}
        ${state.chatbotLoading ? `
          <div class="flex items-end gap-2">
            <span class="w-6 h-6 rounded-full shrink-0 flex items-center justify-center bg-[#EAF2FC] text-[#0B2C52] border border-blue-200">
              <i data-lucide="sparkles" class="w-3.5 h-3.5"></i>
            </span>
            <div class="bg-white border border-slate-200 rounded-2xl px-3.5 py-2.5 text-xs text-slate-500 flex items-center gap-2 shadow-sm">
              <div class="chat-typing-dots"><span></span><span></span><span></span></div>
              <span>${ar ? "جاري التفكير..." : "Thinking..."}</span>
            </div>
          </div>
        ` : ""}
      </div>

      <div class="px-3 py-2 bg-white border-t border-slate-100 flex flex-wrap gap-1.5 shrink-0">
        ${suggestions.map(s => `
          <button type="button" data-chat-suggest="${escapeHtml(s)}" class="chat-suggest-btn max-w-full px-2.5 py-1 rounded-full bg-slate-100 hover:bg-[#EAF2FC] text-slate-700 hover:text-[#0B2C52] text-[11px] font-medium transition">
            ${escapeHtml(s)}
          </button>
        `).join("")}
      </div>

      ${state.publicSettings?.assistant_opt_in ? `
        <label class="flex items-start gap-2 px-3 pb-2 bg-white text-[11px] text-slate-600 leading-4 cursor-pointer shrink-0">
          <input type="checkbox" id="chatbot-use-ai" class="mt-0.5 shrink-0 accent-[#1D63B8]" ${state.chatbotUseAI ? "checked" : ""}>
          <span>${state.publicSettings.assistant_provider === "gemini"
            ? (ar ? "استخدم Gemini للأسئلة العامة. قد تستخدم Google سؤالك لتحسين خدماتها. تجنّب مشاركة البيانات الشخصية أو الطبية." : "Use Gemini for general questions. Google may use your question to improve its services. Leave out personal and medical details.")
            : ar ? "استخدام الذكاء الاصطناعي للأسئلة العامة. قد يحتفظ المزوّد بالرسائل، تجنّب مشاركة أي بيانات شخصية أو طبية." : "Use AI for general questions. The provider may retain messages. Leave out personal and medical details."}</span>
        </label>` : ""}
      <form id="chatbot-form" class="p-3 bg-white border-t border-slate-200 flex items-center gap-2 shrink-0">
        <input id="chatbot-input" type="text" dir="auto" value="${escapeHtml(draft)}" maxlength="1000" required
          placeholder="${ar ? "اسأل بالعربي أو بالإنجليزي..." : "Message hospital AI in English or Arabic..."}"
          class="flex-1 px-3.5 py-2 rounded-xl border border-slate-200 text-xs focus:outline-none focus:border-[#1D63B8]" />
        <button type="submit" ${state.chatbotLoading ? "disabled" : ""}
          class="w-9 h-9 rounded-xl bg-[#0B2C52] text-white flex items-center justify-center hover:bg-[#103D70] disabled:opacity-50 transition shrink-0"
          aria-label="${ar ? "إرسال" : "Send"}">
          <i data-lucide="send" class="w-4 h-4"></i>
        </button>
      </form>
    </div>
  `;

  if (window.lucide) lucide.createIcons();
  const box = document.getElementById("chatbot-messages");
  if (box) box.scrollTop = box.scrollHeight;

  document.getElementById("chatbot-expand-btn")?.addEventListener("click", () => {
    state.chatbotExpanded = !state.chatbotExpanded;
    renderChatbot();
  });
  document.getElementById("chatbot-close-btn")?.addEventListener("click", () => {
    state.chatbotOpen = false;
    renderChatbot();
  });
  document.getElementById("chatbot-clear-btn")?.addEventListener("click", clearChatbotHistory);
  document.getElementById("chatbot-use-ai")?.addEventListener("change", event => {
    state.chatbotUseAI = event.target.checked;
  });
  document.getElementById("chatbot-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const inp = document.getElementById("chatbot-input");
    const val = inp?.value || "";
    sendChatbotMessage(val);
  });
  document.querySelectorAll(".chat-suggest-btn").forEach(btn => {
    btn.addEventListener("click", () => sendChatbotMessage(btn.dataset.chatSuggest));
  });
  document.querySelectorAll(".chat-copy-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      const m = state.chatbotMessages[Number(btn.dataset.chatCopyIdx)];
      if (!m?.message) return;
      try {
        await navigator.clipboard.writeText(m.message);
        showToast("Reply copied", "info");
      } catch (e) {}
    });
  });
  document.querySelectorAll(".chat-action-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const m = state.chatbotMessages[Number(btn.dataset.chatMsgIdx)];
      const act = m?.actions?.[Number(btn.dataset.chatActIdx)];
      handleChatAction(act);
    });
  });
}

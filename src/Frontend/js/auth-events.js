// Keep the form and any digits already typed in place while the Android gateway sends the SMS.
function updateSmsStatus() {
  const label = document.getElementById("sms-delivery");
  if (!label || !state.loginSms) return;
  const messages = {
    pending: "SMS requested. Delivery may take a moment.",
    sent: "SMS sent. Enter the 6-digit code when it arrives.",
    delivered: "SMS delivered. Enter the 6-digit code.",
    failed: "SMS delivery failed. Sign in with your password or use email OTP if available.",
    unknown: "Delivery is unconfirmed. Enter the code if it arrives or try another sign-in method.",
  };
  const { status } = state.loginSms;
  label.textContent = state.lang === "ar" ? trText(messages[status]) : messages[status];
  label.classList.toggle("text-rose-700", status === "failed");
  document.getElementById("login-otp-verify-form").hidden = status === "failed";
}

async function trackLoginSms(sms) {
  const current = () => state.loginSms === sms && state.loginOtpStep === "verify"
    && state.route === "login" && state.loginMethod === "phone";
  for (const delay of [2500, 5000, 10000, 15000, 15000, 15000]) {
    await new Promise(resolve => setTimeout(resolve, delay));
    if (!current()) return;
    try {
      const result = await apiRequest("/api/accounts/login-otp/status/", {
        method: "POST", auth: false, body: { delivery_token: sms.token },
      });
      if (!current()) return;
      if (["sent", "delivered", "failed"].includes(result.status)) {
        sms.status = result.status;
        updateSmsStatus();
        return;
      }
      if (result.status === "unavailable") break;
    } catch (err) {
      if (err.status === 400 || err.status === 404) break;
    }
  }
  if (current()) {
    sms.status = "unknown";
    updateSmsStatus();
  }
}

function bindAuthEvents() {
  // Role tabs on Staff Login
  document.querySelectorAll(".role-tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      state.loginRole = btn.dataset.loginRole;
      state.loginIdentity = "";
      state.loginEmail = null;
      state.loginPhone = null;
      state.loginOtpStep = "request";
      state.errors.auth = null;
      renderApp();
    });
  });

  // Switch between password, email code and SMS code
  document.querySelectorAll(".login-method-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      state.loginMethod = btn.dataset.loginMethod;
      state.loginOtpStep = "request";
      state.errors.auth = null;
      renderApp();
    });
  });

  document.getElementById("login-email")?.addEventListener("input", (e) => {
    if (e.target.form.id === "login-form") {
      state.loginIdentity = e.target.value;
      state.loginEmail = validateEmail(state.loginIdentity) ? null : state.loginIdentity;
    } else state.loginEmail = e.target.value;
  });
  document.getElementById("login-phone")?.addEventListener("input", (e) => {
    state.loginPhone = e.target.value;
  });

  // Social OAuth sign-in (Google) on Login / Register
  async function waitForSdk(getter, timeoutMs = 4000) {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const sdk = getter();
      if (sdk) return sdk;
      await new Promise(r => setTimeout(r, 100));
    }
    return getter();
  }

  async function ensureGoogleOAuth2() {
    let oauth2 = await waitForSdk(() => window.google?.accounts?.oauth2, 3500);
    if (oauth2) return oauth2;

    const existing = document.querySelector('script[src^="https://accounts.google.com/gsi/client"]');
    if (!existing) {
      await new Promise((resolve) => {
        const s = document.createElement("script");
        s.src = "https://accounts.google.com/gsi/client";
        s.async = true;
        s.defer = true;
        s.onload = resolve;
        s.onerror = resolve;
        document.head.appendChild(s);
      });
    }
    return waitForSdk(() => window.google?.accounts?.oauth2, 3500);
  }

  async function finalizeOAuthLogin(endpoint, payload, providerLabel) {
    const data = await apiRequest(endpoint, {
      method: "POST",
      auth: false,
      body: payload,
    });
    setTokens(data.access, data.refresh);
    const u = applyUserProfile(data.user);
    state.loginIdentity = "";
    state.loginEmail = null;
    state.loginPhone = null;
    state.loginOtpStep = "request";
    state.loginOtpMaskedPhone = "";
    state.errors.auth = null;
    if (u.role !== "patient") clearPendingBooking();

    if (data.needs_profile_completion) {
      state.tempReg = {
        oauth: true,
        provider: providerLabel,
        name: u.name,
        email: u.email || "",
        phone: u.phone || "",
        nationalId: u.nationalId || "",
        governorate: u.governorate || "",
        bloodType: u.bloodType || "A+",
        gender: u.gender || "Female",
      };
      showToast(data.is_new_user ? `Signed in with ${providerLabel}! Please complete your profile.` : `Welcome back, ${u.name}! Please complete your profile.`);
      navigate("complete-profile");
      return;
    }

    state.tempReg = null;
    await finishSignIn(u);
  }

  async function handleSocialAuthClick(btn) {
    const portal = btn.dataset.socialPortal || "patient";
    state.errors.auth = null;
    setButtonLoading(btn, true, "Connecting to Google...");

    try {
      if (!state.publicSettings?.google_client_id) {
        const fresh = await apiRequest("/api/settings/public/", { auth: false });
        if (fresh) state.publicSettings = fresh;
      }

      const clientId = state.publicSettings?.google_client_id || "";
      if (!clientId) {
        throw new Error("Google sign-in is temporarily unavailable. Please use another sign-in method.");
      }
      const oauth2 = await ensureGoogleOAuth2();
      if (!oauth2) {
        throw new Error("Could not load Google Sign-In. Please check your internet connection and try again.");
      }
      await new Promise((resolve, reject) => {
        const client = oauth2.initTokenClient({
          client_id: clientId,
          scope: "openid email profile",
          ux_mode: "popup",
          callback: async (resp) => {
            if (resp?.error === "access_denied") {
              reject(new Error("Google sign-in was cancelled."));
              return;
            }
            if (!resp || resp.error || !resp.access_token) {
              reject(new Error(resp?.error_description || resp?.error || "Google sign-in did not complete."));
              return;
            }
            try {
              await finalizeOAuthLogin("/api/accounts/oauth/google/", {
                access_token: resp.access_token,
                portal,
              }, "Google");
              resolve();
            } catch (err) {
              reject(err);
            }
          },
          error_callback: (err) => {
            if (err?.type === "popup_closed") {
              resolve();
            } else if (err?.type === "popup_failed_to_open") {
              reject(new Error("Please allow popups for this site to sign in with Google."));
            } else {
              reject(new Error("Google sign-in window could not be completed. Please try again."));
            }
          },
        });
        client.requestAccessToken({ prompt: "select_account" });
      });
    } catch (err) {
      const msg = err?.message || err?.error || "Google sign-in failed. Please try again.";
      state.errors.auth = msg;
      showToast(msg, "error");
      renderApp();
      return;
    }
    if (btn.isConnected) setButtonLoading(btn, false);
  }

  document.querySelectorAll(".social-auth-btn").forEach(btn => {
    btn.addEventListener("click", () => handleSocialAuthClick(btn));
  });

  // Login form -> JWT authentication + hydrate user + load role portal
  document.getElementById("login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;
    const digits = normalizeAsciiDigits(raw);
    let key = "email";
    if (state.loginRole === "patient" && !raw.includes("@") && /^[\d ()-]+$/.test(digits)) {
      key = /^\d{14}$/.test(digits) ? "national_id" : "phone_number";
    }
    const identifier = checkIdentifier(key, raw);
    if (identifier.error) {
      showToast(identifier.error, "error");
      return;
    }
    if (!password) {
      const pwMsg = "Password is required.";
      state.errors.auth = pwMsg;
      showToast(pwMsg, "error");
      renderApp();
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    state.errors.auth = null;
    setButtonLoading(submitBtn, true, "Signing in...");
    try {
      const data = await apiRequest("/api/accounts/login/", {
        method: "POST",
        auth: false,
        body: { [key]: identifier.value, password, portal: state.loginRole },
      });
      setTokens(data.access, data.refresh);
      const u = applyUserProfile(data.user);
      state.loginIdentity = "";
      state.loginEmail = null;
      if (u.role !== "patient") clearPendingBooking();
      await finishSignIn(u);
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  function otpRequestData() {
    return state.loginMethod === "email-otp"
      ? { path: "email-otp", body: { email: state.loginEmail, portal: state.loginRole } }
      : { path: "login-otp", body: { phone_number: state.loginPhone, portal: state.loginRole } };
  }

  async function requestLoginCode(button) {
    const { path, body } = otpRequestData();
    state.errors.auth = null;
    setButtonLoading(button, true, "Sending OTP...");
    try {
      const res = await apiRequest(`/api/accounts/${path}/request/`, { method: "POST", auth: false, body });
      if (!button.isConnected) return;
      state.loginOtpMaskedPhone = res.masked_phone || "";
      state.loginOtpChannel = res.channel;
      state.loginSms = res.channel === "sms" ? {
        token: res.delivery_token, status: "pending", resendAt: Date.now() + 60000,
      } : null;
      state.loginOtpStep = "verify";
      if (state.loginSms?.token) trackLoginSms(state.loginSms);
      if (!state.loginSms) showToast(res.channel === "email" ? "If the account exists, a sign-in code was sent."
        : "Verification OTP sent to your WhatsApp", "info");
    } catch (err) {
      if (!button.isConnected) return;
      state.errors.auth = err.message;
      showToast(err.message, "error");
    }
    renderApp();
  }

  document.getElementById("login-otp-request-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    let error;
    if (state.loginMethod === "email-otp") {
      state.loginEmail = document.getElementById("login-email").value.trim().toLowerCase();
      error = validateEmail(state.loginEmail);
    } else {
      const raw = document.getElementById("login-phone").value.trim();
      const phone = validateEgyptianPhone(raw, { required: true });
      state.loginPhone = phone.value || raw;
      error = phone.error;
    }
    if (error) {
      state.errors.auth = error;
      showToast(error, "error");
      renderApp();
      return;
    }
    await requestLoginCode(e.target.querySelector('[type="submit"]'));
  });

  function bindOtpInputs(selector, shouldFocus) {
    const inputs = document.querySelectorAll(selector);
    if (inputs.length && shouldFocus) {
      setTimeout(() => inputs[0]?.focus(), 30);
    }
    inputs.forEach((inp, idx) => {
      inp.addEventListener("input", () => {
        inp.value = normalizeAsciiDigits(inp.value).replace(/\D/g, "").slice(0, 1);
        if (inp.value && idx < inputs.length - 1) inputs[idx + 1].focus();
      });
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Backspace" && !inp.value && idx > 0) inputs[idx - 1].focus();
      });
      inp.addEventListener("paste", (e) => {
        const pasted = normalizeAsciiDigits(e.clipboardData?.getData("text") || "").replace(/\D/g, "").slice(0, inputs.length);
        if (pasted.length) {
          e.preventDefault();
          inputs.forEach((box, bIdx) => { box.value = pasted[bIdx] || ""; });
          const next = inputs[Math.min(pasted.length, inputs.length - 1)];
          if (next) next.focus();
        }
      });
    });
  }

  // Sign-in code input behavior (auto-advance, backspace, paste)
  bindOtpInputs(".login-otp-input", state.loginOtpStep === "verify");

  document.getElementById("change-login-phone-btn")?.addEventListener("click", () => {
    state.loginOtpStep = "request";
    state.errors.auth = null;
    renderApp();
  });

  const resend = document.getElementById("resend-login-otp-btn");
  if (resend && state.loginMethod === "phone" && state.loginSms) {
    updateSmsStatus();
    const countdown = () => {
      if (!resend.isConnected) return;
      const seconds = Math.max(0, Math.ceil((state.loginSms.resendAt - Date.now()) / 1000));
      resend.disabled = seconds > 0;
      const label = state.lang === "ar" ? trText("Resend OTP") : "Resend OTP";
      resend.textContent = seconds ? `${label} (${seconds})` : label;
      if (seconds) setTimeout(countdown, 1000);
    };
    countdown();
  }
  resend?.addEventListener("click", e => requestLoginCode(e.currentTarget));

  document.getElementById("login-otp-verify-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = Array.from(document.querySelectorAll(".login-otp-input")).map(i => i.value.trim()).join("");
    if (!/^\d{6}$/.test(code)) {
      showToast("Enter the 6-digit OTP code.", "error");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    state.errors.auth = null;
    setButtonLoading(submitBtn, true, "Verifying...");
    try {
      const { path, body } = otpRequestData();
      const data = await apiRequest(`/api/accounts/${path}/verify/`, {
        method: "POST", auth: false, body: { ...body, code },
      });
      if (!submitBtn.isConnected) return;
      setTokens(data.access, data.refresh);
      const u = applyUserProfile(data.user);
      state.loginPhone = null;
      state.loginIdentity = "";
      state.loginEmail = null;
      state.loginOtpStep = "request";
      state.loginOtpMaskedPhone = "";
      if (u.role !== "patient") clearPendingBooking();
      await finishSignIn(u);
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  // Only the selected identifier belongs to the registration request.
  document.querySelectorAll('input[name="register-method"]').forEach(radio => {
    radio.addEventListener("change", () => {
      state.registerMethod = radio.value;
      document.querySelectorAll("[data-register-field]").forEach(field => {
        const active = field.dataset.registerField === radio.value;
        field.hidden = !active;
        field.querySelector("input").disabled = !active;
      });
    });
  });

  document.getElementById("register-form")?.addEventListener("submit", e => {
    e.preventDefault();
    const name = validateFullName(document.getElementById("reg-name").value);
    const method = REGISTER_METHODS.find(m => m.key === state.registerMethod);
    const identifier = checkIdentifier(method.key, document.getElementById(method.id).value);
    const password = document.getElementById("reg-pass").value;
    const confirm = document.getElementById("reg-pass-confirm").value;
    const error = name.error || identifier.error || validateStrongPassword(password)
      || (password !== confirm && "Passwords do not match.");
    if (error) {
      showToast(error, "error");
      return;
    }
    state.tempReg = {
      name: name.value, password, method: method.key,
      email: method.key === "email" ? identifier.value : "",
      phone: method.key === "phone_number" ? identifier.value : "",
      nationalId: method.key === "national_id" ? identifier.value : "",
    };
    navigate("complete-profile");
  });

  document.getElementById("skip-complete-profile-btn")?.addEventListener("click", async () => {
    state.tempReg = null;
    state.errors.auth = null;
    state.sidebarOpen = false;
    openPatientHome();
    await loadPortalDataForRole("patient");
    state.chatbotSuggestions = defaultChatSuggestions();
    renderChatbot();
  });

  // Complete Profile form -> register + login (or OAuth patch) + patch medical basics + National ID
  document.getElementById("complete-profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const isOAuth = Boolean(state.tempReg?.oauth && getAccessToken());
    if (!isOAuth && !state.tempReg?.registered && (!state.tempReg?.method || !state.tempReg?.password)) {
      navigate("register");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    const phoneCheck = validateEgyptianPhone(document.getElementById("prof-phone").value, {
      required: isOAuth || state.tempReg.method === "phone_number",
    });
    const phone = phoneCheck.value;
    const governorate = document.getElementById("prof-gov").value;
    const nidCheck = validateNationalId(document.getElementById("prof-nid").value, {
      required: isOAuth || state.tempReg.method === "national_id",
    });
    const nationalId = nidCheck.value;
    const bloodType = document.querySelector('input[name="bloodType"]:checked')?.value || "A+";
    const gender = document.querySelector('input[name="gender"]:checked')?.value || "Female";
    state.tempReg = { ...state.tempReg, phone, governorate, nationalId, bloodType, gender };
    if (phoneCheck.error) {
      state.errors.auth = phoneCheck.error;
      showToast(phoneCheck.error, "error");
      renderApp();
      return;
    }
    if (nidCheck.error) {
      state.errors.auth = nidCheck.error;
      showToast(nidCheck.error, "error");
      renderApp();
      return;
    }
    state.errors.auth = null;
    setButtonLoading(submitBtn, true, isOAuth ? "Saving..." : "Creating account...");
    try {
      if (!isOAuth && !state.tempReg.registered) {
        const { name, method, password, email } = state.tempReg;
        const identifiers = {
          ...(email && { email }),
          ...(phone && { phone_number: phone }),
          ...(nationalId && { national_id: nationalId }),
        };
        await apiRequest("/api/accounts/register/", {
          method: "POST",
          auth: false,
          body: { full_name: name, password, ...identifiers },
        });
        const loginData = await apiRequest("/api/accounts/login/", {
          method: "POST",
          auth: false,
          body: { [method]: identifiers[method], password, portal: "patient" },
        });
        setTokens(loginData.access, loginData.refresh);
        state.tempReg.registered = true;
        delete state.tempReg.password;
      }
      const updatedMe = await apiRequest("/api/accounts/me/", {
        method: "PATCH",
        body: {
          phone_number: phone,
          national_id: nationalId,
          patient_profile: {
            gender: gender.toLowerCase(),
            blood_type: bloodType,
            governorate,
          },
        },
      });
      state.tempReg = null;
      applyUserProfile(updatedMe);
      showToast("Profile completed! Welcome to One Day Hospital.");
      openPatientHome();
      await loadPortalDataForRole("patient");
      renderChatbot();
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  // Forgot / Verify / Reset Password Flow
  document.getElementById("forgot-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = e.target.querySelector('[type="submit"]');
    const email = document.getElementById("forgot-email").value.trim();
    state.resetEmail = email;
    const emailErr = validateEmail(email);
    if (emailErr) {
      state.errors.auth = emailErr;
      showToast(emailErr, "error");
      renderApp();
      return;
    }
    state.resetEmail = email.toLowerCase();
    state.errors.auth = null;
    setButtonLoading(submitBtn, true, "Sending...");
    try {
      await apiRequest("/api/accounts/password-reset/request/", {
        method: "POST",
        auth: false,
        body: { email: state.resetEmail },
      });
      showToast("Verification code sent to your email", "info");
      navigate("verify-email");
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  bindOtpInputs(".email-otp-input", state.route === "verify-email");

  document.getElementById("verify-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = normalizeAsciiDigits(
      Array.from(document.querySelectorAll(".email-otp-input")).map(i => i.value.trim()).join("")
    );
    if (!/^\d{6}$/.test(code)) {
      showToast("Enter the 6-digit verification code.", "error");
      return;
    }
    if (!state.resetEmail) {
      showToast("Enter your email address first.", "error");
      navigate("forgot-password");
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    state.errors.auth = null;
    setButtonLoading(submitBtn, true, "Verifying...");
    try {
      await apiRequest("/api/accounts/password-reset/verify/", {
        method: "POST",
        auth: false,
        body: { email: state.resetEmail, code },
      });
      state.resetCode = code;
      navigate("reset-password");
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  document.getElementById("resend-otp-btn")?.addEventListener("click", async () => {
    if (!state.resetEmail) {
      showToast("Enter your email address first.", "error");
      navigate("forgot-password");
      return;
    }
    state.errors.auth = null;
    try {
      await apiRequest("/api/accounts/password-reset/request/", {
        method: "POST",
        auth: false,
        body: { email: state.resetEmail },
      });
      showToast("A new 6-digit code was sent", "info");
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });

  document.getElementById("reset-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const p1 = document.getElementById("reset-pass").value;
    const p2 = document.getElementById("reset-pass-confirm").value;
    const pwErr = validateStrongPassword(p1);
    if (pwErr) {
      state.errors.auth = pwErr;
      showToast(pwErr, "error");
      renderApp();
      return;
    }
    if (p1 !== p2) {
      state.errors.auth = "Passwords do not match.";
      showToast("Passwords do not match", "error");
      renderApp();
      return;
    }
    const submitBtn = e.target.querySelector('[type="submit"]');
    setButtonLoading(submitBtn, true, "Updating...");
    try {
      await apiRequest("/api/accounts/password-reset/confirm/", {
        method: "POST",
        auth: false,
        body: {
          email: state.resetEmail,
          code: state.resetCode,
          new_password: p1,
          confirm_password: p2,
        },
      });
      state.resetCode = "";
      navigate("password-updated");
    } catch (err) {
      state.errors.auth = err.message;
      showToast(err.message, "error");
      renderApp();
    }
  });
}

async function finishSignIn(u) {
  state.sidebarOpen = false;
  showToast(`Welcome back, ${u.name}`);
  await openRoleHome(u.role);
  state.chatbotSuggestions = defaultChatSuggestions();
  renderChatbot();
}

// The patient form omits current_password when setting a first password.
function bindPasswordChange(formId, onSuccess) {
  document.getElementById(formId)?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    const error = validateStrongPassword(body.new_password);
    if (error) return showToast(error, "error");
    if (body.new_password !== body.confirm_password) {
      return showToast("Passwords do not match", "error");
    }
    const button = form.querySelector('[type="submit"]');
    setButtonLoading(button, true, "Updating...");
    try {
      await apiRequest("/api/accounts/change-password/", { method: "POST", body });
      onSuccess(Object.hasOwn(body, "current_password"));
    } catch (err) {
      showToast(err.message, "error");
      setButtonLoading(button, false);
    }
  });
}

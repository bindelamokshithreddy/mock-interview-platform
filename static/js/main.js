/**
 * Shared navigation layout sync, password reveal toggles, and accessible form validation.
 */
(() => {
  const header = document.getElementById("site-header");
  const headerInner = document.getElementById("header-inner");
  const menuList = document.getElementById("site-menu");
  const supportsPopover = Object.hasOwn(HTMLElement.prototype, "popover");

  let lastCollapsedWidth = 0;

  function syncNavLayout() {
    if (!header || !headerInner || !menuList) return;

    const wasOpen = supportsPopover && menuList.matches(":popover-open");
    header.classList.add("is-measuring");
    header.classList.add("is-wide");
    menuList.removeAttribute("popover");

    const fitsInline = headerInner.scrollWidth <= headerInner.clientWidth + 2;

    if (fitsInline) {
      header.classList.add("is-wide");
      menuList.removeAttribute("popover");
    } else {
      header.classList.remove("is-wide");
      menuList.setAttribute("popover", "auto");
      lastCollapsedWidth = header.clientWidth;
      if (wasOpen && supportsPopover) {
        try {
          menuList.showPopover();
        } catch {
          // Ignore if popover cannot reopen immediately
        }
      }
    }

    requestAnimationFrame(() => {
      header.classList.remove("is-measuring");
    });
  }

  if (header && headerInner && menuList) {
    syncNavLayout();
    const ro = new ResizeObserver(() => {
      const isWide = header.classList.contains("is-wide");
      if (isWide || header.clientWidth > lastCollapsedWidth) {
        syncNavLayout();
      }
    });
    ro.observe(header);
    ro.observe(menuList);
  }

  // Accessible password visibility toggles
  document.querySelectorAll(".password-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-target");
      const input = targetId ? document.getElementById(targetId) : null;
      if (!input) return;

      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-pressed", String(!showing));
      btn.textContent = showing ? "Show" : "Hide";
    });
  });

  // Keep registration password confirmation in sync and report mismatches.
  const registrationPassword = document.getElementById("reg-password");
  const confirmPassword = document.getElementById("reg-confirm-password");
  if (registrationPassword && confirmPassword) {
    const syncPasswordMatch = () => {
      const mismatch = confirmPassword.value !== registrationPassword.value;
      confirmPassword.setCustomValidity(mismatch ? "Passwords do not match." : "");
    };
    registrationPassword.addEventListener("input", syncPasswordMatch);
    confirmPassword.addEventListener("input", syncPasswordMatch);
    syncPasswordMatch();
  }

  // Synchronize aria-invalid and aria-describedby with :user-invalid after interaction
  const linkError = (el, shown) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
    else el.removeAttribute("aria-describedby");
  };

  const supportsUserInvalid = typeof CSS !== "undefined" && CSS.supports("selector(:user-invalid)");
  const dirtyState = new WeakMap();

  const syncFieldState = (el, isInvalid) => {
    if (!supportsUserInvalid) {
      el.classList.toggle("user-invalid-fallback", isInvalid);
      el.classList.toggle("user-valid-fallback", !isInvalid);
    }
    el.setAttribute("aria-invalid", isInvalid ? "true" : "false");
    linkError(el, isInvalid);
  };

  document.querySelectorAll("form input, form select, form textarea").forEach((el) => {
    if (!el.hasAttribute("aria-invalid")) {
      el.setAttribute("aria-invalid", "false");
    }
  });

  document.addEventListener(
    "blur",
    (e) => {
      const el = e.target;
      if (!el?.matches?.("input, select, textarea")) return;
      if (supportsUserInvalid) {
        syncFieldState(el, el.matches(":user-invalid"));
      } else {
        const state = dirtyState.get(el) || { interacted: false };
        if (state.interacted) syncFieldState(el, !el.validity.valid);
      }
    },
    true
  );

  document.addEventListener("input", (e) => {
    const el = e.target;
    if (!el?.matches?.("input, select, textarea")) return;
    const state = dirtyState.get(el) || { interacted: false };
    state.interacted = true;
    dirtyState.set(el, state);

    if (el.getAttribute("aria-invalid") === "true") {
      syncFieldState(el, !el.validity.valid);
    }
  });

  document.addEventListener(
    "invalid",
    (e) => {
      const el = e.target;
      if (!el?.matches?.("input, select, textarea")) return;
      dirtyState.set(el, { interacted: true });
      syncFieldState(el, true);
    },
    true
  );
})();

(() => {
  const root = document.getElementById("chatbot");
  if (!root) return;

  const toggle = document.getElementById("chatbot-toggle");
  const panel = document.getElementById("chatbot-panel");
  const closeButton = document.getElementById("chatbot-close");
  const form = document.getElementById("chatbot-form");
  const input = document.getElementById("chatbot-input");
  const messages = document.getElementById("chatbot-messages");
  const suggestions = document.getElementById("chatbot-suggestions");

  const setOpen = (open) => {
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    if (open) input.focus();
  };

  toggle.addEventListener("click", () => setOpen(panel.hidden));
  closeButton.addEventListener("click", () => {
    setOpen(false);
    toggle.focus();
  });

  const addMessage = (text, sender) => {
    const bubble = document.createElement("div");
    bubble.className = `chatbot-message ${sender}`;
    bubble.textContent = text;
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
  };

  const renderSuggestions = (items) => {
    suggestions.innerHTML = "";
    items.forEach((question) => {
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.question = question;
      button.textContent = question;
      suggestions.appendChild(button);
    });
  };

  const ask = async (question) => {
    addMessage(question, "user");
    input.value = "";

    try {
      const response = await fetch("/api/chatbot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: question }),
      });
      if (!response.ok) throw new Error("Chatbot request failed");
      const data = await response.json();
      addMessage(data.answer, "bot");
      if (Array.isArray(data.suggestions)) renderSuggestions(data.suggestions);
    } catch {
      addMessage("The help service is unavailable right now. Please try again shortly.", "bot");
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (question) ask(question);
  });

  suggestions.addEventListener("click", (event) => {
    const button = event.target.closest("[data-question]");
    if (button) ask(button.dataset.question);
  });
})();

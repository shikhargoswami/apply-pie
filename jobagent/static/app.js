// Small progressive enhancements; every page works without JavaScript.
(function () {
  const store = {
    get(k) { try { return localStorage.getItem(k) } catch (e) { return null } },
    set(k, v) { try { localStorage.setItem(k, v) } catch (e) { /* private mode */ } },
  };

  // Theme: follows the system until the user picks one.
  const root = document.documentElement;
  document.querySelectorAll("[data-theme-toggle]").forEach((btn) => btn.addEventListener("click", () => {
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    store.set("theme", root.dataset.theme);
  }));

  // Toasts fade out on their own.
  document.querySelectorAll(".toast").forEach((t) => setTimeout(() => {
    t.classList.add("hide");
    setTimeout(() => t.remove(), 400);
  }, t.classList.contains("error") ? 9000 : 5000));

  // Close open dropdowns on outside click / Escape.
  document.addEventListener("click", (e) => document.querySelectorAll("details.menu[open]").forEach((d) => {
    if (!d.contains(e.target)) d.removeAttribute("open");
  }));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") document.querySelectorAll("details.menu[open]").forEach((d) => d.removeAttribute("open"));
  });

  // Copy buttons: data-copy="text" or data-copy-from="#element".
  document.querySelectorAll("[data-copy], [data-copy-from]").forEach((btn) => btn.addEventListener("click", async () => {
    const src = btn.dataset.copyFrom ? document.querySelector(btn.dataset.copyFrom) : null;
    const text = src ? (src.value ?? src.textContent) : btn.dataset.copy;
    try { await navigator.clipboard.writeText(text) } catch (e) {
      const ta = Object.assign(document.createElement("textarea"), { value: text });
      document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove();
    }
    const label = btn.querySelector("span");
    const before = label ? label.textContent : "";
    btn.classList.add("done");
    if (label) label.textContent = "Copied!";
    setTimeout(() => { btn.classList.remove("done"); if (label) label.textContent = before; }, 1600);
  }));

  // Live filtering: a search box and/or a segmented control over [data-filter-item] elements.
  document.querySelectorAll("[data-filter-scope]").forEach((scope) => {
    const items = [...scope.querySelectorAll("[data-filter-item]")];
    const search = scope.querySelector("[data-filter-search]");
    const segs = [...scope.querySelectorAll("[data-filter-seg] button")];
    const none = scope.querySelector("[data-filter-none]");
    let seg = "all";
    const apply = () => {
      const q = (search?.value || "").trim().toLowerCase();
      let shown = 0;
      items.forEach((el) => {
        const tags = (el.dataset.tags || "").split(" ");
        const ok = (!q || el.dataset.text.includes(q)) && (seg === "all" || el.dataset.group === seg || tags.includes(seg));
        el.hidden = !ok;
        shown += ok;
      });
      if (none) none.hidden = shown > 0 || !items.length;
    };
    search?.addEventListener("input", apply);
    segs.forEach((b) => b.addEventListener("click", () => {
      segs.forEach((x) => x.classList.toggle("on", x === b));
      seg = b.dataset.value;
      apply();
    }));
  });

  // Referral template: live preview with sample values.
  const tpl = document.querySelector("[data-template]");
  const out = document.querySelector("[data-template-preview]");
  if (tpl && out) {
    const field = (n) => document.querySelector(`[name="${n}"]`)?.value || "";
    const render = () => {
      const vals = {
        referrer: "Priya", role: (field("roles").split(",")[0] || "Software Engineer").trim(), company: "Acme",
        link: "https://careers.acme.com/jobs/12345", job_id: "12345", years: String(parseFloat(field("years_experience")) || field("years_experience")),
        name: field("candidate_name"), current_title: field("current_title"), experience_summary: field("experience_summary"),
      };
      out.textContent = tpl.value.replace(/\{(\w+)\}/g, (m, k) => (k in vals ? vals[k] : m));
    };
    document.querySelectorAll("input, textarea").forEach((el) => el.addEventListener("input", render));
    render();
  }

  // Pages still waiting on something (e.g. interview feedback) reload themselves: data-reload="seconds".
  const reload = document.querySelector("[data-reload]");
  if (reload) setTimeout(() => location.reload(), 1000 * Number(reload.dataset.reload || 5));

  // Confirm destructive actions (data-confirm replaces inline onsubmit, which the security policy blocks).
  document.querySelectorAll("form[data-confirm]").forEach((f) => f.addEventListener("submit", (e) => {
    if (!window.confirm(f.dataset.confirm)) e.preventDefault();
  }));

  // Usage analytics (admin dashboard): tiny same-site beacons, logged-in users only.
  document.querySelectorAll("[data-track]").forEach((el) => el.addEventListener("click", () => {
    const body = new URLSearchParams({ kind: el.dataset.track, meta: el.dataset.meta || "" });
    try { navigator.sendBeacon("/e", body) } catch (e) { /* analytics never blocks the click */ }
  }));

  // Sign-up form: count people who start filling it in (for the drop-off funnel).
  document.querySelectorAll("form[data-track-start]").forEach((f) => f.addEventListener("input", () => {
    try { navigator.sendBeacon("/e", new URLSearchParams({ kind: f.dataset.trackStart })) } catch (e) { /* ignore */ }
  }, { once: true }));

  // Show / hide password.
  document.querySelectorAll("[data-pw-toggle]").forEach((b) => b.addEventListener("click", () => {
    const input = b.parentElement.querySelector("input");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    b.textContent = show ? "Hide" : "Show";
    b.setAttribute("aria-label", show ? "Hide password" : "Show password");
  }));

  // Onboarding: quick-pick roles and the experience stepper.
  const rolesInput = document.getElementById("roles");
  // Each popular role is a toggle: tap to add it, tap again to remove it. Chips follow what's typed too.
  const roleChips = document.querySelectorAll("[data-add-role]");
  const typedRoles = () => rolesInput.value.split(",").map((r) => r.trim()).filter(Boolean);
  const syncChips = () => {
    const have = typedRoles().map((r) => r.toLowerCase());
    roleChips.forEach((b) => {
      const on = have.includes(b.dataset.addRole.toLowerCase());
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on);
      b.title = on ? "Tap to remove" : "Tap to add";
      b.textContent = (on ? "✓ " : "+ ") + b.dataset.addRole;
    });
  };
  roleChips.forEach((b) => b.addEventListener("click", () => {
    const role = b.dataset.addRole.toLowerCase();
    const have = typedRoles();
    const kept = have.filter((r) => r.toLowerCase() !== role);
    rolesInput.value = (kept.length < have.length ? kept : [...have, b.dataset.addRole]).join(", ");
    syncChips();
  }));
  if (rolesInput) rolesInput.addEventListener("input", syncChips);
  // Calls to action are pop-ups. Server-side ones (web.ask) arrive rendered with "open"; make them modal.
  document.querySelectorAll("dialog[data-auto-open]").forEach((d) => { d.close(); d.showModal(); });
  // A form with data-dialog="id" asks in that pop-up first; "[data-dialog-confirm]" there submits it.
  // [data-fill="company"] spots in the pop-up show the form's company. Without JS the form just submits.
  document.querySelectorAll("form[data-dialog]").forEach((f) => f.addEventListener("submit", (e) => {
    if (f.dataset.confirmed) return;
    const d = document.getElementById(f.dataset.dialog);
    if (!d || !d.showModal) return;
    e.preventDefault();
    const company = f.elements.company ? f.elements.company.value : "";
    d.querySelectorAll('[data-fill="company"]').forEach((el) => { el.textContent = company; });
    d.querySelector("[data-dialog-confirm]").onclick = () => { f.dataset.confirmed = "1"; d.close(); f.requestSubmit(); };
    d.showModal();
  }));
  // Clicking the dark area outside a pop-up closes it.
  document.querySelectorAll("dialog.modal").forEach((d) => d.addEventListener("click", (e) => {
    const r = d.getBoundingClientRect();
    const outside = e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    if (e.target === d && outside) d.close();
  }));

  // What's new: one announcement at a time. Swipe or scroll natively; arrows and dots jump; it advances every
  // 8 seconds unless the reader is hovering, focused inside, or asked for reduced motion.
  document.querySelectorAll("[data-news]").forEach((box) => {
    const track = box.querySelector("[data-news-track]");
    const slides = track.children;
    const dots = box.querySelectorAll("[data-news-dot]");
    if (slides.length < 2) return;
    const current = () => Math.round(track.scrollLeft / track.clientWidth);
    const go = (i) => track.scrollTo({ left: ((i + slides.length) % slides.length) * track.clientWidth });
    box.querySelector("[data-news-prev]").addEventListener("click", () => go(current() - 1));
    box.querySelector("[data-news-next]").addEventListener("click", () => go(current() + 1));
    dots.forEach((d) => d.addEventListener("click", () => go(+d.dataset.newsDot)));
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); go(current() + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); go(current() - 1); }
    });
    track.addEventListener("scroll", () => {
      const i = current();
      dots.forEach((d, n) => d.setAttribute("aria-selected", n === i));
    }, { passive: true });
    let paused = false;
    ["mouseenter", "focusin", "touchstart"].forEach((ev) => box.addEventListener(ev, () => { paused = true; }, { passive: true }));
    ["mouseleave", "focusout"].forEach((ev) => box.addEventListener(ev, () => { paused = false; }));
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setInterval(() => { if (!paused && !document.hidden) go(current() + 1); }, 8000);
    }
  });

  // Role picker (Settings): the comma-separated roles box becomes chips plus an autocomplete box. The original
  // input stays in the form, hidden, and still carries "A, B, C", so the server side is unchanged.
  document.querySelectorAll("input[data-role-picker]").forEach((field) => {
    const max = parseInt(field.dataset.max || "8", 10);
    const options = [...document.getElementById(field.dataset.rolePicker).options].map((o) => o.value);
    const box = document.createElement("div");
    box.className = "tag-input";
    const list = document.createElement("span");
    list.className = "tag-list";
    const entry = document.createElement("input");
    entry.setAttribute("list", field.dataset.rolePicker);
    entry.autocomplete = "off";
    entry.id = field.id;  // the label now points at the box people type in
    field.removeAttribute("id");
    field.type = "hidden";
    field.required = false;
    field.after(box);
    box.append(list, entry);
    const roles = () => field.value.split(",").map((r) => r.trim()).filter(Boolean);
    const render = () => {
      list.replaceChildren(...roles().map((r) => {
        const chip = document.createElement("span");
        chip.className = "tag";
        chip.textContent = r;
        const x = document.createElement("button");
        x.type = "button";
        x.textContent = "×";
        x.setAttribute("aria-label", "Remove " + r);
        x.addEventListener("click", () => { field.value = roles().filter((o) => o !== r).join(", "); render(); entry.focus(); });
        chip.append(x);
        return chip;
      }));
      const n = roles().length;
      entry.disabled = n >= max;
      entry.required = n === 0;  // the form can't be saved with no roles
      entry.placeholder = n >= max ? `That's the maximum of ${max} roles` : n ? "Add another role…" : "Start typing a role…";
    };
    const add = (text) => {
      text.split(",").forEach((part) => {
        const role = part.replace(/\s+/g, " ").trim().slice(0, 60);
        const have = roles();
        if (!role || have.length >= max || have.some((r) => r.toLowerCase() === role.toLowerCase())) return;
        // Same role typed in another case: keep the suggestion's spelling.
        field.value = [...have, options.find((o) => o.toLowerCase() === role.toLowerCase()) || role].join(", ");
      });
      entry.value = "";
      render();
    };
    entry.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === ",") && entry.value.trim()) { e.preventDefault(); add(entry.value); }
      else if (e.key === ",") e.preventDefault();
      else if (e.key === "Backspace" && !entry.value && roles().length) { field.value = roles().slice(0, -1).join(", "); render(); }
    });
    entry.addEventListener("input", (e) => {
      // Picking a suggestion fires "input" without a typing inputType; pasted lists arrive with commas.
      const picked = (!e.inputType || e.inputType === "insertReplacementText") && options.includes(entry.value);
      if (picked || entry.value.includes(",")) add(entry.value);
    });
    entry.addEventListener("blur", () => { if (entry.value.trim()) add(entry.value); });
    render();
  });
  document.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => {
    const input = b.parentElement.querySelector("input");
    input.value = Math.max(0, Math.min(40, (parseFloat(input.value) || 0) + parseFloat(b.dataset.step)));
  }));

  // Buttons that start long actions show a spinner state.
  document.querySelectorAll("form[data-busy]").forEach((f) => f.addEventListener("submit", () => {
    const b = f.querySelector("button");
    if (b) { b.disabled = true; b.querySelector("span") && (b.querySelector("span").textContent = f.dataset.busy); }
  }));
})();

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
        referrer: "Priya", role: (field("roles").split(",")[0] || "Product Manager").trim(), company: "Acme",
        link: "https://careers.acme.com/jobs/12345", job_id: "12345", years: String(parseFloat(field("years_experience")) || field("years_experience")),
        name: field("candidate_name"), current_title: field("current_title"), experience_summary: field("experience_summary"),
      };
      out.textContent = tpl.value.replace(/\{(\w+)\}/g, (m, k) => (k in vals ? vals[k] : m));
    };
    document.querySelectorAll("input, textarea").forEach((el) => el.addEventListener("input", render));
    render();
  }

  // Usage analytics (admin dashboard): tiny same-site beacons, logged-in users only.
  document.querySelectorAll("[data-track]").forEach((el) => el.addEventListener("click", () => {
    const body = new URLSearchParams({ kind: el.dataset.track, meta: el.dataset.meta || "" });
    try { navigator.sendBeacon("/e", body) } catch (e) { /* analytics never blocks the click */ }
  }));

  // Buttons that start long actions show a spinner state.
  document.querySelectorAll("form[data-busy]").forEach((f) => f.addEventListener("submit", () => {
    const b = f.querySelector("button");
    if (b) { b.disabled = true; b.querySelector("span") && (b.querySelector("span").textContent = f.dataset.busy); }
  }));
})();

// Landing page behaviour + analytics. The page works fully without JavaScript; this only adds
// scroll reveals, quick-pick roles, the sticky mobile button and anonymous usage events.
(function () {
  const send = (kind, meta) => {
    try { navigator.sendBeacon("/e", new URLSearchParams({ kind, meta: meta || "" })) } catch (e) { /* never block */ }
  };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Reveal sections as they enter the viewport.
  if (!reduce && "IntersectionObserver" in window) {
    document.documentElement.classList.add("js-reveal");
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
  }

  // Quick-pick roles fill the hero input (and count as interest in that role).
  const heroInput = document.getElementById("role-hero");
  document.querySelectorAll(".chip-x[data-role]").forEach((chip) => chip.addEventListener("click", () => {
    heroInput.value = chip.dataset.role;
    heroInput.focus();
    send("role_chip", chip.dataset.role);
  }));

  // Calls to action, by position on the page.
  document.querySelectorAll("[data-cta]").forEach((el) => el.addEventListener("click", () => send("landing_cta", el.dataset.cta)));
  document.querySelectorAll("[data-role-form]").forEach((form) => form.addEventListener("submit", () => {
    const role = form.querySelector("input").value.trim();
    if (role) send("role_entered", role);
  }));

  // FAQ questions people open.
  document.querySelectorAll("details[data-faq]").forEach((d) => d.addEventListener("toggle", () => {
    if (d.open) send("faq_open", d.dataset.faq);
  }));

  // Which sections are seen (once each), and how far down people scroll.
  if ("IntersectionObserver" in window) {
    const seen = new Set();
    const so = new IntersectionObserver((entries) => entries.forEach((e) => {
      const id = e.target.dataset.section;
      if (e.isIntersecting && !seen.has(id)) { seen.add(id); send("section_view", id); }
    }), { threshold: 0.35 });
    document.querySelectorAll("[data-section]").forEach((el) => so.observe(el));
  }
  const marks = [25, 50, 75, 100], hit = new Set();
  const onScroll = () => {
    const doc = document.documentElement;
    const pct = ((window.scrollY + window.innerHeight) / doc.scrollHeight) * 100;
    for (const m of marks) if (pct >= m - 1 && !hit.has(m)) { hit.add(m); send("scroll_depth", String(m)); }
  };
  window.addEventListener("scroll", onScroll, { passive: true });

  // Sticky "Get started" on phones once the hero's own button has scrolled away.
  const sticky = document.querySelector(".sticky-cta");
  const heroForm = document.querySelector('[data-role-form="hero"]');
  const finalForm = document.querySelector('[data-role-form="final"]');
  if (sticky && heroForm && "IntersectionObserver" in window) {
    let heroVisible = true, finalVisible = false;
    const update = () => { sticky.hidden = heroVisible || finalVisible; };
    new IntersectionObserver(([e]) => { heroVisible = e.isIntersecting; update(); }).observe(heroForm);
    if (finalForm) new IntersectionObserver(([e]) => { finalVisible = e.isIntersecting; update(); }).observe(finalForm);
  }
})();

// Apply the saved light/dark choice before first paint (kept as a file: the security policy blocks inline scripts).
try { const t = localStorage.getItem("theme"); if (t) document.documentElement.dataset.theme = t } catch (e) { /* private mode */ }

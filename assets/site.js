// Small progressive enhancements. Every page works without JavaScript on wide screens.
(() => {
  const btn = document.querySelector(".menu-btn");
  const nav = document.getElementById("site-nav");
  const listen = document.querySelector(".listen-menu");
  const wide = window.matchMedia("(min-width: 1121px)");   // matches the CSS breakpoint for the full header

  const setMenu = open => {
    if (!btn || !nav) return;
    nav.classList.toggle("open", open);
    btn.setAttribute("aria-expanded", String(open));
  };

  if (btn && nav) {
    btn.addEventListener("click", () => setMenu(!nav.classList.contains("open")));
    // Close the mobile menu after choosing a page (matters for same-page links) and when the window grows past the breakpoint.
    nav.addEventListener("click", e => { if (e.target.closest("a")) setMenu(false); });
    wide.addEventListener("change", e => { if (e.matches) setMenu(false); });
  }

  // Close the Listen menu or the mobile menu on an outside click or Escape.
  document.addEventListener("click", e => {
    if (listen && listen.open && !listen.contains(e.target)) listen.open = false;
    if (nav && nav.classList.contains("open") && !nav.contains(e.target) && !btn.contains(e.target)) setMenu(false);
  });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    if (listen && listen.open) { listen.open = false; listen.querySelector("summary").focus(); }
    else if (nav && nav.classList.contains("open")) { setMenu(false); btn.focus(); }
  });
})();

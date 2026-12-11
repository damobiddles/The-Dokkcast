// Shared helpers for the team pages: who is signed in, the API, toasts and campaign post states.
(() => {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nice = (iso) => { if (!iso) return ""; const d = new Date(iso.length === 10 ? iso + "T12:00:00" : iso); return isNaN(d) ? "" : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }); };

  async function api(path, body) {
    const r = await fetch(path, body === undefined
      ? { cache: "no-store", credentials: "same-origin" }
      : { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(data.error || "Something went wrong. Try again."); e.status = r.status; e.data = data; throw e; }
    return data;
  }

  let toastEl, toastTimer = 0;
  function toast(msg, err = false) {
    if (!toastEl) { toastEl = document.createElement("div"); toastEl.className = "toast"; toastEl.setAttribute("role", "status"); toastEl.setAttribute("aria-live", "polite"); document.body.appendChild(toastEl); }
    toastEl.textContent = msg; toastEl.className = "toast show" + (err ? " err" : "");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { toastEl.className = "toast" + (err ? " err" : ""); }, err ? 4500 : 2000);
  }

  const me = api("/outreach-hq/api/me").catch(() => null);
  const ready = new Promise((ok) => document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", ok, { once: true }) : ok());
  Promise.all([me, ready]).then(([u]) => {
    const slot = document.getElementById("team-me");
    if (!slot || !u) return;
    slot.innerHTML = (u.role === "admin" ? `<a href="/outreach-hq/admin/"${location.pathname.startsWith("/outreach-hq/admin") ? ' aria-current="page"' : ""}>Admin</a>` : "") + `<span class="who-chip" title="Signed in as ${esc(u.username)}">${esc(u.name)}</span>`;
  });

  // ---- campaigns ----
  const visible = (c, approvals, user) => c.state !== "draft" || !!approvals[c.id] || (user && user.role === "admin");
  const isDraft = (c, approvals) => c.state === "draft" && !approvals[c.id];
  // older ticks were saved as {name, at}
  function tickOf(ticks, cid, pid) {
    const t = ticks[`${cid}~${pid}`];
    if (!t) return {};
    if (t.name && !t.postedBy) return { postedBy: t.name, postedAt: t.at };
    return t;
  }
  const streamPath = (c) => `/outreach-hq/campaigns/${c.kind === "udokk" ? "udokk" : "dokkcast"}/#${encodeURIComponent(c.id)}`;

  window.Team = { esc, nice, api, toast, me, visible, isDraft, tickOf, streamPath };
})();

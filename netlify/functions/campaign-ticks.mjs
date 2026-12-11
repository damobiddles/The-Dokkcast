// Claims, Posted ticks (with the live link) and campaign approvals for the team Campaigns pages.
// GET  /outreach-hq/api/ticks  -> { ticks: { "<campaign>~<post>": {claimedBy, claimedAt, postedBy, postedAt, url} }, approvals: { "<campaign>": {by, at} } }
// POST /outreach-hq/api/ticks  {action, campaign, post?, url?}
//   claim | unclaim | posted (url required) | unposted          anyone signed in
//   approve | hide                                             admins
// Who did it always comes from the login, never from the request body.
import { getStore } from "@netlify/blobs";
import { verify, json, unauthorised } from "../shared/team-auth.mjs";

const SAFE = /^[A-Za-z0-9_-]{1,80}$/;
const ticksStore = () => getStore({ name: "campaign-ticks", consistency: "strong" });
const approvalsStore = () => getStore({ name: "campaign-approvals", consistency: "strong" });

async function all(store) {
  const out = {};
  const { blobs } = await store.list();
  await Promise.all(blobs.map(async (b) => { const v = await store.get(b.key, { type: "json" }); if (v) out[b.key] = v; }));
  return out;
}

function cleanUrl(u) {
  try {
    const url = new URL(String(u || "").trim());
    return url.protocol === "https:" || url.protocol === "http:" ? url.toString().slice(0, 500) : "";
  } catch { return ""; }
}

export default async (req) => {
  const me = await verify(req);
  if (!me) return unauthorised();
  if (req.method === "GET") return json({ ticks: await all(ticksStore()), approvals: await all(approvalsStore()), me });
  if (req.method !== "POST") return json({ error: "Use GET or POST" }, 405);

  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const { action } = d;
  const campaign = String(d.campaign || "");
  if (!SAFE.test(campaign)) return json({ error: "Bad campaign" }, 400);
  const now = new Date().toISOString();

  if (action === "approve" || action === "hide") {
    if (me.role !== "admin") return json({ error: "Only admins can approve campaigns." }, 403);
    const store = approvalsStore();
    if (action === "approve") await store.setJSON(campaign, { by: me.name, at: now }); else await store.delete(campaign);
    return json({ ok: true });
  }

  const post = String(d.post || "");
  if (!SAFE.test(post)) return json({ error: "Bad post" }, 400);
  const store = ticksStore(), key = `${campaign}~${post}`;
  const cur = (await store.get(key, { type: "json" })) || {};
  let next = { ...cur };
  if (action === "claim") {
    if (cur.claimedBy && cur.claimedByUser !== me.username) return json({ error: `${cur.claimedBy} has already claimed this.`, tick: cur }, 409);
    next = { ...cur, claimedBy: me.name, claimedByUser: me.username, claimedAt: now };
  } else if (action === "unclaim") {
    if (cur.claimedByUser && cur.claimedByUser !== me.username && me.role !== "admin") return json({ error: `Only ${cur.claimedBy} or an admin can release this.`, tick: cur }, 403);
    delete next.claimedBy; delete next.claimedByUser; delete next.claimedAt;
  } else if (action === "posted") {
    const url = cleanUrl(d.url);
    if (!url) return json({ error: "Paste the link to the live post (it starts with https://)." }, 400);
    next = { ...cur, postedBy: me.name, postedByUser: me.username, postedAt: now, url };
    if (!next.claimedBy) Object.assign(next, { claimedBy: me.name, claimedByUser: me.username, claimedAt: now });
  } else if (action === "unposted") {
    if (cur.postedByUser && cur.postedByUser !== me.username && me.role !== "admin") return json({ error: `Only ${cur.postedBy} or an admin can undo this.`, tick: cur }, 403);
    delete next.postedBy; delete next.postedByUser; delete next.postedAt; delete next.url;
  } else {
    return json({ error: "Unknown action" }, 400);
  }
  if (Object.keys(next).length) await store.setJSON(key, next); else await store.delete(key);
  return json({ ok: true, tick: next });
};

export const config = { path: "/outreach-hq/api/ticks" };

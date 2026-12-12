// Posted ticks and campaign approvals for the team Campaigns pages. One shared team login, so no names.
// GET  /outreach-hq/api/ticks  -> { ticks: { "<campaign>~<post>": {postedAt, url?} }, approvals: { "<campaign>": {at} } }
// POST /outreach-hq/api/ticks  {action, campaign, post?, url?}
//   posted (url optional) | unposted | approve | hide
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
  if (!verify(req)) return unauthorised();
  if (req.method === "GET") return json({ ticks: await all(ticksStore()), approvals: await all(approvalsStore()) });
  if (req.method !== "POST") return json({ error: "Use GET or POST" }, 405);

  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const { action } = d;
  const campaign = String(d.campaign || "");
  if (!SAFE.test(campaign)) return json({ error: "Bad campaign" }, 400);
  const now = new Date().toISOString();

  if (action === "approve" || action === "hide") {
    const store = approvalsStore();
    if (action === "approve") await store.setJSON(campaign, { at: now }); else await store.delete(campaign);
    return json({ ok: true });
  }

  const post = String(d.post || "");
  if (!SAFE.test(post)) return json({ error: "Bad post" }, 400);
  const store = ticksStore(), key = `${campaign}~${post}`;
  if (action === "posted") {
    const tick = { postedAt: now };
    const url = cleanUrl(d.url);
    if (url) tick.url = url;
    await store.setJSON(key, tick);
    return json({ ok: true, tick });
  }
  if (action === "unposted") { await store.delete(key); return json({ ok: true, tick: {} }); }
  return json({ error: "Unknown action" }, 400);
};

export const config = { path: "/outreach-hq/api/ticks" };

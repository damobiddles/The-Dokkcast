// Shared "Posted" ticks for the Campaigns page in the team hub (/outreach-hq/campaigns/).
// GET  /outreach-hq/api/ticks            -> { ticks: { "<campaign>~<post>": { name, at } } }
// POST /outreach-hq/api/ticks  JSON {campaign, post, name, done}
// Protected by the team password (netlify/edge-functions/team-gate.js covers /outreach-hq/*).
import { getStore } from "@netlify/blobs";

const SAFE = /^[A-Za-z0-9_-]{1,80}$/;
const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

export default async (req) => {
  const store = getStore({ name: "campaign-ticks", consistency: "strong" });
  if (req.method === "GET") {
    const ticks = {};
    const { blobs } = await store.list();
    await Promise.all(blobs.map(async (b) => { const v = await store.get(b.key, { type: "json" }); if (v) ticks[b.key] = v; }));
    return json({ ticks });
  }
  if (req.method !== "POST") return json({ error: "Use GET or POST" }, 405);
  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  if (!SAFE.test(String(d.campaign || "")) || !SAFE.test(String(d.post || ""))) return json({ error: "Bad post" }, 400);
  const key = `${d.campaign}~${d.post}`;
  if (d.done) {
    const tick = { name: String(d.name || "Someone").trim().slice(0, 40) || "Someone", at: new Date().toISOString() };
    await store.setJSON(key, tick);
    return json({ ok: true, tick });
  }
  await store.delete(key);
  return json({ ok: true });
};

export const config = { path: "/outreach-hq/api/ticks" };

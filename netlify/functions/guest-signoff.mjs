// Guest sign-off for the unlisted guest kit pages (/guest-kit/<kit>/). No login: the page address is the key.
// GET  /guest-kit/api/signoff?kit=<id>  -> { latest: {name, notes, items, at} | null }
// POST /guest-kit/api/signoff?kit=<id>  {name, notes, items:{episode|graphics|clips|posts: "ok"|"change"}}
// Every submission is kept (key "<kit>/<timestamp>"), so later updates never overwrite earlier ones.
import { getStore } from "@netlify/blobs";

const KITS = new Set(["ep20-jess-wright"]);   // add each new guest kit id here
const PARTS = ["episode", "graphics", "clips", "posts"];
const store = () => getStore({ name: "guest-signoffs", consistency: "strong" });
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
});

async function latest(kit) {
  const s = store();
  const { blobs } = await s.list({ prefix: kit + "/" });
  if (!blobs.length) return null;
  const last = blobs.map((b) => b.key).sort().pop();
  return await s.get(last, { type: "json" });
}

export default async (req) => {
  const kit = new URL(req.url).searchParams.get("kit") || "";
  if (!KITS.has(kit)) return json({ error: "Unknown kit" }, 404);
  if (req.method === "GET") return json({ latest: await latest(kit) });
  if (req.method !== "POST") return json({ error: "Use GET or POST" }, 405);

  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const name = String(d.name || "").trim().slice(0, 120);
  const notes = String(d.notes || "").trim().slice(0, 4000);
  const items = {};
  for (const p of PARTS) {
    const v = d.items && d.items[p];
    if (v !== "ok" && v !== "change") return json({ error: "Missing answer for " + p }, 400);
    items[p] = v;
  }
  if (!name) return json({ error: "Name required" }, 400);
  const at = new Date().toISOString();
  const entry = { name, notes, items, at };
  await store().setJSON(`${kit}/${at}`, entry);
  return json({ latest: entry });
};

export const config = { path: "/guest-kit/api/signoff" };

// Returns all saved reports (newest first) for the admin scorecard. GET /outreach-hq/scorecard/data
// Needs a team login (netlify/shared/team-auth.mjs).
import { getStore } from "@netlify/blobs";
import { verify, unauthorised } from "../shared/team-auth.mjs";

export default async (req) => {
  if (!(await verify(req))) return unauthorised();
  if (req.method !== "GET") return new Response("Use GET", { status: 405 });
  const store = getStore({ name: "outreach-reports", consistency: "strong" });
  const { blobs } = await store.list();
  const keys = blobs.map((b) => b.key).sort().reverse().slice(0, 600);
  const reports = (await Promise.all(keys.map((k) => store.get(k, { type: "json" })))).filter(Boolean);
  return new Response(JSON.stringify({ reports }), { headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
};

export const config = { path: "/outreach-hq/scorecard/data" };

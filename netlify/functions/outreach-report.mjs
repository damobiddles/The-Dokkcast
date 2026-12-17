// Saves an end-of-day report from the Outreach HQ form into Netlify Blobs.
// POST /outreach-hq/api/report  (JSON). Needs the team password (netlify/shared/team-auth.mjs).
import { getStore } from "@netlify/blobs";
import { verify, unauthorised } from "../shared/team-auth.mjs";

const BRANDS = { Udokk: "Udokk", Dokkcast: "The Dokkcast" };
const NUMS = ["igDms", "igComments", "ttComments", "ttDms", "replies", "interested"];
const FEEL = ["Easy", "Fine", "Too much"];
const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

export default async (req) => {
  if (!verify(req)) return unauthorised();
  if (req.method !== "POST") return json({ error: "Use POST" }, 405);
  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.date || "") || Number.isNaN(Date.parse(d.date))) return json({ error: "Bad date" }, 400);
  const name = String(d.name || "").replace(/\s+/g, " ").trim().slice(0, 40) || "Team";
  const report = { name, brand: BRANDS[d.brand] || "Udokk", date: d.date };
  for (const k of NUMS) report[k] = Math.max(0, Math.min(99, parseInt(d[k], 10) || 0));
  report.leads = String(d.leads || "").trim().slice(0, 500);
  report.best = String(d.best || "").trim().slice(0, 1000);
  report.problems = String(d.problems || "").trim().slice(0, 1000);
  report.feel = FEEL.includes(d.feel) ? d.feel : "Fine";
  report.submittedAt = new Date().toISOString();
  await getStore({ name: "outreach-reports", consistency: "strong" }).setJSON(`${report.date}_${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`, report);   // one report per name per day; resending replaces it
  return json({ ok: true });
};

export const config = { path: "/outreach-hq/api/report" };

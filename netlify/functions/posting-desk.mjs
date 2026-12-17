// Sends team members to the Posting Desk. Its link carries an access code, so it lives in the
// Netlify environment variable POSTING_DESK_URL rather than in this public repo. This path is
// behind the team login (netlify/edge-functions/team-gate.js).
export default async () => {
  const url = (globalThis.Netlify?.env?.get("POSTING_DESK_URL")) || process.env.POSTING_DESK_URL || "https://offcuts-posting-desk.netlify.app/";
  return new Response(null, { status: 302, headers: { Location: url, "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer" } });
};
export const config = { path: ["/outreach-hq/desk", "/outreach-hq/desk/"] };

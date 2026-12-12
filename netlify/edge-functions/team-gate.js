// Login gate for the team pages under /outreach-hq/ (hub, campaigns, asset guide, Social Media
// Management) and their APIs. One shared team password, entered in the browser's login box; the
// username can be anything. The repo is public: only a salted hash lives in code.
const SHARED = { salt: "0ccfc19e5119668bd12cfa1e31db6a24", hash: "eb8ce1adafc6b8e4e26e59c2c8e4087652cdfee47652d055594197b66daa985e" };
const ITERATIONS = 60000;
const cache = new Map();          // sha256(Authorization) -> true once checked

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const unhex = (s) => new Uint8Array(s.match(/../g).map((h) => parseInt(h, 16)));
const sameText = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < Math.min(a.length, b.length); i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };

async function isTeamPassword(password) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: unhex(SHARED.salt), iterations: ITERATIONS }, key, 256);
  return sameText(hex(bits), SHARED.hash);
}

function challenge() {
  return new Response("Team pages: please log in with the team password (any username). Ask Damien if you need it.", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Dokkcast team", charset="UTF-8"', "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store" },
  });
}

export default async (request, context) => {
  const auth = request.headers.get("authorization") || "";
  if (!auth.startsWith("Basic ")) return challenge();
  const id = hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(auth)));
  if (cache.has(id)) return context.next();

  let password = "";
  try { const d = atob(auth.slice(6)); const i = d.indexOf(":"); password = i < 0 ? "" : d.slice(i + 1).trim().toLowerCase(); } catch (_) { return challenge(); }
  if (!password || !(await isTeamPassword(password))) return challenge();
  if (cache.size > 500) cache.clear();
  cache.set(id, true);
  return context.next();
};

export const config = { path: ["/outreach-hq", "/outreach-hq/*"] };

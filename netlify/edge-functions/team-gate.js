// Login gate for the team pages under /outreach-hq/ (hub, campaigns, asset guide, Social Media
// Management, admin) and their APIs. Everyone has their own username and password, entered in the
// browser's login box. People are managed on /outreach-hq/admin/ (stored in Netlify Blobs and checked
// by netlify/functions/team-auth-check.mjs). The owner account is checked here directly, so the owner
// can always get in even if that check is down. The repo is public: only salted hashes live in code.
const OWNER = { username: "damien", salt: "631199665e93e199c1572905055056bd", hash: "45f69cea9a1aa97caf288b37cf48566326cee5680f6843b920d04f02cf4d06af" };
const ITERATIONS = 60000;
const CACHE_MS = 60000;           // a removed person is locked out of pages within a minute (APIs straight away)
const cache = new Map();          // sha256(Authorization) -> expiry time

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const unhex = (s) => new Uint8Array(s.match(/../g).map((h) => parseInt(h, 16)));
const sameText = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < Math.min(a.length, b.length); i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };

async function isOwner(username, password) {
  if (username !== OWNER.username) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: unhex(OWNER.salt), iterations: ITERATIONS }, key, 256);
  return sameText(hex(bits), OWNER.hash);
}

function challenge() {
  return new Response("Team pages: please log in with your own username and password. Ask Damien if you need one.", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Dokkcast team", charset="UTF-8"', "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store" },
  });
}

export default async (request, context) => {
  const auth = request.headers.get("authorization") || "";
  if (!auth.startsWith("Basic ")) return challenge();
  const id = hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(auth)));
  const hit = cache.get(id);
  if (hit && hit > Date.now()) return context.next();

  let username = "", password = "";
  try { const d = atob(auth.slice(6)); const i = d.indexOf(":"); username = d.slice(0, i).trim().toLowerCase(); password = d.slice(i + 1).trim().toLowerCase(); } catch (_) { return challenge(); }
  if (!username || !password) return challenge();

  let ok = await isOwner(username, password);
  if (!ok) {
    try {
      const res = await fetch(new URL("/team-auth/check", request.url), { headers: { authorization: auth } });
      ok = res.status === 200;
    } catch (_) { ok = false; }
  }
  if (!ok) { console.log(`login refused: user="${username}" length=${password.length}`); return challenge(); }
  if (cache.size > 500) cache.clear();
  cache.set(id, Date.now() + CACHE_MS);
  return context.next();
};

export const config = { path: ["/outreach-hq", "/outreach-hq/*"] };

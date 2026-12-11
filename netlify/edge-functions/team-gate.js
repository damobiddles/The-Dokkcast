// Password gate for the team pages under /outreach-hq/ (Outreach HQ, scorecard, asset guide, team hub)
// and their API routes. Uses the browser's built-in login box (HTTP Basic auth); any username works,
// only the password is checked.
// The repo is public, so only a salted PBKDF2 hash of the password lives here, never the password.
// To change the password: run
//   python3 -c "import hashlib,secrets;p=input('new password: ');s=secrets.token_hex(16);print(s, hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),20000).hex())"
// and paste the two values below. Use a long password (5 random words): the hash is public.
const SALT = "67896048e30b8edc0694ed3f7033b1dc";
const HASH = "ebc3f9aedb87eed031b52473a257b98d2b5290ed82e96283d0a9163767775434";
const ITERATIONS = 20000;

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const unhex = (s) => new Uint8Array(s.match(/../g).map((h) => parseInt(h, 16)));

async function passwordOk(password) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: unhex(SALT), iterations: ITERATIONS }, key, 256);
  const got = hex(bits);
  let diff = got.length ^ HASH.length;
  for (let i = 0; i < Math.min(got.length, HASH.length); i++) diff |= got.charCodeAt(i) ^ HASH.charCodeAt(i);
  return diff === 0;
}

export default async (request, context) => {
  const auth = request.headers.get("authorization") || "";
  if (auth.startsWith("Basic ")) {
    let decoded = "";
    try { decoded = atob(auth.slice(6)); } catch (_) { /* fall through to the login box */ }
    const password = decoded.slice(decoded.indexOf(":") + 1);
    if (password && (await passwordOk(password))) return context.next();
  }
  return new Response("Team pages: please log in with the team password.", {
    status: 401,
    headers: {
      "WWW-Authenticate": 'Basic realm="Dokkcast team pages", charset="UTF-8"',
      "Content-Type": "text/plain; charset=utf-8",
      "X-Robots-Tag": "noindex, nofollow",
      "Cache-Control": "no-store",
    },
  });
};

export const config = { path: ["/outreach-hq", "/outreach-hq/*"] };

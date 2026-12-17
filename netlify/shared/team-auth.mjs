// One shared team password for the pages under /outreach-hq/ (Damien and Nara use the same one).
// The browser's login box asks for a username too: any name works, only the password is checked.
// Only a salted PBKDF2 hash lives here, never the password. The repo is public.
import { pbkdf2Sync, timingSafeEqual } from "node:crypto";

export const ITERATIONS = 60000;
export const SHARED = { salt: "0ccfc19e5119668bd12cfa1e31db6a24", hash: "eb8ce1adafc6b8e4e26e59c2c8e4087652cdfee47652d055594197b66daa985e" };

const hashPassword = (password, salt) => pbkdf2Sync(password, Buffer.from(salt, "hex"), ITERATIONS, 32, "sha256").toString("hex");
const same = (a, b) => a.length === b.length && timingSafeEqual(Buffer.from(a, "hex"), Buffer.from(b, "hex"));

// Lower-casing and trimming forgives phone auto-capitals and pasted spaces.
function passwordFrom(header) {
  if (!header || !header.startsWith("Basic ")) return "";
  let decoded = "";
  try { decoded = Buffer.from(header.slice(6), "base64").toString("utf8"); } catch { return ""; }
  const i = decoded.indexOf(":");
  return i < 0 ? "" : decoded.slice(i + 1).trim().toLowerCase();
}

// true when the request carries the shared team password
export function verify(req) {
  const password = passwordFrom(req.headers.get("authorization"));
  return !!password && same(hashPassword(password, SHARED.salt), SHARED.hash);
}

export const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
export const unauthorised = () => new Response("Please log in", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="Dokkcast team", charset="UTF-8"', "Cache-Control": "no-store" } });

// Team logins for the pages under /outreach-hq/.
// Everyone has their own username and password (the browser's login box). People are kept in the
// Netlify Blobs store "team-users"; the owner account below is built in so the site can never lock
// its owner out. Only salted PBKDF2 hashes are stored, never passwords. The repo is public.
import { getStore } from "@netlify/blobs";
import { pbkdf2Sync, randomBytes, randomInt, timingSafeEqual } from "node:crypto";

export const ITERATIONS = 60000;
export const OWNER = {
  username: "damien", name: "Damien", role: "admin",
  salt: "631199665e93e199c1572905055056bd",
  hash: "45f69cea9a1aa97caf288b37cf48566326cee5680f6843b920d04f02cf4d06af",
};
const USERNAME = /^[a-z][a-z0-9._-]{1,31}$/;
export const usersStore = () => getStore({ name: "team-users", consistency: "strong" });

export const hashPassword = (password, salt) => pbkdf2Sync(password, Buffer.from(salt, "hex"), ITERATIONS, 32, "sha256").toString("hex");
const same = (a, b) => a.length === b.length && timingSafeEqual(Buffer.from(a, "hex"), Buffer.from(b, "hex"));

export function parseBasic(header) {
  if (!header || !header.startsWith("Basic ")) return null;
  let decoded = "";
  try { decoded = Buffer.from(header.slice(6), "base64").toString("utf8"); } catch { return null; }
  const i = decoded.indexOf(":");
  if (i < 1) return null;
  // Passwords are generated in lower case; trimming and lower-casing forgives phone auto-capitals and pasted spaces.
  return { username: decoded.slice(0, i).trim().toLowerCase(), password: decoded.slice(i + 1).trim().toLowerCase() };
}

export async function findUser(username) {
  if (!USERNAME.test(username || "")) return null;
  if (username === OWNER.username) return { ...OWNER, active: true };
  return (await usersStore().get(username, { type: "json" })) || null;
}

// Returns { username, name, role } or null
export async function verify(req) {
  const cred = parseBasic(req.headers.get("authorization"));
  if (!cred || !cred.password) return null;
  const u = await findUser(cred.username);
  if (!u || u.active === false) return null;
  if (!same(hashPassword(cred.password, u.salt), u.hash)) return null;
  return { username: u.username, name: u.name, role: u.role === "admin" ? "admin" : "member" };
}

const WORDS = "acorn anchor beacon biscuit bramble cedar clover cobalt compass copper dahlia egret ember falcon fennel fjord gannet glacier harbour hazel heron iris jasper juniper kestrel lagoon lantern lupin magpie maple marble meadow nutmeg orbit otter oyster parsley pebble prism puffin quartz quill raven robin saffron sorrel thimble thistle tundra umber velvet vesper walnut willow wren yarrow zephyr".split(" ");
export const newPassword = () => [0, 1, 2, 3].map(() => WORDS[randomInt(WORDS.length)]).join("-") + "-" + (10 + randomInt(90));
export const newSalt = () => randomBytes(16).toString("hex");
export const validUsername = (u) => USERNAME.test(u) && u !== OWNER.username;

export const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
export const unauthorised = () => new Response("Please log in", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="Dokkcast team", charset="UTF-8"', "Cache-Control": "no-store" } });

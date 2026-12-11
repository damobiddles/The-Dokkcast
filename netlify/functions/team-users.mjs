// People who can use the team pages. Admins only.
// GET  /outreach-hq/api/users                      -> { users: [{username,name,role,active,addedAt,addedBy}] }
// POST /outreach-hq/api/users {action:"add", name, username, role}  -> { user, password }  (password shown once)
// POST /outreach-hq/api/users {action:"reset", username}            -> { password }
// POST /outreach-hq/api/users {action:"remove", username}           -> { ok }
import { verify, json, unauthorised, usersStore, findUser, hashPassword, newPassword, newSalt, validUsername, OWNER } from "../shared/team-auth.mjs";

const pub = (u) => ({ username: u.username, name: u.name, role: u.role, active: u.active !== false, addedAt: u.addedAt || "", addedBy: u.addedBy || "" });

export default async (req) => {
  const me = await verify(req);
  if (!me) return unauthorised();
  if (me.role !== "admin") return json({ error: "Only admins can manage people." }, 403);
  const store = usersStore();

  if (req.method === "GET") {
    const { blobs } = await store.list();
    const users = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean).map(pub);
    users.sort((a, b) => a.name.localeCompare(b.name));
    return json({ users: [pub({ ...OWNER, addedBy: "built in" }), ...users] });
  }
  if (req.method !== "POST") return json({ error: "Use GET or POST" }, 405);

  let d;
  try { d = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const username = String(d.username || "").trim().toLowerCase();

  if (d.action === "add") {
    const name = String(d.name || "").trim().slice(0, 40);
    if (!name) return json({ error: "Add the person's name." }, 400);
    if (!validUsername(username)) return json({ error: "Usernames are 2 to 32 lowercase letters or numbers, starting with a letter." }, 400);
    if (await findUser(username)) return json({ error: `"${username}" is already taken.` }, 409);
    const password = newPassword(), salt = newSalt();
    const user = { username, name, role: d.role === "admin" ? "admin" : "member", active: true, salt, hash: hashPassword(password, salt), addedAt: new Date().toISOString(), addedBy: me.name };
    await store.setJSON(username, user);
    return json({ user: pub(user), password });
  }
  if (!validUsername(username)) return json({ error: "That person can't be changed here." }, 400);
  const user = await store.get(username, { type: "json" });
  if (!user) return json({ error: "No one with that username." }, 404);

  if (d.action === "reset") {
    const password = newPassword(), salt = newSalt();
    await store.setJSON(username, { ...user, salt, hash: hashPassword(password, salt), active: true });
    return json({ password });
  }
  if (d.action === "remove") {
    await store.delete(username);
    return json({ ok: true });
  }
  return json({ error: "Unknown action" }, 400);
};

export const config = { path: "/outreach-hq/api/users" };

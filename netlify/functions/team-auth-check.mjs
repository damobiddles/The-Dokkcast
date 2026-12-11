// Used by the edge gate (netlify/edge-functions/team-gate.js) to check a team login.
// GET /team-auth/check with the browser's Authorization header -> 200 {username,name,role} or 401.
import { verify, json } from "../shared/team-auth.mjs";

export default async (req) => {
  const user = await verify(req);
  return user ? json(user) : json({ error: "not signed in" }, 401);
};

export const config = { path: "/team-auth/check" };

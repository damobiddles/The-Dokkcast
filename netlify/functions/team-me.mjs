// Who is signed in. GET /outreach-hq/api/me -> {username,name,role}
import { verify, json, unauthorised } from "../shared/team-auth.mjs";

export default async (req) => {
  const user = await verify(req);
  return user ? json(user) : unauthorised();
};

export const config = { path: "/outreach-hq/api/me" };

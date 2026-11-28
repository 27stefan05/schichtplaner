import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { localDataDir } from "./dbclient";

export type Access = "admin" | "team";
const COOKIE = "sp_session";

function secret(): string {
  const s = process.env.SESSION_SECRET;
  if (!s || s.length < 32) throw new Error("SESSION_SECRET fehlt oder ist kürzer als 32 Zeichen");
  return s;
}

function sign(value: string): string {
  return createHmac("sha256", secret()).update(value).digest("base64url");
}

function safeEqual(a: string, b: string): boolean {
  const ab = Buffer.from(a);
  const bb = Buffer.from(b);
  return ab.length === bb.length && timingSafeEqual(ab, bb);
}

/** Prüft ein Passwort und liefert die Zugriffsstufe, oder null. */
export function checkPassword(password: string): Access | null {
  const admin = process.env.ADMIN_PASSWORD;
  const team = process.env.TEAM_PASSWORD;
  if (admin && safeEqual(password, admin)) return "admin";
  if (team && safeEqual(password, team)) return "team";
  return null;
}

export async function setSession(access: Access) {
  const store = await cookies();
  store.set(COOKIE, `${access}.${sign(access)}`, {
    httpOnly: true,
    sameSite: "lax",
    // Lokal läuft die App über http://localhost, online über https
    secure: process.env.NODE_ENV === "production" && !localDataDir(),
    path: "/",
    maxAge: 60 * 60 * 24 * 90,
  });
}

export async function clearSession() {
  (await cookies()).delete(COOKIE);
}

export async function getAccess(): Promise<Access | null> {
  const raw = (await cookies()).get(COOKIE)?.value;
  if (!raw) return null;
  const [access, sig] = raw.split(".");
  if ((access !== "admin" && access !== "team") || !sig) return null;
  return safeEqual(sig, sign(access)) ? access : null;
}

export async function requireViewer(): Promise<Access> {
  const access = await getAccess();
  if (!access) redirect("/login");
  return access;
}

export async function requireAdmin(): Promise<void> {
  if ((await getAccess()) !== "admin") throw new Error("Nur Schichtführer dürfen das ändern.");
}

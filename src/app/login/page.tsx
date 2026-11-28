import { redirect } from "next/navigation";
import { checkPassword, setSession } from "@/lib/auth";

async function login(formData: FormData) {
  "use server";
  const access = checkPassword(String(formData.get("password") ?? ""));
  if (!access) redirect("/login?fehler=1");
  await setSession(access);
  redirect("/");
}

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ fehler?: string }> }) {
  const { fehler } = await searchParams;
  return (
    <main className="mx-auto mt-24 max-w-sm px-4">
      <div className="card space-y-4">
        <h1 className="text-xl font-semibold">Schichtplaner Gelb</h1>
        <form action={login} className="space-y-3">
          <label className="block text-sm">
            Passwort
            <input name="password" type="password" required autoFocus className="input mt-1 w-full" />
          </label>
          {fehler && <p className="text-sm text-red-600">Passwort stimmt nicht.</p>}
          <button className="btn w-full">Anmelden</button>
        </form>
      </div>
    </main>
  );
}

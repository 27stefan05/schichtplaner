import Link from "next/link";
import { requireViewer } from "@/lib/auth";
import { logout } from "./actions";

const NAV = [
  { href: "/", label: "Übersicht" },
  { href: "/einteilung", label: "Einteilung" },
  { href: "/urlaub", label: "Urlaub" },
  { href: "/aufgaben", label: "Aufgaben" },
  { href: "/mitarbeiter", label: "Mitarbeiter" },
];

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const access = await requireViewer();
  return (
    <div className="pb-20 sm:pb-0">
      <header className="border-b border-yellow-300 bg-yellow-400">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-2">
          <Link href="/" className="font-semibold">
            Schicht Gelb
          </Link>
          <nav className="hidden gap-4 text-sm sm:flex">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href} className="hover:underline">
                {n.label}
              </Link>
            ))}
          </nav>
          <form action={logout} className="flex items-center gap-2 text-xs">
            <span className="rounded bg-black/10 px-2 py-0.5">{access === "admin" ? "Schichtführer" : "Lesen"}</span>
            <button className="underline">Abmelden</button>
          </form>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-4">{children}</main>
      <nav className="fixed inset-x-0 bottom-0 grid grid-cols-5 border-t border-slate-200 bg-white text-center text-xs sm:hidden">
        {NAV.map((n) => (
          <Link key={n.href} href={n.href} className="px-1 py-3">
            {n.label}
          </Link>
        ))}
      </nav>
    </div>
  );
}

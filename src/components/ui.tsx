import Link from "next/link";
import { SHIFT_COLOR, SHIFT_LABEL, type ShiftKind } from "@/lib/rhythm";

export function ShiftBadge({ kind }: { kind: ShiftKind }) {
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${SHIFT_COLOR[kind]}`}>
      {SHIFT_LABEL[kind]}
    </span>
  );
}

export function PeriodNav({
  prevHref,
  nextHref,
  todayHref,
  title,
}: {
  prevHref: string;
  nextHref: string;
  todayHref: string;
  title: string;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2">
      <Link href={prevHref} className="btn-secondary" aria-label="Zurück">
        ‹
      </Link>
      <Link href={todayHref} className="btn-secondary">
        Heute
      </Link>
      <Link href={nextHref} className="btn-secondary" aria-label="Weiter">
        ›
      </Link>
      <h1 className="ml-2 text-lg font-semibold">{title}</h1>
    </div>
  );
}

export function Warning({ children }: { children: React.ReactNode }) {
  return <span className="inline-block rounded bg-red-100 px-2 py-0.5 text-xs text-red-800">{children}</span>;
}

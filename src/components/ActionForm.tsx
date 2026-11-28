"use client";

import { useState, useTransition } from "react";

/**
 * Formular, das eine Server-Action aufruft, ohne die Felder danach zurückzusetzen.
 * (Reacts eingebautes Zurücksetzen würde Auswahlfelder leeren, obwohl gespeichert wurde.)
 * Zeigt außerdem Fehlermeldungen der Action an.
 */
export function ActionForm({
  action,
  children,
  className,
}: {
  action: (fd: FormData) => Promise<void>;
  children: React.ReactNode;
  className?: string;
}) {
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  return (
    <form
      className={className}
      aria-busy={pending}
      onSubmit={(e) => {
        e.preventDefault();
        const submitter = (e.nativeEvent as SubmitEvent).submitter;
        const fd = new FormData(e.currentTarget, submitter);
        setError(null);
        startTransition(async () => {
          try {
            await action(fd);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Speichern fehlgeschlagen");
          }
        });
      }}
    >
      <fieldset disabled={pending} className={`min-w-0 ${pending ? "opacity-60" : ""}`}>
        {children}
      </fieldset>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
    </form>
  );
}

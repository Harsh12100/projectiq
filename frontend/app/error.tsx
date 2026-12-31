"use client";

import { useEffect } from "react";
import { AlertTriangle } from "lucide-react";

export default function GlobalError({ error, reset }: { error: Error; reset: () => void }) {
  useEffect(() => {
    // Hook for observability providers (Sentry etc.) — no user-facing internals.
    console.error(error);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center px-4">
      <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-amber-200 bg-amber-50">
        <AlertTriangle size={20} className="text-amber-600" />
      </div>
      <h1 className="mt-4 text-lg font-semibold">Something went wrong</h1>
      <p className="mt-1 max-w-sm text-center text-sm text-muted-foreground">
        An unexpected error occurred. Your projects and data are safe — try again, and if it persists please come back shortly.
      </p>
      <button
        onClick={reset}
        className="mt-5 rounded-lg bg-foreground px-4 py-2 text-sm font-medium text-background transition-opacity hover:opacity-90"
      >
        Try again
      </button>
    </div>
  );
}

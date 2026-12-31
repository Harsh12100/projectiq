"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

/** Shown when the analysis service is unreachable — honest error + retry. */
export function ServiceErrorCard({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-border bg-white px-6 py-12 text-center animate-fade-in">
      <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-amber-200 bg-amber-50">
        <AlertTriangle size={20} className="text-amber-600" />
      </div>
      <h2 className="mt-4 text-sm font-semibold">Couldn&apos;t load your data</h2>
      <p className="mt-1 max-w-md text-sm text-muted-foreground">{message}</p>
      <Button size="sm" variant="outline" className="mt-4" onClick={onRetry}>
        <RefreshCw size={14} /> Retry
      </Button>
    </div>
  );
}

/** True when the error is about the user's session (forces re-login). */
export function isAuthError(message: string): boolean {
  return /session|sign in/i.test(message);
}

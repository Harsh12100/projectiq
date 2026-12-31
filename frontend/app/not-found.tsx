import Link from "next/link";
import { BarChart3 } from "lucide-react";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#fafafa] px-4">
      <div className="flex items-center gap-2.5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-foreground text-background">
          <BarChart3 size={18} strokeWidth={2.5} />
        </div>
        <span className="text-lg font-semibold tracking-tight">ProjectIQ</span>
      </div>
      <h1 className="mt-8 text-5xl font-semibold tracking-tight">404</h1>
      <p className="mt-2 text-sm text-muted-foreground">This page doesn&apos;t exist or has moved.</p>
      <div className="mt-6 flex gap-2">
        <Link
          href="/"
          className="rounded-lg bg-foreground px-4 py-2 text-sm font-medium text-background transition-opacity hover:opacity-90"
        >
          Back home
        </Link>
        <Link
          href="/dashboard"
          className="rounded-lg border border-border bg-white px-4 py-2 text-sm font-medium transition-colors hover:bg-secondary"
        >
          Go to dashboard
        </Link>
      </div>
    </div>
  );
}

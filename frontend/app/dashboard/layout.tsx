"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { AppShell } from "@/components/layout/app-shell";
import { DashboardSkeleton } from "@/components/ui/skeleton";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.push("/login");
    if (!loading) setReady(true);
  }, [user, loading, router]);

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#fafafa]">
        <DashboardSkeleton />
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}

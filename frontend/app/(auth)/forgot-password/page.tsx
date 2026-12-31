"use client";

import { useState } from "react";
import Link from "next/link";
import { BarChart3, ArrowLeft, CheckCircle2 } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card } from "@/components/ui/card";

export default function ForgotPasswordPage() {
  const { resetPassword } = useAuth();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    await resetPassword(email);
    setLoading(false);
    setSent(true);
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#fafafa] px-4 py-12">
      <div className="w-full max-w-sm animate-fade-in">
        <div className="mb-8 text-center">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-foreground text-background">
              <BarChart3 size={18} strokeWidth={2.5} />
            </div>
            <span className="text-lg font-semibold tracking-tight">ProjectIQ</span>
          </Link>
        </div>

        <Card className="p-6">
          {sent ? (
            <div className="text-center">
              <CheckCircle2 size={32} className="mx-auto text-emerald-600" />
              <h1 className="mt-4 text-lg font-semibold">Check your inbox</h1>
              <p className="mt-2 text-sm text-muted-foreground">
                If an account exists for {email}, we&apos;ve sent password reset instructions.
              </p>
              <Link href="/login" className="mt-6 block">
                <Button variant="outline" className="w-full"><ArrowLeft size={15} /> Back to login</Button>
              </Link>
            </div>
          ) : (
            <>
              <h1 className="text-lg font-semibold">Reset your password</h1>
              <p className="mt-1 text-sm text-muted-foreground">Enter your email and we&apos;ll send reset instructions.</p>
              <form onSubmit={onSubmit} className="mt-5 space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="email">Email</Label>
                  <Input id="email" type="email" placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
                </div>
                <Button type="submit" className="w-full" disabled={loading}>
                  {loading ? "Sending…" : "Send reset link"}
                </Button>
              </form>
              <Link href="/login" className="mt-4 block text-center text-sm text-muted-foreground hover:text-foreground">
                <ArrowLeft size={14} className="mr-1 inline" /> Back to login
              </Link>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}

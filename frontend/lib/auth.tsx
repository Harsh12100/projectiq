"use client";

/**
 * Auth provider — dual mode.
 *
 * Production: when NEXT_PUBLIC_SUPABASE_URL + NEXT_PUBLIC_SUPABASE_ANON_KEY are
 * set, real Supabase Auth is used (email/password + Google OAuth + password
 * recovery), and the session's access token is attached to every API request
 * so the backend can scope data to the verified user.
 *
 * Demo: without Supabase env, a local session keeps the product explorable;
 * the UI clearly notes that data is stored locally and clearly-labelled.
 */

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { UserProfile } from "./types";
import { getSupabase, isSupabaseEnabled } from "./supabase";
import { setAuthToken } from "./api";

interface AuthState {
  user: UserProfile | null;
  loading: boolean;
  /** true when real Supabase Auth backs this session */
  isRealAuth: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, fullName: string) => Promise<void>;
  signInWithGoogle: () => Promise<void>;
  signOut: () => Promise<void>;
  resetPassword: (email: string) => Promise<void>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

const KEY = "projectiq.user";

function profileFromMetadata(user: any): UserProfile {
  const meta = user?.user_metadata || {};
  return {
    id: user?.id || "user",
    email: user?.email || "",
    full_name: meta.full_name || meta.name || null,
    avatar_url: meta.avatar_url || meta.picture || null,
    headline: null,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isSupabaseEnabled) {
      // Demo mode: local session
      try {
        const raw = localStorage.getItem(KEY);
        if (raw) setUser(JSON.parse(raw));
      } catch { /* ignore */ }
      setLoading(false);
      setAuthToken(null);
      return;
    }

    const supabase = getSupabase();
    if (!supabase) { setLoading(false); return; }

    // Restore session + subscribe to changes
    supabase.auth.getSession().then(({ data }) => {
      const session = data.session;
      setUser(session?.user ? profileFromMetadata(session.user) : null);
      setAuthToken(session?.access_token ?? null);
      setLoading(false);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user ? profileFromMetadata(session.user) : null);
      setAuthToken(session?.access_token ?? null);
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  function persistDemo(u: UserProfile | null) {
    setUser(u);
    try {
      if (u) localStorage.setItem(KEY, JSON.stringify(u));
      else localStorage.removeItem(KEY);
    } catch { /* ignore */ }
  }

  async function signIn(email: string, password: string) {
    const supabase = getSupabase();
    if (supabase) {
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) throw new Error(error.message);
      return;
    }
    persistDemo({ id: "demo-user", email, full_name: email.split("@")[0], avatar_url: null, headline: null });
  }

  async function signUp(email: string, password: string, fullName: string) {
    const supabase = getSupabase();
    if (supabase) {
      const { error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: fullName } },
      });
      if (error) throw new Error(error.message);
      return;
    }
    persistDemo({ id: "demo-user", email, full_name: fullName, avatar_url: null, headline: null });
  }

  async function signInWithGoogle() {
    const supabase = getSupabase();
    if (supabase) {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: typeof window !== "undefined" ? window.location.origin + "/dashboard" : undefined },
      });
      if (error) throw new Error(error.message);
      return;
    }
    throw new Error("Google sign-in isn't available in this demo — use any email and password instead.");
  }

  async function signOut() {
    const supabase = getSupabase();
    if (supabase) {
      await supabase.auth.signOut();
      return;
    }
    persistDemo(null);
  }

  async function resetPassword(email: string) {
    const supabase = getSupabase();
    if (supabase) {
      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo: typeof window !== "undefined" ? window.location.origin + "/login" : undefined,
      });
      if (error) throw new Error(error.message);
      return;
    }
    return; // demo mode: no-op
  }

  async function deleteAccount() {
    const supabase = getSupabase();
    if (supabase) {
      // Server-side deletion removes the auth user + cascades all data.
      const { apiFetch } = await import("./api");
      await apiFetch("/api/v1/settings/account", { method: "DELETE" });
      await supabase.auth.signOut();
      setAuthToken(null);
      return;
    }
    persistDemo(null);
    try {
      localStorage.removeItem("projectiq_privacy");
      localStorage.removeItem("projectiq_headline");
    } catch { /* ignore */ }
  }

  return (
    <AuthContext.Provider
      value={{ user, loading, isRealAuth: isSupabaseEnabled, signIn, signUp, signInWithGoogle, signOut, resetPassword, deleteAccount }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

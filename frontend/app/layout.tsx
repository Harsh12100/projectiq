import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: { default: "ProjectIQ — Turn your projects into measurable achievements", template: "%s · ProjectIQ" },
  description:
    "Analyze your codebase, benchmark your projects, discover measurable achievements, and turn them into resume-ready impact.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}

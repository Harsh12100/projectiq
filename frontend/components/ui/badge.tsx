import { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export function Badge({
  className, variant = "default", ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: "default" | "outline" | "success" | "warning" | "info" | "muted" }) {
  const variants = {
    default: "bg-foreground text-background",
    outline: "border border-border text-foreground",
    success: "bg-emerald-50 text-emerald-700 border border-emerald-200",
    warning: "bg-amber-50 text-amber-700 border border-amber-200",
    info: "bg-sky-50 text-sky-700 border border-sky-200",
    muted: "bg-secondary text-muted-foreground",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium transition-colors",
        variants[variant], className
      )}
      {...props}
    />
  );
}

import { cn } from "@/lib/utils";
import { HTMLAttributes } from "react";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-xl border border-nb-border-subtle bg-nb-surface shadow-sm transition hover:border-nb-border hover:bg-nb-elevated",
        className
      )}
      {...props}
    />
  );
}

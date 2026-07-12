import { cn } from "@/lib/utils";
import { InputHTMLAttributes, forwardRef } from "react";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "w-full rounded-lg border border-nb-border bg-nb-bg px-3 py-2 text-sm text-nb-text outline-none placeholder:text-nb-muted focus:border-nb-accent focus:ring-2 focus:ring-nb-accent/20",
        className
      )}
      {...props}
    />
  )
);
Input.displayName = "Input";

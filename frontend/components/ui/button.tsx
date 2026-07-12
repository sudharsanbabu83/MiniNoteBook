import { cn } from "@/lib/utils";
import { ButtonHTMLAttributes, forwardRef } from "react";

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger" }
>(({ className, variant = "primary", ...props }, ref) => {
  const variants = {
    primary: "bg-nb-accent text-[#131314] hover:bg-nb-accent-hover disabled:opacity-50",
    secondary: "border border-nb-border bg-nb-elevated text-nb-text hover:bg-nb-hover",
    ghost: "bg-transparent text-nb-muted hover:bg-nb-hover hover:text-nb-text",
    danger: "bg-[#3c1f1f] text-nb-danger hover:bg-[#4a2626]",
  };
  return (
    <button
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center rounded-lg px-4 py-2 text-sm font-medium transition-colors",
        variants[variant],
        className
      )}
      {...props}
    />
  );
});
Button.displayName = "Button";

import React from "react";
import { cn } from "@/lib/utils";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "danger" | "ghost";
  size?: "sm" | "md" | "lg";
  children: React.ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: ButtonProps) {
  const sizeStyles = {
    sm: "h-8 px-3 text-xs",
    md: "h-9 px-4 text-sm",
    lg: "h-10 px-5 text-sm",
  };

  const variantStyles = {
    primary: "bg-[#2563EB] hover:bg-[#1D4ED8] text-white border border-transparent shadow-subtle",
    secondary: "bg-[#F8FAFC] hover:bg-[#F1F5F9] text-[#111827] border border-[#E5E7EB]",
    outline: "bg-white hover:bg-[#F8FAFC] text-[#111827] border border-[#E5E7EB]",
    danger: "bg-[#DC2626] hover:bg-[#B91C1C] text-white border border-transparent shadow-subtle",
    ghost: "bg-transparent hover:bg-[#F8FAFC] text-[#64748B] hover:text-[#111827]",
  };

  return (
    <button
      className={cn(
        "inline-flex items-center justify-center font-medium rounded transition-colors focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20 disabled:opacity-50 disabled:cursor-not-allowed",
        sizeStyles[size],
        variantStyles[variant],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

import React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant = "normal" | "attack" | "warning" | "info" | "neutral" | "active" | "training" | "completed" | "failed";

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

export function Badge({ children, variant = "neutral", className }: BadgeProps) {
  const variantStyles: Record<BadgeVariant, string> = {
    normal: "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]",
    completed: "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]",
    active: "bg-[#F0FDF4] text-[#16A34A] border-[#BBF7D0]",
    attack: "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]",
    failed: "bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]",
    warning: "bg-[#FFFBEB] text-[#D97706] border-[#FDE68A]",
    info: "bg-[#F0F9FF] text-[#0284C7] border-[#BAE6FD]",
    training: "bg-[#EFF6FF] text-[#2563EB] border-[#BFDBFE]",
    neutral: "bg-[#F8FAFC] text-[#64748B] border-[#E2E8F0]",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border leading-none tracking-tight",
        variantStyles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

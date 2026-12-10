import React from "react";
import { CheckCircle2, AlertTriangle, AlertCircle, Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

export type AlertType = "success" | "warning" | "danger" | "info";

interface AlertProps {
  type?: AlertType;
  title?: string;
  children: React.ReactNode;
  onClose?: () => void;
  className?: string;
}

export function Alert({ type = "info", title, children, onClose, className }: AlertProps) {
  const styles: Record<
    AlertType,
    { container: string; icon: React.ReactNode; iconColor: string }
  > = {
    success: {
      container: "bg-[#F0FDF4] border-[#BBF7D0] text-[#111827]",
      icon: <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" />,
      iconColor: "text-[#16A34A]",
    },
    warning: {
      container: "bg-[#FFFBEB] border-[#FDE68A] text-[#111827]",
      icon: <AlertTriangle className="w-4 h-4 text-[#D97706] shrink-0 mt-0.5" />,
      iconColor: "text-[#D97706]",
    },
    danger: {
      container: "bg-[#FEF2F2] border-[#FECACA] text-[#111827]",
      icon: <AlertCircle className="w-4 h-4 text-[#DC2626] shrink-0 mt-0.5" />,
      iconColor: "text-[#DC2626]",
    },
    info: {
      container: "bg-[#F0F9FF] border-[#BAE6FD] text-[#111827]",
      icon: <Info className="w-4 h-4 text-[#0284C7] shrink-0 mt-0.5" />,
      iconColor: "text-[#0284C7]",
    },
  };

  const current = styles[type];

  return (
    <div
      className={cn(
        "flex items-start justify-between gap-3 p-3.5 border rounded-lg text-xs",
        current.container,
        className
      )}
    >
      <div className="flex items-start gap-2.5">
        {current.icon}
        <div>
          {title && <h4 className="font-semibold text-[#111827] mb-0.5">{title}</h4>}
          <div className="text-[#64748B] leading-relaxed">{children}</div>
        </div>
      </div>
      {onClose && (
        <button
          onClick={onClose}
          className="text-[#94A3B8] hover:text-[#111827] transition-colors p-0.5"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  );
}

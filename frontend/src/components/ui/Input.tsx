import React from "react";
import { cn } from "@/lib/utils";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export function Input({ label, error, helperText, className, id, ...props }: InputProps) {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, "-") : undefined);

  return (
    <div className="w-full space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-xs font-medium text-[#111827]">
          {label}
        </label>
      )}
      <input
        id={inputId}
        className={cn(
          "w-full h-9 px-3 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] placeholder-[#94A3B8] transition-colors focus:outline-none focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/10 disabled:bg-[#F8FAFC] disabled:cursor-not-allowed",
          error && "border-[#DC2626] focus:border-[#DC2626] focus:ring-[#DC2626]/10",
          className
        )}
        {...props}
      />
      {error && <p className="text-[11px] text-[#DC2626] font-medium">{error}</p>}
      {helperText && !error && <p className="text-[11px] text-[#64748B]">{helperText}</p>}
    </div>
  );
}

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export function Textarea({ label, error, helperText, className, id, ...props }: TextareaProps) {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, "-") : undefined);

  return (
    <div className="w-full space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-xs font-medium text-[#111827]">
          {label}
        </label>
      )}
      <textarea
        id={inputId}
        className={cn(
          "w-full px-3 py-2 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] placeholder-[#94A3B8] transition-colors focus:outline-none focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/10 disabled:bg-[#F8FAFC]",
          error && "border-[#DC2626] focus:border-[#DC2626] focus:ring-[#DC2626]/10",
          className
        )}
        rows={3}
        {...props}
      />
      {error && <p className="text-[11px] text-[#DC2626] font-medium">{error}</p>}
      {helperText && !error && <p className="text-[11px] text-[#64748B]">{helperText}</p>}
    </div>
  );
}

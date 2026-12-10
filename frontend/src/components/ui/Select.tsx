import React from "react";
import { cn } from "@/lib/utils";

interface Option {
  value: string;
  label: string;
}

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  options: Option[];
  error?: string;
  helperText?: string;
}

export function Select({ label, options, error, helperText, className, id, ...props }: SelectProps) {
  const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, "-") : undefined);

  return (
    <div className="w-full space-y-1.5">
      {label && (
        <label htmlFor={selectId} className="block text-xs font-medium text-[#111827]">
          {label}
        </label>
      )}
      <select
        id={selectId}
        className={cn(
          "w-full h-9 px-3 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] transition-colors focus:outline-none focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/10 disabled:bg-[#F8FAFC]",
          error && "border-[#DC2626] focus:border-[#DC2626] focus:ring-[#DC2626]/10",
          className
        )}
        {...props}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && <p className="text-[11px] text-[#DC2626] font-medium">{error}</p>}
      {helperText && !error && <p className="text-[11px] text-[#64748B]">{helperText}</p>}
    </div>
  );
}

import React from "react";
import { FolderOpen } from "lucide-react";
import { Button } from "./Button";

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center border border-dashed border-[#E5E7EB] rounded-lg bg-white my-2">
      <div className="w-10 h-10 rounded-full bg-[#F8FAFC] border border-[#E5E7EB] flex items-center justify-center text-[#64748B] mb-3">
        {icon || <FolderOpen className="w-5 h-5" />}
      </div>
      <h3 className="text-xs font-semibold text-[#111827]">{title}</h3>
      <p className="text-[11px] text-[#64748B] max-w-sm mt-1 mb-4 leading-normal">
        {description}
      </p>
      {actionLabel && onAction && (
        <Button size="sm" variant="outline" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}

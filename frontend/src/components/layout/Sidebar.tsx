"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ShieldCheck,
  LayoutDashboard,
  Database,
  GitCompare,
  Sparkles,
  Cpu,
  Brain,
  Layers,
  Scale,
  Award,
  BookOpen,
  Radar,
  History,
  BarChart3,
  Lightbulb,
  FileText,
  Settings,
  LogIn,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchSystemHealth } from "@/lib/api";

interface NavSection {
  title: string;
  items: {
    label: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: string;
  }[];
}

const navSections: NavSection[] = [
  {
    title: "OVERVIEW",
    items: [
      { label: "Dashboard", href: "/", icon: LayoutDashboard },
      { label: "Login", href: "/login", icon: LogIn },
    ],
  },
  {
    title: "DATASET PIPELINE",
    items: [
      { label: "Dataset Management", href: "/datasets", icon: Database },
      { label: "Dataset Comparison", href: "/datasets/compare", icon: GitCompare },
      { label: "Dataset Recommendation", href: "/datasets/recommend", icon: Sparkles },
      { label: "Preprocessing", href: "/preprocessing", icon: Cpu },
    ],
  },
  {
    title: "MODEL ENGINEERING",
    items: [
      { label: "ML Training", href: "/training/ml", icon: Layers },
      { label: "DL Training", href: "/training/dl", icon: Brain, badge: "MPS" },
      { label: "Model Comparison", href: "/models/compare", icon: Scale },
      { label: "Model Selection", href: "/models/select", icon: Award },
      { label: "Model Registry", href: "/models/registry", icon: BookOpen },
    ],
  },
  {
    title: "DETECTION & ANALYTICS",
    items: [
      { label: "Intrusion Detection", href: "/detection", icon: Radar },
      { label: "Prediction History", href: "/history", icon: History },
      { label: "Attack Analytics", href: "/analytics", icon: BarChart3 },
      { label: "Explainability", href: "/explainability", icon: Lightbulb },
      { label: "Reports", href: "/reports", icon: FileText },
    ],
  },
  {
    title: "SYSTEM",
    items: [
      { label: "Settings", href: "/settings", icon: Settings },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();
  const [deviceLabel, setDeviceLabel] = useState<string>("System Online");
  const [ramLabel, setRamLabel] = useState<string>("RAM Guard");

  useEffect(() => {
    fetchSystemHealth()
      .then((h) => {
        if (h) {
          const dev = h.deep_learning?.mps_available
            ? "MPS"
            : h.deep_learning?.active_device === "cuda"
            ? "CUDA"
            : "CPU";
          const cpuName = h.hardware?.processor
            ? h.hardware.processor.split(" ")[0]
            : h.hardware?.machine || "Host";
          setDeviceLabel(`${cpuName} (${dev})`);
          if (h.ram?.total_gb) {
            setRamLabel(`${Math.round(h.ram.total_gb)} GB RAM`);
          }
        }
      })
      .catch(() => {});
  }, []);

  return (
    <aside className="w-64 bg-white border-r border-[#E5E7EB] flex flex-col h-screen fixed left-0 top-0 z-30 select-none">
      
      <div className="h-14 px-5 flex items-center gap-3 border-b border-[#E5E7EB]">
        <div className="w-7 h-7 rounded bg-[#2563EB] flex items-center justify-center text-white shadow-subtle">
          <ShieldCheck className="w-4 h-4" />
        </div>
        <div className="flex flex-col">
          <span className="text-xs font-semibold text-[#111827] tracking-tight">ENHANCED NIDS</span>
          <span className="text-[10px] text-[#64748B] font-medium leading-none">Security Suite v1.0</span>
        </div>
      </div>

      
      <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-5">
        {navSections.map((section) => (
          <div key={section.title}>
            <div className="px-2 mb-1.5 text-[10px] font-semibold text-[#94A3B8] tracking-wider">
              {section.title}
            </div>
            <ul className="space-y-0.5">
              {section.items.map((item) => {
                const isActive = pathname === item.href;
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className={cn(
                        "flex items-center justify-between px-2.5 py-1.5 rounded text-xs transition-colors group",
                        isActive
                          ? "bg-[#EFF6FF] text-[#2563EB] font-medium"
                          : "text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#111827]"
                      )}
                    >
                      <div className="flex items-center gap-2.5">
                        <Icon
                          className={cn(
                            "w-4 h-4 transition-colors",
                            isActive ? "text-[#2563EB]" : "text-[#94A3B8] group-hover:text-[#64748B]"
                          )}
                        />
                        <span>{item.label}</span>
                      </div>
                      {item.badge && (
                        <span className="px-1.5 py-0.2 bg-[#F1F5F9] text-[#2563EB] text-[9px] font-semibold rounded">
                          {item.badge}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      
      <div className="p-3 border-t border-[#E5E7EB] bg-[#F8FAFC]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 min-w-0">
            <span className="w-2 h-2 rounded-full bg-[#16A34A] shrink-0" />
            <span className="text-[11px] font-medium text-[#111827] truncate" title={deviceLabel}>
              {deviceLabel}
            </span>
          </div>
          <span className="text-[10px] text-[#64748B] font-mono shrink-0 ml-2">{ramLabel}</span>
        </div>
      </div>
    </aside>
  );
}
